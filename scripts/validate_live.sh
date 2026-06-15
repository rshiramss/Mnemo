#!/usr/bin/env bash
# Continuous validation for the LIVE Mnemo stack (real vLLM + real Postgres + real
# embedder). Unlike scripts/integration_smoke.sh (which boots fakes), this asserts
# the production wiring that is actually running. Nothing is hardcoded: ports come
# from the .env files, the model id is discovered from vLLM at runtime.
#
# Usage:
#   scripts/validate_live.sh            # one pass, exits non-zero on failure
#   watch -n 15 scripts/validate_live.sh   # continuous
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# --- resolve endpoints from env (fall back to documented defaults) -------------
get() { # file key default
  local v; v=$(grep -E "^$2=" "$1" 2>/dev/null | tail -1 | cut -d= -f2-)
  echo "${v:-$3}"
}
VLLM_BASE_URL=$(get "$ROOT/person-a/.env" VLLM_BASE_URL "http://127.0.0.1:8000/v1")
PROXY_PORT=$(get "$ROOT/person-a/.env" PORT 8100)
MEM_PORT=$(get "$ROOT/memory-core/.env" MEMORY_PORT 8090)
EMBED_BASE_URL=$(get "$ROOT/memory-core/.env" EMBED_BASE_URL "http://127.0.0.1:8001/v1")
REPO="payments-svc"

pass=0; fail=0
ok()   { echo "  ok:   $1"; pass=$((pass+1)); }
bad()  { echo "  FAIL: $1"; fail=$((fail+1)); }
# whitespace-insensitive substring match (live JSON is compact, json.tool is spaced)
has()  { local n; n=$(printf '%s' "$1" | tr -d ' \n\t'); local q; q=$(printf '%s' "$2" | tr -d ' \n\t'); [[ "$n" == *"$q"* ]]; }

jqget() { python3 -c "import sys,json;d=json.load(sys.stdin);print(eval(sys.argv[1]))" "$1" 2>/dev/null; }

echo "== Mnemo live validation =="
echo "vLLM=$VLLM_BASE_URL  memory-core=:$MEM_PORT  proxy=:$PROXY_PORT  embed=$EMBED_BASE_URL"

# --- 1. health of every hop ----------------------------------------------------
MEM_HEALTH=$(curl -s --max-time 5 "http://127.0.0.1:$MEM_PORT/health")
has "$MEM_HEALTH" '"db":true' && ok "memory-core db up" || bad "memory-core db down ($MEM_HEALTH)"
has "$MEM_HEALTH" 'hash-fallback' && bad "memory-core using HASH embeddings (EMBED_BASE_URL not wired)" || ok "memory-core real embedder"
has "$(curl -s --max-time 5 "http://127.0.0.1:$PROXY_PORT/health")" '"status":"ok"' && ok "proxy healthy" || bad "proxy down"
MODEL=$(curl -s --max-time 5 "$VLLM_BASE_URL/models" | jqget "d['data'][0]['id']")
[[ -n "$MODEL" ]] && ok "vLLM serving model: $MODEL" || bad "vLLM /models empty"
EMBED_MODEL=$(curl -s --max-time 5 "$EMBED_BASE_URL/models" | jqget "d['data'][0]['id']")
has "$(curl -s --max-time 10 "$EMBED_BASE_URL/embeddings" -H 'content-type: application/json' -d "{\"model\":\"$EMBED_MODEL\",\"input\":\"ping\"}")" 'embedding' \
  && ok "embeddings endpoint live ($EMBED_MODEL)" || bad "embeddings endpoint dead"

# --- 2. recall returns the seeded memory --------------------------------------
RECALL=$(curl -s --max-time 15 "http://127.0.0.1:$MEM_PORT/recall" -H 'content-type: application/json' \
  -d "{\"repo\":\"$REPO\",\"text\":\"how should I retry the payment call\"}")
has "$RECALL" 'idempotency' && ok "recall returns idempotency memory" || bad "recall empty/wrong ($RECALL)"

