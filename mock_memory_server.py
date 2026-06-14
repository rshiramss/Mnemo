# TEMPORARY MOCK — replace by pointing MEMORY_URL / LOCAL_MODEL_URL at the real
# services once Person B / the GB10 local model is available. Not part of the
# guard deliverable.
"""Stand-in for Person B's memory-core service.

/embed        -> deterministic fake 1536-dim vector seeded from a hash of the
                 input text (reproducible).
/find_similar -> returns the two demo seed chunks scored by REAL cosine
                 similarity against the same fake embeddings, so the SIM_GATE
                 logic is genuinely exercised rather than faked.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
from pathlib import Path

from fastapi import FastAPI
from pydantic import BaseModel

EMBED_DIM = 1536
SEED_PATH = Path(__file__).parent / "tests" / "fixtures" / "seed_chunks.json"

app = FastAPI(title="MOCK memory-core")


# A real semantic embedder maps differently-worded but topically-related text
# to nearby vectors. Pure lexical bag-of-words does NOT (related sentences that
# reword the same idea share too few raw tokens to cross SIM_GATE=0.80). To make
# this mock a faithful stand-in, we first normalize words to a small domain
# CONCEPT vocabulary, then hash the concepts. Result: topically-related text
# yields high cosine (>=0.80) while unrelated text yields ~0.0 — so the gate is
# genuinely exercised. This concept map is a MOCK simplification; the real
# memory-core uses a learned 1536-dim embedder and needs no such table.
CONCEPT_MAP = {
    "payment": "payment", "pay": "payment", "charge": "payment",
    "charges": "payment", "charged": "payment", "charging": "payment",
    "retry": "retry", "retries": "retry", "retrying": "retry",
    "retried": "retry",
    "idempotency": "idempotency", "idempotent": "idempotency",
    "idempotence": "idempotency",
    "webhook": "webhook", "webhooks": "webhook",
    "logging": "logging", "log": "logging", "logs": "logging",
    "handler": "handler", "handlers": "handler",
}


def _token_dim(token: str, dim: int) -> int:
    return int(hashlib.sha256(token.encode("utf-8")).hexdigest(), 16) % dim


def fake_embedding(text: str, dim: int = EMBED_DIM) -> list[float]:
    """Deterministic concept-hashing pseudo-embedding (see note above)."""
    vec = [0.0] * dim
    concepts = [CONCEPT_MAP[t] for t in re.findall(r"[a-z0-9]+", text.lower())
                if t in CONCEPT_MAP]
    for c in concepts:
        vec[_token_dim(c, dim)] += 1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


def load_seed_chunks() -> list[dict]:
    return json.loads(SEED_PATH.read_text())


class EmbedRequest(BaseModel):
    text: str


class FindSimilarRequest(BaseModel):
    repo: str
    embedding: list[float]
    types: list[str]
    max_matches: int


@app.post("/embed")
async def embed(req: EmbedRequest) -> dict:
    return {"embedding": fake_embedding(req.text)}


@app.post("/find_similar")
async def find_similar(req: FindSimilarRequest) -> dict:
    chunks = load_seed_chunks()
    results = []
    for c in chunks:
        if req.types and c["chunk_type"] not in req.types:
            continue
        chunk_emb = fake_embedding(c["content"])
        results.append({
            "chunk_id": c["chunk_id"],
            "chunk_type": c["chunk_type"],
            "content": c["content"],
            "similarity": cosine(req.embedding, chunk_emb),
        })
    results.sort(key=lambda r: r["similarity"], reverse=True)
    return {"matches": results[: req.max_matches]}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8090")))
