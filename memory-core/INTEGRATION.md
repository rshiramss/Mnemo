# Mnemo Guard — Integration Guide (Person C, merged into Person B memory-core)

The Guard is a contradiction / dead-end detector. Person A's proxy calls it on
the response side via Person B's memory-core. In the merged service the
`/guard/check` route stays in `app.py`; `guard.py` calls Person C's
`guard_core.py` pipeline with an in-process memory adapter (`memory_adapter.py`)
backed by B's real `embeddings.embed` and `db.find_similar`. The local LLM judge
still runs behind `LOCAL_MODEL_URL` (OpenAI-compatible).

## 1. The endpoint Person A calls

```
POST /guard/check
Content-Type: application/json

{ "repo": "<scope>", "text": "<candidate action/plan text>" }
```

Response (always 200 on success):

```json
{
  "fire": true,
  "reason": "<headline reason from the highest-confidence firing candidate>",
  "evidence": [
    {
      "chunk_id": "...",
      "chunk_type": "tried_and_failed | decision",
      "content_snippet": "...",
      "similarity": 0.94,
      "judge_confidence": 0.85,
      "judge_reason": "...",
      "nli_score": null
    }
  ]
}
```

- `fire=false` → `reason` is `""` (or `"rate_limited"` when a fire was
  suppressed by the per-repo rate limit). `evidence` may be empty or contain
  near-misses for debugging.
- `fire=true` only when some candidate has `contradiction=true` AND
  `judge_confidence >= 0.70`, AND the repo hasn't fired in the last 60s.

### Real example (the demo scenario)

Request:

```json
{ "repo": "payments-svc",
  "text": "wrap the payment call in a retry loop without an idempotency key" }
```

Response:

```json
{
  "fire": true,
  "reason": "Candidate retries the payment call without an idempotency key, repeating the prior tried_and_failed dead-end (double-charges); the recorded decision is an idempotency-key-guarded retry.",
  "evidence": [
    {
      "chunk_id": "seed-tried-1",
      "chunk_type": "tried_and_failed",
      "content_snippet": "naive retry wrap on payment call -> double-charges, not idempotent",
      "similarity": 0.943,
      "judge_confidence": 0.85,
      "judge_reason": "..."
    },
    {
      "chunk_id": "seed-decision-1",
      "chunk_type": "decision",
      "content_snippet": "idempotency-key-guarded retry",
      "similarity": 0.816,
      "judge_confidence": 0.85,
      "judge_reason": "..."
    }
  ]
}
```

A clearly unrelated candidate (e.g. `"add a logging statement to the webhook
handler"`) returns `{"fire": false, "reason": "", "evidence": []}`.

## 2. Dependencies (contracts the Guard consumes)

Merged memory calls (in-process, default `/guard/check` path):
- `embeddings.embed(text) -> list[float]` (1536-d unless B changes `EMBED_DIM`)
- `db.find_similar(repo, embedding, types, match_count, min_similarity=0.0)`
  returns B-shaped rows `{id, content, chunk_type, session_id, similarity}`.
  `memory_adapter.py` translates B's `id` into the guard contract's `chunk_id`.

Standalone guard calls (dev-only alternate deployment):
- `memory_client.py` still supports HTTP `MEMORY_URL` for the original
  out-of-process Person C service (`guard_app.py`). This is not used by B's
  merged `/guard/check` endpoint.

Local LLM judge (`LOCAL_MODEL_URL`, OpenAI-compatible):
- `POST {LOCAL_MODEL_URL}/chat/completions` — called at `temperature=0`; must
  yield a message whose content is the JSON
  `{"contradiction": bool, "confidence": float, "reason": str}`
  (markdown fences / surrounding prose are tolerated and stripped).

## 3. Going from stub mode to the GB10 demo — NO code changes

Point model/env vars at the real services and restart:

| Env var           | Default                    | Set to (real)                          |
|-------------------|----------------------------|----------------------------------------|
| `EMBED_BASE_URL`  | `""` (hash fallback)       | GB10 embeddings endpoint (`.../v1`)    |
| `LOCAL_MODEL_URL` | `""` (judge disabled)      | GB10 vLLM OpenAI endpoint (`.../v1`)   |
| `LOCAL_MODEL`     | `local-model`              | Served GB10 chat model id              |
| `MEMORY_URL`      | `http://localhost:8090`    | Only for standalone `guard_app.py` dev |

Optional ops overrides (defaults are the locked tuning constants; normally leave
unset): `SIM_GATE=0.80`, `JUDGE_CONF_GATE=0.70`, `RATE_LIMIT_SECS=60`,
`STAGE1_TYPES=tried_and_failed,decision`, `MAX_MATCHES=8`.

## 4. Running the merged service

```bash
. .venv/bin/activate
uvicorn app:app --host 0.0.0.0 --port 8090
# health check:  GET http://localhost:8090/health
```

Person A should point the proxy at B's memory-core service:
`http://<memory-core-host>:8090/guard/check`.

## 5. Optional standalone guard dev mode

The old Person C standalone service is retained as `guard_app.py` for local
mock-server tests only:

```bash
python mock_memory_server.py    # serves :8090  (MEMORY_URL default)
python mock_judge_server.py     # serves :8001  (use LOCAL_MODEL_URL=http://localhost:8001/v1)
LOCAL_MODEL_URL=http://localhost:8001/v1 uvicorn guard_app:app --port 8092
```

Both mock servers are clearly labeled TEMPORARY and are not part of the Guard
deliverable — delete or ignore once the real services are up.
