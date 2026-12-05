"""6-element Profile validation, DAG expansion, and write-resource conflict scheduler.

Implements Goal G2-C1:
- Strictly validates all 6 required Profile elements from PRODUCT-BASELINE.md §3.2:
  1. `intent_contract_template`
  2. `task_flow_blueprint`
  3. `stage_skills`
  4. `isolation_policy`
  5. `verification_contract`
  6. `routing_and_budget`
- Expands a validated Profile blueprint into `PlanRevision v1` + ordered `WorkUnit`s.
- Topologically orders nodes by explicit `depends_on` and upstream `artifact_outputs`
  -> `artifact_inputs` edges; marks conflict-free ready nodes parallel within a batch
  and automatically serializes nodes that have overlapping `write_resources`.
- Fail-Closed: missing elements, invalid tiers/budgets, unknown dependencies, or
  dependency cycles raise structured exceptions and never produce malformed plans.

Strict hexagonal boundary:
- Imports ONLY stdlib, `agateon.domain.models`, and `agateon.plugins.protocols`.
- Never imports `agateon.storage`, `agateon.isolation`, or `agateon.adapters`.
"""

from __future__ import annotations

import posixpath
import uuid
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from agateon.domain.models import PlanRevision, Profile, WorkUnit, WorkUnitStatus
from agateon.plugins.protocols import ControlPlaneStoragePort

REQUIRED_PROFILE_ELEMENTS: tuple[str, ...] = (
    "intent_contract_template",
    "task_flow_blueprint",
    "stage_skills",
    "isolation_policy",
    "verification_contract",
    "routing_and_budget",
)

VALID_TIERS: frozenset[str] = frozenset({"fast", "standard", "deep"})


class ProfileValidationError(ValueError):
    """Raised when a Profile violates 6-element schema or DAG structural invariants."""


class PlanCycleError(ProfileValidationError):
    """Raised when a Profile task flow blueprint contains a dependency cycle."""

    def __init__(self, cycle_nodes: Sequence[str]) -> None:
        self.cycle_nodes = tuple(sorted(cycle_nodes))
        super().__init__(f"Dependency cycle detected among nodes: {', '.join(self.cycle_nodes)}")


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def _normalize_resource(raw: str) -> str:
    cleaned = raw.strip().replace("\\", "/")
    if not cleaned:
        return ""
    normalized = posixpath.normpath(cleaned).strip("/")
    if normalized in {"", "."}:
        return ""
    if normalized == ".." or normalized.startswith("../"):
        raise ProfileValidationError(f"Write resource escapes workspace: {raw!r}")
    return normalized


def _resources_conflict(res_a: str, res_b: str) -> bool:
    """Return True if two normalized write resources are identical or ancestor/descendant."""
    if not res_a or not res_b:
        return False
    return (
        res_a == res_b
        or res_a.startswith(f"{res_b}/")
        or res_b.startswith(f"{res_a}/")
    )


def _find_resource_conflict(
    candidate_resources: tuple[str, ...],
    claimed_by_node: list[tuple[str, tuple[str, ...]]],
) -> tuple[str, str] | None:
    for existing_node, existing_resources in claimed_by_node:
        for cand in candidate_resources:
            for existing in existing_resources:
                if _resources_conflict(cand, existing):
                    return existing_node, cand
    return None


@dataclass(frozen=True, slots=True)
class PlanNodeSpec:
    """Validated, normalized node specification inside a Profile task flow blueprint."""

    node_id: str
    title: str
    depends_on: tuple[str, ...] = ()
    artifact_inputs: tuple[str, ...] = ()
    artifact_outputs: tuple[str, ...] = ()
    write_resources: tuple[str, ...] = ()
    tier: str = "standard"
    skills: tuple[str, ...] = ()
    scope_grant: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.node_id,
            "title": self.title,
            "depends_on": list(self.depends_on),
            "artifact_inputs": list(self.artifact_inputs),
            "artifact_outputs": list(self.artifact_outputs),
            "write_resources": list(self.write_resources),
            "tier": self.tier,
            "skills": list(self.skills),
            "scope_grant": dict(self.scope_grant or {}),
        }


@dataclass(frozen=True, slots=True)
class ScheduledBatch:
    """Execution wave of nodes scheduled together (parallel when len(node_ids) > 1)."""

    batch_index: int
    node_ids: tuple[str, ...]
    parallel: bool
    write_resources: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "batch_index": self.batch_index,
            "node_ids": list(self.node_ids),
            "parallel": self.parallel,
            "write_resources": list(self.write_resources),
        }


