"""Integration tests for TAG0052 Wave B: SubprocessCliAdapter with real headless CLI subprocesses."""

from __future__ import annotations

import os
import sys

import pytest
from agate.adapters import SubprocessCliAdapter
from agate.core import (
    CandidateSpec,
    DispatchContract,
    IntentSpec,
    OutcomeCriterion,
    OutcomeSpec,
    ProfileSpec,
    ScopeSpec,
    VerifySpec,
)
from agate.runtime import RuntimeEngine, RuntimeStore


@pytest.mark.windows_smoke
def test_real_headless_cli_subprocess_execution_and_verification(tmp_path):
    """M1 mandatory real CLI test: Run a real headless Python CLI worker subprocess via SubprocessCliAdapter
    that reads AGATE_CONTEXT_VIEW, generates a target file, and passes an independent verification command."""
    rt_dir = tmp_path / ".agate-runtime"
    store = RuntimeStore(str(rt_dir / "runtime.db"))

    def _build_worker_cmd(contract: DispatchContract, context_view_path: str, workdir: str) -> list[str]:
        _ = workdir
        script = (
            "import os, pathlib; "
            "cv = pathlib.Path(os.environ['AGATE_CONTEXT_VIEW']).read_text(encoding='utf-8'); "
            "assert 'Agateon Context View' in cv; "
            "out = pathlib.Path('src/generated.py'); "
            "out.parent.mkdir(parents=True, exist_ok=True); "
            "out.write_text('VALUE = 42\\n', encoding='utf-8'); "
            "print('worker finished:', os.environ['AGATE_DISPATCH_ID'])"
        )
        return [sys.executable, "-c", script]

    adapter = SubprocessCliAdapter(name="subprocess_cli", command_builder=_build_worker_cmd)
    engine = RuntimeEngine(store=store, runtime_dir=str(rt_dir), adapters={"subprocess_cli": adapter})

    profile = ProfileSpec(
        profile_id="software-task",
        profile_version="0.9.0-m1",
        policy_version="1.0",
        description="Real subprocess profile",
        max_attempts=2,
        cooldown_seconds=60,
        candidates=[CandidateSpec(candidate_id="primary", adapter_name="subprocess_cli")],
    )
    try:
        engine.create_task(
            task_id="TAG0052-REAL",
            title="Real CLI worker task",
            intent=IntentSpec(raw_input="Generate src/generated.py with VALUE = 42"),
            outcome=OutcomeSpec(
                criteria=[
                    OutcomeCriterion(
                        criterion_id="C1",
                        description="src/generated.py defines VALUE == 42",
                        verify_cmd=f'"{sys.executable}" -c "import sys; sys.path.insert(0, \'src\'); import generated; assert generated.VALUE == 42"',
                        expected_files=["src/generated.py"],
                    )
                ]
            ),
            profile=profile,
        )
        wu = engine.plan_work_unit(
            wu_id="wu_real_1",
            task_id="TAG0052-REAL",
            objective="Write src/generated.py",
            scope=ScopeSpec(included_paths=["src/generated.py"]),
            expected_outputs=["src/generated.py"],
            verify_spec=VerifySpec(
                commands=[
                    f'"{sys.executable}" -c "import sys; sys.path.insert(0, \'src\'); import generated; assert generated.VALUE == 42"'
                ],
                timeout_seconds=30,
            ),
            profile_id=profile.profile_id,
        )

        disp, assurance = engine.execute_work_unit(wu.wu_id, profile)
        assert disp.status == "SUCCEEDED"
        assert disp.external_ref is not None and disp.external_ref.startswith("pid:")
        assert "src/generated.py" in disp.artifacts
        assert assurance is not None
        assert assurance.verdict == "PASS"

        # Verify actual file landed in the isolated worktree
        assert disp.worktree_path is not None
        assert os.path.isfile(os.path.join(disp.worktree_path, "src", "generated.py"))

        # Task and WorkUnit reached terminal success states
        final_task = store.get_task("TAG0052-REAL")
        final_wu = store.get_work_unit("wu_real_1")
        assert final_task is not None and final_task.status == "COMPLETED"
        assert final_wu is not None and final_wu.status == "SUCCEEDED"
    finally:
        store.close()


