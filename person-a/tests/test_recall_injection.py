"""Recall injection and graceful degradation when Person B is down."""

import json

import httpx

from tests.conftest import sse_response

REPO_HEADER = {"X-Mnemo-Repo": "my-org/my-repo"}
MEMORY_TEXT = "the API key rotates monthly"


def test_recall_injects_system_message(make_proxy):
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/recall"):
            return httpx.Response(
                200, json={"chunks": [{"text": MEMORY_TEXT, "score": 0.9}]}
            )
        if path.endswith("/chat/completions"):
            captured["body"] = json.loads(request.content)
            return sse_response({"choices": [{"delta": {"content": "ok"}}]})
        return httpx.Response(200, json={"fire": False})

    client = make_proxy(handler)
    client.post(
        "/v1/chat/completions",
        headers=REPO_HEADER,
        json={
            "model": "m",
            "stream": True,
            "messages": [{"role": "user", "content": "what is the key policy"}],
        },
    )

    messages = captured["body"]["messages"]
    assert messages[0]["role"] == "system"
    assert MEMORY_TEXT in messages[0]["content"]
    assert messages[1]["role"] == "user"


def test_recall_failure_still_forwards(make_proxy):
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/recall"):
            return httpx.Response(503)
        if path.endswith("/chat/completions"):
            captured["body"] = json.loads(request.content)
            return sse_response({"choices": [{"delta": {"content": "ok"}}]})
        return httpx.Response(200, json={"fire": False})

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

    assert response.status_code == 200
    # No memory => no system message injected; original messages forwarded as-is.
    assert captured["body"]["messages"][0]["role"] == "user"
