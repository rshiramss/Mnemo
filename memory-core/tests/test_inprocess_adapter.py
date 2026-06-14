"""Step 3 validation: the in-process memory adapter + fail-open behavior.

These exercise the MERGED wiring (guard_core <- InProcessMemory <- B's
embeddings.embed + db.find_similar) WITHOUT a real DB or model:

  1. Fail-open: no Postgres (db.pool is None) and no embeddings server
     (EMBED_BASE_URL unset -> deterministic hash embedding). The pipeline must
     NOT crash; fire=false with empty evidence is the correct, conservative
     outcome. This is the "stub mode" Person A integrates against from hour one.

  2. Field reconciliation: B's find_similar returns rows shaped
     {id, content, chunk_type, session_id, similarity}; the adapter must
     translate `id` -> `chunk_id` so guard_core reads it correctly. We patch
     db.find_similar to return a B-shaped row and assert the translation.
"""
import db
from guard_core import Guard
from judge_client import JudgeClient
from memory_adapter import InProcessMemory

_CANDIDATE = "wrap the payment call in a retry loop without an idempotency key"


async def test_failopen_no_db_no_model_does_not_crash():
    # No DB connected in the test process (connect() was never called).
    assert db.pool is None
    guard = Guard(InProcessMemory(), JudgeClient())
    out = await guard.check("payments-svc", _CANDIDATE)
    # Hash-fallback embedding flowed through find_similar (which returns [] with
    # no DB) -> no survivors -> conservative no-fire, no exception.
    assert out == {"fire": False, "reason": "", "evidence": []}


async def test_adapter_translates_b_field_names(monkeypatch):
    # Simulate B's real find_similar return shape (note: `id`, not `chunk_id`).
    async def fake_find_similar(repo, embedding, types, match_count, min_similarity=0.0):
        return [{
            "id": "11111111-2222-3333-4444-555555555555",
            "content": "naive retry -> double charge",
            "chunk_type": "tried_and_failed",
            "session_id": "s1",
            "similarity": 0.91,
        }]

    monkeypatch.setattr(db, "find_similar", fake_find_similar)
    rows = await InProcessMemory().find_similar(
        "payments-svc", [0.0] * 1536, ["tried_and_failed", "decision"], 8)
    assert len(rows) == 1
    r = rows[0]
    # B's `id` -> our `chunk_id`; other fields carried through.
    assert r["chunk_id"] == "11111111-2222-3333-4444-555555555555"
    assert r["chunk_type"] == "tried_and_failed"
    assert r["content"] == "naive retry -> double charge"
    assert r["similarity"] == 0.91
    # No `id` / `session_id` leak into the guard-facing shape.
    assert set(r.keys()) == {"chunk_id", "chunk_type", "content", "similarity"}


async def test_inprocess_pipeline_fires_with_judge(monkeypatch):
    """End-to-end IN-PROCESS path with a fake DB match + fake judge (no HTTP):
    adapter -> guard_core -> fire, in OUR locked output contract."""
    async def fake_find_similar(repo, embedding, types, match_count, min_similarity=0.0):
        return [{
            "id": "abc",
            "content": "decision: use an idempotency-key guarded retry",
            "chunk_type": "decision",
            "session_id": "s1",
            "similarity": 0.93,
        }]

    monkeypatch.setattr(db, "find_similar", fake_find_similar)

    class FakeJudge:
        async def judge(self, candidate, chunk_content, chunk_type=""):
            return {"contradiction": True, "confidence": 0.9,
                    "reason": "repeats the no-idempotency-key dead-end"}

    guard = Guard(InProcessMemory(), FakeJudge())
    out = await guard.check("payments-svc", _CANDIDATE)
    assert out["fire"] is True
    ev = out["evidence"][0]
    assert ev["chunk_id"] == "abc"
    assert ev["similarity"] == 0.93
    assert ev["nli_score"] is None
