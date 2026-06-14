#!/usr/bin/env bash
# Push person-a/ from this Mac to the GB10 host over SSH (rsync mirror).
#
#   ./scripts/sync.sh                      # uses ssh alias 'promaxgb10'
#   GB10_HOST=other-host ./scripts/sync.sh # override
#
# Run from the Mac. Edits here -> one command -> code lives on the GB10.
# 'promaxgb10' = dell@10.104.79.219:22 (see ~/.ssh/config).
set -euo pipefail

GB10_HOST="${GB10_HOST:-promaxgb10}"
REMOTE_DIR="${REMOTE_DIR:-person-a}"

cd "$(dirname "$0")/.."
rsync -avz --delete \
  --exclude '.venv' \
  --exclude '__pycache__' \
  --exclude '.pytest_cache' \
  --exclude '.env' \
  ./ "$GB10_HOST:$REMOTE_DIR/"

echo "synced -> $GB10_HOST:$REMOTE_DIR  (.env on the host is preserved)"
