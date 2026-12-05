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
    Attempt,
    AttemptRequest,
    CmdStreamEvent,
    Evidence,
    HarnessCapabilities,
    InboxItem,
    InboxType,
    IsolatedWorkspace,
    LedgerEvent,
    MemoryEntry,
    MemoryLayer,
    OutcomeContract,
    PlanRevision,
    Profile,
    SandboxPolicy,
    SandboxProbeReport,
    SkillLifecycle,
    SkillPackage,
    WorkspaceDiff,
    WorkUnit,
    WorkUnitStatus,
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


@runtime_checkable
class ControlPlaneStoragePort(GateStoragePort, Protocol):
    """M2 control-plane persistence port for Profiles, Skills, Plans, Units, Memory & Attempts."""

    # Profiles
    def save_profile(self, profile: Profile) -> None: ...

    def get_profile(self, profile_id: str) -> Profile | None: ...

    def list_profiles(
        self, *, lifecycle_state: SkillLifecycle | None = None
    ) -> list[Profile]: ...

    # Skills
    def save_skill(self, skill: SkillPackage) -> None: ...

    def get_skill(self, skill_id: str) -> SkillPackage | None: ...

    def list_skills(
        self, *, lifecycle_state: SkillLifecycle | None = None
    ) -> list[SkillPackage]: ...

    def update_skill_lifecycle(
        self, skill_id: str, lifecycle_state: SkillLifecycle, updated_at: str
    ) -> bool: ...

    # PlanRevisions & WorkUnits
    def save_plan_revision(self, revision: PlanRevision) -> None: ...

    def get_plan_revision(self, revision_id: str) -> PlanRevision | None: ...

    def list_plan_revisions(self, goal_id: str) -> list[PlanRevision]: ...

    def save_work_unit(self, unit: WorkUnit) -> None: ...

    def get_work_unit(self, unit_id: str) -> WorkUnit | None: ...

    def list_work_units(self, revision_id: str) -> list[WorkUnit]: ...

    def update_work_unit_status(self, unit_id: str, status: WorkUnitStatus) -> bool: ...

    # Three-layer local MemoryEntry
    def save_memory_entry(self, entry: MemoryEntry) -> None: ...

    def get_memory_entry(self, entry_id: str) -> MemoryEntry | None: ...

    def list_memory_entries(
        self,
        *,
        layer: MemoryLayer | None = None,
        scope_key: str | None = None,
    ) -> list[MemoryEntry]: ...

    def delete_memory_entry(self, entry_id: str) -> bool: ...

    # Intent-Before-Dispatch Attempts & crash recovery
    def record_attempt_intent(self, attempt: Attempt) -> None: ...

    def complete_attempt(
        self,
        attempt_id: str,
        *,
        status: str,
        exit_code: int | None,
        cmdstream_summary: dict[str, Any],
        finished_at: str,
    ) -> bool: ...

    def get_attempt(self, attempt_id: str) -> tuple[Attempt, str] | None: ...

    def list_attempts(self, unit_id: str) -> list[tuple[Attempt, str]]: ...

    def recover_pending_attempts(self, finished_at: str) -> list[str]: ...
