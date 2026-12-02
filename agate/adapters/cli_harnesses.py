"""Agateon v0.9.0 M3 Claude Code, Codex, and OpenCode ExecutionAdapters (TAG0054 Wave 1).

Aligns external coding CLI harnesses with the unified `ExecutionAdapter` contract and
structured stdout/stderr failure classification (`rate_limited_candidate`,
`quota_exhausted`, `harness_unavailable`, `infra_error`, `no_parseable_output`,
`execution_error`).
"""

from __future__ import annotations

import os
from typing import Any

from agate.adapters.base import AdapterCapabilities, ExecutionOutcome
from agate.adapters.subprocess_cli import SubprocessCliAdapter
from agate.core.models import DispatchContract

_AUTH_OR_INFRA_SIGNALS: tuple[str, ...] = (
    "turn.failed",
    "providerautherror",
    "authenticationerror",
    "not logged in",
    "invalid api key",
    "econnrefused",
    "enotfound",
    "502",
    "503",
)


def _has_structured_error_marker(harness_kind: str, compact_lower: str) -> str | None:
    if harness_kind == "claude_code":
        if '"is_error":true' in compact_lower or '"stop_reason":"error"' in compact_lower:
            return "infra_error"
    elif harness_kind == "codex":
        if '"type":"error"' in compact_lower:
            return "infra_error"
    elif harness_kind == "opencode" and '"type":"error"' in compact_lower:
        return "no_parseable_output"
    return None


def classify_cli_harness_output(
    harness_kind: str,
    exit_code: int | None,
    stdout_text: str,
    stderr_text: str,
) -> str | None:
    """Classify structured CLI output across Claude Code, Codex, and OpenCode.

    When `exit_code == 0`, NEVER run bare substring scans (like "429" or "502") on
    normal stdout prose; only fail if an explicit structured error marker is present.
    """
    combined = (stdout_text + "\n" + stderr_text).lower()
    compact = combined.replace(" ", "")
    structured_err = _has_structured_error_marker(harness_kind, compact)

    if exit_code == 0 and structured_err is None:
        return None

    if "429" in combined or "rate_limit" in combined or "model_cooldown" in combined:
        return "rate_limited_candidate"
    if (
        "quota_exhausted" in combined
        or "gousagelimiterror" in combined
        or "insufficient_quota" in combined
        or "credit balance is too low" in combined
    ):
        return "quota_exhausted"
    if "harness_unavailable" in combined or "connection refused" in combined:
        return "harness_unavailable"
    if any(sig in combined for sig in _AUTH_OR_INFRA_SIGNALS):
        return "infra_error"
    if structured_err is not None:
        return structured_err
    if exit_code is not None and exit_code != 0:
        return "execution_error"
    return None


class _BaseExternalCliHarnessAdapter(SubprocessCliAdapter):
    """Shared base for external coding CLI adapters with structured output classification."""

    harness_kind: str = "generic_cli"

    def discover_capabilities(self) -> AdapterCapabilities:
        return AdapterCapabilities(
            supports_cancel=True,
            supports_reconcile_by_ref=True,
            supports_timeout=True,
            supports_structured_exit=True,
            supports_model_override=True,
            isolation_mode="worktree",
        )

    def collect(self, external_ref: str, workdir: str) -> ExecutionOutcome:
        base_out = super().collect(external_ref, workdir)
        if base_out.failure_class == "timeout":
            return base_out

        stdout_text = ""
        if base_out.stdout_path and os.path.isfile(base_out.stdout_path):
            with open(base_out.stdout_path, encoding="utf-8", errors="replace") as fh:
                stdout_text = fh.read()
        stderr_text = ""
        if base_out.stderr_path and os.path.isfile(base_out.stderr_path):
            with open(base_out.stderr_path, encoding="utf-8", errors="replace") as fh:
                stderr_text = fh.read()

        classified = classify_cli_harness_output(
            self.harness_kind,
            base_out.exit_code,
            stdout_text,
            stderr_text,
        )
        return ExecutionOutcome(
            exit_code=base_out.exit_code,
            stdout_path=base_out.stdout_path,
            stderr_path=base_out.stderr_path,
            artifacts=base_out.artifacts,
            failure_class=classified,
            detail=(stderr_text or stdout_text).strip()[:300],
        )


class ClaudeCodeAdapter(_BaseExternalCliHarnessAdapter):
    """ExecutionAdapter for Anthropic Claude Code CLI (`claude -p --output-format stream-json`)."""

    harness_kind = "claude_code"

    def __init__(
        self,
        name: str = "claude_code",
        executable: str = "claude",
        model: str | None = None,
        custom_command_builder: Any = None,
    ) -> None:
        self.executable = executable
        self.model = model
        builder = custom_command_builder or self._default_cmd
        super().__init__(name=name, command_builder=builder)

    def _default_cmd(self, contract: DispatchContract, context_view_path: str, _workdir: str) -> list[str]:
        cmd = [
            self.executable,
            "-p",
            f"Execute Agateon Dispatch {contract.dispatch_id} per {context_view_path}",
            "--output-format",
            "stream-json",
        ]
        if self.model:
            cmd.extend(["--model", self.model])
        return cmd


class CodexCliAdapter(_BaseExternalCliHarnessAdapter):
    """ExecutionAdapter for OpenAI Codex CLI (`codex exec --json -s workspace-write`)."""

    harness_kind = "codex"

    def __init__(
        self,
        name: str = "codex",
        executable: str = "codex",
        model: str | None = None,
        custom_command_builder: Any = None,
    ) -> None:
        self.executable = executable
        self.model = model
        builder = custom_command_builder or self._default_cmd
        super().__init__(name=name, command_builder=builder)

    def _default_cmd(self, contract: DispatchContract, context_view_path: str, _workdir: str) -> list[str]:
        cmd = [
            self.executable,
            "exec",
            "--json",
            "-s",
            "workspace-write",
            f"Execute Agateon Dispatch {contract.dispatch_id} per {context_view_path}",
        ]
        if self.model:
            cmd.extend(["-m", self.model])
        return cmd


class OpenCodeAdapter(_BaseExternalCliHarnessAdapter):
    """ExecutionAdapter for OpenCode CLI (`opencode run --format json`)."""

    harness_kind = "opencode"

    def __init__(
        self,
        name: str = "opencode",
        executable: str = "opencode",
        model: str | None = None,
        custom_command_builder: Any = None,
    ) -> None:
        self.executable = executable
        self.model = model
        builder = custom_command_builder or self._default_cmd
        super().__init__(name=name, command_builder=builder)

    def _default_cmd(self, contract: DispatchContract, context_view_path: str, _workdir: str) -> list[str]:
        cmd = [
            self.executable,
            "run",
            "--format",
            "json",
            f"Execute Agateon Dispatch {contract.dispatch_id} per {context_view_path}",
        ]
        if self.model:
            cmd.extend(["--model", self.model])
        return cmd
