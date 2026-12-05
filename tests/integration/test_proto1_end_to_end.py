"""End-to-end Prototype 1 integration tests for Git and Non-Git loops + CLI + Receipt tampering (T007)."""

from __future__ import annotations

import json
import sqlite3
import subprocess
from pathlib import Path

from agateon.cli.composition import build_runtime_registry
from agateon.cli.main import main as cli_main
from agateon.control.flow import PrototypeFlowRunner, verify_receipt_offline
from agateon.control.skills import compute_skill_sha256
from agateon.domain.models import (
    ClauseProvenance,
    ContractClause,
    Evidence,
    IsolatedWorkspace,
    OutcomeContract,
    RiskLevel,
    SkillLifecycle,
    SkillPackage,
    Verdict,
)
from agateon.storage import SQLiteLedger


class _ContentVerifier:
    verifier_id: str = "tier1:content-check"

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
            claims_proven=(f"{self._relpath} contains expected text",) if ok else (),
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
    (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-m", "init"], check=True, capture_output=True)


def _make_verified_skill(store: Path) -> tuple[SkillPackage, Path]:
    store.mkdir(parents=True, exist_ok=True)
    content = (
        "---\n"
        "name: proto-check\n"
        "version: 1.0.0\n"
        "---\n"
        "# Proto Check\n"
        "Verify generated output.\n"
    )
    path = store / "SKILL.md"
    path.write_text(content, encoding="utf-8")
    pkg = SkillPackage(
        skill_id="sk-proto-check",
        name="proto-check",
        source_uri="https://skills.example.org/proto-check@1.0.0",
        pinned_version="1.0.0",
        sha256=compute_skill_sha256(content),
        declared_permissions={"network": False, "scripts": False},
        lifecycle_state=SkillLifecycle.VERIFIED,
    )
    return pkg, path


def test_git_and_non_git_end_to_end_loops_and_offline_receipt_tamper_detection(
    tmp_path: Path,
    capsys,
) -> None:
    skill_pkg, skill_file = _make_verified_skill(tmp_path / "skills")

    for mode in ("git_worktree", "staged_cow"):
        case_dir = tmp_path / mode
        workspace = case_dir / "workspace"
        if mode == "git_worktree":
            _init_git_repo(workspace)
        else:
            workspace.mkdir(parents=True)
            (workspace / "notes.txt").write_text("baseline\n", encoding="utf-8")

        db_path = case_dir / "agateon.db"
        staging_root = case_dir / "staging"
        probe_dir = case_dir / "probe"
        probe_dir.mkdir(parents=True)
        receipt_path = case_dir / "receipt.json"

        registry = build_runtime_registry(
            db_path=db_path,
            staging_root=staging_root,
            script_writes={"deliverable.txt": f"hello from {mode}\n"},
        )
        sandbox_name = registry.list_names()["sandboxes"][0]
        runner = PrototypeFlowRunner(registry)

        clauses = (
            ContractClause(
                id="C1",
                text="Create deliverable.txt with expected greeting",
                provenance=ClauseProvenance.USER_EXPLICIT,
                risk=RiskLevel.HIGH,
                verifiable_by=("tier1:content-check",),
            ),
        )

        result = runner.run_goal_loop(
            goal_id=f"goal-{mode}",
            prompt=f"Create deliverable for {mode}",
            source_dir=workspace,
            clauses=clauses,
            isolator_kind=mode,
            sandbox_name=sandbox_name,
            harness_id="script_harness",
            receipt_output_path=receipt_path,
            probe_dir=probe_dir,
            skills=[(skill_pkg, skill_file)],
            verifiers=(_ContentVerifier("deliverable.txt", f"hello from {mode}", "C1"),),
            allow_network=False,
        )

        assert result.assurance.verdict == Verdict.PASS
        assert result.write_back.applied is True
        assert result.harness_exit_code == 0
        assert (workspace / "deliverable.txt").read_text(encoding="utf-8") == f"hello from {mode}\n"
        # Zero pollution: injected .agents/skills/ must NOT leak into source workspace
        assert not (workspace / ".agents").exists()
        assert result.receipt_artifact.kind == "receipt"

        # Offline CLI verify-receipt passes on intact receipt + ledger
        rc_ok = cli_main(
            ["verify-receipt", "--receipt", str(receipt_path), "--db", str(db_path), "--json"]
        )
        out_ok = json.loads(capsys.readouterr().out)
        assert rc_ok == 0
        assert out_ok["valid"] is True
        assert out_ok["ledger_chain_valid"] is True
        assert out_ok["head_hash_matched"] is True
        assert out_ok["artifact_hash_matched"] is True

        # Tamper Test A: altering exported receipt JSON must fail offline verification
        tampered_receipt = case_dir / "tampered_receipt.json"
        tampered_data = json.loads(receipt_path.read_text(encoding="utf-8"))
        tampered_data["verdict"] = "FAIL"
        tampered_receipt.write_text(json.dumps(tampered_data), encoding="utf-8")
        rc_tampered_file = cli_main(
            [
                "verify-receipt",
                "--receipt",
                str(tampered_receipt),
                "--db",
                str(db_path),
                "--json",
            ]
        )
        out_tampered_file = json.loads(capsys.readouterr().out)
        assert rc_tampered_file == 1
        assert out_tampered_file["valid"] is False
        assert out_tampered_file["artifact_hash_matched"] is False

        # Tamper Test B: mutating SQLite events payload must break hash-chain verification
        conn = sqlite3.connect(db_path)
        conn.execute("UPDATE events SET payload_json = '{\"tampered\":true}' WHERE seq = 1")
        conn.commit()
        conn.close()
        res_tampered_db = verify_receipt_offline(receipt_path, SQLiteLedger(db_path))
        assert res_tampered_db.valid is False
        assert res_tampered_db.ledger_chain_valid is False


def test_cli_probe_and_run_proto_json_commands(tmp_path: Path, capsys) -> None:
    # 1. agateon probe --json
    probe_dir = tmp_path / "cli_probe"
    rc_probe = cli_main(["probe", "--dir", str(probe_dir), "--json"])
    probe_out = json.loads(capsys.readouterr().out)
    assert rc_probe == 0
    assert probe_out["status"] == "PASS"
    assert probe_out["fs_isolated"] is True
    assert probe_out["net_isolated"] is True

    # 2. agateon run-proto --json on non-Git workspace
    ws = tmp_path / "cli_ws"
    ws.mkdir()
    db_path = tmp_path / "cli_run" / "agateon.db"
    receipt_path = tmp_path / "cli_run" / "receipt.json"
    rc_run = cli_main(
        [
            "run-proto",
            "--workspace",
            str(ws),
            "--db",
            str(db_path),
            "--receipt",
            str(receipt_path),
            "--output-file",
            "hello.txt",
            "--json",
        ]
    )
    run_out = json.loads(capsys.readouterr().out)
    assert rc_run == 0
    assert run_out["verdict"] == "PASS"
    assert run_out["write_back_applied"] is True
    assert (ws / "hello.txt").is_file()

    # 3. Verify exported receipt via CLI
    rc_verify = cli_main(
        ["verify-receipt", "--receipt", str(receipt_path), "--db", str(db_path), "--json"]
    )
    verify_out = json.loads(capsys.readouterr().out)
    assert rc_verify == 0
    assert verify_out["valid"] is True
