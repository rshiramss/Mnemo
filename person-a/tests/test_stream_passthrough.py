"""Streaming passthrough, header validation, and model discovery."""

import httpx

from tests.conftest import sse_response

REPO_HEADER = {"X-Mnemo-Repo": "my-org/my-repo"}


def _no_memory_no_guard(handler_for_chat):
    """Wrap a chat handler with empty recall + non-firing guard + ok capture."""

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/recall"):
            return httpx.Response(200, json={"chunks": []})
        if path.endswith("/guard/check"):
            return httpx.Response(200, json={"fire": False})
        if path.endswith("/capture"):
            return httpx.Response(200, json={})
        if path.endswith("/chat/completions"):
            return handler_for_chat(request)
        return httpx.Response(404)

    return handler


def test_stream_relays_chunks_in_order(make_proxy):
    chat = lambda request: sse_response(
        {"id": "x", "model": "m", "choices": [{"delta": {"content": "Hello"}}]},
        {"id": "x", "model": "m", "choices": [{"delta": {"content": " world"}}]},
    )
    client = make_proxy(_no_memory_no_guard(chat))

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
    body = response.text
    assert "Hello" in body and " world" in body
    assert body.index("Hello") < body.index(" world")
    assert body.count("[DONE]") == 1


def test_missing_repo_header_returns_400(make_proxy):
    client = make_proxy(lambda request: httpx.Response(200))

    response = client.post(
        "/v1/chat/completions",
        json={"model": "m", "messages": [{"role": "user", "content": "hi"}]},
    )

    assert response.status_code == 400
    assert "X-Mnemo-Repo" in response.json()["detail"]


def test_models_passthrough(make_proxy):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"object": "list", "data": [{"id": "m"}]})
        return httpx.Response(404)

    client = make_proxy(handler)

    response = client.get("/v1/models")

    assert response.status_code == 200
    assert response.json()["data"][0]["id"] == "m"
