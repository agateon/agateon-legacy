"""Unit tests for TAG0052 Wave B: RuntimeEngine, Idempotency, 429 Fallback, and 5-Way UNKNOWN Recovery (BDD-3, BDD-5, BDD-10)."""

from __future__ import annotations

import os
import sys

import pytest
from agate.adapters import MockBehavior, MockHarnessAdapter
from agate.core import (
    CandidateSpec,
    IntentSpec,
    OutcomeCriterion,
    OutcomeSpec,
    ProfileSpec,
    ScopeSpec,
    VerifySpec,
)
from agate.runtime import RuntimeEngine, RuntimeStore


def _make_mock_profile(max_attempts: int = 2) -> ProfileSpec:
    return ProfileSpec(
        profile_id="mock-profile",
        profile_version="0.9.0-m1",
        policy_version="1.0",
        description="Mock profile for engine unit tests",
        max_attempts=max_attempts,
        cooldown_seconds=120,
        candidates=[
            CandidateSpec(candidate_id="primary", adapter_name="mock", model="m-primary"),
            CandidateSpec(candidate_id="fallback", adapter_name="mock", model="m-fallback"),
        ],
    )


def _setup_engine(tmp_path, adapter: MockHarnessAdapter) -> tuple[RuntimeStore, RuntimeEngine, ProfileSpec]:
    rt_dir = tmp_path / ".agate-runtime"
    store = RuntimeStore(str(rt_dir / "runtime.db"))
    engine = RuntimeEngine(store=store, runtime_dir=str(rt_dir), adapters={"mock": adapter})
    profile = _make_mock_profile()
    engine.create_task(
        task_id="TAG0052",
        title="Engine test task",
        intent=IntentSpec(raw_input="Verify runtime engine lifecycle"),
        outcome=OutcomeSpec(
            criteria=[
                OutcomeCriterion(
                    criterion_id="C1",
                    description="Produce out.txt",
                    expected_files=["out.txt"],
                )
            ]
        ),
        profile=profile,
    )
    return store, engine, profile


@pytest.mark.windows_smoke
def test_bdd_3_crash_recovery_and_idempotency_deduplication(tmp_path):
    """BDD-3:
    1) Crash in CREATED state before launch without external_ref -> reconcile marks
       Dispatch(UNKNOWN, side_effect_unverifiable) and Assurance(UNKNOWN), never blindly retries.
    2) Crash in RUNNING state after launch -> reconcile polls existing external_ref,
       harvests outputs, and verifies without a second external launch.
    3) Re-submitting an existing custom_idempotency_key returns existing Dispatch with 0 extra launches.
    """
    adapter = MockHarnessAdapter(
        default_behavior=MockBehavior(write_files={"out.txt": "hello\n"})
    )
    store, engine, profile = _setup_engine(tmp_path, adapter)
    try:
        # Subcase 1: Crash after intent (CREATED, no external_ref, no artifacts)
        wu1 = engine.plan_work_unit(
            wu_id="wu_crash_intent",
            task_id="TAG0052",
            objective="Test crash before launch",
            scope=ScopeSpec(included_paths=["out.txt"]),
            expected_outputs=["out.txt"],
            verify_spec=VerifySpec(commands=[]),
            profile_id=profile.profile_id,
        )
        with pytest.raises(RuntimeError, match="simulated_crash_after_intent_before_launch"):
            engine.execute_work_unit(wu1.wu_id, profile, crash_after_intent=True)

        assert adapter.launch_count == 0
        disp1, assure1, action1 = engine.reconcile_and_resume(wu1.wu_id)
        assert action1 == "halted_side_effect_unverifiable"
        assert disp1.status == "UNKNOWN"
        assert disp1.unknown_reason == "side_effect_unverifiable"
        assert assure1 is not None
        assert assure1.verdict == "UNKNOWN"
        assert assure1.unknown_reason == "side_effect_unverifiable"
        # Crucially: reconcile must NOT have launched a blind retry
        assert adapter.launch_count == 0

        # Subcase 2: Crash after launch while RUNNING -> reconcile finishes without second launch
        wu2 = engine.plan_work_unit(
            wu_id="wu_crash_running",
            task_id="TAG0052",
            objective="Test crash while running",
            scope=ScopeSpec(included_paths=["out.txt"]),
            expected_outputs=["out.txt"],
            verify_spec=VerifySpec(commands=[]),
            profile_id=profile.profile_id,
        )
        with pytest.raises(RuntimeError, match="simulated_crash_after_launch_while_running"):
            engine.execute_work_unit(
                wu2.wu_id,
                profile,
                crash_after_launch=True,
                custom_idempotency_key="idem_fixed_wu2",
            )
        assert adapter.launch_count == 1

        disp2, assure2, action2 = engine.reconcile_and_resume(wu2.wu_id)
        assert action2 == "reconciled_exited_process_and_verified"
        assert disp2.status == "SUCCEEDED"
        assert assure2 is not None and assure2.verdict == "PASS"
        assert adapter.launch_count == 1

        # Subcase 3: Re-executing with the same custom_idempotency_key is a pure no-op
        disp2_dup, assure2_dup = engine.execute_work_unit(
            wu2.wu_id,
            profile,
            custom_idempotency_key="idem_fixed_wu2",
        )
        assert disp2_dup.dispatch_id == disp2.dispatch_id
        assert assure2_dup is not None and assure2_dup.verdict == "PASS"
        assert adapter.launch_count == 1
    finally:
        store.close()


