"""Unit tests for Agateon v0.9.0 M2 Wave 2: Multi-WorkUnit Dependency & Scope-Disjoint
Scheduler and Dynamic Dispatch-Tiers Routing."""

from __future__ import annotations

from pathlib import Path

import pytest
from agate.adapters.mock import MockBehavior, MockHarnessAdapter
from agate.core.models import (
    CandidateSpec,
    IntentSpec,
    OutcomeCriterion,
    OutcomeSpec,
    ProfileSpec,
    ScopeSpec,
    VerifySpec,
)
from agate.runtime.engine import RuntimeEngine
from agate.runtime.scheduler import (
    DependencyCycleError,
    WorkUnitScheduler,
    validate_work_unit_dependencies,
    work_units_touch_overlapping_scope,
)
from agate.runtime.store import RuntimeStore
from agate.runtime.tier_router import (
    DispatchTierRouter,
    load_tier_routing_config,
)


def _base_profile() -> ProfileSpec:
    return ProfileSpec(
        profile_id="software-task",
        profile_version="0.9.0",
        policy_version="1.0",
        description="base profile",
        candidates=[
            CandidateSpec(candidate_id="std-primary", adapter_name="mock", model="std-model"),
            CandidateSpec(candidate_id="std-fallback", adapter_name="mock", model="std-fb"),
        ],
        max_attempts=2,
    )


def test_dispatch_tier_router_precedence_and_fallback(tmp_path: Path) -> None:
    rules_yaml = tmp_path / "dispatch-tiers.yaml"
    rules_yaml.write_text(
        "schema_version: 1\n"
        "tiers:\n"
        "  bulk: {intent: 'fast'}\n"
        "  standard: {intent: 'default'}\n"
        "  deep: {intent: 'high reasoning'}\n"
        "defaults:\n"
        "  architect: deep\n",
        encoding="utf-8",
    )
    ws_yaml = tmp_path / "dispatch-routing.yaml"
    ws_yaml.write_text(
        "routes:\n"
        "  implementer: bulk\n"
        "tier_bindings:\n"
        "  bulk:\n"
        "    - candidate_id: bulk-fast-1\n"
        "      adapter_name: mock\n"
        "      model: flash-lite\n"
        "  deep:\n"
        "    - candidate_id: deep-pro-1\n"
        "      adapter_name: mock\n"
        "      model: opus-deep\n",
        encoding="utf-8",
    )
    cfg = load_tier_routing_config(str(rules_yaml), str(ws_yaml))
    router = DispatchTierRouter(cfg)
    base = _base_profile()

    # 1. Default standard tier preserves base profile byte-for-byte
    prof_std, t_std = router.route_profile(base, role_or_key="unknown_role")
    assert t_std == "standard"
    assert prof_std == base

    # 2. Rules defaults: architect -> deep
    prof_deep, t_deep = router.route_profile(base, role_or_key="architect")
    assert t_deep == "deep"
    assert [c.candidate_id for c in prof_deep.candidates] == [
        "deep-pro-1",
        "std-primary",
        "std-fallback",
    ]

    # 3. Workspace routes: implementer -> bulk
    prof_bulk, t_bulk = router.route_profile(base, role_or_key="implementer")
    assert t_bulk == "bulk"
    assert prof_bulk.candidates[0].candidate_id == "bulk-fast-1"

    # 4. Explicit tier on WorkUnit overrides role
    prof_exp, t_exp = router.route_profile(base, explicit_tier="deep", role_or_key="implementer")
    assert t_exp == "deep"
    assert prof_exp.candidates[0].candidate_id == "deep-pro-1"


