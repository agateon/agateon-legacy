#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"

if [ -d "$REPO_ROOT/.venv/bin" ]; then
  export PATH="$REPO_ROOT/.venv/bin:$PATH"
fi

echo "[init] Python: $(python3 --version)"
python3 -c 'import sys; assert sys.version_info >= (3, 11), f"Python >=3.11 required, got {sys.version}"'

if ! command -v ruff >/dev/null 2>&1; then
  echo "[init] ERROR: ruff not found. Install dev dependencies via: pip install -e '.[dev]'"
  exit 1
fi
if ! command -v pytest >/dev/null 2>&1; then
  echo "[init] ERROR: pytest not found. Install dev dependencies via: pip install -e '.[dev]'"
  exit 1
fi

echo "[init] Running ruff check..."
ruff check src tests

echo "[init] Running baseline pytest (non-real-harness)..."
pytest -q -m "not real_harness"

echo "[init] Baseline healthy."
