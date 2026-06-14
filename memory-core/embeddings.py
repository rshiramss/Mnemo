"""Embeddings for Mnemo memory-core.

Contract: embed(text) -> list[float] of length EMBED_DIM (1536, FROZEN).

Two paths:
  1. EMBED_BASE_URL set -> call the local OpenAI-compatible embeddings server (vLLM on the GB10).
  2. unset           -> deterministic hash embedding (unit-norm, 1536-d). Lets /embed and
                        /find_similar work end-to-end with no model, so A/C/D never block on
                        the embedding model landing. Same text -> same vector, so dedup/recall
                        are meaningful in dev. Swapped out the moment the real model is up.
"""
from __future__ import annotations

import hashlib
import math
from typing import List

import httpx

import config

_DIM = config.EMBED_DIM


def _hash_embedding(text: str) -> List[float]:
    """Deterministic pseudo-embedding. NOT semantic — exact/near-exact text matches only.
    Good enough to wire the pipeline; real semantics arrive with EMBED_BASE_URL."""
    vec = [0.0] * _DIM
    # Spread several salted SHA-256 digests across the 1536 dims.
    needed_bytes = _DIM * 2
    buf = b""
    counter = 0
    while len(buf) < needed_bytes:
        buf += hashlib.sha256(f"{counter}:{text}".encode("utf-8")).digest()
        counter += 1
    for i in range(_DIM):
        hi, lo = buf[2 * i], buf[2 * i + 1]
        vec[i] = ((hi << 8 | lo) / 65535.0) * 2.0 - 1.0  # -> [-1, 1]
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / norm for x in vec]


async def embed(text: str) -> List[float]:
    text = (text or "").strip()
    if not text:
        return [0.0] * _DIM

    if not config.EMBED_BASE_URL:
        return _hash_embedding(text)

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                f"{config.EMBED_BASE_URL}/embeddings",
                json={"model": config.EMBED_MODEL, "input": text},
            )
            resp.raise_for_status()
            vec = resp.json()["data"][0]["embedding"]
        if len(vec) != _DIM:
            raise ValueError(f"embedding dim {len(vec)} != {_DIM}")
        return vec
    except Exception as e:  # fail-open: never let embedding break the pipeline
        print(f"[embeddings] falling back to hash embedding: {e}")
        return _hash_embedding(text)