def test_bdd_5_rate_limit_hierarchy_cooldown_and_no_fallback_on_business_fail(tmp_path):
    """BDD-5:
    1) primary returns rate_limited_candidate -> cools down primary, logs dispatch_route, falls back to fallback -> PASS.
    2) quota_exhausted -> stops immediately in BLOCKED without trying fallback on same account.
    3) Worker succeeds but Assurance(FAIL) -> NEVER triggers candidate fallback!
    """
    adapter = MockHarnessAdapter()
    store, engine, profile = _setup_engine(tmp_path, adapter)
    try:
        # Subcase 1: rate_limited_candidate on primary -> automatic fallback to 'fallback'
        adapter.enqueue_candidate_behavior(
            "primary",
            MockBehavior(exit_code=1, failure_class="rate_limited_candidate"),
        )
        adapter.enqueue_candidate_behavior(
            "fallback",
            MockBehavior(exit_code=0, write_files={"out.txt": "from fallback\n"}),
        )
        wu1 = engine.plan_work_unit(
            wu_id="wu_ratelimit",
            task_id="TAG0052",
            objective="Test 429 fallback",
            scope=ScopeSpec(included_paths=["out.txt"]),
            expected_outputs=["out.txt"],
            verify_spec=VerifySpec(commands=[]),
            profile_id=profile.profile_id,
        )
        disp1, assure1 = engine.execute_work_unit(wu1.wu_id, profile)
        assert disp1.candidate_id == "fallback"
        assert disp1.status == "SUCCEEDED"
        assert assure1 is not None and assure1.verdict == "PASS"
        assert engine.cooldowns.is_cooled_down("primary") is True
        assert adapter.launched_candidates == ["primary", "fallback"]

        # Clear cooldown for next subcase
        engine.cooldowns.clear_cooldown("primary")
        adapter.launched_candidates.clear()

        # Subcase 2: quota_exhausted on primary -> halts in BLOCKED, does NOT launch fallback
        adapter.enqueue_candidate_behavior(
            "primary",
            MockBehavior(exit_code=1, failure_class="quota_exhausted"),
        )
        wu2 = engine.plan_work_unit(
            wu_id="wu_quota",
            task_id="TAG0052",
            objective="Test quota exhausted",
            scope=ScopeSpec(included_paths=["out.txt"]),
            expected_outputs=["out.txt"],
            verify_spec=VerifySpec(commands=[]),
            profile_id=profile.profile_id,
        )
        disp2, assure2 = engine.execute_work_unit(wu2.wu_id, profile)
        assert disp2.failure_class == "quota_exhausted"
        assert assure2 is None
        assert adapter.launched_candidates == ["primary"]
        loaded_wu2 = store.get_work_unit(wu2.wu_id)
        assert loaded_wu2 is not None and loaded_wu2.status == "BLOCKED"

        # Subcase 3: Primary produces output (exit 0) but missing expected file -> Assurance(FAIL) -> NO fallback
        adapter.launched_candidates.clear()
        adapter.enqueue_candidate_behavior(
            "primary",
            MockBehavior(exit_code=0, write_files={}),  # missing out.txt -> Assurance(FAIL)
        )
        wu3 = engine.plan_work_unit(
            wu_id="wu_biz_fail",
            task_id="TAG0052",
            objective="Test business fail no fallback",
            scope=ScopeSpec(included_paths=["out.txt"]),
            expected_outputs=["out.txt"],
            verify_spec=VerifySpec(commands=[]),
            profile_id=profile.profile_id,
        )
        disp3, assure3 = engine.execute_work_unit(wu3.wu_id, profile)
        assert disp3.status == "SUCCEEDED"
        assert assure3 is not None and assure3.verdict == "FAIL"
        # Strictly only 1 candidate launched (no fallback on Assurance FAIL!)
        assert adapter.launched_candidates == ["primary"]
    finally:
        store.close()


