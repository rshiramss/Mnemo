"""Guard baseline served by memory-core at /guard/check.

Person C owns the production two-stage guard and will refine/replace this. This
is the working baseline so the endpoint honors the contract from hour one:

  Stage 1 — similarity gate: embed the proposed text, find_similar over
            {tried_and_failed, decision} active chunks; proceed only if top
            similarity >= SIM_GATE (0.80).
  Stage 2 — local-LLM judge: ask the local model whether `text` repeats a failed
            approach or contradicts an active decision; fire only if confidence
            >= JUDGE_CONF_GATE (0.70). If no model is wired, fall back to the
            similarity gate alone.

Returns: {fire: bool, reason: str, evidence: [{id, content, chunk_type, similarity}]}
"""
from __future__ import annotations

import json
from typing import List

import httpx

import config
import db
from embeddings import embed

SIM_GATE = 0.80
JUDGE_CONF_GATE = 0.70
GUARD_TYPES = ["tried_and_failed", "decision"]

_JUDGE_SYSTEM = (
    "You are a guard that prevents a coding agent from repeating a known failure or "
    "contradicting an active decision. Given the agent's proposed direction and prior "
    "memory chunks, decide if it conflicts. Return STRICT JSON: "
    "{\"fire\":bool,\"confidence\":0..1,\"reason\":str}. Fire ONLY for a real repeat of a "
    "tried_and_failed approach or a direct contradiction of a decision — not mere topical overlap."
)


async def _judge(text: str, evidence: List[dict]) -> dict:
    if not config.LOCAL_MODEL_URL:
        return {"fire": True, "confidence": 1.0,
                "reason": "similarity gate (no judge model wired)"}
    ev = "\n".join(f"- [{e['chunk_type']}] {e['content']}" for e in evidence)
    user = f"Proposed direction:\n{text}\n\nPrior memory:\n{ev}"
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f"{config.LOCAL_MODEL_URL}/chat/completions",
                json={
                    "model": config.LOCAL_MODEL,
                    "messages": [
                        {"role": "system", "content": _JUDGE_SYSTEM},
                        {"role": "user", "content": user},
                    ],
                    "temperature": 0.0,
                    "response_format": {"type": "json_object"},
                },
            )
            resp.raise_for_status()
            return json.loads(resp.json()["choices"][0]["message"]["content"])
    except Exception as e:
        print(f"[guard] judge failed (no fire): {e}")
        return {"fire": False, "confidence": 0.0, "reason": ""}


async def guard_check(repo: str, text: str) -> dict:
    no_fire = {"fire": False, "reason": "", "evidence": []}
    if not text.strip():
        return no_fire

    emb = await embed(text)
    candidates = await db.find_similar(
        repo, emb, types=GUARD_TYPES, match_count=4, min_similarity=SIM_GATE)
    if not candidates:
        return no_fire  # Stage 1 gate closed

    verdict = await _judge(text, candidates)
    if verdict.get("fire") and verdict.get("confidence", 0.0) >= JUDGE_CONF_GATE:
        return {
            "fire": True,
            "reason": verdict.get("reason", ""),
            "evidence": [
                {"id": str(c["id"]), "content": c["content"],
                 "chunk_type": c["chunk_type"], "similarity": c["similarity"]}
                for c in candidates
            ],
        }
    return no_fire
