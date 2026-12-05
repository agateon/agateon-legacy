"""Unit tests for SQLiteLedger (StoragePort) and PreActionGate (T004 & T101)."""

from __future__ import annotations

import ast
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from agateon.control import ActionCategory, ActionProposal, PreActionGate
from agateon.domain import (
    Artifact,
    Attempt,
    InboxItem,
    InboxKind,
    InboxType,
    MemoryEntry,
    MemoryLayer,
    PlanRevision,
    Profile,
    SandboxStatus,
    SkillLifecycle,
    SkillPackage,
    WorkUnit,
    WorkUnitStatus,
)
from agateon.plugins import GateStoragePort, StoragePort
from agateon.plugins.protocols import ControlPlaneStoragePort
from agateon.storage import SQLiteLedger, verify_sqlite_ledger_offline


def test_sqlite_ledger_wal_artifacts_dual_inbox_and_offline_tamper_detection(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "agateon.db"
    ledger = SQLiteLedger(db_path)

    assert isinstance(ledger, StoragePort)
    assert isinstance(ledger, GateStoragePort)
    assert isinstance(ledger, ControlPlaneStoragePort)
    assert ledger.journal_mode() == "wal"
    assert ledger.schema_versions() == [1, 2]

    # Idempotent re-initialization on existing DB.
    ledger2 = SQLiteLedger(db_path)
    assert ledger2.journal_mode() == "wal"
    assert ledger2.schema_versions() == [1, 2]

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
        path_or_uri="receipts/receipt.json",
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


def test_sqlite_ledger_v1_to_v2_migration_and_m2_entities_crud(tmp_path: Path) -> None:
    """T101: Idempotent v1->v2 migration + Profiles, Skills, Plans, WorkUnits & Memory CRUD."""
    db_path = tmp_path / "legacy_v1.db"

    # Simulate an existing G1 v1-only SQLite database before opening SQLiteLedger.
    conn = sqlite3.connect(str(db_path))
    try:
        conn.executescript(
            """
            CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL);
            INSERT INTO schema_migrations(version, applied_at) VALUES (1, '2026-12-04T00:00:00Z');
            CREATE TABLE events (
                seq INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id TEXT UNIQUE NOT NULL,
                goal_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                prev_hash TEXT NOT NULL,
                event_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        conn.commit()
    finally:
        conn.close()

    ledger = SQLiteLedger(db_path)
    assert ledger.schema_versions() == [1, 2]
    assert ledger.verify_ledger_chain() is True

    # 1. Profile upsert & filter
    prof = Profile(
        profile_id="prof-1",
        name="software-iteration",
        version=1,
        spec={"intent_template": "default", "blueprint": ["plan", "code"]},
        lifecycle_state=SkillLifecycle.CANDIDATE,
        updated_at="2026-12-05T10:00:00Z",
    )
    ledger.save_profile(prof)
    assert ledger.get_profile("prof-1") == prof
    assert len(ledger.list_profiles(lifecycle_state=SkillLifecycle.CANDIDATE)) == 1
    assert ledger.list_profiles(lifecycle_state=SkillLifecycle.VERIFIED) == []

    # 2. Skill persistence & lifecycle transition
    skill = SkillPackage(
        skill_id="sk-1",
        name="pdf-extract",
        source_uri="https://example.com/skills/pdf-extract",
        pinned_version="1.0.0",
        sha256="b" * 64,
        declared_permissions={"scripts": False, "network": False},
        lifecycle_state=SkillLifecycle.CANDIDATE,
        updated_at="2026-12-05T10:00:00Z",
    )
    ledger.save_skill(skill)
    assert ledger.get_skill("sk-1") == skill
    assert (
        ledger.update_skill_lifecycle("sk-1", SkillLifecycle.VERIFIED, "2026-12-05T10:05:00Z")
        is True
    )
    assert ledger.get_skill("sk-1").lifecycle_state == SkillLifecycle.VERIFIED  # type: ignore[union-attr]
    assert len(ledger.list_skills(lifecycle_state=SkillLifecycle.VERIFIED)) == 1

    # 3. PlanRevision & WorkUnit + COMPLETED immutability guard
    rev1 = PlanRevision(
        revision_id="rev-1",
        goal_id="goal-m2",
        version=1,
        graph={"nodes": ["u1", "u2"], "edges": [["u1", "u2"]]},
        created_at="2026-12-05T10:01:00Z",
    )
    ledger.save_plan_revision(rev1)
    assert ledger.get_plan_revision("rev-1") == rev1
    assert [r.revision_id for r in ledger.list_plan_revisions("goal-m2")] == ["rev-1"]

    unit = WorkUnit(
        unit_id="u1",
        revision_id="rev-1",
        title="Implement storage",
        status=WorkUnitStatus.PENDING,
        profile_snapshot={"profile_id": "prof-1"},
        scope_grant={"paths": ["src/"]},
    )
    ledger.save_work_unit(unit)
    assert ledger.get_work_unit("u1") == unit
    assert ledger.update_work_unit_status("u1", WorkUnitStatus.COMPLETED) is True
    # COMPLETED WorkUnit is immutable: cannot overwrite or change status.
    assert ledger.update_work_unit_status("u1", WorkUnitStatus.FAILED) is False
    with pytest.raises(ValueError, match="immutable"):
        ledger.save_work_unit(
            WorkUnit(unit_id="u1", revision_id="rev-1", title="Mutated", status=WorkUnitStatus.PENDING)
        )

    # 4. Three-layer MemoryEntry upsert, query, and delete
    mem = MemoryEntry(
        entry_id="mem-1",
        layer=MemoryLayer.WORKSPACE_KNOWLEDGE,
        scope_key="repo:agateon",
        content="Use SQLite WAL only",
        source_ref="goal-m2",
        updated_at="2026-12-05T10:02:00Z",
    )
    ledger.save_memory_entry(mem)
    assert ledger.get_memory_entry("mem-1") == mem
    assert (
        len(
            ledger.list_memory_entries(
                layer=MemoryLayer.WORKSPACE_KNOWLEDGE, scope_key="repo:agateon"
            )
        )
        == 1
    )
    assert ledger.delete_memory_entry("mem-1") is True
    assert ledger.get_memory_entry("mem-1") is None
    assert ledger.delete_memory_entry("mem-1") is False


def test_sqlite_ledger_intent_before_dispatch_and_crash_recovery(tmp_path: Path) -> None:
    """T101 (NFR-03): Persist Attempt(PENDING) before dispatch; crash converges to UNKNOWN."""
    ledger = SQLiteLedger(tmp_path / "attempts.db")

    att_ok = Attempt(
        attempt_id="att-1",
        unit_id="u1",
        runner_id="local",
        harness_id="opencode",
        sandbox_backend="unshare",
        sandbox_probe_status=SandboxStatus.PASS,
        injected_skill_hashes=("c" * 64,),
        started_at="2026-12-05T10:00:00Z",
    )
    att_crashed = Attempt(
        attempt_id="att-2",
        unit_id="u1",
        runner_id="local",
        harness_id="dsh",
        sandbox_backend="bwrap",
        sandbox_probe_status=SandboxStatus.PASS,
        started_at="2026-12-05T10:01:00Z",
    )
    ledger.record_attempt_intent(att_ok)
    ledger.record_attempt_intent(att_crashed)

    fetched = ledger.get_attempt("att-1")
    assert fetched is not None
    assert fetched[1] == "PENDING"

    # Normal completion transitions PENDING -> COMPLETED and becomes immutable.
    assert (
        ledger.complete_attempt(
            "att-1",
            status="COMPLETED",
            exit_code=0,
            cmdstream_summary={"usage": {"totalTokens": 1200}},
            finished_at="2026-12-05T10:02:00Z",
        )
        is True
    )
    assert (
        ledger.complete_attempt(
            "att-1",
            status="FAILED",
            exit_code=1,
            cmdstream_summary={},
            finished_at="2026-12-05T10:03:00Z",
        )
        is False
    )

    # Crash recovery converges only unclosed PENDING attempts to UNKNOWN.
    recovered = ledger.recover_pending_attempts("2026-12-05T10:05:00Z")
    assert recovered == ["att-2"]
    assert ledger.get_attempt("att-2")[1] == "UNKNOWN"  # type: ignore[index]
    assert ledger.get_attempt("att-1")[1] == "COMPLETED"  # type: ignore[index]
    assert len(ledger.list_attempts("u1")) == 2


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
