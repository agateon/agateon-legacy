"""Unit tests for three-layer OutcomeContract and 4-field Evidence-gap AssuranceEngine (T006)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from agateon.control.assurance import AssuranceEngine
from agateon.control.contract import (
    ContractManager,
    ContractMutationDeniedError,
)
from agateon.domain.models import (
    ClauseProvenance,
    ContractClause,
    Evidence,
    InboxKind,
    InboxType,
    OutcomeContract,
    RiskLevel,
    Verdict,
)
from agateon.storage.ledger import SQLiteLedger


def _sample_clauses(*, include_high_risk_assumption: bool = False) -> tuple[ContractClause, ...]:
    items = [
        ContractClause(
            id="C1",
            text="Add per-IP rate limiting to /login",
            provenance=ClauseProvenance.USER_EXPLICIT,
            risk=RiskLevel.HIGH,
            verifiable_by=("tier1:pytest", "tier2:review"),
        ),
        ContractClause(
            id="C2",
            text="Return HTTP 429 with Retry-After header",
            provenance=ClauseProvenance.USER_EXPLICIT,
            risk=RiskLevel.MEDIUM,
            verifiable_by=("tier2:review",),
        ),
        ContractClause(
            id="C3",
            text="Pass ruff lint checks",
            provenance=ClauseProvenance.MODEL_DERIVED,
            risk=RiskLevel.LOW,
            verifiable_by=("tier1:ruff",),
        ),
    ]
    if include_high_risk_assumption:
        items.append(
            ContractClause(
                id="C4",
                text="Lock account for 15 minutes after 5 failed logins",
                provenance=ClauseProvenance.UNCONFIRMED_ASSUMPTION,
                risk=RiskLevel.HIGH,
            )
        )
    return tuple(items)


def test_contract_manager_enforces_human_only_revisions_and_parent_hash_chain(
    tmp_path: Path,
) -> None:
    ledger = SQLiteLedger(tmp_path / "ledger.db")
    mgr = ContractManager()

    v1 = mgr.create_initial_contract(
        "goal-auth",
        _sample_clauses(include_high_risk_assumption=True),
        storage=ledger,
    )
    assert v1.version == 1
    assert v1.parent_hash is None
    assert [c.id for c in mgr.requires_human_confirmation(v1)] == ["C4"]

    # High-risk unconfirmed assumption must be escalated to Human Inbox
    inbox = ledger.list_inbox_items(goal_id="goal-auth", inbox_type=InboxType.HUMAN)
    assert len(inbox) == 1
    assert inbox[0].kind == InboxKind.ASSUMPTION
    assert inbox[0].payload["clause_id"] == "C4"

    # Execution model / replanner CANNOT mutate or revise the OutcomeContract
    with pytest.raises(ContractMutationDeniedError):
        mgr.revise_contract(
            v1,
            _sample_clauses(include_high_risk_assumption=False),
            actor_type="model",
            actor_id="opencode-worker",
            reason="drop hard clause",
            storage=ledger,
        )

    # Human confirmation promotes C4 -> user_explicit and chains v2 via parent_hash
    v2 = mgr.confirm_assumption(v1, "C4", human_id="alice", storage=ledger)
    assert v2.version == 2
    assert v2.parent_hash == v1.content_hash
    assert v2.approved_by == "alice"
    assert mgr.requires_human_confirmation(v2) == ()
    assert "C4" in v2.user_explicit_ids()
    assert mgr.verify_contract_chain([v1, v2]) is True
    assert ledger.verify_ledger_chain() is True

    # Tampered hash or broken parent_hash fails chain verification
    tampered = OutcomeContract(
        contract_id=v2.contract_id,
        goal_id=v2.goal_id,
        version=v2.version,
        clauses=v2.clauses,
        content_hash="0" * 64,
        parent_hash=v2.parent_hash,
        approved_by=v2.approved_by,
        created_at=v2.created_at,
    )
    assert mgr.verify_contract_chain([v1, tampered]) is False


def test_passing_unit_tests_missing_user_explicit_clause_never_passes(tmp_path: Path) -> None:
    """Signature anti-false-PASS test: green local unit tests missing C2 must NOT pass."""
    ledger = SQLiteLedger(tmp_path / "ledger.db")
    mgr = ContractManager()
    engine = AssuranceEngine()

    contract = mgr.create_initial_contract(
        "goal-gap",
        _sample_clauses(include_high_risk_assumption=False),
        storage=ledger,
    )

    # Tier 1 unit tests pass (exit_code=0) for C1 and C3, but C2 (user_explicit) is uncovered!
    tier1_evidence = [
        Evidence(
            verifier_id="tier1:pytest",
            executed=True,
            exit_code=0,
            duration_ms=85,
            scope_covered=("C1", "C3"),
            claims_proven=("rate limiter unit tests passed", "ruff clean"),
            uncovered_gaps=("C2",),
        )
    ]

    report = engine.adjudicate_goal(contract, tier1_evidence, tier=1, storage=ledger)
    assert report.verdict == Verdict.FAIL
    assert report.verdict != Verdict.PASS
    assert report.missing_user_explicit == ("C2",)
    assert report.clause_statuses["C1"] == "PASS"
    assert report.clause_statuses["C2"] == "UNCOVERED"

    # Tier 2 review plan focuses on uncovered gaps AND retains high-risk user_explicit spot-check (C1)
    assert report.tier2_plan.uncovered_clause_ids == ("C2",)
    assert report.tier2_plan.high_risk_spot_check_ids == ("C1",)

    # After Tier 2 verifies C2 and spot-checks C1, Goal adjudicates to PASS
    tier2_evidence = [
        *tier1_evidence,
        Evidence(
            verifier_id="tier2:isolated-review",
            executed=True,
            exit_code=0,
            duration_ms=210,
            scope_covered=("C2", "C1"),
            claims_proven=("HTTP 429 Retry-After verified", "C1 assertions non-hollow"),
            uncovered_gaps=(),
        ),
    ]
    final_report = engine.adjudicate_goal(contract, tier2_evidence, tier=2, storage=ledger)
    assert final_report.verdict == Verdict.PASS
    assert final_report.missing_user_explicit == ()
    assert final_report.tier2_plan.uncovered_clause_ids == ()
    assert ledger.verify_ledger_chain() is True


def test_assurance_blocks_high_risk_assumptions_and_unexecuted_evidence() -> None:
    mgr = ContractManager()
    engine = AssuranceEngine()

    # 1. High-risk unconfirmed assumption forces NEEDS_HUMAN_DECISION even with passing tests
    contract_with_risk = mgr.create_initial_contract(
        "goal-risk",
        _sample_clauses(include_high_risk_assumption=True),
    )
    all_green_ev = [
        Evidence(
            verifier_id="tier1:pytest",
            executed=True,
            exit_code=0,
            duration_ms=40,
            scope_covered=("C1", "C2", "C3"),
            claims_proven=("all checked",),
            uncovered_gaps=(),
        )
    ]
    risk_report = engine.adjudicate_goal(contract_with_risk, all_green_ev, tier=1)
    assert risk_report.verdict == Verdict.NEEDS_HUMAN_DECISION
    assert risk_report.high_risk_unconfirmed == ("C4",)

    # 2. Unexecuted evidence (executed=False) cannot prove any clause -> UNKNOWN
    contract_clean = mgr.create_initial_contract(
        "goal-unexec",
        _sample_clauses(include_high_risk_assumption=False),
    )
    unexec_ev = [
        Evidence(
            verifier_id="tier1:pytest",
            executed=False,
            exit_code=None,
            duration_ms=0,
            scope_covered=("C1", "C2", "C3"),
            claims_proven=("claimed without running",),
            uncovered_gaps=(),
        )
    ]
    unexec_report = engine.adjudicate_goal(contract_clean, unexec_ev, tier=1)
    assert unexec_report.verdict == Verdict.UNKNOWN
    assert unexec_report.tier2_plan.unexecuted_verifier_ids == ("tier1:pytest",)

    # 3. Missing only model_derived clause (C3) -> UNKNOWN (still not PASS)
    partial_ev = [
        Evidence(
            verifier_id="tier1:pytest",
            executed=True,
            exit_code=0,
            duration_ms=30,
            scope_covered=("C1", "C2"),
            claims_proven=("C1 and C2 verified",),
            uncovered_gaps=("C3",),
        )
    ]
    partial_report = engine.adjudicate_goal(contract_clean, partial_ev, tier=1)
    assert partial_report.verdict == Verdict.UNKNOWN
    assert partial_report.missing_user_explicit == ()
    assert partial_report.missing_other_clauses == ("C3",)


def test_t006_control_modules_obey_dependency_inversion() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    forbidden = ("agateon.storage", "agateon.isolation", "agateon.adapters")
    for fname in ("contract.py", "assurance.py"):
        py_file = repo_root / "src" / "agateon" / "control" / fname
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith(forbidden), (py_file, alias.name)
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith(forbidden), (py_file, node.module)
