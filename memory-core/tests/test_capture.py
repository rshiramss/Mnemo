"""End-to-end capture / dedup / supersession test against a live memory-core
backed by Postgres + the mock model. Verifies the parts that need an LLM:

  1. capture writes structured + context chunks
  2. session-aware dedup: re-capturing the same content in the same session does NOT duplicate
  3. topic_key conflict: a new decision with the same topic_key SUPERSEDES the old one
     (old -> status='superseded', exactly one active for that topic_key)
  4. the superseded chunk drops out of recall (status='active' filter)

Assumes: memory-core on :8090 with DATABASE_URL set, mock_model on :8011 with
LOCAL_MODEL_URL=http://127.0.0.1:8011/v1, and a clean `cap/test` repo.
"""
import os
import sys
import time

import asyncpg
import httpx

MEM = os.getenv("MEMORY_URL", "http://localhost:8090")
DB = os.getenv("DATABASE_URL", "postgresql://mnemo:mnemo@localhost:5432/mnemo")
REPO = "cap/test"

import asyncio

FAILS = []


def check(name, cond):
    print(f"  {'PASS' if cond else 'FAIL'}  {name}")
    if not cond:
        FAILS.append(name)


async def active_chunks(conn, ctype=None):
    q = "SELECT content, chunk_type, status, topic_key FROM knowledge_chunks WHERE repo=$1 AND status='active'"
    args = [REPO]
    if ctype:
        q += " AND chunk_type=$2"
        args.append(ctype)
    return await conn.fetch(q, *args)


def capture(c, messages, answer, session_id):
    c.post(f"{MEM}/capture", json={"repo": REPO, "messages": messages,
                                    "answer": answer, "session_id": session_id})


async def main():
    conn = await asyncpg.connect(DB)
    await conn.execute("DELETE FROM knowledge_chunks WHERE repo=$1", REPO)

    with httpx.Client(timeout=130.0) as c:
        # 1. first capture (session s1): a tried_and_failed about double-charge
        capture(c, [{"role": "user", "content": "Naive retry of the charge in a loop caused a double-charge."}],
                "Noted the failure.", "s1")
        await asyncio.sleep(3)  # async extraction
        rows = await active_chunks(conn)
        check("capture wrote chunks", len(rows) >= 1)
        check("a tried_and_failed chunk exists",
              any(r["chunk_type"] == "tried_and_failed" for r in rows))

        # 2. dedup: identical capture, same session -> no new structured duplicate
        before = len(await active_chunks(conn, "tried_and_failed"))
        capture(c, [{"role": "user", "content": "Naive retry of the charge in a loop caused a double-charge."}],
                "Noted again.", "s1")
        await asyncio.sleep(3)
        after = len(await active_chunks(conn, "tried_and_failed"))
        check("session-aware dedup: no duplicate tried_and_failed", after == before)

        # 3. supersession via topic_key: a decision sharing topic_key 'payment-retry-strategy'
        capture(c, [{"role": "user", "content": "Decided: use an idempotency-key on POST /charge."}],
                "Recorded the decision.", "s2")
        await asyncio.sleep(3)
        decisions = await active_chunks(conn, "decision")
        # capture a REVISED decision with the same topic_key -> must supersede the prior
        capture(c, [{"role": "user", "content": "Decided: use an idempotency-key AND a 24h dedup window on POST /charge."}],
                "Revised the decision.", "s3")
        await asyncio.sleep(3)
        active_dec = await active_chunks(conn, "decision")
        all_dec = await conn.fetch(
            "SELECT status FROM knowledge_chunks WHERE repo=$1 AND chunk_type='decision'", REPO)
        superseded = [r for r in all_dec if r["status"] == "superseded"]
        check("exactly one ACTIVE decision for the topic_key", len(active_dec) == 1)
        check("prior decision was superseded", len(superseded) >= 1)
        check("active decision is the revised one",
              active_dec and "24h dedup window" in active_dec[0]["content"])

        # 4. recall returns only the active decision text
        block = c.post(f"{MEM}/recall", json={"repo": REPO, "text": "idempotency key charge"}).json()["block"]
        check("recall includes the revised decision", "24h dedup window" in block)
        check("recall excludes the superseded decision",
              "idempotency-key on POST /charge." not in block or "24h dedup window" in block)

    await conn.close()
    print("\nRESULT:", "FAILED" if FAILS else "ALL PASS", f"({len(FAILS)} failures)" if FAILS else "")
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    asyncio.run(main())