@dataclass(frozen=True, slots=True)
class ExpandedPlan:
    """Result of expanding a 6-element Profile into PlanRevision v1 + WorkUnits + batches."""

    revision: PlanRevision
    work_units: tuple[WorkUnit, ...]
    batches: tuple[ScheduledBatch, ...]
    topo_order: tuple[str, ...]
    serialized_conflicts: tuple[tuple[str, str, str], ...]


def validate_profile(profile: Profile) -> tuple[PlanNodeSpec, ...]:
    """Fail-Closed validation of Profile 6 elements, node specs, and DAG structure."""
    if not profile.profile_id.strip():
        raise ProfileValidationError("Profile.profile_id must not be empty")
    if not profile.name.strip():
        raise ProfileValidationError("Profile.name must not be empty")
    if profile.version < 1:
        raise ProfileValidationError("Profile.version must be >= 1")

    spec = profile.spec
    if not isinstance(spec, dict):
        raise ProfileValidationError("Profile.spec must be a dict")

    missing = [key for key in REQUIRED_PROFILE_ELEMENTS if key not in spec or spec[key] is None]
    if missing:
        raise ProfileValidationError(f"Profile missing required 6-element keys: {', '.join(missing)}")

    for key in REQUIRED_PROFILE_ELEMENTS:
        val = spec[key]
        if not isinstance(val, dict):
            raise ProfileValidationError(f"Profile element '{key}' must be a mapping")
        if key != "stage_skills" and not val:
            raise ProfileValidationError(f"Profile element '{key}' must not be empty")

    routing = spec["routing_and_budget"]
    default_tier = str(routing.get("default_tier", "standard"))
    if default_tier not in VALID_TIERS:
        raise ProfileValidationError(
            f"Invalid routing_and_budget.default_tier: {default_tier!r} "
            f"(expected one of {sorted(VALID_TIERS)})"
        )
    max_replan = routing.get("max_replan_rounds", 3)
    if not isinstance(max_replan, int) or isinstance(max_replan, bool) or max_replan < 0:
        raise ProfileValidationError("routing_and_budget.max_replan_rounds must be an int >= 0")
    max_retries = routing.get("max_retries", 2)
    if not isinstance(max_retries, int) or isinstance(max_retries, bool) or max_retries < 0:
        raise ProfileValidationError("routing_and_budget.max_retries must be an int >= 0")

    blueprint = spec["task_flow_blueprint"]
    raw_nodes = blueprint.get("nodes")
    if not isinstance(raw_nodes, list) or not raw_nodes:
        raise ProfileValidationError("task_flow_blueprint.nodes must be a non-empty list")

    stage_skills = spec["stage_skills"]
    parsed_nodes: list[PlanNodeSpec] = []
    seen_ids: set[str] = set()
    artifact_producers: dict[str, str] = {}

    for idx, raw in enumerate(raw_nodes):
        if not isinstance(raw, dict):
            raise ProfileValidationError(f"Blueprint node at index {idx} must be a mapping")
        node_id = str(raw.get("id", "")).strip()
        title = str(raw.get("title", "")).strip()
        if not node_id:
            raise ProfileValidationError(f"Blueprint node at index {idx} missing non-empty 'id'")
        if not title:
            raise ProfileValidationError(f"Blueprint node '{node_id}' missing non-empty 'title'")
        if node_id in seen_ids:
            raise ProfileValidationError(f"Duplicate blueprint node id: '{node_id}'")
        seen_ids.add(node_id)

        tier = str(raw.get("tier", default_tier))
        if tier not in VALID_TIERS:
            raise ProfileValidationError(
                f"Blueprint node '{node_id}' has invalid tier {tier!r}"
            )

        depends_raw = raw.get("depends_on", [])
        if not isinstance(depends_raw, list):
            raise ProfileValidationError(f"Node '{node_id}' depends_on must be a list")
        depends = tuple(str(d).strip() for d in depends_raw if str(d).strip())

        art_in = tuple(str(a).strip() for a in raw.get("artifact_inputs", []) if str(a).strip())
        art_out = tuple(str(a).strip() for a in raw.get("artifact_outputs", []) if str(a).strip())
        for art in art_out:
            if art in artifact_producers:
                raise ProfileValidationError(
                    f"Duplicate artifact output '{art}' produced by both "
                    f"'{artifact_producers[art]}' and '{node_id}'"
                )
            artifact_producers[art] = node_id

        write_res_raw = raw.get("write_resources", [])
        if not isinstance(write_res_raw, list):
            raise ProfileValidationError(f"Node '{node_id}' write_resources must be a list")
        write_res = tuple(
            norm for r in write_res_raw if (norm := _normalize_resource(str(r)))
        )

        node_skills_raw = raw.get("skills", stage_skills.get(node_id, []))
        if not isinstance(node_skills_raw, list):
            raise ProfileValidationError(f"Node '{node_id}' skills must be a list")
        skills = tuple(str(s).strip() for s in node_skills_raw if str(s).strip())

        scope_grant = raw.get("scope_grant", {})
        if not isinstance(scope_grant, dict):
            raise ProfileValidationError(f"Node '{node_id}' scope_grant must be a mapping")

        parsed_nodes.append(
            PlanNodeSpec(
                node_id=node_id,
                title=title,
                depends_on=depends,
                artifact_inputs=art_in,
                artifact_outputs=art_out,
                write_resources=write_res,
                tier=tier,
                skills=skills,
                scope_grant=dict(scope_grant),
            )
        )

    # Validate dependency references and augment with artifact producer edges.
    enriched_nodes: list[PlanNodeSpec] = []
    for node in parsed_nodes:
        merged_deps: list[str] = list(node.depends_on)
        for dep in node.depends_on:
            if dep == node.node_id:
                raise PlanCycleError([node.node_id])
            if dep not in seen_ids:
                raise ProfileValidationError(
                    f"Blueprint node '{node.node_id}' references unknown dependency '{dep}'"
                )
        for art in node.artifact_inputs:
            producer = artifact_producers.get(art)
            if producer is not None:
                if producer == node.node_id:
                    raise PlanCycleError([node.node_id])
                if producer not in merged_deps:
                    merged_deps.append(producer)
        enriched_nodes.append(
            PlanNodeSpec(
                node_id=node.node_id,
                title=node.title,
                depends_on=tuple(merged_deps),
                artifact_inputs=node.artifact_inputs,
                artifact_outputs=node.artifact_outputs,
                write_resources=node.write_resources,
                tier=node.tier,
                skills=node.skills,
                scope_grant=node.scope_grant,
            )
        )

    # Fail-Closed cycle detection via topological sort.
    _topological_sort(enriched_nodes)
    return tuple(enriched_nodes)


