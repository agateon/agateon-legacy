"""Agateon v0.9.0 Deterministic MockHarnessAdapter for Fault Injection & Recovery Tests."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Callable

from agate.adapters.base import (
    AdapterCapabilities,
    CancelResult,
    ExecutionAdapter,
    ExecutionOutcome,
    LaunchHandle,
    PollStatus,
)
from agate.core.models import DispatchContract
from agate.runtime.store import utc_now_iso


@dataclass
class MockBehavior:
    """Programmable behavior for one candidate or attempt in MockHarnessAdapter."""

    poll_state: str = "EXITED"
    exit_code: int | None = 0
    failure_class: str | None = None
    write_files: dict[str, str] = field(default_factory=dict)
    raise_on_launch: Exception | None = None
    supports_cancel: bool = True
    cancel_succeeds: bool = True
    custom_hook: Callable[[DispatchContract, str], None] | None = None


class MockHarnessAdapter(ExecutionAdapter):
    """Deterministic in-memory adapter tracking launch/poll/collect/cancel counts."""

    def __init__(
        self,
        name: str = "mock",
        default_behavior: MockBehavior | None = None,
        supports_cancel: bool = True,
    ) -> None:
        self.name = name
        self._default_behavior = default_behavior or MockBehavior()
        self._candidate_behaviors: dict[str, list[MockBehavior]] = {}
        self._active_runs: dict[str, tuple[DispatchContract, str, MockBehavior]] = {}
        self._cancelled_refs: set[str] = set()
        self._supports_cancel = supports_cancel
        self.launch_count: int = 0
        self.poll_count: int = 0
        self.collect_count: int = 0
        self.cancel_count: int = 0
        self.launched_candidates: list[str] = []

    def enqueue_candidate_behavior(self, candidate_id: str, behavior: MockBehavior) -> None:
        self._candidate_behaviors.setdefault(candidate_id, []).append(behavior)

    def _next_behavior(self, candidate_id: str) -> MockBehavior:
        queue = self._candidate_behaviors.get(candidate_id)
        if queue:
            return queue.pop(0)
        return self._default_behavior

    def discover_capabilities(self) -> AdapterCapabilities:
        return AdapterCapabilities(
            supports_cancel=self._supports_cancel,
            supports_reconcile_by_ref=True,
            supports_timeout=True,
            supports_structured_exit=True,
            supports_model_override=True,
            isolation_mode="worktree",
        )

    def launch(
        self,
        contract: DispatchContract,
        context_view_path: str,
        workdir: str,
        timeout_seconds: int = 120,
    ) -> LaunchHandle:
        _ = (context_view_path, timeout_seconds)
        behavior = self._next_behavior(contract.candidate_id)
        self.launch_count += 1
        self.launched_candidates.append(contract.candidate_id)
        if behavior.raise_on_launch is not None:
            raise behavior.raise_on_launch

        os.makedirs(workdir, exist_ok=True)
        for rel_path, content in behavior.write_files.items():
            target = os.path.join(workdir, rel_path)
            parent = os.path.dirname(target)
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(target, "w", encoding="utf-8") as fh:
                fh.write(content)

        if behavior.custom_hook is not None:
            behavior.custom_hook(contract, workdir)

        ext_ref = f"mock_ref_{contract.dispatch_id}_{self.launch_count}"
        self._active_runs[ext_ref] = (contract, workdir, behavior)
        return LaunchHandle(external_ref=ext_ref, started_at=utc_now_iso())

    def poll(self, external_ref: str) -> PollStatus:
        self.poll_count += 1
        if external_ref in self._cancelled_refs:
            return PollStatus(state="EXITED", exit_code=-15, error_signal="SIGTERM")
        entry = self._active_runs.get(external_ref)
        if entry is None:
            return PollStatus(state="UNKNOWN", exit_code=None, error_signal="unknown_external_ref")
        _, _, behavior = entry
        return PollStatus(
            state=behavior.poll_state,
            exit_code=behavior.exit_code,
            error_signal=behavior.failure_class,
        )

    def collect(self, external_ref: str, workdir: str) -> ExecutionOutcome:
        self.collect_count += 1
        entry = self._active_runs.get(external_ref)
        os.makedirs(workdir, exist_ok=True)
        stdout_path = os.path.join(workdir, f".{external_ref}.stdout.log")
        stderr_path = os.path.join(workdir, f".{external_ref}.stderr.log")

        if entry is None:
            # Simulates recovery after restart when artifacts already landed on disk
            found_artifacts: list[str] = []
            for root, _dirs, files in os.walk(workdir):
                for fn in files:
                    if fn.startswith(".") and fn.endswith(".log"):
                        continue
                    rel = os.path.relpath(os.path.join(root, fn), workdir).replace("\\", "/")
                    found_artifacts.append(rel)
            with open(stdout_path, "w", encoding="utf-8") as fh:
                fh.write("recovered from disk artifacts\n")
            with open(stderr_path, "w", encoding="utf-8") as fh:
                fh.write("")
            return ExecutionOutcome(
                exit_code=0 if found_artifacts else None,
                stdout_path=stdout_path,
                stderr_path=stderr_path,
                artifacts=sorted(found_artifacts),
                failure_class=None if found_artifacts else "no_parseable_output",
            )

        contract, _, behavior = entry
        with open(stdout_path, "w", encoding="utf-8") as fh:
            fh.write(f"mock execution for {contract.dispatch_id}\n")
        with open(stderr_path, "w", encoding="utf-8") as fh:
            if behavior.failure_class:
                fh.write(f"error: {behavior.failure_class}\n")
            else:
                fh.write("")

        artifacts = sorted(behavior.write_files.keys())
        return ExecutionOutcome(
            exit_code=behavior.exit_code,
            stdout_path=stdout_path,
            stderr_path=stderr_path,
            artifacts=artifacts,
            failure_class=behavior.failure_class,
        )

    def cancel(self, external_ref: str) -> CancelResult:
        self.cancel_count += 1
        if not self._supports_cancel:
            return CancelResult(cancelled=False, detail="cancel not supported by adapter")
        entry = self._active_runs.get(external_ref)
        if entry is not None and not entry[2].cancel_succeeds:
            return CancelResult(cancelled=False, detail="cancel refused by mock behavior")
        self._cancelled_refs.add(external_ref)
        return CancelResult(cancelled=True, detail=f"cancelled {external_ref}")
