"""Step 2 validation: request shapes sent + responses parsed (respx-mocked)."""
import json

import httpx
import pytest
import respx

from guard.memory_client import MemoryClient

BASE = "http://memtest:8090"


@pytest.mark.asyncio
@respx.mock
async def test_embed_request_and_parse():
    route = respx.post(f"{BASE}/embed").mock(
        return_value=httpx.Response(200, json={"embedding": [0.1, 0.2, 0.3]})
    )
    client = MemoryClient(base_url=BASE)
    out = await client.embed("hello world")

    assert out == [0.1, 0.2, 0.3]
    assert route.called
    assert json.loads(route.calls.last.request.content) == {"text": "hello world"}


@pytest.mark.asyncio
@respx.mock
async def test_find_similar_request_and_parse():
    matches = [
        {"chunk_id": "c1", "chunk_type": "decision", "content": "x", "similarity": 0.91},
    ]
    route = respx.post(f"{BASE}/find_similar").mock(
        return_value=httpx.Response(200, json={"matches": matches})
    )
    client = MemoryClient(base_url=BASE)
    emb = [0.0] * 1536
    out = await client.find_similar("repo-a", emb, ["decision"], 8)

    assert out == matches
    sent = json.loads(route.calls.last.request.content)
    assert sent == {
        "repo": "repo-a",
        "embedding": emb,
        "types": ["decision"],
        "max_matches": 8,
    }
