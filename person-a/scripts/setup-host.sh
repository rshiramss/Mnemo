#!/usr/bin/env bash
# Run ONCE on the GB10 host (inside the synced person-a/ dir) to create a venv
# with Person A's dependencies.
#
# Uses uv, not pip: the GB10's system pip 24.0 truncates the PyPI JSON index
# (brotli/zstd decompression bug) and cannot install. uv has its own downloader
# and works. It is also what the vLLM quickstart recommends.
set -euo pipefail
cd "$(dirname "$0")/.."

DEPS=(fastapi "httpx>=0.27" "uvicorn[standard]" pydantic pydantic-settings)

export PATH="$HOME/.local/bin:$PATH"
if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi

uv venv
uv pip install --python .venv/bin/python "${DEPS[@]}"

echo "venv ready -> .venv  (run ./scripts/run-host.sh)"