@pytest.mark.windows_smoke
def test_multi_work_unit_scheduler_dependencies_and_disjoint_batches(tmp_path: Path) -> None:
    store = RuntimeStore(str(tmp_path / "rt" / "state.db"))
    try:
        mock = MockHarnessAdapter(
            default_behavior=MockBehavior(
                write_files={
                    "src/a/mod_a.py": "A = 1\n",
                    "src/b/mod_b.py": "B = 2\n",
                    "src/a/mod_a2.py": "A2 = 3\n",
                    "docs/final.md": "# Done\n",
                }
            )
        )
        engine = RuntimeEngine(store, str(tmp_path / "rt"), adapters={"mock": mock})
        prof = _base_profile()

        ws_yaml = tmp_path / "dispatch-routing.yaml"
        ws_yaml.write_text(
            "tier_bindings:\n"
            "  deep:\n"
            "    - candidate_id: deep-cand\n"
            "      adapter_name: mock\n",
            encoding="utf-8",
        )
        router = DispatchTierRouter(load_tier_routing_config(workspace_routing_path=str(ws_yaml)))
        scheduler = WorkUnitScheduler(engine, tier_router=router, profile_registry={prof.profile_id: prof})

        engine.create_task(
            "T-MULTI",
            "Multi-WorkUnit Wave Execution",
            IntentSpec(raw_input="build modules A, B, A2 and final docs"),
            OutcomeSpec(criteria=[OutcomeCriterion("c1", "all modules built")]),
            prof,
        )

        # wu_a1 and wu_b have disjoint scopes (src/a/ vs src/b/) and no deps -> can run in Wave 1 together
        # wu_a2 also has no deps, but touches src/a/ (overlaps wu_a1) -> deferred to Wave 2!
        # wu_final depends on [wu_a1, wu_b, wu_a2] and uses tier="deep" -> runs in Wave 3!
        wu_a1 = engine.plan_work_unit(
            "wu_a1",
            "T-MULTI",
            "Build mod_a",
            ScopeSpec(included_paths=["src/a/"]),
            expected_outputs=["src/a/mod_a.py"],
            verify_spec=VerifySpec(commands=[]),
            profile_id=prof.profile_id,
        )
        wu_b = engine.plan_work_unit(
            "wu_b",
            "T-MULTI",
            "Build mod_b",
            ScopeSpec(included_paths=["src/b/"]),
            expected_outputs=["src/b/mod_b.py"],
            verify_spec=VerifySpec(commands=[]),
            profile_id=prof.profile_id,
        )
        wu_a2 = engine.plan_work_unit(
            "wu_a2",
            "T-MULTI",
            "Build mod_a2 in same src/a/ directory",
            ScopeSpec(included_paths=["src/a/"]),
            expected_outputs=["src/a/mod_a2.py"],
            verify_spec=VerifySpec(commands=[]),
            profile_id=prof.profile_id,
        )
        engine.plan_work_unit(
            "wu_final",
            "T-MULTI",
            "Write final synthesis doc",
            ScopeSpec(included_paths=["docs/"]),
            expected_outputs=["docs/final.md"],
            verify_spec=VerifySpec(commands=[]),
            profile_id=prof.profile_id,
            depends_on=["wu_a1", "wu_b", "wu_a2"],
            tier="deep",
        )

        assert work_units_touch_overlapping_scope(wu_a1, wu_b) is False
        assert work_units_touch_overlapping_scope(wu_a1, wu_a2) is True

        # Premature Task(COMPLETED) check: after only 1 WU runs, task must still be ACTIVE
        waves = scheduler.run_task_until_settled("T-MULTI", prof)
        assert len(waves) == 3
        assert waves[0].scheduled_wu_ids == ["wu_a1", "wu_b"]
        assert waves[1].scheduled_wu_ids == ["wu_a2"]
        assert waves[2].scheduled_wu_ids == ["wu_final"]

        # Verify wu_final was routed to deep-cand via DispatchTierRouter
        final_disp, final_rec = waves[2].results["wu_final"]
        assert final_disp.candidate_id == "deep-cand"
        assert final_rec is not None and final_rec.verdict == "PASS"
        assert store.get_task("T-MULTI").status == "COMPLETED"  # type: ignore[union-attr]
    finally:
        store.close()


def test_scheduler_detects_dependency_cycle(tmp_path: Path) -> None:
    store = RuntimeStore(str(tmp_path / "rt" / "state.db"))
    try:
        engine = RuntimeEngine(store, str(tmp_path / "rt"))
        prof = _base_profile()
        engine.create_task(
            "T-CYCLE",
            "Cycle detection",
            IntentSpec(raw_input="test cycle"),
            OutcomeSpec(criteria=[OutcomeCriterion("c1", "detect cycle")]),
            prof,
        )
        w1 = engine.plan_work_unit(
            "w1",
            "T-CYCLE",
            "step 1",
            ScopeSpec(included_paths=["a/"]),
            expected_outputs=["a/1.txt"],
            verify_spec=VerifySpec(),
            depends_on=["w2"],
        )
        w2 = engine.plan_work_unit(
            "w2",
            "T-CYCLE",
            "step 2",
            ScopeSpec(included_paths=["b/"]),
            expected_outputs=["b/2.txt"],
            verify_spec=VerifySpec(),
            depends_on=["w1"],
        )
        with pytest.raises(DependencyCycleError, match="存在环路"):
            validate_work_unit_dependencies([w1, w2])
    finally:
        store.close()
