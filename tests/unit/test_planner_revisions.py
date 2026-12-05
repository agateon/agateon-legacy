"""Unit tests for DynamicPlanner & 4-class change boundaries (T103 / G2-C2)."""

from __future__ import annotations

from pathlib import Path

import pytest

from agateon.control import (
    ChangeBoundaryKind,
    DynamicPlanner,
    ImmutableWorkUnitError,
    NodePatch,
    PlanChangeRequest,
    PlanCycleError,
    PlanNodeSpec,
    ProfileEngine,
    ProfileValidationError,
)
from agateon.domain.models import InboxKind, InboxType, Profile, WorkUnitStatus
from agateon.storage import SQLiteLedger


def _make_sample_profile(*, max_replan_rounds: int = 2) -> Profile:
    return Profile(
        profile_id="prof-g2-c2",
        name="Backend Feature Flow",
        version=1,
        spec={
            "intent_contract_template": {"default_risk": "medium"},
            "task_flow_blueprint": {
                "nodes": [
                    {
                        "id": "discover",
                        "title": "Discover existing API",
                        "artifact_outputs": ["api_map"],
                        "write_resources": ["docs/discovery.md"],
                        "tier": "fast",
                    },
                    {
                        "id": "implement",
                        "title": "Implement service",
                        "depends_on": ["discover"],
                        "artifact_inputs": ["api_map"],
                        "artifact_outputs": ["service_code"],
                        "write_resources": ["src/service.py"],
                        "tier": "standard",
                    },
                    {
                        "id": "verify",
                        "title": "Run verification",
                        "depends_on": ["implement"],
                        "artifact_inputs": ["service_code"],
                        "write_resources": ["tests/test_service.py"],
                        "tier": "standard",
                    },
                ]
            },
            "stage_skills": {},
            "isolation_policy": {"workspace_mode": "git_worktree"},
            "verification_contract": {"min_tier": 1},
            "routing_and_budget": {
                "default_tier": "standard",
                "max_replan_rounds": max_replan_rounds,
                "max_retries": 2,
            },
        },
    )


@pytest.mark.contract("G2-C2")
def test_dynamic_replan_within_budget_rewrites_downstream_unstarted_nodes(
    tmp_path: Path,
) -> None:
    ledger = SQLiteLedger(tmp_path / "planner.db")
    profile_engine = ProfileEngine()
    planner = DynamicPlanner()

    v1 = profile_engine.expand_plan_v1(
        _make_sample_profile(max_replan_rounds=2),
        goal_id="goal-replan",
        storage=ledger,
    )
    # Mark upstream 'discover' as COMPLETED.
    discover_unit = next(u for u in v1.work_units if u.profile_snapshot["node_id"] == "discover")
    assert ledger.update_work_unit_status(discover_unit.unit_id, WorkUnitStatus.COMPLETED) is True

    # Class 1: Context update rewrites downstream unstarted node inputs autonomously.
    ctx_outcome = planner.apply_change(
        v1.revision,
        PlanChangeRequest(
            kind=ChangeBoundaryKind.CONTEXT_UPDATE,
            reason="Discovery found extra schema artifact",
            node_patches=(
                NodePatch(
                    node_id="implement",
                    artifact_inputs=("api_map", "schema_v2"),
                    context_notes="Must preserve v1 header compatibility",
                ),
            ),
        ),
        storage=ledger,
    )
    assert ctx_outcome.applied is True
    assert ctx_outcome.requires_human is False
    assert ctx_outcome.revision is not None
    assert ctx_outcome.revision.version == 2
    assert ctx_outcome.revision.graph["parent_revision_id"] == v1.revision.revision_id
    # Completed upstream unit preserved verbatim without creating a new copy.
    preserved_discover = next(
        u for u in ctx_outcome.work_units if u.profile_snapshot["node_id"] == "discover"
    )
    assert preserved_discover.unit_id == discover_unit.unit_id
    assert preserved_discover.status == WorkUnitStatus.COMPLETED
    impl_v2 = next(
        u for u in ctx_outcome.work_units if u.profile_snapshot["node_id"] == "implement"
    )
    assert impl_v2.profile_snapshot["artifact_inputs"] == ["api_map", "schema_v2"]
    assert impl_v2.profile_snapshot["context_notes"] == "Must preserve v1 header compatibility"

    # Class 2: Plan adjustment adds a parallel audit node within remaining replan budget.
    adj_outcome = planner.apply_change(
        ctx_outcome.revision,
        PlanChangeRequest(
            kind=ChangeBoundaryKind.PLAN_ADJUSTMENT,
            reason="Add parallel security lint step on disjoint write_resources",
            add_nodes=(
                PlanNodeSpec(
                    node_id="sec_lint",
                    title="Security lint",
                    depends_on=("discover",),
                    write_resources=("reports/sec.json",),
                    tier="fast",
                ),
            ),
            node_patches=(
                NodePatch(
                    node_id="verify",
                    depends_on=("implement", "sec_lint"),
                ),
            ),
        ),
        current_units=ctx_outcome.work_units,
        storage=ledger,
    )
    assert adj_outcome.applied is True
    assert adj_outcome.requires_human is False
    assert adj_outcome.revision is not None
    assert adj_outcome.revision.version == 3
    assert "sec_lint" in adj_outcome.topo_order
    # Zero Human Inbox interruptions for autonomous classes 1 & 2.
    assert ledger.list_inbox_items(goal_id="goal-replan", inbox_type=InboxType.HUMAN) == []
    assert [r.version for r in ledger.list_plan_revisions("goal-replan")] == [1, 2, 3]
    assert ledger.verify_ledger_chain() is True


