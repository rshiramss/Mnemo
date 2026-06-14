"""asyncpg pool + pgvector wiring for Mnemo memory-core.

Fails OPEN: if Postgres isn't up, `pool` stays None and callers fall back to
canned/empty responses so the rest of the team can integrate against the
contract before the DB lands.
"""
from __future__ import annotations

from typing import List, Optional

import asyncpg

import config

pool: Optional[asyncpg.Pool] = None


def _vec_literal(vec: List[float]) -> str:
    """pgvector accepts a string literal like '[0.1,0.2,...]'."""
    return "[" + ",".join(f"{x:.8f}" for x in vec) + "]"


async def connect() -> None:
    global pool
    try:
        pool = await asyncpg.create_pool(config.DATABASE_URL, min_size=1, max_size=10)
        async with pool.acquire() as conn:
            await conn.execute("SELECT 1")
        print(f"[db] connected: {config.DATABASE_URL}")
    except Exception as e:
        pool = None
        print(f"[db] NOT connected (fail-open, stub mode): {e}")


async def disconnect() -> None:
    global pool
    if pool is not None:
        await pool.close()
        pool = None


def is_up() -> bool:
    return pool is not None


# --- retrieval ---------------------------------------------------------------
async def hybrid_recall(repo: str, embedding: List[float], text: str,
                        match_count: int = config.RECALL_TOP_K) -> List[dict]:
    if pool is None:
        return []
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT * FROM hybrid_recall($1, $2::vector, $3, $4, $5, $6)",
            repo, _vec_literal(embedding), text, match_count,
            config.RRF_K, config.MIN_VECTOR_SIM,
        )
    return [dict(r) for r in rows]


async def find_similar(repo: str, embedding: List[float], types: Optional[List[str]],
                       match_count: int = 8, min_similarity: float = 0.0) -> List[dict]:
    if pool is None:
        return []
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT * FROM find_similar($1, $2::vector, $3, $4, $5)",
            repo, _vec_literal(embedding), types, match_count, min_similarity,
        )
    return [dict(r) for r in rows]


# --- writes ------------------------------------------------------------------
async def insert_chunk(repo: str, content: str, chunk_type: str, embedding: List[float],
                       *, topic_tags: Optional[List[str]] = None, topic_key: Optional[str] = None,
                       session_id: Optional[str] = None, created_by: Optional[str] = None,
                       source_type: str = "session",
                       related_chunk_ids: Optional[List[str]] = None) -> Optional[str]:
    if pool is None:
        return None
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO knowledge_chunks
                (repo, content, chunk_type, embedding, topic_tags, topic_key,
                 session_id, created_by, source_type, related_chunk_ids)
            VALUES ($1, $2, $3, $4::vector, $5, $6, $7, $8, $9, $10)
            RETURNING id
            """,
            repo, content, chunk_type, _vec_literal(embedding),
            topic_tags or [], topic_key, session_id, created_by, source_type,
            related_chunk_ids or [],
        )
    return str(row["id"]) if row else None


async def supersede(old_id: str, new_id: str) -> None:
    if pool is None:
        return
    async with pool.acquire() as conn:
        await conn.execute("SELECT supersede_chunk($1, $2)", old_id, new_id)


async def topic_key_active(repo: str, topic_key: str) -> Optional[dict]:
    """Active chunk sharing this topic_key (topic-key conflict detection runs
    BEFORE similarity dedup)."""
    if pool is None or not topic_key:
        return None
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT id, content FROM knowledge_chunks "
            "WHERE repo=$1 AND topic_key=$2 AND status='active' "
            "ORDER BY created_at DESC LIMIT 1",
            repo, topic_key,
        )
    return dict(row) if row else None
