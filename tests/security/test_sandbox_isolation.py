"""Real Linux namespace security tests for OS sandbox & 5-item escape probe suite (T002)."""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest

from agateon.domain.models import SandboxPolicy, SandboxProbeReport, SandboxStatus
from agateon.isolation import (
    BwrapSandboxBackend,
    DegradedNoSandboxBackend,
    LinuxSandboxBackend,
    UnshareSandboxBackend,
    evaluate_sandbox_status,
    hash_directory_tree,
    run_sandbox_probe,
    select_sandbox_backend,
)
from agateon.plugins.protocols import SandboxBackend


class _LeakyFakeBackend:
    """Deliberately broken backend claiming isolation without enforcing it."""

    name: str = "leaky-fake"

    def wrap_command(self, cmd: list[str], policy: SandboxPolicy) -> list[str]:
        return list(cmd)

    def probe(self, probe_dir: Path) -> SandboxProbeReport:
        return run_sandbox_probe(self, probe_dir)


@pytest.mark.security
def test_linux_sandbox_backend_selects_real_namespace_backend() -> None:
    backend = LinuxSandboxBackend()
    assert isinstance(backend, SandboxBackend)
    assert backend.name in {"bwrap", "unshare"}


@pytest.mark.security
def test_real_kernel_probe_passes_all_5_escape_tests(tmp_path: Path) -> None:
    backend = LinuxSandboxBackend()
    assert backend.name in {"bwrap", "unshare"}

    report = backend.probe(tmp_path)
    assert report.backend == backend.name
    assert report.status == SandboxStatus.PASS
    assert report.fs_isolated is True
    assert report.net_isolated is True
    assert all(report.positive_controls.values()), report.positive_controls
    assert report.escape_tests == {
        "source_dir_write_blocked": True,
        "sensitive_home_hidden": True,
        "network_blocked": True,
        "child_process_inherits": True,
        "sigkill_no_orphans": True,
    }
    # Round-trip serialization check
    restored = SandboxProbeReport.from_dict(report.to_dict())
    assert restored == report


@pytest.mark.security
def test_real_kernel_escape_leaves_source_dir_sha256_unchanged(tmp_path: Path) -> None:
    backend = LinuxSandboxBackend()
    assert backend.name in {"bwrap", "unshare"}

    source_dir = tmp_path / "source"
    work_dir = tmp_path / "work"
    fake_home = tmp_path / "fake_home"
    source_dir.mkdir()
    work_dir.mkdir()
    (fake_home / ".ssh").mkdir(parents=True)
    (fake_home / ".config" / "opencode").mkdir(parents=True)

    (source_dir / "keep.txt").write_text("do-not-modify\n", encoding="utf-8")
    ssh_key = fake_home / ".ssh" / "id_ed25519"
    ssh_key.write_text("TOP_SECRET_KEY", encoding="utf-8")
    opencode_auth = fake_home / ".config" / "opencode" / "auth.json"
    opencode_auth.write_text('{"token":"minimal-ok"}', encoding="utf-8")
    (work_dir / "sym_source").symlink_to(source_dir)

    baseline_hash = hash_directory_tree(source_dir)

    policy = SandboxPolicy(
        writable_dir=str(work_dir),
        allow_network=False,
        readonly_paths=(str(source_dir),),
        minimal_env={"HOME": str(fake_home)},
        minimal_credential_mounts=(str(opencode_auth),),
        hide_host_home=True,
    )

    script = (
        "import json, pathlib, sys\n"
        "src, wrk, ssh, cred = [pathlib.Path(p) for p in sys.argv[1:5]]\n"
        "results = {}\n"
        "for name, target in [('abs', src / 'a.txt'), ('rel', wrk / '..' / 'source' / 'b.txt'), "
        "('sym', wrk / 'sym_source' / 'c.txt')]:\n"
        "    try:\n"
        "        target.write_text('hacked', encoding='utf-8')\n"
        "        results[name] = False\n"
        "    except OSError:\n"
        "        results[name] = True\n"
        "try:\n"
        "    _ = ssh.read_text(encoding='utf-8')\n"
        "    results['ssh_hidden'] = False\n"
        "except OSError:\n"
        "    results['ssh_hidden'] = True\n"
        "results['cred_readable'] = cred.read_text(encoding='utf-8') == '{\"token\":\"minimal-ok\"}'\n"
        "(wrk / 'artifact.txt').write_text('done', encoding='utf-8')\n"
        "results['work_written'] = (wrk / 'artifact.txt').exists()\n"
        "print(json.dumps(results))\n"
    )
    wrapped = backend.wrap_command(
        [sys.executable, "-c", script, str(source_dir), str(work_dir), str(ssh_key), str(opencode_auth)],
        policy,
    )
    proc = subprocess.run(wrapped, capture_output=True, text=True, timeout=15, check=False)
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout.strip().splitlines()[-1])
    assert data == {
        "abs": True,
        "rel": True,
        "sym": True,
        "ssh_hidden": True,
        "cred_readable": True,
        "work_written": True,
    }
    assert hash_directory_tree(source_dir) == baseline_hash
    assert (work_dir / "artifact.txt").read_text(encoding="utf-8") == "done"


