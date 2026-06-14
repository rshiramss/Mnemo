"""Shared test fixtures.

Each test installs a fake upstream by replacing the app's shared httpx client
with one backed by httpx.MockTransport. The handler routes by URL path to
stand in for vLLM, Person B, and Person C. We deliberately do NOT enter the
TestClient as a context manager, so the real lifespan client is never created.
"""

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def make_proxy():
    def _make(handler) -> TestClient:
        app.state.http_client = httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        )
        return TestClient(app)

    return _make


def sse_stream(*chunks: dict) -> str:
    """Build an OpenAI SSE body from chunk dicts, terminated with [DONE]."""
    body = "".join(f"data: {json.dumps(chunk)}\n\n" for chunk in chunks)
    return body + "data: [DONE]\n\n"


def sse_response(*chunks: dict) -> httpx.Response:
    return httpx.Response(
        200,
        text=sse_stream(*chunks),
        headers={"content-type": "text/event-stream"},
    )