def _topological_sort(nodes: Sequence[PlanNodeSpec]) -> tuple[str, ...]:
    in_degree: dict[str, int] = {n.node_id: len(n.depends_on) for n in nodes}
    dependents: dict[str, list[str]] = {n.node_id: [] for n in nodes}
    for node in nodes:
        for dep in node.depends_on:
            dependents[dep].append(node.node_id)

    queue = deque(sorted(nid for nid, deg in in_degree.items() if deg == 0))
    order: list[str] = []
    while queue:
        current = queue.popleft()
        order.append(current)
        for nxt in sorted(dependents[current]):
            in_degree[nxt] -= 1
            if in_degree[nxt] == 0:
                queue.append(nxt)

    if len(order) != len(nodes):
        remaining = [nid for nid, deg in in_degree.items() if deg > 0]
        raise PlanCycleError(remaining)
    return tuple(order)


def schedule_dag_batches(
    nodes: Sequence[PlanNodeSpec],
) -> tuple[tuple[str, ...], tuple[ScheduledBatch, ...], tuple[tuple[str, str, str], ...]]:
    """Compute topological order and conflict-free parallel execution batches.

    Ready nodes with disjoint `write_resources` are grouped into the same parallel
    batch; ready nodes with overlapping `write_resources` are automatically serialized
    into subsequent batches.
    """
    topo_order = _topological_sort(nodes)
    by_id = {n.node_id: n for n in nodes}
    remaining = set(by_id)
    completed: set[str] = set()
    batches: list[ScheduledBatch] = []
    serialized_conflicts: list[tuple[str, str, str]] = []

    batch_idx = 0
    while remaining:
        ready = sorted(
            nid for nid in remaining if all(dep in completed for dep in by_id[nid].depends_on)
        )
        if not ready:
            raise PlanCycleError(sorted(remaining))

        batch_nodes: list[str] = []
        claimed: list[tuple[str, tuple[str, ...]]] = []
        batch_resources: list[str] = []

        for nid in ready:
            node = by_id[nid]
            conflict = _find_resource_conflict(node.write_resources, claimed)
            if conflict is not None:
                earlier_node, res = conflict
                serialized_conflicts.append((earlier_node, nid, res))
                continue
            batch_nodes.append(nid)
            claimed.append((nid, node.write_resources))
            batch_resources.extend(node.write_resources)

        batches.append(
            ScheduledBatch(
                batch_index=batch_idx,
                node_ids=tuple(batch_nodes),
                parallel=len(batch_nodes) > 1,
                write_resources=tuple(sorted(set(batch_resources))),
            )
        )
        for nid in batch_nodes:
            remaining.remove(nid)
            completed.add(nid)
        batch_idx += 1

    return topo_order, tuple(batches), tuple(serialized_conflicts)


