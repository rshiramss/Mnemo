# Person A — Mnemo Inference Proxy

OpenAI-compatible proxy between **OpenClaw** and **vLLM**. For every chat turn it:

1. Reads `X-Mnemo-Repo` to scope the conversation to a repo.
2. Recalls repo-scoped memory from **Person B** and injects it as a system message.
3. Forwards to **vLLM** and streams the answer straight back (unbuffered).
4. Runs a post-generation check with **Person C**; appends a warning if it fires.
5. Fire-and-forgets the turn to **Person B** `/capture` for future recall.

Person B and Person C outages degrade gracefully — the only hard failure is a
missing `X-Mnemo-Repo` header (`400`).

## Run

```bash
cd person-a
uvicorn app.main:app --host 0.0.0.0 --port 8100
# or, with uv:  uv run uvicorn app.main:app --host 0.0.0.0 --port 8100
```

Copy `.env.example` to `.env` to override defaults.

## Configuration

| Variable | Default | Purpose |
|----------|---------|---------|
| `VLLM_BASE_URL` | `http://127.0.0.1:8000/v1` | Real vLLM (includes `/v1`) |
| `PERSON_B_URL` | `http://127.0.0.1:8090` | memory-core (recall + capture) |
| `PERSON_C_URL` | `http://127.0.0.1:8090` | memory-core (guard — merged into B's service) |
| `RECALL_TIMEOUT_S` | `3` | Fail open if slow |
| `GUARD_TIMEOUT_S` | `10` | Fail open if slow |
| `CAPTURE_TIMEOUT_S` | `10` | Background capture |
| `VLLM_CONNECT_TIMEOUT_S` | `10` | Connect bound; reads unbounded for long streams |
| `HOST` / `PORT` | `0.0.0.0` / `8100` | Listen address |
| `LOG_LEVEL` | `info` | Log verbosity |

## Endpoints

| Endpoint | Behavior |
|----------|----------|
| `GET /health` | Liveness |
| `GET /v1/models`, `GET /v1/models/{id}` | Proxied to vLLM (discovery) |
| `POST /v1/chat/completions` | recall → augment → stream/complete → guard → capture |
| `POST /v1/embeddings` | Blind passthrough to vLLM |

## OpenClaw config

Point the vLLM provider at Person A and inject the repo header:

```json5
{
  models: {
    providers: {
      vllm: {
        baseUrl: "http://host.openshell.internal:8100/v1",  // Person A, not raw vLLM
        apiKey: "${VLLM_API_KEY}",
        api: "openai-completions",
        timeoutSeconds: 300,
        request: {
          headers: { "X-Mnemo-Repo": "my-org/my-repo" },
        },
        models: [{ id: "your-model-id", name: "Local Model", contextWindow: 128000, maxTokens: 8192 }],
      },
    },
  },
}
```

## Tests

```bash
cd person-a
pytest
```

## Contracts

Person B and Person C were merged into one **memory-core** service (default
`:8090`); the guard runs in-process behind `/guard/check`. The locked shapes
(memory-core is the source of truth — see `memory-core/app.py`):

```
POST {PERSON_B_URL}/recall      { repo, text }             -> { block }                  # pre-formatted memory string
POST {PERSON_C_URL}/guard/check { repo, text }             -> { fire, reason, evidence } # evidence: [{ chunk_id, chunk_type, content_snippet, similarity, judge_confidence, ... }]
POST {PERSON_B_URL}/capture     { repo, messages, answer } -> 202 (fire-and-forget)
```

`messages` sent to `/capture` are the **original** pre-recall messages; `answer`
includes the guard warning if one was appended. memory-core formats the recall
`block` server-side, so the proxy injects it verbatim.
