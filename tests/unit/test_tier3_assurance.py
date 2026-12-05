"""Contract tests for T107 (G2-C6): Optional Tier 3 heterogeneous review and single-harness honest degradation."""

from __future__ import annotations

from pathlib import Path

import pytest

from agateon.adapters.script_harness import DeterministicScriptHarness
from agateon.control.assurance import (
    AssuranceEngine,
    HomogeneousTier3Error,
    ReviewBoundarySelection,
    ReviewDefect,
    ReviewerIdentity,
)
from agateon.control.contract import ContractManager
from agateon.control.flow import PrototypeFlowRunner, verify_receipt_offline
from agateon.domain.models import (
    ClauseProvenance,
    ContractClause,
    Evidence,
    IsolatedWorkspace,
    OutcomeContract,
    RiskLevel,
    SandboxPolicy,
    SandboxProbeReport,
    SandboxStatus,
    Verdict,
)
from agateon.isolation.workspace import StagedWorkspaceIsolator
from agateon.plugins.registry import ExtensionRegistry
from agateon.storage import SQLiteLedger


class _PassSandbox:
    name = "stub-pass-sandbox"

    def probe(self, probe_dir: Path) -> SandboxProbeReport:
        return SandboxProbeReport(
            backend=self.name,
            status=SandboxStatus.PASS,
            fs_isolated=True,
            net_isolated=True,
            positive_controls={"write_in_ws": True},
            escape_tests={"escape_blocked": True},
            probed_at="2026-12-05T00:00:00Z",
        )

    def wrap_command(self, cmd: list[str], policy: SandboxPolicy) -> list[str]:
        return list(cmd)


class _PassingTier1Verifier:
    verifier_id = "tier1:pytest"

    def run(self, ws: IsolatedWorkspace, contract: OutcomeContract) -> Evidence:
        return Evidence(
            verifier_id=self.verifier_id,
            executed=True,
            exit_code=0,
            duration_ms=15,
            scope_covered=contract.clause_ids(),
            claims_proven=("all deterministic checks passed",),
            uncovered_gaps=(),
        )


def _high_risk_clauses() -> tuple[ContractClause, ...]:
    return (
        ContractClause(
            id="C1",
            text="Enforce strict auth boundary",
            provenance=ClauseProvenance.USER_EXPLICIT,
            risk=RiskLevel.HIGH,
            verifiable_by=("tier1:pytest", "tier3:cross-review"),
        ),
        ContractClause(
            id="C2",
            text="Emit audit trail",
            provenance=ClauseProvenance.MODEL_DERIVED,
            risk=RiskLevel.LOW,
            verifiable_by=("tier1:pytest",),
        ),
    )


@pytest.mark.contract("G2-C6")
def test_tier3_heterogeneous_cross_review_and_anti_spoofing_guard(tmp_path: Path) -> None:
    ledger = SQLiteLedger(tmp_path / "tier3.db")
    contract = ContractManager().create_initial_contract(
        "goal-t3", _high_risk_clauses(), storage=ledger
    )
    engine = AssuranceEngine()

    worker = ReviewerIdentity(harness_id="opencode", model_family="claude")
    same_source = ReviewerIdentity(harness_id="opencode", model_family="claude")
    diff_harness = ReviewerIdentity(harness_id="dsh", model_family="deepseek")
    diff_family_same_harness = ReviewerIdentity(harness_id="opencode", model_family="gpt")

    # Code-level anti-spoofing: same harness + same model_family MUST raise HomogeneousTier3Error
    with pytest.raises(HomogeneousTier3Error):
        engine.validate_tier3_heterogeneity(worker, same_source)

    # Spoofed Tier 3 selection passed directly to evaluate_review_defects MUST fail closed
    spoofed_selection = ReviewBoundarySelection(
        selected_tier=3,
        requested_tier=3,
        degraded_from_tier3=False,
        worker=worker,
        reviewer=same_source,
        boundary_note="spoofed",
    )
    with pytest.raises(HomogeneousTier3Error):
        engine.evaluate_review_defects(
            spoofed_selection,
            defects=(),
            scope_covered=contract.clause_ids(),
        )

    # Different model family on same harness is valid for Tier 3
    engine.validate_tier3_heterogeneity(worker, diff_family_same_harness)

    # Dual-harness high-risk selection picks heterogeneous Tier 3 reviewer (skips same_source)
    selection = engine.select_review_tier(
        contract,
        worker=worker,
        available_reviewers=[same_source, diff_harness],
    )
    assert selection.selected_tier == 3
    assert selection.degraded_from_tier3 is False
    assert selection.reviewer == diff_harness
    assert selection.uncovered_boundary_gaps == ()

    # Defect-class stopping rule: P0/P1 cleared + P2/P3 present -> PASS with zero rework loop
    outcome = engine.evaluate_review_defects(
        selection,
        defects=(
            ReviewDefect(severity="P2", clause_id="C2", summary="Minor docstring polish"),
            ReviewDefect(severity="P3", clause_id="C1", summary="Optional naming nit"),
        ),
        scope_covered=contract.clause_ids(),
        usage={"status": "available", "total_tokens": 512},
        revision_count=2,
    )
    assert outcome.rework_required is False
    assert len(outcome.blocking_defects) == 0
    assert len(outcome.advisory_defects) == 2
    assert outcome.evidence.exit_code == 0

    report = engine.adjudicate_goal(
        contract,
        [outcome.evidence],
        tier=3,
        storage=ledger,
        worker=worker,
        reviewer=diff_harness,
    )
    assert report.verdict == Verdict.PASS
    assert report.record.tier == 3
    assert report.boundary_uncovered_gaps == ()

    # P1 blocking defect triggers rework_required=True and Verdict.FAIL
    blocking_outcome = engine.evaluate_review_defects(
        selection,
        defects=(ReviewDefect(severity="P1", clause_id="C1", summary="Missing token expiry check"),),
        scope_covered=contract.clause_ids(),
    )
    assert blocking_outcome.rework_required is True
    assert blocking_outcome.evidence.exit_code == 1
    fail_report = engine.adjudicate_goal(
        contract,
        [blocking_outcome.evidence],
        tier=3,
        worker=worker,
        reviewer=diff_harness,
    )
    assert fail_report.verdict == Verdict.FAIL


