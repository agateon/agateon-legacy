"""End-to-end integration tests for `agate-rt.py` CLI, Read-Only Ledger Exporter, and Package Integrity.

Covers:
  - BDD-1: End-to-end vertical slice via `agate-rt.py create -> plan -> dispatch / run` with real SubprocessCliAdapter.
  - BDD-6: Read-only hash-chain `gate-events.jsonl` export verified by `agate/scripts/check-events.py` with zero SQLite mutation.
  - BDD-7: Package manifest includes `agate/{core,runtime,profiles,adapters,assurance}` and excludes `tests/`.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from agate.adapters.mock import MockBehavior, MockHarnessAdapter
from agate.core.models import (
    CandidateSpec,
    IntentSpec,
    OutcomeCriterion,
    OutcomeSpec,
    ProfileSpec,
    ScopeSpec,
    VerifySpec,
)
from agate.runtime.engine import RuntimeEngine
from agate.runtime.exporter import export_task_ledger
from agate.runtime.store import RuntimeStore

REPO_ROOT = Path(__file__).resolve().parents[3]
AGATE_RT_SCRIPT = REPO_ROOT / "agate" / "scripts" / "agate-rt.py"
CHECK_EVENTS_SCRIPT = REPO_ROOT / "agate" / "scripts" / "check-events.py"


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return proc.stdout.strip()


def _init_git_repo(repo: Path) -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init")
    _git(repo, "config", "user.name", "Agateon E2E")
    _git(repo, "config", "core.autocrlf", "false")
    _git(repo, "config", "user.email", "e2e@agateon.local")
    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "calc.py").write_text("RESULT = 0\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial commit")
    return repo


def _run_agate_rt(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        [sys.executable, str(AGATE_RT_SCRIPT), *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if check and proc.returncode != 0:
        raise AssertionError(
            f"agate-rt.py failed (rc={proc.returncode}):\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}"
        )
    return proc


@pytest.mark.windows_smoke
def test_bdd1_and_bdd6_agate_rt_cli_end_to_end_and_readonly_export(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path / "target_repo")
    rt_dir = tmp_path / "rt"
    db_path = rt_dir / "runtime.db"

    # Real headless Python worker script invoked by SubprocessCliAdapter
    worker_script = tmp_path / "real_worker.py"
    worker_script.write_text(
        "import os, pathlib\n"
        "assert os.environ.get('AGATE_DISPATCH_ID'), 'missing AGATE_DISPATCH_ID'\n"
        "assert os.path.isfile(os.environ['AGATE_CONTEXT_VIEW']), 'missing context view'\n"
        "p = pathlib.Path('src/calc.py')\n"
        "p.write_text('RESULT = 100\\n', encoding='utf-8')\n",
        encoding="utf-8",
    )

    verify_script = tmp_path / "real_verify.py"
    verify_script.write_text(
        "import pathlib, sys\n"
        "txt = pathlib.Path('src/calc.py').read_text(encoding='utf-8')\n"
        "sys.exit(0 if 'RESULT = 100' in txt else 1)\n",
        encoding="utf-8",
    )

    cli_cmd = f'"{sys.executable}" "{worker_script}"'
    verify_cmd = f'"{sys.executable}" "{verify_script}"'

    # 1. `agate-rt.py create`
    res_create = json.loads(
        _run_agate_rt(
            "--runtime-dir",
            str(rt_dir),
            "--repo",
            str(repo),
            "create",
            "--task-id",
            "TAG0052",
            "--title",
            "M1 E2E Vertical Slice",
            "--intent",
            "Update src/calc.py RESULT to 100 in isolated worktree",
            "--criterion",
            "src/calc.py contains RESULT = 100",
        ).stdout
    )
    assert res_create["ok"] is True
    assert res_create["status"] == "READY"

    # 2. `agate-rt.py plan`
    res_plan = json.loads(
        _run_agate_rt(
            "--runtime-dir",
            str(rt_dir),
            "--repo",
            str(repo),
            "plan",
            "--task-id",
            "TAG0052",
            "--wu-id",
            "wu_calc",
            "--objective",
            "Set RESULT = 100 in src/calc.py",
            "--include",
            "src/",
            "--expected-output",
            "src/calc.py",
            "--verify-cmd",
            verify_cmd,
        ).stdout
    )
    assert res_plan["ok"] is True
    assert res_plan["status"] == "READY"

    # 3. `agate-rt.py dispatch` via real SubprocessCliAdapter + Git Worktree isolation
    res_disp = json.loads(
        _run_agate_rt(
            "--runtime-dir",
            str(rt_dir),
            "--repo",
            str(repo),
            "dispatch",
            "--wu-id",
            "wu_calc",
            "--cli-cmd",
            cli_cmd,
        ).stdout
    )
    assert res_disp["ok"] is True
    assert res_disp["task_status"] == "COMPLETED"
    assert res_disp["wu_status"] == "SUCCEEDED"
    assert res_disp["dispatch_status"] == "SUCCEEDED"
    assert res_disp["verdict"] == "PASS"
    assert os.path.isfile(res_disp["context_view_path"])

    # Verified changeset was imported back into target_repo main working tree
    assert (repo / "src" / "calc.py").read_text(encoding="utf-8") == "RESULT = 100\n"

    # 4. `agate-rt.py status`
    res_status = json.loads(
        _run_agate_rt(
            "--runtime-dir",
            str(rt_dir),
            "status",
            "--task-id",
            "TAG0052",
        ).stdout
    )
    assert res_status["status"] == "COMPLETED"
    assert res_status["event_count"] >= 7

    # 5. BDD-6: Read-only export-ledger & check-events.py verification
    # Checkpoint SQLite DB file SHA-256 and event row count before export
    store_before = RuntimeStore(str(db_path))
    events_before = len(store_before.list_events("TAG0052"))
    store_before.close()
    db_sha_before = hashlib.sha256(db_path.read_bytes()).hexdigest()

    export_dir = tmp_path / "exported_task"
    res_exp = json.loads(
        _run_agate_rt(
            "--runtime-dir",
            str(rt_dir),
            "export-ledger",
            "--task-id",
            "TAG0052",
            "--output",
            str(export_dir),
        ).stdout
    )
    assert res_exp["ok"] is True
    assert res_exp["event_count"] == events_before

    db_sha_after = hashlib.sha256(db_path.read_bytes()).hexdigest()
    assert db_sha_before == db_sha_after, "export-ledger must be strictly read-only on SQLite DB"

    # Run official check-events.py against exported gate-events.jsonl
    chk = subprocess.run(
        [sys.executable, str(CHECK_EVENTS_SCRIPT), str(export_dir)],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert chk.returncode == 0, f"check-events.py failed: {chk.stderr}"
    assert "账本审计通过" in chk.stderr


@pytest.mark.windows_smoke
def test_bdd6_exporter_with_fallback_dispatch_route_passes_check_events(tmp_path: Path) -> None:
    """Verify exported `dispatch_route` events with candidate fallback satisfy check-events.py rule #8."""
    db_path = tmp_path / "rt" / "state.db"
    store = RuntimeStore(str(db_path))
    try:
        profile = ProfileSpec(
            profile_id="software-task",
            profile_version="0.9.0",
            policy_version="1.0",
            description="fallback test",
            candidates=[
                CandidateSpec(candidate_id="primary", adapter_name="mock"),
                CandidateSpec(candidate_id="fallback", adapter_name="mock"),
            ],
            max_attempts=2,
        )
        mock = MockHarnessAdapter()
        mock.enqueue_candidate_behavior(
            "primary",
            MockBehavior(exit_code=1, failure_class="rate_limited_candidate"),
        )
        mock.enqueue_candidate_behavior(
            "fallback",
            MockBehavior(exit_code=0, write_files={"ok.txt": "done\n"}),
        )
        engine = RuntimeEngine(store, str(tmp_path / "rt"), adapters={"mock": mock})
        engine.create_task(
            "TAG0052",
            "Fallback export test",
            IntentSpec(raw_input="test fallback route export"),
            OutcomeSpec(criteria=[OutcomeCriterion("c1", "ok.txt exists")]),
            profile,
        )
        engine.plan_work_unit(
            "wu_fb",
            "TAG0052",
            "write ok.txt",
            ScopeSpec(included_paths=["ok.txt"]),
            expected_outputs=["ok.txt"],
            verify_spec=VerifySpec(commands=[]),
            profile_id=profile.profile_id,
        )
        disp, rec = engine.execute_work_unit("wu_fb", profile)
        assert disp.candidate_id == "fallback"
        assert rec is not None and rec.verdict == "PASS"

        task_dir = tmp_path / "task_fb"
        ledger_file = task_dir / "gate-events.jsonl"
        export_task_ledger(store, "TAG0052", str(ledger_file))

        chk = subprocess.run(
            [sys.executable, str(CHECK_EVENTS_SCRIPT), str(task_dir)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        assert chk.returncode == 0, f"check-events.py rejected fallback ledger: {chk.stderr}"
    finally:
        store.close()


def test_bdd7_package_manifest_includes_all_m1_runtime_packages() -> None:
    sys.path.insert(0, str(REPO_ROOT / "agate" / "scripts"))
    import agate_package  # type: ignore[import-not-found]

    entries = agate_package.list_package(REPO_ROOT, "HEAD")
    paths = {e[0] if isinstance(e, tuple) else str(e) for e in entries}
    # Committed subpackages from Wave A/B/C must be present, and tests/ excluded
    for expected_subpkg in ("core", "profiles", "runtime", "adapters", "assurance"):
        assert any(
            p.startswith(f"agate/{expected_subpkg}/") for p in paths
        ), f"agate/{expected_subpkg}/ missing from package manifest"
    assert not any(p.startswith("agate/tests/") for p in paths)