def test_bdd_10_five_way_unknown_and_failure_recovery_triage(tmp_path):
    """BDD-10: Verify distinct recovery strategies for:
    1) verifier_crashed -> resume reruns ONLY Verifier (Worker launch_count stays 1).
    2) callback_lost_artifacts_present -> resume harvests disk artifacts and verifies (Worker launch_count stays 1).
    3) process_unresponsive -> resume cancels unresponsive process and marks TIMED_OUT.
    4) process_status_unverifiable (handle lost & no artifacts) -> marks UNKNOWN(process_status_unverifiable).
    """
    adapter = MockHarnessAdapter(
        default_behavior=MockBehavior(write_files={"out.txt": "valid artifact\n"})
    )
    store, engine, profile = _setup_engine(tmp_path, adapter)
    try:
        # 1) verifier_crashed -> rerun only Verifier
        crash_verifier_state = {"should_crash": True}

        def _flaky_verifier(disp, wu, workdir):
            if crash_verifier_state["should_crash"]:
                raise RuntimeError("simulated verifier OOM")
            return engine._default_deterministic_verify(disp, wu, workdir)

        engine.set_verifier(_flaky_verifier)
        wu1 = engine.plan_work_unit(
            wu_id="wu_vcrash",
            task_id="TAG0052",
            objective="Test verifier crash recovery",
            scope=ScopeSpec(included_paths=["out.txt"]),
            expected_outputs=["out.txt"],
            verify_spec=VerifySpec(commands=[]),
            profile_id=profile.profile_id,
        )
        disp1, assure1 = engine.execute_work_unit(wu1.wu_id, profile)
        assert disp1.status == "SUCCEEDED"
        assert assure1 is not None
        assert assure1.verdict == "UNKNOWN"
        assert assure1.unknown_reason == "verifier_crashed"
        assert adapter.launch_count == 1

        # Fix verifier and resume -> must NOT relaunch worker
        crash_verifier_state["should_crash"] = False
        disp1_r, assure1_r, action1 = engine.reconcile_and_resume(wu1.wu_id)
        assert action1 == "rerun_verifier_only"
        assert disp1_r.dispatch_id == disp1.dispatch_id
        assert assure1_r is not None and assure1_r.verdict == "PASS"
        assert adapter.launch_count == 1

        # 2) callback_lost_artifacts_present -> simulate restart losing in-memory handle while artifacts exist on disk
        wu2 = engine.plan_work_unit(
            wu_id="wu_cblost",
            task_id="TAG0052",
            objective="Test callback lost with artifacts on disk",
            scope=ScopeSpec(included_paths=["out.txt"]),
            expected_outputs=["out.txt"],
            verify_spec=VerifySpec(commands=[]),
            profile_id=profile.profile_id,
        )
        with pytest.raises(RuntimeError, match="simulated_crash_after_launch_while_running"):
            engine.execute_work_unit(wu2.wu_id, profile, crash_after_launch=True)
        assert adapter.launch_count == 2

        # Wipe adapter's in-memory active_runs to simulate fresh process after restart (poll returns UNKNOWN)
        adapter._active_runs.clear()
        disp2_r, assure2_r, action2 = engine.reconcile_and_resume(wu2.wu_id)
        assert action2 == "harvested_artifacts_after_callback_loss"
        assert disp2_r.status == "SUCCEEDED"
        assert assure2_r is not None and assure2_r.verdict == "PASS"
        assert adapter.launch_count == 2  # Worker was NOT re-run

        # 3) process_unresponsive -> cancel and mark TIMED_OUT
        adapter.enqueue_candidate_behavior(
            "primary",
            MockBehavior(poll_state="UNRESPONSIVE", exit_code=None),
        )
        wu3 = engine.plan_work_unit(
            wu_id="wu_unresp",
            task_id="TAG0052",
            objective="Test unresponsive process cancellation",
            scope=ScopeSpec(included_paths=["out.txt"]),
            expected_outputs=["out.txt"],
            verify_spec=VerifySpec(commands=[]),
            profile_id=profile.profile_id,
        )
        with pytest.raises(RuntimeError, match="simulated_crash_after_launch_while_running"):
            engine.execute_work_unit(wu3.wu_id, profile, crash_after_launch=True)
        disp3_r, assure3_r, action3 = engine.reconcile_and_resume(wu3.wu_id)
        assert action3 == "cancelled_unresponsive_process"
        assert disp3_r.status == "TIMED_OUT"
        assert assure3_r is None
        assert adapter.cancel_count == 1

        # 4) process_status_unverifiable (poll returns UNKNOWN and no artifacts on disk)
        adapter.enqueue_candidate_behavior(
            "primary",
            MockBehavior(write_files={}),
        )
        wu4 = engine.plan_work_unit(
            wu_id="wu_unverifiable",
            task_id="TAG0052",
            objective="Test process status unverifiable",
            scope=ScopeSpec(included_paths=["out.txt"]),
            expected_outputs=["out.txt"],
            verify_spec=VerifySpec(commands=[]),
            profile_id=profile.profile_id,
        )
        with pytest.raises(RuntimeError, match="simulated_crash_after_launch_while_running"):
            engine.execute_work_unit(wu4.wu_id, profile, crash_after_launch=True)
        adapter._active_runs.clear()
        disp4_r, assure4_r, action4 = engine.reconcile_and_resume(wu4.wu_id)
        assert action4 == "marked_process_status_unverifiable"
        assert disp4_r.status == "UNKNOWN"
        assert disp4_r.unknown_reason == "process_status_unverifiable"
        assert assure4_r is not None and assure4_r.verdict == "UNKNOWN"
        assert os.path.isfile(disp4_r.context_view_path)
        _ = sys.executable
    finally:
        store.close()


