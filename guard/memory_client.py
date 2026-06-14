"""Async client for Person B's memory-core service (MEMORY_URL).

Contract (locked):
  POST /embed        {text: str} -> {embedding: float[1536]}
  POST /find_similar {repo, embedding, types, max_matches} -> {matches: [...]}

# INTEGRATION: embedding dim 1536 -> confirm with real embedder, owner: Person B,
#              reason: documented here only; this client does not hardcode/validate
#              the dimension (it passes the vector through opaquely), so a different
#              real dim needs no code change here — but B should confirm 1536 so the
#              mock server and any downstream assumptions match.

Request/response shapes here must match B's real endpoints exactly so nothing
drifts at integration time.
"""
from __future__ import annotations

import httpx

from guard import config


class MemoryClient:
    """Thin async wrapper over the memory-core HTTP API."""

    def __init__(self, base_url: str | None = None, timeout: float = 30.0):
        self.base_url = (base_url or config.MEMORY_URL).rstrip("/")
        self.timeout = timeout

    async def embed(self, text: str) -> list[float]:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(f"{self.base_url}/embed", json={"text": text})
            resp.raise_for_status()
            return resp.json()["embedding"]

    async def find_similar(
        self,
        repo: str,
        embedding: list[float],
        types: list[str],
        max_matches: int,
    ) -> list[dict]:
        payload = {
            "repo": repo,
            "embedding": embedding,
            "types": types,
            "max_matches": max_matches,
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(f"{self.base_url}/find_similar", json=payload)
            resp.raise_for_status()
            return resp.json()["matches"]
