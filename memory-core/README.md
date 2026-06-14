# Mnemo — memory-core (Person B)

The linchpin component. A (proxy), C (guard), and D (UI/seed) all integrate against
the five endpoints below on `MEMORY_URL` (default `http://localhost:8090`). The proxy
**fails open**, so this server must never block a model call — every endpoint degrades
to a safe/empty response if the DB or models aren't up yet.

## Interface contract (locked — do not change shapes)

| Endpoint | Request | Response |
|---|---|---|
| `POST /recall` | `{repo, text}` | `{block}` — formatted memory string, may be `""` |
| `POST /capture` | `{repo, messages, answer, session_id?}` | `202` fire-and-forget (async extraction) |
| `POST /guard/check` | `{repo, text}` | `{fire, reason, evidence}` |
| `POST /find_similar` | `{repo, embedding, types?, max_matches}` | `{matches:[{id, content, chunk_type, session_id, similarity}]}` |
| `POST /embed` | `{text}` | `{embedding}` — 1536-d |
| `GET /health` | — | `{ok, db, embed_model, extract_model}` |

## Run it (two ways)

**Stub mode (zero deps, unblocks the team immediately)** — no DB, no models. `/embed`
uses a deterministic hash embedding; `/recall` returns `""`; `/capture` is a no-op 202;
`/find_similar` returns `[]`. Shapes are real:

```bash
cd memory-core
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app:app --host 0.0.0.0 --port 8090
```

**Full local mode** — real Postgres + pgvector:

```bash
make up        # docker compose up -d  (applies schema.sql on first boot)
make run       # uvicorn on :8090
make test      # python test_contract.py
```

Point at a native Postgres instead of Docker by editing `DATABASE_URL` in `.env`.

## Wiring the local models (GB10)

Both are OpenAI-compatible and optional — set when vLLM is up:

- `EMBED_BASE_URL` → real embeddings (e.g. `http://localhost:8001/v1`). Unset ⇒ hash fallback.
- `LOCAL_MODEL_URL` → extraction + guard judge (e.g. `http://localhost:8002/v1`). Unset ⇒ capture no-op.

## What's ported from cntxt (frozen params, do NOT re-tune)

- **Schema** `knowledge_chunks` — scope dimension is **`repo`** (replaces workspace/KB).
- **Embeddings** 1536-d.
- **Hybrid recall** — RRF `k=60`, top-K `8`, `min_vector_similarity=0.20` (only when no type filter).
- **Vector index** HNSW `m=16, ef_construction=64, vector_cosine_ops` — **never IVFFlat** (silently returns 0 on small data).
- **BM25** GIN on `content_tsv` (English).
- **Extraction** two-pass (Pass 1 structured, Pass 2 15–25 context), SPECIFICITY RULE.
- **Dedup** session-aware `0.95` within-session / `0.97` cross-session; topic_key conflict before similarity dedup.
- **Supersession** bi-temporal `valid_from/valid_to`, recall filters `status='active'`.
- Retrieve broadly — **no** chunk_type auto-filter (it regressed cntxt 66%→56%).

## Files

| File | Purpose |
|---|---|
| `schema.sql` | tables, indexes, `hybrid_recall`, `find_similar`, `supersede_chunk` |
| `app.py` | FastAPI server, the five endpoints |
| `db.py` | asyncpg pool + query helpers (fail-open) |
| `embeddings.py` | `/embed` — local server or hash fallback |
| `extraction.py` | two-pass capture + session-aware write-through |
| `jsonl_capture.py` | ambient watcher: reads `~/.claude/projects/**/*.jsonl`, derives repo from `cwd`, POSTs batches to `/capture` (strips thinking/tool noise) |
| `recall.py` | formats the injected memory block |
| `guard.py` | `/guard/check` baseline (Person C refines the two-stage detector) |
| `test_contract.py` | smoke test for all five endpoints |
