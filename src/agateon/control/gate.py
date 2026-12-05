"""Pre-Action Gate with unforgeable HMAC-SHA256 ActionGrants and 3-class routing.

Strict hexagonal boundary:
- Depends EXCLUSIVELY on standard library, `agateon.domain`, and `agateon.plugins`.
- Never imports `agateon.storage`, `agateon.isolation`, or `agateon.adapters`.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any, TypeVar

from agateon.domain.models import ActionGrant, InboxItem, InboxKind, InboxType
from agateon.plugins.protocols import GateStoragePort

TResult = TypeVar("TResult")


class ActionCategory(StrEnum):
    """Three-class Pre-Action Gate classification per SYSTEM-TECH-SPEC.md §2.1 FR-07."""

    PREAUTHORIZED_BOUNDED = "preauthorized_bounded"
    OUT_OF_SCOPE_EXPANSION = "out_of_scope_expansion"
    UNAUTHORIZED_HIGH_RISK = "unauthorized_high_risk"


@dataclass(frozen=True, slots=True)
class ActionProposal:
    """Structured external/side-effect action request submitted to Pre-Action Gate."""

    goal_id: str
    action: str
    target: str
    cost: int = 1
    payload: dict[str, Any] = field(default_factory=dict)
    is_goal_expansion: bool = False

    def __post_init__(self) -> None:
        if not self.goal_id.strip():
            raise ValueError("ActionProposal.goal_id must not be empty")
        if not self.action.strip():
            raise ValueError("ActionProposal.action must not be empty")
        if self.cost <= 0:
            raise ValueError("ActionProposal.cost must be > 0")


@dataclass(frozen=True, slots=True)
class GateDecision:
    """Deterministic decision returned by PreActionGate."""

    allowed: bool
    category: ActionCategory
    reason: str
    grant_id: str | None = None
    inbox_item_id: str | None = None
    event_hash: str = ""
    follow_up_archived: bool = False


def _utc_now(now: datetime | None = None) -> datetime:
    if now is None:
        return datetime.now(UTC)
    return now.astimezone(UTC) if now.tzinfo is not None else now.replace(tzinfo=UTC)


def _iso(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _canonical_json(data: dict[str, Any]) -> str:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _scope_allows(scope: dict[str, Any], action: str, target: str) -> bool:
    allowed_actions = scope.get("actions")
    if (
        allowed_actions is not None
        and "*" not in allowed_actions
        and action not in allowed_actions
    ):
        return False

    allowed_targets = scope.get("targets")
    if (
        allowed_targets is not None
        and "*" not in allowed_targets
        and target not in allowed_targets
    ):
        return False

    target_prefixes = scope.get("target_prefixes")
    return not (
        target_prefixes is not None
        and not any(target.startswith(str(prefix)) for prefix in target_prefixes)
    )


class PreActionGate:
    """Control-plane Pre-Action Gate backed solely by GateStoragePort."""

    def __init__(
        self,
        storage: GateStoragePort,
        *,
        secret_key: bytes | None = None,
    ) -> None:
        self._storage = storage
        self._secret_key = secret_key if secret_key is not None else secrets.token_bytes(32)
        if len(self._secret_key) < 16:
            raise ValueError("PreActionGate secret_key must be at least 16 bytes")

    def _sign_grant(
        self,
        *,
        grant_id: str,
        goal_id: str,
        scope: dict[str, Any],
        expires_at: str,
        budget_limit: int,
    ) -> str:
        canonical = _canonical_json(
            {
                "grant_id": grant_id,
                "goal_id": goal_id,
                "scope": scope,
                "expires_at": expires_at,
                "budget_limit": budget_limit,
            }
        )
        return hmac.new(self._secret_key, canonical.encode("utf-8"), hashlib.sha256).hexdigest()

    def issue_grant(
        self,
        *,
        goal_id: str,
        scope: dict[str, Any],
        budget_limit: int,
        ttl_seconds: int = 3600,
        now: datetime | None = None,
    ) -> ActionGrant:
        """Issue an unforgeable HMAC-SHA256 ActionGrant and persist via StoragePort."""
        if budget_limit <= 0:
            raise ValueError("budget_limit must be > 0")
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be > 0")

        issued_dt = _utc_now(now)
        expires_at = _iso(issued_dt + timedelta(seconds=ttl_seconds))
        grant_id = f"grt_{uuid.uuid4().hex}"
        token_hmac = self._sign_grant(
            grant_id=grant_id,
            goal_id=goal_id,
            scope=scope,
            expires_at=expires_at,
            budget_limit=budget_limit,
        )
        event_hash = self._storage.append_event(
            goal_id,
            "grant_issued",
            {
                "grant_id": grant_id,
                "scope": scope,
                "budget_limit": budget_limit,
                "expires_at": expires_at,
            },
        )
        grant = ActionGrant(
            grant_id=grant_id,
            goal_id=goal_id,
            token_hmac=token_hmac,
            scope=dict(scope),
            expires_at=expires_at,
            budget_limit=budget_limit,
            budget_used=0,
            revoked_at=None,
            created_event_hash=event_hash,
        )
        self._storage.save_grant(grant)
        return grant

    def revoke_grant(
        self,
        grant_id: str,
        *,
        reason: str = "revoked_by_human",
        now: datetime | None = None,
    ) -> bool:
        """Immediately revoke an ActionGrant so all subsequent calls are rejected."""
        grant = self._storage.get_grant(grant_id)
        if grant is None:
            return False
        revoked_at = _iso(_utc_now(now))
        revoked = self._storage.revoke_grant(grant_id, revoked_at)
        if revoked:
            self._storage.append_event(
                grant.goal_id,
                "grant_revoked",
                {"grant_id": grant_id, "revoked_at": revoked_at, "reason": reason},
            )
        return revoked

    def _block_and_escalate(
        self,
        proposal: ActionProposal,
        *,
        reason: str,
        grant_id: str | None,
    ) -> GateDecision:
        item = InboxItem(
            item_id=f"inb_{uuid.uuid4().hex}",
            goal_id=proposal.goal_id,
            inbox_type=InboxType.HUMAN,
            kind=InboxKind.ACTION_PROPOSAL,
            payload={
                "action": proposal.action,
                "target": proposal.target,
                "cost": proposal.cost,
                "reason": reason,
                "grant_id": grant_id,
                "proposal_payload": dict(proposal.payload),
            },
        )
        saved = self._storage.create_inbox_item(item)
        event_hash = self._storage.append_event(
            proposal.goal_id,
            "action_blocked",
            {
                "action": proposal.action,
                "target": proposal.target,
                "cost": proposal.cost,
                "grant_id": grant_id,
                "reason": reason,
                "inbox_item_id": saved.item_id,
            },
        )
        return GateDecision(
            allowed=False,
            category=ActionCategory.UNAUTHORIZED_HIGH_RISK,
            reason=reason,
            grant_id=grant_id,
            inbox_item_id=saved.item_id,
            event_hash=event_hash,
        )

    def evaluate_and_consume(
        self,
        proposal: ActionProposal,
        *,
        grant_id: str | None = None,
        token_hmac: str | None = None,
        now: datetime | None = None,
    ) -> GateDecision:
        """Classify proposal, verify HMAC grant, and atomically deduct budget."""
        if proposal.is_goal_expansion:
            event_hash = self._storage.append_event(
                proposal.goal_id,
                "follow_up_proposal_archived",
                {
                    "action": proposal.action,
                    "target": proposal.target,
                    "payload": dict(proposal.payload),
                },
            )
            return GateDecision(
                allowed=False,
                category=ActionCategory.OUT_OF_SCOPE_EXPANSION,
                reason="goal_expansion_archived_as_follow_up",
                event_hash=event_hash,
                follow_up_archived=True,
            )

        if not grant_id or not token_hmac:
            return self._block_and_escalate(
                proposal,
                reason="missing_action_grant",
                grant_id=grant_id,
            )

        grant = self._storage.get_grant(grant_id)
        if grant is None:
            return self._block_and_escalate(
                proposal,
                reason="unknown_grant",
                grant_id=grant_id,
            )

        if grant.goal_id != proposal.goal_id:
            return self._block_and_escalate(
                proposal,
                reason="grant_goal_mismatch",
                grant_id=grant_id,
            )

        expected_hmac = self._sign_grant(
            grant_id=grant.grant_id,
            goal_id=grant.goal_id,
            scope=grant.scope,
            expires_at=grant.expires_at,
            budget_limit=grant.budget_limit,
        )
        if not (
            hmac.compare_digest(expected_hmac, grant.token_hmac)
            and hmac.compare_digest(expected_hmac, token_hmac)
        ):
            return self._block_and_escalate(
                proposal,
                reason="forged_or_tampered_grant_token",
                grant_id=grant_id,
            )

        if not _scope_allows(grant.scope, proposal.action, proposal.target):
            return self._block_and_escalate(
                proposal,
                reason="action_out_of_grant_scope",
                grant_id=grant_id,
            )

        now_iso = _iso(_utc_now(now))
        if grant.revoked_at is not None:
            return self._block_and_escalate(
                proposal,
                reason="grant_revoked",
                grant_id=grant_id,
            )

        if grant.expires_at <= now_iso:
            return self._block_and_escalate(
                proposal,
                reason="grant_expired",
                grant_id=grant_id,
            )

        consumed = self._storage.consume_grant_budget_atomic(
            grant_id=grant.grant_id,
            token_hmac=token_hmac,
            amount=proposal.cost,
            now_iso=now_iso,
        )
        if not consumed:
            return self._block_and_escalate(
                proposal,
                reason="grant_budget_exhausted_or_revoked",
                grant_id=grant_id,
            )

        event_hash = self._storage.append_event(
            proposal.goal_id,
            "action_allowed",
            {
                "grant_id": grant.grant_id,
                "action": proposal.action,
                "target": proposal.target,
                "cost": proposal.cost,
            },
        )
        return GateDecision(
            allowed=True,
            category=ActionCategory.PREAUTHORIZED_BOUNDED,
            reason="preauthorized_within_budget",
            grant_id=grant.grant_id,
            event_hash=event_hash,
        )

    def execute_guarded(
        self,
        proposal: ActionProposal,
        executor: Callable[[ActionProposal], TResult],
        *,
        grant_id: str | None = None,
        token_hmac: str | None = None,
        now: datetime | None = None,
    ) -> tuple[GateDecision, TResult | None]:
        """Physically gate a managed external action channel before invoking executor."""
        decision = self.evaluate_and_consume(
            proposal,
            grant_id=grant_id,
            token_hmac=token_hmac,
            now=now,
        )
        if not decision.allowed:
            return decision, None
        return decision, executor(proposal)
