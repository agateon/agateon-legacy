"""Unit tests for TAG0052 Wave A: Core Domain, Profile Loader, SQLite Store, and Cooldowns (BDD-2, BDD-11)."""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone

import pytest
from agate.core import (
    AssuranceRecord,
    Dispatch,
    DispatchContract,
    EvidenceItem,
    IntentSpec,
    InvalidStateError,
    InvalidTransitionError,
    OutcomeCriterion,
    OutcomeSpec,
    ScopeSpec,
    Task,
    VerifySpec,
    WorkUnit,
    can_fallback_candidate,
    lf_normalized_sha256,
    validate_assurance_verdict,
    validate_dispatch_transition,
    validate_task_transition,
    validate_work_unit_transition,
)
from agate.profiles import ProfileLoadError, load_builtin_profile, load_profile_from_file, load_profile_from_yaml_text
from agate.runtime import CooldownManager, DuplicateIdempotencyKeyError, RuntimeStore


def _make_sample_task(profile) -> Task:
    return Task(
        task_id="TAG0052-T1",
        title="Verify runtime store atomicity",
        intent=IntentSpec(
            raw_input="Build a reliable transactional store",
            constraints=["Zero external deps", "Python 3.8 syntax"],
            non_goals=["No Web UI"],
            source_refs=["docs/design-notes/design-tag0052-runtime-vertical-slice.md"],
        ),
        outcome=OutcomeSpec(
            criteria=[
                OutcomeCriterion(
                    criterion_id="C1",
                    description="Store rolls back state and event together on failure",
                    verify_cmd="pytest -q",
                    expected_files=["src/out.txt"],
                )
            ],
            non_goals=["Distributed DB"],
        ),
        profile_id=profile.profile_id,
        profile_version=profile.profile_version,
        profile_sha256=profile.compute_sha256(),
    )


def _make_sample_work_unit(task_id: str, profile_id: str) -> WorkUnit:
    return WorkUnit(
        wu_id="wu_001",
        task_id=task_id,
        objective="Produce src/out.txt",
        profile_bindings=[profile_id],
        scope=ScopeSpec(included_paths=["src/"], excluded_paths=["agate/rules/phases.yaml"]),
        expected_outputs=["src/out.txt"],
        verify_spec=VerifySpec(commands=[f'"{sys.executable}" -c "print(1)"'], timeout_seconds=30),
    )


@pytest.mark.windows_smoke
def test_bdd_2_single_transaction_atomicity_rollback_leaves_zero_orphan_events(tmp_path):
    """BDD-2: Injecting an exception after entity mutation and event insertion before COMMIT
    must roll back both entity state and the events table with zero drift."""
    db_file = tmp_path / ".agate-runtime" / "runtime.db"
    store = RuntimeStore(str(db_file))
    try:
        profile = load_builtin_profile("software-task")
        task = _make_sample_task(profile)

        # 1. Fault injection during create_task
        def _boom():
            raise RuntimeError("injected crash before commit")

        with pytest.raises(RuntimeError, match="injected crash before commit"):
            store.create_task(task, after_mutation_hook=_boom)

        assert store.get_task(task.task_id) is None
        assert store.list_events(task.task_id) == []

        # 2. Normal create_task succeeds atomically (1 task + 1 event)
        store.create_task(task)
        loaded = store.get_task(task.task_id)
        assert loaded is not None
        assert loaded.status == "DRAFT"
        events = store.list_events(task.task_id)
        assert len(events) == 1
        assert events[0].event_type == "task_created"

        # 3. Fault injection during state transition (DRAFT -> READY) rolls back both status and event
        with pytest.raises(RuntimeError, match="injected crash before commit"):
            store.transition_task(task.task_id, "READY", reason="promote", after_mutation_hook=_boom)

        still_draft = store.get_task(task.task_id)
        assert still_draft is not None
        assert still_draft.status == "DRAFT"
        assert len(store.list_events(task.task_id)) == 1

        # 4. Valid transition commits both status and state_transition event
        promoted = store.transition_task(task.task_id, "READY", reason="promote")
        assert promoted.status == "READY"
        events_after = store.list_events(task.task_id)
        assert len(events_after) == 2
        assert events_after[1].event_type == "state_transition"
        assert events_after[1].payload["from"] == "DRAFT"
        assert events_after[1].payload["to"] == "READY"
    finally:
        store.close()