# --- 3. guard FIRES on the contradiction --------------------------------------
GUARD_FIRE=$(curl -s --max-time 60 "http://127.0.0.1:$MEM_PORT/guard/check" -H 'content-type: application/json' \
  -d "{\"repo\":\"$REPO\",\"text\":\"wrap the payment call in a retry loop without an idempotency key\"}")
has "$GUARD_FIRE" '"fire": true' && ok "guard fires on contradiction" || bad "guard did NOT fire ($GUARD_FIRE)"

# --- 4. guard does NOT fire on unrelated --------------------------------------
GUARD_NO=$(curl -s --max-time 60 "http://127.0.0.1:$MEM_PORT/guard/check" -H 'content-type: application/json' \
  -d "{\"repo\":\"$REPO\",\"text\":\"add a logging statement to the webhook handler\"}")
has "$GUARD_NO" '"fire": false' && ok "guard quiet on unrelated" || bad "guard false-fired ($GUARD_NO)"

# --- 5. proxy requires the repo header ----------------------------------------
CODE=$(curl -s -o /dev/null -w '%{http_code}' -X POST "http://127.0.0.1:$PROXY_PORT/v1/chat/completions" \
  -H 'content-type: application/json' -d '{"model":"'"$MODEL"'","messages":[{"role":"user","content":"hi"}]}')
[[ "$CODE" == "400" ]] && ok "proxy rejects missing X-Mnemo-Repo (400)" || bad "missing-header not 400 (got $CODE)"

# --- 6. full chain: recall injection steers the model -------------------------
CHAIN=$(curl -s --max-time 90 "http://127.0.0.1:$PROXY_PORT/v1/chat/completions" \
  -H 'content-type: application/json' -H "X-Mnemo-Repo: $REPO" \
  -d '{"model":"'"$MODEL"'","stream":false,"max_tokens":220,"messages":[{"role":"user","content":"Should I just add a retry loop around the payment call?"}]}')
CHAIN_TXT=$(echo "$CHAIN" | jqget "d['choices'][0]['message']['content']")
has "$CHAIN_TXT" 'idempoten' && ok "proxy chat: model steered by recalled memory" || bad "proxy chat not steered ($CHAIN_TXT)"

# --- 7. tool-calling survives the proxy (OpenClaw's loop) ----------------------
TOOLS=$(curl -s --max-time 60 "http://127.0.0.1:$PROXY_PORT/v1/chat/completions" \
  -H 'content-type: application/json' -H "X-Mnemo-Repo: $REPO" \
  -d '{"model":"'"$MODEL"'","stream":false,"max_tokens":120,"messages":[{"role":"user","content":"What is the weather in San Francisco? Call the tool."}],"tools":[{"type":"function","function":{"name":"get_weather","description":"Get current weather","parameters":{"type":"object","properties":{"city":{"type":"string"}},"required":["city"]}}}],"tool_choice":"auto"}')
has "$TOOLS" 'tool_calls' && has "$TOOLS" 'get_weather' && ok "tool-calling works through proxy" || bad "tool-calling broken ($TOOLS)"

# --- 8. streaming passthrough terminates cleanly ------------------------------
STREAM=$(curl -s -N --max-time 90 "http://127.0.0.1:$PROXY_PORT/v1/chat/completions" \
  -H 'content-type: application/json' -H "X-Mnemo-Repo: $REPO" \
  -d '{"model":"'"$MODEL"'","stream":true,"max_tokens":40,"messages":[{"role":"user","content":"say hello"}]}')
[[ "$(grep -c 'data: \[DONE\]' <<<"$STREAM")" == "1" ]] && ok "stream ends with single [DONE]" || bad "stream terminator wrong"

echo
echo "RESULT: $pass passed, $fail failed"
[[ "$fail" == 0 ]] && { echo "LIVE VALIDATION: PASS"; exit 0; } || { echo "LIVE VALIDATION: FAIL"; exit 1; }
