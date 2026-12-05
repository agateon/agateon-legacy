"""Plugin port Protocols and lightweight ExtensionRegistry for Agateon v1.0.0."""

from agateon.plugins.protocols import (
    GateStoragePort,
    HarnessAdapter,
    SandboxBackend,
    StoragePort,
    Verifier,
    WorkspaceIsolator,
)
from agateon.plugins.registry import (
    ENTRY_POINT_GROUPS,
    ExtensionRegistry,
    PluginConflictError,
    PluginNotFoundError,
)

__all__ = [
    "ENTRY_POINT_GROUPS",
    "ExtensionRegistry",
    "GateStoragePort",
    "HarnessAdapter",
    "PluginConflictError",
    "PluginNotFoundError",
    "SandboxBackend",
    "StoragePort",
    "Verifier",
    "WorkspaceIsolator",
]
