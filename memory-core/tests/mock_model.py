"""Tiny OpenAI-compatible mock model for testing the capture + guard pipeline
without the GB10. Deterministic, content-driven so dedup/supersession are exercisable.

  POST /v1/chat/completions -> {"choices":[{"message":{"content": <json string>}}]}

Routes on the system prompt:
  - Pass 1 ("durable engineering memory") -> structured chunk derived from the transcript
  - Pass 2 ("CONTEXT chunks")             -> one context chunk
  - Guard judge ("guard")                 -> fire iff transcript mentions a known dead-end

Run:  uvicorn tests.mock_model:app --port 8011    (then LOCAL_MODEL_URL=http://127.0.0.1:8011/v1)
"""
import json
from fastapi import FastAPI, Request

app = FastAPI()


def _last_user(messages):
    for m in reversed(messages):
        if m.get("role") == "user":
            return m.get("content", "")
    return ""


@app.post("/v1/chat/completions")
async def chat(req: Request):
    body = await req.json()
    system = (body["messages"][0]["content"] or "").lower()
    user = _last_user(body["messages"])
    low = user.lower()

    if "guard" in system:
        fire = ("double-charge" in low or "retry the charge in a loop" in low)
        payload = {"fire": fire, "confidence": 0.9 if fire else 0.1,
                   "reason": "repeats the naive-retry double-charge dead-end" if fire else ""}

    elif "context chunks" in system:
        payload = {"chunks": [
            {"content": f"Context: discussion around — {user[:80]}", "topic_tags": ["context"]}
        ]}

    else:  # Pass 1 structured
        if "double-charge" in low or "double charge" in low or "failed" in low:
            ctype = "tried_and_failed"
        elif "decid" in low or "use an" in low or "use the" in low:
            ctype = "decision"
        else:
            ctype = "finding"
        topic_key = "payment-retry-strategy" if "charge" in low else None
        payload = {"chunks": [
            {"content": user.strip(), "chunk_type": ctype,
             "topic_tags": ["payments"], "topic_key": topic_key}
        ]}

    content = json.dumps(payload)
    return {"choices": [{"message": {"role": "assistant", "content": content}}]}
