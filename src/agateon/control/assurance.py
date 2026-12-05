"""Tiered Evidence-Gap Assurance Engine for Agateon v1.0.0.

Implements T006 + T107 (G2-C6) tiered verification semantics:
- Enforces the 4-field `Evidence` contract (`executed`, `scope_covered`,
  `claims_proven`, `uncovered_gaps`).
- Guarantees that passing local tests missing even a single `user_explicit`
  clause NEVER produce a false `Verdict.PASS`.
- Blocks `PASS` when high-risk `unconfirmed_assumption` clauses remain open
  (`Verdict.NEEDS_HUMAN_DECISION`).
- Supports optional Tier 3 heterogeneous cross-review (different harness_id or
  different model_family) with code-level anti-spoofing enforcement
  (`HomogeneousTier3Error`).
- Enforces defect-class stopping rules: clearing P0/P1 allows delivery while
  recording P2/P3 advisories (plus optional usage/revision_count) in the
  receipt without triggering rework loops.
- Gracefully degrades single-harness environments to Tier 1 + Tier 2 without
  blocking delivery, recording explicit `uncovered_gaps` and review boundaries
  in both `AssuranceRecord` and `VerifiableReceipt`.

Strict hexagonal boundary:
- Only imports stdlib, `agateon.domain`, and `agateon.plugins`.
- Never imports `agateon.storage`, `agateon.isolation`, or `agateon.adapters`.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from agateon.domain.models import (
    AssuranceRecord,
    ClauseProvenance,
    Evidence,
    OutcomeContract,
    RiskLevel,
    Verdict,
)
from agateon.plugins.protocols import StoragePort

_VALID_SEVERITIES = frozenset({"P0", "P1", "P2", "P3"})
_BLOCKING_SEVERITIES = frozenset({"P0", "P1"})


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


class HomogeneousTier3Error(ValueError):
    """Raised when a same-harness, same-family reviewer attempts to claim Tier 3."""


@dataclass(frozen=True, slots=True)
class ReviewerIdentity:
    """Identifies a worker or reviewer by harness_id and optional model_family."""

    harness_id: str
    model_family: str = ""

    def __post_init__(self) -> None:
        if not self.harness_id.strip():
            raise ValueError("ReviewerIdentity.harness_id must not be empty")

    def to_dict(self) -> dict[str, str]:
        return {
            "harness_id": self.harness_id,
            "model_family": self.model_family,
        }


@dataclass(frozen=True, slots=True)
class ReviewDefect:
    """Structured defect produced by Tier 2 or Tier 3 review."""

    severity: str  # "P0" | "P1" | "P2" | "P3"
    clause_id: str
    summary: str

    def __post_init__(self) -> None:
        sev = self.severity.strip().upper()
        if sev not in _VALID_SEVERITIES:
            raise ValueError(f"Invalid defect severity: {self.severity!r}; expected P0..P3")
        if not self.summary.strip():
            raise ValueError("ReviewDefect.summary must not be empty")

    @property
    def normalized_severity(self) -> str:
        return self.severity.strip().upper()

    @property
    def is_blocking(self) -> bool:
        return self.normalized_severity in _BLOCKING_SEVERITIES

    def to_dict(self) -> dict[str, str]:
        return {
            "severity": self.normalized_severity,
            "clause_id": self.clause_id,
            "summary": self.summary,
        }


@dataclass(frozen=True, slots=True)
class ReviewBoundarySelection:
    """Selected verification tier and explicit independence boundary."""

    selected_tier: int  # 2 | 3
    requested_tier: int  # 2 | 3
    degraded_from_tier3: bool
    worker: ReviewerIdentity
    reviewer: ReviewerIdentity
    boundary_note: str
    uncovered_boundary_gaps: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "selected_tier": self.selected_tier,
            "requested_tier": self.requested_tier,
            "degraded_from_tier3": self.degraded_from_tier3,
            "worker": self.worker.to_dict(),
            "reviewer": self.reviewer.to_dict(),
            "boundary_note": self.boundary_note,
            "uncovered_boundary_gaps": list(self.uncovered_boundary_gaps),
        }


@dataclass(frozen=True, slots=True)
class TieredReviewOutcome:
    """Outcome of Tier 2 or Tier 3 review under defect-class stopping rules."""

    selection: ReviewBoundarySelection
    evidence: Evidence
    blocking_defects: tuple[ReviewDefect, ...]
    advisory_defects: tuple[ReviewDefect, ...]
    rework_required: bool
    usage: dict[str, Any]
    revision_count: int = 1

    def receipt_notes(self) -> tuple[str, ...]:
        """Format advisory P2/P3 notes, boundary disclosures, and optional usage/revision_count."""
        notes: list[str] = []
        if self.selection.degraded_from_tier3:
            notes.append(f"[review_boundary] {self.selection.boundary_note}")
            for gap in self.selection.uncovered_boundary_gaps:
                notes.append(f"[uncovered_gap] {gap}")
        for defect in self.advisory_defects:
            notes.append(
                f"[{defect.normalized_severity}:{defect.clause_id or 'general'}] {defect.summary}"
            )
        usage_status = str(self.usage.get("status", "unavailable"))
        if usage_status == "available" and "total_tokens" in self.usage:
            notes.append(
                f"[review_metrics] tier={self.selection.selected_tier} "
                f"revision_count={self.revision_count} "
                f"usage_total_tokens={self.usage['total_tokens']}"
            )
        else:
            notes.append(
                f"[review_metrics] tier={self.selection.selected_tier} "
                f"revision_count={self.revision_count} usage=unavailable"
            )
        return tuple(notes)

    def to_dict(self) -> dict[str, Any]:
        return {
            "selection": self.selection.to_dict(),
            "blocking_defects": [d.to_dict() for d in self.blocking_defects],
            "advisory_defects": [d.to_dict() for d in self.advisory_defects],
            "rework_required": self.rework_required,
            "usage": dict(self.usage),
            "revision_count": self.revision_count,
            "uncovered_gaps": list(self.evidence.uncovered_gaps),
        }


@dataclass(frozen=True, slots=True)
class Tier2ReviewPlan:
    """Focused Tier 2 verification plan centered on uncovered gaps + high-risk spot checks."""

    uncovered_clause_ids: tuple[str, ...]
    high_risk_spot_check_ids: tuple[str, ...]
    unexecuted_verifier_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class GoalAssuranceReport:
    """Structured Goal-level assurance adjudication result."""

    record: AssuranceRecord
    verdict: Verdict
    clause_statuses: dict[str, str]
    missing_user_explicit: tuple[str, ...]
    missing_other_clauses: tuple[str, ...]
    high_risk_unconfirmed: tuple[str, ...]
    tier2_plan: Tier2ReviewPlan
    boundary_uncovered_gaps: tuple[str, ...] = ()


class AssuranceEngine:
    """Deterministic evidence-gap verifier and Goal verdict adjudicator."""

    @staticmethod
    def validate_tier3_heterogeneity(
        worker: ReviewerIdentity,
        reviewer: ReviewerIdentity,
    ) -> None:
        """Code-level guard preventing homogeneous (same harness + same family) Tier 3 claims."""
        w_harness = worker.harness_id.strip().lower()
        r_harness = reviewer.harness_id.strip().lower()
        w_family = worker.model_family.strip().lower()
        r_family = reviewer.model_family.strip().lower()

        different_harness = w_harness != r_harness
        different_family = bool(w_family and r_family and w_family != r_family)
        if not (different_harness or different_family):
            raise HomogeneousTier3Error(
                f"Tier 3 cross-review requires a different harness or model_family "
                f"(worker={worker.harness_id}/{worker.model_family or 'unknown'}, "
                f"reviewer={reviewer.harness_id}/{reviewer.model_family or 'unknown'})"
            )

    def select_review_tier(
        self,
        contract: OutcomeContract,
        *,
        worker: ReviewerIdentity,
        available_reviewers: Sequence[ReviewerIdentity] = (),
        require_tier3_on_high_risk: bool = True,
    ) -> ReviewBoundarySelection:
        """Select Tier 3 heterogeneous review when eligible, or honestly degrade to Tier 2."""
        has_high_risk = any(c.risk == RiskLevel.HIGH for c in contract.clauses)
        if has_high_risk and require_tier3_on_high_risk:
            for candidate in available_reviewers:
                try:
                    self.validate_tier3_heterogeneity(worker, candidate)
                except HomogeneousTier3Error:
                    continue
                return ReviewBoundarySelection(
                    selected_tier=3,
                    requested_tier=3,
                    degraded_from_tier3=False,
                    worker=worker,
                    reviewer=candidate,
                    boundary_note=(
                        f"Tier 3 heterogeneous cross-review "
                        f"({worker.harness_id} -> {candidate.harness_id})"
                    ),
                    uncovered_boundary_gaps=(),
                )

            gap = f"tier3_cross_source_review_unavailable:single_harness({worker.harness_id})"
            return ReviewBoundarySelection(
                selected_tier=2,
                requested_tier=3,
                degraded_from_tier3=True,
                worker=worker,
                reviewer=worker,
                boundary_note=(
                    f"Single-harness fallback ({worker.harness_id}): executed Tier 1 + Tier 2 "
                    "isolated-context review; Tier 3 heterogeneous cross-review unavailable "
                    "(same-family blind spots not independently eliminated)."
                ),
                uncovered_boundary_gaps=(gap,),
            )

        return ReviewBoundarySelection(
            selected_tier=2,
            requested_tier=2,
            degraded_from_tier3=False,
            worker=worker,
            reviewer=worker,
            boundary_note=(
                f"Tier 2 single-harness isolated-context review ({worker.harness_id})."
            ),
            uncovered_boundary_gaps=(),
        )

    def evaluate_review_defects(
        self,
        selection: ReviewBoundarySelection,
        *,
        defects: Sequence[ReviewDefect],
        scope_covered: Sequence[str],
        duration_ms: int = 0,
        usage: Mapping[str, Any] | None = None,
        revision_count: int = 1,
    ) -> TieredReviewOutcome:
        """Apply defect-class stopping rules (P0/P1 block; P2/P3 record without rework)."""
        if selection.selected_tier == 3:
            self.validate_tier3_heterogeneity(selection.worker, selection.reviewer)

        blocking = tuple(d for d in defects if d.is_blocking)
        advisory = tuple(d for d in defects if not d.is_blocking)
        rework_required = len(blocking) > 0

        verifier_id = f"tier{selection.selected_tier}:{selection.reviewer.harness_id}"
        covered = tuple(dict.fromkeys(scope_covered))
        if rework_required:
            exit_code = 1
            claims_proven: tuple[str, ...] = ()
        else:
            exit_code = 0
            claims_proven = (
                f"{selection.boundary_note} (P0/P1=0, P2/P3={len(advisory)})",
            )

        evidence = Evidence(
            verifier_id=verifier_id,
            executed=True,
            exit_code=exit_code,
            duration_ms=max(0, duration_ms),
            scope_covered=covered,
            claims_proven=claims_proven,
            uncovered_gaps=selection.uncovered_boundary_gaps,
        )
        normalized_usage = dict(usage) if usage is not None else {"status": "unavailable"}
        return TieredReviewOutcome(
            selection=selection,
            evidence=evidence,
            blocking_defects=blocking,
            advisory_defects=advisory,
            rework_required=rework_required,
            usage=normalized_usage,
            revision_count=max(1, revision_count),
        )

    def _collect_coverage(
        self,
        contract: OutcomeContract,
        evidence_list: Sequence[Evidence],
    ) -> tuple[set[str], set[str], list[str], bool]:
        """Return (proven_ids, failed_ids, unexecuted_verifiers, any_executed)."""
        valid_ids = set(contract.clause_ids())
        proven: set[str] = set()
        failed: set[str] = set()
        unexecuted: list[str] = []
        any_executed = False

        for ev in evidence_list:
            if not ev.executed:
                unexecuted.append(ev.verifier_id)
                continue
            any_executed = True

            covered_valid = [cid for cid in ev.scope_covered if cid in valid_ids]
            gaps_set = set(ev.uncovered_gaps)

            if ev.exit_code not in (0, None):
                if covered_valid:
                    failed.update(covered_valid)
                else:
                    # A failing verifier without explicit scope fails the overall verdict.
                    failed.add("__unscoped_verifier_failure__")
                continue

            # Only executed verifiers with exit_code == 0 and non-empty claims_proven can prove clauses.
            if ev.exit_code == 0 and ev.claims_proven:
                for cid in covered_valid:
                    if cid not in gaps_set:
                        proven.add(cid)

        # Any clause explicitly failed overrides proven.
        proven -= failed
        return proven, failed, unexecuted, any_executed

    def build_tier2_review_plan(
        self,
        contract: OutcomeContract,
        tier1_evidence: Sequence[Evidence],
    ) -> Tier2ReviewPlan:
        """Build Tier 2 plan focusing on uncovered gaps + high-risk user_explicit spot-checks."""
        proven, _failed, unexecuted, _any_exec = self._collect_coverage(contract, tier1_evidence)

        uncovered = tuple(cid for cid in contract.clause_ids() if cid not in proven)
        high_risk_spot_checks = tuple(
            c.id
            for c in contract.clauses
            if c.provenance == ClauseProvenance.USER_EXPLICIT and c.risk == RiskLevel.HIGH
        )
        return Tier2ReviewPlan(
            uncovered_clause_ids=uncovered,
            high_risk_spot_check_ids=high_risk_spot_checks,
            unexecuted_verifier_ids=tuple(unexecuted),
        )

    def adjudicate_goal(
        self,
        contract: OutcomeContract,
        evidence_list: Sequence[Evidence],
        *,
        tier: int = 1,
        storage: StoragePort | None = None,
        worker: ReviewerIdentity | None = None,
        reviewer: ReviewerIdentity | None = None,
    ) -> GoalAssuranceReport:
        """Adjudicate Goal verdict strictly from Evidence 4-field coverage against OutcomeContract."""
        if tier == 3 and worker is not None and reviewer is not None:
            self.validate_tier3_heterogeneity(worker, reviewer)

        proven, failed, unexecuted, any_executed = self._collect_coverage(contract, evidence_list)
        tier2_plan = self.build_tier2_review_plan(contract, evidence_list)
        valid_ids = set(contract.clause_ids())
        boundary_gaps = tuple(
            dict.fromkeys(
                gap
                for ev in evidence_list
                for gap in ev.uncovered_gaps
                if gap not in valid_ids
            )
        )

        high_risk_unconfirmed_ids = tuple(c.id for c in contract.high_risk_unconfirmed())
        missing_user_explicit = tuple(
            c.id
            for c in contract.clauses
            if c.provenance == ClauseProvenance.USER_EXPLICIT and c.id not in proven
        )
        missing_other = tuple(
            c.id
            for c in contract.clauses
            if c.provenance == ClauseProvenance.MODEL_DERIVED and c.id not in proven
        )

        clause_statuses: dict[str, str] = {}
        for clause in contract.clauses:
            if clause.id in high_risk_unconfirmed_ids:
                clause_statuses[clause.id] = "NEEDS_HUMAN_DECISION"
            elif clause.id in failed:
                clause_statuses[clause.id] = "FAIL"
            elif clause.id in proven:
                clause_statuses[clause.id] = "PASS"
            else:
                clause_statuses[clause.id] = "UNCOVERED"

        # Deterministic verdict precedence (never false PASS):
        # 1. High-risk unconfirmed assumptions -> NEEDS_HUMAN_DECISION
        # 2. Any verifier failure -> FAIL
        # 3. Zero executed verifiers -> UNKNOWN
        # 4. Any uncovered user_explicit clause -> FAIL (unit tests passing cannot mask missing user intent!)
        # 5. Any uncovered model_derived clause -> UNKNOWN (needs Tier 2 closure)
        # 6. Otherwise -> PASS
        if high_risk_unconfirmed_ids:
            verdict = Verdict.NEEDS_HUMAN_DECISION
        elif failed:
            verdict = Verdict.FAIL
        elif not any_executed:
            verdict = Verdict.UNKNOWN
        elif missing_user_explicit:
            verdict = Verdict.FAIL
        elif missing_other:
            verdict = Verdict.UNKNOWN
        else:
            verdict = Verdict.PASS

        record = AssuranceRecord(
            record_id=f"asr-{uuid.uuid4().hex[:12]}",
            scope_type="goal",
            target_id=contract.goal_id,
            tier=tier,
            verdict=verdict,
            evidence=tuple(evidence_list),
            created_at=_utc_now_iso(),
        )

        if storage is not None:
            storage.append_event(
                contract.goal_id,
                "assurance_adjudicated",
                {
                    "record_id": record.record_id,
                    "tier": tier,
                    "verdict": verdict.value,
                    "missing_user_explicit": list(missing_user_explicit),
                    "high_risk_unconfirmed": list(high_risk_unconfirmed_ids),
                    "uncovered_gaps": [*tier2_plan.uncovered_clause_ids, *boundary_gaps],
                    "unexecuted_verifiers": list(unexecuted),
                },
            )

        return GoalAssuranceReport(
            record=record,
            verdict=verdict,
            clause_statuses=clause_statuses,
            missing_user_explicit=missing_user_explicit,
            missing_other_clauses=missing_other,
            high_risk_unconfirmed=high_risk_unconfirmed_ids,
            tier2_plan=tier2_plan,
            boundary_uncovered_gaps=boundary_gaps,
        )
