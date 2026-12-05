"""SQLite WAL ledger, M2 entity persistence, dual inbox, and atomic ActionGrant store.

Implements `StoragePort`, `GateStoragePort`, and `ControlPlaneStoragePort`:
- WAL journal mode + idempotent schema migrations (v1 -> v2, NFR-01 / NFR-03)
- Append-only SHA-256 hash-chain audit `events` with offline verification
- `artifacts` metadata store anchored by SHA-256
- Unified dual inbox (`inbox_items`: Human Inbox + Agent/Runner Inbox)
- Single-statement atomic SQL budget deduction for `action_grants`
- M2 persistence: `profiles`, `skills`, `plan_revisions`, `work_units`, `memory_entries`,
  and Intent-Before-Dispatch `attempts` (`PENDING` -> terminal / crash `UNKNOWN` recovery)

Strict hexagonal boundary:
- Only imports from standard library and `agateon.domain` / `agateon.plugins`.
- Never imports `agateon.isolation`, `agateon.adapters`, or `agateon.control`.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agateon.domain.models import (
    ActionGrant,
    Artifact,
    Attempt,
    InboxItem,
    InboxKind,
    InboxType,
    LedgerEvent,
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

GENESIS_HASH = "0" * 64
VALID_TERMINAL_ATTEMPT_STATUSES = {"COMPLETED", "FAILED", "UNKNOWN"}

_SCHEMA_V1_SQL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS events (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT UNIQUE NOT NULL,
    goal_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    prev_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_events_goal_id ON events(goal_id);

CREATE TABLE IF NOT EXISTS artifacts (
    artifact_id TEXT PRIMARY KEY,
    goal_id TEXT NOT NULL,
    unit_id TEXT,
    attempt_id TEXT,
    kind TEXT NOT NULL,
    media_type TEXT NOT NULL,
    path_or_uri TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    metadata_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_artifacts_goal_id ON artifacts(goal_id);

CREATE TABLE IF NOT EXISTS action_grants (
    grant_id TEXT PRIMARY KEY,
    goal_id TEXT NOT NULL,
    token_hmac TEXT NOT NULL,
    scope_json TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    budget_limit INTEGER NOT NULL,
    budget_used INTEGER NOT NULL DEFAULT 0,
    revoked_at TEXT,
    created_event_hash TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_action_grants_goal_id ON action_grants(goal_id);

CREATE TABLE IF NOT EXISTS inbox_items (
    item_id TEXT PRIMARY KEY,
    goal_id TEXT NOT NULL,
    inbox_type TEXT NOT NULL,
    kind TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'OPEN',
    decided_by TEXT,
    created_at TEXT NOT NULL,
    decided_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_inbox_items_filter ON inbox_items(goal_id, inbox_type, status);
"""

_SCHEMA_V2_SQL = """
CREATE TABLE IF NOT EXISTS profiles (
    profile_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    version INTEGER NOT NULL,
    spec_json TEXT NOT NULL,
    lifecycle_state TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_profiles_lifecycle ON profiles(lifecycle_state);

CREATE TABLE IF NOT EXISTS skills (
    skill_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    source_uri TEXT NOT NULL,
    pinned_version TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    declared_permissions_json TEXT NOT NULL,
    lifecycle_state TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_skills_lifecycle ON skills(lifecycle_state);

CREATE TABLE IF NOT EXISTS plan_revisions (
    revision_id TEXT PRIMARY KEY,
    goal_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    graph_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_plan_revisions_goal_id ON plan_revisions(goal_id, version);

CREATE TABLE IF NOT EXISTS work_units (
    unit_id TEXT PRIMARY KEY,
    revision_id TEXT NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL,
    profile_snapshot_json TEXT NOT NULL,
    scope_grant_json TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_work_units_revision_id ON work_units(revision_id);

CREATE TABLE IF NOT EXISTS memory_entries (
    entry_id TEXT PRIMARY KEY,
    layer TEXT NOT NULL,
    scope_key TEXT NOT NULL,
    content TEXT NOT NULL,
    source_ref TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_memory_layer_scope ON memory_entries(layer, scope_key);

CREATE TABLE IF NOT EXISTS attempts (
    attempt_id TEXT PRIMARY KEY,
    unit_id TEXT NOT NULL,
    runner_id TEXT NOT NULL,
    harness_id TEXT NOT NULL,
    sandbox_backend TEXT NOT NULL,
    sandbox_probe_status TEXT NOT NULL,
    injected_skill_hashes_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING',
    exit_code INTEGER,
    cmdstream_summary_json TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_attempts_unit_id ON attempts(unit_id);
CREATE INDEX IF NOT EXISTS idx_attempts_status ON attempts(status);
"""


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def _canonical_json(data: Any) -> str:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compute_event_hash(
    *,
    seq: int,
    event_id: str,
    goal_id: str,
    event_type: str,
    payload_json: str,
    prev_hash: str,
    created_at: str,
) -> str:
    """Compute deterministic SHA-256 hash linking an event to prev_hash."""
    material = f"{seq}|{event_id}|{goal_id}|{event_type}|{payload_json}|{prev_hash}|{created_at}"
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def default_db_path() -> Path:
    """Resolve NFR-01 default SQLite database path (respects AGATEON_HOME)."""
    agateon_home = os.environ.get("AGATEON_HOME")
    if agateon_home:
        return Path(agateon_home).expanduser().resolve() / "data" / "agateon.db"
    return Path.home().resolve() / ".local" / "share" / "agateon" / "agateon.db"


