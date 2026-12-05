"""Repository-wide AST architectural dependency-inversion guard (T007).

Mechanically enforces the frozen SYSTEM-TECH-SPEC.md hexagonal boundaries on every CI run:
- `domain/`: zero I/O and zero imports from any other `agateon.*` package.
- `plugins/`: only imports `domain/` (never `storage`, `isolation`, `adapters`, `control`, `cli`, `api`, `mcp`).
- `control/`: only imports `domain/` and `plugins/` (ZERO imports from `storage`, `isolation`, `adapters`, `cli`, `api`, `mcp`).
- `storage/`, `isolation/`, `adapters/`: ZERO mutual imports among the three and ZERO imports from `control/`, `cli/`, `api/`, `mcp/`.
"""

from __future__ import annotations

import ast
from pathlib import Path

SRC_ROOT = Path(__file__).resolve().parents[2] / "src" / "agateon"

FORBIDDEN_RULES: dict[str, tuple[str, ...]] = {
    "domain": (
        "os",
        "io",
        "sqlite3",
        "subprocess",
        "socket",
        "urllib",
        "http",
        "shutil",
        "tempfile",
        "pathlib",
        "agateon.plugins",
        "agateon.storage",
        "agateon.isolation",
        "agateon.adapters",
        "agateon.control",
        "agateon.cli",
        "agateon.api",
        "agateon.mcp",
    ),
    "plugins": (
        "agateon.storage",
        "agateon.isolation",
        "agateon.adapters",
        "agateon.control",
        "agateon.cli",
        "agateon.api",
        "agateon.mcp",
    ),
    "control": (
        "agateon.storage",
        "agateon.isolation",
        "agateon.adapters",
        "agateon.cli",
        "agateon.api",
        "agateon.mcp",
    ),
    "storage": (
        "agateon.isolation",
        "agateon.adapters",
        "agateon.control",
        "agateon.cli",
        "agateon.api",
        "agateon.mcp",
    ),
    "isolation": (
        "agateon.storage",
        "agateon.adapters",
        "agateon.control",
        "agateon.cli",
        "agateon.api",
        "agateon.mcp",
    ),
    "adapters": (
        "agateon.storage",
        "agateon.isolation",
        "agateon.control",
        "agateon.cli",
        "agateon.api",
        "agateon.mcp",
    ),
}


def _collect_imports(py_file: Path) -> list[str]:
    tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.append(node.module)
    return found


def test_repo_wide_hexagonal_dependency_inversion_boundaries() -> None:
    violations: list[str] = []
    for pkg_name, forbidden_prefixes in FORBIDDEN_RULES.items():
        pkg_dir = SRC_ROOT / pkg_name
        assert pkg_dir.is_dir(), f"Missing expected package directory: {pkg_dir}"
        for py_file in sorted(pkg_dir.rglob("*.py")):
            for mod in _collect_imports(py_file):
                for forbidden in forbidden_prefixes:
                    if mod == forbidden or mod.startswith(f"{forbidden}."):
                        violations.append(
                            f"{py_file.relative_to(SRC_ROOT)} imports forbidden module {mod!r}"
                        )
    assert violations == [], "Architectural boundary violations:\n" + "\n".join(violations)
