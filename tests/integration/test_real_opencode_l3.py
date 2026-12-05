"""L3 Real Linux/WSL2 + Real OpenCode end-to-end acceptance tests (T999).

Runs exclusively under `pytest -m real_harness -v` and executes real `opencode`
against both a Git (`git_worktree`) and a Non-Git (`staged_cow`) workspace
inside Agateon's real OS sandbox with hidden `$HOME` and minimal credential mounts,
plus the full M2 Profile DAG + PlanRevision + 4-state Skill + 3-layer AUDN Memory +
Tiered Assurance + Offline VerifiableReceipt closure.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path

import pytest

from agateon.adapters import DshAdapter, OpenCodeAdapter
from agateon.cli.main import main as cli_main
from agateon.control.assurance import ReviewerIdentity
from agateon.control.flow import PrototypeFlowRunner
from agateon.control.memory import MemoryAction, MemoryManager
from agateon.control.planner import ChangeBoundaryKind, DynamicPlanner, NodePatch, PlanChangeRequest
from agateon.control.profile import ProfileEngine
from agateon.control.skills import SkillLifecycleManager, compute_skill_sha256
from agateon.domain.models import (
    ClauseProvenance,
    ContractClause,
    Evidence,
    IsolatedWorkspace,
    MemoryLayer,
    OutcomeContract,
    Profile,
    RiskLevel,
    SandboxStatus,
    SkillLifecycle,
    SkillPackage,
    Verdict,
)
from agateon.isolation import GitWorktreeIsolator, LinuxSandboxBackend, StagedWorkspaceIsolator
from agateon.plugins import ExtensionRegistry
from agateon.storage import SQLiteLedger


class _DeliverableContentVerifier:
    verifier_id: str = "tier1:l3-content-check"

    def __init__(self, relpath: str, expected_substr: str, clause_id: str) -> None:
        self._relpath = relpath
        self._expected_substr = expected_substr
        self._clause_id = clause_id

    def run(self, ws: IsolatedWorkspace, contract: OutcomeContract) -> Evidence:
        target = Path(ws.working_dir) / self._relpath
        ok = target.is_file() and self._expected_substr in target.read_text(encoding="utf-8")
        return Evidence(
            verifier_id=self.verifier_id,
            executed=True,
            exit_code=0 if ok else 1,
            duration_ms=2,
            scope_covered=(self._clause_id,),
            claims_proven=(f"{self._relpath} contains {self._expected_substr}",) if ok else (),
            uncovered_gaps=() if ok else (self._clause_id,),
        )


def _init_git_repo(repo: Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "-C", str(repo), "init", "-b", "main"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test"], check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", str(repo), "config", "user.email", "test@example.com"],
        check=True,
        capture_output=True,
    )
    (repo / "README.md").write_text("# Agateon L3 Git Demo\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-m", "init"], check=True, capture_output=True)


def _make_verified_skill(store: Path) -> tuple[SkillPackage, Path]:
    store.mkdir(parents=True, exist_ok=True)
    content = (
        "---\n"
        "name: l3-opencode-check\n"
        "version: 1.0.0\n"
        "---\n"
        "# L3 OpenCode Check\n"
        "Create the exact file requested by the user.\n"
    )
    path = store / "SKILL.md"
    path.write_text(content, encoding="utf-8")
    pkg = SkillPackage(
        skill_id="sk-l3-check",
        name="l3-opencode-check",
        source_uri="https://skills.example.org/l3-opencode-check@1.0.0",
        pinned_version="1.0.0",
        sha256=compute_skill_sha256(content),
        declared_permissions={"network": False, "scripts": False},
        lifecycle_state=SkillLifecycle.VERIFIED,
    )
    return pkg, path


def _l3_opencode_env() -> dict[str, str]:
    env: dict[str, str] = {}
    cfg = os.environ.get("OPENCODE_CONFIG")
    if cfg and Path(cfg).is_file():
        env["OPENCODE_CONFIG"] = cfg
    return env


@pytest.mark.real_harness
def test_real_opencode_l3_git_and_non_git_end_to_end(tmp_path: Path, capsys) -> None:
    model_id = os.environ.get("AGATEON_L3_MODEL", "xrouter/nx1")
    adapter = OpenCodeAdapter(tier_models={"standard": model_id})
    caps = adapter.probe_capabilities()
    assert caps.available is True, "Real `opencode` binary must be installed for L3 tests"
    assert caps.supports_json_stream is True, "Real `opencode` must support `--format json`"

    runtime_mounts = adapter.minimal_runtime_mounts()
    assert all(
        ".ssh" not in m and ".aws" not in m and ".gnupg" not in m and ".config/agateon" not in m
        for m in runtime_mounts
    ), f"Sensitive host path leaked into minimal mounts: {runtime_mounts}"

    skill_pkg, skill_file = _make_verified_skill(tmp_path / "skills")
    extra_env = _l3_opencode_env()
    summaries: list[dict[str, object]] = []

    for mode, expected_token in (
        ("git_worktree", "AGATEON_L3_GIT_OK"),
        ("staged_cow", "AGATEON_L3_NONGIT_OK"),
    ):
        case_dir = tmp_path / mode
        workspace = case_dir / "workspace"
        if mode == "git_worktree":
            _init_git_repo(workspace)
        else:
            workspace.mkdir(parents=True)
            (workspace / "notes.txt").write_text("l3-baseline\n", encoding="utf-8")

        db_path = case_dir / "agateon.db"
        staging_root = case_dir / "staging"
        probe_dir = case_dir / "probe"
        probe_dir.mkdir(parents=True)
        receipt_path = case_dir / "receipt.json"

        registry = ExtensionRegistry()
        registry.set_storage(SQLiteLedger(db_path))
        sandbox = LinuxSandboxBackend()
        assert sandbox.name in {"bwrap", "unshare"}
        registry.register_sandbox(sandbox)
        registry.register_isolator(GitWorktreeIsolator(staging_root=staging_root))
        registry.register_isolator(StagedWorkspaceIsolator(staging_root=staging_root))
        registry.register_adapter(adapter)

        runner = PrototypeFlowRunner(registry)
        clauses = (
            ContractClause(
                id="C1",
                text=f"Create l3_output.txt containing {expected_token}",
                provenance=ClauseProvenance.USER_EXPLICIT,
                risk=RiskLevel.HIGH,
                verifiable_by=("tier1:l3-content-check",),
            ),
        )

        prompt = (
            "Create a file named l3_output.txt in the current working directory "
            f"containing the exact single line: {expected_token}"
        )
        t0 = time.perf_counter()
        result = runner.run_goal_loop(
            goal_id=f"goal-l3-{mode}",
            prompt=prompt,
            source_dir=workspace,
            clauses=clauses,
            isolator_kind=mode,
            sandbox_name=sandbox.name,
            harness_id="opencode",
            receipt_output_path=receipt_path,
            probe_dir=probe_dir,
            skills=[(skill_pkg, skill_file)],
            verifiers=(_DeliverableContentVerifier("l3_output.txt", expected_token, "C1"),),
            allow_network=True,
            minimal_env=extra_env,
            timeout_seconds=90.0,
        )
        elapsed_ms = int((time.perf_counter() - t0) * 1000)

        assert result.harness_exit_code == 0
        assert len(result.events_parsed) >= 2
        assert result.assurance.verdict == Verdict.PASS
        assert result.write_back.applied is True
        assert expected_token in (workspace / "l3_output.txt").read_text(encoding="utf-8")
        # Zero pollution: .agents/skills/ must be stripped before write-back
        assert not (workspace / ".agents").exists()

        # Verify exported VerifiableReceipt offline via CLI
        capsys.readouterr()
        rc_verify = cli_main(
            ["verify-receipt", "--receipt", str(receipt_path), "--db", str(db_path), "--json"]
        )
        verify_out = json.loads(capsys.readouterr().out)
        assert rc_verify == 0
        assert verify_out["valid"] is True
        assert verify_out["ledger_chain_valid"] is True
        assert verify_out["head_hash_matched"] is True
        assert verify_out["artifact_hash_matched"] is True

        summaries.append(
            {
                "mode": mode,
                "opencode_version": caps.version,
                "model": model_id,
                "sandbox_backend": sandbox.name,
                "elapsed_ms": elapsed_ms,
                "events_parsed": len(result.events_parsed),
                "event_kinds": [e.kind for e in result.events_parsed],
                "verdict": result.assurance.verdict.value,
                "write_back_applied": result.write_back.applied,
                "verify_receipt": verify_out,
            }
        )

    with capsys.disabled():
        print("\n" + json.dumps(summaries, indent=2, ensure_ascii=False))


@pytest.mark.real_harness
def test_real_opencode_l3_m2_profile_skill_memory_and_assurance_closure(
    tmp_path: Path, capsys
) -> None:
    """M2 L3 real OpenCode closure: Profile DAG + PlanRevision + 4-state Skill + 3-layer AUDN Memory + Tiered Assurance."""
    model_id = os.environ.get("AGATEON_L3_MODEL", "xrouter/nx1")
    adapter = OpenCodeAdapter(tier_models={"standard": model_id})
    caps = adapter.probe_capabilities()
    assert caps.available is True
    assert caps.supports_json_stream is True

    # Honest DSH probe on the local machine (available=False when dsh binary is not installed)
    dsh_caps = DshAdapter().probe_capabilities()

    workspace = tmp_path / "m2_git_workspace"
    _init_git_repo(workspace)

    state_dir = tmp_path / "m2_state"
    state_dir.mkdir(parents=True)
    db_path = state_dir / "agateon.sqlite3"
    staging_root = state_dir / "staging"
    probe_dir = state_dir / "probe"
    probe_dir.mkdir(parents=True)
    receipt_path = state_dir / "m2_l3_receipt.json"

    ledger = SQLiteLedger(db_path)
    sandbox = LinuxSandboxBackend()
    assert sandbox.name in {"bwrap", "unshare"}

    registry = ExtensionRegistry()
    registry.set_storage(ledger)
    registry.register_sandbox(sandbox)
    registry.register_isolator(GitWorktreeIsolator(staging_root=staging_root))
    registry.register_isolator(StagedWorkspaceIsolator(staging_root=staging_root))
    registry.register_adapter(adapter)
    registry.register_adapter(DshAdapter())

    # 1. Profile 6-element DAG expansion (v1) + Dynamic PlanRevision replan (v2)
    goal_id = "goal-m2-l3-opencode"
    profile = Profile(
        profile_id="prof-m2-l3",
        name="M2 L3 Real OpenCode Flow",
        version=1,
        lifecycle_state=SkillLifecycle.VERIFIED,
        spec={
            "intent_contract_template": {"default_risk": "high"},
            "task_flow_blueprint": {
                "nodes": [
                    {
                        "id": "analyze",
                        "title": "Analyze workspace",
                        "artifact_outputs": ["context_summary"],
                        "write_resources": ["docs/analysis.md"],
                        "tier": "fast",
                    },
                    {
                        "id": "deliver",
                        "title": "Deliver verified M2 artifact",
                        "depends_on": ["analyze"],
                        "artifact_inputs": ["context_summary"],
                        "write_resources": ["m2_l3_result.txt"],
                        "tier": "standard",
                    },
                ]
            },
            "stage_skills": {"deliver": ["m2-l3-skill"]},
            "isolation_policy": {"workspace_mode": "git_worktree"},
            "verification_contract": {"min_tier": 2},
            "routing_and_budget": {
                "default_tier": "standard",
                "max_replan_rounds": 2,
                "max_retries": 1,
            },
        },
    )
    expanded = ProfileEngine().expand_plan_v1(profile, goal_id=goal_id, storage=ledger)
    assert expanded.revision.version == 1
    assert len(expanded.batches) == 2

    replan = DynamicPlanner().apply_change(
        expanded.revision,
        PlanChangeRequest(
            kind=ChangeBoundaryKind.CONTEXT_UPDATE,
            reason="Attach M2 L3 memory token requirement",
            node_patches=(
                NodePatch(
                    node_id="deliver",
                    context_notes="Write exact token AGATEON_M2_L3_OK into m2_l3_result.txt",
                ),
            ),
        ),
        current_units=expanded.work_units,
        storage=ledger,
    )
    assert replan.applied is True
    assert replan.revision is not None and replan.revision.version == 2

    # 2. Skill static risk scan, remediation & 4-state lifecycle (candidate -> experimental -> verified)
    skill_mgr = SkillLifecycleManager(ledger)
    _pkg, remediation = skill_mgr.register_skill(
        skill_id="sk-m2-l3",
        name="m2-l3-skill",
        source_uri="https://skills.example.org/m2-l3-skill@1.0.0",
        pinned_version="1.0.0",
        raw_content="# Instructions\nWrite the exact requested token file with zero extra files.\n",
        goal_id=goal_id,
    )
    assert remediation.scan_report.passed is True
    skill_mgr.promote_to_experimental("sk-m2-l3", goal_id=goal_id)
    verified_pkg = skill_mgr.promote_to_verified("sk-m2-l3", goal_id=goal_id)
    assert verified_pkg.lifecycle_state == SkillLifecycle.VERIFIED

    skill_file = state_dir / "m2-l3-SKILL.md"
    skill_file.write_text(remediation.normalized_content, encoding="utf-8")
    auth_pkg, _ = skill_mgr.authorize_for_execution(
        "sk-m2-l3", skill_file, sandbox_status=SandboxStatus.PASS, require_verified_lifecycle=True
    )

    # 3. Vendor-neutral 3-layer local AUDN memory
    mem_mgr = MemoryManager(ledger)
    mem_add = mem_mgr.put(
        MemoryLayer.WORKSPACE_KNOWLEDGE,
        "repo/m2-l3/expected_token",
        "AGATEON_M2_L3_OK",
        source_ref="l3:test",
        goal_id=goal_id,
    )
    assert mem_add.action == MemoryAction.ADD
    mem_noop = mem_mgr.put(
        MemoryLayer.WORKSPACE_KNOWLEDGE,
        "repo/m2-l3/expected_token",
        "AGATEON_M2_L3_OK",
        source_ref="l3:test",
        goal_id=goal_id,
    )
    assert mem_noop.action == MemoryAction.NOOP
    mem_bundle = mem_mgr.build_harness_context_bundle(
        harness_id="opencode",
        workspace_key="repo/m2-l3",
    )
    assert len(mem_bundle.entries) == 1

    # 4. Real OpenCode execution inside real Linux OS sandbox + honest single-harness Tier 2 fallback
    available_reviewers = [ReviewerIdentity(harness_id="opencode", model_family="xrouter-nx1")]
    if dsh_caps.available:
        available_reviewers.append(ReviewerIdentity(harness_id="dsh", model_family="deepseek"))

    clauses = (
        ContractClause(
            id="C1",
            text="Create m2_l3_result.txt containing AGATEON_M2_L3_OK",
            provenance=ClauseProvenance.USER_EXPLICIT,
            risk=RiskLevel.HIGH,
            verifiable_by=("tier1:l3-content-check",),
        ),
    )
    prompt = (
        "Create a file named m2_l3_result.txt in the current working directory "
        "containing the exact single line: AGATEON_M2_L3_OK\n\n"
        f"{mem_bundle.rendered_markdown}"
    )

    t0 = time.perf_counter()
    result = PrototypeFlowRunner(registry).run_goal_loop(
        goal_id=goal_id,
        prompt=prompt,
        source_dir=workspace,
        clauses=clauses,
        isolator_kind="git_worktree",
        sandbox_name=sandbox.name,
        harness_id="opencode",
        receipt_output_path=receipt_path,
        probe_dir=probe_dir,
        skills=[(auth_pkg, skill_file)],
        verifiers=(_DeliverableContentVerifier("m2_l3_result.txt", "AGATEON_M2_L3_OK", "C1"),),
        allow_network=True,
        minimal_env=_l3_opencode_env(),
        timeout_seconds=90.0,
        enable_tiered_review=True,
        worker_model_family="xrouter-nx1",
        available_reviewers=available_reviewers,
        revision_count=replan.revision.version,
    )
    elapsed_ms = int((time.perf_counter() - t0) * 1000)

    assert result.harness_exit_code == 0
    assert result.assurance.verdict == Verdict.PASS
    assert result.write_back.applied is True
    assert "AGATEON_M2_L3_OK" in (workspace / "m2_l3_result.txt").read_text(encoding="utf-8")
    assert not (workspace / ".agents").exists()

    expected_tier = 3 if dsh_caps.available else 2
    assert result.assurance.record.tier == expected_tier
    assert result.review_outcome is not None
    assert result.review_outcome.selection.degraded_from_tier3 is (not dsh_caps.available)

    # 5. Offline VerifiableReceipt verification via CLI
    capsys.readouterr()
    rc_verify = cli_main(
        ["verify-receipt", "--receipt", str(receipt_path), "--db", str(db_path), "--json"]
    )
    verify_out = json.loads(capsys.readouterr().out)
    assert rc_verify == 0
    assert verify_out["valid"] is True
    assert verify_out["ledger_chain_valid"] is True
    assert verify_out["head_hash_matched"] is True
    assert verify_out["artifact_hash_matched"] is True

    m2_summary = {
        "goal_id": goal_id,
        "opencode_version": caps.version,
        "model": model_id,
        "dsh_available": dsh_caps.available,
        "sandbox_backend": sandbox.name,
        "plan_revision_version": replan.revision.version,
        "skill_state": auth_pkg.lifecycle_state.value,
        "memory_entries_injected": len(mem_bundle.entries),
        "assurance_tier": result.assurance.record.tier,
        "degraded_from_tier3": result.review_outcome.selection.degraded_from_tier3,
        "elapsed_ms": elapsed_ms,
        "events_parsed": len(result.events_parsed),
        "verdict": result.assurance.verdict.value,
        "write_back_applied": result.write_back.applied,
        "verify_receipt": verify_out,
    }
    with capsys.disabled():
        print("\n" + json.dumps(m2_summary, indent=2, ensure_ascii=False))
