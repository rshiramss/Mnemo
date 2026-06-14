"""Step 4 validation: the MERGED /guard/check endpoint in B's app.py.

This drives the REAL integrated route (app.py -> guard.guard_check -> guard_core)
with the downstream Guard swapped for fakes, and asserts OUR locked output
contract is what the endpoint emits. The route lives in B's app.py (per B's
instruction); only its internals (guard.py) were replaced.
"""
import guard as guard_module
from fastapi.testclient import TestClient

from app import app
from guard_core import Guard


class FakeMemory:
    def __init__(self, matches):
        self._matches = matches

    async def embed(self, text):
        return [0.0] * 1536

    async def find_similar(self, repo, embedding, types, max_matches):
        return self._matches


class FakeJudge:
    def __init__(self, verdict):
        self._verdict = verdict

    async def judge(self, candidate, chunk_content, chunk_type=""):
        return self._verdict


def test_check_fire_contract():
    matches = [{"chunk_id": "c2", "chunk_type": "tried_and_failed",
                "content": "naive retry -> double charge", "similarity": 0.95}]
    guard_module._guard = Guard(
        FakeMemory(matches),
        FakeJudge({"contradiction": True, "confidence": 0.88, "reason": "double charge"}),
    )
    client = TestClient(app)
    resp = client.post("/guard/check", json={"repo": "r", "text": "retry payment"})
    assert resp.status_code == 200
    body = resp.json()
    assert set(body.keys()) == {"fire", "reason", "evidence"}
    assert body["fire"] is True
    assert body["reason"] == "double charge"
    ev = body["evidence"][0]
    assert set(ev.keys()) == {
        "chunk_id", "chunk_type", "content_snippet",
        "similarity", "judge_confidence", "judge_reason",
        "nli_score",  # additive contract field (Person C / NLI stage)
    }
    assert ev["chunk_id"] == "c2"
    # Judge cleared the gate on its own (0.88 >= 0.70) -> NLI not consulted.
    assert ev["nli_score"] is None


def test_check_no_fire_contract():
    guard_module._guard = Guard(FakeMemory([]), FakeJudge({}))
    client = TestClient(app)
    resp = client.post("/guard/check", json={"repo": "r", "text": "hello"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["fire"] is False
    assert body["reason"] == ""
    assert body["evidence"] == []
