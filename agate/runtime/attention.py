"""Agateon v0.9.0 M2 Unified Human Attention & Intervention Queue (TAG0053 Wave 3).

Aggregates only high-value human decision points across Tasks and WorkUnits:
  - `NEEDS_HUMAN_DECISION` assurance verdicts (contested claims, exhausted verifier retries,
    subjective outcomes without mechanical criteria);
  - `UNKNOWN` verdicts/dispatches requiring human judgment (`side_effect_unverifiable`,
    `process_unresponsive`, `process_status_unverifiable`);
  - `HUMAN_APPROVAL_REQUIRED` scope/non-goal changes (`ScopeChangeAssessment`);
  - `workspace_conflict` dirty working tree conflicts and `quota_exhausted` account blocks.

Provides deterministic resolution actions (`APPROVE` / `REJECT` / `RETRY`) that record
structured events in `RuntimeStore` and advance the WorkUnit & Task state machine cleanly.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from agate.core.claims import ScopeChangeAssessment
from agate.core.models import (
    AssuranceRecord,
    EvidenceItem,
)
from agate.runtime.engine import RuntimeEngine
from agate.runtime.store import utc_now_iso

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
        self._pending_scope_assessments: dict[str, ScopeChangeAssessment] = {}

    def enqueue_scope_change_if_needed(
        self,
        task_id: str,
        wu_id: str,
        assessment: ScopeChangeAssessment,
    ) -> AttentionItem | None:
        """If `assessment.tier == 'HUMAN_APPROVAL_REQUIRED'`, transition WorkUnit/Task to BLOCKED and register item."""
        if assessment.tier != "HUMAN_APPROVAL_REQUIRED":
            return None
        self._pending_scope_assessments[wu_id] = assessment
        wu = self.store.get_work_unit(wu_id)
        if wu is not None and wu.status not in ("BLOCKED", "SUCCEEDED", "CANCELLED"):
            if wu.status in ("PENDING", "FAILED"):
                self.store.transition_work_unit(wu_id, "READY", reason="prepare_scope_approval")
            if self.store.get_work_unit(wu_id).status == "READY":  # type: ignore[union-attr]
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
            if wu.wu_id in self._pending_scope_assessments and wu.status == "BLOCKED":
                assess = self._pending_scope_assessments[wu.wu_id]
                items.append(
                    AttentionItem(
                        item_id=f"attn_scope_{wu.wu_id}",
                        task_id=task_id,
                        wu_id=wu.wu_id,
                        dispatch_id=None,
                        category="SCOPE_CHANGE_APPROVAL",
                        summary=f"WorkUnit {wu.wu_id} 申请高风险范围变更: {assess.reasons}",
                        options=["APPROVE", "REJECT"],
                        context=assess.to_dict(),
                    )
                )
                continue

            if wu.status != "BLOCKED":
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

        # Handle scope change approval
        if wu_id in self._pending_scope_assessments:
            self._pending_scope_assessments.pop(wu_id, None)
            if task.status == "BLOCKED":
                self.store.transition_task(task.task_id, "ACTIVE", reason=f"human_scope_{decision.lower()}")
            if decision in ("APPROVE", "RETRY"):
                self.store.transition_work_unit(wu_id, "READY", reason=f"human_scope_approved:{operator_note}")
                return "READY"
            self.store.transition_work_unit(wu_id, "FAILED", reason=f"human_scope_rejected:{operator_note}")
            self.store.transition_task(task.task_id, "FAILED", reason="human_scope_rejected")
            return "FAILED"

        dispatches = self.store.list_dispatches_for_work_unit(wu_id)
        latest_disp = dispatches[-1] if dispatches else None
        assurances = self.store.list_assurance_records(wu_id)

        if task.status in ("BLOCKED", "READY", "FAILED", "COMPLETED"):
            self.store.transition_task(task.task_id, "ACTIVE", reason=f"human_decision:{decision}")

        if decision == "APPROVE":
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

        if decision == "REJECT":
            if latest_disp is not None:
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
