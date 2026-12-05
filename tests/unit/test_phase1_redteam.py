"""Phase 1 red-team regression tests (T198).

Covers P1 security & contract invariants discovered during the T198 diff audit:
1. Profile DAG write_resources path normalization (`..` collapse & escape rejection)
   so conflicting writers cannot bypass serialization into parallel batches.
2. DynamicPlanner CONTEXT_UPDATE cannot smuggle add/remove nodes past replan budget,
   overlapping patch+remove fails closed with ReplanError, and newly added nodes
   cannot implicitly mutate a COMPLETED node's dependencies via artifact_outputs.
3. SkillLifecycleManager.register_skill cannot resurrect a REVOKED skill (or
   overwrite/downgrade an existing skill_id).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from agateon.control.planner import (
    ChangeBoundaryKind,
    DynamicPlanner,
    ImmutableWorkUnitError,
    NodePatch,
    PlanChangeRequest,
    ReplanError,
)
from agateon.control.profile import (
    PlanNodeSpec,
    ProfileEngine,
    ProfileValidationError,
    schedule_dag_batches,
)
from agateon.control.skills import SkillLifecycleError, SkillLifecycleManager
from agateon.domain.models import Profile, SkillLifecycle, WorkUnitStatus
from agateon.storage import SQLiteLedger


def _make_profile(nodes: list[dict], *, max_replan_rounds: int = 1) -> Profile:
    return Profile(
        profile_id="prof-rt",
        name="RedTeam Profile",
        version=1,
        spec={
            "intent_contract_template": {"default_risk": "medium"},
            "task_flow_blueprint": {"nodes": nodes},
            "stage_skills": {},
            "isolation_policy": {"workspace_mode": "git_worktree"},
            "verification_contract": {"min_tier": 1},
            "routing_and_budget": {
                "default_tier": "standard",
                "max_replan_rounds": max_replan_rounds,
                "max_retries": 1,
            },
        },
    )


def test_profile_write_resources_normalizes_dotdot_and_blocks_escape() -> None:
    profile = _make_profile(
        [
            {
                "id": "writer_a",
                "title": "Writer A",
                "write_resources": ["src/sub/../shared/out.py"],
            },
            {
                "id": "writer_b",
                "title": "Writer B",
                "write_resources": ["src/shared/out.py"],
            },
        ]
    )
    expanded = ProfileEngine().expand_plan_v1(profile, goal_id="goal-rt-1")
    # Both writers resolve to src/shared/out.py and MUST be serialized into 2 batches.
    assert len(expanded.batches) == 2
    assert expanded.batches[0].parallel is False
    assert expanded.serialized_conflicts

    # Escaping workspace with leading '..' MUST fail closed.
    bad_profile = _make_profile(
        [
            {
                "id": "escape_node",
                "title": "Escape",
                "write_resources": ["../../etc/passwd"],
            }
        ]
    )
    with pytest.raises(ProfileValidationError, match="escapes workspace"):
        ProfileEngine().validate(bad_profile)

    # Direct schedule_dag_batches check with clean normalized specs remains deterministic.
    topo, batches, _ = schedule_dag_batches(
        (
            PlanNodeSpec(node_id="a", title="A", write_resources=("x/file.txt",)),
            PlanNodeSpec(node_id="b", title="B", write_resources=("y/file.txt",)),
        )
    )
    assert topo == ("a", "b")
    assert len(batches) == 1 and batches[0].parallel is True


def test_planner_blocks_context_update_smuggling_patch_remove_clash_and_completed_dep_mutation(
    tmp_path: Path,
) -> None:
    ledger = SQLiteLedger(tmp_path / "rt_planner.db")
    profile = _make_profile(
        [
            {
                "id": "done_step",
                "title": "Completed Step",
                "artifact_inputs": ["ext_spec"],
                "artifact_outputs": ["a_out"],
                "write_resources": ["docs/a.md"],
            },
            {
                "id": "next_step",
                "title": "Next Step",
                "depends_on": ["done_step"],
                "write_resources": ["src/b.py"],
            },
        ],
        max_replan_rounds=1,
    )
    v1 = ProfileEngine().expand_plan_v1(profile, goal_id="goal-rt-2", storage=ledger)
    done_unit = next(u for u in v1.work_units if u.profile_snapshot["node_id"] == "done_step")
    assert ledger.update_work_unit_status(done_unit.unit_id, WorkUnitStatus.COMPLETED) is True

    planner = DynamicPlanner()

    # 1. CONTEXT_UPDATE cannot smuggle add_nodes or remove_node_ids past PLAN_ADJUSTMENT budget
    with pytest.raises(ReplanError, match="CONTEXT_UPDATE cannot add or remove nodes"):
        planner.apply_change(
            v1.revision,
            PlanChangeRequest(
                kind=ChangeBoundaryKind.CONTEXT_UPDATE,
                reason="Smuggle new node",
                add_nodes=(PlanNodeSpec(node_id="extra", title="Extra"),),
            ),
            storage=ledger,
        )

    # 2. Same node in remove_node_ids and node_patches raises structured ReplanError
    with pytest.raises(ReplanError, match="Cannot both remove and patch"):
        planner.apply_change(
            v1.revision,
            PlanChangeRequest(
                kind=ChangeBoundaryKind.PLAN_ADJUSTMENT,
                reason="Conflicting patch and remove",
                remove_node_ids=("next_step",),
                node_patches=(NodePatch(node_id="next_step", title="Ghost"),),
            ),
            storage=ledger,
        )

    # 3. Adding a node that produces an artifact_input of a COMPLETED node must not mutate its deps
    with pytest.raises(ImmutableWorkUnitError, match="done_step"):
        planner.apply_change(
            v1.revision,
            PlanChangeRequest(
                kind=ChangeBoundaryKind.PLAN_ADJUSTMENT,
                reason="Inject upstream producer for already-completed node",
                add_nodes=(
                    PlanNodeSpec(
                        node_id="retro_producer",
                        title="Retroactive Producer",
                        artifact_outputs=("ext_spec",),
                    ),
                ),
            ),
            storage=ledger,
        )


def test_skill_reregistration_cannot_resurrect_revoked_skill(tmp_path: Path) -> None:
    store = SQLiteLedger(tmp_path / "rt_skills.db")
    manager = SkillLifecycleManager(store)

    pkg, _ = manager.register_skill(
        skill_id="sk-revoked-check",
        name="safe-tool",
        source_uri="https://skills.example.org/safe-tool@1.0.0",
        pinned_version="1.0.0",
        raw_content="# Safe\nDo safe formatting.\n",
        goal_id="goal-rt-3",
    )
    assert pkg.lifecycle_state == SkillLifecycle.CANDIDATE

    revoked = manager.revoke("sk-revoked-check", reason="security advisory", goal_id="goal-rt-3")
    assert revoked.lifecycle_state == SkillLifecycle.REVOKED

    # Re-registering the same skill_id MUST fail closed and never resurrect REVOKED -> CANDIDATE
    with pytest.raises(SkillLifecycleError, match="already exists in state revoked"):
        manager.register_skill(
            skill_id="sk-revoked-check",
            name="safe-tool",
            source_uri="https://skills.example.org/safe-tool@1.0.1",
            pinned_version="1.0.1",
            raw_content="# Safe\nUpdated safe formatting.\n",
            goal_id="goal-rt-3",
        )

    persisted = store.get_skill("sk-revoked-check")
    assert persisted is not None
    assert persisted.lifecycle_state == SkillLifecycle.REVOKED
