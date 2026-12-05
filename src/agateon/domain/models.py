"""Pure domain models for Agateon v1.0.0 (zero I/O, zero infrastructure dependencies).

Strictly implements the 9 first-class domain concepts from docs/v1/PRODUCT-BASELINE.md
plus the minimal engineering support value types defined in docs/v1/SYSTEM-TECH-SPEC.md.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any


class GoalStatus(StrEnum):
    ALIGNING = "ALIGNING"
    WAITING_HUMAN = "WAITING_HUMAN"
    RUNNING = "RUNNING"
    VERIFYING = "VERIFYING"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class ClauseProvenance(StrEnum):
    USER_EXPLICIT = "user_explicit"
    MODEL_DERIVED = "model_derived"
    UNCONFIRMED_ASSUMPTION = "unconfirmed_assumption"


class RiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Verdict(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    UNKNOWN = "UNKNOWN"
    NEEDS_HUMAN_DECISION = "NEEDS_HUMAN_DECISION"


class SandboxStatus(StrEnum):
    PASS = "PASS"
    DEGRADED = "DEGRADED"
    FAIL = "FAIL"
    BLOCKED = "BLOCKED"


class SkillLifecycle(StrEnum):
    CANDIDATE = "candidate"
    EXPERIMENTAL = "experimental"
    VERIFIED = "verified"
    REVOKED = "revoked"


class WorkUnitStatus(StrEnum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    BLOCKED = "BLOCKED"


class MemoryLayer(StrEnum):
    USER_PREFERENCE = "user_preference"
    WORKSPACE_KNOWLEDGE = "workspace_knowledge"
    CAPABILITY_INDEX = "capability_index"


class InboxType(StrEnum):
    HUMAN = "human"
    AGENT = "agent"


class InboxKind(StrEnum):
    ASSUMPTION = "assumption"
    ACTION_PROPOSAL = "action_proposal"
    WRITEBACK_CONFLICT = "writeback_conflict"
    ESCALATION = "escalation"
    RUNNER_SIGNAL = "runner_signal"


# ---------------------------------------------------------------------------
# 9 First-Class Domain Concepts
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ContractClause:
    """Single verifiable clause inside an OutcomeContract."""

    id: str
    text: str
    provenance: ClauseProvenance
    risk: RiskLevel = RiskLevel.LOW
    verifiable_by: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise ValueError("ContractClause.id must not be empty")
        if not self.text.strip():
            raise ValueError("ContractClause.text must not be empty")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "text": self.text,
            "provenance": self.provenance.value,
            "risk": self.risk.value,
            "verifiable_by": list(self.verifiable_by),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ContractClause:
        return cls(
            id=str(data["id"]),
            text=str(data["text"]),
            provenance=ClauseProvenance(data["provenance"]),
            risk=RiskLevel(data.get("risk", RiskLevel.LOW.value)),
            verifiable_by=tuple(data.get("verifiable_by", ())),
        )


@dataclass(frozen=True, slots=True)
class OutcomeContract:
    """Immutable-to-models acceptance contract attached to a Goal."""

    contract_id: str
    goal_id: str
    version: int
    clauses: tuple[ContractClause, ...]
    content_hash: str
    parent_hash: str | None = None
    approved_by: str | None = None
    created_at: str = ""

    def __post_init__(self) -> None:
        if self.version < 1:
            raise ValueError("OutcomeContract.version must be >= 1")
        if not self.clauses:
            raise ValueError("OutcomeContract must contain at least one clause")
        seen: set[str] = set()
        for clause in self.clauses:
            if clause.id in seen:
                raise ValueError(f"Duplicate clause id: {clause.id}")
            seen.add(clause.id)

    def clause_ids(self) -> tuple[str, ...]:
        return tuple(c.id for c in self.clauses)

    def user_explicit_ids(self) -> tuple[str, ...]:
        return tuple(c.id for c in self.clauses if c.provenance == ClauseProvenance.USER_EXPLICIT)

    def high_risk_unconfirmed(self) -> tuple[ContractClause, ...]:
        return tuple(
            c
            for c in self.clauses
            if c.provenance == ClauseProvenance.UNCONFIRMED_ASSUMPTION and c.risk == RiskLevel.HIGH
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "contract_id": self.contract_id,
            "goal_id": self.goal_id,
            "version": self.version,
            "parent_hash": self.parent_hash,
            "clauses": [c.to_dict() for c in self.clauses],
            "content_hash": self.content_hash,
            "approved_by": self.approved_by,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> OutcomeContract:
        return cls(
            contract_id=str(data["contract_id"]),
            goal_id=str(data["goal_id"]),
            version=int(data["version"]),
            parent_hash=data.get("parent_hash"),
            clauses=tuple(ContractClause.from_dict(c) for c in data["clauses"]),
            content_hash=str(data["content_hash"]),
            approved_by=data.get("approved_by"),
            created_at=str(data.get("created_at", "")),
        )


@dataclass(frozen=True, slots=True)
class Goal:
    """Concept 1: Top-level mission aggregate root."""

    goal_id: str
    title: str
    workspace_path: str
    status: GoalStatus = GoalStatus.ALIGNING
    active_contract_version: int = 1
    autonomy_policy: dict[str, Any] = field(default_factory=dict)
    follow_up_proposals: tuple[str, ...] = ()
    created_at: str = ""
    updated_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["status"] = self.status.value
        d["follow_up_proposals"] = list(self.follow_up_proposals)
        return d

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Goal:
        return cls(
            goal_id=str(data["goal_id"]),
            title=str(data["title"]),
            workspace_path=str(data["workspace_path"]),
            status=GoalStatus(data.get("status", GoalStatus.ALIGNING.value)),
            active_contract_version=int(data.get("active_contract_version", 1)),
            autonomy_policy=dict(data.get("autonomy_policy", {})),
            follow_up_proposals=tuple(data.get("follow_up_proposals", ())),
            created_at=str(data.get("created_at", "")),
            updated_at=str(data.get("updated_at", "")),
        )


@dataclass(frozen=True, slots=True)
class Profile:
    """Concept 2: Control-plane 6-element orchestration and governance blueprint."""

    profile_id: str
    name: str
    version: int
    spec: dict[str, Any]
    lifecycle_state: SkillLifecycle = SkillLifecycle.CANDIDATE
    updated_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "profile_id": self.profile_id,
            "name": self.name,
            "version": self.version,
            "spec": dict(self.spec),
            "lifecycle_state": self.lifecycle_state.value,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Profile:
        return cls(
            profile_id=str(data["profile_id"]),
            name=str(data["name"]),
            version=int(data["version"]),
            spec=dict(data["spec"]),
            lifecycle_state=SkillLifecycle(data.get("lifecycle_state", "candidate")),
            updated_at=str(data.get("updated_at", "")),
        )


@dataclass(frozen=True, slots=True)
class SkillPackage:
    """Concept 3: AAIF SKILL.md execution equipment provisioned to Harnesses."""

    skill_id: str
    name: str
    source_uri: str
    pinned_version: str
    sha256: str
    declared_permissions: dict[str, Any] = field(default_factory=dict)
    lifecycle_state: SkillLifecycle = SkillLifecycle.CANDIDATE
    updated_at: str = ""

    def __post_init__(self) -> None:
        if len(self.sha256) != 64:
            raise ValueError("SkillPackage.sha256 must be a 64-char hex digest")

    def to_dict(self) -> dict[str, Any]:
        return {
            "skill_id": self.skill_id,
            "name": self.name,
            "source_uri": self.source_uri,
            "pinned_version": self.pinned_version,
            "sha256": self.sha256,
            "declared_permissions": dict(self.declared_permissions),
            "lifecycle_state": self.lifecycle_state.value,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SkillPackage:
        return cls(
            skill_id=str(data["skill_id"]),
            name=str(data["name"]),
            source_uri=str(data["source_uri"]),
            pinned_version=str(data["pinned_version"]),
            sha256=str(data["sha256"]),
            declared_permissions=dict(data.get("declared_permissions", {})),
            lifecycle_state=SkillLifecycle(data.get("lifecycle_state", "candidate")),
            updated_at=str(data.get("updated_at", "")),
        )


@dataclass(frozen=True, slots=True)
class PlanRevision:
    """Concept 4: Living DAG revision under a Goal."""

    revision_id: str
    goal_id: str
    version: int
    graph: dict[str, Any]
    created_at: str = ""


@dataclass(frozen=True, slots=True)
class WorkUnit:
    """Concept 5: Bounded execution unit inside a PlanRevision."""

    unit_id: str
    revision_id: str
    title: str
    status: WorkUnitStatus = WorkUnitStatus.PENDING
    profile_snapshot: dict[str, Any] = field(default_factory=dict)
    scope_grant: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Attempt:
    """Concept 6: Immutable execution attempt of a WorkUnit."""

    attempt_id: str
    unit_id: str
    runner_id: str
    harness_id: str
    sandbox_backend: str
    sandbox_probe_status: SandboxStatus
    injected_skill_hashes: tuple[str, ...] = ()
    exit_code: int | None = None
    cmdstream_summary: dict[str, Any] = field(default_factory=dict)
    started_at: str = ""
    finished_at: str = ""


@dataclass(frozen=True, slots=True)
class Artifact:
    """Concept 7: Open-domain deliverable metadata anchored by SHA-256."""

    artifact_id: str
    goal_id: str
    kind: str
    media_type: str
    path_or_uri: str
    sha256: str
    unit_id: str | None = None
    attempt_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: str = ""

    def __post_init__(self) -> None:
        if len(self.sha256) != 64:
            raise ValueError("Artifact.sha256 must be a 64-char hex digest")


@dataclass(frozen=True, slots=True)
class Evidence:
    """4-field evidence semantics preventing weak local checks from masking goal gaps."""

    verifier_id: str
    executed: bool
    exit_code: int | None
    duration_ms: int
    scope_covered: tuple[str, ...]
    claims_proven: tuple[str, ...]
    uncovered_gaps: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.verifier_id.strip():
            raise ValueError("Evidence.verifier_id must not be empty")
        if self.duration_ms < 0:
            raise ValueError("Evidence.duration_ms must be >= 0")

    def to_dict(self) -> dict[str, Any]:
        return {
            "verifier_id": self.verifier_id,
            "executed": self.executed,
            "exit_code": self.exit_code,
            "duration_ms": self.duration_ms,
            "scope_covered": list(self.scope_covered),
            "claims_proven": list(self.claims_proven),
            "uncovered_gaps": list(self.uncovered_gaps),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Evidence:
        return cls(
            verifier_id=str(data["verifier_id"]),
            executed=bool(data["executed"]),
            exit_code=data.get("exit_code"),
            duration_ms=int(data["duration_ms"]),
            scope_covered=tuple(data.get("scope_covered", ())),
            claims_proven=tuple(data.get("claims_proven", ())),
            uncovered_gaps=tuple(data.get("uncovered_gaps", ())),
        )


@dataclass(frozen=True, slots=True)
class AssuranceRecord:
    """Concept 8: WorkUnit-level or Goal-level verification verdict with structured evidence."""

    record_id: str
    scope_type: str  # "work_unit" | "goal"
    target_id: str
    tier: int  # 1 | 2 | 3
    verdict: Verdict
    evidence: tuple[Evidence, ...]
    created_at: str = ""

    def __post_init__(self) -> None:
        if self.scope_type not in {"work_unit", "goal"}:
            raise ValueError(f"Invalid scope_type: {self.scope_type}")
        if self.tier not in {1, 2, 3}:
            raise ValueError(f"Invalid verification tier: {self.tier}")


@dataclass(frozen=True, slots=True)
class MemoryEntry:
    """Concept 9: Vendor-neutral local memory record."""

    entry_id: str
    layer: MemoryLayer
    scope_key: str
    content: str
    source_ref: str = ""
    updated_at: str = ""


# ---------------------------------------------------------------------------
# Engineering Support Value Objects (non-concept runtime / audit / port DTOs)
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ActionGrant:
    """Unforgeable HMAC-authenticated bounded authorization token."""

    grant_id: str
    goal_id: str
    token_hmac: str
    scope: dict[str, Any]
    expires_at: str
    budget_limit: int
    budget_used: int = 0
    revoked_at: str | None = None
    created_event_hash: str = ""


@dataclass(frozen=True, slots=True)
class InboxItem:
    """Unified Human/Agent inbox record."""

    item_id: str
    goal_id: str
    inbox_type: InboxType
    kind: InboxKind
    payload: dict[str, Any]
    status: str = "OPEN"
    decided_by: str | None = None
    created_at: str = ""
    decided_at: str | None = None


@dataclass(frozen=True, slots=True)
class LedgerEvent:
    """Append-only SHA-256 hash-chain audit event."""

    seq: int
    event_id: str
    goal_id: str
    event_type: str
    payload: dict[str, Any]
    prev_hash: str
    event_hash: str
    created_at: str


@dataclass(frozen=True, slots=True)
class SandboxPolicy:
    """Execution-time OS sandbox constraints passed to SandboxBackend."""

    writable_dir: str
    allow_network: bool = False
    readonly_paths: tuple[str, ...] = ()
    minimal_env: dict[str, str] = field(default_factory=dict)
    minimal_credential_mounts: tuple[str, ...] = ()
    hide_host_home: bool = True


@dataclass(frozen=True, slots=True)
class SandboxProbeReport:
    """Runtime positive/negative sandbox probe result."""

    backend: str
    status: SandboxStatus
    fs_isolated: bool
    net_isolated: bool
    positive_controls: dict[str, bool]
    escape_tests: dict[str, bool]
    probed_at: str
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "backend": self.backend,
            "status": self.status.value,
            "fs_isolated": self.fs_isolated,
            "net_isolated": self.net_isolated,
            "positive_controls": dict(self.positive_controls),
            "escape_tests": dict(self.escape_tests),
            "probed_at": self.probed_at,
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SandboxProbeReport:
        return cls(
            backend=str(data["backend"]),
            status=SandboxStatus(data["status"]),
            fs_isolated=bool(data["fs_isolated"]),
            net_isolated=bool(data["net_isolated"]),
            positive_controls=dict(data["positive_controls"]),
            escape_tests=dict(data["escape_tests"]),
            probed_at=str(data["probed_at"]),
            notes=str(data.get("notes", "")),
        )


@dataclass(frozen=True, slots=True)
class IsolatedWorkspace:
    """Handle to an execution-time isolated workspace."""

    kind: str
    run_id: str
    source_dir: str
    working_dir: str
    baseline_hashes: dict[str, str] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class WorkspaceDiff:
    """Summary of changes produced inside an isolated workspace."""

    added: tuple[str, ...] = ()
    modified: tuple[str, ...] = ()
    deleted: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class WriteBackResult:
    """Result of controlled write-back from isolated workspace to source_dir."""

    applied: bool
    conflict_files: tuple[str, ...] = ()
    backup_ref: str | None = None
    message: str = ""


@dataclass(frozen=True, slots=True)
class HarnessCapabilities:
    """Probed runtime capabilities of an installed Harness."""

    harness_id: str
    available: bool
    version: str = ""
    supports_json_stream: bool = False
    supports_worktree: bool = False
    supports_os_sandbox: bool = False
    supports_skill_dir: bool = False
    tiers: tuple[str, ...] = ("standard",)


@dataclass(frozen=True, slots=True)
class AttemptRequest:
    """Inputs to construct a Harness CLI execution command."""

    prompt: str
    working_dir: str
    tier: str = "standard"
    read_only: bool = False
    output_schema: dict[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class CmdStreamEvent:
    """Normalized activity event parsed from a Harness stream."""

    kind: str
    summary: str
    raw_type: str = ""


@dataclass(frozen=True, slots=True)
class VerifiableReceipt:
    """Concise, evidence-backed delivery receipt anchored by the SHA-256 ledger."""

    receipt_version: int
    goal_id: str
    contract_version: int
    contract_hash: str
    verdict: Verdict
    clause_results: tuple[dict[str, Any], ...]
    unconfirmed_assumptions: tuple[str, ...]
    diff_summary: dict[str, int]
    artifact_ids: tuple[str, ...]
    follow_up_proposals: tuple[str, ...]
    ledger_head_hash: str
    event_count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "receipt_version": self.receipt_version,
            "goal_id": self.goal_id,
            "contract_version": self.contract_version,
            "contract_hash": self.contract_hash,
            "verdict": self.verdict.value,
            "clause_results": list(self.clause_results),
            "unconfirmed_assumptions": list(self.unconfirmed_assumptions),
            "diff_summary": dict(self.diff_summary),
            "artifact_ids": list(self.artifact_ids),
            "follow_up_proposals": list(self.follow_up_proposals),
            "ledger_head_hash": self.ledger_head_hash,
            "event_count": self.event_count,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> VerifiableReceipt:
        return cls(
            receipt_version=int(data["receipt_version"]),
            goal_id=str(data["goal_id"]),
            contract_version=int(data["contract_version"]),
            contract_hash=str(data["contract_hash"]),
            verdict=Verdict(data["verdict"]),
            clause_results=tuple(data.get("clause_results", ())),
            unconfirmed_assumptions=tuple(data.get("unconfirmed_assumptions", ())),
            diff_summary=dict(data.get("diff_summary", {})),
            artifact_ids=tuple(data.get("artifact_ids", ())),
            follow_up_proposals=tuple(data.get("follow_up_proposals", ())),
            ledger_head_hash=str(data["ledger_head_hash"]),
            event_count=int(data["event_count"]),
        )
