"""Agateon v0.9.0 Pluggable Harness Execution & Observation Adapters."""

from __future__ import annotations

from agate.adapters.base import (
    AdapterCapabilities,
    CancelResult,
    ExecutionAdapter,
    ExecutionOutcome,
    LaunchHandle,
    PollStatus,
)
from agate.adapters.cli_harnesses import (
    ClaudeCodeAdapter,
    CodexCliAdapter,
    OpenCodeAdapter,
    classify_cli_harness_output,
)
from agate.adapters.cmdstream import CmdStreamObserver, CmdStreamRecord
from agate.adapters.dsh import (
    DshAdapter,
    DshCordisContractError,
    build_dsh_acp_command,
    validate_dsh_cordis_preset_rows,
)
from agate.adapters.mock import MockBehavior, MockHarnessAdapter
from agate.adapters.subprocess_cli import SubprocessCliAdapter

__all__ = [
    "AdapterCapabilities",
    "CancelResult",
    "ClaudeCodeAdapter",
    "CmdStreamObserver",
    "CmdStreamRecord",
    "CodexCliAdapter",
    "DshAdapter",
    "DshCordisContractError",
    "ExecutionAdapter",
    "ExecutionOutcome",
    "LaunchHandle",
    "MockBehavior",
    "MockHarnessAdapter",
    "OpenCodeAdapter",
    "PollStatus",
    "SubprocessCliAdapter",
    "build_dsh_acp_command",
    "classify_cli_harness_output",
    "validate_dsh_cordis_preset_rows",
]
