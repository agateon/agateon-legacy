"""DeterministicScriptHarness — control-plane automated testing stub ONLY.

IMPORTANT:
This adapter is strictly for deterministic automated tests of the Agateon control plane
(L1/L2 unit & integration tests). It CANNOT replace real Harness (e.g., OpenCode) L3
end-to-end verification.

Strict hexagonal boundary:
- Only imports stdlib, `agateon.domain`, and `agateon.adapters.cmdstream`.
"""

from __future__ import annotations

import json
import sys
from typing import Any

from agateon.adapters.cmdstream import parse_opencode_json_line
from agateon.domain.models import (
    AttemptRequest,
    CmdStreamEvent,
    HarnessCapabilities,
    IsolatedWorkspace,
    SkillPackage,
)

TESTING_ONLY_NOTICE = (
    "DeterministicScriptHarness is a control-plane automated testing stub ONLY "
    "and CANNOT replace real Harness (OpenCode) L3 end-to-end verification."
)


class DeterministicScriptHarness:
    """Deterministic Python-scripted Harness stub for control-plane L1/L2 testing."""

    harness_id: str = "script_harness"
    IS_REAL_HARNESS: bool = False
    testing_only_notice: str = TESTING_ONLY_NOTICE

    def __init__(
        self,
        *,
        writes: dict[str, str] | None = None,
        exit_code: int = 0,
        python_bin: str | None = None,
    ) -> None:
        """Configure deterministic relative file writes and exit code for test runs."""
        self._writes: dict[str, str] = dict(writes or {})
        self._exit_code = exit_code
        self._python_bin = python_bin or sys.executable

    def probe_capabilities(self) -> HarnessCapabilities:
        return HarnessCapabilities(
            harness_id=self.harness_id,
            available=True,
            version="stub-testing-only-1.0",
            supports_json_stream=True,
            supports_worktree=True,
            supports_os_sandbox=True,
            supports_skill_dir=True,
            tiers=("fast", "standard", "deep"),
        )

    def prepare_skills(self, skills: list[SkillPackage], ws: IsolatedWorkspace) -> list[str]:
        if not skills:
            return []
        return [".agents/skills"]

    def build_command(self, request: AttemptRequest) -> list[str]:
        """Build a deterministic Python command that emits OpenCode-compatible JSON lines."""
        if not request.prompt.strip():
            raise ValueError("AttemptRequest.prompt must not be empty")

        payload: dict[str, Any] = {
            "prompt": request.prompt,
            "writes": {} if request.read_only else self._writes,
            "exit_code": self._exit_code,
            "notice": TESTING_ONLY_NOTICE,
        }
        script = (
            "import json, pathlib, sys\n"
            "cfg = json.loads(sys.argv[1])\n"
            "print(json.dumps({'type': 'step_start', 'part': {'reason': cfg['notice']}}))\n"
            "for rel, content in cfg['writes'].items():\n"
            "    p = pathlib.Path(rel)\n"
            "    p.parent.mkdir(parents=True, exist_ok=True)\n"
            "    p.write_text(content, encoding='utf-8')\n"
            "    print(json.dumps({'type': 'tool_use', 'part': {'tool': 'write', "
            "'state': {'status': f'wrote {rel}'}}}))\n"
            "print(json.dumps({'type': 'text', 'part': {'text': f'stub completed: {cfg[\"prompt\"]}'}}))\n"
            "print(json.dumps({'type': 'step_finish', 'part': {'reason': 'stop'}}))\n"
            "sys.exit(int(cfg['exit_code']))\n"
        )
        return [self._python_bin, "-c", script, json.dumps(payload)]

    def parse_stream_line(self, line: str) -> CmdStreamEvent | None:
        return parse_opencode_json_line(line)
