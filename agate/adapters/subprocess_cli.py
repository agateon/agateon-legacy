"""Agateon v0.9.0 Headless Subprocess CLI ExecutionAdapter (Cross-platform Linux/Windows)."""

from __future__ import annotations

import contextlib
import json
import os
import signal
import subprocess
import sys
import time
from typing import Any, Callable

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


def _classify_failure_from_stderr(exit_code: int | None, stderr_text: str) -> str | None:
    if exit_code == 0:
        return None
    low = stderr_text.lower()
    if "429" in low or "rate_limited" in low or "model_cooldown" in low:
        return "rate_limited_candidate"
    if "quota_exhausted" in low or "gousagelimiterror" in low or "insufficient_quota" in low:
        return "quota_exhausted"
    if "harness_unavailable" in low or "connection refused" in low:
        return "harness_unavailable"
    if "infra_error" in low or "502" in low or "503" in low:
        return "infra_error"
    return "execution_error"


class SubprocessCliAdapter(ExecutionAdapter):
    """Executes real headless CLI subprocesses in the isolated workdir with timeout & recovery."""

    def __init__(
        self,
        name: str = "subprocess_cli",
        command_builder: Callable[[DispatchContract, str, str], list[str]] | None = None,
        default_timeout_seconds: int = 120,
    ) -> None:
        self.name = name
        self._command_builder = command_builder
        self._default_timeout_seconds = default_timeout_seconds
        self._procs: dict[str, subprocess.Popen[bytes]] = {}
        self._meta: dict[str, dict[str, object]] = {}

    def discover_capabilities(self) -> AdapterCapabilities:
        return AdapterCapabilities(
            supports_cancel=True,
            supports_reconcile_by_ref=True,
            supports_timeout=True,
            supports_structured_exit=True,
            supports_model_override=False,
            isolation_mode="worktree",
        )

    def _build_command(
        self,
        contract: DispatchContract,
        context_view_path: str,
        workdir: str,
    ) -> list[str]:
        if self._command_builder is not None:
            return self._command_builder(contract, context_view_path, workdir)
        return [sys.executable, "-c", "pass"]

    def _state_file(self, workdir: str, external_ref: str) -> str:
        safe = external_ref.replace(":", "_").replace("/", "_")
        return os.path.join(workdir, f".agate-subproc-{safe}.json")

    def launch(
        self,
        contract: DispatchContract,
        context_view_path: str,
        workdir: str,
        timeout_seconds: int = 120,
    ) -> LaunchHandle:
        os.makedirs(workdir, exist_ok=True)
        cmd = self._build_command(contract, context_view_path, workdir)
        stdout_path = os.path.join(workdir, f".{contract.dispatch_id}.stdout.log")
        stderr_path = os.path.join(workdir, f".{contract.dispatch_id}.stderr.log")
        started_at = utc_now_iso()

        env = os.environ.copy()
        env["AGATE_DISPATCH_ID"] = contract.dispatch_id
        env["AGATE_TASK_ID"] = contract.task_id
        env["AGATE_WORK_UNIT_ID"] = contract.work_unit_id
        env["AGATE_CANDIDATE_ID"] = contract.candidate_id
        env["AGATE_CONTEXT_VIEW"] = context_view_path

        popen_kwargs: dict[str, Any] = {}
        if os.name == "nt":
            popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        else:
            popen_kwargs["start_new_session"] = True

        out_fh = open(stdout_path, "wb")
        err_fh = open(stderr_path, "wb")
        try:
            proc = subprocess.Popen(
                cmd,
                cwd=workdir,
                stdout=out_fh,
                stderr=err_fh,
                env=env,
                **popen_kwargs,
            )
        except OSError as exc:
            out_fh.close()
            err_fh.close()
            raise RuntimeError(f"launch_fail: 无法启动子进程 {cmd!r}: {exc}") from exc

        ext_ref = f"pid:{proc.pid}:{contract.dispatch_id}"
        eff_timeout = timeout_seconds if timeout_seconds > 0 else self._default_timeout_seconds
        deadline = time.monotonic() + eff_timeout
        self._procs[ext_ref] = proc
        self._meta[ext_ref] = {
            "contract": contract,
            "workdir": workdir,
            "stdout_path": stdout_path,
            "stderr_path": stderr_path,
            "out_fh": out_fh,
            "err_fh": err_fh,
            "deadline": deadline,
            "timed_out": False,
        }
        state_path = self._state_file(workdir, ext_ref)
        with open(state_path, "w", encoding="utf-8") as sf:
            json.dump(
                {
                    "external_ref": ext_ref,
                    "pid": proc.pid,
                    "dispatch_id": contract.dispatch_id,
                    "stdout_path": stdout_path,
                    "stderr_path": stderr_path,
                    "started_at": started_at,
                },
                sf,
            )
        return LaunchHandle(external_ref=ext_ref, started_at=started_at)

    def _close_handles(self, meta: dict[str, object]) -> None:
        for key in ("out_fh", "err_fh"):
            fh = meta.get(key)
            if fh is not None and hasattr(fh, "close"):
                with contextlib.suppress(OSError):
                    fh.close()  # type: ignore[union-attr]

    def poll(self, external_ref: str) -> PollStatus:
        proc = self._procs.get(external_ref)
        meta = self._meta.get(external_ref)
        if proc is None or meta is None:
            return PollStatus(state="UNKNOWN", exit_code=None, error_signal="process_handle_not_in_memory")

        rc = proc.poll()
        if rc is not None:
            self._close_handles(meta)
            return PollStatus(state="EXITED", exit_code=int(rc), error_signal=None)

        deadline = float(meta.get("deadline", 0.0))  # type: ignore[arg-type]
        if deadline and time.monotonic() > deadline:
            meta["timed_out"] = True
            return PollStatus(state="UNRESPONSIVE", exit_code=None, error_signal="timeout")

        return PollStatus(state="RUNNING", exit_code=None, error_signal=None)

    def collect(self, external_ref: str, workdir: str) -> ExecutionOutcome:
        proc = self._procs.get(external_ref)
        meta = self._meta.get(external_ref)
        if proc is not None and meta is not None:
            deadline = float(meta.get("deadline", time.monotonic() + 30.0))  # type: ignore[arg-type]
            remaining = max(0.05, deadline - time.monotonic())
            timed_out = bool(meta.get("timed_out", False))
            if proc.poll() is None and not timed_out:
                try:
                    proc.wait(timeout=remaining)
                except subprocess.TimeoutExpired:
                    timed_out = True
                    meta["timed_out"] = True
            if timed_out and proc.poll() is None:
                self.cancel(external_ref)
            rc = proc.poll()
            self._close_handles(meta)
            stdout_path = str(meta["stdout_path"])
            stderr_path = str(meta["stderr_path"])
            contract: DispatchContract = meta["contract"]  # type: ignore[assignment]
        else:
            state_path = self._state_file(workdir, external_ref)
            if not os.path.isfile(state_path):
                return ExecutionOutcome(
                    exit_code=None,
                    stdout_path="",
                    stderr_path="",
                    artifacts=[],
                    failure_class="no_parseable_output",
                    detail="missing subprocess state file",
                )
            with open(state_path, encoding="utf-8") as sf:
                st = json.load(sf)
            stdout_path = str(st.get("stdout_path", ""))
            stderr_path = str(st.get("stderr_path", ""))
            rc = 0
            timed_out = False
            contract = None  # type: ignore[assignment]

        stderr_text = ""
        if stderr_path and os.path.isfile(stderr_path):
            with open(stderr_path, encoding="utf-8", errors="replace") as ef:
                stderr_text = ef.read()

        artifacts: list[str] = []
        if contract is not None:
            for rel in contract.expected_outputs:
                candidate_path = os.path.join(workdir, rel)
                if os.path.isfile(candidate_path):
                    artifacts.append(rel)
        else:
            for root, _dirs, files in os.walk(workdir):
                for fn in files:
                    if fn.startswith("."):
                        continue
                    rel = os.path.relpath(os.path.join(root, fn), workdir).replace("\\", "/")
                    artifacts.append(rel)

        if timed_out:
            failure_class: str | None = "timeout"
        else:
            failure_class = _classify_failure_from_stderr(rc, stderr_text)

        return ExecutionOutcome(
            exit_code=rc,
            stdout_path=stdout_path,
            stderr_path=stderr_path,
            artifacts=sorted(artifacts),
            failure_class=failure_class,
            detail=stderr_text.strip()[:300],
        )

    def cancel(self, external_ref: str) -> CancelResult:
        proc = self._procs.get(external_ref)
        meta = self._meta.get(external_ref)
        if proc is None:
            return CancelResult(cancelled=False, detail="process handle not found in memory")
        if proc.poll() is None:
            try:
                if os.name == "nt":
                    with contextlib.suppress(Exception):
                        subprocess.run(
                            ["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                            capture_output=True,
                            timeout=5,
                        )
                    if proc.poll() is None:
                        proc.kill()
                    proc.wait(timeout=2.0)
                else:
                    killpg = getattr(os, "killpg", None)
                    if killpg is not None:
                        with contextlib.suppress(ProcessLookupError, PermissionError, OSError):
                            killpg(proc.pid, signal.SIGTERM)
                    else:
                        proc.terminate()
                    try:
                        proc.wait(timeout=2.0)
                    except subprocess.TimeoutExpired:
                        if killpg is not None:
                            with contextlib.suppress(ProcessLookupError, PermissionError, OSError):
                                killpg(proc.pid, getattr(signal, "SIGKILL", signal.SIGTERM))
                        else:
                            proc.kill()
                        proc.wait(timeout=2.0)
            except OSError as exc:
                return CancelResult(cancelled=False, detail=str(exc))
        if meta is not None:
            self._close_handles(meta)
        return CancelResult(cancelled=True, detail=f"terminated {external_ref}")
