"""Agateon v0.9.0 SQLite WAL Transactional Store (Single-Writer State + Event Authority)."""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Callable, Iterator

from agate.core.models import (
    AssuranceRecord,
    Dispatch,
    DispatchContract,
    Event,
    EvidenceItem,
    IntentSpec,
    OutcomeSpec,
    ScopeSpec,
    Task,
    VerifySpec,
    WorkUnit,
    canonical_json,
    lf_normalized_sha256,
)
from agate.core.states import (
    validate_assurance_verdict,
    validate_dispatch_transition,
    validate_failure_class,
    validate_task_transition,
    validate_unknown_reason,
    validate_work_unit_transition,
)

SCHEMA_VERSION = 1

DDL_SCRIPT = """
CREATE TABLE IF NOT EXISTS schema_meta (
  version     INTEGER PRIMARY KEY,
  applied_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tasks (
  task_id         TEXT PRIMARY KEY,
  title           TEXT NOT NULL,
  intent_json     TEXT NOT NULL,
  outcome_json    TEXT NOT NULL,
  profile_id      TEXT NOT NULL,
  profile_version TEXT NOT NULL,
  profile_sha256  TEXT NOT NULL,
  status          TEXT NOT NULL CHECK (status IN (
    'DRAFT','READY','ACTIVE','WAITING','BLOCKED','COMPLETED','FAILED','CANCELLED','ARCHIVED'
  )),
  created_at      TEXT NOT NULL,
  updated_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS work_units (
  wu_id                 TEXT PRIMARY KEY,
  task_id               TEXT NOT NULL REFERENCES tasks(task_id),
  objective             TEXT NOT NULL,
  profile_bindings_json TEXT NOT NULL DEFAULT '[]',
  scope_json            TEXT NOT NULL,
  expected_outputs_json TEXT NOT NULL,
  verify_spec_json      TEXT NOT NULL,
  recovery_policy_json  TEXT NOT NULL,
  status                TEXT NOT NULL CHECK (status IN (
    'PENDING','READY','DISPATCHED','RUNNING','VERIFYING','BLOCKED','SUCCEEDED','FAILED','CANCELLED'
  )),
  created_at            TEXT NOT NULL,
  updated_at            TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS dispatches (
  dispatch_id             TEXT PRIMARY KEY,
  wu_id                   TEXT NOT NULL REFERENCES work_units(wu_id),
  idempotency_key         TEXT NOT NULL UNIQUE,
  attempt_no              INTEGER NOT NULL,
  adapter_name            TEXT NOT NULL,
  candidate_id            TEXT NOT NULL,
  contract_schema_version TEXT NOT NULL,
  profile_id              TEXT NOT NULL,
  profile_version         TEXT NOT NULL,
  profile_content_sha256  TEXT NOT NULL,
  policy_version          TEXT NOT NULL,
  contract_json           TEXT NOT NULL,
  context_view_path       TEXT NOT NULL,
  context_view_sha256     TEXT NOT NULL,
  worktree_path           TEXT,
  base_commit_sha         TEXT,
  external_ref            TEXT,
  status                  TEXT NOT NULL CHECK (status IN (
    'CREATED','SUBMITTED','RUNNING','SUCCEEDED','FAILED','CANCELLED','TIMED_OUT','UNKNOWN'
  )),
  failure_class           TEXT CHECK (failure_class IS NULL OR failure_class IN (
    'launch_fail','infra_error','rate_limited_candidate','harness_unavailable',
    'quota_exhausted','timeout','no_parseable_output','execution_error','scope_violation'
  )),
  unknown_reason          TEXT CHECK (unknown_reason IS NULL OR unknown_reason IN (
    'process_status_unverifiable','process_unresponsive','callback_lost_artifacts_present',
    'side_effect_unverifiable','verifier_crashed'
  )),
  artifacts_json          TEXT NOT NULL DEFAULT '[]',
  changeset_json          TEXT NOT NULL DEFAULT '{}',
  started_at              TEXT NOT NULL,
  finished_at             TEXT
);

CREATE TABLE IF NOT EXISTS assurance_records (
  assurance_id        TEXT PRIMARY KEY,
  wu_id               TEXT NOT NULL REFERENCES work_units(wu_id),
  dispatch_id         TEXT NOT NULL REFERENCES dispatches(dispatch_id),
  verdict             TEXT NOT NULL CHECK (verdict IN (
    'PASS','FAIL','UNKNOWN','NEEDS_HUMAN_DECISION'
  )),
  unknown_reason      TEXT,
  evidence_json       TEXT NOT NULL,
  verifier_meta_json  TEXT NOT NULL,
  created_at          TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS candidate_cooldowns (
  candidate_id   TEXT PRIMARY KEY,
  adapter_name   TEXT NOT NULL,
  reason         TEXT NOT NULL,
  until_ts       TEXT NOT NULL,
  updated_at     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS events (
  seq          INTEGER PRIMARY KEY AUTOINCREMENT,
  task_id      TEXT NOT NULL,
  entity_type  TEXT NOT NULL,
  entity_id    TEXT NOT NULL,
  event_type   TEXT NOT NULL,
  payload_json TEXT NOT NULL,
  ts           TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_events_task_seq ON events(task_id, seq);
CREATE INDEX IF NOT EXISTS idx_dispatches_wu ON dispatches(wu_id, attempt_no);
"""


