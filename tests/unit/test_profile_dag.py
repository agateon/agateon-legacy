"""Unit tests for 6-element Profile validation, DAG expansion & resource-conflict scheduling (T102)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from agateon.control.profile import (
    REQUIRED_PROFILE_ELEMENTS,
    PlanCycleError,
    ProfileEngine,
    ProfileValidationError,
    validate_profile,
)
from agateon.domain.models import Profile, SkillLifecycle, WorkUnitStatus
from agateon.storage import SQLiteLedger


def _make_valid_spec(nodes: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    default_nodes = [
        {
            "id": "design",
            "title": "Design module boundaries",
            "artifact_outputs": ["spec.json"],
            "write_resources": ["docs/design.md"],
            "tier": "fast",
        },
        {
            "id": "impl_api",
            "title": "Implement API slice",
            "artifact_inputs": ["spec.json"],
            "artifact_outputs": ["api.patch"],
            "write_resources": ["src/api/routes.py"],
            "tier": "standard",
        },
        {
            "id": "impl_cli",
            "title": "Implement CLI slice",
            "depends_on": ["design"],
            "artifact_outputs": ["cli.patch"],
            "write_resources": ["src/cli/main.py"],
            "tier": "standard",
        },
        {
            "id": "impl_api_ext",
            "title": "Extend API handlers (conflicts with impl_api)",
            "depends_on": ["design"],
            "write_resources": ["src/api/routes.py"],
            "tier": "standard",
        },
        {
            "id": "verify",
            "title": "Run integration verification",
            "depends_on": ["impl_api", "impl_cli", "impl_api_ext"],
            "artifact_inputs": ["api.patch", "cli.patch"],
            "write_resources": [],
            "tier": "deep",
        },
    ]
    return {
        "intent_contract_template": {"default_provenance": "user_explicit"},
        "task_flow_blueprint": {"nodes": nodes if nodes is not None else default_nodes},
        "stage_skills": {"impl_api": ["python-backend"], "verify": ["qa-auditor"]},
        "isolation_policy": {"isolator": "git_worktree", "allow_network": False},
        "verification_contract": {"tier1": ["pytest", "ruff"], "tier2_on_gaps": True},
        "routing_and_budget": {
            "default_tier": "standard",
            "max_replan_rounds": 3,
            "max_retries": 2,
        },
    }


def _make_profile(spec: dict[str, Any] | None = None) -> Profile:
    return Profile(
        profile_id="prof-feature-v1",
        name="Feature Delivery Profile",
        version=1,
        spec=spec if spec is not None else _make_valid_spec(),
        lifecycle_state=SkillLifecycle.VERIFIED,
    )


@pytest.mark.contract("G2-C1")
def test_profile_dag_expands_parallel_disjoint_and_serializes_write_conflicts(
    tmp_path: Path,
) -> None:
    ledger = SQLiteLedger(tmp_path / "agateon.db")
    engine = ProfileEngine()
    profile = _make_profile()

    expanded = engine.expand_plan_v1(profile, goal_id="goal-g2-c1", storage=ledger)

    assert expanded.revision.version == 1
    assert expanded.revision.goal_id == "goal-g2-c1"
    assert len(expanded.work_units) == 5
    assert all(u.status == WorkUnitStatus.PENDING for u in expanded.work_units)

    # Batch 0: root node `design` (serial)
    assert expanded.batches[0].node_ids == ("design",)
    assert expanded.batches[0].parallel is False

    # Batch 1: `impl_api` and `impl_cli` have disjoint write_resources -> parallel!
    # `impl_api_ext` conflicts on `src/api/routes.py` -> serialized to Batch 2!
    assert expanded.batches[1].node_ids == ("impl_api", "impl_cli")
    assert expanded.batches[1].parallel is True

    assert expanded.batches[2].node_ids == ("impl_api_ext",)
    assert expanded.batches[2].parallel is False
    assert ("impl_api", "impl_api_ext", "src/api/routes.py") in expanded.serialized_conflicts

    # Batch 3: `verify` waits for all 3 implementation nodes
    assert expanded.batches[3].node_ids == ("verify",)
    assert expanded.batches[3].parallel is False

    # Artifact producer edge (`spec.json`) automatically wired design -> impl_api
    unit_by_node = {u.profile_snapshot["node_id"]: u for u in expanded.work_units}
    assert "design" in unit_by_node["impl_api"].profile_snapshot["depends_on"]
    assert unit_by_node["impl_api"].profile_snapshot["skills"] == ["python-backend"]
    assert unit_by_node["impl_api"].profile_snapshot["parallel"] is True
    assert unit_by_node["impl_api_ext"].profile_snapshot["parallel"] is False

    # Persisted cleanly via ControlPlaneStoragePort with intact SHA-256 ledger
    assert ledger.get_profile(profile.profile_id) is not None
    assert ledger.get_plan_revision(expanded.revision.revision_id) is not None
    assert len(ledger.list_work_units(expanded.revision.revision_id)) == 5
    assert ledger.verify_ledger_chain() is True


@pytest.mark.contract("G2-C1")
def test_profile_dag_serializes_ancestor_descendant_directory_write_conflict() -> None:
    nodes = [
        {"id": "a", "title": "Write package dir", "write_resources": ["src/pkg"]},
        {"id": "b", "title": "Write nested file", "write_resources": ["src/pkg/mod.py"]},
        {"id": "c", "title": "Write unrelated doc", "write_resources": ["docs/guide.md"]},
    ]
    engine = ProfileEngine()
    expanded = engine.expand_plan_v1(_make_profile(_make_valid_spec(nodes)), goal_id="goal-dir")

    # `a` and `c` run in parallel in batch 0; `b` is serialized into batch 1 due to `src/pkg` prefix conflict
    assert expanded.batches[0].node_ids == ("a", "c")
    assert expanded.batches[0].parallel is True
    assert expanded.batches[1].node_ids == ("b",)
    assert expanded.batches[1].parallel is False
    assert ("a", "b", "src/pkg/mod.py") in expanded.serialized_conflicts


@pytest.mark.contract("G2-C1")
@pytest.mark.parametrize("missing_key", REQUIRED_PROFILE_ELEMENTS)
def test_profile_validation_fails_closed_when_any_of_6_elements_missing(
    missing_key: str,
) -> None:
    spec = _make_valid_spec()
    del spec[missing_key]
    with pytest.raises(ProfileValidationError, match=missing_key):
        validate_profile(_make_profile(spec))


@pytest.mark.contract("G2-C1")
def test_profile_validation_fails_closed_on_cycles_and_unknown_dependencies() -> None:
    # 1. Direct / multi-node cycle
    cycle_nodes = [
        {"id": "n1", "title": "Node 1", "depends_on": ["n2"]},
        {"id": "n2", "title": "Node 2", "depends_on": ["n1"]},
    ]
    with pytest.raises(PlanCycleError, match="n1, n2"):
        validate_profile(_make_profile(_make_valid_spec(cycle_nodes)))

    # 2. Self-dependency cycle
    self_cycle = [{"id": "solo", "title": "Solo", "depends_on": ["solo"]}]
    with pytest.raises(PlanCycleError, match="solo"):
        validate_profile(_make_profile(_make_valid_spec(self_cycle)))

    # 3. Unknown dependency reference
    unknown_dep = [{"id": "n1", "title": "Node 1", "depends_on": ["ghost"]}]
    with pytest.raises(ProfileValidationError, match="unknown dependency 'ghost'"):
        validate_profile(_make_profile(_make_valid_spec(unknown_dep)))

    # 4. Invalid tier in routing_and_budget
    bad_tier_spec = _make_valid_spec()
    bad_tier_spec["routing_and_budget"]["default_tier"] = "ultra-max"
    with pytest.raises(ProfileValidationError, match="default_tier"):
        validate_profile(_make_profile(bad_tier_spec))