def test_p1_1_harness_unavailable_cross_adapter_fallback_and_blocked(tmp_path):
    """P1-1: harness_unavailable cools down all candidates of that adapter; falls back ONLY to a
    different adapter if available, otherwise transitions WorkUnit/Task to BLOCKED."""
    adapter_a = MockHarnessAdapter(
        name="adapter_a",
        default_behavior=MockBehavior(exit_code=1, failure_class="harness_unavailable"),
    )
    adapter_b = MockHarnessAdapter(
        name="adapter_b",
        default_behavior=MockBehavior(write_files={"out.txt": "from adapter_b\n"}),
    )
    store = RuntimeStore(str(tmp_path / "rt" / "state.db"))
    try:
        engine = RuntimeEngine(
            store,
            str(tmp_path / "rt"),
            adapters={"adapter_a": adapter_a, "adapter_b": adapter_b},
        )
        # Case A: All candidates share adapter_a -> must stop in BLOCKED after 1 attempt
        prof_same = ProfileSpec(
            profile_id="same-adapter",
            profile_version="0.9.0",
            policy_version="1.0",
            description="same adapter pool",
            candidates=[
                CandidateSpec(candidate_id="a1", adapter_name="adapter_a"),
                CandidateSpec(candidate_id="a2", adapter_name="adapter_a"),
            ],
            max_attempts=2,
        )
        engine.create_task(
            "T-HU-SAME",
            "Same adapter unavailable",
            IntentSpec(raw_input="test"),
            OutcomeSpec(criteria=[OutcomeCriterion("c1", "out.txt")]),
            prof_same,
        )
        engine.plan_work_unit(
            "WU-HU-SAME",
            "T-HU-SAME",
            "write out.txt",
            ScopeSpec(included_paths=["out.txt"]),
            expected_outputs=["out.txt"],
            verify_spec=VerifySpec(commands=[]),
            profile_id=prof_same.profile_id,
        )
        disp_s, _ = engine.execute_work_unit("WU-HU-SAME", prof_same)
        assert disp_s.failure_class == "harness_unavailable"
        assert adapter_a.launch_count == 1
        assert store.get_work_unit("WU-HU-SAME").status == "BLOCKED"
        assert store.get_task("T-HU-SAME").status == "BLOCKED"

        # Case B: Candidate 2 uses adapter_b -> falls back across adapters and succeeds
        prof_cross = ProfileSpec(
            profile_id="cross-adapter",
            profile_version="0.9.0",
            policy_version="1.0",
            description="cross adapter pool",
            candidates=[
                CandidateSpec(candidate_id="a_cross_1", adapter_name="adapter_a"),
                CandidateSpec(candidate_id="b_cross_1", adapter_name="adapter_b"),
            ],
            max_attempts=2,
        )
        engine.create_task(
            "T-HU-CROSS",
            "Cross adapter fallback",
            IntentSpec(raw_input="test"),
            OutcomeSpec(criteria=[OutcomeCriterion("c1", "out.txt")]),
            prof_cross,
        )
        engine.plan_work_unit(
            "WU-HU-CROSS",
            "T-HU-CROSS",
            "write out.txt",
            ScopeSpec(included_paths=["out.txt"]),
            expected_outputs=["out.txt"],
            verify_spec=VerifySpec(commands=[]),
            profile_id=prof_cross.profile_id,
        )
        disp_c, rec_c = engine.execute_work_unit("WU-HU-CROSS", prof_cross)
        assert disp_c.candidate_id == "b_cross_1"
        assert rec_c is not None and rec_c.verdict == "PASS"
        assert store.get_work_unit("WU-HU-CROSS").status == "SUCCEEDED"
    finally:
        store.close()


