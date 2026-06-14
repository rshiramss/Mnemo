"""Minimal fake vLLM (OpenAI-compatible) for the Mnemo integration smoke test.

Stands in for the GB10 vLLM so we can prove the proxy <-> memory-core wiring end
to end without a GPU. Returns a fixed answer; supports stream + non-stream. NOT
part of the deliverable — only used by scripts/integration_smoke.sh.
"""
import json

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse

app = FastAPI()

ANSWER = "retry the payment call in a loop"  # echoes the guard demo scenario


@app.get("/v1/models")
async def models():
    return {"object": "list", "data": [{"id": "fake-model", "object": "model"}]}


@app.post("/v1/chat/completions")
async def chat(request: Request):
    body = await request.json()
    # Echo how many system messages arrived so the test can see recall injection.
    injected = [m for m in body.get("messages", []) if m.get("role") == "system"]
    answer = ANSWER + (f" [saw {len(injected)} system msg]" if injected else "")

    if body.get("stream"):
        async def gen():
            chunk = {"id": "fake-1", "model": "fake-model",
                     "choices": [{"delta": {"content": answer}}]}
            yield f"data: {json.dumps(chunk)}\n\n".encode()
            yield b"data: [DONE]\n\n"
        return StreamingResponse(gen(), media_type="text/event-stream")

    return JSONResponse({
        "id": "fake-1", "model": "fake-model",
        "choices": [{"message": {"role": "assistant", "content": answer},
                     "finish_reason": "stop"}],
    })