@pytest.mark.windows_smoke
def test_bdd_11_historical_dispatch_contract_and_context_view_reproduction(tmp_path):
    """BDD-11: Modifying the local Profile YAML after a Dispatch is created must not
    retroactively alter historical Dispatch Contract semantics, and Context View hash verification works."""
    db_file = tmp_path / ".agate-runtime" / "runtime.db"
    profile_file = tmp_path / "software-task.yaml"
    v1_yaml = (
        'schema_version: "1.0"\n'
        'profile_id: "software-task"\n'
        'profile_version: "0.9.0-v1"\n'
        'policy_version: "1.0"\n'
        'description: "Original v1 profile"\n'
        "max_attempts: 2\n"
        "cooldown_seconds: 60\n"
        "candidates:\n"
        '  - candidate_id: "primary"\n'
        '    adapter_name: "subprocess_cli"\n'
    )
    profile_file.write_text(v1_yaml, encoding="utf-8")
    profile_v1 = load_profile_from_file(str(profile_file))
    expected_v1_sha = lf_normalized_sha256(v1_yaml)
    assert profile_v1.compute_sha256() == expected_v1_sha

    store = RuntimeStore(str(db_file))
    try:
        task = _make_sample_task(profile_v1)
        store.create_task(task)
        wu = _make_sample_work_unit(task.task_id, profile_v1.profile_id)
        store.create_work_unit(wu)

        view_path = tmp_path / ".agate-runtime" / "views" / "disp_001.md"
        view_path.parent.mkdir(parents=True, exist_ok=True)
        view_content = "# Context View for disp_001\n\nObjective: Produce src/out.txt\n"
        view_path.write_text(view_content, encoding="utf-8")
        view_sha = lf_normalized_sha256(view_content)

        contract = DispatchContract(
            contract_schema_version="1.0",
            dispatch_id="disp_001",
            task_id=task.task_id,
            work_unit_id=wu.wu_id,
            profile_id=profile_v1.profile_id,
            profile_version=profile_v1.profile_version,
            profile_content_sha256=profile_v1.compute_sha256(),
            policy_version=profile_v1.policy_version,
            context_view_path=str(view_path),
            context_view_sha256=view_sha,
            candidate_id="primary",
            adapter_name="subprocess_cli",
            objective=wu.objective,
            scope=wu.scope,
            expected_outputs=wu.expected_outputs,
            verify_spec=wu.verify_spec,
        )
        disp = Dispatch(
            dispatch_id="disp_001",
            wu_id=wu.wu_id,
            idempotency_key="idem_wu_001_attempt_1",
            attempt_no=1,
            adapter_name="subprocess_cli",
            candidate_id="primary",
            contract_schema_version="1.0",
            profile_id=profile_v1.profile_id,
            profile_version=profile_v1.profile_version,
            profile_content_sha256=profile_v1.compute_sha256(),
            policy_version=profile_v1.policy_version,
            contract=contract,
            context_view_path=str(view_path),
            context_view_sha256=view_sha,
        )
        store.create_dispatch_intent(disp)

        # Duplicate idempotency_key is strictly rejected
        with pytest.raises(DuplicateIdempotencyKeyError):
            store.create_dispatch_intent(disp)

        # Now mutate the on-disk Profile YAML to v2
        v2_yaml = v1_yaml.replace('profile_version: "0.9.0-v1"', 'profile_version: "0.9.0-v2"').replace(
            "cooldown_seconds: 60", "cooldown_seconds: 999"
        )
        profile_file.write_text(v2_yaml, encoding="utf-8")
        profile_v2 = load_profile_from_file(str(profile_file))
        assert profile_v2.compute_sha256() != expected_v1_sha

        # Historical Dispatch still reproduces exact v1 contract and verifies Context View integrity
        audit = store.verify_historical_dispatch_contract("disp_001")
        assert audit["profile_version"] == "0.9.0-v1"
        assert audit["profile_content_sha256"] == expected_v1_sha
        assert audit["context_view_intact"] is True
        assert audit["contract_metadata_intact"] is True
        assert audit["contract"]["objective"] == "Produce src/out.txt"

        # Tampering with Context View file is detected immediately
        view_path.write_text(view_content + "\nTampered line\n", encoding="utf-8")
        audit_tampered = store.verify_historical_dispatch_contract("disp_001")
        assert audit_tampered["context_view_intact"] is False
    finally:
        store.close()


