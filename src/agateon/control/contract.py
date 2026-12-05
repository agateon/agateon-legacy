"""Three-layer provenance OutcomeContract lifecycle and human-only revision control.

Implements T006 contract governance:
- Distinguishes `user_explicit`, `model_derived`, and `unconfirmed_assumption` clauses.
- Enforces immutability to execution models / replanners: ONLY explicit human
  intervention can produce a new version chained via `parent_hash`.
- Escalates high-risk `unconfirmed_assumption` clauses to Human Inbox when storage
  is provided.

Strict hexagonal boundary:
- Only imports stdlib, `agateon.domain`, and `agateon.plugins`.
- Never imports `agateon.storage`, `agateon.isolation`, or `agateon.adapters`.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

from agateon.domain.models import (
    ClauseProvenance,
    ContractClause,
    InboxItem,
    InboxKind,
    InboxType,
    OutcomeContract,
)
from agateon.plugins.protocols import GateStoragePort, StoragePort


class ContractMutationDeniedError(PermissionError):
    """Raised when a non-human actor attempts to mutate or revise an OutcomeContract."""


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def compute_contract_hash(
    *,
    goal_id: str,
    version: int,
    parent_hash: str | None,
    clauses: Sequence[ContractClause],
) -> str:
    """Compute canonical SHA-256 content hash for an OutcomeContract."""
    canonical = json.dumps(
        {
            "goal_id": goal_id,
            "version": version,
            "parent_hash": parent_hash,
            "clauses": [c.to_dict() for c in clauses],
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class ContractManager:
    """Manages immutable OutcomeContract creation, human-only revisions, and chain verification."""

    def create_initial_contract(
        self,
        goal_id: str,
        clauses: Sequence[ContractClause],
        *,
        approved_by: str | None = None,
        storage: StoragePort | None = None,
    ) -> OutcomeContract:
        """Create version 1 of an OutcomeContract and escalate high-risk assumptions."""
        clause_tuple = tuple(clauses)
        content_hash = compute_contract_hash(
            goal_id=goal_id,
            version=1,
            parent_hash=None,
            clauses=clause_tuple,
        )
        now = _utc_now_iso()
        contract = OutcomeContract(
            contract_id=f"ctr-{uuid.uuid4().hex[:12]}",
            goal_id=goal_id,
            version=1,
            clauses=clause_tuple,
            content_hash=content_hash,
            parent_hash=None,
            approved_by=approved_by,
            created_at=now,
        )

        if storage is not None:
            storage.append_event(
                goal_id,
                "contract_created",
                {
                    "contract_id": contract.contract_id,
                    "version": contract.version,
                    "content_hash": contract.content_hash,
                    "clause_count": len(contract.clauses),
                },
            )
            if isinstance(storage, GateStoragePort):
                for clause in contract.high_risk_unconfirmed():
                    storage.create_inbox_item(
                        InboxItem(
                            item_id=f"inb-{uuid.uuid4().hex[:12]}",
                            goal_id=goal_id,
                            inbox_type=InboxType.HUMAN,
                            kind=InboxKind.ASSUMPTION,
                            payload={
                                "contract_id": contract.contract_id,
                                "clause_id": clause.id,
                                "text": clause.text,
                                "risk": clause.risk.value,
                            },
                            status="OPEN",
                            created_at=now,
                        )
                    )

        return contract

    def revise_contract(
        self,
        current: OutcomeContract,
        new_clauses: Sequence[ContractClause],
        *,
        actor_type: str,
        actor_id: str,
        reason: str,
        storage: StoragePort | None = None,
    ) -> OutcomeContract:
        """Produce version N+1 chained by `parent_hash`. Strictly restricted to human actors."""
        if actor_type.strip().lower() != "human":
            raise ContractMutationDeniedError(
                f"Only explicit human actors may revise OutcomeContract (got actor_type={actor_type!r})"
            )
        if not actor_id.strip():
            raise ContractMutationDeniedError("Human actor_id must not be empty")
        if not reason.strip():
            raise ValueError("Contract revision reason must not be empty")

        next_version = current.version + 1
        clause_tuple = tuple(new_clauses)
        content_hash = compute_contract_hash(
            goal_id=current.goal_id,
            version=next_version,
            parent_hash=current.content_hash,
            clauses=clause_tuple,
        )
        now = _utc_now_iso()
        revised = OutcomeContract(
            contract_id=f"ctr-{uuid.uuid4().hex[:12]}",
            goal_id=current.goal_id,
            version=next_version,
            clauses=clause_tuple,
            content_hash=content_hash,
            parent_hash=current.content_hash,
            approved_by=actor_id,
            created_at=now,
        )

        if storage is not None:
            storage.append_event(
                current.goal_id,
                "contract_revised",
                {
                    "contract_id": revised.contract_id,
                    "version": revised.version,
                    "parent_hash": revised.parent_hash,
                    "content_hash": revised.content_hash,
                    "approved_by": actor_id,
                    "reason": reason,
                },
            )

        return revised

    def confirm_assumption(
        self,
        current: OutcomeContract,
        clause_id: str,
        *,
        human_id: str,
        updated_text: str | None = None,
        storage: StoragePort | None = None,
    ) -> OutcomeContract:
        """Promote an `unconfirmed_assumption` clause to `user_explicit` as a new contract version."""
        found = False
        updated: list[ContractClause] = []
        for clause in current.clauses:
            if clause.id == clause_id:
                found = True
                if clause.provenance != ClauseProvenance.UNCONFIRMED_ASSUMPTION:
                    raise ValueError(
                        f"Clause {clause_id} is {clause.provenance.value}, not unconfirmed_assumption"
                    )
                updated.append(
                    ContractClause(
                        id=clause.id,
                        text=updated_text if updated_text is not None else clause.text,
                        provenance=ClauseProvenance.USER_EXPLICIT,
                        risk=clause.risk,
                        verifiable_by=clause.verifiable_by,
                    )
                )
            else:
                updated.append(clause)

        if not found:
            raise KeyError(f"Clause not found in contract: {clause_id}")

        return self.revise_contract(
            current,
            updated,
            actor_type="human",
            actor_id=human_id,
            reason=f"Confirmed assumption clause {clause_id}",
            storage=storage,
        )

    def requires_human_confirmation(self, contract: OutcomeContract) -> tuple[ContractClause, ...]:
        """Return high-risk unconfirmed assumptions that must be resolved before PASS."""
        return contract.high_risk_unconfirmed()

    def verify_contract_chain(self, contracts: Sequence[OutcomeContract]) -> bool:
        """Verify canonical hashes, monotonic versions, and parent_hash links across revisions."""
        if not contracts:
            return False
        prev: OutcomeContract | None = None
        for idx, contract in enumerate(contracts):
            expected_hash = compute_contract_hash(
                goal_id=contract.goal_id,
                version=contract.version,
                parent_hash=contract.parent_hash,
                clauses=contract.clauses,
            )
            if contract.content_hash != expected_hash:
                return False
            if idx == 0:
                if contract.version != 1 or contract.parent_hash is not None:
                    return False
            else:
                assert prev is not None
                if contract.goal_id != prev.goal_id:
                    return False
                if contract.version != prev.version + 1:
                    return False
                if contract.parent_hash != prev.content_hash:
                    return False
                if not contract.approved_by:
                    return False
            prev = contract
        return True
