#!/usr/bin/env bash
# Turnkey bring-up of the full local Mnemo stack on the GB10 box.
# Idempotent: skips anything already listening. Logs to .run/.
#
#   scripts/run_stack.sh          # start everything, then health-check
#   scripts/run_stack.sh --status # just report
#
# Prereqs (one-time): conda envs `vllm` (vLLM) and `pg` (postgresql+pgvector),
# and the per-service venvs (memory-core/.venv, person-a/.venv). See SPARK_SETUP.md.
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUN="$ROOT/.run"; mkdir -p "$RUN"
PGDATA="${PGDATA:-$HOME/mnemo-pg}"
VLLM_PY="$HOME/miniconda3/envs/vllm/bin/python"

up() { curl -s -o /dev/null --max-time 2 "$1" 2>/dev/null; }      # returns 0 if reachable
listening() { (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null && exec 3>&- ; }

start_bg() { # name logfile cmd...
  local name="$1" log="$2"; shift 2
  echo "  starting $name -> $log"
  nohup "$@" >"$log" 2>&1 &
  echo $! > "$RUN/$name.pid"
}

wait_for() { # url tries label
  local url="$1" tries="${2:-60}" label="$3"
  for ((i=0;i<tries;i++)); do up "$url" && { echo "  ok: $label"; return 0; }; sleep 2; done
  echo "  TIMEOUT waiting for $label ($url)"; return 1
}

if [[ "${1:-}" == "--status" ]]; then
  for p in 5432:postgres 8000:vllm-chat 8001:vllm-embed 8090:memory-core 8100:proxy 8200:frontend; do
    port="${p%%:*}"; name="${p##*:}"
    listening "$port" && echo "  UP   $name (:$port)" || echo "  down $name (:$port)"
  done
  exit 0
fi

echo "== Mnemo stack bring-up =="

# 1. Postgres ------------------------------------------------------------------
if listening 5432; then echo "  ok: postgres already up"; else
  echo "  starting postgres ($PGDATA)"
  conda run -n pg pg_ctl -D "$PGDATA" -l "$PGDATA/server.log" \
    -o "-p 5432 -k /tmp -c listen_addresses=127.0.0.1" -w start
fi

# 2. vLLM embeddings (:8001) ---------------------------------------------------
if up "http://127.0.0.1:8001/v1/models"; then echo "  ok: embed server already up"; else
  VLLM_NO_PROMETHEUS=1 start_bg vllm-embed "$RUN/vllm-embed.log" \
    "$VLLM_PY" -m vllm.entrypoints.openai.api_server \
    --model sentence-transformers/all-MiniLM-L6-v2 --runner pooling --convert embed \
    --host 127.0.0.1 --port 8001 --gpu-memory-utilization 0.12
fi

# 3. vLLM chat (:8000) with tool-calling --------------------------------------
if up "http://127.0.0.1:8000/v1/models"; then echo "  ok: chat server already up"; else
  VLLM_NO_PROMETHEUS=1 start_bg vllm-chat "$RUN/vllm-chat.log" \
    "$VLLM_PY" -m vllm.entrypoints.openai.api_server \
    --model meta-llama/Llama-3.1-8B-Instruct --host 127.0.0.1 --port 8000 \
    --dtype float16 --gpu-memory-utilization 0.55 \
    --enable-auto-tool-choice --tool-call-parser llama3_json
fi

wait_for "http://127.0.0.1:8001/v1/models" 60 "vLLM embeddings :8001"
wait_for "http://127.0.0.1:8000/v1/models" 90 "vLLM chat :8000"

# 4. memory-core (:8090) — loads its .env -------------------------------------
if up "http://127.0.0.1:8090/health"; then echo "  ok: memory-core already up"; else
  ( cd "$ROOT/memory-core" && set -a && . ./.env && set +a \
    && nohup .venv/bin/uvicorn app:app --host 0.0.0.0 --port 8090 >"$RUN/memory-core.log" 2>&1 & \
    echo $! > "$RUN/memory-core.pid" )
fi
wait_for "http://127.0.0.1:8090/health" 40 "memory-core :8090"

# 5. proxy (:8100) — pydantic-settings loads person-a/.env --------------------
if up "http://127.0.0.1:8100/health"; then echo "  ok: proxy already up"; else
  ( cd "$ROOT/person-a" \
    && nohup .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8100 >"$RUN/proxy.log" 2>&1 & \
    echo $! > "$RUN/proxy.pid" )
fi
wait_for "http://127.0.0.1:8100/health" 40 "proxy :8100"

# 6. memory-feed frontend (:8200) ---------------------------------------------
if up "http://127.0.0.1:8200/api/stats"; then echo "  ok: frontend already up"; else
  ( cd "$ROOT/frontend" \
    && export DATABASE_URL="${DATABASE_URL:-postgresql://mnemo:mnemo@127.0.0.1:5432/mnemo}" \
              MEMORY_URL="http://127.0.0.1:8090" PROXY_URL="http://127.0.0.1:8100" \
    && nohup ../memory-core/.venv/bin/uvicorn app:app --host 0.0.0.0 --port 8200 >"$RUN/frontend.log" 2>&1 & \
    echo $! > "$RUN/frontend.pid" )
fi
wait_for "http://127.0.0.1:8200/api/stats" 30 "frontend :8200"

echo
echo "Mnemo is up:"
echo "  proxy (point agents here): http://127.0.0.1:8100/v1   (header X-Mnemo-Repo)"
echo "  memory feed UI:            http://127.0.0.1:8200"
echo "  validate:                  scripts/validate_live.sh"
