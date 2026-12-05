#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"

echo "[init] Python: $(python3 --version)"
command -v ruff >/dev/null 2>&1 || { echo "[init] ERROR: ruff not found"; exit 1; }
command -v pytest >/dev/null 2>&1 || { echo "[init] ERROR: pytest not found"; exit 1; }

echo "[init] Running ruff check..."
ruff check src tests

echo "[init] Running baseline pytest (non-real-harness)..."
pytest -q -m "not real_harness"

echo "[init] Baseline healthy."
