"""Unit and boundary tests for OpenCodeAdapter, DeterministicScriptHarness, and SkillProvisioner (T005)."""

from __future__ import annotations

import ast
import subprocess
from pathlib import Path
from typing import Any

import pytest

from agateon.adapters import (
    TESTING_ONLY_NOTICE,
    DeterministicScriptHarness,
    OpenCodeAdapter,
    parse_opencode_json_line,
)
from agateon.adapters import opencode as opencode_mod
from agateon.control.skills import (
    SkillProvisioner,
    SkillSupplyChainError,
    compute_skill_sha256,
    verify_skill_package,
)
from agateon.domain.models import (
    AttemptRequest,
    IsolatedWorkspace,
    SandboxStatus,
    SkillLifecycle,
    SkillPackage,
)
from agateon.isolation.workspace import StagedWorkspaceIsolator
from agateon.plugins.protocols import HarnessAdapter


def _make_skill_file(
    directory: Path,
    *,
    name: str = "pdf-audit",
    version: str = "1.0.0",
    scripts: bool = False,
    lifecycle: SkillLifecycle = SkillLifecycle.VERIFIED,
) -> tuple[SkillPackage, Path]:
    content = (
        "---\n"
        f"name: {name}\n"
        f"version: {version}\n"
        "description: Demo verifiable skill\n"
        "---\n"
        "# Instructions\n"
        "Check all required fields.\n"
    )
    skill_file = directory / f"{name}-SKILL.md"
    skill_file.write_text(content, encoding="utf-8")
    pkg = SkillPackage(
        skill_id=f"sk-{name}",
        name=name,
        source_uri=f"https://skills.example.org/{name}@{version}",
        pinned_version=version,
        sha256=compute_skill_sha256(content),
        declared_permissions={"network": False, "scripts": scripts},
        lifecycle_state=lifecycle,
    )
    return pkg, skill_file


def test_opencode_adapter_capabilities_credentials_command_and_stream(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    missing = OpenCodeAdapter(binary_path=str(tmp_path / "does-not-exist"))
    assert isinstance(missing, HarnessAdapter)
    assert missing.IS_REAL_HARNESS is True
    missing_caps = missing.probe_capabilities()
    assert missing_caps.available is False
    assert missing_caps.supports_json_stream is False

    fake_bin = tmp_path / "opencode"
    fake_bin.write_text("#!/bin/sh\n", encoding="utf-8")

    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        if cmd[1:] == ["--version"]:
            return subprocess.CompletedProcess(cmd, 0, stdout="opencode 1.2.3\n", stderr="")
        if cmd[1:] == ["run", "--help"]:
            return subprocess.CompletedProcess(
                cmd,
                0,
                stdout="Usage: opencode run --format json <prompt>\n",
                stderr="",
            )
        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="unexpected")

    monkeypatch.setattr(opencode_mod.subprocess, "run", fake_run)

    adapter = OpenCodeAdapter(
        binary_path=str(fake_bin),
        tier_models={"deep": "anthropic/claude-sonnet-4"},
    )
    caps = adapter.probe_capabilities()
    assert caps.available is True
    assert caps.version == "opencode 1.2.3"
    assert caps.supports_json_stream is True
    assert caps.supports_skill_dir is True

    # Minimal credential mounts include only OpenCode auth/config, never host secrets.
    fake_home = tmp_path / "home"
    (fake_home / ".ssh").mkdir(parents=True)
    (fake_home / ".aws").mkdir(parents=True)
    (fake_home / ".config" / "agateon").mkdir(parents=True)
    (fake_home / ".local" / "share" / "opencode").mkdir(parents=True)
    (fake_home / ".config" / "opencode").mkdir(parents=True)
    (fake_home / ".ssh" / "id_ed25519").write_text("SECRET", encoding="utf-8")
    (fake_home / ".aws" / "credentials").write_text("SECRET", encoding="utf-8")
    (fake_home / ".config" / "agateon" / "config.toml").write_text("SECRET", encoding="utf-8")
    auth_file = fake_home / ".local" / "share" / "opencode" / "auth.json"
    cfg_file = fake_home / ".config" / "opencode" / "opencode.json"
    auth_file.write_text('{"key":"ok"}', encoding="utf-8")
    cfg_file.write_text('{"model":"default"}', encoding="utf-8")

    mounts = adapter.minimal_credential_mounts(fake_home)
    assert str(auth_file.resolve()) in mounts
    assert str(cfg_file.resolve()) in mounts
    rel_mounts = [Path(m).relative_to(fake_home.resolve()).as_posix() for m in mounts]
    assert all(
        not rel.startswith((".ssh", ".aws", ".gnupg", ".config/agateon")) for rel in rel_mounts
    )

    argv = adapter.build_command(
        AttemptRequest(prompt="Fix rate limit", working_dir=str(tmp_path), tier="deep")
    )
    assert argv == [
        str(fake_bin),
        "run",
        "--format",
        "json",
        "--model",
        "anthropic/claude-sonnet-4",
        "Fix rate limit",
    ]

    # CmdStream JSON-line parsing
    assert parse_opencode_json_line("   ") is None
    ev_step = adapter.parse_stream_line('{"type":"step_start","part":{"reason":"init"}}')
    assert ev_step is not None and ev_step.kind == "lifecycle"
    ev_tool = adapter.parse_stream_line(
        '{"type":"tool_use","part":{"tool":"edit","state":{"status":"completed"}}}'
    )
    assert ev_tool is not None and ev_tool.kind == "tool_call" and "edit" in ev_tool.summary
    ev_text = adapter.parse_stream_line('{"type":"text","part":{"text":"All done"}}')
    assert ev_text is not None and ev_text.kind == "assistant_text" and ev_text.summary == "All done"
    ev_err = adapter.parse_stream_line('{"type":"error","error":{"message":"rate limited"}}')
    assert ev_err is not None and ev_err.kind == "error" and "rate limited" in ev_err.summary
    ev_raw = adapter.parse_stream_line("plain log line")
    assert ev_raw is not None and ev_raw.kind == "raw_output"


