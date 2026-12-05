"""Dynamic PlanRevision replanning engine and 4-class change boundary enforcement.

Implements Goal G2-C2 (SYSTEM-TECH-SPEC.md FR-03 & FR-08):
- Generates `PlanRevision v2, v3...` within `routing_and_budget.max_replan_rounds`
  by rewriting downstream unstarted (`PENDING`) WorkUnits, updating artifact inputs,
  or adding/removing unstarted nodes while preserving DAG invariants via
  `schedule_dag_batches`.
- Strictly protects `COMPLETED` WorkUnits as immutable (Fail-Closed
  `ImmutableWorkUnitError`).
- Enforces the 4 change-boundary classes:
  1. `CONTEXT_UPDATE`: autonomous revision update, zero human interruption.
  2. `PLAN_ADJUSTMENT`: autonomous within `max_replan_rounds`; budget exhaustion
     is intercepted and escalated to `Human Inbox`.
  3. `GOAL_EXPANSION`: never silently executed and never interrupts `Human Inbox`;
     archived as a `Follow-up Proposal` in the audit ledger.
  4. `PERMISSION_OR_RISK_EXPANSION`: paused and escalated to `Human Inbox`.

Strict hexagonal boundary:
- Imports ONLY stdlib, `agateon.domain.models`, `agateon.plugins.protocols`,
  and sibling `agateon.control.profile`.
- Never imports `agateon.storage`, `agateon.isolation`, or `agateon.adapters`.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from agateon.control.profile import (
    VALID_TIERS,
    PlanCycleError,
    PlanNodeSpec,
    ProfileValidationError,
    ScheduledBatch,
    _normalize_resource,
    schedule_dag_batches,
)
from agateon.domain.models import (
    InboxItem,
    InboxKind,
    InboxType,
    PlanRevision,
    WorkUnit,
    WorkUnitStatus,
)
from agateon.plugins.protocols import ControlPlaneStoragePort


class ChangeBoundaryKind(StrEnum):
    """Four change-boundary classes per SYSTEM-TECH-SPEC.md §2.1 FR-08."""

    CONTEXT_UPDATE = "context_update"
    PLAN_ADJUSTMENT = "plan_adjustment"
    GOAL_EXPANSION = "goal_expansion"
    PERMISSION_OR_RISK_EXPANSION = "permission_or_risk_expansion"


class ReplanError(ValueError):
    """Base error for invalid dynamic replanning requests."""


class ImmutableWorkUnitError(ReplanError):
    """Raised when a replan attempts to mutate or remove a COMPLETED WorkUnit."""

    def __init__(self, node_id: str) -> None:
        self.node_id = node_id
        super().__init__(f"Completed WorkUnit '{node_id}' is immutable and cannot be modified")


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


@dataclass(frozen=True, slots=True)
class NodePatch:
    """Targeted update applied to a downstream unstarted node during replanning."""

    node_id: str
    title: str | None = None
    depends_on: tuple[str, ...] | None = None
    artifact_inputs: tuple[str, ...] | None = None
    artifact_outputs: tuple[str, ...] | None = None
    write_resources: tuple[str, ...] | None = None
    tier: str | None = None
    skills: tuple[str, ...] | None = None
    scope_grant: dict[str, Any] | None = None
    context_notes: str | None = None


@dataclass(frozen=True, slots=True)
class PlanChangeRequest:
    """Structured change request submitted to DynamicPlanner."""

    kind: ChangeBoundaryKind
    reason: str
    node_patches: tuple[NodePatch, ...] = ()
    add_nodes: tuple[PlanNodeSpec, ...] = ()
    remove_node_ids: tuple[str, ...] = ()
    proposal_summary: str = ""
    requested_permissions: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.reason.strip():
            raise ReplanError("PlanChangeRequest.reason must not be empty")


@dataclass(frozen=True, slots=True)
class ReplanOutcome:
    """Deterministic outcome of evaluating and applying a PlanChangeRequest."""

    applied: bool
    kind: ChangeBoundaryKind
    reason: str
    revision: PlanRevision | None = None
    work_units: tuple[WorkUnit, ...] = ()
    batches: tuple[ScheduledBatch, ...] = ()
    topo_order: tuple[str, ...] = ()
    serialized_conflicts: tuple[tuple[str, str, str], ...] = ()
    requires_human: bool = False
    inbox_item_id: str | None = None
    follow_up_archived: bool = False
    follow_up_proposal: str | None = None
    event_hash: str = ""


def _parse_existing_nodes(revision: PlanRevision) -> dict[str, PlanNodeSpec]:
    raw_nodes = revision.graph.get("nodes")
    if not isinstance(raw_nodes, list) or not raw_nodes:
        raise ProfileValidationError("PlanRevision.graph.nodes must be a non-empty list")
    nodes: dict[str, PlanNodeSpec] = {}
    for raw in raw_nodes:
        if not isinstance(raw, dict):
            raise ProfileValidationError("PlanRevision.graph.nodes entries must be mappings")
        node_id = str(raw.get("id", "")).strip()
        title = str(raw.get("title", "")).strip()
        if not node_id or not title:
            raise ProfileValidationError("PlanRevision node missing 'id' or 'title'")
        nodes[node_id] = PlanNodeSpec(
            node_id=node_id,
            title=title,
            depends_on=tuple(str(d).strip() for d in raw.get("depends_on", []) if str(d).strip()),
            artifact_inputs=tuple(
                str(a).strip() for a in raw.get("artifact_inputs", []) if str(a).strip()
            ),
            artifact_outputs=tuple(
                str(a).strip() for a in raw.get("artifact_outputs", []) if str(a).strip()
            ),
            write_resources=tuple(
                norm
                for r in raw.get("write_resources", [])
                if (norm := _normalize_resource(str(r)))
            ),
            tier=str(raw.get("tier", "standard")),
            skills=tuple(str(s).strip() for s in raw.get("skills", []) if str(s).strip()),
            scope_grant=dict(raw.get("scope_grant", {})),
        )
    return nodes


def _extract_node_status_map(units: Sequence[WorkUnit]) -> dict[str, WorkUnit]:
    mapping: dict[str, WorkUnit] = {}
    for unit in units:
        node_id = str(unit.profile_snapshot.get("node_id", "")).strip()
        if not node_id and ":" in unit.unit_id:
            node_id = unit.unit_id.rsplit(":", 1)[-1]
        if node_id:
            mapping[node_id] = unit
    return mapping


def _validate_and_enrich_nodes(nodes: Sequence[PlanNodeSpec]) -> tuple[PlanNodeSpec, ...]:
    seen: set[str] = set()
    artifact_producers: dict[str, str] = {}
    for node in nodes:
        if not node.node_id.strip():
            raise ProfileValidationError("PlanNodeSpec.node_id must not be empty")
        if not node.title.strip():
            raise ProfileValidationError(f"Node '{node.node_id}' title must not be empty")
        if node.node_id in seen:
            raise ProfileValidationError(f"Duplicate node id: '{node.node_id}'")
        if node.tier not in VALID_TIERS:
            raise ProfileValidationError(f"Node '{node.node_id}' has invalid tier {node.tier!r}")
        seen.add(node.node_id)
        for art in node.artifact_outputs:
            if art in artifact_producers:
                raise ProfileValidationError(
                    f"Duplicate artifact output '{art}' from '{artifact_producers[art]}' and '{node.node_id}'"
                )
            artifact_producers[art] = node.node_id

    enriched: list[PlanNodeSpec] = []
    for node in nodes:
        merged_deps = list(node.depends_on)
        for dep in node.depends_on:
            if dep == node.node_id:
                raise PlanCycleError([node.node_id])
            if dep not in seen:
                raise ProfileValidationError(
                    f"Node '{node.node_id}' references unknown dependency '{dep}'"
                )
        for art in node.artifact_inputs:
            producer = artifact_producers.get(art)
            if producer is not None:
                if producer == node.node_id:
                    raise PlanCycleError([node.node_id])
                if producer not in merged_deps:
                    merged_deps.append(producer)
        enriched.append(
            PlanNodeSpec(
                node_id=node.node_id,
                title=node.title,
                depends_on=tuple(merged_deps),
                artifact_inputs=node.artifact_inputs,
                artifact_outputs=node.artifact_outputs,
                write_resources=tuple(
                    norm for r in node.write_resources if (norm := _normalize_resource(r))
                ),
                tier=node.tier,
                skills=node.skills,
                scope_grant=dict(node.scope_grant or {}),
            )
        )
    return tuple(enriched)


class DynamicPlanner:
    """Control-plane engine for dynamic PlanRevision replanning and 4-class change boundaries."""

    def apply_change(
        self,
        current_revision: PlanRevision,
        change: PlanChangeRequest,
        *,
        current_units: Sequence[WorkUnit] | None = None,
        storage: ControlPlaneStoragePort | None = None,
    ) -> ReplanOutcome:
        """Evaluate change boundary, enforce immutability/budget, and emit PlanRevision v(N+1)."""
        # Class 3: Goal expansion -> NEVER silently executed and NEVER interrupts Human Inbox.
        if change.kind == ChangeBoundaryKind.GOAL_EXPANSION:
            proposal_text = change.proposal_summary.strip() or change.reason.strip()
            event_hash = ""
            if storage is not None:
                event_hash = storage.append_event(
                    current_revision.goal_id,
                    "follow_up_proposal_archived",
                    {
                        "revision_id": current_revision.revision_id,
                        "version": current_revision.version,
                        "proposal": proposal_text,
                        "reason": change.reason,
                    },
                )
            return ReplanOutcome(
                applied=False,
                kind=change.kind,
                reason="goal_expansion_archived_as_follow_up",
                requires_human=False,
                follow_up_archived=True,
                follow_up_proposal=proposal_text,
                event_hash=event_hash,
            )

        # Class 4: Permission / risk expansion -> mandatory pause & escalate to Human Inbox.
        if change.kind == ChangeBoundaryKind.PERMISSION_OR_RISK_EXPANSION:
            inbox_item_id: str | None = None
            event_hash = ""
            if storage is not None:
                saved = storage.create_inbox_item(
                    InboxItem(
                        item_id=f"inb_{uuid.uuid4().hex}",
                        goal_id=current_revision.goal_id,
                        inbox_type=InboxType.HUMAN,
                        kind=InboxKind.ESCALATION,
                        payload={
                            "boundary_kind": change.kind.value,
                            "revision_id": current_revision.revision_id,
                            "reason": change.reason,
                            "requested_permissions": dict(change.requested_permissions),
                        },
                    )
                )
                inbox_item_id = saved.item_id
                event_hash = storage.append_event(
                    current_revision.goal_id,
                    "permission_expansion_escalated",
                    {
                        "revision_id": current_revision.revision_id,
                        "reason": change.reason,
                        "inbox_item_id": inbox_item_id,
                        "requested_permissions": dict(change.requested_permissions),
                    },
                )
            return ReplanOutcome(
                applied=False,
                kind=change.kind,
                reason="permission_or_risk_expansion_requires_human",
                requires_human=True,
                inbox_item_id=inbox_item_id,
                event_hash=event_hash,
            )

        # Classes 1 & 2: Context Update / Plan Adjustment
        units = (
            list(current_units)
            if current_units is not None
            else (storage.list_work_units(current_revision.revision_id) if storage else [])
        )
        unit_by_node = _extract_node_status_map(units)
        existing_nodes = _parse_existing_nodes(current_revision)

        if change.kind == ChangeBoundaryKind.CONTEXT_UPDATE and (
            change.add_nodes or change.remove_node_ids
        ):
            raise ReplanError(
                "CONTEXT_UPDATE cannot add or remove nodes; use PLAN_ADJUSTMENT instead"
            )

        remove_set = set(change.remove_node_ids)
        # Enforce COMPLETED WorkUnit immutability BEFORE budget or mutation.
        for patch in change.node_patches:
            if patch.node_id in remove_set:
                raise ReplanError(
                    f"Cannot both remove and patch node '{patch.node_id}' in the same change"
                )
            if patch.node_id not in existing_nodes:
                raise ReplanError(f"Cannot patch unknown node '{patch.node_id}'")
            existing_unit = unit_by_node.get(patch.node_id)
            if existing_unit is not None and existing_unit.status == WorkUnitStatus.COMPLETED:
                raise ImmutableWorkUnitError(patch.node_id)

        for rem_id in change.remove_node_ids:
            if rem_id not in existing_nodes:
                raise ReplanError(f"Cannot remove unknown node '{rem_id}'")
            existing_unit = unit_by_node.get(rem_id)
            if existing_unit is not None and existing_unit.status == WorkUnitStatus.COMPLETED:
                raise ImmutableWorkUnitError(rem_id)

        # Check replan budget for PLAN_ADJUSTMENT (and CONTEXT_UPDATE if budget exceeded).
        routing = current_revision.graph.get("routing_and_budget", {})
        max_replan_rounds = int(routing.get("max_replan_rounds", 3))
        replan_rounds_used = max(0, current_revision.version - 1)
        if (
            change.kind == ChangeBoundaryKind.PLAN_ADJUSTMENT
            and replan_rounds_used >= max_replan_rounds
        ):
            inbox_item_id = None
            event_hash = ""
            if storage is not None:
                saved = storage.create_inbox_item(
                    InboxItem(
                        item_id=f"inb_{uuid.uuid4().hex}",
                        goal_id=current_revision.goal_id,
                        inbox_type=InboxType.HUMAN,
                        kind=InboxKind.ESCALATION,
                        payload={
                            "boundary_kind": change.kind.value,
                            "revision_id": current_revision.revision_id,
                            "replan_rounds_used": replan_rounds_used,
                            "max_replan_rounds": max_replan_rounds,
                            "reason": change.reason,
                        },
                    )
                )
                inbox_item_id = saved.item_id
                event_hash = storage.append_event(
                    current_revision.goal_id,
                    "replan_budget_exceeded",
                    {
                        "revision_id": current_revision.revision_id,
                        "replan_rounds_used": replan_rounds_used,
                        "max_replan_rounds": max_replan_rounds,
                        "inbox_item_id": inbox_item_id,
                    },
                )
            return ReplanOutcome(
                applied=False,
                kind=change.kind,
                reason="replan_budget_exceeded",
                requires_human=True,
                inbox_item_id=inbox_item_id,
                event_hash=event_hash,
            )

        # Build updated node map.
        updated_nodes: dict[str, PlanNodeSpec] = dict(existing_nodes)
        context_notes_by_node: dict[str, str] = {}

        for rem_id in change.remove_node_ids:
            updated_nodes.pop(rem_id, None)

        for patch in change.node_patches:
            base = updated_nodes[patch.node_id]
            updated_nodes[patch.node_id] = PlanNodeSpec(
                node_id=base.node_id,
                title=patch.title if patch.title is not None else base.title,
                depends_on=patch.depends_on if patch.depends_on is not None else base.depends_on,
                artifact_inputs=(
                    patch.artifact_inputs
                    if patch.artifact_inputs is not None
                    else base.artifact_inputs
                ),
                artifact_outputs=(
                    patch.artifact_outputs
                    if patch.artifact_outputs is not None
                    else base.artifact_outputs
                ),
                write_resources=(
                    patch.write_resources
                    if patch.write_resources is not None
                    else base.write_resources
                ),
                tier=patch.tier if patch.tier is not None else base.tier,
                skills=patch.skills if patch.skills is not None else base.skills,
                scope_grant=(
                    dict(patch.scope_grant)
                    if patch.scope_grant is not None
                    else dict(base.scope_grant or {})
                ),
            )
            if patch.context_notes is not None:
                context_notes_by_node[patch.node_id] = patch.context_notes

        for new_node in change.add_nodes:
            if new_node.node_id in updated_nodes:
                raise ReplanError(f"Cannot add duplicate node '{new_node.node_id}'")
            updated_nodes[new_node.node_id] = new_node

        if not updated_nodes:
            raise ReplanError("Replan cannot remove all nodes from PlanRevision")

        validated = _validate_and_enrich_nodes(list(updated_nodes.values()))
        for node in validated:
            prev_unit = unit_by_node.get(node.node_id)
            if prev_unit is not None and prev_unit.status == WorkUnitStatus.COMPLETED:
                orig = existing_nodes[node.node_id]
                if set(node.depends_on) != set(orig.depends_on):
                    raise ImmutableWorkUnitError(node.node_id)
        topo_order, batches, serialized_conflicts = schedule_dag_batches(validated)
        by_id = {n.node_id: n for n in validated}

        node_batch_map: dict[str, tuple[int, bool]] = {}
        for batch in batches:
            for nid in batch.node_ids:
                node_batch_map[nid] = (batch.batch_index, batch.parallel)

        now = _utc_now_iso()
        new_rev_id = f"rev-{uuid.uuid4().hex[:12]}"
        new_version = current_revision.version + 1
        edges = [{"from": dep, "to": node.node_id} for node in validated for dep in node.depends_on]

        new_graph: dict[str, Any] = {
            "profile_id": current_revision.graph.get("profile_id", ""),
            "profile_version": current_revision.graph.get("profile_version", 1),
            "parent_revision_id": current_revision.revision_id,
            "change_kind": change.kind.value,
            "change_reason": change.reason,
            "nodes": [by_id[nid].to_dict() for nid in topo_order],
            "edges": edges,
            "topo_order": list(topo_order),
            "batches": [b.to_dict() for b in batches],
            "serialized_conflicts": [
                {"first": a, "second": b, "resource": r} for a, b, r in serialized_conflicts
            ],
            "isolation_policy": dict(current_revision.graph.get("isolation_policy", {})),
            "verification_contract": dict(current_revision.graph.get("verification_contract", {})),
            "routing_and_budget": dict(routing),
        }

        new_revision = PlanRevision(
            revision_id=new_rev_id,
            goal_id=current_revision.goal_id,
            version=new_version,
            graph=new_graph,
            created_at=now,
        )

        # Preserve COMPLETED WorkUnits as immutable references; create fresh WorkUnits for others.
        new_units: list[WorkUnit] = []
        for nid in topo_order:
            prev_unit = unit_by_node.get(nid)
            if prev_unit is not None and prev_unit.status == WorkUnitStatus.COMPLETED:
                new_units.append(prev_unit)
                continue
            node = by_id[nid]
            batch_index, is_parallel = node_batch_map[nid]
            snapshot: dict[str, Any] = {
                "profile_id": new_graph["profile_id"],
                "profile_version": new_graph["profile_version"],
                "node_id": node.node_id,
                "depends_on": list(node.depends_on),
                "artifact_inputs": list(node.artifact_inputs),
                "artifact_outputs": list(node.artifact_outputs),
                "write_resources": list(node.write_resources),
                "tier": node.tier,
                "skills": list(node.skills),
                "batch_index": batch_index,
                "parallel": is_parallel,
            }
            if nid in context_notes_by_node:
                snapshot["context_notes"] = context_notes_by_node[nid]
            new_units.append(
                WorkUnit(
                    unit_id=f"{new_rev_id}:{nid}",
                    revision_id=new_rev_id,
                    title=node.title,
                    status=prev_unit.status if prev_unit is not None else WorkUnitStatus.PENDING,
                    profile_snapshot=snapshot,
                    scope_grant=dict(node.scope_grant or {}),
                )
            )

        event_hash = ""
        if storage is not None:
            storage.save_plan_revision(new_revision)
            for unit in new_units:
                if unit.revision_id == new_rev_id:
                    storage.save_work_unit(unit)
            event_hash = storage.append_event(
                current_revision.goal_id,
                "plan_revision_replanned",
                {
                    "parent_revision_id": current_revision.revision_id,
                    "revision_id": new_revision.revision_id,
                    "version": new_revision.version,
                    "change_kind": change.kind.value,
                    "reason": change.reason,
                    "unit_count": len(new_units),
                },
            )

        return ReplanOutcome(
            applied=True,
            kind=change.kind,
            reason=change.reason,
            revision=new_revision,
            work_units=tuple(new_units),
            batches=batches,
            topo_order=topo_order,
            serialized_conflicts=serialized_conflicts,
            requires_human=False,
            event_hash=event_hash,
        )
