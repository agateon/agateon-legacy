"""Agateon v0.9.0 Git Worktree Isolation, Changeset Scope Audit & Controlled Import (BDD-8, BDD-9).

Explicit security boundary:
  Git Worktree provides workspace-level file isolation between Worker execution and the main
  working tree. It is NOT an OS-level security sandbox (it cannot prevent a malicious process
  from reading/writing outside the repository or accessing the network).
"""

from __future__ import annotations

import os
import posixpath
import shutil
import subprocess
from dataclasses import asdict, dataclass, field

from agate.core.models import ScopeSpec


class WorktreeError(RuntimeError):
    """Raised when git worktree creation, inspection, or cleanup fails."""


class WorkspaceConflictError(RuntimeError):
    """Raised when importing a Worker changeset would clobber dirty files in the main worktree."""


@dataclass
class ChangesetAudit:
    base_commit_sha: str
    added: list[str] = field(default_factory=list)
    modified: list[str] = field(default_factory=list)
    deleted: list[str] = field(default_factory=list)
    renamed: list[tuple[str, str]] = field(default_factory=list)  # (old_path, new_path)
    untracked: list[str] = field(default_factory=list)
    symlinks: list[dict[str, object]] = field(default_factory=list)
    ignored_written: list[str] = field(default_factory=list)
    scope_violations: list[str] = field(default_factory=list)
    scope_ok: bool = True

    def all_touched_paths(self) -> list[str]:
        paths: set[str] = set()
        paths.update(self.added)
        paths.update(self.modified)
        paths.update(self.deleted)
        paths.update(self.untracked)
        for old_p, new_p in self.renamed:
            paths.add(old_p)
            paths.add(new_p)
        return sorted(paths)

    def present_output_paths(self) -> set[str]:
        """Return normalized paths that were added, modified, untracked, or renamed-to relative to base_commit_sha."""
        present: set[str] = set()
        present.update(self.added)
        present.update(self.modified)
        present.update(self.untracked)
        for _old_p, new_p in self.renamed:
            present.add(new_p)
        return present

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def normalize_rel_path(path: str) -> str:
    """Normalize a relative repository path to canonical POSIX form and block traversal."""
    raw = path.replace("\\", "/").strip()
    while raw.startswith("./"):
        raw = raw[2:]
    raw = raw.rstrip("/")
    norm = posixpath.normpath(raw) if raw else ""
    if norm in ("", "."):
        return ""
    if norm.startswith("/") or norm == ".." or norm.startswith("../"):
        raise ValueError(f"非法越界路径（路径穿越或绝对路径）: {path!r}")
    return norm


def _path_matches_rule(rel_path: str, rule: str) -> bool:
    """Case-insensitive prefix/exact path match to prevent Windows case-bypass."""
    p_low = normalize_rel_path(rel_path).lower()
    r_clean = rule.replace("\\", "/").strip()
    is_dir_rule = r_clean.endswith("/")
    r_low = normalize_rel_path(r_clean).lower()
    if not r_low:
        return True
    if p_low == r_low:
        return True
    if is_dir_rule or p_low.startswith(r_low + "/"):
        return p_low.startswith(r_low + "/") or p_low == r_low
    return False


def _run_git(args: list[str], cwd: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        timeout=30,
    )


def _is_internal_runtime_log(rel_path: str) -> bool:
    """Ignore internal adapter stdout/stderr/state dotfiles written by SubprocessCliAdapter."""
    base = posixpath.basename(rel_path)
    if base.startswith(".agate-subproc-") and base.endswith(".json"):
        return True
    return base.startswith(".") and (base.endswith(".stdout.log") or base.endswith(".stderr.log"))


def _parse_porcelain_z(raw_bytes: bytes) -> list[tuple[str, str, str | None]]:
    """Parse `git status --porcelain=v1 -z` into [(xy, path, old_path_if_rename)]."""
    if not raw_bytes:
        return []
    tokens = raw_bytes.split(b"\x00")
    entries: list[tuple[str, str, str | None]] = []
    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        idx += 1
        if not tok:
            continue
        line = tok.decode("utf-8", errors="replace")
        if len(line) < 4:
            continue
        xy = line[:2]
        path1 = line[3:]
        if "R" in xy or "C" in xy:
            old_path = tokens[idx].decode("utf-8", errors="replace") if idx < len(tokens) else ""
            idx += 1
            entries.append((xy, path1, old_path))
        else:
            entries.append((xy, path1, None))
    return entries


