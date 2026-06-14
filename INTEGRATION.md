# Mnemo Guard — Integration Guide (Person C)

The Guard is a contradiction / dead-end detector. Person A's proxy calls it on
the response side; it asks Person B's memory-core for similar prior memories and
a local LLM judges whether the candidate action contradicts them.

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
      "judge_reason": "..."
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

Person B's memory-core (`MEMORY_URL`):
- `POST /embed {text} -> {embedding: float[1536]}`
- `POST /find_similar {repo, embedding, types, max_matches} -> {matches: [...]}`
  where each match has at least `chunk_id`, `chunk_type`, `content`, `similarity`.

Local LLM judge (`LOCAL_MODEL_URL`, OpenAI-compatible):
- `POST {LOCAL_MODEL_URL}/chat/completions` — called at `temperature=0`; must
  yield a message whose content is the JSON
  `{"contradiction": bool, "confidence": float, "reason": str}`
  (markdown fences / surrounding prose are tolerated and stripped).

## 3. Going from mocks to the real services — NO code changes

Point two env vars at the real services and restart:

| Env var           | Default (mock dev)         | Set to (real)                          |
|-------------------|----------------------------|----------------------------------------|
| `MEMORY_URL`      | `http://localhost:8090`    | Person B's memory-core base URL        |
| `LOCAL_MODEL_URL` | `http://localhost:8001/v1` | The GB10 vLLM OpenAI endpoint (`…/v1`) |

Optional ops overrides (defaults are the locked tuning constants; normally leave
unset): `SIM_GATE=0.80`, `JUDGE_CONF_GATE=0.70`, `RATE_LIMIT_SECS=60`,
`STAGE1_TYPES=tried_and_failed,decision`, `MAX_MATCHES=8`.

## 4. Running the Guard standalone

```bash
. .venv/bin/activate
uvicorn guard.main:app --host 0.0.0.0 --port 8092
# health check:  GET http://localhost:8092/health  -> {"status":"ok"}
```

(Port 8092 is a suggestion — pick any free port and tell Person A. The proxy
points at `http://<host>:<port>/guard/check`.)

### Local end-to-end with the mock backends

```bash
python mock_memory_server.py    # serves :8090  (MEMORY_URL default)
python mock_judge_server.py     # serves :8001  (/v1 -> LOCAL_MODEL_URL default)
uvicorn guard.main:app --port 8092
```

Both mock servers are clearly labeled TEMPORARY and are not part of the Guard
deliverable — delete or ignore once the real services are up.
