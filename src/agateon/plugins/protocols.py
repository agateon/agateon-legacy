"""Port Protocols for Agateon v1.0.0 Hexagonal Architecture.

Control plane depends exclusively on these Protocols and domain value objects.
Infrastructure implementations (isolation, adapters, storage) implement these ports.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from agateon.domain.models import (
    ActionGrant,
    Artifact,
    AttemptRequest,
    CmdStreamEvent,
    Evidence,
    HarnessCapabilities,
    InboxItem,
    InboxType,
    IsolatedWorkspace,
    LedgerEvent,
    OutcomeContract,
    SandboxPolicy,
    SandboxProbeReport,
    SkillPackage,
    WorkspaceDiff,
    WriteBackResult,
)


@runtime_checkable
class SandboxBackend(Protocol):
    """OS/container sandbox execution boundary port."""

    name: str

    def probe(self, probe_dir: Path) -> SandboxProbeReport: ...

    def wrap_command(self, cmd: list[str], policy: SandboxPolicy) -> list[str]: ...


@runtime_checkable
class WorkspaceIsolator(Protocol):
    """Workspace separation and controlled write-back port."""

    kind: str  # "git_worktree" | "staged_cow" | "ro_input_output"

    def prepare(self, source_dir: Path, run_id: str) -> IsolatedWorkspace: ...

    def diff_summary(self, ws: IsolatedWorkspace) -> WorkspaceDiff: ...

    def write_back(self, ws: IsolatedWorkspace, strip_paths: list[str]) -> WriteBackResult: ...

    def cleanup(self, ws: IsolatedWorkspace) -> None: ...


@runtime_checkable
class HarnessAdapter(Protocol):
    """Underlying AI Harness CLI adapter port."""

    harness_id: str

    def probe_capabilities(self) -> HarnessCapabilities: ...

    def prepare_skills(self, skills: list[SkillPackage], ws: IsolatedWorkspace) -> list[str]: ...

    def build_command(self, request: AttemptRequest) -> list[str]: ...

    def parse_stream_line(self, line: str) -> CmdStreamEvent | None: ...


@runtime_checkable
class Verifier(Protocol):
    """Deterministic Tier 1 verification port."""

    verifier_id: str

    def run(self, ws: IsolatedWorkspace, contract: OutcomeContract) -> Evidence: ...


@runtime_checkable
class StoragePort(Protocol):
    """SQLite WAL ledger and atomic grant persistence port."""

    def append_event(self, goal_id: str, event_type: str, payload: dict[str, Any]) -> str: ...

    def verify_ledger_chain(self) -> bool: ...

    def consume_grant_budget_atomic(
        self,
        grant_id: str,
        token_hmac: str,
        amount: int,
        now_iso: str,
    ) -> bool: ...


@runtime_checkable
class GateStoragePort(StoragePort, Protocol):
    """Extended storage port for grants, dual inbox, artifacts, and ledger inspection."""

    def save_grant(self, grant: ActionGrant) -> None: ...

    def get_grant(self, grant_id: str) -> ActionGrant | None: ...

    def revoke_grant(self, grant_id: str, revoked_at: str) -> bool: ...

    def create_inbox_item(self, item: InboxItem) -> InboxItem: ...

    def list_inbox_items(
        self,
        *,
        goal_id: str | None = None,
        inbox_type: InboxType | None = None,
        status: str | None = None,
    ) -> list[InboxItem]: ...

    def decide_inbox_item(
        self,
        item_id: str,
        status: str,
        decided_by: str,
        decided_at: str,
    ) -> bool: ...

    def save_artifact(self, artifact: Artifact) -> None: ...

    def list_artifacts(self, goal_id: str) -> list[Artifact]: ...

    def list_events(self, goal_id: str | None = None) -> list[LedgerEvent]: ...
