"""Unit tests for pure domain models and zero-I/O architecture invariant."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from agateon.domain import (
    Artifact,
    AssuranceRecord,
    ClauseProvenance,
    ContractClause,
    Evidence,
    Goal,
    GoalStatus,
    OutcomeContract,
    Profile,
    RiskLevel,
    SandboxProbeReport,
    SandboxStatus,
    SkillLifecycle,
    SkillPackage,
    Verdict,
    VerifiableReceipt,
)

FORBIDDEN_DOMAIN_IMPORTS = {
    "os",
    "io",
    "sqlite3",
    "subprocess",
    "socket",
    "urllib",
    "http",
    "shutil",
    "tempfile",
    "pathlib",
    "agateon.storage",
    "agateon.isolation",
    "agateon.adapters",
    "agateon.control",
    "agateon.cli",
    "agateon.api",
    "agateon.mcp",
}


def test_domain_package_has_zero_io_or_infra_imports() -> None:
    domain_dir = Path(__file__).resolve().parents[2] / "src" / "agateon" / "domain"
    for py_file in sorted(domain_dir.glob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] not in FORBIDDEN_DOMAIN_IMPORTS, (
                        f"Forbidden import {alias.name} in {py_file.name}"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                root = node.module.split(".")[0]
                assert root not in FORBIDDEN_DOMAIN_IMPORTS, (
                    f"Forbidden import-from {node.module} in {py_file.name}"
                )
                for forbidden in FORBIDDEN_DOMAIN_IMPORTS:
                    assert not node.module.startswith(forbidden), (
                        f"Forbidden layer import {node.module} in {py_file.name}"
                    )


def test_outcome_contract_provenance_and_roundtrip() -> None:
    clauses = (
        ContractClause(
            id="C1",
            text="Add rate limiting to login endpoint",
            provenance=ClauseProvenance.USER_EXPLICIT,
            risk=RiskLevel.HIGH,
            verifiable_by=("tier1:pytest", "tier2:review"),
        ),
        ContractClause(
            id="C2",
            text="Pass ruff lint",
            provenance=ClauseProvenance.MODEL_DERIVED,
            risk=RiskLevel.LOW,
            verifiable_by=("tier1:ruff",),
        ),
        ContractClause(
            id="C3",
            text="Default limit 10 req/min per IP",
            provenance=ClauseProvenance.UNCONFIRMED_ASSUMPTION,
            risk=RiskLevel.HIGH,
        ),
    )
    contract = OutcomeContract(
        contract_id="ctr-1",
        goal_id="goal-1",
        version=1,
        clauses=clauses,
        content_hash="a" * 64,
        created_at="2026-12-05T00:00:00Z",
    )
    assert contract.user_explicit_ids() == ("C1",)
    assert [c.id for c in contract.high_risk_unconfirmed()] == ["C3"]
    assert OutcomeContract.from_dict(contract.to_dict()) == contract


def test_outcome_contract_rejects_duplicate_clause_ids() -> None:
    dup = ContractClause(id="C1", text="One", provenance=ClauseProvenance.USER_EXPLICIT)
    with pytest.raises(ValueError, match="Duplicate clause id"):
        OutcomeContract(
            contract_id="ctr-bad",
            goal_id="goal-1",
            version=1,
            clauses=(dup, dup),
            content_hash="b" * 64,
        )


def test_skill_and_artifact_enforce_sha256_length() -> None:
    with pytest.raises(ValueError, match="64-char"):
        SkillPackage(
            skill_id="sk-1",
            name="demo",
            source_uri="https://example.com/skill",
            pinned_version="1.0.0",
            sha256="short",
        )
    with pytest.raises(ValueError, match="64-char"):
        Artifact(
            artifact_id="art-1",
            goal_id="g-1",
            kind="patch",
            media_type="text/x-diff",
            path_or_uri="/tmp/a.patch",
            sha256="not-64",
        )

    valid_skill = SkillPackage(
        skill_id="sk-1",
        name="pdf-invoice",
        source_uri="https://example.com/skill",
        pinned_version="v1.0.0",
        sha256="f" * 64,
        declared_permissions={"network": False, "scripts": False},
        lifecycle_state=SkillLifecycle.EXPERIMENTAL,
    )
    assert SkillPackage.from_dict(valid_skill.to_dict()) == valid_skill


def test_evidence_and_receipt_roundtrip() -> None:
    ev = Evidence(
        verifier_id="tier1:pytest",
        executed=True,
        exit_code=0,
        duration_ms=120,
        scope_covered=("C1",),
        claims_proven=("12 tests passed",),
        uncovered_gaps=("C3",),
    )
    assert Evidence.from_dict(ev.to_dict()) == ev

    record = AssuranceRecord(
        record_id="asr-1",
        scope_type="goal",
        target_id="goal-1",
        tier=1,
        verdict=Verdict.FAIL,
        evidence=(ev,),
    )
    assert record.verdict == Verdict.FAIL

    receipt = VerifiableReceipt(
        receipt_version=1,
        goal_id="goal-1",
        contract_version=1,
        contract_hash="c" * 64,
        verdict=Verdict.PASS,
        clause_results=({"id": "C1", "status": "PASS"},),
        unconfirmed_assumptions=(),
        diff_summary={"added": 1, "modified": 2, "deleted": 0},
        artifact_ids=("art-1",),
        follow_up_proposals=("Refactor legacy helper",),
        ledger_head_hash="d" * 64,
        event_count=5,
    )
    assert VerifiableReceipt.from_dict(receipt.to_dict()) == receipt


def test_goal_profile_and_sandbox_probe_roundtrip() -> None:
    goal = Goal(
        goal_id="g-1",
        title="Harden login",
        workspace_path="/work/app",
        status=GoalStatus.RUNNING,
        follow_up_proposals=("Clean old logs",),
    )
    assert Goal.from_dict(goal.to_dict()) == goal

    profile = Profile(profile_id="p-1", name="software-dev", version=1, spec={"stages": ["exec"]})
    assert Profile.from_dict(profile.to_dict()) == profile

    probe = SandboxProbeReport(
        backend="unshare",
        status=SandboxStatus.DEGRADED,
        fs_isolated=True,
        net_isolated=False,
        positive_controls={"write_isolated": True},
        escape_tests={"orig_workspace_write_blocked": True, "network_blocked": False},
        probed_at="2026-12-05T00:00:00Z",
        notes="OpenCode online mode",
    )
    assert SandboxProbeReport.from_dict(probe.to_dict()) == probe
