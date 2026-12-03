"""Agateon v0.9.0 Core Domain Entities & Contract Freezing (M1: 5 Entities + ProfileSpec)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Any

from agate.core.claims import Claim
from agate.core.states import (
    ASSURANCE_VERDICTS,
    DISPATCH_STATES,
    TASK_STATES,
    WORK_UNIT_STATES,
    InvalidStateError,
    validate_assurance_verdict,
    validate_failure_class,
    validate_unknown_reason,
)


def canonical_json(obj: Any) -> str:
    """Deterministic compact JSON serialization (inherited from TAG0050 / agate_common)."""
    return json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(",", ":"))


def lf_normalized_sha256(text: str) -> str:
    """LF-normalized UTF-8 SHA-256 digest (TAG0050 contract snapshot standard)."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class IntentSpec:
    raw_input: str
    constraints: list[str] = field(default_factory=list)
    non_goals: list[str] = field(default_factory=list)
    source_refs: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not isinstance(self.raw_input, str) or not self.raw_input.strip():
            raise ValueError("IntentSpec.raw_input 不能为空字符串")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> IntentSpec:
        if not isinstance(data, dict):
            raise ValueError("IntentSpec 数据必须为 dict（禁止退化为纯自然语言字符串）")
        return cls(
            raw_input=str(data.get("raw_input", "")),
            constraints=[str(x) for x in data.get("constraints", [])],
            non_goals=[str(x) for x in data.get("non_goals", [])],
            source_refs=[str(x) for x in data.get("source_refs", [])],
        )


@dataclass(frozen=True)
class OutcomeCriterion:
    criterion_id: str
    description: str
    verify_cmd: str | None = None
    expected_files: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.criterion_id.strip() or not self.description.strip():
            raise ValueError("OutcomeCriterion 的 criterion_id 与 description 不能为空")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> OutcomeCriterion:
        return cls(
            criterion_id=str(data.get("criterion_id", "")),
            description=str(data.get("description", "")),
            verify_cmd=str(data["verify_cmd"]) if data.get("verify_cmd") is not None else None,
            expected_files=[str(x) for x in data.get("expected_files", [])],
        )


