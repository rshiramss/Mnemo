"""Contradiction/dead-end detector (the Guard pipeline).

Stage 1: embed candidate -> find_similar over STAGE1_TYPES -> keep sim >= SIM_GATE.
Stage 1.5 (NLI, additive, optional): a local cross-encoder NLI contradiction
         signal that can corroborate a *borderline* judge verdict.
Stage 2: for each survivor, ask the local LLM judge.

Fire rule (per survivor):
    fire =
         (contradiction AND judge_confidence >= JUDGE_CONF_GATE)
      OR (contradiction AND judge_confidence >= JUDGE_CONF_FLOOR
          AND ENABLE_NLI AND nli_contradiction_score >= NLI_CONTRADICTION_GATE)
The whole thing is suppressed if the per-repo rate limit fired within
RATE_LIMIT_SECS.

NLI is only consulted when it can actually change the outcome — i.e. the judge is
borderline (contradiction=True and JUDGE_CONF_FLOOR <= confidence < JUDGE_CONF_GATE)
AND NLI is enabled and a client was injected. Otherwise the NLI model is never
called and the candidate's evidence carries nli_score=None. With ENABLE_NLI=false
(or no nli_client injected) behavior is byte-identical to the original two-stage
pipeline.

memory_client, judge_client and (optionally) nli_client are injected so tests can
swap real/mock clients.
"""
from __future__ import annotations

import time

from guard import config


def _snippet(text: str, limit: int = 280) -> str:
    text = text or ""
    return text if len(text) <= limit else text[:limit] + "..."


class Guard:
    def __init__(self, memory_client, judge_client, nli_client=None,
                 time_fn=time.monotonic):
        self.memory = memory_client
        self.judge = judge_client
        self.nli = nli_client  # optional; None disables the NLI corroboration path
        self._time = time_fn
        self._last_fire: dict[str, float] = {}  # repo -> last fire timestamp

    def _rate_limited(self, repo: str) -> bool:
        last = self._last_fire.get(repo)
        if last is None:
            return False
        return (self._time() - last) < config.RATE_LIMIT_SECS

    async def check(self, repo: str, text: str) -> dict:
        # Stage 1: embed + similarity gate.
        embedding = await self.memory.embed(text)
        matches = await self.memory.find_similar(
            repo=repo,
            embedding=embedding,
            types=config.STAGE1_TYPES,
            max_matches=config.MAX_MATCHES,
        )
        survivors = [m for m in matches if m.get("similarity", 0.0) >= config.SIM_GATE]

        # Stage 2: judge each survivor.
        evidence: list[dict] = []
        firing: list[dict] = []
        nli_enabled = config.ENABLE_NLI and self.nli is not None
        for m in survivors:
            verdict = await self.judge.judge(
                candidate=text,
                chunk_content=m.get("content", ""),
                chunk_type=m.get("chunk_type", ""),
            )
            contradiction = verdict["contradiction"]
            conf = verdict["confidence"]
            nli_score = None  # null unless NLI is actually consulted (see below)
            fire_this = False

            if contradiction and conf >= config.JUDGE_CONF_GATE:
                # Judge alone clears the gate -> fire. NLI can't change this, so
                # we never call the model (nli_score stays None / null).
                fire_this = True
            elif (contradiction and conf >= config.JUDGE_CONF_FLOOR and nli_enabled):
                # Borderline judge verdict: ask NLI whether the existing memory
                # contradicts the candidate. premise = existing chunk content,
                # hypothesis = candidate text (see nli_client docstring).
                nli_score = await self.nli.contradiction_score(
                    premise=m.get("content", ""), hypothesis=text)
                if nli_score >= config.NLI_CONTRADICTION_GATE:
                    fire_this = True

            item = {
                "chunk_id": m.get("chunk_id"),
                "chunk_type": m.get("chunk_type"),
                "content_snippet": _snippet(m.get("content", "")),
                "similarity": m.get("similarity"),
                "judge_confidence": conf,
                "judge_reason": verdict["reason"],
                # ADDITIVE CONTRACT FIELD (for Person A): contradiction prob in
                # [0,1] from local NLI, or null if NLI was disabled / not run for
                # this candidate (judge already decided, or below floor).
                "nli_score": nli_score,
            }
            evidence.append(item)
            if fire_this:
                firing.append(item)

        if not firing:
            # No fire: keep near-miss evidence for debugging.
            return {"fire": False, "reason": "", "evidence": evidence}

        if self._rate_limited(repo):
            return {
                "fire": False,
                "reason": "rate_limited",
                "evidence": evidence,
            }

        # Fire: pick highest-confidence firing candidate for the headline reason.
        best = max(firing, key=lambda e: e["judge_confidence"])
        self._last_fire[repo] = self._time()
        return {"fire": True, "reason": best["judge_reason"], "evidence": evidence}