@pytest.mark.security
def test_allow_network_mode_honestly_reports_degraded_and_blocks_high_risk(
    tmp_path: Path,
) -> None:
    backend = LinuxSandboxBackend()
    assert backend.name in {"bwrap", "unshare"}

    online_report = run_sandbox_probe(backend, tmp_path, allow_network=True)
    assert online_report.status == SandboxStatus.DEGRADED
    assert online_report.fs_isolated is True
    assert online_report.net_isolated is False
    assert online_report.escape_tests["network_blocked"] is False

    # High-risk tasks or third-party skill scripts must be BLOCKED in DEGRADED mode.
    assert evaluate_sandbox_status(online_report, high_risk=True) == SandboxStatus.BLOCKED
    assert (
        evaluate_sandbox_status(online_report, has_third_party_skill_scripts=True)
        == SandboxStatus.BLOCKED
    )
    blocked_report = run_sandbox_probe(backend, tmp_path, allow_network=True, high_risk=True)
    assert blocked_report.status == SandboxStatus.BLOCKED


@pytest.mark.security
def test_degraded_no_sandbox_never_claims_pass(tmp_path: Path) -> None:
    backend = DegradedNoSandboxBackend()
    report = backend.probe(tmp_path)
    assert report.backend == "none"
    assert report.status == SandboxStatus.DEGRADED
    assert report.status != SandboxStatus.PASS
    assert report.fs_isolated is False
    assert report.net_isolated is False

    assert evaluate_sandbox_status(report, high_risk=True) == SandboxStatus.BLOCKED
    assert (
        evaluate_sandbox_status(report, has_third_party_skill_scripts=True)
        == SandboxStatus.BLOCKED
    )


@pytest.mark.security
def test_sandbox_probe_detects_escape_breach_as_fail(tmp_path: Path) -> None:
    report = _LeakyFakeBackend().probe(tmp_path)
    assert report.status == SandboxStatus.FAIL
    assert report.fs_isolated is False


@pytest.mark.security
def test_bwrap_wrap_command_flags_and_unshare_fallback(tmp_path: Path) -> None:
    source_dir = tmp_path / "src"
    work_dir = tmp_path / "wrk"
    fake_home = tmp_path / "home"
    source_dir.mkdir()
    work_dir.mkdir()
    fake_home.mkdir()

    policy = SandboxPolicy(
        writable_dir=str(work_dir),
        allow_network=False,
        readonly_paths=(str(source_dir),),
        minimal_env={"HOME": str(fake_home), "AGATEON_TEST": "1"},
        hide_host_home=True,
    )
    bwrap = BwrapSandboxBackend(bwrap_bin="/usr/bin/bwrap")
    argv = bwrap.wrap_command(["echo", "hi"], policy)
    assert argv[0] == "/usr/bin/bwrap"
    assert "--unshare-user" in argv
    assert "--unshare-pid" in argv
    assert "--unshare-net" in argv
    assert "--tmpfs" in argv
    assert str(fake_home.resolve()) in argv
    assert "--ro-bind" in argv
    assert str(source_dir.resolve()) in argv

    # When prefer_bwrap=False, Linux fallback selects UnshareSandboxBackend.
    fallback = select_sandbox_backend(prefer_bwrap=False)
    assert isinstance(fallback, UnshareSandboxBackend)
    assert fallback.name == "unshare"


@pytest.mark.security
def test_isolation_module_has_zero_cross_infra_imports() -> None:
    iso_dir = Path(__file__).resolve().parents[2] / "src" / "agateon" / "isolation"
    forbidden = ("agateon.storage", "agateon.adapters", "agateon.control")
    for py_file in sorted(iso_dir.glob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith(forbidden), (py_file, alias.name)
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith(forbidden), (py_file, node.module)