class ProfileEngine:
    """Validates 6-element Profiles and expands them into PlanRevision v1 DAGs."""

    def validate(self, profile: Profile) -> tuple[PlanNodeSpec, ...]:
        return validate_profile(profile)

    def expand_plan_v1(
        self,
        profile: Profile,
        *,
        goal_id: str,
        storage: ControlPlaneStoragePort | None = None,
    ) -> ExpandedPlan:
        """Validate Profile, schedule DAG batches, and construct PlanRevision v1 + WorkUnits."""
        if not goal_id.strip():
            raise ProfileValidationError("goal_id must not be empty")

        nodes = validate_profile(profile)
        topo_order, batches, serialized_conflicts = schedule_dag_batches(nodes)
        by_id = {n.node_id: n for n in nodes}

        node_batch_map: dict[str, tuple[int, bool]] = {}
        for batch in batches:
            for nid in batch.node_ids:
                node_batch_map[nid] = (batch.batch_index, batch.parallel)

        now = _utc_now_iso()
        revision_id = f"rev-{uuid.uuid4().hex[:12]}"

        edges = [
            {"from": dep, "to": node.node_id}
            for node in nodes
            for dep in node.depends_on
        ]
        graph: dict[str, Any] = {
            "profile_id": profile.profile_id,
            "profile_version": profile.version,
            "nodes": [by_id[nid].to_dict() for nid in topo_order],
            "edges": edges,
            "topo_order": list(topo_order),
            "batches": [b.to_dict() for b in batches],
            "serialized_conflicts": [
                {"first": a, "second": b, "resource": r} for a, b, r in serialized_conflicts
            ],
            "isolation_policy": dict(profile.spec["isolation_policy"]),
            "verification_contract": dict(profile.spec["verification_contract"]),
            "routing_and_budget": dict(profile.spec["routing_and_budget"]),
        }

        revision = PlanRevision(
            revision_id=revision_id,
            goal_id=goal_id,
            version=1,
            graph=graph,
            created_at=now,
        )

        work_units: list[WorkUnit] = []
        for nid in topo_order:
            node = by_id[nid]
            batch_index, is_parallel = node_batch_map[nid]
            unit = WorkUnit(
                unit_id=f"{revision_id}:{nid}",
                revision_id=revision_id,
                title=node.title,
                status=WorkUnitStatus.PENDING,
                profile_snapshot={
                    "profile_id": profile.profile_id,
                    "profile_version": profile.version,
                    "node_id": node.node_id,
                    "depends_on": list(node.depends_on),
                    "artifact_inputs": list(node.artifact_inputs),
                    "artifact_outputs": list(node.artifact_outputs),
                    "write_resources": list(node.write_resources),
                    "tier": node.tier,
                    "skills": list(node.skills),
                    "batch_index": batch_index,
                    "parallel": is_parallel,
                },
                scope_grant=dict(node.scope_grant or {}),
            )
            work_units.append(unit)

        if storage is not None:
            if storage.get_profile(profile.profile_id) is None:
                storage.save_profile(profile)
            storage.save_plan_revision(revision)
            for unit in work_units:
                storage.save_work_unit(unit)
            storage.append_event(
                goal_id,
                "plan_revision_created",
                {
                    "revision_id": revision.revision_id,
                    "version": revision.version,
                    "profile_id": profile.profile_id,
                    "unit_count": len(work_units),
                    "batch_count": len(batches),
                    "serialized_conflict_count": len(serialized_conflicts),
                },
            )

        return ExpandedPlan(
            revision=revision,
            work_units=tuple(work_units),
            batches=batches,
            topo_order=topo_order,
            serialized_conflicts=serialized_conflicts,
        )
