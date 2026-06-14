"""Two-pass extraction + write-through for Mnemo capture.

Ports cntxt's approach:
  Pass 1 -> structured chunks (decision/finding/convention/state/question/reference/tried_and_failed)
  Pass 2 -> 15-25 context chunks (alternatives/reasoning/debugging) linked to Pass 1 parents
  SPECIFICITY RULE is the #1 quality lever: preserve proper nouns, numbers, IDs verbatim;
    generic chunks get falsely superseded.
  topic_key only ~77% reliably emitted -> never depend on it alone.

Runs ASYNC, off the request path (extraction is 15-66s). If LOCAL_MODEL_URL is
unset or the model errors, capture is a no-op (the fire-and-forget contract still
returns 200 to the caller).

Write-through order per chunk:
  1. topic_key conflict -> supersede prior active chunk with same (repo, topic_key)
  2. else session-aware similarity dedup: skip if >= 0.95 within-session / 0.97 cross-session
  3. else insert
"""
from __future__ import annotations

import json
from typing import List, Optional

import httpx

import config
import db
from embeddings import embed

STRUCTURED_TYPES = ["decision", "finding", "convention", "state", "question",
                    "reference", "tried_and_failed"]

_SPECIFICITY = (
    "SPECIFICITY RULE (most important): preserve proper nouns, numbers, file paths, "
    "identifiers, library names, error messages and quoted strings VERBATIM. "
    "A chunk like 'fixed the bug' is useless; 'idempotency-key on POST /charge prevents "
    "the double-charge seen when Stripe retries the webhook' is correct."
)

PASS1_SYSTEM = (
    "You extract durable engineering memory from a coding session transcript. "
    "Return STRICT JSON: {\"chunks\":[{\"content\":str,\"chunk_type\":one of "
    + "/".join(STRUCTURED_TYPES) +
    ",\"topic_tags\":[str],\"topic_key\":str|null}]}. "
    "Emit only facts that will matter in a FUTURE session: decisions and why, what was "
    "tried and failed, conventions, current state, open questions, references. "
    "Use chunk_type 'tried_and_failed' for dead-ends. " + _SPECIFICITY
)

PASS2_SYSTEM = (
    "You extract 15-25 CONTEXT chunks from a coding session: the reasoning, alternatives "
    "considered, and debugging steps behind the decisions. Return STRICT JSON: "
    "{\"chunks\":[{\"content\":str,\"topic_tags\":[str]}]}. These are background detail "
    "(chunk_type will be 'context'). " + _SPECIFICITY
)


def _transcript(messages: List[dict], answer: Optional[str]) -> str:
    parts = []
    for m in messages or []:
        role = m.get("role", "?")
        content = m.get("content", "")
        if isinstance(content, list):  # anthropic-style content blocks
            content = " ".join(
                b.get("text", "") for b in content if isinstance(b, dict)
            )
        parts.append(f"{role}: {content}")
    if answer:
        parts.append(f"assistant: {answer}")
    return "\n".join(parts).strip()


async def _chat_json(system: str, user: str) -> Optional[dict]:
    if not config.LOCAL_MODEL_URL:
        return None
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                f"{config.LOCAL_MODEL_URL}/chat/completions",
                json={
                    "model": config.LOCAL_MODEL,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                    "temperature": 0.0,
                    "response_format": {"type": "json_object"},
                },
            )
            resp.raise_for_status()
            raw = resp.json()["choices"][0]["message"]["content"]
        return json.loads(raw)
    except Exception as e:
        print(f"[extraction] chat call failed: {e}")
        return None


async def _write_through(repo: str, content: str, chunk_type: str, session_id: Optional[str],
                         topic_tags: List[str], topic_key: Optional[str],
                         related: Optional[List[str]] = None) -> Optional[str]:
    emb = await embed(content)

    # 1. topic_key conflict detection (before similarity dedup)
    if topic_key:
        prior = await db.topic_key_active(repo, topic_key)
        if prior:
            new_id = await db.insert_chunk(
                repo, content, chunk_type, emb, topic_tags=topic_tags,
                topic_key=topic_key, session_id=session_id, related_chunk_ids=related)
            if new_id:
                await db.supersede(prior["id"], new_id)
            return new_id

    # 2. session-aware similarity dedup
    similar = await db.find_similar(repo, emb, types=[chunk_type], match_count=1)
    if similar:
        top = similar[0]
        same_session = top.get("session_id") == session_id and session_id is not None
        threshold = config.DEDUP_WITHIN_SESSION if same_session else config.DEDUP_CROSS_SESSION
        if top["similarity"] >= threshold:
            return None  # near-duplicate, skip

    # 3. insert
    return await db.insert_chunk(
        repo, content, chunk_type, emb, topic_tags=topic_tags,
        topic_key=topic_key, session_id=session_id, related_chunk_ids=related)


async def run_capture(repo: str, messages: List[dict], answer: Optional[str],
                      session_id: Optional[str] = None) -> dict:
    """Full async capture. Returns a small summary (used by tests / the memory feed)."""
    transcript = _transcript(messages, answer)
    if not transcript:
        return {"written": 0, "reason": "empty transcript"}
    if not config.LOCAL_MODEL_URL:
        # No extraction model wired yet -> honor fire-and-forget, write nothing.
        print("[extraction] LOCAL_MODEL_URL unset; capture is a no-op")
        return {"written": 0, "reason": "no model"}

    written = 0
    parent_ids: List[str] = []

    # Pass 1 — structured chunks
    p1 = await _chat_json(PASS1_SYSTEM, transcript) or {}
    for c in p1.get("chunks", []):
        ctype = c.get("chunk_type")
        if ctype not in STRUCTURED_TYPES or not c.get("content"):
            continue
        cid = await _write_through(
            repo, c["content"], ctype, session_id,
            c.get("topic_tags", []) or [], c.get("topic_key"))
        if cid:
            written += 1
            parent_ids.append(cid)

    # Pass 2 — context chunks linked to Pass 1 parents
    p2 = await _chat_json(PASS2_SYSTEM, transcript) or {}
    for c in p2.get("chunks", []):
        if not c.get("content"):
            continue
        cid = await _write_through(
            repo, c["content"], "context", session_id,
            c.get("topic_tags", []) or [], None, related=parent_ids or None)
        if cid:
            written += 1

    print(f"[extraction] repo={repo} session={session_id} wrote {written} chunks")
    return {"written": written}