@dataclass(frozen=True)
class OutcomeSpec:
    criteria: list[OutcomeCriterion]
    non_goals: list[str] = field(default_factory=list)
    residual_risk: str = ""
    claims: list[Claim] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.criteria:
            raise ValueError("OutcomeSpec.criteria 必须包含至少 1 条可验证判定标准")

    def all_claims_verified(self) -> bool:
        """Return True if all declared claims are in VERIFIED status (or if no claims declared)."""
        return all(c.status == "VERIFIED" for c in self.claims)

    def to_dict(self) -> dict[str, Any]:
        return {
            "criteria": [c.to_dict() for c in self.criteria],
            "non_goals": list(self.non_goals),
            "residual_risk": self.residual_risk,
            "claims": [cl.to_dict() for cl in self.claims],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> OutcomeSpec:
        if not isinstance(data, dict):
            raise ValueError("OutcomeSpec 数据必须为 dict")
        raw_criteria = data.get("criteria") or []
        raw_claims = data.get("claims") or []
        return cls(
            criteria=[OutcomeCriterion.from_dict(c) for c in raw_criteria],
            non_goals=[str(x) for x in data.get("non_goals", [])],
            residual_risk=str(data.get("residual_risk", "")),
            claims=[Claim.from_dict(cl) for cl in raw_claims],
        )


@dataclass(frozen=True)
class ScopeSpec:
    included_paths: list[str] = field(default_factory=list)
    excluded_paths: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "included_paths": list(self.included_paths),
            "excluded_paths": list(self.excluded_paths),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ScopeSpec:
        return cls(
            included_paths=[str(x) for x in data.get("included_paths", [])],
            excluded_paths=[str(x) for x in data.get("excluded_paths", [])],
        )


@dataclass(frozen=True)
class VerifySpec:
    commands: list[str] = field(default_factory=list)
    timeout_seconds: int = 120

    def to_dict(self) -> dict[str, Any]:
        return {
            "commands": list(self.commands),
            "timeout_seconds": int(self.timeout_seconds),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> VerifySpec:
        return cls(
            commands=[str(x) for x in data.get("commands", [])],
            timeout_seconds=int(data.get("timeout_seconds", 120)),
        )


@dataclass(frozen=True)
class CandidateSpec:
    candidate_id: str
    adapter_name: str
    model: str | None = None
    command_template: list[str] | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CandidateSpec:
        cmd_tpl = data.get("command_template")
        return cls(
            candidate_id=str(data["candidate_id"]),
            adapter_name=str(data["adapter_name"]),
            model=str(data["model"]) if data.get("model") is not None else None,
            command_template=[str(x) for x in cmd_tpl] if isinstance(cmd_tpl, list) else None,
        )


@dataclass(frozen=True)
class ProfileSpec:
    """Versioned configuration contract (not a core mutable runtime table)."""

    profile_id: str
    profile_version: str
    policy_version: str
    description: str
    candidates: list[CandidateSpec]
    max_attempts: int = 2
    cooldown_seconds: int = 120
    default_verify_timeout_seconds: int = 120
    isolation_mode: str = "git_worktree"
    default_verify_commands: list[str] = field(default_factory=list)
    require_worktree_scope_audit: bool = True
    require_claims_evidence: bool = False
    require_semantic_review: bool = False
    role_templates: dict[str, str] = field(default_factory=dict)
    raw_content_sha256: str = ""

    def __post_init__(self) -> None:
        if not self.profile_id.strip() or not self.profile_version.strip():
            raise ValueError("ProfileSpec 必须声明非空 profile_id 与 profile_version")
        if not self.candidates:
            raise ValueError("ProfileSpec.candidates 必须声明至少 1 个候选")
        if self.isolation_mode not in ("git_worktree", "workspace"):
            raise ValueError(f"不支持的 isolation_mode: {self.isolation_mode!r}")

    def compute_sha256(self) -> str:
        if self.raw_content_sha256:
            return self.raw_content_sha256
        payload = {
            "profile_id": self.profile_id,
            "profile_version": self.profile_version,
            "policy_version": self.policy_version,
            "description": self.description,
            "candidates": [c.to_dict() for c in self.candidates],
            "max_attempts": self.max_attempts,
            "cooldown_seconds": self.cooldown_seconds,
            "default_verify_timeout_seconds": self.default_verify_timeout_seconds,
            "isolation_mode": self.isolation_mode,
            "default_verify_commands": list(self.default_verify_commands),
            "require_worktree_scope_audit": self.require_worktree_scope_audit,
            "require_claims_evidence": self.require_claims_evidence,
            "require_semantic_review": self.require_semantic_review,
            "role_templates": dict(sorted(self.role_templates.items())),
        }
        return lf_normalized_sha256(canonical_json(payload))


@dataclass(frozen=True)
class DispatchContract:
    """Frozen immutable contract persisted per Dispatch attempt (BDD-11)."""

    contract_schema_version: str
    dispatch_id: str
    task_id: str
    work_unit_id: str
    profile_id: str
    profile_version: str
    profile_content_sha256: str
    policy_version: str
    context_view_path: str
    context_view_sha256: str
    candidate_id: str
    adapter_name: str
    objective: str
    scope: ScopeSpec
    expected_outputs: list[str]
    verify_spec: VerifySpec

    def to_dict(self) -> dict[str, Any]:
        return {
            "contract_schema_version": self.contract_schema_version,
            "dispatch_id": self.dispatch_id,
            "task_id": self.task_id,
            "work_unit_id": self.work_unit_id,
            "profile_id": self.profile_id,
            "profile_version": self.profile_version,
            "profile_content_sha256": self.profile_content_sha256,
            "policy_version": self.policy_version,
            "context_view_path": self.context_view_path,
            "context_view_sha256": self.context_view_sha256,
            "candidate_id": self.candidate_id,
            "adapter_name": self.adapter_name,
            "objective": self.objective,
            "scope": self.scope.to_dict(),
            "expected_outputs": list(self.expected_outputs),
            "verify_spec": self.verify_spec.to_dict(),
        }

    def to_canonical_json(self) -> str:
        return canonical_json(self.to_dict())

    def contract_sha256(self) -> str:
        return lf_normalized_sha256(self.to_canonical_json())

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DispatchContract:
        return cls(
            contract_schema_version=str(data["contract_schema_version"]),
            dispatch_id=str(data["dispatch_id"]),
            task_id=str(data["task_id"]),
            work_unit_id=str(data["work_unit_id"]),
            profile_id=str(data["profile_id"]),
            profile_version=str(data["profile_version"]),
            profile_content_sha256=str(data["profile_content_sha256"]),
            policy_version=str(data["policy_version"]),
            context_view_path=str(data["context_view_path"]),
            context_view_sha256=str(data["context_view_sha256"]),
            candidate_id=str(data["candidate_id"]),
            adapter_name=str(data["adapter_name"]),
            objective=str(data.get("objective", "")),
            scope=ScopeSpec.from_dict(data.get("scope") or {}),
            expected_outputs=[str(x) for x in data.get("expected_outputs", [])],
            verify_spec=VerifySpec.from_dict(data.get("verify_spec") or {}),
        )


@dataclass
class Task:
    """Core Entity 1/5: Human-level fulfillment unit."""

    task_id: str
    title: str
    intent: IntentSpec
    outcome: OutcomeSpec
    profile_id: str
    profile_version: str
    profile_sha256: str
    status: str = "DRAFT"
    created_at: str = ""
    updated_at: str = ""

    def __post_init__(self) -> None:
        if self.status not in TASK_STATES:
            raise InvalidStateError(f"Task.status 非法: {self.status!r}")


@dataclass
class WorkUnit:
    """Core Entity 2/5: MVWU bounded verifiable work unit."""

    wu_id: str
    task_id: str
    objective: str
    scope: ScopeSpec
    expected_outputs: list[str]
    verify_spec: VerifySpec
    profile_bindings: list[str] = field(default_factory=list)
    recovery_policy: dict[str, Any] = field(default_factory=lambda: {"max_verify_retries": 1})
    status: str = "PENDING"
    created_at: str = ""
    updated_at: str = ""

    def __post_init__(self) -> None:
        if self.status not in WORK_UNIT_STATES:
            raise InvalidStateError(f"WorkUnit.status 非法: {self.status!r}")


@dataclass
class Dispatch:
    """Core Entity 3/5: Single dispatch attempt merged with execution record."""

    dispatch_id: str
    wu_id: str
    idempotency_key: str
    attempt_no: int
    adapter_name: str
    candidate_id: str
    contract_schema_version: str
    profile_id: str
    profile_version: str
    profile_content_sha256: str
    policy_version: str
    contract: DispatchContract
    context_view_path: str
    context_view_sha256: str
    worktree_path: str | None = None
    base_commit_sha: str | None = None
    external_ref: str | None = None
    status: str = "CREATED"
    failure_class: str | None = None
    unknown_reason: str | None = None
    artifacts: list[str] = field(default_factory=list)
    changeset: dict[str, Any] = field(default_factory=dict)
    started_at: str = ""
    finished_at: str | None = None

    def __post_init__(self) -> None:
        if self.status not in DISPATCH_STATES:
            raise InvalidStateError(f"Dispatch.status 非法: {self.status!r}")
        validate_failure_class(self.failure_class)
        validate_unknown_reason(self.unknown_reason)


@dataclass(frozen=True)
class EvidenceItem:
    kind: str
    observed_at: str
    command: str | None = None
    exit_code: int | None = None
    artifact_path: str | None = None
    sha256: str | None = None
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> EvidenceItem:
        return cls(
            kind=str(data.get("kind", "")),
            observed_at=str(data.get("observed_at", "")),
            command=str(data["command"]) if data.get("command") is not None else None,
            exit_code=int(data["exit_code"]) if data.get("exit_code") is not None else None,
            artifact_path=str(data["artifact_path"]) if data.get("artifact_path") is not None else None,
            sha256=str(data["sha256"]) if data.get("sha256") is not None else None,
            detail=str(data.get("detail", "")),
        )


@dataclass
class AssuranceRecord:
    """Core Entity 4/5: Independent four-state verification record with structured Evidence."""

    assurance_id: str
    wu_id: str
    dispatch_id: str
    verdict: str
    evidence: list[EvidenceItem]
    verifier_meta: dict[str, Any]
    unknown_reason: str | None = None
    created_at: str = ""

    def __post_init__(self) -> None:
        validate_assurance_verdict(self.verdict)
        validate_unknown_reason(self.unknown_reason)
        if self.verdict not in ASSURANCE_VERDICTS:
            raise InvalidStateError(f"AssuranceRecord.verdict 非法: {self.verdict!r}")


@dataclass(frozen=True)
class Event:
    """Core Entity 5/5: Append-only transactional operational event."""

    seq: int
    task_id: str
    entity_type: str
    entity_id: str
    event_type: str
    payload: dict[str, Any]
    ts: str