@pytest.mark.contract("G2-C2")
def test_completed_work_unit_is_immutable_on_patch_and_remove(tmp_path: Path) -> None:
    ledger = SQLiteLedger(tmp_path / "immutable.db")
    v1 = ProfileEngine().expand_plan_v1(
        _make_sample_profile(),
        goal_id="goal-imm",
        storage=ledger,
    )
    discover_unit = next(u for u in v1.work_units if u.profile_snapshot["node_id"] == "discover")
    assert ledger.update_work_unit_status(discover_unit.unit_id, WorkUnitStatus.COMPLETED) is True

    planner = DynamicPlanner()
    with pytest.raises(ImmutableWorkUnitError, match="discover"):
        planner.apply_change(
            v1.revision,
            PlanChangeRequest(
                kind=ChangeBoundaryKind.PLAN_ADJUSTMENT,
                reason="Attempt to rewrite completed upstream node",
                node_patches=(NodePatch(node_id="discover", title="Mutated"),),
            ),
            storage=ledger,
        )

    with pytest.raises(ImmutableWorkUnitError, match="discover"):
        planner.apply_change(
            v1.revision,
            PlanChangeRequest(
                kind=ChangeBoundaryKind.PLAN_ADJUSTMENT,
                reason="Attempt to remove completed upstream node",
                remove_node_ids=("discover",),
            ),
            storage=ledger,
        )

    # No malformed v2 revision was persisted.
    assert [r.version for r in ledger.list_plan_revisions("goal-imm")] == [1]


@pytest.mark.contract("G2-C2")
def test_replan_budget_exhaustion_escalates_to_human_inbox(tmp_path: Path) -> None:
    ledger = SQLiteLedger(tmp_path / "budget.db")
    v1 = ProfileEngine().expand_plan_v1(
        _make_sample_profile(max_replan_rounds=1),
        goal_id="goal-budget",
        storage=ledger,
    )
    planner = DynamicPlanner()

    # Round 1 uses the single allowed replan budget (v1 -> v2).
    r1 = planner.apply_change(
        v1.revision,
        PlanChangeRequest(
            kind=ChangeBoundaryKind.PLAN_ADJUSTMENT,
            reason="First allowed adjustment",
            node_patches=(NodePatch(node_id="verify", title="Verify v2"),),
        ),
        storage=ledger,
    )
    assert r1.applied is True
    assert r1.revision is not None and r1.revision.version == 2

    # Round 2 exceeds max_replan_rounds=1 -> blocked + escalated to Human Inbox.
    r2 = planner.apply_change(
        r1.revision,
        PlanChangeRequest(
            kind=ChangeBoundaryKind.PLAN_ADJUSTMENT,
            reason="Second adjustment over budget",
            node_patches=(NodePatch(node_id="verify", title="Verify v3"),),
        ),
        storage=ledger,
    )
    assert r2.applied is False
    assert r2.reason == "replan_budget_exceeded"
    assert r2.requires_human is True
    assert r2.inbox_item_id is not None

    inbox = ledger.list_inbox_items(goal_id="goal-budget", inbox_type=InboxType.HUMAN)
    assert len(inbox) == 1
    assert inbox[0].kind == InboxKind.ESCALATION
    assert inbox[0].payload["replan_rounds_used"] == 1
    assert [r.version for r in ledger.list_plan_revisions("goal-budget")] == [1, 2]
    assert ledger.verify_ledger_chain() is True


