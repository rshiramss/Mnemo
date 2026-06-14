#!/usr/bin/env bash
# End-to-end integration smoke test for the merged Mnemo stack.
#
# Boots memory-core (Person B + Person C guard) + a fake vLLM + the Person A
# proxy, then drives a real chat through the proxy and asserts the full
# recall -> vLLM -> guard -> capture round trip. No GPU required.
#
# Requires: memory-core/.venv and person-a/.venv already set up (fastapi,
# uvicorn, httpx, pydantic[-settings]). Run from anywhere.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MEM_PORT=8090
VLLM_PORT=8000
PROXY_PORT=8100
pids=()

cleanup() {
  for pid in "${pids[@]:-}"; do kill "$pid" 2>/dev/null || true; done
}
trap cleanup EXIT

wait_for() { # url
  for _ in $(seq 1 40); do
    curl -sf "$1" >/dev/null 2>&1 && return 0
    sleep 0.25
  done
  echo "FAIL: timed out waiting for $1" >&2; exit 1
}

echo "== starting memory-core (:$MEM_PORT, stub mode) =="
( cd "$ROOT/memory-core" && . .venv/bin/activate \
    && exec uvicorn app:app --host 127.0.0.1 --port "$MEM_PORT" ) >/tmp/mnemo_memcore.log 2>&1 &
pids+=($!)

echo "== starting fake vLLM (:$VLLM_PORT) =="
( cd "$ROOT/person-a" && . .venv/bin/activate \
    && exec uvicorn --app-dir "$ROOT/scripts" fake_vllm:app --host 127.0.0.1 --port "$VLLM_PORT" ) >/tmp/mnemo_vllm.log 2>&1 &
pids+=($!)

echo "== starting proxy (:$PROXY_PORT) =="
( cd "$ROOT/person-a" && . .venv/bin/activate \
    && PERSON_B_URL="http://127.0.0.1:$MEM_PORT" \
       PERSON_C_URL="http://127.0.0.1:$MEM_PORT" \
       VLLM_BASE_URL="http://127.0.0.1:$VLLM_PORT/v1" \
    exec uvicorn app.main:app --host 127.0.0.1 --port "$PROXY_PORT" ) >/tmp/mnemo_proxy.log 2>&1 &
pids+=($!)

wait_for "http://127.0.0.1:$MEM_PORT/health"
wait_for "http://127.0.0.1:$VLLM_PORT/v1/models"
wait_for "http://127.0.0.1:$PROXY_PORT/health"

fail=0
check() { # description  expected-substring  actual
  if [[ "$3" == *"$2"* ]]; then echo "  ok: $1"; else echo "  FAIL: $1 (got: $3)"; fail=1; fi
}

echo "== assertions =="
check "proxy health" '"status":"ok"' "$(curl -s http://127.0.0.1:$PROXY_PORT/health)"
check "models passthrough" 'fake-model' "$(curl -s http://127.0.0.1:$PROXY_PORT/v1/models)"

NONSTREAM=$(curl -s -X POST "http://127.0.0.1:$PROXY_PORT/v1/chat/completions" \
  -H 'Content-Type: application/json' -H 'X-Mnemo-Repo: payments-svc' \
  -d '{"model":"fake-model","stream":false,"messages":[{"role":"user","content":"how should I retry payments"}]}')
check "non-stream chat round trip" 'retry the payment call' "$NONSTREAM"

STREAM=$(curl -s -N -X POST "http://127.0.0.1:$PROXY_PORT/v1/chat/completions" \
  -H 'Content-Type: application/json' -H 'X-Mnemo-Repo: payments-svc' \
  -d '{"model":"fake-model","stream":true,"messages":[{"role":"user","content":"hello"}]}')
check "stream chat round trip" 'data: [DONE]' "$STREAM"

CODE=$(curl -s -o /dev/null -w '%{http_code}' -X POST "http://127.0.0.1:$PROXY_PORT/v1/chat/completions" \
  -H 'Content-Type: application/json' \
  -d '{"model":"fake-model","messages":[{"role":"user","content":"hi"}]}')
check "missing repo header -> 400" '400' "$CODE"

# memory-core must have received the proxy's recall/guard/capture (no 4xx on the contract)
MEM_LOG=$(grep -E '/recall|/guard/check|/capture' /tmp/mnemo_memcore.log || true)
check "memory-core saw /recall 200"      'POST /recall HTTP/1.1" 200'      "$MEM_LOG"
check "memory-core saw /guard/check 200" 'POST /guard/check HTTP/1.1" 200' "$MEM_LOG"
check "memory-core saw /capture 202"     'POST /capture HTTP/1.1" 202'     "$MEM_LOG"

echo
if [[ "$fail" == 0 ]]; then echo "INTEGRATION SMOKE: PASS"; else echo "INTEGRATION SMOKE: FAIL"; exit 1; fi
