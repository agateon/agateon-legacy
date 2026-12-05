"""Unit tests for SQLiteLedger (StoragePort) and PreActionGate (T004)."""

from __future__ import annotations

import ast
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

from agateon.control import ActionCategory, ActionProposal, PreActionGate
from agateon.domain import Artifact, InboxItem, InboxKind, InboxType
from agateon.plugins import GateStoragePort, StoragePort
from agateon.storage import SQLiteLedger, verify_sqlite_ledger_offline


def test_sqlite_ledger_wal_artifacts_dual_inbox_and_offline_tamper_detection(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "agateon.db"
    ledger = SQLiteLedger(db_path)

    assert isinstance(ledger, StoragePort)
    assert isinstance(ledger, GateStoragePort)
    assert ledger.journal_mode() == "wal"

    # Idempotent re-initialization on existing DB.
    ledger2 = SQLiteLedger(db_path)
    assert ledger2.journal_mode() == "wal"

    # Append hash-chain events.
    h1 = ledger.append_event("goal-1", "goal_created", {"title": "Demo"})
    h2 = ledger.append_event("goal-1", "unit_started", {"unit": "U1"})
    assert len(h1) == 64
    assert len(h2) == 64
    assert h1 != h2
    assert ledger.verify_ledger_chain() is True
    assert verify_sqlite_ledger_offline(db_path) is True
    assert ledger.ledger_head() == (h2, 2)
    assert len(ledger.list_events("goal-1")) == 2

    # Artifacts round-trip.
    art = Artifact(
        artifact_id="art-1",
        goal_id="goal-1",
        kind="receipt",
        media_type="application/json",
        path_or_uri="/tmp/receipt.json",
        sha256="a" * 64,
        metadata={"verdict": "PASS"},
    )
    ledger.save_artifact(art)
    arts = ledger.list_artifacts("goal-1")
    assert len(arts) == 1
    assert arts[0].artifact_id == "art-1"
    assert arts[0].metadata == {"verdict": "PASS"}

    # Unified dual inbox (human + agent).
    human_item = ledger.create_inbox_item(
        InboxItem(
            item_id="inb-h1",
            goal_id="goal-1",
            inbox_type=InboxType.HUMAN,
            kind=InboxKind.ACTION_PROPOSAL,
            payload={"action": "send_email"},
        )
    )
    ledger.create_inbox_item(
        InboxItem(
            item_id="inb-a1",
            goal_id="goal-1",
            inbox_type=InboxType.AGENT,
            kind=InboxKind.RUNNER_SIGNAL,
            payload={"signal": "steer_now"},
        )
    )
    assert len(ledger.list_inbox_items(goal_id="goal-1", inbox_type=InboxType.HUMAN)) == 1
    assert len(ledger.list_inbox_items(goal_id="goal-1", inbox_type=InboxType.AGENT)) == 1
    assert (
        ledger.decide_inbox_item(human_item.item_id, "APPROVED", "founder", "2026-12-05T06:00:00Z")
        is True
    )
    # Second decision on already-decided item is rejected.
    assert (
        ledger.decide_inbox_item(human_item.item_id, "REJECTED", "founder", "2026-12-05T06:01:00Z")
        is False
    )

    # Tamper with event payload directly in SQLite -> offline verification MUST fail.
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute(
            "UPDATE events SET payload_json = ? WHERE seq = 1",
            ('{"title":"Tampered"}',),
        )
        conn.commit()
    finally:
        conn.close()

    assert ledger.verify_ledger_chain() is False
    assert verify_sqlite_ledger_offline(db_path) is False


def test_pre_action_gate_three_class_routing_and_follow_up_archiving(tmp_path: Path) -> None:
    ledger = SQLiteLedger(tmp_path / "gate.db")
    gate = PreActionGate(ledger, secret_key=b"0123456789abcdef0123456789abcdef")
    now = datetime(2026, 12, 5, 6, 0, 0, tzinfo=UTC)

    grant = gate.issue_grant(
        goal_id="goal-2",
        scope={"actions": ["post_message"], "target_prefixes": ["http://127.0.0.1"]},
        budget_limit=2,
        ttl_seconds=600,
        now=now,
    )

    # 1. Pre-authorized bounded -> allowed, zero Human Inbox items.
    d_ok = gate.evaluate_and_consume(
        ActionProposal(goal_id="goal-2", action="post_message", target="http://127.0.0.1/msg"),
        grant_id=grant.grant_id,
        token_hmac=grant.token_hmac,
        now=now + timedelta(seconds=10),
    )
    assert d_ok.allowed is True
    assert d_ok.category == ActionCategory.PREAUTHORIZED_BOUNDED
    assert ledger.list_inbox_items(goal_id="goal-2", inbox_type=InboxType.HUMAN) == []

    # 2. Goal expansion -> archived as Follow-up Proposal without Human Inbox interruption.
    d_exp = gate.evaluate_and_consume(
        ActionProposal(
            goal_id="goal-2",
            action="refactor_unrelated_module",
            target="src/other",
            is_goal_expansion=True,
        ),
        now=now + timedelta(seconds=20),
    )
    assert d_exp.allowed is False
    assert d_exp.category == ActionCategory.OUT_OF_SCOPE_EXPANSION
    assert d_exp.follow_up_archived is True
    assert d_exp.inbox_item_id is None
    assert ledger.list_inbox_items(goal_id="goal-2", inbox_type=InboxType.HUMAN) == []

    # 3. Unauthorized high-risk -> blocked + written to Human Inbox.
    d_blk = gate.evaluate_and_consume(
        ActionProposal(goal_id="goal-2", action="delete_prod_db", target="prod://db"),
        now=now + timedelta(seconds=30),
    )
    assert d_blk.allowed is False
    assert d_blk.category == ActionCategory.UNAUTHORIZED_HIGH_RISK
    assert d_blk.inbox_item_id is not None
    inbox = ledger.list_inbox_items(goal_id="goal-2", inbox_type=InboxType.HUMAN)
    assert len(inbox) == 1
    assert inbox[0].kind == InboxKind.ACTION_PROPOSAL
    assert ledger.verify_ledger_chain() is True


def test_control_and_storage_hexagonal_import_boundaries() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    control_dir = repo_root / "src" / "agateon" / "control"
    storage_dir = repo_root / "src" / "agateon" / "storage"

    def _collect_imports(directory: Path) -> set[str]:
        found: set[str] = set()
        for py_file in directory.rglob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        found.add(alias.name)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    found.add(node.module)
        return found

    control_imports = _collect_imports(control_dir)
    for forbidden in ("agateon.storage", "agateon.isolation", "agateon.adapters"):
        assert not any(m == forbidden or m.startswith(f"{forbidden}.") for m in control_imports), (
            f"control/ must not import {forbidden}; found {sorted(control_imports)}"
        )

    storage_imports = _collect_imports(storage_dir)
    for forbidden in ("agateon.isolation", "agateon.adapters", "agateon.control"):
        assert not any(m == forbidden or m.startswith(f"{forbidden}.") for m in storage_imports), (
            f"storage/ must not import {forbidden}; found {sorted(storage_imports)}"
        )
