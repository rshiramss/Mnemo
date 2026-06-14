"""/guard/check internals — now backed by Person C's two-stage guard_core pipeline.

Per the integration brief, the /guard/check ROUTE stays in app.py (Person B's
instruction); ONLY the internals it calls changed. app.py still does
`from guard import guard_check` — that contract is preserved.

What changed (Step 4):
  - The old placeholder (a baseline SIM_GATE + ad-hoc judge call inline) is
    replaced by Person C's guard_core.Guard pipeline:
        stage 1: embed + similarity gate (SIM_GATE)
        stage 1.5 (optional, OFF by default): NLI corroboration
        stage 2: local-LLM judge (JUDGE_CONF_GATE) + per-repo rate limit
  - Memory access is IN-PROCESS (Step 3): InProcessMemory wraps B's real
    embeddings.embed + db.find_similar — no HTTP to MEMORY_URL.
  - The judge stays HTTP to LOCAL_MODEL_URL (OpenAI-compatible), matching both
    plans. If LOCAL_MODEL_URL is unset, the judge call fails open and
    /guard/check returns no-fire (app.py also wraps this in a fail-open guard).

Output contract (locked, unchanged):
  {fire, reason, evidence:[{chunk_id, chunk_type, content_snippet, similarity,
                            judge_confidence, judge_reason, nli_score}]}

A single shared Guard instance holds the per-repo rate-limiter state for the
process lifetime. Tests may swap it by reassigning `guard._guard`.
"""
from __future__ import annotations

import config
from guard_core import Guard
from judge_client import JudgeClient
from memory_adapter import InProcessMemory
from nli_client import NLIClient


def _build_guard() -> Guard:
    # ENABLE_NLI defaults False -> nli is None and the NLI model/torch are never
    # touched (byte-identical to the original two-stage pipeline). When enabled,
    # load the cross-encoder ONCE here at import (app-startup) time, never per request.
    nli = None
    if config.ENABLE_NLI:
        nli = NLIClient()
        nli.load()
    return Guard(InProcessMemory(), JudgeClient(), nli_client=nli)


# Shared instance (process lifetime; holds rate-limiter state).
_guard = _build_guard()


async def guard_check(repo: str, text: str) -> dict:
    # Read the module global at call time so tests can swap `_guard`.
    return await _guard.check(repo, text)
