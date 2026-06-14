# Spark (GB10) Setup — turning on the real demo

The integration is **done and verified**. The proxy, memory-core, and the guard
talk to each other correctly and fail open on every hop (see `README.md`). What's
left is purely environment + data on the Spark box. Follow these steps in order;
step 6 is the go/no-go.

Everything below is `cd`-relative to the repo root.

---

## 0. Prerequisites

- Postgres 16 + **pgvector** reachable (the repo ships `memory-core/docker-compose.yml`).
- The Spark's local **vLLM** serving, OpenAI-compatible, with **two** capabilities:
  - a **chat** model  (used by capture extraction + the guard judge)
  - an **embeddings** model  (used by recall + guard stage-1 similarity)
  - These can be one endpoint or two — you just need the base URLs.

```bash
cd memory-core && docker compose up -d   # if using the bundled Postgres
```

---

## 1. ⚠ Reconcile the embedding dimension (the one real gotcha)

`EMBED_DIM` is **frozen at 1536** and the DB vector column is sized to it. If the
Spark's embedding model outputs a different dimension, recall/guard will error on
every insert/query. Check the model's output dim first:

- **If it outputs 1536** → nothing to do.
- **If it outputs something else (e.g. 768, 1024)** → change it in **3 places**,
  all to the same number, *before* applying the schema:
  1. `memory-core/config.py` → `EMBED_DIM` default (or set env `EMBED_DIM`)
  2. `memory-core/schema.sql` → `embedding vector(1536)` on the column
  3. `memory-core/schema.sql` → the two `vector(1536)` args in the
     `find_similar(...)` and `hybrid_recall(...)` function signatures

`embeddings.embed()` already asserts the returned dim matches `EMBED_DIM` and
fails open to the hash fallback on mismatch — so a wrong dim shows up as "recall
is empty", not a crash. Get this right and that whole class of bug disappears.

---

## 2. Apply the schema

```bash
psql "$DATABASE_URL" -f memory-core/schema.sql
# DATABASE_URL default: postgresql://mnemo:mnemo@localhost:5432/mnemo
```

---

## 3. Point the env at the real models

**memory-core** (`memory-core/.env`, copy from `.env.example`):

| Var | Set to | Why |
|-----|--------|-----|
| `EMBED_BASE_URL`  | Spark embeddings endpoint, incl. `/v1` | turns on real recall + guard stage-1 |
| `EMBED_MODEL`     | served embedding model id | |
| `EMBED_DIM`       | must equal the model's output dim (see step 1) | |
| `LOCAL_MODEL_URL` | Spark vLLM chat endpoint, incl. `/v1` | turns on capture extraction + guard judge |
| `LOCAL_MODEL`     | served chat model id | |
| `DATABASE_URL`    | the Postgres URL | |

**proxy** (`person-a/.env`): defaults already point B and C at `:8090`. Only set
`VLLM_BASE_URL` to the Spark vLLM chat endpoint (incl. `/v1`):

```
VLLM_BASE_URL=http://<spark-host>:<port>/v1
```

---

## 4. Seed the demo memory

Run **after** `EMBED_BASE_URL` is set so the stored vectors use the real embedder:

```bash
cd memory-core && . .venv/bin/activate
python scripts/seed_demo.py            # inserts the payments-svc demo chunks
```

(Re-run wipes nothing; to reset: `psql "$DATABASE_URL" -c "DELETE FROM knowledge_chunks WHERE source_type='seed';"`)

---

## 5. Start the services

```bash
# memory-core
cd memory-core && . .venv/bin/activate && uvicorn app:app --host 0.0.0.0 --port 8090
# proxy (separate shell)
cd person-a   && . .venv/bin/activate && uvicorn app.main:app --host 0.0.0.0 --port 8100
```

Health: `curl :8090/health` should now show your real `embed_model` and
`extract_model` (not `hash-fallback` / `disabled`).

---

## 6. ✅ Go / No-Go validation

**a) Recall returns memory:**
```bash
curl -s :8090/recall -d '{"repo":"payments-svc","text":"how should I retry the payment call"}' -H 'content-type: application/json'
# expect a non-empty "block" mentioning the idempotency-key decision
```

**b) Guard FIRES on the contradiction (the money shot):**
```bash
curl -s :8090/guard/check -d '{"repo":"payments-svc","text":"wrap the payment call in a retry loop without an idempotency key"}' -H 'content-type: application/json'
# expect: {"fire": true, "reason": "...double-charge...", "evidence":[{... "similarity": 0.xx ...}]}
```
- Look at `evidence[].similarity`. The locked stage-1 gate is `SIM_GATE=0.80`.
  **If the real-embedder similarity for this pair is < 0.80, the guard won't fire.
  Do NOT just lower SIM_GATE** — first confirm the embedder/model is right; only
  then, as a team decision, re-tune with the number written down.

**c) Unrelated text does NOT fire:**
```bash
curl -s :8090/guard/check -d '{"repo":"payments-svc","text":"add a logging statement to the webhook handler"}' -H 'content-type: application/json'
# expect: {"fire": false, "reason": "", "evidence": []}
```

**d) Full chain through the proxy** (with the proxy pointed at the real vLLM):
```bash
curl -s :8100/v1/chat/completions -H 'X-Mnemo-Repo: payments-svc' -H 'content-type: application/json' \
  -d '{"model":"<model-id>","stream":false,"messages":[{"role":"user","content":"write a retry around the payment call"}]}'
# expect the model answer with a "⚠ Guardrail:" banner appended when the guard fires
```

If a–d pass, the demo is live. The GPU-free version of this same flow is
`scripts/integration_smoke.sh` (and `memory-core` unit tests: `pytest -q -m 'not slow'`).

---

## 7. Point OpenClaw at the proxy

In OpenClaw's vLLM provider config, set `baseUrl` to the **proxy** (`:8100/v1`,
not raw vLLM) and add the repo header — see `person-a/README.md`:

```json5
vllm: { baseUrl: "http://<proxy-host>:8100/v1", request: { headers: { "X-Mnemo-Repo": "your-org/your-repo" } } }
```