def test_p1_2_verifier_crashed_respects_max_verify_retries(tmp_path):
    """P1-2: When verifier keeps crashing past max_verify_retries, reconcile_and_resume stops
    and records AssuranceRecord(verdict='NEEDS_HUMAN_DECISION')."""
    adapter = MockHarnessAdapter(
        default_behavior=MockBehavior(write_files={"out.txt": "ok\n"})
    )
    store, engine, profile = _setup_engine(tmp_path, adapter)
    try:
        def _always_crash_verifier(_disp, _wu, _wd):
            raise RuntimeError("persistent verifier crash")

        engine.set_verifier(_always_crash_verifier)
        wu = engine.plan_work_unit(
            wu_id="wu_vbudget",
            task_id="TAG0052",
            objective="Test max_verify_retries budget",
            scope=ScopeSpec(included_paths=["out.txt"]),
            expected_outputs=["out.txt"],
            verify_spec=VerifySpec(commands=[]),
            profile_id=profile.profile_id,
            max_verify_retries=1,
        )
        # Initial run crashes verifier (prior_crashes=1)
        _, rec0 = engine.execute_work_unit(wu.wu_id, profile)
        assert rec0 is not None and rec0.unknown_reason == "verifier_crashed"

        # 1st resume allowed (max_verify_retries=1), crashes again (prior_crashes=2)
        _, rec1, act1 = engine.reconcile_and_resume(wu.wu_id)
        assert act1 == "rerun_verifier_only"
        assert rec1 is not None and rec1.unknown_reason == "verifier_crashed"

        # 2nd resume exceeds max_verify_retries=1 -> NEEDS_HUMAN_DECISION
        _, rec2, act2 = engine.reconcile_and_resume(wu.wu_id)
        assert act2 == "verifier_retry_budget_exhausted"
        assert rec2 is not None and rec2.verdict == "NEEDS_HUMAN_DECISION"
        assert adapter.launch_count == 1
    finally:
        store.close()
