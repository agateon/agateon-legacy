"""End-to-end M2 integration tests for CLI run-flow closure and hexagonal composition root (T108b / G2-C7)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agateon.cli.main import main as cli_main
from agateon.control.skills import remediate_skill_markdown


def _write_profile_json(path: Path) -> None:
    profile = {
        "profile_id": "prof-m2-e2e",
        "name": "M2 Full Closure Flow",
        "version": 1,
        "lifecycle_state": "verified",
        "spec": {
            "intent_contract_template": {"default_risk": "high"},
            "task_flow_blueprint": {
                "nodes": [
                    {
                        "id": "analyze",
                        "title": "Analyze workspace",
                        "artifact_outputs": ["analysis"],
                        "write_resources": ["docs/analysis.md"],
                        "tier": "fast",
                    },
                    {
                        "id": "deliver",
                        "title": "Deliver artifact",
                        "depends_on": ["analyze"],
                        "artifact_inputs": ["analysis"],
                        "write_resources": ["deliverable.txt"],
                        "tier": "standard",
                    },
                ]
            },
            "stage_skills": {"deliver": ["m2-audit"]},
            "isolation_policy": {"workspace_mode": "staged_cow"},
            "verification_contract": {"min_tier": 2},
            "routing_and_budget": {
                "default_tier": "standard",
                "max_replan_rounds": 2,
                "max_retries": 1,
            },
        },
    }
    path.write_text(json.dumps(profile), encoding="utf-8")


@pytest.mark.contract("G2-C7")
def test_m2_cli_run_flow_full_chain_tier3_and_offline_receipt_verification(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    workspace = tmp_path / "user_project"
    workspace.mkdir()
    (workspace / "README.md").write_text("# User Project\n", encoding="utf-8")

    state_dir = tmp_path / "agateon_state"
    state_dir.mkdir()
    db_path = state_dir / "agateon.sqlite3"
    receipt_path = state_dir / "m2_receipt.json"

    # 1. Register 6-element Profile via CLI
    profile_file = state_dir / "profile.json"
    _write_profile_json(profile_file)
    assert (
        cli_main(["profile", "register", "--db", str(db_path), "--file", str(profile_file), "--json"])
        == 0
    )
    assert json.loads(capsys.readouterr().out)["ok"] is True

    # 2. Register and promote AAIF SKILL.md via CLI (candidate -> experimental -> verified)
    raw_skill_md = state_dir / "raw-SKILL.md"
    raw_content = "# Instructions\nVerify M2 deliverable cleanly.\n"
    raw_skill_md.write_text(raw_content, encoding="utf-8")
    assert (
        cli_main(
            [
                "skill",
                "register",
                "--db",
                str(db_path),
                "--id",
                "sk-m2-audit",
                "--name",
                "m2-audit",
                "--source-uri",
                "https://skills.example.org/m2-audit@1.0.0",
                "--version",
                "1.0.0",
                "--file",
                str(raw_skill_md),
                "--json",
            ]
        )
        == 0
    )
    capsys.readouterr()

    # Materialize normalized SKILL.md matching persisted SHA-256 for injection
    remediated = remediate_skill_markdown(
        raw_content, name="m2-audit", version="1.0.0"
    )
    normalized_skill_file = state_dir / "m2-audit-SKILL.md"
    normalized_skill_file.write_text(remediated.normalized_content, encoding="utf-8")

    assert (
        cli_main(
            [
                "skill",
                "transition",
                "--db",
                str(db_path),
                "--id",
                "sk-m2-audit",
                "--to",
                "experimental",
                "--json",
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert (
        cli_main(
            [
                "skill",
                "transition",
                "--db",
                str(db_path),
                "--id",
                "sk-m2-audit",
                "--to",
                "verified",
                "--json",
            ]
        )
        == 0
    )
    capsys.readouterr()

    # 3. Seed vendor-neutral 3-layer AUDN memory via CLI
    assert (
        cli_main(
            [
                "memory",
                "put",
                "--db",
                str(db_path),
                "--layer",
                "workspace_knowledge",
                "--key",
                "repo/m2/convention",
                "--content",
                "Always verify receipts offline.",
                "--json",
            ]
        )
        == 0
    )
    capsys.readouterr()

    # 4. Run full M2 flow via CLI `run-flow --json` with replan + skill + memory + Tier 3 reviewer
    rc = cli_main(
        [
            "run-flow",
            "--workspace",
            str(workspace),
            "--db",
            str(db_path),
            "--receipt",
            str(receipt_path),
            "--profile-id",
            "prof-m2-e2e",
            "--replan-node",
            "deliver",
            "--replan-note",
            "Injected upstream discovery context",
            "--skill-id",
            "sk-m2-audit",
            "--skill-file",
            str(normalized_skill_file),
            "--memory-workspace-key",
            "repo/m2",
            "--reviewer-harness",
            "dsh",
            "--reviewer-family",
            "deepseek",
            "--output-file",
            "m2_deliverable.txt",
            "--json",
        ]
    )
    out = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert out["ok"] is True
    assert out["profile_id"] == "prof-m2-e2e"
    assert out["plan_revision_version"] == 2
    assert out["batches_count"] == 2
    assert out["skill_ids"] == ["sk-m2-audit"]
    assert out["memory_entries_loaded"] == 1
    assert out["post_run_memory_action"] == "ADD"
    assert out["review_tier"] == 3
    assert out["degraded_from_tier3"] is False
    assert out["verdict"] == "PASS"
    assert out["write_back_applied"] is True
    assert out["offline_verified"] is True

    # Controlled write-back delivered output with zero `.agents` pollution in user project
    assert (workspace / "m2_deliverable.txt").is_file()
    assert not (workspace / ".agents").exists()

    # 5. Independent offline CLI `verify-receipt --json` confirms tamper-free receipt & hash chain
    rc_verify = cli_main(
        ["verify-receipt", "--receipt", str(receipt_path), "--db", str(db_path), "--json"]
    )
    verify_out = json.loads(capsys.readouterr().out)
    assert rc_verify == 0
    assert verify_out["valid"] is True
    assert verify_out["ledger_chain_valid"] is True


@pytest.mark.contract("G2-C7")
def test_m2_cli_run_flow_single_harness_tier2_fallback_and_revoked_skill_block(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    workspace = tmp_path / "single_ws"
    workspace.mkdir()
    state_dir = tmp_path / "single_state"
    state_dir.mkdir()
    db_path = state_dir / "agateon.sqlite3"
    receipt_path = state_dir / "single_receipt.json"
    profile_file = state_dir / "profile.json"
    _write_profile_json(profile_file)

    # Single-harness high-risk run-flow degrades honestly to Tier 2 without blocking delivery
    rc = cli_main(
        [
            "run-flow",
            "--workspace",
            str(workspace),
            "--db",
            str(db_path),
            "--receipt",
            str(receipt_path),
            "--profile-file",
            str(profile_file),
            "--output-file",
            "single_out.txt",
            "--json",
        ]
    )
    out = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert out["ok"] is True
    assert out["review_tier"] == 2
    assert out["degraded_from_tier3"] is True
    assert out["offline_verified"] is True
    assert (workspace / "single_out.txt").is_file()

    # Revoked skill MUST be intercepted Fail-Closed by run-flow
    raw_md = state_dir / "rev-SKILL.md"
    raw_content = "# Instructions\nSimple check.\n"
    raw_md.write_text(raw_content, encoding="utf-8")
    assert (
        cli_main(
            [
                "skill",
                "register",
                "--db",
                str(db_path),
                "--id",
                "sk-rev",
                "--name",
                "rev-check",
                "--source-uri",
                "https://skills.example.org/rev@1.0.0",
                "--version",
                "1.0.0",
                "--file",
                str(raw_md),
                "--json",
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert (
        cli_main(
            [
                "skill",
                "transition",
                "--db",
                str(db_path),
                "--id",
                "sk-rev",
                "--to",
                "revoked",
                "--reason",
                "compromised",
                "--json",
            ]
        )
        == 0
    )
    capsys.readouterr()

    rc_blocked = cli_main(
        [
            "run-flow",
            "--workspace",
            str(workspace),
            "--db",
            str(db_path),
            "--receipt",
            str(state_dir / "blocked_receipt.json"),
            "--profile-file",
            str(profile_file),
            "--skill-id",
            "sk-rev",
            "--skill-file",
            str(raw_md),
            "--json",
        ]
    )
    blocked_out = json.loads(capsys.readouterr().out)
    assert rc_blocked == 1
    assert blocked_out["ok"] is False
    assert "REVOKED" in blocked_out["error"]
