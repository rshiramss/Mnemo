"""Step 3 validation: judge parsing for clean JSON and markdown-fenced JSON."""
import json

import httpx
import pytest
import respx

from guard.judge_client import JudgeClient

BASE = "http://judgetest:8001/v1"


def _completion(content: str) -> httpx.Response:
    return httpx.Response(200, json={
        "choices": [{"message": {"role": "assistant", "content": content}}]
    })


@pytest.mark.asyncio
@respx.mock
async def test_clean_json():
    respx.post(f"{BASE}/chat/completions").mock(return_value=_completion(
        '{"contradiction": true, "confidence": 0.85, "reason": "double charge"}'
    ))
    out = await JudgeClient(base_url=BASE).judge("cand", "chunk", "decision")
    assert out == {"contradiction": True, "confidence": 0.85, "reason": "double charge"}


@pytest.mark.asyncio
@respx.mock
async def test_markdown_fenced_json():
    fenced = (
        "Sure, here is my analysis:\n```json\n"
        '{"contradiction": false, "confidence": 0.2, "reason": "unrelated"}\n'
        "```\nHope that helps!"
    )
    respx.post(f"{BASE}/chat/completions").mock(return_value=_completion(fenced))
    out = await JudgeClient(base_url=BASE).judge("cand", "chunk")
    assert out["contradiction"] is False
    assert out["confidence"] == 0.2
    assert out["reason"] == "unrelated"


@pytest.mark.asyncio
@respx.mock
async def test_request_shape():
    route = respx.post(f"{BASE}/chat/completions").mock(return_value=_completion(
        '{"contradiction": false, "confidence": 0.0, "reason": ""}'
    ))
    await JudgeClient(base_url=BASE).judge("CAND_TXT", "CHUNK_TXT", "tried_and_failed")
    sent = json.loads(route.calls.last.request.content)
    assert sent["temperature"] == 0
    assert len(sent["messages"]) == 2
    user_msg = sent["messages"][1]["content"]
    assert "CAND_TXT" in user_msg and "CHUNK_TXT" in user_msg
