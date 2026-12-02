"""Agateon v0.9.0 ExecutionAdapter Contract and Capability Discovery."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from agate.core.models import DispatchContract


@dataclass(frozen=True)
class AdapterCapabilities:
    supports_cancel: bool = True
    supports_reconcile_by_ref: bool = True
    supports_timeout: bool = True
    supports_structured_exit: bool = True
    supports_model_override: bool = False
    isolation_mode: str = "worktree"


@dataclass(frozen=True)
class LaunchHandle:
    external_ref: str
    started_at: str


@dataclass(frozen=True)
class PollStatus:
    """state in ('RUNNING', 'EXITED', 'UNRESPONSIVE', 'UNKNOWN')."""

    state: str
    exit_code: int | None = None
    error_signal: str | None = None


@dataclass(frozen=True)
class ExecutionOutcome:
    exit_code: int | None
    stdout_path: str
    stderr_path: str
    artifacts: list[str] = field(default_factory=list)
    failure_class: str | None = None
    detail: str = ""


@dataclass(frozen=True)
class CancelResult:
    cancelled: bool
    detail: str = ""


class ExecutionAdapter(ABC):
    """Abstract Execution-Control Adapter above external Harnesses / CLI processes."""

    name: str = "base"

    @abstractmethod
    def discover_capabilities(self) -> AdapterCapabilities:
        """Return declared capabilities for this adapter."""

    @abstractmethod
    def launch(
        self,
        contract: DispatchContract,
        context_view_path: str,
        workdir: str,
        timeout_seconds: int = 120,
    ) -> LaunchHandle:
        """Start execution in workdir and return an external_ref handle."""

    @abstractmethod
    def poll(self, external_ref: str) -> PollStatus:
        """Check liveness/completion status for external_ref."""

    @abstractmethod
    def collect(self, external_ref: str, workdir: str) -> ExecutionOutcome:
        """Retrieve final execution result, output logs, and produced artifacts."""

    @abstractmethod
    def cancel(self, external_ref: str) -> CancelResult:
        """Interrupt or terminate execution for external_ref if supported."""
