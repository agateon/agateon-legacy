"""Tiered Evidence-Gap Assurance Engine for Agateon v1.0.0.

Implements T006 evidence-gap verification semantics:
- Enforces the 4-field `Evidence` contract (`executed`, `scope_covered`,
  `claims_proven`, `uncovered_gaps`).
- Guarantees that passing local tests missing even a single `user_explicit`
  clause NEVER produce a false `Verdict.PASS`.
- Blocks `PASS` when high-risk `unconfirmed_assumption` clauses remain open
  (`Verdict.NEEDS_HUMAN_DECISION`).
- Builds focused Tier 2 review plans targeting `uncovered_gaps` while retaining
  lightweight spot-checks on high-risk `user_explicit` clauses.

Strict hexagonal boundary:
- Only imports stdlib, `agateon.domain`, and `agateon.plugins`.
- Never imports `agateon.storage`, `agateon.isolation`, or `agateon.adapters`.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from agateon.domain.models import (
    AssuranceRecord,
    ClauseProvenance,
    Evidence,
    OutcomeContract,
    RiskLevel,
    Verdict,
)
from agateon.plugins.protocols import StoragePort


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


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


class AssuranceEngine:
    """Deterministic evidence-gap verifier and Goal verdict adjudicator."""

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
    ) -> GoalAssuranceReport:
        """Adjudicate Goal verdict strictly from Evidence 4-field coverage against OutcomeContract."""
        proven, failed, unexecuted, any_executed = self._collect_coverage(contract, evidence_list)
        tier2_plan = self.build_tier2_review_plan(contract, evidence_list)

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
                    "uncovered_gaps": list(tier2_plan.uncovered_clause_ids),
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
        )
