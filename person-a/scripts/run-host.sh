#!/usr/bin/env bash
# Run on the GB10 host. Starts Person A against the host-local vLLM.
# Override any var inline:  PORT=8100 VLLM_BASE_URL=... ./scripts/run-host.sh
set -euo pipefail
cd "$(dirname "$0")/.."

export VLLM_BASE_URL="${VLLM_BASE_URL:-http://127.0.0.1:8000/v1}"
export PERSON_B_URL="${PERSON_B_URL:-http://127.0.0.1:8200}"
export PERSON_C_URL="${PERSON_C_URL:-http://127.0.0.1:8300}"
export HOST="${HOST:-0.0.0.0}"
export PORT="${PORT:-8100}"

# Prefer the venv created by setup-host.sh; fall back to PATH uvicorn.
UVICORN=".venv/bin/uvicorn"
[ -x "$UVICORN" ] || UVICORN="uvicorn"

exec "$UVICORN" app.main:app --host "$HOST" --port "$PORT"
