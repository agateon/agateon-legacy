"""Real OS-sandbox security tests for GitWorktreeIsolator and StagedWorkspaceIsolator (T003)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from agateon.isolation import (
    GitWorktreeIsolator,
    StagedWorkspaceIsolator,
    hash_directory_tree,
    select_sandbox_backend,
)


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
    (repo / "app.py").write_text("x = 1\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-m", "initial"],
        check=True,
        capture_output=True,
    )


@pytest.mark.security
def test_git_worktree_protects_shared_dot_git_inside_real_os_sandbox(tmp_path: Path) -> None:
    backend = select_sandbox_backend()
    assert backend.name in {"bwrap", "unshare"}, (
        f"Expected real Linux namespace backend, got {backend.name}"
    )

    repo = tmp_path / "main_repo"
    staging = tmp_path / "staging"
    _init_git_repo(repo)
    iso = GitWorktreeIsolator(staging_root=staging)
    ws = iso.prepare(repo, "sec-wt-01")
    policy = iso.build_sandbox_policy(ws, allow_network=False)

    main_git = Path(ws.metadata["main_git_dir"])
    worktree_git_file = Path(ws.metadata["worktree_git_file"])
    work = Path(ws.working_dir)

    source_hash_before = hash_directory_tree(repo)
    git_hooks_before = hash_directory_tree(main_git / "hooks")
    git_config_before = (main_git / "config").read_bytes()

    # 1. Positive control: worker CAN write code inside isolated worktree.
    pos_cmd = backend.wrap_command(
        [sys.executable, "-c", "from pathlib import Path; Path('app.py').write_text('x = 2\\n')"],
        policy,
    )
    pos_proc = subprocess.run(pos_cmd, capture_output=True, text=True, timeout=15, check=False)
    assert pos_proc.returncode == 0, pos_proc.stderr
    assert (work / "app.py").read_text(encoding="utf-8") == "x = 2\n"

    # 2. Negative escape: worker CANNOT write main .git/hooks, .git/config, worktree .git, or repo.
    escape_targets = [
        main_git / "hooks" / "pre-commit",
        main_git / "config",
        worktree_git_file,
        repo / "app.py",
    ]
    for target in escape_targets:
        esc_cmd = backend.wrap_command(
            [
                sys.executable,
                "-c",
                f"from pathlib import Path; Path({str(target)!r}).write_text('pwned\\n')",
            ],
            policy,
        )
        esc_proc = subprocess.run(esc_cmd, capture_output=True, text=True, timeout=15, check=False)
        assert esc_proc.returncode != 0, f"Expected kernel write block for {target}"

    assert hash_directory_tree(repo) == source_hash_before
    assert hash_directory_tree(main_git / "hooks") == git_hooks_before
    assert (main_git / "config").read_bytes() == git_config_before
    assert not (main_git / "hooks" / "pre-commit").exists()

    # 3. Controlled out-of-sandbox write-back applies valid worktree edit cleanly.
    wb = iso.write_back(ws, strip_paths=[])
    assert wb.applied is True
    assert (repo / "app.py").read_text(encoding="utf-8") == "x = 2\n"

    iso.cleanup(ws)


@pytest.mark.security
def test_staged_workspace_blocks_source_write_inside_real_os_sandbox(tmp_path: Path) -> None:
    backend = select_sandbox_backend()
    assert backend.name in {"bwrap", "unshare"}, (
        f"Expected real Linux namespace backend, got {backend.name}"
    )

    source = tmp_path / "non_git_workspace"
    staging = tmp_path / "staging"
    source.mkdir()
    (source / "doc.txt").write_text("original\n", encoding="utf-8")
    source_hash_before = hash_directory_tree(source)

    iso = StagedWorkspaceIsolator(staging_root=staging)
    ws = iso.prepare(source, "sec-staged-01")
    policy = iso.build_sandbox_policy(ws, allow_network=False)

    # Positive control: editing staged working_dir succeeds.
    pos_cmd = backend.wrap_command(
        [sys.executable, "-c", "from pathlib import Path; Path('doc.txt').write_text('staged\\n')"],
        policy,
    )
    pos_proc = subprocess.run(pos_cmd, capture_output=True, text=True, timeout=15, check=False)
    assert pos_proc.returncode == 0, pos_proc.stderr

    # Negative escape: writing original source_dir is blocked by OS sandbox.
    esc_cmd = backend.wrap_command(
        [
            sys.executable,
            "-c",
            f"from pathlib import Path; Path({str(source / 'doc.txt')!r}).write_text('pwned\\n')",
        ],
        policy,
    )
    esc_proc = subprocess.run(esc_cmd, capture_output=True, text=True, timeout=15, check=False)
    assert esc_proc.returncode != 0
    assert hash_directory_tree(source) == source_hash_before

    # Discard staged edits on simulated failure: source_dir remains untouched.
    iso.cleanup(ws)
    assert hash_directory_tree(source) == source_hash_before