@pytest.mark.contract("G2-C6")
def test_single_harness_degrades_honestly_to_tier2_without_blocking_delivery(
    tmp_path: Path,
) -> None:
    source_dir = tmp_path / "project"
    staging_root = tmp_path / "staging"
    probe_dir = tmp_path / "probe"
    receipt_path = tmp_path / "receipt.json"
    source_dir.mkdir()
    probe_dir.mkdir()
    (source_dir / "app.py").write_text("VALUE = 1\n", encoding="utf-8")

    ledger = SQLiteLedger(tmp_path / "single.db")
    registry = ExtensionRegistry()
    registry.set_storage(ledger)
    registry.register_sandbox(_PassSandbox())
    registry.register_isolator(StagedWorkspaceIsolator(staging_root=staging_root))
    registry.register_adapter(DeterministicScriptHarness(writes={"app.py": "VALUE = 2\n"}))

    runner = PrototypeFlowRunner(registry)
    # Only a single harness is available -> high-risk Goal MUST NOT block; degrades to Tier 1 + Tier 2
    result = runner.run_goal_loop(
        goal_id="goal-single-harness",
        prompt="Update app",
        source_dir=source_dir,
        clauses=_high_risk_clauses(),
        isolator_kind="staged_cow",
        sandbox_name="stub-pass-sandbox",
        harness_id="script_harness",
        receipt_output_path=receipt_path,
        probe_dir=probe_dir,
        verifiers=(_PassingTier1Verifier(),),
        enable_tiered_review=True,
        worker_model_family="claude",
        available_reviewers=(ReviewerIdentity(harness_id="script_harness", model_family="claude"),),
        review_defects=(
            ReviewDefect(severity="P2", clause_id="C2", summary="Consider extra log field"),
        ),
        review_usage={"status": "available", "total_tokens": 256},
        revision_count=2,
    )

    assert result.assurance.verdict == Verdict.PASS
    assert result.write_back.applied is True
    assert result.assurance.record.tier == 2
    assert result.review_outcome is not None
    assert result.review_outcome.selection.degraded_from_tier3 is True
    assert result.review_outcome.rework_required is False

    # Explicit uncovered_gaps and review boundary recorded in BOTH AssuranceRecord and VerifiableReceipt
    assert any(
        "tier3_cross_source_review_unavailable" in gap
        for gap in result.assurance.boundary_uncovered_gaps
    )
    assert any(
        "tier3_cross_source_review_unavailable" in gap
        for ev in result.assurance.record.evidence
        for gap in ev.uncovered_gaps
    )
    joined_notes = "\n".join(result.receipt.follow_up_proposals)
    assert "Single-harness fallback" in joined_notes
    assert "tier3_cross_source_review_unavailable" in joined_notes
    assert "[P2:C2] Consider extra log field" in joined_notes
    assert "revision_count=2" in joined_notes
    assert "usage_total_tokens=256" in joined_notes

    # Exported VerifiableReceipt remains 100% offline-verifiable against the SHA-256 ledger
    offline = verify_receipt_offline(receipt_path, ledger)
    assert offline.valid is True
    assert offline.ledger_chain_valid is True
