"""Agateon v0.9.0 Core State Machines & Transition Invariants (Python 3.8+ stdlib)."""

from __future__ import annotations


class InvalidStateError(ValueError):
    """Raised when an entity state, verdict, or failure reason is not in the allowed enum."""


class InvalidTransitionError(ValueError):
    """Raised when an entity attempts an illegal state transition."""


TASK_STATES: tuple[str, ...] = (
    "DRAFT",
    "READY",
    "ACTIVE",
    "WAITING",
    "BLOCKED",
    "COMPLETED",
    "FAILED",
    "CANCELLED",
    "ARCHIVED",
)

WORK_UNIT_STATES: tuple[str, ...] = (
    "PENDING",
    "READY",
    "DISPATCHED",
    "RUNNING",
    "VERIFYING",
    "BLOCKED",
    "SUCCEEDED",
    "FAILED",
    "CANCELLED",
)

DISPATCH_STATES: tuple[str, ...] = (
    "CREATED",
    "SUBMITTED",
    "RUNNING",
    "SUCCEEDED",
    "FAILED",
    "CANCELLED",
    "TIMED_OUT",
    "UNKNOWN",
)

ASSURANCE_VERDICTS: tuple[str, ...] = (
    "PASS",
    "FAIL",
    "UNKNOWN",
    "NEEDS_HUMAN_DECISION",
)

FAILURE_CLASSES: tuple[str, ...] = (
    "launch_fail",
    "infra_error",
    "rate_limited_candidate",
    "harness_unavailable",
    "quota_exhausted",
    "timeout",
    "no_parseable_output",
    "execution_error",
    "scope_violation",
)

# Strictly only candidate-level or transient infrastructure failures may trigger candidate fallback.
# Business execution errors, scope violations, quota exhaustion, and Assurance(FAIL) MUST NOT fallback.
INFRA_FALLBACK_FAILURE_CLASSES: frozenset[str] = frozenset(
    {
        "launch_fail",
        "infra_error",
        "rate_limited_candidate",
        "no_parseable_output",
    }
)

UNKNOWN_REASONS: tuple[str, ...] = (
    "process_status_unverifiable",
    "process_unresponsive",
    "callback_lost_artifacts_present",
    "side_effect_unverifiable",
    "verifier_crashed",
)

TASK_TRANSITIONS: dict[str, frozenset[str]] = {
    "DRAFT": frozenset({"READY", "CANCELLED"}),
    "READY": frozenset({"ACTIVE", "CANCELLED"}),
    "ACTIVE": frozenset({"WAITING", "BLOCKED", "COMPLETED", "FAILED", "CANCELLED"}),
    "WAITING": frozenset({"ACTIVE", "BLOCKED", "CANCELLED"}),
    "BLOCKED": frozenset({"ACTIVE", "FAILED", "CANCELLED"}),
    "COMPLETED": frozenset({"ACTIVE", "ARCHIVED"}),
    "FAILED": frozenset({"READY", "ACTIVE", "ARCHIVED"}),
    "CANCELLED": frozenset({"ARCHIVED"}),
    "ARCHIVED": frozenset(),
}

WORK_UNIT_TRANSITIONS: dict[str, frozenset[str]] = {
    "PENDING": frozenset({"READY", "CANCELLED"}),
    "READY": frozenset({"DISPATCHED", "CANCELLED"}),
    "DISPATCHED": frozenset({"RUNNING", "VERIFYING", "BLOCKED", "FAILED", "CANCELLED"}),
    "RUNNING": frozenset({"VERIFYING", "BLOCKED", "FAILED", "CANCELLED"}),
    "VERIFYING": frozenset({"SUCCEEDED", "FAILED", "BLOCKED", "CANCELLED"}),
    "BLOCKED": frozenset({"READY", "VERIFYING", "FAILED", "CANCELLED"}),
    "SUCCEEDED": frozenset(),
    "FAILED": frozenset({"READY", "CANCELLED"}),
    "CANCELLED": frozenset(),
}

