"""Mnemo memory-feed UI.

A read-only window into the live memory plane: it polls the knowledge_chunks
table and renders Capture (what was learned), with a panel to exercise Recall and
Guard against the running proxy. Pure observer — it never writes.

Config (env, nothing hardcoded):
  DATABASE_URL   same Postgres as memory-core   (default mnemo@localhost)
  PROXY_URL      Person A proxy base            (default http://127.0.0.1:8100)
  FRONTEND_PORT  listen port                    (default 8200)
"""

import os
import pathlib

import asyncpg
import httpx
from fastapi import FastAPI, Query
from fastapi.responses import FileResponse, JSONResponse

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://mnemo:mnemo@127.0.0.1:5432/mnemo")
PROXY_URL = os.getenv("PROXY_URL", "http://127.0.0.1:8100").rstrip("/")
MEMORY_URL = os.getenv("MEMORY_URL", "http://127.0.0.1:8090").rstrip("/")
HERE = pathlib.Path(__file__).parent

app = FastAPI(title="Mnemo Memory Feed")
_pool: asyncpg.Pool | None = None


async def pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(DATABASE_URL, min_size=1, max_size=4)
    return _pool


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(HERE / "index.html")


@app.get("/api/chunks")
async def chunks(repo: str = Query("payments-svc"), limit: int = Query(50)):
    rows = await (await pool()).fetch(
        """
        SELECT id, repo, chunk_type, source_type, content, created_at
        FROM knowledge_chunks
        WHERE repo = $1 AND superseded_by IS NULL
        ORDER BY created_at DESC
        LIMIT $2
        """,
        repo,
        limit,
    )
    return JSONResponse(
        [
            {
                "id": str(r["id"]),
                "repo": r["repo"],
                "type": r["chunk_type"],
                "source": r["source_type"],
                "content": r["content"],
                "created_at": r["created_at"].isoformat() if r["created_at"] else None,
            }
            for r in rows
        ]
    )


@app.get("/api/stats")
async def stats(repo: str = Query("payments-svc")):
    rows = await (await pool()).fetch(
        "SELECT chunk_type, count(*) AS n FROM knowledge_chunks "
        "WHERE repo=$1 AND superseded_by IS NULL GROUP BY 1 ORDER BY 2 DESC",
        repo,
    )
    total = sum(r["n"] for r in rows)
    return {"total": total, "by_type": {r["chunk_type"]: r["n"] for r in rows}}


@app.post("/api/recall")
async def recall(payload: dict):
    async with httpx.AsyncClient(timeout=15) as c:
        r = await c.post(f"{MEMORY_URL}/recall", json=payload)
        return JSONResponse(r.json())


@app.post("/api/guard")
async def guard(payload: dict):
    async with httpx.AsyncClient(timeout=60) as c:
        r = await c.post(f"{MEMORY_URL}/guard/check", json=payload)
        return JSONResponse(r.json())
