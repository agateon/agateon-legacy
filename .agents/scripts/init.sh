#!/bin/sh
# Project-agnostic AutoDev bootstrap & baseline health check (POSIX sh, single-command safe).
set -eu

REPO_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)"
cd "$REPO_ROOT"

# Avoid /tmp noexec issues in constrained sandboxes; preserve caller-provided TMPDIR.
if [ -z "${TMPDIR:-}" ]; then
  mkdir -p "$REPO_ROOT/.tmp"
  export TMPDIR="$REPO_ROOT/.tmp"
else
  mkdir -p "$TMPDIR"
fi
export PYTHONPATH="$REPO_ROOT/src${PYTHONPATH:+:$PYTHONPATH}"

PYTHON_BIN="${PYTHON_BIN:-python3}"
if [ -x "$REPO_ROOT/.venv/bin/python" ]; then
  PYTHON_BIN="$REPO_ROOT/.venv/bin/python"
fi

echo "[init] Python: $($PYTHON_BIN --version)"

if [ -x "$REPO_ROOT/.venv/bin/ruff" ]; then
  RUFF_CMD="$REPO_ROOT/.venv/bin/ruff"
elif command -v ruff >/dev/null 2>&1; then
  RUFF_CMD="ruff"
else
  RUFF_CMD="$PYTHON_BIN -m ruff"
fi

if [ -x "$REPO_ROOT/.venv/bin/pytest" ]; then
  PYTEST_CMD="$REPO_ROOT/.venv/bin/pytest"
elif command -v pytest >/dev/null 2>&1; then
  PYTEST_CMD="pytest"
else
  PYTEST_CMD="$PYTHON_BIN -m pytest"
fi

if [ ! -d "$REPO_ROOT/src" ]; then
  echo "[init] ERROR: src/ directory missing." >&2
  exit 1
fi

echo "[init] Running ruff check..."
$RUFF_CMD check src tests

echo "[init] Running AutoDev protocol state-machine check..."
$PYTHON_BIN .agents/scripts/proto.py check

echo "[init] Running repo hygiene check..."
$PYTHON_BIN .agents/scripts/hygiene_check.py

echo "[init] Running baseline pytest (non-real-harness)..."
$PYTEST_CMD -q -m "not real_harness" --durations=5

echo "[init] Baseline healthy."
