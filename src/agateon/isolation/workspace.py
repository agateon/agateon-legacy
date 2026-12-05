"""Workspace isolators for Agateon v1.0.0 (Git Worktree & Staged CoW).

Implements `WorkspaceIsolator` Protocol from `agateon.plugins.protocols`:
- `GitWorktreeIsolator`: creates a detached git worktree outside `source_dir`,
  exposes `source_dir`, main common `.git`, and worktree `.git` as read-only
  sandbox paths so sandboxed workers cannot tamper with shared `.git` metadata,
  and performs controlled out-of-sandbox diff + conflict-checked write-back.
- `StagedWorkspaceIsolator`: copies non-Git `source_dir` into an isolated
  staging directory preferring CoW (`cp -a --reflink=auto`) with safe copy
  fallback, verifies baseline SHA-256 hashes before write-back, aborts on any
  concurrent modification, and supports safe discard on failure.

Strict hexagonal boundary:
- Only imports from standard library and `agateon.domain` / `agateon.plugins` /
  `agateon.isolation.probe`.
- Never imports `agateon.storage`, `agateon.adapters`, or `agateon.control`.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from agateon.domain.models import (
    IsolatedWorkspace,
    SandboxPolicy,
    WorkspaceDiff,
    WriteBackResult,
)
from agateon.isolation.probe import hash_directory_tree
from agateon.plugins.protocols import WorkspaceIsolator

_SYMLINK_PREFIX = "symlink:"


def _default_staging_root() -> Path:
    agateon_home = os.environ.get("AGATEON_HOME")
    if agateon_home:
        return Path(agateon_home).expanduser().resolve() / "cache" / "sandboxes"
    return Path.home().resolve() / ".cache" / "agateon" / "sandboxes"


def _validate_run_id(run_id: str) -> str:
    cleaned = run_id.strip()
    if not cleaned or "/" in cleaned or "\\" in cleaned or ".." in cleaned:
        raise ValueError(f"Invalid run_id: {run_id!r}")
    return cleaned


def _ensure_within_root(target: Path, root: Path) -> Path:
    """Enforce realpath containment: target must resolve inside root."""
    root_resolved = root.resolve()
    target_resolved = target.resolve()
    try:
        target_resolved.relative_to(root_resolved)
    except ValueError as exc:
        raise ValueError(f"Path escape detected: {target} is outside {root_resolved}") from exc
    return target_resolved


def _normalize_strip_paths(strip_paths: list[str]) -> tuple[str, ...]:
    normalized: list[str] = []
    for raw in strip_paths:
        rel = Path(raw).as_posix().strip("/")
        if rel and rel != ".":
            normalized.append(rel)
    return tuple(sorted(set(normalized)))


def _is_stripped(rel_posix: str, normalized_strips: tuple[str, ...]) -> bool:
    for prefix in normalized_strips:
        if rel_posix == prefix or rel_posix.startswith(f"{prefix}/"):
            return True
    return False


def _snapshot_files(root: Path, *, ignore_git: bool = False) -> dict[str, str]:
    """Build deterministic map of relative POSIX file/symlink path -> SHA-256 digest."""
    root_resolved = root.resolve()
    snapshot: dict[str, str] = {}
    for current, dirnames, filenames in os.walk(root_resolved, followlinks=False):
        if ignore_git and ".git" in dirnames:
            dirnames.remove(".git")
        dirnames.sort()
        filenames.sort()
        current_path = Path(current)
        for name in filenames:
            if ignore_git and name == ".git" and current_path == root_resolved:
                continue
            entry = current_path / name
            rel = entry.relative_to(root_resolved).as_posix()
            if entry.is_symlink():
                target = os.readlink(entry)
                digest = hashlib.sha256(f"{_SYMLINK_PREFIX}{target}".encode()).hexdigest()
                snapshot[rel] = f"{_SYMLINK_PREFIX}{digest}"
            else:
                digest = hashlib.sha256(entry.read_bytes()).hexdigest()
                snapshot[rel] = digest
        # Also track symlinks that point to directories (os.walk places them in dirnames).
        for dname in list(dirnames):
            dentry = current_path / dname
            if dentry.is_symlink():
                rel = dentry.relative_to(root_resolved).as_posix()
                target = os.readlink(dentry)
                digest = hashlib.sha256(f"{_SYMLINK_PREFIX}{target}".encode()).hexdigest()
                snapshot[rel] = f"{_SYMLINK_PREFIX}{digest}"
                dirnames.remove(dname)
    return snapshot


def _compute_diff(
    baseline: dict[str, str],
    current: dict[str, str],
    *,
    strip_paths: tuple[str, ...] = (),
) -> WorkspaceDiff:
    added: list[str] = []
    modified: list[str] = []
    deleted: list[str] = []

    all_keys = sorted(set(baseline) | set(current))
    for rel in all_keys:
        if strip_paths and _is_stripped(rel, strip_paths):
            continue
        in_base = rel in baseline
        in_curr = rel in current
        if not in_base and in_curr:
            added.append(rel)
        elif in_base and not in_curr:
            deleted.append(rel)
        elif baseline[rel] != current[rel]:
            modified.append(rel)

    return WorkspaceDiff(
        added=tuple(added),
        modified=tuple(modified),
        deleted=tuple(deleted),
    )


def _detect_source_conflicts(
    source_dir: Path,
    baseline: dict[str, str],
    *,
    ignore_git: bool = False,
) -> list[str]:
    """Return sorted list of files in source_dir that diverged from baseline."""
    current_source = _snapshot_files(source_dir, ignore_git=ignore_git)
    diff = _compute_diff(baseline, current_source)
    return sorted(set(diff.added) | set(diff.modified) | set(diff.deleted))


def _atomic_copy_entry(src: Path, dst: Path, *, source_root: Path, working_root: Path) -> None:
    """Copy a single file or symlink from working_root to source_root with path-lock checks."""
    # Ensure destination parent is strictly inside source_root (and not a symlink escape).
    dst_parent = dst.parent
    dst_parent.mkdir(parents=True, exist_ok=True)
    _ensure_within_root(dst_parent, source_root)

    if src.is_symlink():
        link_target = os.readlink(src)
        # Reject symlinks that resolve outside working_root.
        resolved_link = (src.parent / link_target).resolve()
        _ensure_within_root(resolved_link, working_root)
        if dst.exists() or dst.is_symlink():
            dst.unlink()
        os.symlink(link_target, dst)
        return

    _ensure_within_root(src, working_root)
    fd, tmp_name = tempfile.mkstemp(prefix=".agateon-wb-", dir=str(dst_parent))
    tmp_path = Path(tmp_name)
    try:
        os.close(fd)
        shutil.copy2(src, tmp_path)
        os.replace(tmp_path, dst)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def _prune_empty_parents(path: Path, stop_root: Path) -> None:
    stop_resolved = stop_root.resolve()
    current = path.parent
    while current.resolve() != stop_resolved:
        try:
            current.rmdir()
        except OSError:
            break
        current = current.parent


def _apply_controlled_write_back(
    *,
    source_dir: Path,
    working_dir: Path,
    diff: WorkspaceDiff,
    backup_dir: Path,
) -> None:
    """Apply diff from working_dir to source_dir with backup & rollback on I/O failure."""
    source_resolved = source_dir.resolve()
    working_resolved = working_dir.resolve()
    backup_dir.mkdir(parents=True, exist_ok=True)

    # Back up any modified or deleted files first for deterministic rollback.
    for rel in (*diff.modified, *diff.deleted):
        orig = source_resolved / rel
        if orig.exists() or orig.is_symlink():
            bkp = backup_dir / rel
            bkp.parent.mkdir(parents=True, exist_ok=True)
            if orig.is_symlink():
                os.symlink(os.readlink(orig), bkp)
            else:
                shutil.copy2(orig, bkp)

    try:
        for rel in (*diff.added, *diff.modified):
            src = working_resolved / rel
            dst = source_resolved / rel
            _atomic_copy_entry(
                src,
                dst,
                source_root=source_resolved,
                working_root=working_resolved,
            )

        for rel in diff.deleted:
            dst = source_resolved / rel
            _ensure_within_root(dst.parent, source_resolved)
            if dst.exists() or dst.is_symlink():
                dst.unlink()
                _prune_empty_parents(dst, source_resolved)
    except Exception:
        # Roll back partial changes using backup_dir and remove newly added files.
        for rel in diff.added:
            added_dst = source_resolved / rel
            if added_dst.exists() or added_dst.is_symlink():
                added_dst.unlink(missing_ok=True)
                _prune_empty_parents(added_dst, source_resolved)
        for rel in (*diff.modified, *diff.deleted):
            bkp = backup_dir / rel
            dst = source_resolved / rel
            if bkp.exists() or bkp.is_symlink():
                dst.parent.mkdir(parents=True, exist_ok=True)
                if bkp.is_symlink():
                    if dst.exists() or dst.is_symlink():
                        dst.unlink()
                    os.symlink(os.readlink(bkp), dst)
                else:
                    shutil.copy2(bkp, dst)
        raise


def _run_git(repo_dir: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo_dir), *args],
        capture_output=True,
        text=True,
        check=False,
    )


class GitWorktreeIsolator:
    """Git worktree workspace isolator with shared `.git` metadata protection."""

    kind: str = "git_worktree"

    def __init__(self, staging_root: Path | None = None) -> None:
        self._staging_root = (
            staging_root.resolve() if staging_root is not None else _default_staging_root()
        )

    def prepare(self, source_dir: Path, run_id: str) -> IsolatedWorkspace:
        clean_run_id = _validate_run_id(run_id)
        source_resolved = source_dir.resolve()
        if not source_resolved.is_dir():
            raise FileNotFoundError(f"source_dir does not exist: {source_resolved}")

        top_proc = _run_git(source_resolved, ["rev-parse", "--show-toplevel"])
        if top_proc.returncode != 0:
            raise ValueError(f"source_dir is not a Git repository: {source_resolved}")
        repo_top = Path(top_proc.stdout.strip()).resolve()
        if repo_top != source_resolved:
            raise ValueError(
                f"GitWorktreeIsolator requires repository root, got {source_resolved} "
                f"(repo root is {repo_top})"
            )

        head_proc = _run_git(source_resolved, ["rev-parse", "HEAD"])
        if head_proc.returncode != 0:
            raise ValueError(f"Git repository has no valid HEAD commit: {head_proc.stderr.strip()}")
        base_head = head_proc.stdout.strip()

        common_proc = _run_git(source_resolved, ["rev-parse", "--git-common-dir"])
        if common_proc.returncode != 0:
            raise ValueError(f"Failed to resolve git common dir: {common_proc.stderr.strip()}")
        raw_common = Path(common_proc.stdout.strip())
        main_git_dir = (
            raw_common.resolve()
            if raw_common.is_absolute()
            else (source_resolved / raw_common).resolve()
        )

        run_root = self._staging_root / f"worktree-{clean_run_id}"
        working_dir = run_root / "repo"
        if working_dir.exists():
            raise FileExistsError(f"Isolated worktree already exists: {working_dir}")
        run_root.mkdir(parents=True, exist_ok=True)

        add_proc = _run_git(
            source_resolved,
            ["worktree", "add", "--detach", str(working_dir), base_head],
        )
        if add_proc.returncode != 0:
            shutil.rmtree(run_root, ignore_errors=True)
            raise RuntimeError(f"git worktree add failed: {add_proc.stderr.strip()}")

        source_baseline_hashes = _snapshot_files(source_resolved, ignore_git=True)
        baseline_hashes = _snapshot_files(working_dir, ignore_git=True)
        worktree_git_file = (working_dir / ".git").resolve()

        # Track source_dir baseline separately from the clean HEAD worktree baseline so
        # uncommitted/untracked user files in source_dir are never treated as worker deletions.
        metadata: dict[str, Any] = {
            "run_root": str(run_root),
            "base_head": base_head,
            "main_git_dir": str(main_git_dir),
            "worktree_git_file": str(worktree_git_file),
            "source_tree_hash": hash_directory_tree(source_resolved),
            "source_baseline_hashes": source_baseline_hashes,
            "sandbox_readonly_paths": (
                str(source_resolved),
                str(main_git_dir),
                str(worktree_git_file),
            ),
        }
        return IsolatedWorkspace(
            kind=self.kind,
            run_id=clean_run_id,
            source_dir=str(source_resolved),
            working_dir=str(working_dir.resolve()),
            baseline_hashes=baseline_hashes,
            metadata=metadata,
        )

    def build_sandbox_policy(
        self,
        ws: IsolatedWorkspace,
        *,
        allow_network: bool = False,
        minimal_env: dict[str, str] | None = None,
        minimal_credential_mounts: tuple[str, ...] = (),
        hide_host_home: bool = True,
    ) -> SandboxPolicy:
        """Build an OS SandboxPolicy protecting source_dir and all shared `.git` metadata."""
        ro_paths = tuple(ws.metadata.get("sandbox_readonly_paths", (ws.source_dir,)))
        return SandboxPolicy(
            writable_dir=ws.working_dir,
            allow_network=allow_network,
            readonly_paths=ro_paths,
            minimal_env=dict(minimal_env or {}),
            minimal_credential_mounts=minimal_credential_mounts,
            hide_host_home=hide_host_home,
        )

    def diff_summary(self, ws: IsolatedWorkspace) -> WorkspaceDiff:
        working_dir = Path(ws.working_dir)
        current_files = _snapshot_files(working_dir, ignore_git=True)
        return _compute_diff(ws.baseline_hashes, current_files)

    def write_back(self, ws: IsolatedWorkspace, strip_paths: list[str]) -> WriteBackResult:
        source_dir = Path(ws.source_dir).resolve()
        working_dir = Path(ws.working_dir).resolve()
        normalized_strips = _normalize_strip_paths(strip_paths)

        # Verify main repo HEAD and source_dir have not moved concurrently since prepare().
        head_proc = _run_git(source_dir, ["rev-parse", "HEAD"])
        current_head = head_proc.stdout.strip() if head_proc.returncode == 0 else ""
        base_head = str(ws.metadata.get("base_head", ""))
        source_baseline = ws.metadata.get("source_baseline_hashes", ws.baseline_hashes)
        conflicts = _detect_source_conflicts(source_dir, source_baseline, ignore_git=True)
        if base_head and current_head != base_head:
            conflicts = sorted(set(conflicts) | {".git/HEAD"})

        current_working = _snapshot_files(working_dir, ignore_git=True)
        diff = _compute_diff(
            ws.baseline_hashes,
            current_working,
            strip_paths=normalized_strips,
        )
        # Protect uncommitted/untracked local edits in source_dir on paths touched by worker.
        for rel in (*diff.added, *diff.modified, *diff.deleted):
            if source_baseline.get(rel) != ws.baseline_hashes.get(rel):
                conflicts = sorted(set(conflicts) | {rel})

        if conflicts:
            return WriteBackResult(
                applied=False,
                conflict_files=tuple(conflicts),
                backup_ref=None,
                message=(
                    f"Concurrent or uncommitted modification conflict in source_dir "
                    f"({len(conflicts)} conflict(s)); write-back aborted."
                ),
            )
        run_root = Path(ws.metadata.get("run_root", working_dir.parent))
        backup_dir = run_root / "backup"
        _apply_controlled_write_back(
            source_dir=source_dir,
            working_dir=working_dir,
            diff=diff,
            backup_dir=backup_dir,
        )
        return WriteBackResult(
            applied=True,
            conflict_files=(),
            backup_ref=str(backup_dir),
            message=(
                f"Applied {len(diff.added)} added, {len(diff.modified)} modified, "
                f"{len(diff.deleted)} deleted file(s) from git worktree."
            ),
        )

    def cleanup(self, ws: IsolatedWorkspace) -> None:
        source_dir = Path(ws.source_dir)
        working_dir = Path(ws.working_dir)
        run_root = Path(ws.metadata.get("run_root", working_dir.parent))

        if source_dir.exists() and working_dir.exists():
            _run_git(source_dir, ["worktree", "remove", "--force", str(working_dir)])
        if run_root.exists():
            shutil.rmtree(run_root, ignore_errors=True)
        if source_dir.exists():
            _run_git(source_dir, ["worktree", "prune"])


class StagedWorkspaceIsolator:
    """Non-Git staged workspace isolator with CoW preference and conflict detection."""

    kind: str = "staged_cow"

    def __init__(self, staging_root: Path | None = None) -> None:
        self._staging_root = (
            staging_root.resolve() if staging_root is not None else _default_staging_root()
        )

    def _copy_to_stage(self, source_dir: Path, working_dir: Path) -> str:
        """Copy source_dir into working_dir preferring CoW (`cp -a --reflink=auto`)."""
        working_dir.mkdir(parents=True, exist_ok=True)
        cp_bin = shutil.which("cp")
        if cp_bin:
            proc = subprocess.run(
                [cp_bin, "-a", "--reflink=auto", f"{source_dir}/.", str(working_dir)],
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode == 0:
                return "cow_reflink"
            # Clean up partial copy before fallback.
            shutil.rmtree(working_dir, ignore_errors=True)
            working_dir.mkdir(parents=True, exist_ok=True)

        shutil.copytree(source_dir, working_dir, symlinks=True, dirs_exist_ok=True)
        return "copytree"

    def prepare(self, source_dir: Path, run_id: str) -> IsolatedWorkspace:
        clean_run_id = _validate_run_id(run_id)
        source_resolved = source_dir.resolve()
        if not source_resolved.is_dir():
            raise FileNotFoundError(f"source_dir does not exist: {source_resolved}")

        run_root = self._staging_root / f"staged-{clean_run_id}"
        working_dir = run_root / "work"
        if working_dir.exists():
            raise FileExistsError(f"Isolated staged workspace already exists: {working_dir}")
        run_root.mkdir(parents=True, exist_ok=True)

        baseline_hashes = _snapshot_files(source_resolved, ignore_git=False)
        source_tree_hash = hash_directory_tree(source_resolved)
        copy_strategy = self._copy_to_stage(source_resolved, working_dir)

        metadata: dict[str, Any] = {
            "run_root": str(run_root),
            "copy_strategy": copy_strategy,
            "source_tree_hash": source_tree_hash,
            "sandbox_readonly_paths": (str(source_resolved),),
        }
        return IsolatedWorkspace(
            kind=self.kind,
            run_id=clean_run_id,
            source_dir=str(source_resolved),
            working_dir=str(working_dir.resolve()),
            baseline_hashes=baseline_hashes,
            metadata=metadata,
        )

    def build_sandbox_policy(
        self,
        ws: IsolatedWorkspace,
        *,
        allow_network: bool = False,
        minimal_env: dict[str, str] | None = None,
        minimal_credential_mounts: tuple[str, ...] = (),
        hide_host_home: bool = True,
    ) -> SandboxPolicy:
        """Build an OS SandboxPolicy protecting source_dir as read-only."""
        ro_paths = tuple(ws.metadata.get("sandbox_readonly_paths", (ws.source_dir,)))
        return SandboxPolicy(
            writable_dir=ws.working_dir,
            allow_network=allow_network,
            readonly_paths=ro_paths,
            minimal_env=dict(minimal_env or {}),
            minimal_credential_mounts=minimal_credential_mounts,
            hide_host_home=hide_host_home,
        )

    def diff_summary(self, ws: IsolatedWorkspace) -> WorkspaceDiff:
        working_dir = Path(ws.working_dir)
        current_files = _snapshot_files(working_dir, ignore_git=False)
        return _compute_diff(ws.baseline_hashes, current_files)

    def write_back(self, ws: IsolatedWorkspace, strip_paths: list[str]) -> WriteBackResult:
        source_dir = Path(ws.source_dir).resolve()
        working_dir = Path(ws.working_dir).resolve()
        normalized_strips = _normalize_strip_paths(strip_paths)

        conflicts = _detect_source_conflicts(source_dir, ws.baseline_hashes, ignore_git=False)
        if conflicts:
            return WriteBackResult(
                applied=False,
                conflict_files=tuple(conflicts),
                backup_ref=None,
                message=(
                    f"Concurrent modification detected in source_dir ({len(conflicts)} conflict(s)); "
                    "write-back aborted."
                ),
            )

        current_working = _snapshot_files(working_dir, ignore_git=False)
        diff = _compute_diff(
            ws.baseline_hashes,
            current_working,
            strip_paths=normalized_strips,
        )
        run_root = Path(ws.metadata.get("run_root", working_dir.parent))
        backup_dir = run_root / "backup"
        _apply_controlled_write_back(
            source_dir=source_dir,
            working_dir=working_dir,
            diff=diff,
            backup_dir=backup_dir,
        )
        return WriteBackResult(
            applied=True,
            conflict_files=(),
            backup_ref=str(backup_dir),
            message=(
                f"Applied {len(diff.added)} added, {len(diff.modified)} modified, "
                f"{len(diff.deleted)} deleted file(s) from staged workspace."
            ),
        )

    def cleanup(self, ws: IsolatedWorkspace) -> None:
        working_dir = Path(ws.working_dir)
        run_root = Path(ws.metadata.get("run_root", working_dir.parent))
        if run_root.exists():
            shutil.rmtree(run_root, ignore_errors=True)


def select_workspace_isolator(
    source_dir: Path,
    *,
    staging_root: Path | None = None,
) -> WorkspaceIsolator:
    """Select GitWorktreeIsolator for Git repository roots, otherwise StagedWorkspaceIsolator."""
    resolved = source_dir.resolve()
    proc = _run_git(resolved, ["rev-parse", "--show-toplevel"])
    if proc.returncode == 0 and Path(proc.stdout.strip()).resolve() == resolved:
        return GitWorktreeIsolator(staging_root=staging_root)
    return StagedWorkspaceIsolator(staging_root=staging_root)