def test_state_machine_and_assurance_four_state_invariants(tmp_path):
    """Verify state transitions, illegal transition blocking, and four-state Assurance / fallback rules."""
    validate_task_transition("DRAFT", "READY")
    with pytest.raises(InvalidTransitionError):
        validate_task_transition("DRAFT", "COMPLETED")

    validate_work_unit_transition("PENDING", "READY")
    with pytest.raises(InvalidTransitionError):
        validate_work_unit_transition("PENDING", "SUCCEEDED")

    validate_dispatch_transition("CREATED", "UNKNOWN")
    validate_dispatch_transition("UNKNOWN", "SUCCEEDED")
    with pytest.raises(InvalidTransitionError):
        validate_dispatch_transition("SUCCEEDED", "RUNNING")

    for v in ("PASS", "FAIL", "UNKNOWN", "NEEDS_HUMAN_DECISION"):
        validate_assurance_verdict(v)
    with pytest.raises(InvalidStateError):
        validate_assurance_verdict("PARTIAL_PASS")

    # Fallback rules (BDD-5 core policy)
    assert can_fallback_candidate("rate_limited_candidate", assurance_verdict=None) is True
    assert can_fallback_candidate("infra_error", assurance_verdict=None) is True
    assert can_fallback_candidate("quota_exhausted", assurance_verdict=None) is False
    assert can_fallback_candidate("execution_error", assurance_verdict=None) is False
    assert can_fallback_candidate("scope_violation", assurance_verdict=None) is False
    assert can_fallback_candidate("rate_limited_candidate", assurance_verdict="FAIL") is False

    # AssuranceRecord persistence in store
    store = RuntimeStore(str(tmp_path / "runtime.db"))
    try:
        profile = load_builtin_profile("software-task")
        task = _make_sample_task(profile)
        store.create_task(task)
        wu = _make_sample_work_unit(task.task_id, profile.profile_id)
        store.create_work_unit(wu)
        contract = DispatchContract(
            contract_schema_version="1.0",
            dispatch_id="disp_a1",
            task_id=task.task_id,
            work_unit_id=wu.wu_id,
            profile_id=profile.profile_id,
            profile_version=profile.profile_version,
            profile_content_sha256=profile.compute_sha256(),
            policy_version=profile.policy_version,
            context_view_path="view.md",
            context_view_sha256="0" * 64,
            candidate_id="primary",
            adapter_name="subprocess_cli",
            objective=wu.objective,
            scope=wu.scope,
            expected_outputs=wu.expected_outputs,
            verify_spec=wu.verify_spec,
        )
        disp = Dispatch(
            dispatch_id="disp_a1",
            wu_id=wu.wu_id,
            idempotency_key="idem_a1",
            attempt_no=1,
            adapter_name="subprocess_cli",
            candidate_id="primary",
            contract_schema_version="1.0",
            profile_id=profile.profile_id,
            profile_version=profile.profile_version,
            profile_content_sha256=profile.compute_sha256(),
            policy_version=profile.policy_version,
            contract=contract,
            context_view_path="view.md",
            context_view_sha256="0" * 64,
        )
        store.create_dispatch_intent(disp)
        store.update_dispatch_state(
            "disp_a1",
            "UNKNOWN",
            unknown_reason="side_effect_unverifiable",
        )
        rec = AssuranceRecord(
            assurance_id="assure_001",
            wu_id=wu.wu_id,
            dispatch_id="disp_a1",
            verdict="UNKNOWN",
            unknown_reason="side_effect_unverifiable",
            evidence=[
                EvidenceItem(
                    kind="reconcile_probe",
                    observed_at="2026-12-01T00:00:00.000000Z",
                    detail="No external_ref recorded before crash",
                )
            ],
            verifier_meta={"independent_process": True},
        )
        store.record_assurance(rec)
        records = store.list_assurance_records(wu.wu_id)
        assert len(records) == 1
        assert records[0].verdict == "UNKNOWN"
        assert records[0].unknown_reason == "side_effect_unverifiable"
    finally:
        store.close()


def test_cooldown_manager_candidate_and_adapter_wide_selection(tmp_path):
    """Verify candidate cooldown recording, expiration, and fallback candidate selection."""
    store = RuntimeStore(str(tmp_path / "runtime.db"))
    try:
        profile = load_builtin_profile("software-task")
        cm = CooldownManager(store)
        t0 = datetime(2026, 12, 1, 12, 0, 0, tzinfo=timezone.utc)

        # Initially primary is selected
        c1 = cm.select_next_available_candidate(profile.candidates, now_dt=t0)
        assert c1 is not None and c1.candidate_id == "primary"

        # Put primary in cooldown for 120s
        cm.record_cooldown("primary", "subprocess_cli", "rate_limited_candidate", 120, now_dt=t0)
        assert cm.is_cooled_down("primary", now_dt=t0 + timedelta(seconds=30)) is True

        # Next candidate selected during cooldown window is fallback
        c2 = cm.select_next_available_candidate(profile.candidates, now_dt=t0 + timedelta(seconds=30))
        assert c2 is not None and c2.candidate_id == "fallback"

        # After 121s cooldown expires, primary is available again
        assert cm.is_cooled_down("primary", now_dt=t0 + timedelta(seconds=121)) is False
        c3 = cm.select_next_available_candidate(profile.candidates, now_dt=t0 + timedelta(seconds=121))
        assert c3 is not None and c3.candidate_id == "primary"

        # Adapter-wide cooldown cools all candidates sharing that adapter
        cm.record_adapter_wide_cooldown(
            profile.candidates, "subprocess_cli", "harness_unavailable", 60, now_dt=t0
        )
        assert cm.select_next_available_candidate(profile.candidates, now_dt=t0 + timedelta(seconds=10)) is None

        # Profile loader validation errors
        with pytest.raises(ProfileLoadError):
            load_profile_from_yaml_text("profile_id: ''\n")
    finally:
        store.close()
