"""Step 4 validation: the additive NLI corroboration fire rule.

All four combinations of the new rule, using the StubNLIClient (no model load),
plus the ENABLE_NLI=false passthrough that reproduces the old two-stage behavior.

  JUDGE_CONF_GATE  = 0.70   (judge alone fires at/above this)
  JUDGE_CONF_FLOOR = 0.50   (NLI corroboration only counts at/above this)
  NLI_CONTRADICTION_GATE = 0.70
"""
import importlib

import pytest

from guard import config
from guard.guard_core import Guard
from guard.nli_client import StubNLIClient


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


def _match(content, sim=0.95, chunk_id="c1", chunk_type="tried_and_failed"):
    return {"chunk_id": chunk_id, "chunk_type": chunk_type,
            "content": content, "similarity": sim}


@pytest.fixture(autouse=True)
def _fresh_config(monkeypatch):
    """Exercise the NLI-on path explicitly (ENABLE_NLI=true), independent of the
    shipped default — which is now false (see NLI_COMPARISON.md). Tests that need
    NLI off override ENABLE_NLI=false themselves."""
    for k in ("JUDGE_CONF_GATE", "JUDGE_CONF_FLOOR", "NLI_CONTRADICTION_GATE"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("ENABLE_NLI", "true")
    importlib.reload(config)
    yield
    monkeypatch.delenv("ENABLE_NLI", raising=False)
    importlib.reload(config)


# (a) Judge alone clears JUDGE_CONF_GATE -> fires, NLI never called.
async def test_a_judge_clears_gate_nli_not_called():
    nli = StubNLIClient(default=0.99)  # high, but must be ignored
    g = Guard(FakeMemory([_match("dead end")]),
              FakeJudge({"contradiction": True, "confidence": 0.85, "reason": "boom"}),
              nli_client=nli)
    out = await g.check("repo", "candidate")
    assert out["fire"] is True
    assert nli.calls == 0  # judge decided; NLI not consulted
    assert out["evidence"][0]["nli_score"] is None


# (b) Borderline judge + NLI >= gate -> fires.
async def test_b_borderline_nli_corroborates_fires():
    nli = StubNLIClient(default=0.80)
    g = Guard(FakeMemory([_match("dead end")]),
              FakeJudge({"contradiction": True, "confidence": 0.60, "reason": "maybe"}),
              nli_client=nli)
    out = await g.check("repo", "candidate")
    assert out["fire"] is True
    assert nli.calls == 1
    assert out["evidence"][0]["nli_score"] == 0.80


# (c) Borderline judge + NLI < gate -> no fire (but NLI was consulted & recorded).
async def test_c_borderline_nli_below_gate_no_fire():
    nli = StubNLIClient(default=0.40)
    g = Guard(FakeMemory([_match("dead end")]),
              FakeJudge({"contradiction": True, "confidence": 0.60, "reason": "maybe"}),
              nli_client=nli)
    out = await g.check("repo", "candidate")
    assert out["fire"] is False
    assert nli.calls == 1
    assert out["evidence"][0]["nli_score"] == 0.40


# (d) Judge below floor -> no fire regardless of NLI; NLI not even consulted.
async def test_d_below_floor_no_fire_nli_not_called():
    nli = StubNLIClient(default=0.99)
    g = Guard(FakeMemory([_match("dead end")]),
              FakeJudge({"contradiction": True, "confidence": 0.30, "reason": "weak"}),
              nli_client=nli)
    out = await g.check("repo", "candidate")
    assert out["fire"] is False
    assert nli.calls == 0  # below floor short-circuits before NLI
    assert out["evidence"][0]["nli_score"] is None


# ENABLE_NLI=false reproduces old behavior: case (b) becomes a no-fire.
async def test_enable_nli_false_reproduces_old_behavior(monkeypatch):
    monkeypatch.setenv("ENABLE_NLI", "false")
    importlib.reload(config)
    nli = StubNLIClient(default=0.99)  # would corroborate if NLI were on
    g = Guard(FakeMemory([_match("dead end")]),
              FakeJudge({"contradiction": True, "confidence": 0.60, "reason": "maybe"}),
              nli_client=nli)
    out = await g.check("repo", "candidate")
    assert out["fire"] is False          # same input as (b), now no fire
    assert nli.calls == 0                 # NLI client never touched
    assert out["evidence"][0]["nli_score"] is None


# No nli_client injected at all also reproduces old behavior on case (b).
async def test_no_nli_client_reproduces_old_behavior():
    g = Guard(FakeMemory([_match("dead end")]),
              FakeJudge({"contradiction": True, "confidence": 0.60, "reason": "maybe"}))
    out = await g.check("repo", "candidate")
    assert out["fire"] is False
    assert out["evidence"][0]["nli_score"] is None
