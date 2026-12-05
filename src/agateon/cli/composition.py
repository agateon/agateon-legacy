"""Composition root wiring concrete infrastructure adapters and M2 control-plane services.

Per SYSTEM-TECH-SPEC.md, ONLY the delivery/composition layer (`cli/` or future `api/`)
imports concrete `storage`, `isolation`, and `adapters` implementations and wires them
into `ExtensionRegistry` and control-plane services.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from agateon.adapters import DeterministicScriptHarness, DshAdapter, OpenCodeAdapter
from agateon.control.flow import PrototypeFlowRunner
from agateon.control.memory import MemoryManager
from agateon.control.planner import DynamicPlanner
from agateon.control.profile import ProfileEngine
from agateon.control.skills import SkillLifecycleManager
from agateon.isolation import (
    GitWorktreeIsolator,
    LinuxSandboxBackend,
    StagedWorkspaceIsolator,
)
from agateon.plugins import ExtensionRegistry
from agateon.plugins.protocols import ControlPlaneStoragePort
from agateon.storage import SQLiteLedger


@dataclass(frozen=True, slots=True)
class ControlPlaneServices:
    """Wired M2 control-plane services container produced by the composition root."""

    registry: ExtensionRegistry
    storage: ControlPlaneStoragePort
    profile_engine: ProfileEngine
    planner: DynamicPlanner
    skill_lifecycle: SkillLifecycleManager
    memory_manager: MemoryManager
    flow_runner: PrototypeFlowRunner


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
    registry.register_adapter(DshAdapter())
    registry.register_adapter(DeterministicScriptHarness(writes=script_writes))

    return registry


def build_control_plane_services(
    *,
    db_path: Path,
    staging_root: Path | None = None,
    script_writes: dict[str, str] | None = None,
    prefer_bwrap: bool = True,
) -> ControlPlaneServices:
    """Wire ExtensionRegistry and all M2 control-plane services from the composition root."""
    resolved_staging = staging_root or (db_path.parent / "sandboxes")
    registry = build_runtime_registry(
        db_path=db_path,
        staging_root=resolved_staging,
        script_writes=script_writes,
        prefer_bwrap=prefer_bwrap,
    )
    storage = registry.get_storage()
    if not isinstance(storage, ControlPlaneStoragePort):
        raise TypeError("Configured StoragePort must implement ControlPlaneStoragePort")

    return ControlPlaneServices(
        registry=registry,
        storage=storage,
        profile_engine=ProfileEngine(),
        planner=DynamicPlanner(),
        skill_lifecycle=SkillLifecycleManager(storage),
        memory_manager=MemoryManager(storage),
        flow_runner=PrototypeFlowRunner(registry),
    )