DISPATCH_TRANSITIONS: dict[str, frozenset[str]] = {
    "CREATED": frozenset({"SUBMITTED", "RUNNING", "FAILED", "CANCELLED", "UNKNOWN"}),
    "SUBMITTED": frozenset({"RUNNING", "SUCCEEDED", "FAILED", "TIMED_OUT", "CANCELLED", "UNKNOWN"}),
    "RUNNING": frozenset({"SUCCEEDED", "FAILED", "TIMED_OUT", "CANCELLED", "UNKNOWN"}),
    "UNKNOWN": frozenset({"SUCCEEDED", "FAILED", "TIMED_OUT", "CANCELLED"}),
    "SUCCEEDED": frozenset(),
    "FAILED": frozenset(),
    "CANCELLED": frozenset(),
    "TIMED_OUT": frozenset(),
}


def _validate_transition(
    entity_label: str,
    from_state: str,
    to_state: str,
    allowed_states: tuple[str, ...],
    transition_map: dict[str, frozenset[str]],
) -> None:
    if from_state not in allowed_states:
        raise InvalidStateError(f"{entity_label} 起始状态非法: {from_state!r}")
    if to_state not in allowed_states:
        raise InvalidStateError(f"{entity_label} 目标状态非法: {to_state!r}")
    if from_state == to_state:
        return
    allowed_targets = transition_map.get(from_state, frozenset())
    if to_state not in allowed_targets:
        raise InvalidTransitionError(
            f"{entity_label} 禁止状态跃迁: {from_state} -> {to_state}（允许目标: {sorted(allowed_targets)}）"
        )


def validate_task_transition(from_state: str, to_state: str) -> None:
    _validate_transition("Task", from_state, to_state, TASK_STATES, TASK_TRANSITIONS)


def validate_work_unit_transition(from_state: str, to_state: str) -> None:
    _validate_transition("WorkUnit", from_state, to_state, WORK_UNIT_STATES, WORK_UNIT_TRANSITIONS)


def validate_dispatch_transition(from_state: str, to_state: str) -> None:
    _validate_transition("Dispatch", from_state, to_state, DISPATCH_STATES, DISPATCH_TRANSITIONS)


def validate_assurance_verdict(verdict: str) -> None:
    if verdict not in ASSURANCE_VERDICTS:
        raise InvalidStateError(
            f"AssuranceRecord verdict 非法: {verdict!r}（必须为 {ASSURANCE_VERDICTS} 之一，禁止将 UNKNOWN 强转为 PASS/FAIL）"
        )


def validate_failure_class(failure_class: str | None) -> None:
    if failure_class is not None and failure_class not in FAILURE_CLASSES:
        raise InvalidStateError(f"Dispatch failure_class 非法: {failure_class!r}（允许值: {FAILURE_CLASSES}）")


def validate_unknown_reason(unknown_reason: str | None) -> None:
    if unknown_reason is not None and unknown_reason not in UNKNOWN_REASONS:
        raise InvalidStateError(f"UNKNOWN reason 非法: {unknown_reason!r}（允许值: {UNKNOWN_REASONS}）")


def can_fallback_candidate(
    failure_class: str | None,
    assurance_verdict: str | None = None,
    has_other_adapter_candidate: bool = False,
) -> bool:
    """判定当前失败是否允许切换到下一个候选（BDD-5 核心不变量）。

    - 若已产出 Assurance(FAIL)（业务或范围未达标），严禁触发换候选重派；
    - 仅当 failure_class 属于单候选限流或瞬态基建错误时允许回落；
    - harness_unavailable 仅在存在不同 Adapter 的可用候选时允许回落；
    - quota_exhausted（账户级配额耗尽）与 execution_error / scope_violation 严禁同池回落。
    """
    if assurance_verdict == "FAIL":
        return False
    if failure_class is None:
        return False
    if failure_class == "harness_unavailable":
        return bool(has_other_adapter_candidate)
    return failure_class in INFRA_FALLBACK_FAILURE_CLASSES
