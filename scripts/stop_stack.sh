#!/usr/bin/env bash
# Stop the Mnemo app services (proxy, memory-core, frontend, vLLM servers).
# Leaves Postgres running by default (pass --pg to stop it too).
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PGDATA="${PGDATA:-$HOME/mnemo-pg}"

for port in 8200 8100 8090 8000 8001; do
  pids=$(lsof -ti:"$port" 2>/dev/null || true)
  if [[ -n "$pids" ]]; then echo "  stopping :$port ($pids)"; kill $pids 2>/dev/null; fi
done
sleep 2
# hard-kill any lingering vLLM engine subprocesses
pkill -9 -f "vllm.entrypoints.openai.api_server" 2>/dev/null && echo "  killed lingering vLLM engines" || true

if [[ "${1:-}" == "--pg" ]]; then
  echo "  stopping postgres"; conda run -n pg pg_ctl -D "$PGDATA" -m fast stop 2>/dev/null || true
fi
echo "done."
