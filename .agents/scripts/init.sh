#!/bin/sh
set -eu

REPO_ROOT="$(CDPATH='' cd -- "$(dirname -- "$0")/../.." && pwd)"
cd "$REPO_ROOT"

if [ -d "$REPO_ROOT/.venv/bin" ]; then
  export PATH="$REPO_ROOT/.venv/bin:$PATH"
fi

# Ensure src/ is always importable in fresh clones without requiring editable install
export PYTHONPATH="$REPO_ROOT/src${PYTHONPATH:+:$PYTHONPATH}"

# Avoid /tmp noexec issues in constrained sandboxes
if [ -z "${TMPDIR:-}" ]; then
  mkdir -p "$REPO_ROOT/.pytest-tmp"
  export TMPDIR="$REPO_ROOT/.pytest-tmp"
fi

echo "[init] Python: $(python3 --version)"
python3 -c 'import sys; assert sys.version_info >= (3, 11), f"Python >=3.11 required, got {sys.version}"'

RUFF_CMD=""
if command -v ruff >/dev/null 2>&1; then
  RUFF_CMD="ruff"
elif python3 -m ruff --version >/dev/null 2>&1; then
  RUFF_CMD="python3 -m ruff"
else
  echo "[init] ERROR: ruff not found. Install dev dependencies via: pip install -e '.[dev]'"
  exit 1
fi

PYTEST_CMD=""
if command -v pytest >/dev/null 2>&1; then
  PYTEST_CMD="pytest"
elif python3 -m pytest --version >/dev/null 2>&1; then
  PYTEST_CMD="python3 -m pytest"
else
  echo "[init] ERROR: pytest not found. Install dev dependencies via: pip install -e '.[dev]'"
  exit 1
fi

echo "[init] Running ruff check..."
$RUFF_CMD check src tests

echo "[init] Running repo hygiene check..."
python3 .agents/scripts/hygiene_check.py

echo "[init] Running baseline pytest (non-real-harness)..."
$PYTEST_CMD -q -m "not real_harness" --durations=5

echo "[init] Baseline healthy."
