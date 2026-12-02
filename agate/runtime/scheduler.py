"""Agateon v0.9.0 M2 Multi-WorkUnit Dependency & Scope-Disjoint Batch Scheduler (TAG0053 Wave 2).

Provides bounded, inspectable multi-WorkUnit scheduling for a Task:
  - Validates dependency references and detects dependency cycles (`DependencyCycleError`);
  - Identifies ready WorkUnits whose `depends_on` predecessors have all reached `SUCCEEDED`;
  - Partitions ready WorkUnits into conflict-free parallel batches by checking pairwise
    `ScopeSpec` and `expected_outputs` path overlap (preventing two concurrent WorkUnits
    from modifying overlapping repository files);
  - Integrates with `RuntimeEngine`, `resolve_and_compose_profiles`, and `DispatchTierRouter`.
"""

from __future__ import annotations

import posixpath
from dataclasses import dataclass, field

from agate.core.models import (
    AssuranceRecord,
    Dispatch,
    ProfileSpec,
    WorkUnit,
)
from agate.profiles.composer import compose_profiles, resolve_and_compose_profiles
from agate.runtime.engine import RuntimeEngine
from agate.runtime.tier_router import DispatchTierRouter


class DependencyCycleError(ValueError):
    """Raised when WorkUnit dependencies contain a cycle or unknown wu_id reference."""


def _norm_prefix(p: str) -> str:
    raw = p.replace("\\", "/").strip()
    while raw.startswith("./"):
        raw = raw[2:]
    return posixpath.normpath(raw.rstrip("/")).lower() if raw else ""


def _paths_overlap(p1: str, p2: str) -> bool:
    n1 = _norm_prefix(p1)
    n2 = _norm_prefix(p2)
    if not n1 or not n2:
        # An empty/root path overlaps everything
        return True
    if n1 == n2:
        return True
    return n1.startswith(n2 + "/") or n2.startswith(n1 + "/")


def work_units_touch_overlapping_scope(wu_a: WorkUnit, wu_b: WorkUnit) -> bool:
    """Return True if two WorkUnits could write to overlapping repository paths."""
    paths_a = list(wu_a.scope.included_paths) + list(wu_a.expected_outputs)
    paths_b = list(wu_b.scope.included_paths) + list(wu_b.expected_outputs)
    if not paths_a or not paths_b:
        return True
    for pa in paths_a:
        for pb in paths_b:
            if _paths_overlap(pa, pb):
                return True
    return False


def get_wu_depends_on(wu: WorkUnit) -> list[str]:
    raw = wu.recovery_policy.get("depends_on")
    if isinstance(raw, list):
        return [str(x) for x in raw if str(x).strip()]
    return []


def get_wu_tier(wu: WorkUnit) -> str | None:
    raw = wu.recovery_policy.get("tier")
    return str(raw).strip() if isinstance(raw, str) and raw.strip() else None


def get_wu_role(wu: WorkUnit) -> str | None:
    raw = wu.recovery_policy.get("role")
    return str(raw).strip() if isinstance(raw, str) and raw.strip() else None


def validate_work_unit_dependencies(work_units: list[WorkUnit]) -> list[str]:
    """Validate dependency references and return a valid topological order, or raise DependencyCycleError."""
    by_id: dict[str, WorkUnit] = {w.wu_id: w for w in work_units}
    in_degree: dict[str, int] = {w.wu_id: 0 for w in work_units}
    dependents: dict[str, list[str]] = {w.wu_id: [] for w in work_units}

    for wu in work_units:
        for dep_id in get_wu_depends_on(wu):
            if dep_id not in by_id:
                raise DependencyCycleError(
                    f"WorkUnit {wu.wu_id!r} 依赖了不存在的 WorkUnit: {dep_id!r}"
                )
            if dep_id == wu.wu_id:
                raise DependencyCycleError(f"WorkUnit {wu.wu_id!r} 不能依赖自身")
            in_degree[wu.wu_id] += 1
            dependents[dep_id].append(wu.wu_id)

    queue: list[str] = [w.wu_id for w in work_units if in_degree[w.wu_id] == 0]
    topo: list[str] = []
    while queue:
        cur = queue.pop(0)
        topo.append(cur)
        for nxt in dependents[cur]:
            in_degree[nxt] -= 1
            if in_degree[nxt] == 0:
                queue.append(nxt)

    if len(topo) != len(work_units):
        cycle_nodes = sorted(set(by_id.keys()) - set(topo))
        raise DependencyCycleError(f"WorkUnit 依赖图存在环路: {cycle_nodes}")
    return topo


@dataclass
class BatchExecutionSummary:
    """Summary of one scheduled wave/batch of WorkUnits."""

    batch_no: int
    scheduled_wu_ids: list[str] = field(default_factory=list)
    results: dict[str, tuple[Dispatch, AssuranceRecord | None]] = field(default_factory=dict)


