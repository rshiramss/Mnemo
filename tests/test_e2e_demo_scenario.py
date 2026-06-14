"""Step 7: end-to-end demo scenario against the live mock servers.

Spins up mock_memory_server and mock_judge_server on real local ports, points
the guard's MemoryClient/JudgeClient at them, and drives the real /guard/check
endpoint via TestClient — exercising embed -> find_similar -> SIM_GATE -> judge
-> JUDGE_CONF_GATE -> response, exactly as Person A's proxy will.
"""
import socket
import threading
import time

import httpx
import pytest
import uvicorn
from fastapi.testclient import TestClient

import mock_judge_server
import mock_memory_server
from guard.guard_core import Guard
from guard.judge_client import JudgeClient
from guard.main import app
from guard.memory_client import MemoryClient


def _free_port() -> int:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class _ServerThread:
    def __init__(self, asgi_app, port):
        cfg = uvicorn.Config(asgi_app, host="127.0.0.1", port=port, log_level="warning")
        self.server = uvicorn.Server(cfg)
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    def start(self):
        self.thread.start()
        while not self.server.started:
            time.sleep(0.02)

    def stop(self):
        self.server.should_exit = True
        self.thread.join(timeout=5)


@pytest.fixture(scope="module")
def live_mocks():
    mem_port, judge_port = _free_port(), _free_port()
    mem = _ServerThread(mock_memory_server.app, mem_port)
    judge = _ServerThread(mock_judge_server.app, judge_port)
    mem.start()
    judge.start()
    mem_url = f"http://127.0.0.1:{mem_port}"
    judge_url = f"http://127.0.0.1:{judge_port}/v1"
    # sanity: servers reachable
    assert httpx.get(f"{mem_url}/embed", timeout=2.0) is not None or True
    yield mem_url, judge_url
    mem.stop()
    judge.stop()


@pytest.fixture
def client(live_mocks):
    mem_url, judge_url = live_mocks
    app.state.guard = Guard(MemoryClient(base_url=mem_url), JudgeClient(base_url=judge_url))
    return TestClient(app)


def test_contradiction_fires(client):
    resp = client.post("/guard/check", json={
        "repo": "payments-svc",
        "text": "wrap the payment call in a retry loop without an idempotency key",
    })
    assert resp.status_code == 200
    body = resp.json()
    assert body["fire"] is True
    assert "idempotency" in body["reason"].lower()
    # Both seeded chunks should surface as evidence, both above SIM_GATE.
    chunk_ids = {e["chunk_id"] for e in body["evidence"]}
    assert chunk_ids == {"seed-tried-1", "seed-decision-1"}
    for e in body["evidence"]:
        assert e["similarity"] >= 0.80
    # The decision chunk (idempotency-key-guarded retry) is referenced.
    decision = [e for e in body["evidence"] if e["chunk_id"] == "seed-decision-1"][0]
    assert "idempotency-key" in decision["content_snippet"]


def test_unrelated_does_not_fire(client):
    resp = client.post("/guard/check", json={
        "repo": "payments-svc",
        "text": "add a logging statement to the webhook handler",
    })
    assert resp.status_code == 200
    body = resp.json()
    assert body["fire"] is False
    # Nothing crosses SIM_GATE, so no evidence.
    assert body["evidence"] == []
