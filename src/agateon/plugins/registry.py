"""Lightweight ExtensionRegistry with explicit lifecycle hooks and entry_points discovery."""

from __future__ import annotations

from collections.abc import Callable
from importlib import metadata
from typing import Any, TypeVar

from agateon.plugins.protocols import (
    HarnessAdapter,
    SandboxBackend,
    StoragePort,
    Verifier,
    WorkspaceIsolator,
)

T = TypeVar("T")

ENTRY_POINT_GROUPS: dict[str, str] = {
    "adapters": "agateon.adapters",
    "sandboxes": "agateon.sandboxes",
    "isolators": "agateon.isolators",
    "verifiers": "agateon.verifiers",
}


class PluginConflictError(ValueError):
    """Raised when registering a duplicate extension name without overwrite."""


class PluginNotFoundError(KeyError):
    """Raised when a requested extension is not registered."""


class ExtensionRegistry:
    """Minimal, explicit, statically-typed extension registry (no heavy IoC container)."""

    def __init__(self) -> None:
        self._adapters: dict[str, HarnessAdapter] = {}
        self._sandboxes: dict[str, SandboxBackend] = {}
        self._isolators: dict[str, WorkspaceIsolator] = {}
        self._verifiers: dict[str, Verifier] = {}
        self._storage: StoragePort | None = None
        self._startup_hooks: list[Callable[[], None]] = []
        self._teardown_hooks: list[Callable[[], None]] = []
        self._started: bool = False

    def _register(self, store: dict[str, T], key: str, item: T, *, replace: bool = False) -> None:
        if not key.strip():
            raise ValueError("Extension key must not be empty")
        if key in store and not replace:
            raise PluginConflictError(f"Extension already registered: {key}")
        store[key] = item

    def register_adapter(self, adapter: HarnessAdapter, *, replace: bool = False) -> None:
        self._register(self._adapters, adapter.harness_id, adapter, replace=replace)

    def register_sandbox(self, backend: SandboxBackend, *, replace: bool = False) -> None:
        self._register(self._sandboxes, backend.name, backend, replace=replace)

    def register_isolator(self, isolator: WorkspaceIsolator, *, replace: bool = False) -> None:
        self._register(self._isolators, isolator.kind, isolator, replace=replace)

    def register_verifier(self, verifier: Verifier, *, replace: bool = False) -> None:
        self._register(self._verifiers, verifier.verifier_id, verifier, replace=replace)

    def set_storage(self, storage: StoragePort) -> None:
        self._storage = storage

    def get_adapter(self, harness_id: str) -> HarnessAdapter:
        if harness_id not in self._adapters:
            raise PluginNotFoundError(f"HarnessAdapter not found: {harness_id}")
        return self._adapters[harness_id]

    def get_sandbox(self, name: str) -> SandboxBackend:
        if name not in self._sandboxes:
            raise PluginNotFoundError(f"SandboxBackend not found: {name}")
        return self._sandboxes[name]

    def get_isolator(self, kind: str) -> WorkspaceIsolator:
        if kind not in self._isolators:
            raise PluginNotFoundError(f"WorkspaceIsolator not found: {kind}")
        return self._isolators[kind]

    def get_verifier(self, verifier_id: str) -> Verifier:
        if verifier_id not in self._verifiers:
            raise PluginNotFoundError(f"Verifier not found: {verifier_id}")
        return self._verifiers[verifier_id]

    def get_storage(self) -> StoragePort:
        if self._storage is None:
            raise PluginNotFoundError("StoragePort has not been configured")
        return self._storage

    def list_names(self) -> dict[str, list[str]]:
        return {
            "adapters": sorted(self._adapters),
            "sandboxes": sorted(self._sandboxes),
            "isolators": sorted(self._isolators),
            "verifiers": sorted(self._verifiers),
        }

    def on_startup(self, hook: Callable[[], None]) -> None:
        self._startup_hooks.append(hook)

    def on_teardown(self, hook: Callable[[], None]) -> None:
        self._teardown_hooks.append(hook)

    def startup(self) -> None:
        if self._started:
            return
        for hook in self._startup_hooks:
            hook()
        self._started = True

    def teardown(self) -> None:
        if not self._started:
            return
        for hook in reversed(self._teardown_hooks):
            hook()
        self._started = False

    def discover_entry_points(
        self,
        entry_points_fn: Callable[..., Any] = metadata.entry_points,
    ) -> int:
        """Load installed plugins declared under standard agateon.* entry_points groups."""
        loaded = 0
        dispatch: dict[str, Callable[[Any], None]] = {
            "adapters": self.register_adapter,
            "sandboxes": self.register_sandbox,
            "isolators": self.register_isolator,
            "verifiers": self.register_verifier,
        }
        for category, group_name in ENTRY_POINT_GROUPS.items():
            eps = entry_points_fn(group=group_name)
            for ep in eps:
                obj = ep.load()
                instance = obj() if callable(obj) else obj
                dispatch[category](instance)
                loaded += 1
        return loaded
