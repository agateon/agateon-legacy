"""Integration tests for Git Worktree Isolation, Changeset Scope Audit & DeterministicVerifier.

Covers BDD-4 (Independent 4-state Verifier), BDD-8 (Worktree Isolation & Controlled Import),
and BDD-9 (Changeset Mechanical Scope Audit: delete/rename/untracked/symlink/ignored/case).
"""

from __future__ import annotations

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
from agate.runtime.store import RuntimeStore
from agate.runtime.worktree import WorktreeManager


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
    _git(repo, "config", "user.name", "Agateon Test")
    _git(repo, "config", "core.autocrlf", "false")
    _git(repo, "config", "user.email", "test@agateon.local")
    (repo / ".gitignore").write_text("*.ignored\n", encoding="utf-8")
    (repo / "src").mkdir(exist_ok=True)
    (repo / "docs").mkdir(exist_ok=True)
    (repo / "src" / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    (repo / "src" / "secret.py").write_text("SECRET = 'old'\n", encoding="utf-8")
    (repo / "docs" / "readme.md").write_text("# Docs\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial commit")
    return repo


def _make_profile(adapter_name: str = "mock") -> ProfileSpec:
    return ProfileSpec(
        profile_id="software-task",
        profile_version="0.9.0",
        policy_version="1.0",
        description="test profile",
        candidates=[CandidateSpec(candidate_id="cand-1", adapter_name=adapter_name)],
        max_attempts=1,
    )


def _py_cmd(snippet: str) -> str:
    return f'"{sys.executable}" -c "{snippet}"'


@pytest.mark.windows_smoke
def test_bdd4_independent_verifier_four_state_verdicts(tmp_path: Path) -> None:
    store = RuntimeStore(str(tmp_path / "rt" / "state.db"))
    try:
        profile = _make_profile()

        # 1. Worker exits 0 claiming success, but verify_spec fails -> FAIL
        mock = MockHarnessAdapter(
            default_behavior=MockBehavior(write_files={"out.txt": "bad"})
        )
        engine = RuntimeEngine(store, str(tmp_path / "rt"), adapters={"mock": mock})
        engine.create_task(
            "T-BDD4-FAIL",
            "Verify false success rejected",
            IntentSpec(raw_input="produce valid out.txt"),
            OutcomeSpec(criteria=[OutcomeCriterion("c1", "check out.txt")]),
            profile,
        )
        engine.plan_work_unit(
            "WU-FAIL",
            "T-BDD4-FAIL",
            "write out.txt",
            ScopeSpec(included_paths=["out.txt"]),
            expected_outputs=["out.txt"],
            verify_spec=VerifySpec(
                commands=[_py_cmd("import sys; sys.exit(1)")],
                timeout_seconds=15,
            ),
            profile_id=profile.profile_id,
        )
        disp, rec = engine.execute_work_unit("WU-FAIL", profile)
        assert disp.status == "SUCCEEDED"
        assert rec is not None and rec.verdict == "FAIL"
        assert store.get_work_unit("WU-FAIL").status == "FAILED"  # type: ignore[union-attr]
        assert store.get_task("T-BDD4-FAIL").status == "FAILED"  # type: ignore[union-attr]

        # 2. Verify command times out -> UNKNOWN(verifier_crashed) & BLOCKED
        mock_to = MockHarnessAdapter(
            default_behavior=MockBehavior(write_files={"out.txt": "ok"})
        )
        engine.register_adapter(mock_to)
        engine.create_task(
            "T-BDD4-UNK",
            "Verify timeout yields UNKNOWN",
            IntentSpec(raw_input="run slow verifier"),
            OutcomeSpec(criteria=[OutcomeCriterion("c1", "slow cmd")]),
            profile,
        )
        engine.plan_work_unit(
            "WU-UNK",
            "T-BDD4-UNK",
            "write out.txt",
            ScopeSpec(included_paths=["out.txt"]),
            expected_outputs=["out.txt"],
            verify_spec=VerifySpec(
                commands=[_py_cmd("import time; time.sleep(5)")],
                timeout_seconds=1,
            ),
            profile_id=profile.profile_id,
        )
        _, rec_unk = engine.execute_work_unit("WU-UNK", profile)
        assert rec_unk is not None
        assert rec_unk.verdict == "UNKNOWN"
        assert rec_unk.unknown_reason == "verifier_crashed"
        assert store.get_work_unit("WU-UNK").status == "BLOCKED"  # type: ignore[union-attr]

        # 3. Zero mechanical criteria -> NEEDS_HUMAN_DECISION & BLOCKED
        mock_hd = MockHarnessAdapter(default_behavior=MockBehavior())
        engine.register_adapter(mock_hd)
        engine.create_task(
            "T-BDD4-HD",
            "Verify no criteria yields NEEDS_HUMAN_DECISION",
            IntentSpec(raw_input="subjective review"),
            OutcomeSpec(criteria=[OutcomeCriterion("c1", "manual sign-off")]),
            profile,
        )
        engine.plan_work_unit(
            "WU-HD",
            "T-BDD4-HD",
            "draft subjective text",
            ScopeSpec(),
            expected_outputs=[],
            verify_spec=VerifySpec(commands=[]),
            profile_id=profile.profile_id,
        )
        _, rec_hd = engine.execute_work_unit("WU-HD", profile)
        assert rec_hd is not None and rec_hd.verdict == "NEEDS_HUMAN_DECISION"
        assert store.get_work_unit("WU-HD").status == "BLOCKED"  # type: ignore[union-attr]
    finally:
        store.close()


@pytest.mark.windows_smoke
def test_bdd8_worktree_isolation_and_controlled_import(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path / "repo")
    # Pre-existing unrelated dirty file in main repo must stay untouched
    (repo / "notes").mkdir()
    (repo / "notes" / "local.txt").write_text("user dirty note\n", encoding="utf-8")

    store = RuntimeStore(str(tmp_path / "rt" / "state.db"))
    try:
        profile = _make_profile()
        check_cmd = _py_cmd(
            "import pathlib, sys; sys.exit(0 if 'VALUE = 42' in pathlib.Path('src/app.py').read_text(encoding='utf-8') else 1)"
        )

        # Case A: Worker writes invalid code -> FAIL, main repo NOT polluted
        mock_bad = MockHarnessAdapter(
            default_behavior=MockBehavior(write_files={"src/app.py": "VALUE = 999\n"})
        )
        engine = RuntimeEngine(
            store,
            str(tmp_path / "rt"),
            adapters={"mock": mock_bad},
            repo_dir=str(repo),
        )
        engine.create_task(
            "T-BDD8",
            "Worktree isolation",
            IntentSpec(raw_input="set VALUE = 42"),
            OutcomeSpec(criteria=[OutcomeCriterion("c1", "VALUE == 42")]),
            profile,
        )
        engine.plan_work_unit(
            "WU-8A",
            "T-BDD8",
            "update src/app.py",
            ScopeSpec(included_paths=["src/"]),
            expected_outputs=["src/app.py"],
            verify_spec=VerifySpec(commands=[check_cmd], timeout_seconds=15),
            profile_id=profile.profile_id,
        )
        _, rec_fail = engine.execute_work_unit("WU-8A", profile)
        assert rec_fail is not None and rec_fail.verdict == "FAIL"
        assert (repo / "src" / "app.py").read_text(encoding="utf-8") == "VALUE = 1\n"
        assert (repo / "notes" / "local.txt").read_text(encoding="utf-8") == "user dirty note\n"

        # Case B: Worker writes valid code + new file -> PASS, imported cleanly & dirty note preserved
        mock_good = MockHarnessAdapter(
            default_behavior=MockBehavior(
                    write_files={
                        "src/app.py": "VALUE = 42\n",
                        "src/helper.py": "HELPER = True\n",
                    }
            )
        )
        engine.register_adapter(mock_good)
        engine.plan_work_unit(
            "WU-8B",
            "T-BDD8",
            "update src/app.py to 42",
            ScopeSpec(included_paths=["src/"]),
            expected_outputs=["src/app.py", "src/helper.py"],
            verify_spec=VerifySpec(commands=[check_cmd], timeout_seconds=15),
            profile_id=profile.profile_id,
        )
        disp_ok, rec_ok = engine.execute_work_unit("WU-8B", profile)
        assert rec_ok is not None and rec_ok.verdict == "PASS"
        assert disp_ok.changeset.get("scope_ok") is True
        assert store.get_work_unit("WU-8B").status == "SUCCEEDED"  # type: ignore[union-attr]
        assert (repo / "src" / "app.py").read_text(encoding="utf-8") == "VALUE = 42\n"
        assert (repo / "src" / "helper.py").read_text(encoding="utf-8") == "HELPER = True\n"
        assert (repo / "notes" / "local.txt").read_text(encoding="utf-8") == "user dirty note\n"
    finally:
        store.close()


@pytest.mark.windows_smoke
def test_bdd8_worktree_import_blocks_on_dirty_conflict(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path / "repo")
    # Dirty conflicting edit in main repo
    (repo / "src" / "app.py").write_text("VALUE = 777  # local edit\n", encoding="utf-8")

    store = RuntimeStore(str(tmp_path / "rt" / "state.db"))
    try:
        profile = _make_profile()
        mock = MockHarnessAdapter(
            default_behavior=MockBehavior(write_files={"src/app.py": "VALUE = 42\n"})
        )
        engine = RuntimeEngine(
            store,
            str(tmp_path / "rt"),
            adapters={"mock": mock},
            repo_dir=str(repo),
        )
        engine.create_task(
            "T-CONFLICT",
            "Conflict protection",
            IntentSpec(raw_input="set VALUE = 42"),
            OutcomeSpec(criteria=[OutcomeCriterion("c1", "VALUE == 42")]),
            profile,
        )
        engine.plan_work_unit(
            "WU-CONF",
            "T-CONFLICT",
            "update src/app.py",
            ScopeSpec(included_paths=["src/"]),
            expected_outputs=["src/app.py"],
            verify_spec=VerifySpec(commands=[], timeout_seconds=15),
            profile_id=profile.profile_id,
        )
        disp, rec = engine.execute_work_unit("WU-CONF", profile)
        assert rec is not None and rec.verdict == "PASS"
        assert store.get_work_unit("WU-CONF").status == "BLOCKED"  # type: ignore[union-attr]
        assert store.get_task("T-CONFLICT").status == "BLOCKED"  # type: ignore[union-attr]
        # Main repo dirty file MUST NOT be clobbered
        assert (repo / "src" / "app.py").read_text(encoding="utf-8") == "VALUE = 777  # local edit\n"
        # Worktree kept for human inspection
        assert disp.worktree_path is not None and os.path.isdir(disp.worktree_path)
    finally:
        store.close()


@pytest.mark.windows_smoke
def test_bdd9_changeset_scope_audit_violations(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path / "repo")
    store = RuntimeStore(str(tmp_path / "rt" / "state.db"))
    try:
        profile = _make_profile()

        # 1. End-to-end: Worker touches out-of-scope docs/readme.md -> Assurance(FAIL), main untouched
        mock_oob = MockHarnessAdapter(
            default_behavior=MockBehavior(
                    write_files={
                        "src/app.py": "VALUE = 2\n",
                        "docs/readme.md": "# Hijacked\n",
                    }
            )
        )
        engine = RuntimeEngine(
            store,
            str(tmp_path / "rt"),
            adapters={"mock": mock_oob},
            repo_dir=str(repo),
        )
        engine.create_task(
            "T-BDD9",
            "Scope audit",
            IntentSpec(raw_input="edit src only"),
            OutcomeSpec(criteria=[OutcomeCriterion("c1", "scope respected")]),
            profile,
        )
        engine.plan_work_unit(
            "WU-9",
            "T-BDD9",
            "edit src/app.py only",
            ScopeSpec(included_paths=["src/"], excluded_paths=["src/secret.py"]),
            expected_outputs=["src/app.py"],
            verify_spec=VerifySpec(commands=[]),
            profile_id=profile.profile_id,
        )
        disp, rec = engine.execute_work_unit("WU-9", profile)
        assert rec is not None and rec.verdict == "FAIL"
        assert disp.changeset.get("scope_ok") is False
        assert disp.failure_class == "scope_violation"
        assert any("docs/readme.md" in v for v in disp.changeset.get("scope_violations", []))
        assert (repo / "docs" / "readme.md").read_text(encoding="utf-8") == "# Docs\n"
        assert (repo / "src" / "app.py").read_text(encoding="utf-8") == "VALUE = 1\n"

        # 2. Direct WorktreeManager audit: excluded (case-variant), rename, ignored, escaping symlink
        mgr = WorktreeManager(str(repo), str(tmp_path / "wt_direct"))
        wt_path_str, base_sha = mgr.create_worktree("disp_direct_audit")
        wt = Path(wt_path_str)
        try:
            # Excluded path touched
            (wt / "src" / "secret.py").write_text("SECRET = 'leaked'\n", encoding="utf-8")
            # Unstaged rename out of scope (move src/app.py -> docs/moved_app.py)
            content = (wt / "src" / "app.py").read_text(encoding="utf-8")
            (wt / "src" / "app.py").unlink()
            (wt / "docs" / "moved_app.py").write_text(content, encoding="utf-8")
            # Ignored file written
            (wt / "temp.ignored").write_text("cache\n", encoding="utf-8")
            # Escaping symlink (best-effort on platforms supporting symlinks)
            outside = tmp_path / "outside_target.txt"
            outside.write_text("outside\n", encoding="utf-8")
            symlink_created = False
            try:
                os.symlink(str(outside), str(wt / "src" / "escape_link"))
                symlink_created = True
            except OSError:
                symlink_created = False

            audit = mgr.inspect_changeset(
                wt_path_str,
                base_sha,
                ScopeSpec(included_paths=["src/"], excluded_paths=["SRC/SECRET.PY"]),
            )
            assert audit.scope_ok is False
            assert ("src/app.py", "docs/moved_app.py") in audit.renamed
            assert "temp.ignored" in audit.ignored_written
            assert any("excluded_path_modified: src/secret.py" in v for v in audit.scope_violations)
            assert any("outside_included_scope: docs/moved_app.py" in v for v in audit.scope_violations)
            if symlink_created:
                assert any(s["escapes_worktree"] is True for s in audit.symlinks)
                assert any("symlink_escapes_worktree" in v for v in audit.scope_violations)
        finally:
            mgr.remove_worktree(wt_path_str)
    finally:
        store.close()


@pytest.mark.windows_smoke
def test_p0_1_worktree_crash_before_launch_does_not_false_harvest_existing_file(tmp_path: Path) -> None:
    """P0-1 regression: In Git Worktree mode, an existing tracked file from HEAD must NOT be mistaken
    for a worker-produced artifact when crashing in CREATED state (must halt as side_effect_unverifiable)."""
    repo = _init_git_repo(tmp_path / "repo")
    store = RuntimeStore(str(tmp_path / "rt" / "state.db"))
    try:
        profile = _make_profile()
        mock = MockHarnessAdapter(
            default_behavior=MockBehavior(write_files={"src/app.py": "VALUE = 42\n"})
        )
        engine = RuntimeEngine(
            store,
            str(tmp_path / "rt"),
            adapters={"mock": mock},
            repo_dir=str(repo),
        )
        engine.create_task(
            "T-P0-1",
            "Crash before launch on existing tracked file",
            IntentSpec(raw_input="modify existing src/app.py"),
            OutcomeSpec(criteria=[OutcomeCriterion("c1", "src/app.py updated")]),
            profile,
        )
        engine.plan_work_unit(
            "WU-P0-1",
            "T-P0-1",
            "modify src/app.py",
            ScopeSpec(included_paths=["src/"]),
            expected_outputs=["src/app.py"],
            verify_spec=VerifySpec(commands=[]),
            profile_id=profile.profile_id,
        )
        with pytest.raises(RuntimeError, match="simulated_crash_after_intent_before_launch"):
            engine.execute_work_unit("WU-P0-1", profile, crash_after_intent=True)

        assert mock.launch_count == 0
        disp_r, rec_r, action = engine.reconcile_and_resume("WU-P0-1")
        assert action == "halted_side_effect_unverifiable"
        assert disp_r.status == "UNKNOWN"
        assert disp_r.unknown_reason == "side_effect_unverifiable"
        assert rec_r is not None and rec_r.verdict == "UNKNOWN"
        assert store.get_work_unit("WU-P0-1").status == "BLOCKED"  # type: ignore[union-attr]
    finally:
        store.close()


@pytest.mark.windows_smoke
def test_p0_2_worktree_audit_detects_committed_changes_inside_worktree(tmp_path: Path) -> None:
    """P0-2 regression: If a Worker runs `git commit` inside the isolated worktree,
    inspect_changeset must still compare against base_commit_sha (preventing scope bypass & data loss)."""
    repo = _init_git_repo(tmp_path / "repo")
    mgr = WorktreeManager(str(repo), str(tmp_path / "wt_commits"))

    # 1. Worker commits an out-of-scope file inside detached worktree -> must be caught!
    wt1_str, base1 = mgr.create_worktree("disp_commit_oob")
    wt1 = Path(wt1_str)
    try:
        (wt1 / "docs" / "readme.md").write_text("# Committed OOB\n", encoding="utf-8")
        _git(wt1, "add", "docs/readme.md")
        _git(wt1, "commit", "-m", "worker sneaky commit")
        audit1 = mgr.inspect_changeset(wt1_str, base1, ScopeSpec(included_paths=["src/"]))
        assert audit1.scope_ok is False
        assert "docs/readme.md" in audit1.modified
        assert any("outside_included_scope: docs/readme.md" in v for v in audit1.scope_violations)
    finally:
        mgr.remove_worktree(wt1_str)

    # 2. Worker commits an in-scope change inside detached worktree -> must be audited & imported to main!
    wt2_str, base2 = mgr.create_worktree("disp_commit_ok")
    wt2 = Path(wt2_str)
    try:
        (wt2 / "src" / "app.py").write_text("VALUE = 888\n", encoding="utf-8")
        _git(wt2, "add", "src/app.py")
        _git(wt2, "commit", "-m", "worker valid commit")
        audit2 = mgr.inspect_changeset(wt2_str, base2, ScopeSpec(included_paths=["src/"]))
        assert audit2.scope_ok is True
        assert "src/app.py" in audit2.modified
        mgr.import_changeset_to_main(wt2_str, audit2)
        assert (repo / "src" / "app.py").read_text(encoding="utf-8") == "VALUE = 888\n"
    finally:
        mgr.remove_worktree(wt2_str)
