"""Security regression tests for PrototypeFlowRunner sandbox enforcement and GitWorktree dirty-tree safety."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from agateon.adapters import DeterministicScriptHarness
from agateon.control.flow import PrototypeFlowRunner, SandboxEnforcementError
from agateon.domain.models import (
    ClauseProvenance,
    ContractClause,
    RiskLevel,
    SandboxPolicy,
    SandboxProbeReport,
)
from agateon.isolation import (
    DegradedNoSandboxBackend,
    GitWorktreeIsolator,
    StagedWorkspaceIsolator,
    run_sandbox_probe,
)
from agateon.plugins import ExtensionRegistry
from agateon.storage import SQLiteLedger


class _LeakyFailBackend:
    """Broken sandbox backend that fails escape probes (SandboxStatus.FAIL)."""

    name: str = "leaky-fail"

    def wrap_command(self, cmd: list[str], policy: SandboxPolicy) -> list[str]:
        return list(cmd)

    def probe(self, probe_dir: Path) -> SandboxProbeReport:
        return run_sandbox_probe(self, probe_dir)


def _init_git_repo(repo: Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "-C", str(repo), "init", "-b", "main"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test"], check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", str(repo), "config", "user.email", "test@example.com"],
        check=True,
        capture_output=True,
    )
    (repo / "app.py").write_text("x = 1\n", encoding="utf-8")
    (repo / "dirty.py").write_text("d = 1\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-m", "init"], check=True, capture_output=True)


@pytest.mark.security
def test_flow_runner_hard_aborts_on_failed_or_degraded_sandbox_never_runs_bare(
    tmp_path: Path,
) -> None:
    for backend in (_LeakyFailBackend(), DegradedNoSandboxBackend()):
        case_dir = tmp_path / backend.name
        ws = case_dir / "workspace"
        ws.mkdir(parents=True)
        sentinel = case_dir / "should_never_exist.txt"

        ledger = SQLiteLedger(case_dir / "agateon.db")
        reg = ExtensionRegistry()
        reg.set_storage(ledger)
        reg.register_sandbox(backend)
        reg.register_isolator(StagedWorkspaceIsolator(staging_root=case_dir / "staging"))
        reg.register_adapter(
            DeterministicScriptHarness(writes={str(sentinel): "ESCAPED_BARE_EXECUTION"})
        )

        runner = PrototypeFlowRunner(reg)
        clauses = (
            ContractClause(
                id="C1",
                text="High risk operation",
                provenance=ClauseProvenance.USER_EXPLICIT,
                risk=RiskLevel.HIGH,
            ),
        )
        with pytest.raises(SandboxEnforcementError):
            runner.run_goal_loop(
                goal_id=f"goal-{backend.name}",
                prompt="Should be blocked before execution",
                source_dir=ws,
                clauses=clauses,
                isolator_kind="staged_cow",
                sandbox_name=backend.name,
                harness_id="script_harness",
                receipt_output_path=case_dir / "receipt.json",
                probe_dir=case_dir / "probe",
            )

        assert not sentinel.exists(), f"Harness executed unsandboxed under {backend.name}!"
        events = ledger.list_events(goal_id=f"goal-{backend.name}")
        assert any(e.event_type == "sandbox_execution_blocked" for e in events)
        assert ledger.verify_ledger_chain() is True


@pytest.mark.security
def test_git_worktree_write_back_preserves_untracked_and_protects_dirty_local_files(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    staging = tmp_path / "staging"
    _init_git_repo(repo)

    # User has an untracked draft file and an uncommitted edit to dirty.py
    (repo / "local_draft.txt").write_text("my precious uncommitted notes\n", encoding="utf-8")
    (repo / "dirty.py").write_text("d = 999  # local uncommitted edit\n", encoding="utf-8")

    iso = GitWorktreeIsolator(staging_root=staging)
    ws = iso.prepare(repo, "dirty-tree-safe")

    # 1. Worker edits clean file app.py -> write-back applies app.py and MUST NOT delete local_draft.txt
    (Path(ws.working_dir) / "app.py").write_text("x = 2\n", encoding="utf-8")
    wb_ok = iso.write_back(ws, strip_paths=[])
    assert wb_ok.applied is True
    assert (repo / "app.py").read_text(encoding="utf-8") == "x = 2\n"
    assert (repo / "local_draft.txt").read_text(encoding="utf-8") == "my precious uncommitted notes\n"
    assert (repo / "dirty.py").read_text(encoding="utf-8") == "d = 999  # local uncommitted edit\n"
    iso.cleanup(ws)

    # 2. If worker edits dirty.py (which has uncommitted local changes in repo), write-back MUST abort
    ws2 = iso.prepare(repo, "dirty-conflict-guard")
    (Path(ws2.working_dir) / "dirty.py").write_text("d = 2  # worker overwrite\n", encoding="utf-8")
    wb_conflict = iso.write_back(ws2, strip_paths=[])
    assert wb_conflict.applied is False
    assert "dirty.py" in wb_conflict.conflict_files
    assert (repo / "dirty.py").read_text(encoding="utf-8") == "d = 999  # local uncommitted edit\n"
    iso.cleanup(ws2)