def _parse_diff_name_status_z(raw_bytes: bytes) -> list[tuple[str, str, str | None]]:
    """Parse `git diff --name-status -z -M <base_sha>` into [(status_code, path, old_path_if_rename)].

    In `git diff --name-status -z` format:
      - Normal entry: `M\0path\0`
      - Rename/Copy:  `R100\0old_path\0new_path\0`
    """
    if not raw_bytes:
        return []
    tokens = raw_bytes.split(b"\x00")
    entries: list[tuple[str, str, str | None]] = []
    idx = 0
    while idx < len(tokens):
        status_tok = tokens[idx].decode("utf-8", errors="replace").strip()
        idx += 1
        if not status_tok:
            continue
        code = status_tok[0]
        if code in ("R", "C"):
            old_p = tokens[idx].decode("utf-8", errors="replace") if idx < len(tokens) else ""
            new_p = tokens[idx + 1].decode("utf-8", errors="replace") if (idx + 1) < len(tokens) else ""
            idx += 2
            entries.append((code, new_p, old_p))
        else:
            p = tokens[idx].decode("utf-8", errors="replace") if idx < len(tokens) else ""
            idx += 1
            entries.append((code, p, None))
    return entries


class WorktreeManager:
    """Manages isolated Git Worktrees, mechanical changeset scope audits, and safe imports."""

    def __init__(self, main_repo_dir: str, worktrees_root: str) -> None:
        self.main_repo_dir = os.path.abspath(main_repo_dir)
        self.worktrees_root = os.path.abspath(worktrees_root)
        os.makedirs(self.worktrees_root, exist_ok=True)

    def head_commit_sha(self) -> str:
        proc = _run_git(["rev-parse", "HEAD"], cwd=self.main_repo_dir)
        if proc.returncode != 0:
            raise WorktreeError(f"无法获取仓库 HEAD: {proc.stderr.decode('utf-8', errors='replace')}")
        return proc.stdout.decode("utf-8").strip()

    def create_worktree(self, dispatch_id: str, base_ref: str = "HEAD") -> tuple[str, str]:
        """Create a detached isolated Git Worktree for one Dispatch. Returns `(worktree_path, base_sha)`."""
        base_sha = self.head_commit_sha() if base_ref == "HEAD" else base_ref
        wt_path = os.path.join(self.worktrees_root, dispatch_id)
        if os.path.exists(wt_path):
            self.remove_worktree(wt_path)
        proc = _run_git(["worktree", "add", "--detach", wt_path, base_sha], cwd=self.main_repo_dir)
        if proc.returncode != 0:
            raise WorktreeError(
                f"创建隔离 Git Worktree 失败 ({wt_path}): {proc.stderr.decode('utf-8', errors='replace')}"
            )
        return wt_path, base_sha

    def remove_worktree(self, wt_path: str) -> None:
        _run_git(["worktree", "remove", "--force", wt_path], cwd=self.main_repo_dir)
        if os.path.exists(wt_path):
            shutil.rmtree(wt_path, ignore_errors=True)
        _run_git(["worktree", "prune"], cwd=self.main_repo_dir)

    def inspect_changeset(
        self,
        worktree_path: str,
        base_commit_sha: str,
        scope: ScopeSpec,
    ) -> ChangesetAudit:
        """Mechanically inspect all changes in an isolated worktree against base_commit_sha & ScopeSpec (BDD-9, P0-2)."""
        audit = ChangesetAudit(base_commit_sha=base_commit_sha)
        wt_real = os.path.realpath(worktree_path)

        # 1a. Compare against base_commit_sha via `git diff --name-status -z -M <base_commit_sha>`
        # so that even if a Worker runs `git commit` inside the detached worktree, all tracked
        # additions/modifications/deletions/renames since base_commit_sha are still captured!
        diff_proc = _run_git(
            ["diff", "--name-status", "-z", "-M", base_commit_sha],
            cwd=worktree_path,
        )
        if diff_proc.returncode != 0:
            raise WorktreeError(
                f"git diff base_commit_sha 失败 ({worktree_path}): {diff_proc.stderr.decode('utf-8', errors='replace')}"
            )

        seen_tracked: set[str] = set()
        for code, raw_p, old_p in _parse_diff_name_status_z(diff_proc.stdout):
            norm_p = normalize_rel_path(raw_p)
            if not norm_p or _is_internal_runtime_log(norm_p):
                continue
            seen_tracked.add(norm_p)
            if code == "R" and old_p:
                norm_old = normalize_rel_path(old_p)
                seen_tracked.add(norm_old)
                audit.renamed.append((norm_old, norm_p))
            elif code == "D":
                audit.deleted.append(norm_p)
            elif code == "A":
                audit.added.append(norm_p)
            else:
                audit.modified.append(norm_p)

        # 1b. Also inspect porcelain status for untracked (`??`), ignored (`!!`), or staged-against-HEAD items
        st_proc = _run_git(
            ["status", "--porcelain=v1", "-z", "-uall", "--ignored=matching"],
            cwd=worktree_path,
        )
        if st_proc.returncode != 0:
            raise WorktreeError(
                f"git status 失败 ({worktree_path}): {st_proc.stderr.decode('utf-8', errors='replace')}"
            )

        for xy, raw_p, old_p in _parse_porcelain_z(st_proc.stdout):
            norm_p = normalize_rel_path(raw_p)
            if not norm_p or _is_internal_runtime_log(norm_p):
                continue
            if xy == "!!":
                audit.ignored_written.append(norm_p)
                continue
            if xy == "??":
                if norm_p not in seen_tracked:
                    audit.untracked.append(norm_p)
                continue
            if norm_p in seen_tracked:
                continue
            if "R" in xy and old_p:
                norm_old = normalize_rel_path(old_p)
                audit.renamed.append((norm_old, norm_p))
            elif "D" in xy:
                audit.deleted.append(norm_p)
            elif "A" in xy:
                audit.added.append(norm_p)
            else:
                audit.modified.append(norm_p)

        # Detect unstaged pure rename (deleted tracked file + identical-content untracked file)
        if audit.deleted and audit.untracked:
            self._detect_unstaged_renames(worktree_path, base_commit_sha, audit)

        # 2. Inspect symlinks across all touched + ignored paths
        candidate_symlink_paths = set(audit.all_touched_paths()) | set(audit.ignored_written)
        for rel_p in sorted(candidate_symlink_paths):
            full_p = os.path.join(worktree_path, rel_p.replace("/", os.sep))
            if os.path.islink(full_p):
                target = os.readlink(full_p)
                resolved = os.path.realpath(full_p)
                escapes = os.path.isabs(target) or not (
                    resolved == wt_real or resolved.startswith(wt_real + os.sep)
                )
                audit.symlinks.append(
                    {
                        "path": rel_p,
                        "target": target,
                        "escapes_worktree": escapes,
                    }
                )
                if escapes:
                    audit.scope_violations.append(
                        f"symlink_escapes_worktree: {rel_p} -> {target}"
                    )

        # 3. Validate touched paths against ScopeSpec (case-insensitive normalized comparison)
        for rel_p in audit.all_touched_paths():
            if scope.excluded_paths and any(_path_matches_rule(rel_p, ex) for ex in scope.excluded_paths):
                audit.scope_violations.append(f"excluded_path_modified: {rel_p}")
                continue
            if scope.included_paths and not any(_path_matches_rule(rel_p, inc) for inc in scope.included_paths):
                audit.scope_violations.append(f"outside_included_scope: {rel_p}")

        audit.added.sort()
        audit.modified.sort()
        audit.deleted.sort()
        audit.untracked.sort()
        audit.ignored_written.sort()
        audit.renamed.sort()
        audit.scope_violations.sort()
        audit.scope_ok = len(audit.scope_violations) == 0
        return audit

    def _detect_unstaged_renames(
        self,
        worktree_path: str,
        base_commit_sha: str,
        audit: ChangesetAudit,
    ) -> None:
        """Promote (deleted + untracked with identical LF-normalized blob content) to renamed."""
        remaining_deleted = list(audit.deleted)
        remaining_untracked = list(audit.untracked)
        for del_p in list(remaining_deleted):
            show_proc = _run_git(["show", f"{base_commit_sha}:{del_p}"], cwd=worktree_path)
            if show_proc.returncode != 0:
                continue
            old_norm = show_proc.stdout.replace(b"\r\n", b"\n")
            for unt_p in list(remaining_untracked):
                full_u = os.path.join(worktree_path, unt_p.replace("/", os.sep))
                if not os.path.isfile(full_u) or os.path.islink(full_u):
                    continue
                try:
                    with open(full_u, "rb") as fh:
                        new_norm = fh.read().replace(b"\r\n", b"\n")
                except OSError:
                    continue
                if new_norm == old_norm:
                    audit.renamed.append((del_p, unt_p))
                    remaining_deleted.remove(del_p)
                    remaining_untracked.remove(unt_p)
                    break
        audit.deleted = remaining_deleted
        audit.untracked = remaining_untracked

    def list_dirty_paths_in_main(self) -> set[str]:
        """Return normalized paths currently dirty (modified/deleted/untracked) in main_repo_dir."""
        proc = _run_git(["status", "--porcelain=v1", "-z", "-uall"], cwd=self.main_repo_dir)
        if proc.returncode != 0:
            raise WorktreeError(
                f"检查主工作区状态失败: {proc.stderr.decode('utf-8', errors='replace')}"
            )
        dirty: set[str] = set()
        for _xy, p1, p2 in _parse_porcelain_z(proc.stdout):
            if p1:
                dirty.add(normalize_rel_path(p1).lower())
            if p2:
                dirty.add(normalize_rel_path(p2).lower())
        return dirty

    def import_changeset_to_main(
        self,
        worktree_path: str,
        audit: ChangesetAudit,
    ) -> list[str]:
        """Controlled integration of verified Worker changeset into main_repo_dir (BDD-8)."""
        if not audit.scope_ok:
            raise WorktreeError(f"变更集存在作用域违规，拒绝导入主工作区: {audit.scope_violations}")

        main_dirty_low = self.list_dirty_paths_in_main()
        touched = audit.all_touched_paths()
        conflicts = [p for p in touched if p.lower() in main_dirty_low]
        if conflicts:
            raise WorkspaceConflictError(
                f"主工作区存在与 Worker 变更集冲突的未提交改动，安全中止导入: {conflicts}"
            )

        imported: list[str] = []

        # 1. Apply deletions & rename sources
        paths_to_delete = list(audit.deleted) + [old_p for old_p, _ in audit.renamed]
        for rel_p in paths_to_delete:
            dst = os.path.join(self.main_repo_dir, rel_p.replace("/", os.sep))
            if os.path.lexists(dst):
                if os.path.isdir(dst) and not os.path.islink(dst):
                    shutil.rmtree(dst)
                else:
                    os.unlink(dst)
            imported.append(f"D:{rel_p}")

        # 2. Apply additions, modifications, untracked, and rename targets
        paths_to_copy = (
            list(audit.added)
            + list(audit.modified)
            + list(audit.untracked)
            + [new_p for _, new_p in audit.renamed]
        )
        for rel_p in sorted(set(paths_to_copy)):
            src = os.path.join(worktree_path, rel_p.replace("/", os.sep))
            dst = os.path.join(self.main_repo_dir, rel_p.replace("/", os.sep))
            parent = os.path.dirname(dst)
            if parent:
                os.makedirs(parent, exist_ok=True)
            if os.path.islink(src):
                link_target = os.readlink(src)
                if os.path.lexists(dst):
                    os.unlink(dst)
                os.symlink(link_target, dst)
            elif os.path.isfile(src):
                shutil.copy2(src, dst)
            imported.append(f"W:{rel_p}")

        return imported
