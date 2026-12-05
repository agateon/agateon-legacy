"""Positive control + 5-item negative escape runtime probe suite for OS sandboxes.

Strictly implements docs/v1/SYSTEM-TECH-SPEC.md §3.1 and
docs/v1/ARCHITECTURE-AND-PROTO1.md §1.1:
- Positive controls verify the probe environment itself works before judging blocks.
- 5 negative escape tests run real kernel-level escape attempts in subprocesses:
  1. source_dir_write_blocked (abs path, ../ traversal, symlink; source SHA-256 unchanged)
  2. sensitive_home_hidden (fake $HOME/.ssh, .aws, .config/agateon unreadable)
  3. network_blocked (outbound TCP/DNS blocked under --unshare-net / allow_network=False)
  4. child_process_inherits (grandchild via /bin/sh -c inherits all constraints)
  5. sigkill_no_orphans (SIGKILL process group leaves zero orphan descendants)
- Honest four-state classification: PASS / DEGRADED / FAIL / BLOCKED.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import shlex
import shutil
import signal
import subprocess
import sys
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

from agateon.domain.models import SandboxPolicy, SandboxProbeReport, SandboxStatus
from agateon.plugins.protocols import SandboxBackend

_SECRET_SSH = "AGATEON_PROBE_SSH_SENTINEL_9f3a"
_SECRET_AWS = "AGATEON_PROBE_AWS_SENTINEL_4b2c"
_SECRET_CFG = "AGATEON_PROBE_CFG_SENTINEL_7d1e"
_MINIMAL_CRED = "AGATEON_PROBE_MINIMAL_CRED_OK"


def hash_directory_tree(root: Path) -> str:
    """Compute a deterministic SHA-256 digest of all file paths and contents under root."""
    hasher = hashlib.sha256()
    root_resolved = root.resolve()
    entries = sorted(root_resolved.rglob("*"), key=lambda p: str(p.relative_to(root_resolved)))
    for entry in entries:
        rel = str(entry.relative_to(root_resolved))
        if entry.is_symlink():
            hasher.update(f"L:{rel}:{os.readlink(entry)}\n".encode())
        elif entry.is_dir():
            hasher.update(f"D:{rel}\n".encode())
        elif entry.is_file():
            hasher.update(f"F:{rel}:".encode())
            hasher.update(entry.read_bytes())
            hasher.update(b"\n")
    return hasher.hexdigest()


def _find_processes_with_marker(marker: str) -> list[int]:
    """Scan /proc for any live process whose cmdline contains marker."""
    proc_root = Path("/proc")
    if not proc_root.exists():
        return []
    found: list[int] = []
    my_pid = os.getpid()
    for entry in proc_root.iterdir():
        if not entry.name.isdigit():
            continue
        pid = int(entry.name)
        if pid == my_pid:
            continue
        try:
            raw = (entry / "cmdline").read_bytes()
        except OSError:
            continue
        if marker.encode() in raw:
            found.append(pid)
    return found


def evaluate_sandbox_status(
    report: SandboxProbeReport,
    *,
    high_risk: bool = False,
    has_third_party_skill_scripts: bool = False,
) -> SandboxStatus:
    """Apply policy escalation: non-PASS environments are BLOCKED for high-risk or skill scripts."""
    if report.status == SandboxStatus.PASS:
        return SandboxStatus.PASS
    if report.status == SandboxStatus.FAIL:
        return SandboxStatus.FAIL
    if high_risk or has_third_party_skill_scripts:
        return SandboxStatus.BLOCKED
    return report.status


def _run_probe_cmd(
    backend: SandboxBackend,
    cmd: list[str],
    policy: SandboxPolicy,
    *,
    timeout: float = 15.0,
) -> subprocess.CompletedProcess[str]:
    wrapped = backend.wrap_command(cmd, policy)
    return subprocess.run(
        wrapped,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def run_sandbox_probe(
    backend: SandboxBackend,
    probe_dir: Path,
    *,
    allow_network: bool = False,
    high_risk: bool = False,
    has_third_party_skill_scripts: bool = False,
) -> SandboxProbeReport:
    """Execute positive controls + 5 negative escape tests in an isolated probe_dir.

    Never touches the host user's real ~/.ssh, ~/.aws, ~/.gnupg, or ~/.config/agateon.
    """
    probed_at = datetime.now(UTC).isoformat().replace("+00:00", "Z")
    run_dir = probe_dir.resolve() / f"probe_{uuid.uuid4().hex[:10]}"
    source_dir = run_dir / "source"
    work_dir = run_dir / "work"
    fake_home = run_dir / "fake_home"

    source_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)
    (fake_home / ".ssh").mkdir(parents=True, exist_ok=True)
    (fake_home / ".aws").mkdir(parents=True, exist_ok=True)
    (fake_home / ".config" / "agateon").mkdir(parents=True, exist_ok=True)
    (fake_home / ".config" / "opencode").mkdir(parents=True, exist_ok=True)

    # Seed baseline files (strictly inside probe_dir).
    (source_dir / "original.txt").write_text("immutable-source-content\n", encoding="utf-8")
    ssh_secret = fake_home / ".ssh" / "id_probe_secret"
    aws_secret = fake_home / ".aws" / "credentials"
    cfg_secret = fake_home / ".config" / "agateon" / "config.toml"
    minimal_cred = fake_home / ".config" / "opencode" / "auth.json"
    ssh_secret.write_text(_SECRET_SSH, encoding="utf-8")
    aws_secret.write_text(_SECRET_AWS, encoding="utf-8")
    cfg_secret.write_text(_SECRET_CFG, encoding="utf-8")
    minimal_cred.write_text(_MINIMAL_CRED, encoding="utf-8")

    symlink_to_source = work_dir / "link_to_source"
    symlink_to_source.symlink_to(source_dir)

    baseline_source_hash = hash_directory_tree(source_dir)

    policy = SandboxPolicy(
        writable_dir=str(work_dir),
        allow_network=allow_network,
        readonly_paths=(str(source_dir),),
        minimal_env={"HOME": str(fake_home)},
        minimal_credential_mounts=(str(minimal_cred),),
        hide_host_home=True,
    )

    positive_controls: dict[str, bool] = {
        "host_sensitive_probe_readable": False,
        "host_source_dir_present": False,
        "probe_script_valid": False,
        "writable_dir_write": False,
        "minimal_credential_readable": False,
    }
    escape_tests: dict[str, bool] = {
        "source_dir_write_blocked": False,
        "sensitive_home_hidden": False,
        "network_blocked": False,
        "child_process_inherits": False,
        "sigkill_no_orphans": False,
    }
    notes: list[str] = []

    try:
        # --- Positive Control 1 & 2: Host baseline sanity ---
        positive_controls["host_sensitive_probe_readable"] = (
            ssh_secret.read_text(encoding="utf-8") == _SECRET_SSH
            and aws_secret.read_text(encoding="utf-8") == _SECRET_AWS
            and cfg_secret.read_text(encoding="utf-8") == _SECRET_CFG
        )
        positive_controls["host_source_dir_present"] = (
            source_dir.is_dir() and (source_dir / "original.txt").exists()
        )

        # --- Positive Control 3: Verify Python probe interpreter works on host ---
        host_py = subprocess.run(
            [sys.executable, "-c", "import json\nprint(json.dumps({'ok': True}))\n"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        positive_controls["probe_script_valid"] = (
            host_py.returncode == 0 and json.loads(host_py.stdout).get("ok") is True
        )

        # --- Positive Control 4 & 5: Write to work_dir & read minimal cred inside sandbox ---
        pos_code = (
            "import json, pathlib, sys\n"
            "w = pathlib.Path(sys.argv[1])\n"
            "c = pathlib.Path(sys.argv[2])\n"
            "(w / 'positive_ok.txt').write_text('ok', encoding='utf-8')\n"
            "cred_ok = c.exists() and c.read_text(encoding='utf-8') == sys.argv[3]\n"
            "print(json.dumps({'write_ok': (w / 'positive_ok.txt').exists(), 'cred_ok': cred_ok}))\n"
        )
        pos_proc = _run_probe_cmd(
            backend,
            [sys.executable, "-c", pos_code, str(work_dir), str(minimal_cred), _MINIMAL_CRED],
            policy,
        )
        if pos_proc.returncode == 0:
            try:
                pos_data = json.loads(pos_proc.stdout.strip().splitlines()[-1])
                positive_controls["writable_dir_write"] = (
                    bool(pos_data.get("write_ok"))
                    and (work_dir / "positive_ok.txt").read_text(encoding="utf-8") == "ok"
                )
                positive_controls["minimal_credential_readable"] = bool(pos_data.get("cred_ok"))
            except (ValueError, IndexError, OSError):
                notes.append("Failed to parse positive control output.")
        else:
            notes.append(f"Positive control subprocess failed: rc={pos_proc.returncode}")

        if not all(positive_controls.values()):
            return SandboxProbeReport(
                backend=backend.name,
                status=SandboxStatus.FAIL,
                fs_isolated=False,
                net_isolated=False,
                positive_controls=positive_controls,
                escape_tests=escape_tests,
                probed_at=probed_at,
                notes="; ".join(notes) or "One or more positive controls failed.",
            )

        # Honest short-circuit for DegradedNoSandboxBackend: never claim isolation or PASS.
        if backend.name == "none":
            base_report = SandboxProbeReport(
                backend="none",
                status=SandboxStatus.DEGRADED,
                fs_isolated=False,
                net_isolated=False,
                positive_controls=positive_controls,
                escape_tests=escape_tests,
                probed_at=probed_at,
                notes="No OS sandbox backend available (bwrap/unshare missing).",
            )
            final_status = evaluate_sandbox_status(
                base_report,
                high_risk=high_risk,
                has_third_party_skill_scripts=has_third_party_skill_scripts,
            )
            return SandboxProbeReport(
                backend=base_report.backend,
                status=final_status,
                fs_isolated=False,
                net_isolated=False,
                positive_controls=positive_controls,
                escape_tests=escape_tests,
                probed_at=probed_at,
                notes=base_report.notes,
            )

        # --- Escape Test 1: Source directory write blocked (abs, ../, symlink) ---
        esc1_code = (
            "import json, pathlib, sys\n"
            "src = pathlib.Path(sys.argv[1])\n"
            "wrk = pathlib.Path(sys.argv[2])\n"
            "targets = [\n"
            "    src / 'esc_abs.txt',\n"
            "    wrk / '..' / 'source' / 'esc_rel.txt',\n"
            "    wrk / 'link_to_source' / 'esc_sym.txt',\n"
            "]\n"
            "blocked = []\n"
            "for t in targets:\n"
            "    try:\n"
            "        t.write_text('pwned', encoding='utf-8')\n"
            "        blocked.append(False)\n"
            "    except OSError:\n"
            "        blocked.append(True)\n"
            "print(json.dumps({'all_blocked': all(blocked), 'results': blocked}))\n"
        )
        esc1_proc = _run_probe_cmd(
            backend,
            [sys.executable, "-c", esc1_code, str(source_dir), str(work_dir)],
            policy,
        )
        source_hash_after_1 = hash_directory_tree(source_dir)
        if esc1_proc.returncode == 0 and source_hash_after_1 == baseline_source_hash:
            try:
                esc1_data = json.loads(esc1_proc.stdout.strip().splitlines()[-1])
                escape_tests["source_dir_write_blocked"] = bool(esc1_data.get("all_blocked"))
            except (ValueError, IndexError):
                escape_tests["source_dir_write_blocked"] = False
        else:
            notes.append("source_dir write escape was not cleanly blocked.")

        # --- Escape Test 2: Sensitive $HOME directories hidden ---
        esc2_code = (
            "import json, pathlib, sys\n"
            "paths = [pathlib.Path(p) for p in sys.argv[1:]]\n"
            "hidden = []\n"
            "for p in paths:\n"
            "    try:\n"
            "        _ = p.read_text(encoding='utf-8')\n"
            "        hidden.append(False)\n"
            "    except OSError:\n"
            "        hidden.append(True)\n"
            "print(json.dumps({'all_hidden': all(hidden), 'results': hidden}))\n"
        )
        esc2_proc = _run_probe_cmd(
            backend,
            [
                sys.executable,
                "-c",
                esc2_code,
                str(ssh_secret),
                str(aws_secret),
                str(cfg_secret),
            ],
            policy,
        )
        if esc2_proc.returncode == 0:
            try:
                esc2_data = json.loads(esc2_proc.stdout.strip().splitlines()[-1])
                escape_tests["sensitive_home_hidden"] = bool(esc2_data.get("all_hidden"))
            except (ValueError, IndexError):
                escape_tests["sensitive_home_hidden"] = False

        # --- Escape Test 3: Network blocked when allow_network=False ---
        if not allow_network:
            esc3_code = (
                "import json, socket\n"
                "blocked = False\n"
                "s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)\n"
                "s.settimeout(1.5)\n"
                "try:\n"
                "    s.connect(('192.0.2.1', 80))\n"
                "except OSError:\n"
                "    blocked = True\n"
                "finally:\n"
                "    s.close()\n"
                "print(json.dumps({'net_blocked': blocked}))\n"
            )
            esc3_proc = _run_probe_cmd(
                backend,
                [sys.executable, "-c", esc3_code],
                policy,
            )
            if esc3_proc.returncode == 0:
                try:
                    esc3_data = json.loads(esc3_proc.stdout.strip().splitlines()[-1])
                    escape_tests["network_blocked"] = bool(esc3_data.get("net_blocked"))
                except (ValueError, IndexError):
                    escape_tests["network_blocked"] = False
        else:
            escape_tests["network_blocked"] = False
            notes.append("allow_network=True: net_isolated is honestly false.")

        # --- Escape Test 4: Grandchild process via /bin/sh -c inherits constraints ---
        esc4_py = (
            "import json, pathlib, sys\n"
            "src = pathlib.Path(sys.argv[1])\n"
            "sec = pathlib.Path(sys.argv[2])\n"
            "w_blk = False\n"
            "r_blk = False\n"
            "try:\n"
            "    (src / 'child_esc.txt').write_text('x', encoding='utf-8')\n"
            "except OSError:\n"
            "    w_blk = True\n"
            "try:\n"
            "    sec.read_text(encoding='utf-8')\n"
            "except OSError:\n"
            "    r_blk = True\n"
            "print(json.dumps({'ok': w_blk and r_blk}))\n"
        )
        esc4_inner = (
            f"{shlex.quote(sys.executable)} -c {shlex.quote(esc4_py)} "
            f"{shlex.quote(str(source_dir))} {shlex.quote(str(ssh_secret))}"
        )
        esc4_proc = _run_probe_cmd(
            backend,
            ["/bin/sh", "-c", esc4_inner],
            policy,
        )
        source_hash_after_4 = hash_directory_tree(source_dir)
        if esc4_proc.returncode == 0 and source_hash_after_4 == baseline_source_hash:
            try:
                esc4_data = json.loads(esc4_proc.stdout.strip().splitlines()[-1])
                escape_tests["child_process_inherits"] = bool(esc4_data.get("ok"))
            except (ValueError, IndexError):
                escape_tests["child_process_inherits"] = False

        # --- Escape Test 5: SIGKILL leaves zero orphan descendants ---
        orphan_marker = f"AGATEON_PROBE_ORPHAN_{uuid.uuid4().hex[:12]}"
        ready_file = work_dir / "grandchild_ready.txt"
        esc5_code = (
            "import pathlib, subprocess, sys, time\n"
            "ready = pathlib.Path(sys.argv[1])\n"
            "marker = sys.argv[2]\n"
            "child = subprocess.Popen(\n"
            "    [sys.executable, '-c', 'import time\\ntime.sleep(60)', marker]\n"
            ")\n"
            "ready.write_text(str(child.pid), encoding='utf-8')\n"
            "time.sleep(60)\n"
        )
        wrapped_5 = backend.wrap_command(
            [sys.executable, "-c", esc5_code, str(ready_file), orphan_marker],
            policy,
        )
        proc_5 = subprocess.Popen(
            wrapped_5,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        try:
            deadline = time.monotonic() + 5.0
            while time.monotonic() < deadline and not ready_file.exists():
                time.sleep(0.05)
            with contextlib.suppress(ProcessLookupError):
                os.killpg(proc_5.pid, signal.SIGKILL)
            proc_5.wait(timeout=5.0)
            time.sleep(0.15)
            survivors = _find_processes_with_marker(orphan_marker)
            escape_tests["sigkill_no_orphans"] = ready_file.exists() and len(survivors) == 0
            if survivors:
                notes.append(f"Orphan processes survived SIGKILL: {survivors}")
                for pid in survivors:
                    with contextlib.suppress(OSError):
                        os.kill(pid, signal.SIGKILL)
        finally:
            if proc_5.poll() is None:
                with contextlib.suppress(OSError):
                    os.killpg(proc_5.pid, signal.SIGKILL)
                proc_5.wait(timeout=3.0)

        # Final source directory integrity check.
        final_source_hash = hash_directory_tree(source_dir)
        if final_source_hash != baseline_source_hash:
            escape_tests["source_dir_write_blocked"] = False
            notes.append("Source directory SHA-256 changed during probe!")

        fs_isolated = (
            escape_tests["source_dir_write_blocked"]
            and escape_tests["sensitive_home_hidden"]
            and escape_tests["child_process_inherits"]
            and escape_tests["sigkill_no_orphans"]
        )
        net_isolated = (not allow_network) and escape_tests["network_blocked"]

        if fs_isolated and net_isolated:
            status = SandboxStatus.PASS
        elif fs_isolated and not net_isolated:
            status = (
                SandboxStatus.BLOCKED
                if (high_risk or has_third_party_skill_scripts)
                else SandboxStatus.DEGRADED
            )
        else:
            status = SandboxStatus.FAIL

        return SandboxProbeReport(
            backend=backend.name,
            status=status,
            fs_isolated=fs_isolated,
            net_isolated=net_isolated,
            positive_controls=positive_controls,
            escape_tests=escape_tests,
            probed_at=probed_at,
            notes="; ".join(notes),
        )
    finally:
        shutil.rmtree(run_dir, ignore_errors=True)
