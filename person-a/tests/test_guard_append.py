"""Guard append (streaming + non-streaming) and the capture contract."""

import asyncio
import json

import httpx

from app.config import get_settings
from app.services.capture import _capture
from tests.conftest import sse_response

REPO_HEADER = {"X-Mnemo-Repo": "my-org/my-repo"}
FIRING_GUARD = {
    "fire": True,
    "reason": "leaked secret",
    "evidence": [
        {
            "chunk_id": "seed-1",
            "chunk_type": "tried_and_failed",
            "content_snippet": "sk-123",
            "similarity": 0.94,
            "judge_confidence": 0.85,
        }
    ],
}


def test_guard_append_streaming(make_proxy):
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/recall"):
            return httpx.Response(200, json={"block": ""})
        if path.endswith("/chat/completions"):
            return sse_response(
                {"id": "x", "model": "m", "choices": [{"delta": {"content": "answer"}}]}
            )
        if path.endswith("/guard/check"):
            return httpx.Response(200, json=FIRING_GUARD)
        return httpx.Response(200, json={})

    client = make_proxy(handler)
    response = client.post(
        "/v1/chat/completions",
        headers=REPO_HEADER,
        json={
            "model": "m",
            "stream": True,
            "messages": [{"role": "user", "content": "hi"}],
        },
    )

    body = response.text
    assert "Guardrail" in body and "leaked secret" in body
    assert body.index("answer") < body.index("Guardrail")  # warning after content
    assert body.count("[DONE]") == 1


def test_non_stream_guard_append(make_proxy):
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/recall"):
            return httpx.Response(200, json={"block": ""})
        if path.endswith("/chat/completions"):
            return httpx.Response(
                200,
                json={
                    "choices": [
                        {"message": {"role": "assistant", "content": "the answer"}}
                    ]
                },
            )
        if path.endswith("/guard/check"):
            return httpx.Response(200, json=FIRING_GUARD)
        return httpx.Response(200, json={})

    client = make_proxy(handler)
    response = client.post(
        "/v1/chat/completions",
        headers=REPO_HEADER,
        json={
            "model": "m",
            "stream": False,
            "messages": [{"role": "user", "content": "hi"}],
        },
    )

    content = response.json()["choices"][0]["message"]["content"]
    assert content.startswith("the answer")
    assert "Guardrail" in content


def test_capture_sends_original_messages_and_answer():
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/capture"):
            captured["body"] = json.loads(request.content)
            return httpx.Response(200, json={})
        return httpx.Response(404)

    async def run() -> None:
        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        await _capture(
            client,
            get_settings(),
            "my-org/my-repo",
            [{"role": "user", "content": "hi"}],
            "the answer",
        )
        await client.aclose()

    asyncio.run(run())

    assert captured["body"]["repo"] == "my-org/my-repo"
    assert captured["body"]["answer"] == "the answer"
    assert captured["body"]["messages"][0]["content"] == "hi"