class DuplicateIdempotencyKeyError(ValueError):
    """Raised when attempting to create a new Dispatch with an existing idempotency_key."""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


class RuntimeStore:
    """Single-Writer SQLite (WAL) store guaranteeing state + event atomic transactions."""

    def __init__(self, db_path: str) -> None:
        self.db_path = os.path.abspath(db_path)
        parent = os.path.dirname(self.db_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        self._conn = sqlite3.connect(self.db_path, timeout=10.0, isolation_level=None, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode = WAL")
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.execute("PRAGMA busy_timeout = 5000")
        self._init_schema()

    def close(self) -> None:
        self._conn.close()

    def _init_schema(self) -> None:
        with self.write_tx() as cur:
            for stmt in [s.strip() for s in DDL_SCRIPT.split(";") if s.strip()]:
                cur.execute(stmt)
            cur.execute("SELECT version FROM schema_meta WHERE version = ?", (SCHEMA_VERSION,))
            if cur.fetchone() is None:
                cur.execute(
                    "INSERT INTO schema_meta(version, applied_at) VALUES (?, ?)",
                    (SCHEMA_VERSION, utc_now_iso()),
                )

    @contextmanager
    def write_tx(self) -> Iterator[sqlite3.Cursor]:
        """Execute an atomic BEGIN IMMEDIATE write transaction."""
        cur = self._conn.cursor()
        cur.execute("BEGIN IMMEDIATE")
        try:
            yield cur
            cur.execute("COMMIT")
        except Exception:
            cur.execute("ROLLBACK")
            raise
        finally:
            cur.close()

    def _next_monotonic_ts(self, cur: sqlite3.Cursor, task_id: str) -> str:
        now_ts = utc_now_iso()
        cur.execute("SELECT ts FROM events WHERE task_id = ? ORDER BY seq DESC LIMIT 1", (task_id,))
        row = cur.fetchone()
        if row and str(row["ts"]) > now_ts:
            return str(row["ts"])
        return now_ts

    def _append_event_in_tx(
        self,
        cur: sqlite3.Cursor,
        task_id: str,
        entity_type: str,
        entity_id: str,
        event_type: str,
        payload: dict[str, Any],
    ) -> str:
        ts = self._next_monotonic_ts(cur, task_id)
        cur.execute(
            """
            INSERT INTO events(task_id, entity_type, entity_id, event_type, payload_json, ts)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (task_id, entity_type, entity_id, event_type, canonical_json(payload), ts),
        )
        return ts

    # ---- Task operations ----

    def create_task(
        self,
        task: Task,
        after_mutation_hook: Callable[[], None] | None = None,
    ) -> Task:
        with self.write_tx() as cur:
            ts = self._next_monotonic_ts(cur, task.task_id)
            created_at = task.created_at or ts
            updated_at = ts
            cur.execute(
                """
                INSERT INTO tasks(
                  task_id, title, intent_json, outcome_json,
                  profile_id, profile_version, profile_sha256,
                  status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task.task_id,
                    task.title,
                    canonical_json(task.intent.to_dict()),
                    canonical_json(task.outcome.to_dict()),
                    task.profile_id,
                    task.profile_version,
                    task.profile_sha256,
                    task.status,
                    created_at,
                    updated_at,
                ),
            )
            self._append_event_in_tx(
                cur,
                task_id=task.task_id,
                entity_type="task",
                entity_id=task.task_id,
                event_type="task_created",
                payload={
                    "title": task.title,
                    "profile_id": task.profile_id,
                    "profile_version": task.profile_version,
                    "profile_sha256": task.profile_sha256,
                    "status": task.status,
                },
            )
            if after_mutation_hook is not None:
                after_mutation_hook()
        task.created_at = created_at
        task.updated_at = updated_at
        return task

    def transition_task(
        self,
        task_id: str,
        to_state: str,
        reason: str = "",
        after_mutation_hook: Callable[[], None] | None = None,
    ) -> Task:
        with self.write_tx() as cur:
            cur.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,))
            row = cur.fetchone()
            if row is None:
                raise KeyError(f"Task 不存在: {task_id}")
            from_state = str(row["status"])
            validate_task_transition(from_state, to_state)
            ts = self._append_event_in_tx(
                cur,
                task_id=task_id,
                entity_type="task",
                entity_id=task_id,
                event_type="state_transition",
                payload={"from": from_state, "to": to_state, "reason": reason},
            )
            cur.execute(
                "UPDATE tasks SET status = ?, updated_at = ? WHERE task_id = ?",
                (to_state, ts, task_id),
            )
            if after_mutation_hook is not None:
                after_mutation_hook()
        loaded = self.get_task(task_id)
        assert loaded is not None
        return loaded

    def get_task(self, task_id: str) -> Task | None:
        cur = self._conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,))
        row = cur.fetchone()
        if row is None:
            return None
        return Task(
            task_id=str(row["task_id"]),
            title=str(row["title"]),
            intent=IntentSpec.from_dict(json.loads(row["intent_json"])),
            outcome=OutcomeSpec.from_dict(json.loads(row["outcome_json"])),
            profile_id=str(row["profile_id"]),
            profile_version=str(row["profile_version"]),
            profile_sha256=str(row["profile_sha256"]),
            status=str(row["status"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )

    def list_tasks(self, status: str | None = None, limit: int = 100) -> list[Task]:
        """List Tasks ordered by created_at DESC (optionally filtered by status)."""
        if status is not None:
            cur = self._conn.execute(
                "SELECT task_id FROM tasks WHERE status = ? ORDER BY created_at DESC LIMIT ?",
                (status, int(limit)),
            )
        else:
            cur = self._conn.execute(
                "SELECT task_id FROM tasks ORDER BY created_at DESC LIMIT ?",
                (int(limit),),
            )
        out: list[Task] = []
        for r in cur.fetchall():
            t = self.get_task(str(r["task_id"]))
            if t is not None:
                out.append(t)
        return out

    # ---- WorkUnit operations ----

    def create_work_unit(self, wu: WorkUnit) -> WorkUnit:
        with self.write_tx() as cur:
            ts = self._next_monotonic_ts(cur, wu.task_id)
            created_at = wu.created_at or ts
            bindings = wu.profile_bindings if wu.profile_bindings else []
            cur.execute(
                """
                INSERT INTO work_units(
                  wu_id, task_id, objective, profile_bindings_json,
                  scope_json, expected_outputs_json, verify_spec_json,
                  recovery_policy_json, status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    wu.wu_id,
                    wu.task_id,
                    wu.objective,
                    canonical_json(bindings),
                    canonical_json(wu.scope.to_dict()),
                    canonical_json(wu.expected_outputs),
                    canonical_json(wu.verify_spec.to_dict()),
                    canonical_json(wu.recovery_policy),
                    wu.status,
                    created_at,
                    ts,
                ),
            )
            self._append_event_in_tx(
                cur,
                task_id=wu.task_id,
                entity_type="work_unit",
                entity_id=wu.wu_id,
                event_type="work_unit_created",
                payload={
                    "objective": wu.objective,
                    "profile_bindings": bindings,
                    "status": wu.status,
                },
            )
        wu.created_at = created_at
        wu.updated_at = ts
        return wu

    def transition_work_unit(
        self,
        wu_id: str,
        to_state: str,
        reason: str = "",
        after_mutation_hook: Callable[[], None] | None = None,
    ) -> WorkUnit:
        with self.write_tx() as cur:
            cur.execute("SELECT * FROM work_units WHERE wu_id = ?", (wu_id,))
            row = cur.fetchone()
            if row is None:
                raise KeyError(f"WorkUnit 不存在: {wu_id}")
            from_state = str(row["status"])
            task_id = str(row["task_id"])
            validate_work_unit_transition(from_state, to_state)
            ts = self._append_event_in_tx(
                cur,
                task_id=task_id,
                entity_type="work_unit",
                entity_id=wu_id,
                event_type="state_transition",
                payload={"from": from_state, "to": to_state, "reason": reason},
            )
            cur.execute(
                "UPDATE work_units SET status = ?, updated_at = ? WHERE wu_id = ?",
                (to_state, ts, wu_id),
            )
            if after_mutation_hook is not None:
                after_mutation_hook()
        loaded = self.get_work_unit(wu_id)
        assert loaded is not None
        return loaded

    def get_work_unit(self, wu_id: str) -> WorkUnit | None:
        cur = self._conn.execute("SELECT * FROM work_units WHERE wu_id = ?", (wu_id,))
        row = cur.fetchone()
        if row is None:
            return None
        return WorkUnit(
            wu_id=str(row["wu_id"]),
            task_id=str(row["task_id"]),
            objective=str(row["objective"]),
            profile_bindings=list(json.loads(row["profile_bindings_json"])),
            scope=ScopeSpec.from_dict(json.loads(row["scope_json"])),
            expected_outputs=list(json.loads(row["expected_outputs_json"])),
            verify_spec=VerifySpec.from_dict(json.loads(row["verify_spec_json"])),
            recovery_policy=dict(json.loads(row["recovery_policy_json"])),
            status=str(row["status"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )

    def list_work_units(self, task_id: str) -> list[WorkUnit]:
        cur = self._conn.execute(
            "SELECT wu_id FROM work_units WHERE task_id = ? ORDER BY created_at ASC",
            (task_id,),
        )
        rows = cur.fetchall()
        out: list[WorkUnit] = []
        for r in rows:
            wu = self.get_work_unit(str(r["wu_id"]))
            if wu is not None:
                out.append(wu)
        return out

    # ---- Dispatch operations (Intent-before-launch & Contract freezing) ----

    def create_dispatch_intent(
        self,
        dispatch: Dispatch,
        route_reason: str = "initial_dispatch",
        after_mutation_hook: Callable[[], None] | None = None,
    ) -> Dispatch:
        """Persist Dispatch(status='CREATED') and frozen contract BEFORE calling external adapter."""
        if dispatch.status != "CREATED":
            raise ValueError("create_dispatch_intent 只能持久化 status='CREATED' 的派发意图")

        with self.write_tx() as cur:
            cur.execute("SELECT task_id FROM work_units WHERE wu_id = ?", (dispatch.wu_id,))
            wu_row = cur.fetchone()
            if wu_row is None:
                raise KeyError(f"WorkUnit 不存在: {dispatch.wu_id}")
            task_id = str(wu_row["task_id"])

            cur.execute(
                "SELECT dispatch_id FROM dispatches WHERE idempotency_key = ?",
                (dispatch.idempotency_key,),
            )
            existing = cur.fetchone()
            if existing is not None:
                raise DuplicateIdempotencyKeyError(
                    f"idempotency_key 已存在: {dispatch.idempotency_key} (dispatch_id={existing['dispatch_id']})"
                )

            ts = self._next_monotonic_ts(cur, task_id)
            started_at = dispatch.started_at or ts
            contract_json_str = dispatch.contract.to_canonical_json()
            cur.execute(
                """
                INSERT INTO dispatches(
                  dispatch_id, wu_id, idempotency_key, attempt_no,
                  adapter_name, candidate_id,
                  contract_schema_version, profile_id, profile_version,
                  profile_content_sha256, policy_version,
                  contract_json, context_view_path, context_view_sha256,
                  worktree_path, base_commit_sha, external_ref,
                  status, failure_class, unknown_reason,
                  artifacts_json, changeset_json, started_at, finished_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    dispatch.dispatch_id,
                    dispatch.wu_id,
                    dispatch.idempotency_key,
                    dispatch.attempt_no,
                    dispatch.adapter_name,
                    dispatch.candidate_id,
                    dispatch.contract_schema_version,
                    dispatch.profile_id,
                    dispatch.profile_version,
                    dispatch.profile_content_sha256,
                    dispatch.policy_version,
                    contract_json_str,
                    dispatch.context_view_path,
                    dispatch.context_view_sha256,
                    dispatch.worktree_path,
                    dispatch.base_commit_sha,
                    dispatch.external_ref,
                    dispatch.status,
                    dispatch.failure_class,
                    dispatch.unknown_reason,
                    canonical_json(dispatch.artifacts),
                    canonical_json(dispatch.changeset),
                    started_at,
                    dispatch.finished_at,
                ),
            )
            self._append_event_in_tx(
                cur,
                task_id=task_id,
                entity_type="dispatch",
                entity_id=dispatch.dispatch_id,
                event_type="dispatch_route",
                payload={
                    "wu_id": dispatch.wu_id,
                    "attempt_no": dispatch.attempt_no,
                    "adapter_name": dispatch.adapter_name,
                    "candidate_id": dispatch.candidate_id,
                    "reason": route_reason,
                    "contract_sha256": dispatch.contract.contract_sha256(),
                    "profile_content_sha256": dispatch.profile_content_sha256,
                },
            )
            if after_mutation_hook is not None:
                after_mutation_hook()
        dispatch.started_at = started_at
        return dispatch

    def update_dispatch_state(
        self,
        dispatch_id: str,
        to_state: str,
        external_ref: str | None = None,
        failure_class: str | None = None,
        unknown_reason: str | None = None,
        artifacts: list[str] | None = None,
        changeset: dict[str, Any] | None = None,
        finished: bool = False,
        after_mutation_hook: Callable[[], None] | None = None,
    ) -> Dispatch:
        validate_failure_class(failure_class)
        validate_unknown_reason(unknown_reason)

        with self.write_tx() as cur:
            cur.execute(
                """
                SELECT d.*, w.task_id
                FROM dispatches d
                JOIN work_units w ON d.wu_id = w.wu_id
                WHERE d.dispatch_id = ?
                """,
                (dispatch_id,),
            )
            row = cur.fetchone()
            if row is None:
                raise KeyError(f"Dispatch 不存在: {dispatch_id}")

            from_state = str(row["status"])
            task_id = str(row["task_id"])
            validate_dispatch_transition(from_state, to_state)

            new_ext_ref = external_ref if external_ref is not None else row["external_ref"]
            new_fail = failure_class if failure_class is not None else row["failure_class"]
            new_unknown = unknown_reason if unknown_reason is not None else row["unknown_reason"]
            if to_state != "UNKNOWN" and unknown_reason is None:
                new_unknown = None
            new_artifacts = (
                canonical_json(artifacts) if artifacts is not None else str(row["artifacts_json"])
            )
            new_changeset = (
                canonical_json(changeset) if changeset is not None else str(row["changeset_json"])
            )

            ts = self._append_event_in_tx(
                cur,
                task_id=task_id,
                entity_type="dispatch",
                entity_id=dispatch_id,
                event_type="state_transition",
                payload={
                    "from": from_state,
                    "to": to_state,
                    "external_ref": new_ext_ref,
                    "failure_class": new_fail,
                    "unknown_reason": new_unknown,
                },
            )
            finished_at = ts if finished or to_state in ("SUCCEEDED", "FAILED", "CANCELLED", "TIMED_OUT") else row["finished_at"]

            cur.execute(
                """
                UPDATE dispatches
                SET status = ?, external_ref = ?, failure_class = ?, unknown_reason = ?,
                    artifacts_json = ?, changeset_json = ?, finished_at = ?
                WHERE dispatch_id = ?
                """,
                (
                    to_state,
                    new_ext_ref,
                    new_fail,
                    new_unknown,
                    new_artifacts,
                    new_changeset,
                    finished_at,
                    dispatch_id,
                ),
            )
            if after_mutation_hook is not None:
                after_mutation_hook()

        loaded = self.get_dispatch(dispatch_id)
        assert loaded is not None
        return loaded

    def get_dispatch(self, dispatch_id: str) -> Dispatch | None:
        cur = self._conn.execute("SELECT * FROM dispatches WHERE dispatch_id = ?", (dispatch_id,))
        row = cur.fetchone()
        if row is None:
            return None
        return self._row_to_dispatch(row)

    def get_dispatch_by_idempotency_key(self, idempotency_key: str) -> Dispatch | None:
        cur = self._conn.execute(
            "SELECT * FROM dispatches WHERE idempotency_key = ?",
            (idempotency_key,),
        )
        row = cur.fetchone()
        if row is None:
            return None
        return self._row_to_dispatch(row)

    def list_dispatches_for_work_unit(self, wu_id: str) -> list[Dispatch]:
        cur = self._conn.execute(
            "SELECT * FROM dispatches WHERE wu_id = ? ORDER BY attempt_no ASC",
            (wu_id,),
        )
        return [self._row_to_dispatch(r) for r in cur.fetchall()]

    def verify_historical_dispatch_contract(self, dispatch_id: str) -> dict[str, Any]:
        """Reconstruct and cryptographically verify historical Dispatch Contract & Context View (BDD-11)."""
        disp = self.get_dispatch(dispatch_id)
        if disp is None:
            raise KeyError(f"Dispatch 不存在: {dispatch_id}")

        context_view_exists = os.path.isfile(disp.context_view_path)
        actual_view_sha256 = ""
        view_hash_match = False
        if context_view_exists:
            with open(disp.context_view_path, encoding="utf-8") as fh:
                actual_view_sha256 = lf_normalized_sha256(fh.read())
            view_hash_match = actual_view_sha256 == disp.context_view_sha256

        contract_dict = disp.contract.to_dict()
        profile_meta_match = (
            contract_dict["profile_id"] == disp.profile_id
            and contract_dict["profile_version"] == disp.profile_version
            and contract_dict["profile_content_sha256"] == disp.profile_content_sha256
            and contract_dict["context_view_sha256"] == disp.context_view_sha256
        )
        return {
            "dispatch_id": disp.dispatch_id,
            "work_unit_id": disp.wu_id,
            "contract_schema_version": disp.contract_schema_version,
            "profile_id": disp.profile_id,
            "profile_version": disp.profile_version,
            "profile_content_sha256": disp.profile_content_sha256,
            "policy_version": disp.policy_version,
            "context_view_path": disp.context_view_path,
            "expected_context_view_sha256": disp.context_view_sha256,
            "actual_context_view_sha256": actual_view_sha256,
            "context_view_intact": view_hash_match,
            "contract_metadata_intact": profile_meta_match,
            "contract": contract_dict,
        }

    def _row_to_dispatch(self, row: sqlite3.Row) -> Dispatch:
        contract_data = json.loads(row["contract_json"])
        return Dispatch(
            dispatch_id=str(row["dispatch_id"]),
            wu_id=str(row["wu_id"]),
            idempotency_key=str(row["idempotency_key"]),
            attempt_no=int(row["attempt_no"]),
            adapter_name=str(row["adapter_name"]),
            candidate_id=str(row["candidate_id"]),
            contract_schema_version=str(row["contract_schema_version"]),
            profile_id=str(row["profile_id"]),
            profile_version=str(row["profile_version"]),
            profile_content_sha256=str(row["profile_content_sha256"]),
            policy_version=str(row["policy_version"]),
            contract=DispatchContract.from_dict(contract_data),
            context_view_path=str(row["context_view_path"]),
            context_view_sha256=str(row["context_view_sha256"]),
            worktree_path=str(row["worktree_path"]) if row["worktree_path"] is not None else None,
            base_commit_sha=str(row["base_commit_sha"]) if row["base_commit_sha"] is not None else None,
            external_ref=str(row["external_ref"]) if row["external_ref"] is not None else None,
            status=str(row["status"]),
            failure_class=str(row["failure_class"]) if row["failure_class"] is not None else None,
            unknown_reason=str(row["unknown_reason"]) if row["unknown_reason"] is not None else None,
            artifacts=list(json.loads(row["artifacts_json"])),
            changeset=dict(json.loads(row["changeset_json"])),
            started_at=str(row["started_at"]),
            finished_at=str(row["finished_at"]) if row["finished_at"] is not None else None,
        )

    # ---- AssuranceRecord operations ----

    def record_assurance(
        self,
        record: AssuranceRecord,
        after_mutation_hook: Callable[[], None] | None = None,
    ) -> AssuranceRecord:
        validate_assurance_verdict(record.verdict)
        validate_unknown_reason(record.unknown_reason)

        with self.write_tx() as cur:
            cur.execute("SELECT task_id FROM work_units WHERE wu_id = ?", (record.wu_id,))
            wu_row = cur.fetchone()
            if wu_row is None:
                raise KeyError(f"WorkUnit 不存在: {record.wu_id}")
            task_id = str(wu_row["task_id"])

            ts = self._append_event_in_tx(
                cur,
                task_id=task_id,
                entity_type="assurance",
                entity_id=record.assurance_id,
                event_type="assurance_recorded",
                payload={
                    "wu_id": record.wu_id,
                    "dispatch_id": record.dispatch_id,
                    "verdict": record.verdict,
                    "unknown_reason": record.unknown_reason,
                    "evidence_count": len(record.evidence),
                },
            )
            created_at = record.created_at or ts
            cur.execute(
                """
                INSERT INTO assurance_records(
                  assurance_id, wu_id, dispatch_id, verdict,
                  unknown_reason, evidence_json, verifier_meta_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.assurance_id,
                    record.wu_id,
                    record.dispatch_id,
                    record.verdict,
                    record.unknown_reason,
                    canonical_json([e.to_dict() for e in record.evidence]),
                    canonical_json(record.verifier_meta),
                    created_at,
                ),
            )
            if after_mutation_hook is not None:
                after_mutation_hook()
        record.created_at = created_at
        return record

    def list_assurance_records(self, wu_id: str) -> list[AssuranceRecord]:
        cur = self._conn.execute(
            "SELECT * FROM assurance_records WHERE wu_id = ? ORDER BY created_at ASC",
            (wu_id,),
        )
        out: list[AssuranceRecord] = []
        for row in cur.fetchall():
            raw_ev = json.loads(row["evidence_json"])
            out.append(
                AssuranceRecord(
                    assurance_id=str(row["assurance_id"]),
                    wu_id=str(row["wu_id"]),
                    dispatch_id=str(row["dispatch_id"]),
                    verdict=str(row["verdict"]),
                    unknown_reason=str(row["unknown_reason"]) if row["unknown_reason"] is not None else None,
                    evidence=[EvidenceItem.from_dict(x) for x in raw_ev],
                    verifier_meta=dict(json.loads(row["verifier_meta_json"])),
                    created_at=str(row["created_at"]),
                )
            )
        return out

    # ---- Events queries ----

    def append_event(
        self,
        task_id: str,
        entity_type: str,
        entity_id: str,
        event_type: str,
        payload: dict[str, Any],
    ) -> str:
        """Append a single operational event in an atomic write transaction."""
        with self.write_tx() as cur:
            return self._append_event_in_tx(
                cur,
                task_id=task_id,
                entity_type=entity_type,
                entity_id=entity_id,
                event_type=event_type,
                payload=payload,
            )

    def list_events(self, task_id: str) -> list[Event]:
        cur = self._conn.execute(
            "SELECT * FROM events WHERE task_id = ? ORDER BY seq ASC",
            (task_id,),
        )
        return [
            Event(
                seq=int(r["seq"]),
                task_id=str(r["task_id"]),
                entity_type=str(r["entity_type"]),
                entity_id=str(r["entity_id"]),
                event_type=str(r["event_type"]),
                payload=dict(json.loads(r["payload_json"])),
                ts=str(r["ts"]),
            )
            for r in cur.fetchall()
        ]