@pytest.mark.windows_smoke
def test_real_cli_subprocess_timeout_and_429_stderr_classification(tmp_path):
    """Verify SubprocessCliAdapter classifies 429 stderr output for automatic fallback
    and terminates timed-out subprocesses cleanly."""
    rt_dir = tmp_path / ".agate-runtime"
    store = RuntimeStore(str(rt_dir / "runtime.db"))

    def _build_cmd(contract: DispatchContract, _cv: str, _wd: str) -> list[str]:
        if contract.candidate_id == "primary":
            # Simulate real CLI process failing with HTTP 429 rate limit on stderr
            return [
                sys.executable,
                "-c",
                "import sys; sys.stderr.write('Error: 429 model_cooldown rate_limited\\n'); sys.exit(1)",
            ]
        # Fallback candidate succeeds and writes output
        return [
            sys.executable,
            "-c",
            "import pathlib; pathlib.Path('ok.txt').write_text('done\\n', encoding='utf-8')",
        ]

    adapter = SubprocessCliAdapter(name="subprocess_cli", command_builder=_build_cmd)
    engine = RuntimeEngine(store=store, runtime_dir=str(rt_dir), adapters={"subprocess_cli": adapter})
    profile = ProfileSpec(
        profile_id="software-task",
        profile_version="0.9.0-m1",
        policy_version="1.0",
        description="Real subprocess fallback profile",
        max_attempts=2,
        cooldown_seconds=60,
        candidates=[
            CandidateSpec(candidate_id="primary", adapter_name="subprocess_cli"),
            CandidateSpec(candidate_id="fallback", adapter_name="subprocess_cli"),
        ],
    )
    try:
        engine.create_task(
            task_id="TAG0052-FALLBACK",
            title="Real CLI 429 fallback",
            intent=IntentSpec(raw_input="Test real subprocess 429 fallback"),
            outcome=OutcomeSpec(
                criteria=[OutcomeCriterion(criterion_id="C1", description="ok.txt exists", expected_files=["ok.txt"])]
            ),
            profile=profile,
        )
        wu = engine.plan_work_unit(
            wu_id="wu_fb",
            task_id="TAG0052-FALLBACK",
            objective="Produce ok.txt",
            scope=ScopeSpec(included_paths=["ok.txt"]),
            expected_outputs=["ok.txt"],
            verify_spec=VerifySpec(commands=[], timeout_seconds=15),
            profile_id=profile.profile_id,
        )
        disp, assurance = engine.execute_work_unit(wu.wu_id, profile)
        assert disp.candidate_id == "fallback"
        assert disp.status == "SUCCEEDED"
        assert assurance is not None and assurance.verdict == "PASS"
        assert engine.cooldowns.is_cooled_down("primary") is True

        # Also verify real subprocess timeout termination
        def _build_slow_cmd(_c: DispatchContract, _cv: str, _wd: str) -> list[str]:
            return [sys.executable, "-c", "import time; time.sleep(10)"]

        slow_adapter = SubprocessCliAdapter(name="slow_cli", command_builder=_build_slow_cmd)
        engine.register_adapter(slow_adapter)
        slow_profile = ProfileSpec(
            profile_id="slow-profile",
            profile_version="0.9.0-m1",
            policy_version="1.0",
            description="Timeout test profile",
            max_attempts=1,
            cooldown_seconds=10,
            candidates=[CandidateSpec(candidate_id="slow_cand", adapter_name="slow_cli")],
        )
        wu_slow = engine.plan_work_unit(
            wu_id="wu_slow",
            task_id="TAG0052-FALLBACK",
            objective="Timeout test",
            scope=ScopeSpec(included_paths=["ok.txt"]),
            expected_outputs=["ok.txt"],
            verify_spec=VerifySpec(commands=[], timeout_seconds=1),
            profile_id=slow_profile.profile_id,
        )
        disp_slow, assure_slow = engine.execute_work_unit(wu_slow.wu_id, slow_profile)
        assert disp_slow.status == "TIMED_OUT"
        assert disp_slow.failure_class == "timeout"
        assert assure_slow is None
    finally:
        store.close()
