"""Composition root wiring concrete infrastructure adapters into ExtensionRegistry.

Per SYSTEM-TECH-SPEC.md, ONLY the delivery/composition layer (`cli/` or future `api/`)
imports concrete `storage`, `isolation`, and `adapters` implementations and wires them
into `ExtensionRegistry` for the `control/` layer.
"""

from __future__ import annotations

from pathlib import Path

from agateon.adapters import DeterministicScriptHarness, OpenCodeAdapter
from agateon.isolation import (
    GitWorktreeIsolator,
    LinuxSandboxBackend,
    StagedWorkspaceIsolator,
)
from agateon.plugins import ExtensionRegistry
from agateon.storage import SQLiteLedger


def build_runtime_registry(
    *,
    db_path: Path,
    staging_root: Path,
    script_writes: dict[str, str] | None = None,
    prefer_bwrap: bool = True,
) -> ExtensionRegistry:
    """Assemble and return a fully wired ExtensionRegistry for Agateon CLI / runtime."""
    registry = ExtensionRegistry()
    registry.set_storage(SQLiteLedger(db_path))

    sandbox = LinuxSandboxBackend(prefer_bwrap=prefer_bwrap)
    registry.register_sandbox(sandbox)

    registry.register_isolator(GitWorktreeIsolator(staging_root=staging_root))
    registry.register_isolator(StagedWorkspaceIsolator(staging_root=staging_root))

    registry.register_adapter(OpenCodeAdapter())
    registry.register_adapter(DeterministicScriptHarness(writes=script_writes))

    return registry