class WorkUnitScheduler:
    """Schedules multi-WorkUnit execution with dependency gating, scope-disjoint batching, and tier routing."""

    def __init__(
        self,
        engine: RuntimeEngine,
        tier_router: DispatchTierRouter | None = None,
        profile_registry: dict[str, ProfileSpec] | None = None,
    ) -> None:
        self.engine = engine
        self.tier_router = tier_router or DispatchTierRouter()
        self.profile_registry: dict[str, ProfileSpec] = dict(profile_registry or {})

    def register_profile(self, profile: ProfileSpec) -> None:
        self.profile_registry[profile.profile_id] = profile

    def list_ready_work_units(self, task_id: str) -> list[WorkUnit]:
        """Return WorkUnits in `READY` status whose `depends_on` predecessors are all `SUCCEEDED`."""
        all_wus = self.engine.store.list_work_units(task_id)
        validate_work_unit_dependencies(all_wus)
        status_by_id = {w.wu_id: w.status for w in all_wus}

        ready: list[WorkUnit] = []
        for wu in all_wus:
            if wu.status != "READY":
                continue
            deps = get_wu_depends_on(wu)
            if all(status_by_id.get(d) == "SUCCEEDED" for d in deps):
                ready.append(wu)
        return ready

    def plan_disjoint_parallel_batch(self, ready_wus: list[WorkUnit]) -> list[WorkUnit]:
        """Select a maximal subset of `ready_wus` with pairwise disjoint file scopes."""
        batch: list[WorkUnit] = []
        for candidate in ready_wus:
            if any(work_units_touch_overlapping_scope(candidate, existing) for existing in batch):
                continue
            batch.append(candidate)
        return batch

    def resolve_effective_profile_for_wu(
        self,
        wu: WorkUnit,
        fallback_profile: ProfileSpec,
    ) -> tuple[ProfileSpec, str]:
        """Compose bound profiles for `wu` and apply `DispatchTierRouter`."""
        bindings = [b for b in wu.profile_bindings if b]
        if not bindings:
            base_prof = fallback_profile
        else:
            resolved_list: list[ProfileSpec] = []
            for b in bindings:
                for part in b.split("+"):
                    pid = part.strip()
                    if not pid:
                        continue
                    if pid in self.profile_registry:
                        resolved_list.append(self.profile_registry[pid])
                    else:
                        resolved_list.append(resolve_and_compose_profiles([pid]))
            base_prof = compose_profiles(resolved_list) if resolved_list else fallback_profile

        routed_prof, tier_name = self.tier_router.route_profile(
            base_prof,
            explicit_tier=get_wu_tier(wu),
            role_or_key=get_wu_role(wu) or wu.wu_id,
        )
        return routed_prof, tier_name

    def run_task_until_settled(
        self,
        task_id: str,
        default_profile: ProfileSpec,
    ) -> list[BatchExecutionSummary]:
        """Execute ready scope-disjoint batches in waves until all WorkUnits succeed or a blocker occurs."""
        summaries: list[BatchExecutionSummary] = []
        batch_no = 0

        while True:
            ready_wus = self.list_ready_work_units(task_id)
            if not ready_wus:
                break
            batch = self.plan_disjoint_parallel_batch(ready_wus)
            if not batch:
                break
            batch_no += 1
            summary = BatchExecutionSummary(
                batch_no=batch_no,
                scheduled_wu_ids=[w.wu_id for w in batch],
            )
            any_blocked_or_failed = False
            for wu in batch:
                eff_prof, _tier = self.resolve_effective_profile_for_wu(wu, default_profile)
                disp, rec = self.engine.execute_work_unit(wu.wu_id, eff_prof)
                summary.results[wu.wu_id] = (disp, rec)
                updated_wu = self.engine.store.get_work_unit(wu.wu_id)
                if updated_wu is None or updated_wu.status != "SUCCEEDED":
                    any_blocked_or_failed = True
            summaries.append(summary)
            if any_blocked_or_failed:
                break

        # Finalize Task state based on aggregate WorkUnit states
        all_wus = self.engine.store.list_work_units(task_id)
        cur_task = self.engine.store.get_task(task_id)
        if cur_task is not None and all_wus:
            statuses = {w.status for w in all_wus}
            if all(s == "SUCCEEDED" for s in statuses):
                if cur_task.status != "COMPLETED":
                    if cur_task.status in ("READY", "BLOCKED", "FAILED"):
                        self.engine.store.transition_task(task_id, "ACTIVE", reason="finalize_multi_wu")
                    self.engine.store.transition_task(task_id, "COMPLETED", reason="all_work_units_succeeded")
            elif "FAILED" in statuses:
                if cur_task.status != "FAILED":
                    if cur_task.status in ("READY", "BLOCKED", "COMPLETED"):
                        self.engine.store.transition_task(task_id, "ACTIVE", reason="multi_wu_failed")
                    self.engine.store.transition_task(task_id, "FAILED", reason="work_unit_failed")
            elif (statuses & {"BLOCKED", "READY", "PENDING"}) and cur_task.status == "COMPLETED":
                self.engine.store.transition_task(task_id, "ACTIVE", reason="remaining_work_units_pending")

        return summaries
