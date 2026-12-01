"""Agateon v0.9.0 Candidate Cooldown Manager (429 / Infra Fallback Table)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from agate.core.models import CandidateSpec
from agate.runtime.store import RuntimeStore, utc_now_iso


@dataclass(frozen=True)
class CooldownEntry:
    candidate_id: str
    adapter_name: str
    reason: str
    until_ts: str
    updated_at: str


def _parse_iso_utc(ts_str: str) -> datetime:
    s = ts_str.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    return datetime.fromisoformat(s)


class CooldownManager:
    """SQLite-backed candidate cooldown tracker preventing cascading 429 failures."""

    def __init__(self, store: RuntimeStore) -> None:
        self._store = store

    def record_cooldown(
        self,
        candidate_id: str,
        adapter_name: str,
        reason: str,
        cooldown_seconds: int,
        now_dt: datetime | None = None,
    ) -> CooldownEntry:
        base_dt = now_dt if now_dt is not None else datetime.now(timezone.utc)
        until_dt = base_dt + timedelta(seconds=max(0, int(cooldown_seconds)))
        updated_str = base_dt.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
        until_str = until_dt.strftime("%Y-%m-%dT%H:%M:%S.%fZ")

        with self._store.write_tx() as cur:
            cur.execute(
                """
                INSERT INTO candidate_cooldowns(candidate_id, adapter_name, reason, until_ts, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(candidate_id) DO UPDATE SET
                  adapter_name = excluded.adapter_name,
                  reason = excluded.reason,
                  until_ts = excluded.until_ts,
                  updated_at = excluded.updated_at
                """,
                (candidate_id, adapter_name, reason, until_str, updated_str),
            )
        return CooldownEntry(
            candidate_id=candidate_id,
            adapter_name=adapter_name,
            reason=reason,
            until_ts=until_str,
            updated_at=updated_str,
        )

    def record_adapter_wide_cooldown(
        self,
        candidates: list[CandidateSpec],
        adapter_name: str,
        reason: str,
        cooldown_seconds: int,
        now_dt: datetime | None = None,
    ) -> list[CooldownEntry]:
        """Mark all candidates using a dead harness adapter as cooled down."""
        out: list[CooldownEntry] = []
        for c in candidates:
            if c.adapter_name == adapter_name:
                out.append(
                    self.record_cooldown(
                        candidate_id=c.candidate_id,
                        adapter_name=adapter_name,
                        reason=reason,
                        cooldown_seconds=cooldown_seconds,
                        now_dt=now_dt,
                    )
                )
        return out

    def is_cooled_down(self, candidate_id: str, now_dt: datetime | None = None) -> bool:
        entry = self.get_cooldown(candidate_id)
        if entry is None:
            return False
        ref_dt = now_dt if now_dt is not None else datetime.now(timezone.utc)
        return _parse_iso_utc(entry.until_ts) > ref_dt

    def get_cooldown(self, candidate_id: str) -> CooldownEntry | None:
        cur = self._store._conn.execute(
            "SELECT * FROM candidate_cooldowns WHERE candidate_id = ?",
            (candidate_id,),
        )
        row = cur.fetchone()
        if row is None:
            return None
        return CooldownEntry(
            candidate_id=str(row["candidate_id"]),
            adapter_name=str(row["adapter_name"]),
            reason=str(row["reason"]),
            until_ts=str(row["until_ts"]),
            updated_at=str(row["updated_at"]),
        )

    def select_next_available_candidate(
        self,
        candidates: list[CandidateSpec],
        excluded_candidate_ids: list[str] | None = None,
        now_dt: datetime | None = None,
    ) -> CandidateSpec | None:
        excluded = set(excluded_candidate_ids or [])
        for cand in candidates:
            if cand.candidate_id in excluded:
                continue
            if not self.is_cooled_down(cand.candidate_id, now_dt=now_dt):
                return cand
        return None

    def clear_cooldown(self, candidate_id: str) -> None:
        with self._store.write_tx() as cur:
            cur.execute("DELETE FROM candidate_cooldowns WHERE candidate_id = ?", (candidate_id,))
            _ = utc_now_iso()
