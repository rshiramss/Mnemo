"""Mnemo memory-core server (Person B).

Implements the locked interface contract on MEMORY_URL (default :8090). Everyone
on the team builds against these shapes; the proxy fails open, so this server
never blocks a model call.

  POST /recall        {repo, text}                              -> {block}
  POST /capture       {repo, messages, answer}                  -> 200 (fire-and-forget)
  POST /guard/check   {repo, text}                              -> {fire, reason, evidence}
  POST /find_similar  {repo, embedding, types, max_matches}     -> {matches:[...]}
  POST /embed         {text}                                    -> {embedding}  (1536-d)

Run:  uvicorn app:app --host 0.0.0.0 --port 8090
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import FastAPI
from pydantic import BaseModel

import config
import db
from embeddings import embed
from extraction import run_capture
from recall import format_recall_block
from guard import guard_check


@asynccontextmanager
async def lifespan(app: FastAPI):
    await db.connect()
    yield
    await db.disconnect()


app = FastAPI(title="Mnemo memory-core", version="0.1.0", lifespan=lifespan)


# --- request models ----------------------------------------------------------
class RecallReq(BaseModel):
    repo: str
    text: str = ""


class CaptureReq(BaseModel):
    repo: str
    messages: List[dict] = []
    answer: Optional[str] = None
    session_id: Optional[str] = None


class GuardReq(BaseModel):
    repo: str
    text: str


class FindSimilarReq(BaseModel):
    repo: str
    embedding: List[float]
    types: Optional[List[str]] = None
    max_matches: int = 8


class EmbedReq(BaseModel):
    text: str


# --- endpoints ---------------------------------------------------------------
@app.get("/health")
async def health():
    return {
        "ok": True,
        "db": db.is_up(),
        "embed_model": config.EMBED_BASE_URL or "hash-fallback",
        "extract_model": config.LOCAL_MODEL_URL or "disabled",
    }


@app.post("/recall")
async def recall(req: RecallReq):
    """Per-turn recall: returns a formatted memory block (may be empty)."""
    try:
        emb = await embed(req.text)
        rows = await db.hybrid_recall(req.repo, emb, req.text, config.RECALL_TOP_K)
        return {"block": format_recall_block(rows)}
    except Exception as e:  # fail-open: empty block beats a 500
        print(f"[recall] error (returning empty): {e}")
        return {"block": ""}


@app.post("/capture", status_code=202)
async def capture(req: CaptureReq):
    """Fire-and-forget. Schedules async two-pass extraction and returns immediately."""
    import asyncio
    asyncio.create_task(
        run_capture(req.repo, req.messages, req.answer, req.session_id)
    )
    return {"accepted": True}


@app.post("/guard/check")
async def guard(req: GuardReq):
    try:
        return await guard_check(req.repo, req.text)
    except Exception as e:
        print(f"[guard] error (no fire): {e}")
        return {"fire": False, "reason": "", "evidence": []}


@app.post("/find_similar")
async def find_similar(req: FindSimilarReq):
    # When types is set we don't apply the min-vector-sim floor (the type filter is the constraint).
    matches = await db.find_similar(
        req.repo, req.embedding, req.types, req.max_matches, min_similarity=0.0)
    return {"matches": matches}


@app.post("/embed")
async def embed_endpoint(req: EmbedReq):
    return {"embedding": await embed(req.text)}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host=config.MEMORY_HOST, port=config.MEMORY_PORT, reload=True)