def verify_sqlite_ledger_offline(db_path: Path) -> bool:
    """Independently verify the entire SHA-256 hash chain in a SQLite ledger file."""
    resolved = Path(db_path).resolve()
    if not resolved.exists():
        return False
    conn = sqlite3.connect(f"file:{resolved}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            "SELECT seq, event_id, goal_id, event_type, payload_json, prev_hash, "
            "event_hash, created_at FROM events ORDER BY seq ASC"
        ).fetchall()
    finally:
        conn.close()

    expected_prev = GENESIS_HASH
    for seq, event_id, goal_id, event_type, payload_json, prev_hash, event_hash, created_at in rows:
        if prev_hash != expected_prev:
            return False
        recomputed = compute_event_hash(
            seq=int(seq),
            event_id=str(event_id),
            goal_id=str(goal_id),
            event_type=str(event_type),
            payload_json=str(payload_json),
            prev_hash=str(prev_hash),
            created_at=str(created_at),
        )
        if recomputed != event_hash:
            return False
        expected_prev = str(event_hash)
    return True


class SQLiteLedger:
    """SQLite WAL storage implementing StoragePort, GateStoragePort, and ControlPlaneStoragePort."""

    def __init__(self, db_path: Path | None = None) -> None:
        self._db_path = (db_path or default_db_path()).resolve()
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._initialize()

    @property
    def db_path(self) -> Path:
        return self._db_path

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(
            str(self._db_path),
            timeout=10.0,
            isolation_level=None,
            check_same_thread=False,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute("PRAGMA busy_timeout=5000;")
        return conn

    def _initialize(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.executescript(_SCHEMA_V1_SQL)
                conn.execute(
                    "INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES (1, ?)",
                    (_utc_now_iso(),),
                )
                conn.executescript(_SCHEMA_V2_SQL)
                conn.execute(
                    "INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES (2, ?)",
                    (_utc_now_iso(),),
                )
            finally:
                conn.close()

    def schema_versions(self) -> list[int]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT version FROM schema_migrations ORDER BY version ASC"
            ).fetchall()
            return [int(r["version"]) for r in rows]
        finally:
            conn.close()

    def journal_mode(self) -> str:
        conn = self._connect()
        try:
            row = conn.execute("PRAGMA journal_mode;").fetchone()
            return str(row[0]).lower() if row else ""
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # Append-only SHA-256 hash-chain events
    # ------------------------------------------------------------------

    def append_event(self, goal_id: str, event_type: str, payload: dict[str, Any]) -> str:
        event_id = f"evt_{uuid.uuid4().hex}"
        payload_json = _canonical_json(payload)
        created_at = _utc_now_iso()

        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                last_row = conn.execute(
                    "SELECT seq, event_hash FROM events ORDER BY seq DESC LIMIT 1"
                ).fetchone()
                prev_hash = str(last_row["event_hash"]) if last_row else GENESIS_HASH
                next_seq = int(last_row["seq"]) + 1 if last_row else 1
                event_hash = compute_event_hash(
                    seq=next_seq,
                    event_id=event_id,
                    goal_id=goal_id,
                    event_type=event_type,
                    payload_json=payload_json,
                    prev_hash=prev_hash,
                    created_at=created_at,
                )
                conn.execute(
                    "INSERT INTO events("
                    "seq, event_id, goal_id, event_type, payload_json, "
                    "prev_hash, event_hash, created_at"
                    ") VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        next_seq,
                        event_id,
                        goal_id,
                        event_type,
                        payload_json,
                        prev_hash,
                        event_hash,
                        created_at,
                    ),
                )
                conn.execute("COMMIT;")
                return event_hash
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                conn.close()

    def verify_ledger_chain(self) -> bool:
        return verify_sqlite_ledger_offline(self._db_path)

    def ledger_head(self) -> tuple[str, int]:
        conn = self._connect()
        try:
            count_row = conn.execute("SELECT COUNT(*) AS cnt FROM events").fetchone()
            count = int(count_row["cnt"]) if count_row else 0
            last_row = conn.execute(
                "SELECT event_hash FROM events ORDER BY seq DESC LIMIT 1"
            ).fetchone()
            head_hash = str(last_row["event_hash"]) if last_row else GENESIS_HASH
            return head_hash, count
        finally:
            conn.close()

    def list_events(self, goal_id: str | None = None) -> list[LedgerEvent]:
        conn = self._connect()
        try:
            if goal_id is not None:
                rows = conn.execute(
                    "SELECT * FROM events WHERE goal_id = ? ORDER BY seq ASC",
                    (goal_id,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM events ORDER BY seq ASC").fetchall()
            return [
                LedgerEvent(
                    seq=int(r["seq"]),
                    event_id=str(r["event_id"]),
                    goal_id=str(r["goal_id"]),
                    event_type=str(r["event_type"]),
                    payload=json.loads(str(r["payload_json"])),
                    prev_hash=str(r["prev_hash"]),
                    event_hash=str(r["event_hash"]),
                    created_at=str(r["created_at"]),
                )
                for r in rows
            ]
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # ActionGrant persistence & single-statement atomic budget deduction
    # ------------------------------------------------------------------

    def save_grant(self, grant: ActionGrant) -> None:
        scope_json = _canonical_json(grant.scope)
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                conn.execute(
                    "INSERT INTO action_grants("
                    "grant_id, goal_id, token_hmac, scope_json, expires_at, "
                    "budget_limit, budget_used, revoked_at, created_event_hash"
                    ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        grant.grant_id,
                        grant.goal_id,
                        grant.token_hmac,
                        scope_json,
                        grant.expires_at,
                        grant.budget_limit,
                        grant.budget_used,
                        grant.revoked_at,
                        grant.created_event_hash,
                    ),
                )
                conn.execute("COMMIT;")
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                conn.close()

    def get_grant(self, grant_id: str) -> ActionGrant | None:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT * FROM action_grants WHERE grant_id = ?",
                (grant_id,),
            ).fetchone()
            if row is None:
                return None
            return ActionGrant(
                grant_id=str(row["grant_id"]),
                goal_id=str(row["goal_id"]),
                token_hmac=str(row["token_hmac"]),
                scope=json.loads(str(row["scope_json"])),
                expires_at=str(row["expires_at"]),
                budget_limit=int(row["budget_limit"]),
                budget_used=int(row["budget_used"]),
                revoked_at=str(row["revoked_at"]) if row["revoked_at"] is not None else None,
                created_event_hash=str(row["created_event_hash"]),
            )
        finally:
            conn.close()

    def consume_grant_budget_atomic(
        self,
        grant_id: str,
        token_hmac: str,
        amount: int,
        now_iso: str,
    ) -> bool:
        """Atomically deduct budget via a single conditional SQL UPDATE."""
        if amount <= 0:
            return False
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                cursor = conn.execute(
                    "UPDATE action_grants "
                    "SET budget_used = budget_used + ? "
                    "WHERE grant_id = ? "
                    "  AND token_hmac = ? "
                    "  AND revoked_at IS NULL "
                    "  AND expires_at > ? "
                    "  AND (budget_used + ?) <= budget_limit",
                    (amount, grant_id, token_hmac, now_iso, amount),
                )
                updated = cursor.rowcount == 1
                conn.execute("COMMIT;")
                return updated
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                conn.close()

    def revoke_grant(self, grant_id: str, revoked_at: str) -> bool:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                cursor = conn.execute(
                    "UPDATE action_grants SET revoked_at = ? "
                    "WHERE grant_id = ? AND revoked_at IS NULL",
                    (revoked_at, grant_id),
                )
                updated = cursor.rowcount == 1
                conn.execute("COMMIT;")
                return updated
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                conn.close()

    # ------------------------------------------------------------------
    # Unified Dual Inbox (Human Inbox + Agent/Runner Inbox)
    # ------------------------------------------------------------------

    def create_inbox_item(self, item: InboxItem) -> InboxItem:
        created_at = item.created_at or _utc_now_iso()
        stored = InboxItem(
            item_id=item.item_id,
            goal_id=item.goal_id,
            inbox_type=item.inbox_type,
            kind=item.kind,
            payload=dict(item.payload),
            status=item.status,
            decided_by=item.decided_by,
            created_at=created_at,
            decided_at=item.decided_at,
        )
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                conn.execute(
                    "INSERT INTO inbox_items("
                    "item_id, goal_id, inbox_type, kind, payload_json, "
                    "status, decided_by, created_at, decided_at"
                    ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        stored.item_id,
                        stored.goal_id,
                        stored.inbox_type.value,
                        stored.kind.value,
                        _canonical_json(stored.payload),
                        stored.status,
                        stored.decided_by,
                        stored.created_at,
                        stored.decided_at,
                    ),
                )
                conn.execute("COMMIT;")
                return stored
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                conn.close()

    def list_inbox_items(
        self,
        *,
        goal_id: str | None = None,
        inbox_type: InboxType | None = None,
        status: str | None = None,
    ) -> list[InboxItem]:
        clauses: list[str] = []
        params: list[Any] = []
        if goal_id is not None:
            clauses.append("goal_id = ?")
            params.append(goal_id)
        if inbox_type is not None:
            clauses.append("inbox_type = ?")
            params.append(inbox_type.value)
        if status is not None:
            clauses.append("status = ?")
            params.append(status)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        conn = self._connect()
        try:
            rows = conn.execute(
                f"SELECT * FROM inbox_items {where_sql} ORDER BY created_at ASC",
                params,
            ).fetchall()
            return [
                InboxItem(
                    item_id=str(r["item_id"]),
                    goal_id=str(r["goal_id"]),
                    inbox_type=InboxType(str(r["inbox_type"])),
                    kind=InboxKind(str(r["kind"])),
                    payload=json.loads(str(r["payload_json"])),
                    status=str(r["status"]),
                    decided_by=str(r["decided_by"]) if r["decided_by"] is not None else None,
                    created_at=str(r["created_at"]),
                    decided_at=str(r["decided_at"]) if r["decided_at"] is not None else None,
                )
                for r in rows
            ]
        finally:
            conn.close()

    def decide_inbox_item(
        self,
        item_id: str,
        status: str,
        decided_by: str,
        decided_at: str,
    ) -> bool:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                cursor = conn.execute(
                    "UPDATE inbox_items SET status = ?, decided_by = ?, decided_at = ? "
                    "WHERE item_id = ? AND status = 'OPEN'",
                    (status, decided_by, decided_at, item_id),
                )
                updated = cursor.rowcount == 1
                conn.execute("COMMIT;")
                return updated
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                conn.close()

    # ------------------------------------------------------------------
    # Artifacts metadata
    # ------------------------------------------------------------------

    def save_artifact(self, artifact: Artifact) -> None:
        created_at = artifact.created_at or _utc_now_iso()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                conn.execute(
                    "INSERT INTO artifacts("
                    "artifact_id, goal_id, unit_id, attempt_id, kind, media_type, "
                    "path_or_uri, sha256, metadata_json, created_at"
                    ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        artifact.artifact_id,
                        artifact.goal_id,
                        artifact.unit_id,
                        artifact.attempt_id,
                        artifact.kind,
                        artifact.media_type,
                        artifact.path_or_uri,
                        artifact.sha256,
                        _canonical_json(artifact.metadata),
                        created_at,
                    ),
                )
                conn.execute("COMMIT;")
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                conn.close()

    def list_artifacts(self, goal_id: str) -> list[Artifact]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM artifacts WHERE goal_id = ? ORDER BY created_at ASC",
                (goal_id,),
            ).fetchall()
            return [
                Artifact(
                    artifact_id=str(r["artifact_id"]),
                    goal_id=str(r["goal_id"]),
                    unit_id=str(r["unit_id"]) if r["unit_id"] is not None else None,
                    attempt_id=str(r["attempt_id"]) if r["attempt_id"] is not None else None,
                    kind=str(r["kind"]),
                    media_type=str(r["media_type"]),
                    path_or_uri=str(r["path_or_uri"]),
                    sha256=str(r["sha256"]),
                    metadata=json.loads(str(r["metadata_json"])),
                    created_at=str(r["created_at"]),
                )
                for r in rows
            ]
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # M2: Profiles
    # ------------------------------------------------------------------

    def save_profile(self, profile: Profile) -> None:
        updated_at = profile.updated_at or _utc_now_iso()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                conn.execute(
                    "INSERT INTO profiles("
                    "profile_id, name, version, spec_json, lifecycle_state, updated_at"
                    ") VALUES (?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(profile_id) DO UPDATE SET "
                    "name=excluded.name, version=excluded.version, spec_json=excluded.spec_json, "
                    "lifecycle_state=excluded.lifecycle_state, updated_at=excluded.updated_at",
                    (
                        profile.profile_id,
                        profile.name,
                        profile.version,
                        _canonical_json(profile.spec),
                        profile.lifecycle_state.value,
                        updated_at,
                    ),
                )
                conn.execute("COMMIT;")
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                conn.close()

    def get_profile(self, profile_id: str) -> Profile | None:
        conn = self._connect()
        try:
            r = conn.execute(
                "SELECT * FROM profiles WHERE profile_id = ?", (profile_id,)
            ).fetchone()
            if r is None:
                return None
            return Profile(
                profile_id=str(r["profile_id"]),
                name=str(r["name"]),
                version=int(r["version"]),
                spec=json.loads(str(r["spec_json"])),
                lifecycle_state=SkillLifecycle(str(r["lifecycle_state"])),
                updated_at=str(r["updated_at"]),
            )
        finally:
            conn.close()

    def list_profiles(
        self, *, lifecycle_state: SkillLifecycle | None = None
    ) -> list[Profile]:
        conn = self._connect()
        try:
            if lifecycle_state is not None:
                rows = conn.execute(
                    "SELECT * FROM profiles WHERE lifecycle_state = ? ORDER BY updated_at ASC",
                    (lifecycle_state.value,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM profiles ORDER BY updated_at ASC"
                ).fetchall()
            return [
                Profile(
                    profile_id=str(r["profile_id"]),
                    name=str(r["name"]),
                    version=int(r["version"]),
                    spec=json.loads(str(r["spec_json"])),
                    lifecycle_state=SkillLifecycle(str(r["lifecycle_state"])),
                    updated_at=str(r["updated_at"]),
                )
                for r in rows
            ]
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # M2: Skills
    # ------------------------------------------------------------------

    def save_skill(self, skill: SkillPackage) -> None:
        updated_at = skill.updated_at or _utc_now_iso()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                conn.execute(
                    "INSERT INTO skills("
                    "skill_id, name, source_uri, pinned_version, sha256, "
                    "declared_permissions_json, lifecycle_state, updated_at"
                    ") VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(skill_id) DO UPDATE SET "
                    "name=excluded.name, source_uri=excluded.source_uri, "
                    "pinned_version=excluded.pinned_version, sha256=excluded.sha256, "
                    "declared_permissions_json=excluded.declared_permissions_json, "
                    "lifecycle_state=excluded.lifecycle_state, updated_at=excluded.updated_at",
                    (
                        skill.skill_id,
                        skill.name,
                        skill.source_uri,
                        skill.pinned_version,
                        skill.sha256,
                        _canonical_json(skill.declared_permissions),
                        skill.lifecycle_state.value,
                        updated_at,
                    ),
                )
                conn.execute("COMMIT;")
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                conn.close()

    def get_skill(self, skill_id: str) -> SkillPackage | None:
        conn = self._connect()
        try:
            r = conn.execute("SELECT * FROM skills WHERE skill_id = ?", (skill_id,)).fetchone()
            if r is None:
                return None
            return SkillPackage(
                skill_id=str(r["skill_id"]),
                name=str(r["name"]),
                source_uri=str(r["source_uri"]),
                pinned_version=str(r["pinned_version"]),
                sha256=str(r["sha256"]),
                declared_permissions=json.loads(str(r["declared_permissions_json"])),
                lifecycle_state=SkillLifecycle(str(r["lifecycle_state"])),
                updated_at=str(r["updated_at"]),
            )
        finally:
            conn.close()

    def list_skills(
        self, *, lifecycle_state: SkillLifecycle | None = None
    ) -> list[SkillPackage]:
        conn = self._connect()
        try:
            if lifecycle_state is not None:
                rows = conn.execute(
                    "SELECT * FROM skills WHERE lifecycle_state = ? ORDER BY updated_at ASC",
                    (lifecycle_state.value,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM skills ORDER BY updated_at ASC").fetchall()
            return [
                SkillPackage(
                    skill_id=str(r["skill_id"]),
                    name=str(r["name"]),
                    source_uri=str(r["source_uri"]),
                    pinned_version=str(r["pinned_version"]),
                    sha256=str(r["sha256"]),
                    declared_permissions=json.loads(str(r["declared_permissions_json"])),
                    lifecycle_state=SkillLifecycle(str(r["lifecycle_state"])),
                    updated_at=str(r["updated_at"]),
                )
                for r in rows
            ]
        finally:
            conn.close()

    def update_skill_lifecycle(
        self, skill_id: str, lifecycle_state: SkillLifecycle, updated_at: str
    ) -> bool:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                cursor = conn.execute(
                    "UPDATE skills SET lifecycle_state = ?, updated_at = ? WHERE skill_id = ?",
                    (lifecycle_state.value, updated_at, skill_id),
                )
                updated = cursor.rowcount == 1
                conn.execute("COMMIT;")
                return updated
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                conn.close()

    # ------------------------------------------------------------------
    # M2: PlanRevisions & WorkUnits
    # ------------------------------------------------------------------

    def save_plan_revision(self, revision: PlanRevision) -> None:
        created_at = revision.created_at or _utc_now_iso()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                conn.execute(
                    "INSERT INTO plan_revisions("
                    "revision_id, goal_id, version, graph_json, created_at"
                    ") VALUES (?, ?, ?, ?, ?)",
                    (
                        revision.revision_id,
                        revision.goal_id,
                        revision.version,
                        _canonical_json(revision.graph),
                        created_at,
                    ),
                )
                conn.execute("COMMIT;")
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                conn.close()

    def get_plan_revision(self, revision_id: str) -> PlanRevision | None:
        conn = self._connect()
        try:
            r = conn.execute(
                "SELECT * FROM plan_revisions WHERE revision_id = ?", (revision_id,)
            ).fetchone()
            if r is None:
                return None
            return PlanRevision(
                revision_id=str(r["revision_id"]),
                goal_id=str(r["goal_id"]),
                version=int(r["version"]),
                graph=json.loads(str(r["graph_json"])),
                created_at=str(r["created_at"]),
            )
        finally:
            conn.close()

    def list_plan_revisions(self, goal_id: str) -> list[PlanRevision]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM plan_revisions WHERE goal_id = ? ORDER BY version ASC",
                (goal_id,),
            ).fetchall()
            return [
                PlanRevision(
                    revision_id=str(r["revision_id"]),
                    goal_id=str(r["goal_id"]),
                    version=int(r["version"]),
                    graph=json.loads(str(r["graph_json"])),
                    created_at=str(r["created_at"]),
                )
                for r in rows
            ]
        finally:
            conn.close()

    def save_work_unit(self, unit: WorkUnit) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                existing = conn.execute(
                    "SELECT status FROM work_units WHERE unit_id = ?", (unit.unit_id,)
                ).fetchone()
                if existing is not None and str(existing["status"]) == WorkUnitStatus.COMPLETED.value:
                    raise ValueError(f"Completed WorkUnit {unit.unit_id!r} is immutable")
                conn.execute(
                    "INSERT INTO work_units("
                    "unit_id, revision_id, title, status, profile_snapshot_json, scope_grant_json"
                    ") VALUES (?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(unit_id) DO UPDATE SET "
                    "revision_id=excluded.revision_id, title=excluded.title, "
                    "status=excluded.status, profile_snapshot_json=excluded.profile_snapshot_json, "
                    "scope_grant_json=excluded.scope_grant_json",
                    (
                        unit.unit_id,
                        unit.revision_id,
                        unit.title,
                        unit.status.value,
                        _canonical_json(unit.profile_snapshot),
                        _canonical_json(unit.scope_grant),
                    ),
                )
                conn.execute("COMMIT;")
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                conn.close()

    def get_work_unit(self, unit_id: str) -> WorkUnit | None:
        conn = self._connect()
        try:
            r = conn.execute(
                "SELECT * FROM work_units WHERE unit_id = ?", (unit_id,)
            ).fetchone()
            if r is None:
                return None
            return WorkUnit(
                unit_id=str(r["unit_id"]),
                revision_id=str(r["revision_id"]),
                title=str(r["title"]),
                status=WorkUnitStatus(str(r["status"])),
                profile_snapshot=json.loads(str(r["profile_snapshot_json"])),
                scope_grant=json.loads(str(r["scope_grant_json"])),
            )
        finally:
            conn.close()

    def list_work_units(self, revision_id: str) -> list[WorkUnit]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM work_units WHERE revision_id = ? ORDER BY unit_id ASC",
                (revision_id,),
            ).fetchall()
            return [
                WorkUnit(
                    unit_id=str(r["unit_id"]),
                    revision_id=str(r["revision_id"]),
                    title=str(r["title"]),
                    status=WorkUnitStatus(str(r["status"])),
                    profile_snapshot=json.loads(str(r["profile_snapshot_json"])),
                    scope_grant=json.loads(str(r["scope_grant_json"])),
                )
                for r in rows
            ]
        finally:
            conn.close()

    def update_work_unit_status(self, unit_id: str, status: WorkUnitStatus) -> bool:
        """Update status unless the WorkUnit is already COMPLETED (immutable)."""
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                cursor = conn.execute(
                    "UPDATE work_units SET status = ? "
                    "WHERE unit_id = ? AND status != ?",
                    (status.value, unit_id, WorkUnitStatus.COMPLETED.value),
                )
                updated = cursor.rowcount == 1
                conn.execute("COMMIT;")
                return updated
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                conn.close()

    # ------------------------------------------------------------------
    # M2: Vendor-neutral 3-layer local MemoryEntry
    # ------------------------------------------------------------------

    def save_memory_entry(self, entry: MemoryEntry) -> None:
        updated_at = entry.updated_at or _utc_now_iso()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                conn.execute(
                    "INSERT INTO memory_entries("
                    "entry_id, layer, scope_key, content, source_ref, updated_at"
                    ") VALUES (?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(entry_id) DO UPDATE SET "
                    "layer=excluded.layer, scope_key=excluded.scope_key, "
                    "content=excluded.content, source_ref=excluded.source_ref, "
                    "updated_at=excluded.updated_at",
                    (
                        entry.entry_id,
                        entry.layer.value,
                        entry.scope_key,
                        entry.content,
                        entry.source_ref,
                        updated_at,
                    ),
                )
                conn.execute("COMMIT;")
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                conn.close()

    def get_memory_entry(self, entry_id: str) -> MemoryEntry | None:
        conn = self._connect()
        try:
            r = conn.execute(
                "SELECT * FROM memory_entries WHERE entry_id = ?", (entry_id,)
            ).fetchone()
            if r is None:
                return None
            return MemoryEntry(
                entry_id=str(r["entry_id"]),
                layer=MemoryLayer(str(r["layer"])),
                scope_key=str(r["scope_key"]),
                content=str(r["content"]),
                source_ref=str(r["source_ref"]),
                updated_at=str(r["updated_at"]),
            )
        finally:
            conn.close()

    def list_memory_entries(
        self,
        *,
        layer: MemoryLayer | None = None,
        scope_key: str | None = None,
    ) -> list[MemoryEntry]:
        clauses: list[str] = []
        params: list[Any] = []
        if layer is not None:
            clauses.append("layer = ?")
            params.append(layer.value)
        if scope_key is not None:
            clauses.append("scope_key = ?")
            params.append(scope_key)
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        conn = self._connect()
        try:
            rows = conn.execute(
                f"SELECT * FROM memory_entries {where_sql} ORDER BY updated_at ASC",
                params,
            ).fetchall()
            return [
                MemoryEntry(
                    entry_id=str(r["entry_id"]),
                    layer=MemoryLayer(str(r["layer"])),
                    scope_key=str(r["scope_key"]),
                    content=str(r["content"]),
                    source_ref=str(r["source_ref"]),
                    updated_at=str(r["updated_at"]),
                )
                for r in rows
            ]
        finally:
            conn.close()

    def delete_memory_entry(self, entry_id: str) -> bool:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                cursor = conn.execute(
                    "DELETE FROM memory_entries WHERE entry_id = ?", (entry_id,)
                )
                deleted = cursor.rowcount == 1
                conn.execute("COMMIT;")
                return deleted
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                conn.close()

    # ------------------------------------------------------------------
    # M2: Intent-Before-Dispatch Attempts & crash recovery (NFR-03)
    # ------------------------------------------------------------------

    def record_attempt_intent(self, attempt: Attempt) -> None:
        """Persist Attempt(status='PENDING') in WAL before spawning an external Harness."""
        started_at = attempt.started_at or _utc_now_iso()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                conn.execute(
                    "INSERT INTO attempts("
                    "attempt_id, unit_id, runner_id, harness_id, sandbox_backend, "
                    "sandbox_probe_status, injected_skill_hashes_json, status, exit_code, "
                    "cmdstream_summary_json, started_at, finished_at"
                    ") VALUES (?, ?, ?, ?, ?, ?, ?, 'PENDING', ?, ?, ?, ?)",
                    (
                        attempt.attempt_id,
                        attempt.unit_id,
                        attempt.runner_id,
                        attempt.harness_id,
                        attempt.sandbox_backend,
                        attempt.sandbox_probe_status.value,
                        _canonical_json(list(attempt.injected_skill_hashes)),
                        attempt.exit_code,
                        _canonical_json(attempt.cmdstream_summary),
                        started_at,
                        attempt.finished_at,
                    ),
                )
                conn.execute("COMMIT;")
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                conn.close()

    def complete_attempt(
        self,
        attempt_id: str,
        *,
        status: str,
        exit_code: int | None,
        cmdstream_summary: dict[str, Any],
        finished_at: str,
    ) -> bool:
        """Transition a PENDING attempt to an immutable terminal status."""
        if status not in VALID_TERMINAL_ATTEMPT_STATUSES:
            raise ValueError(f"Invalid terminal attempt status: {status!r}")
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                cursor = conn.execute(
                    "UPDATE attempts "
                    "SET status = ?, exit_code = ?, cmdstream_summary_json = ?, finished_at = ? "
                    "WHERE attempt_id = ? AND status = 'PENDING'",
                    (status, exit_code, _canonical_json(cmdstream_summary), finished_at, attempt_id),
                )
                updated = cursor.rowcount == 1
                conn.execute("COMMIT;")
                return updated
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                conn.close()

    @staticmethod
    def _row_to_attempt(r: sqlite3.Row) -> tuple[Attempt, str]:
        attempt = Attempt(
            attempt_id=str(r["attempt_id"]),
            unit_id=str(r["unit_id"]),
            runner_id=str(r["runner_id"]),
            harness_id=str(r["harness_id"]),
            sandbox_backend=str(r["sandbox_backend"]),
            sandbox_probe_status=SandboxStatus(str(r["sandbox_probe_status"])),
            injected_skill_hashes=tuple(json.loads(str(r["injected_skill_hashes_json"]))),
            exit_code=int(r["exit_code"]) if r["exit_code"] is not None else None,
            cmdstream_summary=json.loads(str(r["cmdstream_summary_json"])),
            started_at=str(r["started_at"]),
            finished_at=str(r["finished_at"]),
        )
        return attempt, str(r["status"])

    def get_attempt(self, attempt_id: str) -> tuple[Attempt, str] | None:
        conn = self._connect()
        try:
            r = conn.execute(
                "SELECT * FROM attempts WHERE attempt_id = ?", (attempt_id,)
            ).fetchone()
            return self._row_to_attempt(r) if r is not None else None
        finally:
            conn.close()

    def list_attempts(self, unit_id: str) -> list[tuple[Attempt, str]]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM attempts WHERE unit_id = ? ORDER BY started_at ASC",
                (unit_id,),
            ).fetchall()
            return [self._row_to_attempt(r) for r in rows]
        finally:
            conn.close()

    def recover_pending_attempts(self, finished_at: str) -> list[str]:
        """Atomically converge unclosed PENDING attempts to UNKNOWN on crash recovery."""
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                rows = conn.execute(
                    "SELECT attempt_id FROM attempts WHERE status = 'PENDING' ORDER BY started_at ASC"
                ).fetchall()
                pending_ids = [str(r["attempt_id"]) for r in rows]
                if pending_ids:
                    conn.execute(
                        "UPDATE attempts SET status = 'UNKNOWN', finished_at = ? "
                        "WHERE status = 'PENDING'",
                        (finished_at,),
                    )
                conn.execute("COMMIT;")
                return pending_ids
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                conn.close()
