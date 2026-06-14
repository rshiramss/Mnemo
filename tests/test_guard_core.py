"""Step 4 validation: full pipeline with mocked clients + rate limiter."""
import pytest

from guard.guard_core import Guard


class FakeMemory:
    def __init__(self, matches):
        self._matches = matches
        self.embed_calls = 0

    async def embed(self, text):
        self.embed_calls += 1
        return [0.0] * 1536

    async def find_similar(self, repo, embedding, types, max_matches):
        return self._matches


class FakeJudge:
    def __init__(self, verdict_by_chunk):
        self._verdicts = verdict_by_chunk
        self.calls = 0

    async def judge(self, candidate, chunk_content, chunk_type=""):
        self.calls += 1
        return self._verdicts[chunk_content]


def _match(chunk_id, content, sim, chunk_type="decision"):
    return {"chunk_id": chunk_id, "chunk_type": chunk_type,
            "content": content, "similarity": sim}


@pytest.mark.asyncio
async def test_a_no_candidates_above_sim_gate():
    mem = FakeMemory([_match("c1", "below", 0.5), _match("c2", "below2", 0.79)])
    judge = FakeJudge({})
    g = Guard(mem, judge)
    out = await g.check("repo", "text")
    assert out["fire"] is False
    assert judge.calls == 0  # judge never invoked
    assert out["evidence"] == []


@pytest.mark.asyncio
async def test_b_above_sim_but_low_confidence():
    mem = FakeMemory([_match("c1", "chunk", 0.92)])
    judge = FakeJudge({"chunk": {"contradiction": True, "confidence": 0.5,
                                 "reason": "maybe"}})
    g = Guard(mem, judge)
    out = await g.check("repo", "text")
    assert out["fire"] is False
    assert len(out["evidence"]) == 1  # near-miss retained
    assert out["evidence"][0]["judge_confidence"] == 0.5


@pytest.mark.asyncio
async def test_c_above_both_thresholds_fires():
    mem = FakeMemory([
        _match("c1", "noise", 0.85),
        _match("c2", "deadend", 0.95, "tried_and_failed"),
    ])
    judge = FakeJudge({
        "noise": {"contradiction": False, "confidence": 0.1, "reason": "n/a"},
        "deadend": {"contradiction": True, "confidence": 0.88, "reason": "double charge"},
    })
    g = Guard(mem, judge)
    out = await g.check("repo", "text")
    assert out["fire"] is True
    assert out["reason"] == "double charge"
    assert len(out["evidence"]) == 2
    fired = [e for e in out["evidence"] if e["chunk_id"] == "c2"][0]
    assert fired["similarity"] == 0.95
    assert fired["judge_confidence"] == 0.88


@pytest.mark.asyncio
async def test_d_rate_limit_blocks_second_fire():
    mem = FakeMemory([_match("c1", "deadend", 0.95, "tried_and_failed")])
    judge = FakeJudge({"deadend": {"contradiction": True, "confidence": 0.9,
                                   "reason": "boom"}})
    clock = {"t": 1000.0}
    g = Guard(mem, judge, time_fn=lambda: clock["t"])

    first = await g.check("repo", "text")
    assert first["fire"] is True

    clock["t"] += 30  # within RATE_LIMIT_SECS (60)
    second = await g.check("repo", "text")
    assert second["fire"] is False
    assert second["reason"] == "rate_limited"

    clock["t"] += 31  # now > 60s since first fire
    third = await g.check("repo", "text")
    assert third["fire"] is True

    # Different repo is independent.
    other = await g.check("other-repo", "text")
    assert other["fire"] is True
