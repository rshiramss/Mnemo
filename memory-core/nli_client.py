"""Local NLI contradiction client (Person C, additive stage between 1 and 2).

A cross-encoder NLI model gives an *independent* contradiction signal that can
corroborate a borderline LLM-judge verdict. It runs fully locally (no network at
inference time) so it survives the "unplugged cable" demo condition once the
model is in the HuggingFace cache (see scripts/prefetch_nli_model.py).

DIRECTION (do not invert — this silently flips the signal):
    premise    = the EXISTING memory chunk's content (the established
                 fact / decision / tried-and-failed approach).
    hypothesis = the CANDIDATE text the agent is about to act on.
We ask: does the established memory CONTRADICT the candidate? A high
contradiction score means "the candidate conflicts with what we already know."

LABEL ORDER (verified, not assumed):
    The model config reports
        id2label = {0: 'contradiction', 1: 'entailment', 2: 'neutral'}
        label2id = {'contradiction': 0, 'entailment': 1, 'neutral': 2}
    Verified empirically with one hand-written contradiction pair (argmax -> 0)
    and one hand-written entailment pair (argmax -> 1) during the build; the
    config and the argmax agree unambiguously. We therefore hardcode index 0 as
    the contradiction logit. CrossEncoder.predict returns the 3 raw logits; we
    softmax them and take index 0 as the contradiction probability in [0, 1].

The real client loads the model exactly ONCE (via load(), called at app
startup — guard.py builds the shared Guard at import time, and the standalone
guard_app.py loads it from its lifespan hook — never per request) and runs the
blocking predict() in a worker thread so the event loop is not blocked.
"""
from __future__ import annotations

import asyncio
import math

import config

# Verified from the model's own id2label/label2id config AND confirmed by argmax
# on hand-written obvious pairs (see module docstring). If you swap NLI_MODEL_NAME
# to a model with a different label order, RE-RUN that verification and update
# this constant — getting it wrong silently inverts the contradiction signal.
CONTRADICTION_INDEX = 0


def _softmax(logits) -> list[float]:
    m = max(logits)
    exps = [math.exp(x - m) for x in logits]
    total = sum(exps) or 1.0
    return [e / total for e in exps]


class NLIClient:
    """Real cross-encoder NLI client. Lazy/explicit single load of the model."""

    def __init__(self, model_name: str | None = None):
        self.model_name = model_name or config.NLI_MODEL_NAME
        self._model = None  # populated by load()

    def load(self) -> None:
        """Load the CrossEncoder once. Call from app startup (lifespan), not
        per-request. Idempotent."""
        if self._model is not None:
            return
        # Imported lazily so importing this module (and the stub) never pulls in
        # torch/sentence-transformers unless the real model is actually used.
        from sentence_transformers import CrossEncoder
        self._model = CrossEncoder(self.model_name)

    def _predict_sync(self, premise: str, hypothesis: str) -> float:
        if self._model is None:
            self.load()
        logits = self._model.predict([(premise, hypothesis)])[0]
        probs = _softmax([float(x) for x in logits])
        return probs[CONTRADICTION_INDEX]

    async def contradiction_score(self, premise: str, hypothesis: str) -> float:
        """Probability in [0, 1] that `premise` contradicts `hypothesis`.

        premise = existing memory chunk content; hypothesis = candidate text.
        Runs the blocking model call in a worker thread (event loop stays free).
        """
        return await asyncio.to_thread(self._predict_sync, premise, hypothesis)


class StubNLIClient:
    """Deterministic, no-model-load test double (mirrors the FakeMemory/FakeJudge
    pattern used in the guard tests).

    Configure with either a fixed score, or a dict keyed by (premise, hypothesis)
    or by hypothesis alone. Records call count so tests can assert the real model
    was / was not consulted.
    """

    def __init__(self, default: float = 0.0, scores: dict | None = None):
        self.default = default
        self.scores = scores or {}
        self.calls = 0

    async def contradiction_score(self, premise: str, hypothesis: str) -> float:
        self.calls += 1
        if (premise, hypothesis) in self.scores:
            return self.scores[(premise, hypothesis)]
        if hypothesis in self.scores:
            return self.scores[hypothesis]
        return self.default
