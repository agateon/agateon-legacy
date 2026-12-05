"""Unit tests for plugins port protocols and ExtensionRegistry."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from agateon.domain import (
    AttemptRequest,
    CmdStreamEvent,
    Evidence,
    HarnessCapabilities,
    IsolatedWorkspace,
    OutcomeContract,
    SandboxPolicy,
    SandboxProbeReport,
    SandboxStatus,
    SkillPackage,
    WorkspaceDiff,
    WriteBackResult,
)
from agateon.plugins import (
    ExtensionRegistry,
    HarnessAdapter,
    PluginConflictError,
    PluginNotFoundError,
    SandboxBackend,
    StoragePort,
    Verifier,
    WorkspaceIsolator,
)


class _DummyAdapter:
    harness_id = "opencode"

    def probe_capabilities(self) -> HarnessCapabilities:
        return HarnessCapabilities(harness_id=self.harness_id, available=True)

    def prepare_skills(self, skills: list[SkillPackage], ws: IsolatedWorkspace) -> list[str]:
        return []

    def build_command(self, request: AttemptRequest) -> list[str]:
        return ["opencode", "run", request.prompt]

    def parse_stream_line(self, line: str) -> CmdStreamEvent | None:
        return None


class _DummySandbox:
    name = "unshare"

    def probe(self, probe_dir: Path) -> SandboxProbeReport:
        return SandboxProbeReport(
            backend=self.name,
            status=SandboxStatus.PASS,
            fs_isolated=True,
            net_isolated=True,
            positive_controls={"write_isolated": True},
            escape_tests={"orig_workspace_write_blocked": True},
            probed_at="2026-12-05T00:00:00Z",
        )

    def wrap_command(self, cmd: list[str], policy: SandboxPolicy) -> list[str]:
        return cmd


class _DummyIsolator:
    kind = "git_worktree"

    def prepare(self, source_dir: Path, run_id: str) -> IsolatedWorkspace:
        return IsolatedWorkspace(
            kind=self.kind,
            run_id=run_id,
            source_dir=str(source_dir),
            working_dir=str(source_dir),
        )

    def diff_summary(self, ws: IsolatedWorkspace) -> WorkspaceDiff:
        return WorkspaceDiff()

    def write_back(self, ws: IsolatedWorkspace, strip_paths: list[str]) -> WriteBackResult:
        return WriteBackResult(applied=True)

    def cleanup(self, ws: IsolatedWorkspace) -> None:
        return None


class _DummyVerifier:
    verifier_id = "tier1:pytest"

    def run(self, ws: IsolatedWorkspace, contract: OutcomeContract) -> Evidence:
        return Evidence(
            verifier_id=self.verifier_id,
            executed=True,
            exit_code=0,
            duration_ms=1,
            scope_covered=(),
            claims_proven=(),
            uncovered_gaps=(),
        )


class _DummyStorage:
    def append_event(self, goal_id: str, event_type: str, payload: dict[str, Any]) -> str:
        return "0" * 64

    def verify_ledger_chain(self) -> bool:
        return True

    def consume_grant_budget_atomic(
        self,
        grant_id: str,
        token_hmac: str,
        amount: int,
        now_iso: str,
    ) -> bool:
        return True


def test_protocols_runtime_checkable_and_registry_crud() -> None:
    adapter = _DummyAdapter()
    sandbox = _DummySandbox()
    isolator = _DummyIsolator()
    verifier = _DummyVerifier()
    storage = _DummyStorage()

    assert isinstance(adapter, HarnessAdapter)
    assert isinstance(sandbox, SandboxBackend)
    assert isinstance(isolator, WorkspaceIsolator)
    assert isinstance(verifier, Verifier)
    assert isinstance(storage, StoragePort)

    reg = ExtensionRegistry()
    reg.register_adapter(adapter)
    reg.register_sandbox(sandbox)
    reg.register_isolator(isolator)
    reg.register_verifier(verifier)
    reg.set_storage(storage)

    assert reg.get_adapter("opencode") is adapter
    assert reg.get_sandbox("unshare") is sandbox
    assert reg.get_isolator("git_worktree") is isolator
    assert reg.get_verifier("tier1:pytest") is verifier
    assert reg.get_storage() is storage
    assert reg.list_names() == {
        "adapters": ["opencode"],
        "sandboxes": ["unshare"],
        "isolators": ["git_worktree"],
        "verifiers": ["tier1:pytest"],
    }


def test_registry_conflict_and_missing_errors() -> None:
    reg = ExtensionRegistry()
    reg.register_adapter(_DummyAdapter())
    with pytest.raises(PluginConflictError):
        reg.register_adapter(_DummyAdapter())
    reg.register_adapter(_DummyAdapter(), replace=True)

    with pytest.raises(PluginNotFoundError):
        reg.get_adapter("missing")
    with pytest.raises(PluginNotFoundError):
        reg.get_storage()


def test_registry_lifecycle_and_entry_points_discovery() -> None:
    events: list[str] = []
    reg = ExtensionRegistry()
    reg.on_startup(lambda: events.append("start-1"))
    reg.on_startup(lambda: events.append("start-2"))
    reg.on_teardown(lambda: events.append("stop-1"))
    reg.on_teardown(lambda: events.append("stop-2"))

    reg.startup()
    reg.startup()  # idempotent
    reg.teardown()
    reg.teardown()  # idempotent
    assert events == ["start-1", "start-2", "stop-2", "stop-1"]

    class _FakeEP:
        def __init__(self, factory: Any) -> None:
            self._factory = factory

        def load(self) -> Any:
            return self._factory

    def fake_eps(*, group: str) -> list[_FakeEP]:
        if group == "agateon.adapters":
            return [_FakeEP(_DummyAdapter)]
        if group == "agateon.verifiers":
            return [_FakeEP(_DummyVerifier)]
        return []

    loaded = reg.discover_entry_points(entry_points_fn=fake_eps)
    assert loaded == 2
    assert reg.get_adapter("opencode").harness_id == "opencode"
    assert reg.get_verifier("tier1:pytest").verifier_id == "tier1:pytest"
