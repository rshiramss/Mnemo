"""Step 3 validation for the NLI client.

Two layers:
  (a) Fast unit tests using the StubNLIClient (no model load).
  (b) One slow test that loads the REAL model to confirm the label order /
      contradiction index — marked so it can be deselected when offline-only or
      when sentence-transformers isn't installed.
"""
import math

import pytest

from guard.nli_client import CONTRADICTION_INDEX, StubNLIClient, _softmax


# ---- (a) Stub-based unit tests -------------------------------------------------

async def test_stub_default_score():
    nli = StubNLIClient(default=0.1)
    assert await nli.contradiction_score("premise", "hypothesis") == 0.1
    assert nli.calls == 1


async def test_stub_keyed_by_hypothesis():
    nli = StubNLIClient(default=0.0, scores={"retry without idempotency": 0.9})
    assert await nli.contradiction_score("any premise", "retry without idempotency") == 0.9
    assert await nli.contradiction_score("any premise", "something else") == 0.0


async def test_stub_keyed_by_pair():
    nli = StubNLIClient(scores={("p", "h"): 0.77})
    assert await nli.contradiction_score("p", "h") == 0.77


def test_softmax_normalizes():
    probs = _softmax([4.63, -3.47, -1.17])
    assert math.isclose(sum(probs), 1.0, rel_tol=1e-9)
    assert probs[0] > probs[1] and probs[0] > probs[2]  # contradiction dominates


# ---- (b) Real-model label-order verification (slow) ----------------------------

@pytest.mark.slow
def test_real_model_contradiction_index():
    """Confirm CONTRADICTION_INDEX is correct against the real model using one
    obvious-contradiction pair and one obvious-entailment pair. If this is ever
    ambiguous, STOP — do not guess the index."""
    pytest.importorskip("sentence_transformers")
    from sentence_transformers import CrossEncoder

    from guard import config

    model = CrossEncoder(config.NLI_MODEL_NAME)
    id2label = model.model.config.id2label
    assert id2label[CONTRADICTION_INDEX] == "contradiction", id2label

    contra = model.predict([
        ("The server must never retry the payment.",
         "We retry the payment automatically.")])[0]
    entail = model.predict([
        ("The server retries the payment.",
         "The payment is retried by the server.")])[0]
    assert int(max(range(len(contra)), key=lambda i: contra[i])) == CONTRADICTION_INDEX
    assert int(max(range(len(entail)), key=lambda i: entail[i])) != CONTRADICTION_INDEX
