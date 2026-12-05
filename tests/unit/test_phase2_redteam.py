"""Phase 2 red-team regression tests (T998).

Covers P1 security & contract invariants discovered during the T998 diff audit
(`git diff 59dd433e...HEAD`):
1. DSH CmdStream `result`/`exit`/`done` events with error/failed/timeout status
   (even without numeric `exit_code` or `isError`) MUST be classified as `error`
   rather than silently treated as clean `exit_code=0`.
2. `DshAdapter.prepare_skills` MUST fail closed and reject `SkillLifecycle.REVOKED`
   skills before writing any context file into the isolated workspace.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from agateon.adapters import DshAdapter
from agateon.domain.models import IsolatedWorkspace, SkillLifecycle, SkillPackage


def test_dsh_cmdstream_failed_result_status_without_exit_code_is_error() -> None:
    adapter = DshAdapter()
    for status in ("error", "failed", "failure", "fatal", "timeout"):
        line = f'{{"type":"result","status":"{status}","reason":"upstream {status}"}}'
        ev = adapter.parse_stream_line(line)
        assert ev is not None
        assert ev.kind == "error", f"Expected error for status={status}, got {ev}"
        summary = adapter.analyze_stream([line])
        assert summary["has_error"] is True
        assert summary["liveness_status"] == "exited_error"


def test_dsh_prepare_skills_rejects_revoked_skill_fail_closed(tmp_path: Path) -> None:
    ws_dir = tmp_path / "ws"
    src_dir = tmp_path / "src"
    ws_dir.mkdir()
    src_dir.mkdir()
    ws = IsolatedWorkspace(
        kind="staged_cow",
        run_id="run-rt-p2",
        source_dir=str(src_dir),
        working_dir=str(ws_dir),
    )
    revoked_skill = SkillPackage(
        skill_id="sk-revoked-dsh",
        name="revoked-tool",
        source_uri="https://skills.example.org/revoked-tool@1.0.0",
        pinned_version="1.0.0",
        sha256="b" * 64,
        lifecycle_state=SkillLifecycle.REVOKED,
    )
    adapter = DshAdapter(prefer_context_file_fallback=True)
    with pytest.raises(ValueError, match="REVOKED"):
        adapter.prepare_skills([revoked_skill], ws)
    assert not (ws_dir / ".agents" / "dsh-skills-context.md").exists()
