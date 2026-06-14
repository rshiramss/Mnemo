# Mnemo — Local Memory Plane for Agentic Dev

A local memory proxy/plane for agentic coding tools (Capture / Recall / Guard),
built for the Dell × NVIDIA GB10 hackathon. Everything runs locally on the GB10.

## Architecture (3 services)

```
OpenClaw ──> Person A proxy ──> vLLM (GB10)
   :8100        │  recall + capture + guard
                └─────────────> memory-core  (Person B core + Person C guard, merged)
                                   :8090
```

| Service        | Dir           | Port  | Role                                                            |
|----------------|---------------|-------|----------------------------------------------------------------|
| Proxy          | `person-a/`   | 8100  | OpenAI-compatible shim: recall → augment → stream → guard → capture |
| memory-core    | `memory-core/`| 8090  | Recall/capture/embed + the Guard pipeline (Person C), merged in-process |
| vLLM           | (GB10)        | 8000  | Local OpenAI-compatible model server                           |

Person B (memory) and Person C (guard) are **one service**: the guard's
`/guard/check` lives inside memory-core and calls the guard pipeline in-process
(`memory-core/INTEGRATION.md`). The proxy therefore points both `PERSON_B_URL`
and `PERSON_C_URL` at `:8090`.

## Locked contract (memory-core is the source of truth — `memory-core/app.py`)

```
POST :8090/recall        { repo, text }             -> { block }                   # pre-formatted memory string
POST :8090/guard/check   { repo, text }             -> { fire, reason, evidence }  # evidence: [{ chunk_id, chunk_type, content_snippet, ... }]
POST :8090/capture       { repo, messages, answer } -> 202                         # fire-and-forget
```

The proxy fails open on every hop: memory-core or vLLM being slow/down degrades
to "no memory" / "no guard", never a hard error (only a missing `X-Mnemo-Repo`
header is a 400).

## Run it all locally

```bash
# 1. memory-core  (stub mode: hash-embeddings, judge disabled — see its .env.example)
cd memory-core && . .venv/bin/activate && uvicorn app:app --host 0.0.0.0 --port 8090

# 2. proxy (points at memory-core :8090 + vLLM :8000 by default)
cd person-a && . .venv/bin/activate && uvicorn app.main:app --host 0.0.0.0 --port 8100
```

End-to-end smoke test (boots memory-core + a fake vLLM + the proxy, exercises
recall/guard/capture, asserts the round trip — no GPU needed):

```bash
scripts/integration_smoke.sh
```

## Going to the real GB10 demo — env only, no code changes

Point memory-core at the real GB10 models and restart (defaults are safe
fail-open stubs; we do **not** hardcode GB10 values):

| Env var            | Stub default              | GB10 demo                              |
|--------------------|---------------------------|----------------------------------------|
| `EMBED_BASE_URL`   | `""` (hash fallback)      | GB10 embeddings endpoint (`.../v1`)    |
| `LOCAL_MODEL_URL`  | `""` (judge + extraction off) | GB10 vLLM OpenAI endpoint (`.../v1`)   |
| `LOCAL_MODEL`      | `local-model`             | Served GB10 chat model id              |
| `DATABASE_URL`     | local Postgres+pgvector   | (same; seed the demo chunks)           |

The guard's `SIM_GATE=0.80` was validated against the mock embedder only — it
**must be re-validated against the real GB10 embedder** before the demo (do not
lower it blindly). The NLI corroboration stage ships **off** (`ENABLE_NLI=false`)
— a validated negative result (`memory-core/NLI_COMPARISON.md`), present and
tested but disabled by default.
