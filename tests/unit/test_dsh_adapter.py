"""Contract tests for T106a (G2-C5): DshAdapter capability probing, tier routing, and skill provisioning."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest

from agateon.adapters import DshAdapter
from agateon.adapters import dsh as dsh_mod
from agateon.domain.models import (
    AttemptRequest,
    IsolatedWorkspace,
    SkillLifecycle,
    SkillPackage,
)
from agateon.isolation.workspace import StagedWorkspaceIsolator
from agateon.plugins.protocols import HarnessAdapter


@pytest.mark.contract("G2-C5")
def test_dsh_adapter_missing_binary_honestly_reports_unavailable(tmp_path: Path) -> None:
    adapter = DshAdapter(binary_path=str(tmp_path / "missing-dsh"))
    assert isinstance(adapter, HarnessAdapter)
    assert adapter.harness_id == "dsh"
    assert adapter.IS_REAL_HARNESS is True

    caps = adapter.probe_capabilities()
    assert caps.harness_id == "dsh"
    assert caps.available is False
    assert caps.version == ""
    assert caps.supports_json_stream is False
    assert caps.supports_skill_dir is False
    assert caps.supports_worktree is False
    assert caps.supports_os_sandbox is False
    assert caps.tiers == ("fast", "standard", "deep")


@pytest.mark.contract("G2-C5")
def test_dsh_adapter_capability_probe_and_minimal_credential_mounts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_bin = tmp_path / "dsh"
    fake_bin.write_text("#!/bin/sh\n", encoding="utf-8")

    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        if cmd[1:] == ["--version"]:
            return subprocess.CompletedProcess(cmd, 0, stdout="dsh 0.4.2\n", stderr="")
        if cmd[1:] == ["run", "--help"]:
            return subprocess.CompletedProcess(
                cmd,
                0,
                stdout=(
                    "Usage: dsh run --output-format json --tier <fast|standard|deep> "
                    "--skill-dir .agents/skills --sandbox\n"
                ),
                stderr="",
            )
        return subprocess.CompletedProcess(cmd, 0, stdout="dsh help\n", stderr="")

    monkeypatch.setattr(dsh_mod.subprocess, "run", fake_run)

    adapter = DshAdapter(binary_path=str(fake_bin))
    caps = adapter.probe_capabilities()
    assert caps.available is True
    assert caps.version == "dsh 0.4.2"
    assert caps.supports_json_stream is True
    assert caps.supports_skill_dir is True
    assert caps.supports_os_sandbox is True
    assert caps.supports_worktree is False

    # Minimal credential mounts include only DSH config/auth, never host secrets.
    fake_home = tmp_path / "home"
    (fake_home / ".ssh").mkdir(parents=True)
    (fake_home / ".aws").mkdir(parents=True)
    (fake_home / ".config" / "agateon").mkdir(parents=True)
    (fake_home / ".config" / "dsh").mkdir(parents=True)
    (fake_home / ".ssh" / "id_ed25519").write_text("SECRET", encoding="utf-8")
    (fake_home / ".aws" / "credentials").write_text("SECRET", encoding="utf-8")
    (fake_home / ".config" / "agateon" / "config.toml").write_text("SECRET", encoding="utf-8")
    dsh_cfg = fake_home / ".config" / "dsh" / "config.json"
    dsh_cfg.write_text('{"api":"ok"}', encoding="utf-8")

    mounts = adapter.minimal_credential_mounts(fake_home)
    assert str(dsh_cfg.resolve()) in mounts
    rel_mounts = [Path(m).relative_to(fake_home.resolve()).as_posix() for m in mounts]
    assert all(
        not rel.startswith((".ssh", ".aws", ".gnupg", ".config/agateon")) for rel in rel_mounts
    )


@pytest.mark.contract("G2-C5")
def test_dsh_adapter_behavioral_tier_routing_differences_and_validation(tmp_path: Path) -> None:
    fake_bin = tmp_path / "dsh"
    fake_bin.write_text("#!/bin/sh\n", encoding="utf-8")
    adapter = DshAdapter(binary_path=str(fake_bin))

    fast_cmd = adapter.build_command(
        AttemptRequest(prompt="Summarize diff", working_dir=str(tmp_path), tier="fast")
    )
    std_cmd = adapter.build_command(
        AttemptRequest(prompt="Implement feature", working_dir=str(tmp_path), tier="standard")
    )
    deep_cmd = adapter.build_command(
        AttemptRequest(
            prompt="Audit security",
            working_dir=str(tmp_path),
            tier="deep",
            read_only=True,
            output_schema={"type": "object"},
        )
    )

    # Anti-fake-knob: fast / standard / deep produce concrete behavioral argv differences.
    assert fast_cmd != std_cmd != deep_cmd
    assert "--tier" in fast_cmd and fast_cmd[fast_cmd.index("--tier") + 1] == "fast"
    assert fast_cmd[fast_cmd.index("--max-turns") + 1] == "4"
    assert fast_cmd[fast_cmd.index("--reasoning-effort") + 1] == "low"

    assert std_cmd[std_cmd.index("--tier") + 1] == "standard"
    assert std_cmd[std_cmd.index("--max-turns") + 1] == "12"
    assert std_cmd[std_cmd.index("--reasoning-effort") + 1] == "medium"

    assert deep_cmd[deep_cmd.index("--tier") + 1] == "deep"
    assert deep_cmd[deep_cmd.index("--model") + 1] == "deepseek-reasoner"
    assert deep_cmd[deep_cmd.index("--max-turns") + 1] == "24"
    assert deep_cmd[deep_cmd.index("--reasoning-effort") + 1] == "high"
    assert "--read-only" in deep_cmd
    assert "--output-schema" in deep_cmd

    # Unknown tier or empty prompt MUST fail closed.
    with pytest.raises(ValueError, match="Unsupported DSH tier"):
        adapter.build_command(
            AttemptRequest(prompt="Run", working_dir=str(tmp_path), tier="ultra-fake")
        )
    with pytest.raises(ValueError, match="must not be empty"):
        adapter.build_command(AttemptRequest(prompt="   ", working_dir=str(tmp_path)))


@pytest.mark.contract("G2-C5")
def test_dsh_adapter_zero_pollution_skill_context_provisioning(tmp_path: Path) -> None:
    source_dir = tmp_path / "project"
    staging_root = tmp_path / "staging"
    source_dir.mkdir()
    (source_dir / "app.py").write_text("X = 1\n", encoding="utf-8")

    isolator = StagedWorkspaceIsolator(staging_root=staging_root)
    ws: IsolatedWorkspace = isolator.prepare(source_dir, "run-dsh-skill")

    adapter = DshAdapter(prefer_context_file_fallback=True)
    assert adapter.prepare_skills([], ws) == []

    skill = SkillPackage(
        skill_id="sk-dsh-1",
        name="python-audit",
        source_uri="https://skills.example.org/python-audit@1.0.0",
        pinned_version="1.0.0",
        sha256="a" * 64,
        declared_permissions={"scripts": False, "network": False},
        lifecycle_state=SkillLifecycle.VERIFIED,
    )
    strip_paths = adapter.prepare_skills([skill], ws)
    assert ".agents/skills" in strip_paths
    assert ".agents/dsh-skills-context.md" in strip_paths

    ctx_file = Path(ws.working_dir) / ".agents" / "dsh-skills-context.md"
    assert ctx_file.is_file()
    assert "python-audit" in ctx_file.read_text(encoding="utf-8")
    assert not (source_dir / ".agents").exists()

    # Controlled write-back strips ephemeral skill context cleanly -> zero pollution in source_dir.
    (Path(ws.working_dir) / "app.py").write_text("X = 2\n", encoding="utf-8")
    wb = isolator.write_back(ws, strip_paths=strip_paths)
    assert wb.applied is True
    assert (source_dir / "app.py").read_text(encoding="utf-8") == "X = 2\n"
    assert not (source_dir / ".agents").exists()
    isolator.cleanup(ws)


@pytest.mark.contract("G2-C5")
def test_dsh_cmdstream_normal_output_exit_signal_and_optional_usage() -> None:
    adapter = DshAdapter()

    # Stream WITH usage and clean exit_code=0
    lines_with_usage = [
        '{"type":"session_start","status":"started"}',
        '{"type":"tool_use","tool":"read_file","status":"completed"}',
        '{"type":"tool_result","tool":"read_file","output":"ok"}',
        '{"type":"message","message":{"role":"assistant","isError":false,"content":[{"type":"text","text":"Patched module."}]}}',
        '{"type":"result","exit_code":0,"status":"ok","usage":{"input_tokens":120,"output_tokens":45}}',
    ]
    parsed = [adapter.parse_stream_line(line) for line in lines_with_usage]
    assert [ev.kind for ev in parsed if ev is not None] == [
        "lifecycle",
        "tool_call",
        "tool_result",
        "assistant_text",
        "lifecycle",
    ]
    summary = adapter.analyze_stream(lines_with_usage)
    assert summary["has_error"] is False
    assert summary["exited"] is True
    assert summary["exit_code"] == 0
    assert summary["stalled"] is False
    assert summary["liveness_status"] == "completed"
    assert summary["usage"] == {
        "status": "available",
        "input_tokens": 120,
        "output_tokens": 45,
        "total_tokens": 165,
    }

    # Stream WITHOUT usage MUST explicitly report usage.status == "unavailable"
    lines_no_usage = [
        '{"type":"assistant_text","text":"Working cleanly"}',
        '{"type":"exit","exitCode":0}',
    ]
    summary_no_usage = adapter.analyze_stream(lines_no_usage)
    assert summary_no_usage["liveness_status"] == "completed"
    assert summary_no_usage["usage"] == {"status": "unavailable"}


@pytest.mark.contract("G2-C5")
def test_dsh_cmdstream_top_level_message_is_error_and_nonzero_exit() -> None:
    adapter = DshAdapter()

    # Top-level message.isError=true MUST be detected as error even when content[0].isError=false
    err_line = (
        '{"type":"message","message":{"isError":true,'
        '"content":[{"type":"text","isError":false,"text":"quota exceeded"}]}}'
    )
    ev = adapter.parse_stream_line(err_line)
    assert ev is not None
    assert ev.kind == "error"
    assert ev.raw_type == "message.isError"
    assert "quota exceeded" in ev.summary

    summary = adapter.analyze_stream([err_line])
    assert summary["has_error"] is True
    assert summary["error_count"] == 1
    assert summary["liveness_status"] == "exited_error"

    # Non-zero exit signal also marks stream as errored
    exit_summary = adapter.analyze_stream(
        [
            '{"type":"assistant_text","text":"attempting build"}',
            '{"type":"exit","exit_code":2,"reason":"compile failed"}',
        ]
    )
    assert exit_summary["has_error"] is True
    assert exit_summary["exit_code"] == 2
    assert exit_summary["liveness_status"] == "exited_error"


@pytest.mark.contract("G2-C5")
def test_dsh_cmdstream_stall_detection_and_malformed_json_tolerance() -> None:
    adapter = DshAdapter()

    # Repeated identical events trigger logical stall detection
    stalled_lines = [
        '{"type":"tool_call","tool":"grep","status":"called"}',
        '{"type":"tool_call","tool":"grep","status":"called"}',
        '{"type":"tool_call","tool":"grep","status":"called"}',
    ]
    stall_summary = adapter.analyze_stream(stalled_lines, stall_threshold=3)
    assert stall_summary["stalled"] is True
    assert stall_summary["max_consecutive_repeats"] == 3
    assert stall_summary["liveness_status"] == "stalled"

    # Malformed JSON, non-dict JSON, and blank lines never crash
    assert adapter.parse_stream_line("   ") is None
    bad_ev = adapter.parse_stream_line("{not valid json")
    assert bad_ev is not None and bad_ev.kind == "raw_output" and bad_ev.raw_type == "text/plain"
    list_ev = adapter.parse_stream_line("[1, 2, 3]")
    assert list_ev is not None and list_ev.kind == "raw_output" and list_ev.raw_type == "list"

    mixed_summary = adapter.analyze_stream(["", "{broken", "[1,2]", '{"type":"text","text":"ok"}'])
    assert mixed_summary["event_count"] == 3
    assert mixed_summary["malformed_count"] == 2
    assert mixed_summary["has_error"] is False
    assert mixed_summary["liveness_status"] == "active"