@pytest.mark.contract("G2-C2")
def test_goal_expansion_archived_as_follow_up_without_human_inbox_interruption(
    tmp_path: Path,
) -> None:
    ledger = SQLiteLedger(tmp_path / "expansion.db")
    v1 = ProfileEngine().expand_plan_v1(
        _make_sample_profile(),
        goal_id="goal-exp",
        storage=ledger,
    )
    planner = DynamicPlanner()

    outcome = planner.apply_change(
        v1.revision,
        PlanChangeRequest(
            kind=ChangeBoundaryKind.GOAL_EXPANSION,
            reason="Worker noticed legacy telemetry could also be refactored",
            proposal_summary="Follow-up: refactor legacy telemetry module in next Goal",
        ),
        storage=ledger,
    )
    assert outcome.applied is False
    assert outcome.requires_human is False
    assert outcome.follow_up_archived is True
    assert outcome.follow_up_proposal == "Follow-up: refactor legacy telemetry module in next Goal"
    assert outcome.inbox_item_id is None
    # Strictly zero Human Inbox interruptions and no new revision created.
    assert ledger.list_inbox_items(goal_id="goal-exp", inbox_type=InboxType.HUMAN) == []
    assert [r.version for r in ledger.list_plan_revisions("goal-exp")] == [1]
    events = [e.event_type for e in ledger.list_events("goal-exp")]
    assert "follow_up_proposal_archived" in events
    assert ledger.verify_ledger_chain() is True


@pytest.mark.contract("G2-C2")
def test_permission_or_risk_expansion_pauses_and_escalates_to_human_inbox(
    tmp_path: Path,
) -> None:
    ledger = SQLiteLedger(tmp_path / "perm.db")
    v1 = ProfileEngine().expand_plan_v1(
        _make_sample_profile(),
        goal_id="goal-perm",
        storage=ledger,
    )
    planner = DynamicPlanner()

    outcome = planner.apply_change(
        v1.revision,
        PlanChangeRequest(
            kind=ChangeBoundaryKind.PERMISSION_OR_RISK_EXPANSION,
            reason="Step requires outbound production webhook write access",
            requested_permissions={"network": True, "target": "https://prod.api.example.com"},
        ),
        storage=ledger,
    )
    assert outcome.applied is False
    assert outcome.requires_human is True
    assert outcome.inbox_item_id is not None

    inbox = ledger.list_inbox_items(goal_id="goal-perm", inbox_type=InboxType.HUMAN)
    assert len(inbox) == 1
    assert inbox[0].kind == InboxKind.ESCALATION
    assert inbox[0].payload["boundary_kind"] == ChangeBoundaryKind.PERMISSION_OR_RISK_EXPANSION.value
    assert [r.version for r in ledger.list_plan_revisions("goal-perm")] == [1]
    assert ledger.verify_ledger_chain() is True


@pytest.mark.contract("G2-C2")
def test_replan_rejects_cycles_and_unknown_dependencies_fail_closed(tmp_path: Path) -> None:
    ledger = SQLiteLedger(tmp_path / "failclosed.db")
    v1 = ProfileEngine().expand_plan_v1(
        _make_sample_profile(),
        goal_id="goal-fc",
        storage=ledger,
    )
    planner = DynamicPlanner()

    with pytest.raises(PlanCycleError):
        planner.apply_change(
            v1.revision,
            PlanChangeRequest(
                kind=ChangeBoundaryKind.PLAN_ADJUSTMENT,
                reason="Introduce cycle discover -> verify -> discover",
                node_patches=(NodePatch(node_id="discover", depends_on=("verify",)),),
            ),
            storage=ledger,
        )

    with pytest.raises(ProfileValidationError, match="unknown dependency"):
        planner.apply_change(
            v1.revision,
            PlanChangeRequest(
                kind=ChangeBoundaryKind.PLAN_ADJUSTMENT,
                reason="Reference missing node",
                node_patches=(NodePatch(node_id="verify", depends_on=("ghost_node",)),),
            ),
            storage=ledger,
        )
