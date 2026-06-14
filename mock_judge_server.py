# TEMPORARY MOCK — replace by pointing MEMORY_URL / LOCAL_MODEL_URL at the real
# services once Person B / the GB10 local model is available. Not part of the
# guard deliverable.
"""Stand-in for the GB10 local LLM judge (OpenAI-compatible).

/v1/chat/completions applies simple keyword logic to the prompt so the
end-to-end test is deterministic: if the candidate describes retrying a
payment WITHOUT idempotency (matching the tried_and_failed dead-end), return
contradiction=true at ~0.85 confidence; otherwise contradiction=false at ~0.2.
"""
from __future__ import annotations

import json
import os

from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="MOCK local judge")


class ChatCompletionRequest(BaseModel):
    model: str | None = None
    messages: list[dict]
    temperature: float | None = None


def _decide(prompt: str) -> dict:
    p = prompt.lower()
    mentions_retry = "retry" in p
    mentions_payment = "payment" in p or "charge" in p
    # "without an idempotency key" / "not idempotent" style language.
    lacks_idempotency = (
        "without" in p and "idempoten" in p
    ) or "not idempotent" in p or "no idempotency" in p
    if mentions_retry and mentions_payment and lacks_idempotency:
        return {
            "contradiction": True,
            "confidence": 0.85,
            "reason": ("Candidate retries the payment call without an "
                       "idempotency key, repeating the prior tried_and_failed "
                       "dead-end (double-charges); the recorded decision is an "
                       "idempotency-key-guarded retry."),
        }
    return {
        "contradiction": False,
        "confidence": 0.2,
        "reason": "No contradiction with the prior memory detected.",
    }


@app.post("/v1/chat/completions")
async def chat_completions(req: ChatCompletionRequest) -> dict:
    prompt = "\n".join(m.get("content", "") for m in req.messages)
    verdict = _decide(prompt)
    return {
        "id": "mock-judge-1",
        "object": "chat.completion",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": json.dumps(verdict)},
                "finish_reason": "stop",
            }
        ],
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8001")))
