"""Agateon v0.9.0 M2 Unified Human Attention & Intervention Queue (TAG0053 Wave 3).

Aggregates only high-value human decision points across Tasks and WorkUnits:
  - `NEEDS_HUMAN_DECISION` assurance verdicts (contested claims, exhausted verifier retries,
    subjective outcomes without mechanical criteria);
  - `UNKNOWN` verdicts/dispatches requiring human judgment (`side_effect_unverifiable`,
    `process_unresponsive`, `process_status_unverifiable`);
  - `HUMAN_APPROVAL_REQUIRED` scope/non-goal changes (`ScopeChangeAssessment`, persisted via
    SQLite events so queue state survives control-plane restarts);
  - `workspace_conflict` dirty working tree conflicts and `quota_exhausted` account blocks.

Provides deterministic resolution actions (`APPROVE` / `REJECT` / `RETRY`) validated against
each item's allowed `options`, importing verified Git Worktree changesets on `APPROVE`.
"""

from __future__ import annotations

import os
from dataclasses import asdict, dataclass, field
from typing import Any

from agate.core.claims import ScopeChangeAssessment
from agate.core.models import (
    AssuranceRecord,
    EvidenceItem,
)
from agate.runtime.engine import RuntimeEngine
from agate.runtime.store import utc_now_iso
from agate.runtime.worktree import WorkspaceConflictError

ATTENTION_CATEGORIES: tuple[str, ...] = (
    "SCOPE_CHANGE_APPROVAL",
    "ASSURANCE_HUMAN_DECISION",
    "UNVERIFIABLE_SIDE_EFFECT",
    "WORKSPACE_CONFLICT",
    "QUOTA_OR_HARNESS_BLOCKED",
)

ATTENTION_RESOLUTIONS: tuple[str, ...] = (
    "APPROVE",
    "REJECT",
    "RETRY",
)