def test_deterministic_script_harness_stub_contract_and_execution(tmp_path: Path) -> None:
    stub = DeterministicScriptHarness(writes={"out/result.txt": "hello\n"})
    assert isinstance(stub, HarnessAdapter)
    assert stub.IS_REAL_HARNESS is False
    assert "CANNOT replace real Harness" in TESTING_ONLY_NOTICE
    assert stub.testing_only_notice == TESTING_ONLY_NOTICE

    caps = stub.probe_capabilities()
    assert caps.available is True
    assert "stub" in caps.version

    # Execute in tmp_path and parse emitted JSON stream
    req = AttemptRequest(prompt="run stub", working_dir=str(tmp_path))
    cmd = stub.build_command(req)
    proc = subprocess.run(cmd, cwd=tmp_path, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    assert (tmp_path / "out" / "result.txt").read_text(encoding="utf-8") == "hello\n"
    events = [stub.parse_stream_line(line) for line in proc.stdout.splitlines()]
    non_null = [e for e in events if e is not None]
    assert [e.kind for e in non_null] == ["lifecycle", "tool_call", "assistant_text", "lifecycle"]

    # read_only=True must not write files
    ro_dir = tmp_path / "ro"
    ro_dir.mkdir()
    ro_cmd = stub.build_command(
        AttemptRequest(prompt="read only", working_dir=str(ro_dir), read_only=True)
    )
    ro_proc = subprocess.run(ro_cmd, cwd=ro_dir, capture_output=True, text=True, check=False)
    assert ro_proc.returncode == 0
    assert not (ro_dir / "out" / "result.txt").exists()


def test_skill_supply_chain_verification_rejects_tampering_revoked_and_unsafe_scripts(
    tmp_path: Path,
) -> None:
    pkg, skill_file = _make_skill_file(tmp_path, name="safe-skill", scripts=False)
    assert verify_skill_package(pkg, skill_file, sandbox_status=SandboxStatus.PASS) == pkg.sha256

    # Tampered file triggers SHA-256 mismatch
    skill_file.write_text("tampered content", encoding="utf-8")
    with pytest.raises(SkillSupplyChainError, match="SHA-256 mismatch"):
        verify_skill_package(pkg, skill_file)

    # Revoked skill is rejected
    revoked_pkg, revoked_file = _make_skill_file(
        tmp_path, name="revoked-skill", lifecycle=SkillLifecycle.REVOKED
    )
    with pytest.raises(SkillSupplyChainError, match="REVOKED"):
        verify_skill_package(revoked_pkg, revoked_file)

    # Executable third-party skill scripts blocked unless sandbox_status == PASS
    script_pkg, script_file = _make_skill_file(tmp_path, name="script-skill", scripts=True)
    assert verify_skill_package(script_pkg, script_file, sandbox_status=SandboxStatus.PASS)
    with pytest.raises(SkillSupplyChainError, match="BLOCKED"):
        verify_skill_package(script_pkg, script_file, sandbox_status=SandboxStatus.DEGRADED)

    # Path traversal skill name rejected
    bad_pkg = SkillPackage(
        skill_id="sk-bad",
        name="../escape",
        source_uri="https://example.org/bad",
        pinned_version="1.0.0",
        sha256=script_pkg.sha256,
    )
    with pytest.raises(SkillSupplyChainError, match="path traversal"):
        verify_skill_package(bad_pkg, script_file)


def test_skill_provisioner_injects_and_strips_with_zero_source_pollution(tmp_path: Path) -> None:
    source_dir = tmp_path / "project"
    staging_root = tmp_path / "staging"
    skill_store = tmp_path / "skill_store"
    source_dir.mkdir()
    skill_store.mkdir()
    (source_dir / "main.py").write_text("VALUE = 1\n", encoding="utf-8")

    pkg, skill_file = _make_skill_file(skill_store, name="clean-audit")
    iso = StagedWorkspaceIsolator(staging_root=staging_root)
    ws: IsolatedWorkspace = iso.prepare(source_dir, "run-skill-01")

    provisioner = SkillProvisioner()
    manifest = provisioner.inject_into_workspace(
        ws,
        [(pkg, skill_file)],
        sandbox_status=SandboxStatus.PASS,
    )

    injected_md = Path(ws.working_dir) / ".agents" / "skills" / "clean-audit" / "SKILL.md"
    assert injected_md.is_file()
    assert manifest.injected_hashes == (pkg.sha256,)
    assert not (source_dir / ".agents").exists()

    # Simulate worker editing project file inside isolated workspace
    (Path(ws.working_dir) / "main.py").write_text("VALUE = 2\n", encoding="utf-8")

    # Controlled write-back strips .agents/skills/ automatically -> zero pollution in source_dir
    wb = iso.write_back(ws, strip_paths=list(manifest.strip_paths))
    assert wb.applied is True
    assert (source_dir / "main.py").read_text(encoding="utf-8") == "VALUE = 2\n"
    assert not (source_dir / ".agents").exists()

    # Explicit strip also cleans isolated workspace to zero residue
    removed = provisioner.strip_injected_skills(ws, manifest)
    assert removed == [".agents/skills/clean-audit"]
    assert not (Path(ws.working_dir) / ".agents").exists()

    iso.cleanup(ws)


def test_t005_modules_obey_strict_hexagonal_import_boundaries() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    checks = [
        (
            repo_root / "src" / "agateon" / "adapters",
            ("agateon.storage", "agateon.isolation", "agateon.control"),
        ),
        (
            repo_root / "src" / "agateon" / "control",
            ("agateon.storage", "agateon.isolation", "agateon.adapters"),
        ),
    ]
    for directory, forbidden in checks:
        for py_file in sorted(directory.glob("*.py")):
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        assert not alias.name.startswith(forbidden), (py_file, alias.name)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    assert not node.module.startswith(forbidden), (py_file, node.module)
