"""Smoke test for the memory-core interface contract. Run against a live server:

    python test_contract.py            # hits http://localhost:8090
    MEMORY_URL=http://host:8090 python test_contract.py

Exercises all five endpoints + /health. Passes even in stub mode (no DB / no model):
asserts the response SHAPES the rest of the team codes against.
"""
import os
import sys

import httpx

BASE = os.getenv("MEMORY_URL", "http://localhost:8090")


def check(name, cond):
    print(f"  {'PASS' if cond else 'FAIL'}  {name}")
    if not cond:
        check.failed = True


check.failed = False


def main():
    with httpx.Client(base_url=BASE, timeout=130.0) as c:
        h = c.get("/health").json()
        print(f"health: {h}")

        # /embed -> 1536-d vector
        emb = c.post("/embed", json={"text": "idempotency key on POST /charge"}).json()["embedding"]
        check("/embed returns 1536-d", len(emb) == 1536)
        check("/embed is deterministic",
              c.post("/embed", json={"text": "idempotency key on POST /charge"}).json()["embedding"] == emb)

        # /find_similar -> {matches:[...]}
        fs = c.post("/find_similar", json={
            "repo": "demo/payments", "embedding": emb,
            "types": ["decision", "tried_and_failed"], "max_matches": 8}).json()
        check("/find_similar returns matches list", isinstance(fs.get("matches"), list))

        # /recall -> {block}
        rc = c.post("/recall", json={"repo": "demo/payments", "text": "how to retry charges"}).json()
        check("/recall returns block string", isinstance(rc.get("block"), str))

        # /guard/check -> {fire, reason, evidence}
        g = c.post("/guard/check", json={
            "repo": "demo/payments", "text": "just retry the charge in a loop"}).json()
        check("/guard/check shape", set(["fire", "reason", "evidence"]).issubset(g.keys()))
        check("/guard fire is bool", isinstance(g["fire"], bool))

        # /capture -> 202 fire-and-forget
        cap = c.post("/capture", json={
            "repo": "demo/payments",
            "messages": [{"role": "user", "content": "we hit a double-charge when retrying naively"}],
            "answer": "Decided to use an idempotency key on POST /charge.",
            "session_id": "s1"})
        check("/capture accepts (202)", cap.status_code == 202)

    print("\nRESULT:", "FAILED" if check.failed else "ALL PASS")
    sys.exit(1 if check.failed else 0)


if __name__ == "__main__":
    main()
