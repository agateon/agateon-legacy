"""Unit tests for GitWorktreeIsolator and StagedWorkspaceIsolator (T003)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from agateon.isolation import (
    GitWorktreeIsolator,
    StagedWorkspaceIsolator,
    hash_directory_tree,
    select_workspace_isolator,
)
from agateon.plugins.protocols import WorkspaceIsolator


def _init_git_repo(repo: Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "-C", str(repo), "init", "-b", "main"], check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", str(repo), "config", "user.name", "Test User"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(repo), "config", "user.email", "test@example.com"],
        check=True,
        capture_output=True,
    )
    (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    (repo / "app.py").write_text("print('v1')\n", encoding="utf-8")
    (repo / "obsolete.txt").write_text("remove me\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-m", "init"],
        check=True,
        capture_output=True,
    )


def test_isolators_conform_to_protocol_and_selector(tmp_path: Path) -> None:
    staging = tmp_path / "staging"
    git_repo = tmp_path / "git_proj"
    non_git = tmp_path / "plain_proj"
    _init_git_repo(git_repo)
    non_git.mkdir()

    git_iso = select_workspace_isolator(git_repo, staging_root=staging)
    staged_iso = select_workspace_isolator(non_git, staging_root=staging)

    assert isinstance(git_iso, GitWorktreeIsolator)
    assert isinstance(git_iso, WorkspaceIsolator)
    assert git_iso.kind == "git_worktree"

    assert isinstance(staged_iso, StagedWorkspaceIsolator)
    assert isinstance(staged_iso, WorkspaceIsolator)
    assert staged_iso.kind == "staged_cow"


def test_git_worktree_diff_strip_write_back_and_cleanup(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    staging = tmp_path / "staging"
    _init_git_repo(repo)
    iso = GitWorktreeIsolator(staging_root=staging)

    ws = iso.prepare(repo, "run-git-01")
    work = Path(ws.working_dir)
    assert work.is_dir()
    assert not str(work).startswith(str(repo))
    assert str(repo.resolve() / ".git") in ws.metadata["sandbox_readonly_paths"]
    assert str((work / ".git").resolve()) in ws.metadata["sandbox_readonly_paths"]

    # Modify, add, delete, and inject ephemeral skill that must be stripped.
    (work / "app.py").write_text("print('v2')\n", encoding="utf-8")
    (work / "new_mod.py").write_text("VALUE = 42\n", encoding="utf-8")
    (work / "obsolete.txt").unlink()
    skill_dir = work / ".agents" / "skills" / "demo"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text("# Ephemeral Skill\n", encoding="utf-8")

    diff = iso.diff_summary(ws)
    assert "new_mod.py" in diff.added
    assert ".agents/skills/demo/SKILL.md" in diff.added
    assert diff.modified == ("app.py",)
    assert diff.deleted == ("obsolete.txt",)

    result = iso.write_back(ws, strip_paths=[".agents/skills"])
    assert result.applied is True
    assert result.conflict_files == ()
    assert result.backup_ref is not None

    assert (repo / "app.py").read_text(encoding="utf-8") == "print('v2')\n"
    assert (repo / "new_mod.py").read_text(encoding="utf-8") == "VALUE = 42\n"
    assert not (repo / "obsolete.txt").exists()
    assert not (repo / ".agents").exists()

    iso.cleanup(ws)
    assert not work.exists()


def test_git_worktree_aborts_on_concurrent_file_and_head_change(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    staging = tmp_path / "staging"
    _init_git_repo(repo)
    iso = GitWorktreeIsolator(staging_root=staging)

    ws = iso.prepare(repo, "run-git-conflict")
    work = Path(ws.working_dir)
    (work / "app.py").write_text("print('isolated')\n", encoding="utf-8")

    # Concurrent edit + commit on main repo.
    (repo / "README.md").write_text("# Concurrent Update\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "README.md"], check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-m", "concurrent"],
        check=True,
        capture_output=True,
    )
    hash_after_concurrent = hash_directory_tree(repo)

    result = iso.write_back(ws, strip_paths=[])
    assert result.applied is False
    assert "README.md" in result.conflict_files
    assert ".git/HEAD" in result.conflict_files
    assert (repo / "app.py").read_text(encoding="utf-8") == "print('v1')\n"
    assert hash_directory_tree(repo) == hash_after_concurrent

    iso.cleanup(ws)


def test_git_worktree_discard_on_failure_keeps_source_hash_zero_change(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    staging = tmp_path / "staging"
    _init_git_repo(repo)
    before_hash = hash_directory_tree(repo)

    iso = GitWorktreeIsolator(staging_root=staging)
    ws = iso.prepare(repo, "run-git-abort")
    work = Path(ws.working_dir)
    (work / "app.py").write_text("BROKEN\n", encoding="utf-8")
    (work / "junk.tmp").write_text("junk\n", encoding="utf-8")

    iso.cleanup(ws)
    assert not work.exists()
    assert hash_directory_tree(repo) == before_hash


def test_staged_workspace_cow_diff_strip_write_back_and_cleanup(tmp_path: Path) -> None:
    source = tmp_path / "docs_project"
    staging = tmp_path / "staging"
    source.mkdir()
    (source / "notes.md").write_text("hello\n", encoding="utf-8")
    (source / "old.txt").write_text("bye\n", encoding="utf-8")
    (source / "sub").mkdir()
    (source / "sub" / "data.json").write_text('{"a": 1}\n', encoding="utf-8")

    iso = StagedWorkspaceIsolator(staging_root=staging)
    ws = iso.prepare(source, "run-staged-01")
    assert ws.metadata["copy_strategy"] in {"cow_reflink", "copytree"}

    work = Path(ws.working_dir)
    (work / "notes.md").write_text("hello updated\n", encoding="utf-8")
    (work / "old.txt").unlink()
    (work / "report.txt").write_text("final\n", encoding="utf-8")
    injected = work / ".agents" / "skills" / "writer"
    injected.mkdir(parents=True)
    (injected / "SKILL.md").write_text("injected\n", encoding="utf-8")

    # Source must still be completely untouched prior to write_back.
    assert (source / "notes.md").read_text(encoding="utf-8") == "hello\n"
    assert (source / "old.txt").exists()

    diff = iso.diff_summary(ws)
    assert "report.txt" in diff.added
    assert ".agents/skills/writer/SKILL.md" in diff.added
    assert diff.modified == ("notes.md",)
    assert diff.deleted == ("old.txt",)

    res = iso.write_back(ws, strip_paths=[".agents/skills"])
    assert res.applied is True
    assert res.conflict_files == ()
    assert res.backup_ref is not None

    assert (source / "notes.md").read_text(encoding="utf-8") == "hello updated\n"
    assert (source / "report.txt").read_text(encoding="utf-8") == "final\n"
    assert not (source / "old.txt").exists()
    assert not (source / ".agents").exists()

    iso.cleanup(ws)
    assert not work.exists()


def test_staged_workspace_detects_concurrent_conflict_and_aborts(tmp_path: Path) -> None:
    source = tmp_path / "plain"
    staging = tmp_path / "staging"
    source.mkdir()
    (source / "a.txt").write_text("v1\n", encoding="utf-8")
    (source / "b.txt").write_text("b1\n", encoding="utf-8")

    iso = StagedWorkspaceIsolator(staging_root=staging)
    ws = iso.prepare(source, "run-staged-conflict")
    work = Path(ws.working_dir)
    (work / "a.txt").write_text("from-worker\n", encoding="utf-8")

    # Concurrent human edit in source_dir.
    (source / "b.txt").write_text("human-edited\n", encoding="utf-8")
    source_hash_after_human = hash_directory_tree(source)

    res = iso.write_back(ws, strip_paths=[])
    assert res.applied is False
    assert res.conflict_files == ("b.txt",)
    assert (source / "a.txt").read_text(encoding="utf-8") == "v1\n"
    assert hash_directory_tree(source) == source_hash_after_human

    iso.cleanup(ws)


def test_staged_workspace_discard_on_failure_zero_hash_change(tmp_path: Path) -> None:
    source = tmp_path / "plain_abort"
    staging = tmp_path / "staging"
    source.mkdir()
    (source / "keep.txt").write_text("immutable\n", encoding="utf-8")
    before = hash_directory_tree(source)

    iso = StagedWorkspaceIsolator(staging_root=staging)
    ws = iso.prepare(source, "run-staged-abort")
    work = Path(ws.working_dir)
    (work / "keep.txt").write_text("corrupted\n", encoding="utf-8")
    (work / "extra.txt").write_text("extra\n", encoding="utf-8")

    iso.cleanup(ws)
    assert not work.exists()
    assert hash_directory_tree(source) == before


def test_staged_workspace_rejects_symlink_escape_and_invalid_run_id(tmp_path: Path) -> None:
    source = tmp_path / "plain_sym"
    staging = tmp_path / "staging"
    outside = tmp_path / "outside_secret.txt"
    outside.write_text("secret\n", encoding="utf-8")
    source.mkdir()
    (source / "ok.txt").write_text("ok\n", encoding="utf-8")

    iso = StagedWorkspaceIsolator(staging_root=staging)
    with pytest.raises(ValueError, match="Invalid run_id"):
        iso.prepare(source, "../escape")

    ws = iso.prepare(source, "run-sym-check")
    work = Path(ws.working_dir)
    os.symlink(str(outside), work / "evil_link")

    with pytest.raises(ValueError, match="Path escape detected"):
        iso.write_back(ws, strip_paths=[])
    assert not (source / "evil_link").exists()
    iso.cleanup(ws)
