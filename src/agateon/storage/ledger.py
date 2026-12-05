"""SQLite WAL ledger, artifacts, unified dual inbox, and atomic ActionGrant store.

Implements `StoragePort` and `GateStoragePort` from `agateon.plugins.protocols`:
- WAL journal mode + idempotent schema migrations (NFR-01 / NFR-03)
- Append-only SHA-256 hash-chain audit `events` with offline verification
- `artifacts` metadata store anchored by SHA-256
- Unified dual inbox (`inbox_items`: Human Inbox + Agent/Runner Inbox)
- Single-statement atomic SQL budget deduction for `action_grants`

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
    InboxItem,
    InboxKind,
    InboxType,
    LedgerEvent,
)

GENESIS_HASH = "0" * 64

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


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def _canonical_json(data: dict[str, Any]) -> str:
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
    """SQLite WAL storage implementing StoragePort and GateStoragePort."""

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
