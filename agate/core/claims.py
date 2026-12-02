"""Agateon v0.9.0 M2 First-Class Claim Model & Scope-Change Classifier (TAG0053 Wave 1).

Provides:
  - `Claim`: structured assertion with `claim_id`, `statement`, `status`
    (`UNVERIFIED` / `VERIFIED` / `REFUTED` / `CONTESTED`), `evidence_refs`, and `uncertainty_note`.
  - `ScopeChangeAssessment`: classifies a mid-flight scope change into
    `LOCAL_ADJUSTMENT` | `REPLAN_REQUIRED` | `HUMAN_APPROVAL_REQUIRED`
    without losing already verified history.
"""

from __future__ import annotations

import posixpath
from dataclasses import asdict, dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from agate.core.models import ScopeSpec

CLAIM_STATUSES: tuple[str, ...] = (
    "UNVERIFIED",
    "VERIFIED",
    "REFUTED",
    "CONTESTED",
)

SCOPE_CHANGE_TIERS: tuple[str, ...] = (
    "LOCAL_ADJUSTMENT",
    "REPLAN_REQUIRED",
    "HUMAN_APPROVAL_REQUIRED",
)


def _norm(p: str) -> str:
    raw = p.replace("\\", "/").strip()
    while raw.startswith("./"):
        raw = raw[2:]
    return posixpath.normpath(raw.rstrip("/")).lower() if raw else ""


def _is_under_any(path: str, prefixes: list[str]) -> bool:
    p = _norm(path)
    if not p:
        return False
    for pref in prefixes:
        r = _norm(pref)
        if not r or p == r or p.startswith(r + "/"):
            return True
    return False


@dataclass(frozen=True)
class Claim:
    """First-class verifiable claim for Research / Engineering / General tasks."""

    claim_id: str
    statement: str
    status: str = "UNVERIFIED"
    evidence_refs: list[str] = field(default_factory=list)
    uncertainty_note: str = ""

    def __post_init__(self) -> None:
        if not self.claim_id.strip() or not self.statement.strip():
            raise ValueError("Claim.claim_id 与 statement 不能为空")
        if self.status not in CLAIM_STATUSES:
            raise ValueError(f"Claim.status 非法: {self.status!r}（允许值: {CLAIM_STATUSES}）")
        if self.status == "VERIFIED" and not any(str(r).strip() for r in self.evidence_refs):
            raise ValueError(
                f"Claim {self.claim_id!r} 状态为 VERIFIED 时必须绑定至少 1 条非空 evidence_refs（禁止无证据断言完成）"
            )

    def with_evaluation(
        self,
        new_status: str,
        evidence_refs: list[str] | None = None,
        uncertainty_note: str | None = None,
    ) -> Claim:
        merged_refs = list(self.evidence_refs)
        for r in evidence_refs or []:
            if r not in merged_refs:
                merged_refs.append(r)
        return Claim(
            claim_id=self.claim_id,
            statement=self.statement,
            status=new_status,
            evidence_refs=merged_refs,
            uncertainty_note=self.uncertainty_note if uncertainty_note is None else uncertainty_note,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Claim:
        return cls(
            claim_id=str(data.get("claim_id", "")),
            statement=str(data.get("statement", "")),
            status=str(data.get("status", "UNVERIFIED")),
            evidence_refs=[str(x) for x in data.get("evidence_refs", [])],
            uncertainty_note=str(data.get("uncertainty_note", "")),
        )


@dataclass(frozen=True)
class ScopeChangeAssessment:
    """Deterministic classification of a proposed WorkUnit / Task scope change."""

    tier: str
    reasons: list[str]
    preserved_verified_claims: list[str] = field(default_factory=list)
    newly_added_paths: list[str] = field(default_factory=list)
    removed_excluded_paths: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.tier not in SCOPE_CHANGE_TIERS:
            raise ValueError(f"ScopeChangeAssessment.tier 非法: {self.tier!r}")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def classify_scope_change(
    original_scope: ScopeSpec,
    proposed_scope: ScopeSpec,
    original_non_goals: list[str] | None = None,
    proposed_non_goals: list[str] | None = None,
    verified_claim_ids: list[str] | None = None,
) -> ScopeChangeAssessment:
    """Classify a scope change into LOCAL_ADJUSTMENT / REPLAN_REQUIRED / HUMAN_APPROVAL_REQUIRED."""
    preserved = sorted(set(verified_claim_ids or []))
    orig_exc = {_norm(p) for p in original_scope.excluded_paths if _norm(p)}
    prop_exc = {_norm(p) for p in proposed_scope.excluded_paths if _norm(p)}

    removed_exc = sorted(orig_exc - prop_exc)
    touched_exc = [
        p
        for p in proposed_scope.included_paths
        if _is_under_any(p, list(original_scope.excluded_paths))
    ]
    orig_ng = {s.strip() for s in (original_non_goals or []) if s.strip()}
    prop_ng = {s.strip() for s in (proposed_non_goals or []) if s.strip()}
    dropped_ng = sorted(orig_ng - prop_ng) if proposed_non_goals is not None else []

    reasons: list[str] = []
    if removed_exc:
        reasons.append(f"removed_excluded_paths:{removed_exc}")
    if touched_exc:
        reasons.append(f"included_overlaps_excluded:{touched_exc}")
    if dropped_ng:
        reasons.append(f"dropped_non_goals:{dropped_ng}")
    if original_scope.included_paths and not proposed_scope.included_paths:
        reasons.append("removed_included_paths_boundary")

    if reasons:
        return ScopeChangeAssessment(
            tier="HUMAN_APPROVAL_REQUIRED",
            reasons=reasons,
            preserved_verified_claims=preserved,
            removed_excluded_paths=removed_exc,
        )

    outside_inc: list[str] = []
    if original_scope.included_paths:
        for p in proposed_scope.included_paths:
            if not _is_under_any(p, list(original_scope.included_paths)):
                outside_inc.append(p)

    if outside_inc:
        return ScopeChangeAssessment(
            tier="REPLAN_REQUIRED",
            reasons=[f"expanded_outside_original_included_paths:{outside_inc}"],
            preserved_verified_claims=preserved,
            newly_added_paths=outside_inc,
        )

    return ScopeChangeAssessment(
        tier="LOCAL_ADJUSTMENT",
        reasons=["within_authorized_boundary"],
        preserved_verified_claims=preserved,
    )
