"""Seed the demo chunks into the live DB, embedded with the CONFIGURED embedder.

Loads tests/fixtures/seed_chunks.json and inserts each row into knowledge_chunks
under the demo repo, embedding the content with whatever embeddings.embed is
wired to (real EMBED_BASE_URL on the Spark, or the hash fallback in dev). Run it
AFTER the schema is applied and AFTER EMBED_BASE_URL is pointed at the real
model, so the stored vectors match what /recall and /guard/check will query.

Usage:
    python scripts/seed_demo.py [repo]      # repo defaults to "payments-svc"

Idempotent enough for a demo: re-running inserts fresh rows (source_type='seed'),
so wipe the repo first if you want exactly one copy:
    psql "$DATABASE_URL" -c "DELETE FROM knowledge_chunks WHERE source_type='seed';"
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

# scripts/ lives under memory-core/; import the top-level modules from there.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
import db  # noqa: E402
from embeddings import embed  # noqa: E402

FIXTURE = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "seed_chunks.json"
DEFAULT_REPO = "payments-svc"


async def main(repo: str) -> int:
    chunks = json.loads(FIXTURE.read_text())
    await db.connect()
    if not db.is_up():
        print(f"[seed] DATABASE_URL not reachable: {config.DATABASE_URL}", file=sys.stderr)
        return 1

    embedder = config.EMBED_BASE_URL or "hash-fallback (NOT semantic — set EMBED_BASE_URL for the real demo)"
    print(f"[seed] repo={repo} embedder={embedder} dim={config.EMBED_DIM}")

    inserted = 0
    for c in chunks:
        vec = await embed(c["content"])
        chunk_id = await db.insert_chunk(
            repo,
            c["content"],
            c["chunk_type"],
            vec,
            topic_key=c.get("topic_key"),
            source_type="seed",
            created_by="seed_demo",
        )
        print(f"  + {c['chunk_type']:<16} {c['content'][:60]!r} -> {chunk_id}")
        inserted += 1

    await db.disconnect()
    print(f"[seed] done: {inserted} chunk(s) into repo={repo}")
    return 0


if __name__ == "__main__":
    repo = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_REPO
    raise SystemExit(asyncio.run(main(repo)))
