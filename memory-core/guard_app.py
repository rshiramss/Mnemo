"""STANDALONE Guard service (Person C's original out-of-process deployment).

  POST /guard/check  {repo, text} -> {fire, reason, evidence}

In the MERGED memory-core service the /guard/check route lives in app.py and
calls guard.py's in-process pipeline (see guard.py / memory_adapter.py). This
module is the alternate STANDALONE deployment: it talks to memory-core over
HTTP via MemoryClient (MEMORY_URL). It is kept for local dev / the mock-server
e2e test; it is NOT the endpoint Person A's proxy hits in the merged service.

A single shared Guard instance holds the per-repo rate-limiter state for the
process lifetime.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from pydantic import BaseModel

import config
from guard_core import Guard
from judge_client import JudgeClient
from memory_client import MemoryClient
from nli_client import NLIClient


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load the NLI cross-encoder ONCE at startup (never per request). Skipped
    # entirely when ENABLE_NLI=false so the model/torch are never touched.
    nli = getattr(app.state, "nli_client", None)
    if config.ENABLE_NLI and nli is not None:
        nli.load()
    yield


app = FastAPI(title="Mnemo Guard", lifespan=lifespan)


class CheckRequest(BaseModel):
    repo: str
    text: str


class EvidenceItem(BaseModel):
    chunk_id: str | None = None
    chunk_type: str | None = None
    content_snippet: str | None = None
    similarity: float | None = None
    judge_confidence: float | None = None
    judge_reason: str | None = None
    nli_score: float | None = None  # additive: NLI contradiction prob, or null


class CheckResponse(BaseModel):
    fire: bool
    reason: str
    evidence: list[EvidenceItem]


def build_guard() -> Guard:
    nli = NLIClient() if config.ENABLE_NLI else None
    app.state.nli_client = nli  # so lifespan can load() it at startup
    return Guard(MemoryClient(), JudgeClient(), nli_client=nli)


# Shared instance (overridable in tests via app.state.guard).
app.state.guard = build_guard()


def get_guard() -> Guard:
    return app.state.guard


@app.post("/guard/check", response_model=CheckResponse)
async def guard_check(req: CheckRequest) -> CheckResponse:
    result = await get_guard().check(req.repo, req.text)
    return CheckResponse(**result)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}
