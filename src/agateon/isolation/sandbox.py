"""OS-level sandbox backends for Linux/WSL2 (bwrap preferred, unshare fallback).

Strict hexagonal boundary:
- Only imports from standard library and `agateon.domain` / `agateon.plugins`.
- Never imports `agateon.storage`, `agateon.adapters`, or `agateon.control`.
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from pathlib import Path

from agateon.domain.models import SandboxPolicy, SandboxProbeReport
from agateon.plugins.protocols import SandboxBackend

_SAFE_DEFAULT_PATH = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"


def _resolve_target_home(policy: SandboxPolicy) -> str | None:
    """Resolve the host HOME directory to hide inside the sandbox."""
    raw = policy.minimal_env.get("HOME") or os.environ.get("HOME")
    if not raw:
        return None
    return str(Path(raw).resolve())


def _is_subpath(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def _collect_env_map(policy: SandboxPolicy, target_home: str | None) -> dict[str, str]:
    env_map: dict[str, str] = {
        "PATH": os.environ.get("PATH", _SAFE_DEFAULT_PATH),
        "LANG": os.environ.get("LANG", "C.UTF-8"),
        "LC_ALL": os.environ.get("LC_ALL", "C.UTF-8"),
        "TMPDIR": "/tmp",
    }
    if target_home:
        env_map["HOME"] = target_home
    env_map.update(policy.minimal_env)
    return env_map


class BwrapSandboxBackend:
    """Bubblewrap (`bwrap`) Linux namespace sandbox backend."""

    name: str = "bwrap"

    def __init__(self, bwrap_bin: str | None = None) -> None:
        self._bwrap_bin = bwrap_bin or shutil.which("bwrap")

    def is_available(self) -> bool:
        if not self._bwrap_bin:
            return False
        try:
            proc = subprocess.run(
                [self._bwrap_bin, "--ro-bind", "/", "/", "--", "true"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
                check=False,
            )
            return proc.returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False

    def wrap_command(self, cmd: list[str], policy: SandboxPolicy) -> list[str]:
        if not self._bwrap_bin:
            raise RuntimeError("bwrap binary is not available on this host")
        if not cmd:
            raise ValueError("cmd must not be empty")

        writable = str(Path(policy.writable_dir).resolve())
        target_home = _resolve_target_home(policy)
        env_map = _collect_env_map(policy, target_home)

        argv: list[str] = [
            self._bwrap_bin,
            "--die-with-parent",
            "--unshare-user",
            "--unshare-pid",
        ]
        if not policy.allow_network:
            argv.append("--unshare-net")

        argv.extend(
            [
                "--ro-bind",
                "/",
                "/",
                "--dev",
                "/dev",
                "--proc",
                "/proc",
                "--tmpfs",
                "/tmp",
            ]
        )

        if policy.hide_host_home and target_home and Path(target_home).exists():
            argv.extend(["--tmpfs", target_home])

        # Mount writable directory read-write.
        argv.extend(["--bind", writable, writable])

        # Mount explicit read-only paths (overrides writable if nested, e.g., .git).
        for ro_raw in policy.readonly_paths:
            ro_path = str(Path(ro_raw).resolve())
            if Path(ro_path).exists():
                argv.extend(["--ro-bind", ro_path, ro_path])

        # Mount minimal credential paths read-only inside the hidden HOME.
        for cred_raw in policy.minimal_credential_mounts:
            cred_path = str(Path(cred_raw).resolve())
            if Path(cred_path).exists():
                argv.extend(["--ro-bind", cred_path, cred_path])

        argv.append("--clearenv")
        for key, value in sorted(env_map.items()):
            argv.extend(["--setenv", key, value])

        argv.extend(["--chdir", writable, "--", *cmd])
        return argv

    def probe(self, probe_dir: Path) -> SandboxProbeReport:
        from agateon.isolation.probe import run_sandbox_probe

        return run_sandbox_probe(self, probe_dir)


class UnshareSandboxBackend:
    """Fallback Linux namespace sandbox using `unshare --user --map-root-user --mount`."""

    name: str = "unshare"

    def __init__(self, unshare_bin: str | None = None) -> None:
        self._unshare_bin = unshare_bin or shutil.which("unshare")

    def is_available(self) -> bool:
        if not self._unshare_bin:
            return False
        try:
            proc = subprocess.run(
                [
                    self._unshare_bin,
                    "--user",
                    "--map-root-user",
                    "--mount",
                    "--pid",
                    "--fork",
                    "--",
                    "true",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
                check=False,
            )
            return proc.returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False

    def wrap_command(self, cmd: list[str], policy: SandboxPolicy) -> list[str]:
        if not self._unshare_bin:
            raise RuntimeError("unshare binary is not available on this host")
        if not cmd:
            raise ValueError("cmd must not be empty")

        writable_path = Path(policy.writable_dir).resolve()
        writable = str(writable_path)
        target_home_str = _resolve_target_home(policy)
        target_home = Path(target_home_str) if target_home_str else None
        env_map = _collect_env_map(policy, target_home_str)

        readonly_resolved = [
            Path(p).resolve() for p in policy.readonly_paths if Path(p).resolve().exists()
        ]
        cred_resolved = [
            Path(p).resolve()
            for p in policy.minimal_credential_mounts
            if Path(p).resolve().exists()
        ]

        outer_ro = [p for p in readonly_resolved if not _is_subpath(p, writable_path)]
        inner_ro = [p for p in readonly_resolved if _is_subpath(p, writable_path)]

        lines: list[str] = [
            "set -eu",
            "mount --make-rprivate /",
            'STAGE="$(mktemp -d)"',
            'mount -t tmpfs -o size=16m tmpfs "$STAGE"',
        ]

        # Stage writable_dir and minimal credentials before hiding $HOME.
        writable_in_home = bool(
            policy.hide_host_home
            and target_home is not None
            and target_home.exists()
            and _is_subpath(writable_path, target_home)
        )
        if writable_in_home:
            lines.append('mkdir -p "$STAGE/writable"')
            lines.append(f'mount --bind {shlex.quote(writable)} "$STAGE/writable"')

        staged_creds: list[tuple[int, Path, bool]] = []
        for idx, cred in enumerate(cred_resolved):
            is_dir = cred.is_dir()
            staged_creds.append((idx, cred, is_dir))
            if is_dir:
                lines.append(f'mkdir -p "$STAGE/cred_{idx}"')
            else:
                lines.append(f': > "$STAGE/cred_{idx}"')
            lines.append(f'mount --bind {shlex.quote(str(cred))} "$STAGE/cred_{idx}"')

        # Hide host $HOME with a fresh tmpfs.
        if policy.hide_host_home and target_home is not None and target_home.exists():
            lines.append(f"mount -t tmpfs -o size=256m tmpfs {shlex.quote(str(target_home))}")

        # Bind outer read-only paths (e.g., original source_dir, main .git).
        for ro in outer_ro:
            q = shlex.quote(str(ro))
            lines.append(f"mount --bind {q} {q}")
            lines.append(f"mount -o remount,ro,bind {q}")

        # Re-bind writable_dir if it was covered by hidden $HOME.
        if writable_in_home:
            qw = shlex.quote(writable)
            lines.append(f"mkdir -p {qw}")
            lines.append(f'mount --bind "$STAGE/writable" {qw}')

        # Bind inner read-only paths inside writable_dir (e.g., .git metadata).
        for ro in inner_ro:
            q = shlex.quote(str(ro))
            lines.append(f"mount --bind {q} {q}")
            lines.append(f"mount -o remount,ro,bind {q}")

        # Re-mount minimal credential paths read-only.
        for idx, cred, is_dir in staged_creds:
            qc = shlex.quote(str(cred))
            qp = shlex.quote(str(cred.parent))
            lines.append(f"mkdir -p {qp}")
            if is_dir:
                lines.append(f"mkdir -p {qc}")
            else:
                lines.append(f": > {qc}")
            lines.append(f'mount --bind "$STAGE/cred_{idx}" {qc}')
            lines.append(f"mount -o remount,ro,bind {qc}")

        # Detach and clean up staging directory before executing user command.
        lines.append('umount -l "$STAGE" || true')
        lines.append('rmdir "$STAGE" 2>/dev/null || true')

        # Enter writable_dir and execute target command with minimal environment.
        lines.append(f"cd {shlex.quote(writable)}")
        env_args = " ".join(
            f"{shlex.quote(k)}={shlex.quote(v)}" for k, v in sorted(env_map.items())
        )
        lines.append(f'exec env -i {env_args} "$@"')

        script = "\n".join(lines)

        argv: list[str] = [
            self._unshare_bin,
            "--user",
            "--map-root-user",
            "--mount",
            "--pid",
            "--fork",
        ]
        if not policy.allow_network:
            argv.append("--net")

        argv.extend(["--", "/bin/sh", "-c", script, "agateon-unshare", *cmd])
        return argv

    def probe(self, probe_dir: Path) -> SandboxProbeReport:
        from agateon.isolation.probe import run_sandbox_probe

        return run_sandbox_probe(self, probe_dir)


class DegradedNoSandboxBackend:
    """Honest fallback when no OS sandbox facility is available (never claims PASS)."""

    name: str = "none"

    def is_available(self) -> bool:
        return True

    def wrap_command(self, cmd: list[str], policy: SandboxPolicy) -> list[str]:
        if not cmd:
            raise ValueError("cmd must not be empty")
        return list(cmd)

    def probe(self, probe_dir: Path) -> SandboxProbeReport:
        from agateon.isolation.probe import run_sandbox_probe

        return run_sandbox_probe(self, probe_dir)


def select_sandbox_backend(
    *,
    prefer_bwrap: bool = True,
    bwrap_bin: str | None = None,
    unshare_bin: str | None = None,
) -> SandboxBackend:
    """Select the strongest available Linux sandbox backend (bwrap -> unshare -> none)."""
    if prefer_bwrap:
        bwrap = BwrapSandboxBackend(bwrap_bin=bwrap_bin)
        if bwrap.is_available():
            return bwrap

    unshare = UnshareSandboxBackend(unshare_bin=unshare_bin)
    if unshare.is_available():
        return unshare

    return DegradedNoSandboxBackend()


class LinuxSandboxBackend:
    """Auto-selecting Linux/WSL2 SandboxBackend facade (bwrap preferred, unshare fallback)."""

    def __init__(
        self,
        *,
        prefer_bwrap: bool = True,
        bwrap_bin: str | None = None,
        unshare_bin: str | None = None,
    ) -> None:
        self._delegate: SandboxBackend = select_sandbox_backend(
            prefer_bwrap=prefer_bwrap,
            bwrap_bin=bwrap_bin,
            unshare_bin=unshare_bin,
        )
        self.name = self._delegate.name

    @property
    def delegate(self) -> SandboxBackend:
        return self._delegate

    def wrap_command(self, cmd: list[str], policy: SandboxPolicy) -> list[str]:
        return self._delegate.wrap_command(cmd, policy)

    def probe(self, probe_dir: Path) -> SandboxProbeReport:
        return self._delegate.probe(probe_dir)
