"""In-process memory adapter for the merged memory-core service (Step 3).

guard_core.Guard depends on an injected `memory` object exposing:
    async embed(text) -> list[float]
    async find_similar(repo, embedding, types, max_matches) -> list[dict]

In STANDALONE mode that object is memory_client.MemoryClient (HTTP to MEMORY_URL).
In the MERGED service we inject THIS adapter instead, which calls Person B's real
functions directly IN-PROCESS — no HTTP, no MEMORY_URL. guard_core's logic is
unchanged; only the injected backend differs (the DI pattern is preserved).

Field-name reconciliation (Step 0):
    B's find_similar (db.find_similar / the SQL find_similar) returns rows shaped
        {id, content, chunk_type, session_id, similarity}
    guard_core reads
        {chunk_id, content, chunk_type, similarity}
    so we translate B's `id` -> `chunk_id` here. We translate B's field names INTO
    ours; the external /guard/check response contract is unchanged.

Fail-open (B's convention, preserved): if Postgres is down, db.find_similar
returns [] (no crash); if EMBED_BASE_URL is unset, embeddings.embed returns a
deterministic hash vector — the same non-semantic embedding B's own recall path
uses in that mode. Neither is special-cased here; the pipeline just works.

ADDITIVE ITEM (Person B follow-up): B's find_similar does NOT currently return a
valid_from / created_at column (its SQL RETURNS TABLE is
{id, content, chunk_type, session_id, similarity}). Per the integration brief we
do NOT modify B's find_similar. Once B adds valid_from to that SELECT/return, map
it to a `created_at` evidence field here (additive, same pattern as nli_score) —
see the open-items list in the handoff report.
"""
from __future__ import annotations

import db
from embeddings import embed as _embed


class InProcessMemory:
    """Adapter exposing the memory_client interface, backed by B's real functions."""

    async def embed(self, text: str) -> list[float]:
        return await _embed(text)

    async def find_similar(self, repo: str, embedding: list[float],
                           types: list[str], max_matches: int) -> list[dict]:
        # min_similarity=0.0: the SIM_GATE floor is applied in guard_core, exactly
        # as B's own /find_similar endpoint passes min_similarity=0.0 when a
        # chunk_type filter is set (the type filter is the constraint there).
        rows = await db.find_similar(
            repo, embedding, types, max_matches, min_similarity=0.0)
        return [
            {
                # B returns `id` (uuid); guard_core reads `chunk_id`.
                "chunk_id": str(r["id"]) if r.get("id") is not None else None,
                "chunk_type": r.get("chunk_type"),
                "content": r.get("content", ""),
                "similarity": r.get("similarity"),
            }
            for r in rows
        ]