@dataclass(frozen=True)
class AttentionItem:
    """Single actionable item in the Human Attention Queue."""

    item_id: str
    task_id: str
    wu_id: str
    dispatch_id: str | None
    category: str
    summary: str
    options: list[str] = field(default_factory=lambda: ["APPROVE", "REJECT", "RETRY"])
    context: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class HumanAttentionQueue:
    """Inspects and resolves human intervention items via RuntimeEngine & RuntimeStore."""

    def __init__(self, engine: RuntimeEngine) -> None:
        self.engine = engine
        self.store = engine.store

    def _get_pending_scope_assessment(
        self,
        task_id: str,
        wu_id: str,
    ) -> dict[str, Any] | None:
        """Reconstruct pending scope-change request from persisted SQLite events (crash-safe)."""
        pending: dict[str, Any] | None = None
        for ev in self.store.list_events(task_id):
            if ev.entity_type != "work_unit" or ev.entity_id != wu_id:
                continue
            if ev.event_type == "scope_change_requested":
                pending = dict(ev.payload)
            elif ev.event_type == "scope_change_resolved":
                pending = None
        return pending

    def enqueue_scope_change_if_needed(
        self,
        task_id: str,
        wu_id: str,
        assessment: ScopeChangeAssessment,
    ) -> AttentionItem | None:
        """If `assessment.tier == 'HUMAN_APPROVAL_REQUIRED'`, persist event and transition WorkUnit/Task to BLOCKED."""
        if assessment.tier != "HUMAN_APPROVAL_REQUIRED":
            return None
        self.store.append_event(
            task_id=task_id,
            entity_type="work_unit",
            entity_id=wu_id,
            event_type="scope_change_requested",
            payload=assessment.to_dict(),
        )
        wu = self.store.get_work_unit(wu_id)
        if wu is not None and wu.status not in ("BLOCKED", "SUCCEEDED", "CANCELLED"):
            if wu.status in ("PENDING", "FAILED"):
                self.store.transition_work_unit(wu_id, "READY", reason="prepare_scope_approval")
            cur_wu = self.store.get_work_unit(wu_id)
            if cur_wu is not None and cur_wu.status == "READY":
                self.store.transition_work_unit(wu_id, "DISPATCHED", reason="await_scope_approval")
            self.store.transition_work_unit(wu_id, "BLOCKED", reason="scope_change_human_approval_required")
        task = self.store.get_task(task_id)
        if task is not None and task.status != "BLOCKED":
            if task.status in ("READY", "FAILED", "COMPLETED"):
                self.store.transition_task(task_id, "ACTIVE", reason="await_scope_approval")
            self.store.transition_task(task_id, "BLOCKED", reason="scope_change_human_approval_required")

        return AttentionItem(
            item_id=f"attn_scope_{wu_id}",
            task_id=task_id,
            wu_id=wu_id,
            dispatch_id=None,
            category="SCOPE_CHANGE_APPROVAL",
            summary=f"WorkUnit {wu_id} 申请越界或缩减 Non-Goal 变更: {assessment.reasons}",
            options=["APPROVE", "REJECT"],
            context=assessment.to_dict(),
        )

    def list_pending_items(self, task_id: str) -> list[AttentionItem]:
        """Collect all currently blocked/actionable attention items for `task_id`."""
        items: list[AttentionItem] = []
        wus = self.store.list_work_units(task_id)

        for wu in wus:
            if wu.status != "BLOCKED":
                continue

            pending_scope = self._get_pending_scope_assessment(task_id, wu.wu_id)
            if pending_scope is not None:
                items.append(
                    AttentionItem(
                        item_id=f"attn_scope_{wu.wu_id}",
                        task_id=task_id,
                        wu_id=wu.wu_id,
                        dispatch_id=None,
                        category="SCOPE_CHANGE_APPROVAL",
                        summary=f"WorkUnit {wu.wu_id} 申请高风险范围变更: {pending_scope.get('reasons', [])}",
                        options=["APPROVE", "REJECT"],
                        context=pending_scope,
                    )
                )
                continue

            dispatches = self.store.list_dispatches_for_work_unit(wu.wu_id)
            latest_disp = dispatches[-1] if dispatches else None
            assurances = self.store.list_assurance_records(wu.wu_id)
            latest_assure = assurances[-1] if assurances else None
            disp_id = latest_disp.dispatch_id if latest_disp else None

            if latest_assure is not None and latest_assure.verdict == "NEEDS_HUMAN_DECISION":
                items.append(
                    AttentionItem(
                        item_id=f"attn_hd_{wu.wu_id}",
                        task_id=task_id,
                        wu_id=wu.wu_id,
                        dispatch_id=disp_id,
                        category="ASSURANCE_HUMAN_DECISION",
                        summary=f"WorkUnit {wu.wu_id} 处于 NEEDS_HUMAN_DECISION，需人工裁决",
                        options=["APPROVE", "REJECT", "RETRY"],
                        context={"assurance_id": latest_assure.assurance_id},
                    )
                )
            elif latest_assure is not None and latest_assure.verdict == "UNKNOWN":
                items.append(
                    AttentionItem(
                        item_id=f"attn_unk_{wu.wu_id}",
                        task_id=task_id,
                        wu_id=wu.wu_id,
                        dispatch_id=disp_id,
                        category="UNVERIFIABLE_SIDE_EFFECT",
                        summary=(
                            f"WorkUnit {wu.wu_id} 状态未知 "
                            f"(unknown_reason={latest_assure.unknown_reason})"
                        ),
                        options=["APPROVE", "REJECT", "RETRY"],
                        context={
                            "assurance_id": latest_assure.assurance_id,
                            "unknown_reason": latest_assure.unknown_reason,
                        },
                    )
                )
            elif (
                latest_assure is not None
                and latest_assure.verdict == "PASS"
                and latest_disp is not None
                and latest_disp.status == "SUCCEEDED"
            ):
                items.append(
                    AttentionItem(
                        item_id=f"attn_conflict_{wu.wu_id}",
                        task_id=task_id,
                        wu_id=wu.wu_id,
                        dispatch_id=disp_id,
                        category="WORKSPACE_CONFLICT",
                        summary=f"WorkUnit {wu.wu_id} 验证已通过，但主工作区存在未提交冲突文件",
                        options=["RETRY", "REJECT"],
                        context={"worktree_path": latest_disp.worktree_path},
                    )
                )
            else:
                fail_cls = latest_disp.failure_class if latest_disp else "no_available_candidate"
                items.append(
                    AttentionItem(
                        item_id=f"attn_infra_{wu.wu_id}",
                        task_id=task_id,
                        wu_id=wu.wu_id,
                        dispatch_id=disp_id,
                        category="QUOTA_OR_HARNESS_BLOCKED",
                        summary=f"WorkUnit {wu.wu_id} 因配额或候选耗尽暂停 ({fail_cls})",
                        options=["RETRY", "REJECT"],
                        context={"failure_class": fail_cls},
                    )
                )

        return items

    def resolve_item(
        self,
        wu_id: str,
        decision: str,
        operator_note: str = "",
    ) -> str:
        """Apply human decision (`APPROVE` / `REJECT` / `RETRY`) to a blocked WorkUnit."""
        if decision not in ATTENTION_RESOLUTIONS:
            raise ValueError(f"非法人工裁决动作: {decision!r}（允许值: {ATTENTION_RESOLUTIONS}）")

        wu = self.store.get_work_unit(wu_id)
        if wu is None:
            raise KeyError(f"WorkUnit 不存在: {wu_id}")
        task = self.store.get_task(wu.task_id)
        if task is None:
            raise KeyError(f"Task 不存在: {wu.task_id}")

        pending_items = [it for it in self.list_pending_items(task.task_id) if it.wu_id == wu_id]
        if not pending_items:
            raise ValueError(f"WorkUnit {wu_id!r} 当前不在人类注意力阻塞队列中 (status={wu.status!r})")
        active_item = pending_items[0]
        if decision not in active_item.options:
            raise ValueError(
                f"当前阻塞项 {active_item.category} 不允许动作 {decision!r}（允许动作: {active_item.options}）"
            )

        # Handle persisted scope change approval
        if active_item.category == "SCOPE_CHANGE_APPROVAL":
            self.store.append_event(
                task_id=task.task_id,
                entity_type="work_unit",
                entity_id=wu_id,
                event_type="scope_change_resolved",
                payload={"decision": decision, "operator_note": operator_note},
            )
            if task.status == "BLOCKED":
                self.store.transition_task(task.task_id, "ACTIVE", reason=f"human_scope_{decision.lower()}")
            if decision == "APPROVE":
                self.store.transition_work_unit(wu_id, "READY", reason=f"human_scope_approved:{operator_note}")
                return "READY"
            self.store.transition_work_unit(wu_id, "FAILED", reason=f"human_scope_rejected:{operator_note}")
            self.store.transition_task(task.task_id, "FAILED", reason="human_scope_rejected")
            return "FAILED"

        dispatches = self.store.list_dispatches_for_work_unit(wu_id)
        latest_disp = dispatches[-1] if dispatches else None
        assurances = self.store.list_assurance_records(wu_id)

        if decision == "APPROVE":
            # In Git Worktree mode, import verified changeset into main repo BEFORE marking SUCCEEDED (P1-1)
            if (
                self.engine.worktree_manager is not None
                and latest_disp is not None
                and latest_disp.base_commit_sha
                and latest_disp.worktree_path
                and os.path.isdir(latest_disp.worktree_path)
            ):
                audit = self.engine._maybe_inspect_worktree(latest_disp, wu, latest_disp.worktree_path)
                if audit is not None:
                    try:
                        self.engine.worktree_manager.import_changeset_to_main(
                            latest_disp.worktree_path, audit
                        )
                    except WorkspaceConflictError:
                        return "BLOCKED"
                    self.engine._maybe_cleanup_worktree(latest_disp.worktree_path)

            if task.status in ("BLOCKED", "READY", "FAILED", "COMPLETED"):
                self.store.transition_task(task.task_id, "ACTIVE", reason=f"human_decision:{decision}")

            if latest_disp is not None:
                if latest_disp.status == "UNKNOWN":
                    self.store.update_dispatch_state(
                        latest_disp.dispatch_id,
                        "SUCCEEDED",
                        finished=True,
                    )
                rec = AssuranceRecord(
                    assurance_id=f"assure_{latest_disp.dispatch_id}_{len(assurances) + 1}",
                    wu_id=wu_id,
                    dispatch_id=latest_disp.dispatch_id,
                    verdict="PASS",
                    evidence=[
                        EvidenceItem(
                            kind="human_approval",
                            observed_at=utc_now_iso(),
                            detail=operator_note or "Approved by human operator",
                        )
                    ],
                    verifier_meta={"human_intervention": True, "decision": "APPROVE"},
                )
                self.store.record_assurance(rec)
            self.store.transition_work_unit(wu_id, "VERIFYING", reason="human_approved_verifying")
            self.store.transition_work_unit(wu_id, "SUCCEEDED", reason="human_approved")
            all_wus = self.store.list_work_units(task.task_id)
            if all(w.status == "SUCCEEDED" for w in all_wus):
                self.store.transition_task(task.task_id, "COMPLETED", reason="all_work_units_succeeded")
            return "SUCCEEDED"

        if task.status in ("BLOCKED", "READY", "FAILED", "COMPLETED"):
            self.store.transition_task(task.task_id, "ACTIVE", reason=f"human_decision:{decision}")

        if decision == "REJECT":
            if latest_disp is not None:
                if latest_disp.worktree_path:
                    self.engine._maybe_cleanup_worktree(latest_disp.worktree_path)
                if latest_disp.status == "UNKNOWN":
                    self.store.update_dispatch_state(
                        latest_disp.dispatch_id,
                        "FAILED",
                        failure_class="execution_error",
                        finished=True,
                    )
                rec = AssuranceRecord(
                    assurance_id=f"assure_{latest_disp.dispatch_id}_{len(assurances) + 1}",
                    wu_id=wu_id,
                    dispatch_id=latest_disp.dispatch_id,
                    verdict="FAIL",
                    evidence=[
                        EvidenceItem(
                            kind="human_rejection",
                            observed_at=utc_now_iso(),
                            detail=operator_note or "Rejected by human operator",
                        )
                    ],
                    verifier_meta={"human_intervention": True, "decision": "REJECT"},
                )
                self.store.record_assurance(rec)
            self.store.transition_work_unit(wu_id, "FAILED", reason="human_rejected")
            self.store.transition_task(task.task_id, "FAILED", reason="human_rejected")
            return "FAILED"

        # decision == "RETRY": move WorkUnit back to READY so it can be re-dispatched or resumed
        self.store.transition_work_unit(wu_id, "READY", reason=f"human_retry_requested:{operator_note}")
        return "READY"
