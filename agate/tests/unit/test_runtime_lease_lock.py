"""Unit tests for AutopilotLeaseLock: atomic acquisition, PID liveness guard, fencing tokens, and background heartbeat."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

import pytest
from agate.runtime.lease_lock import (
    AutopilotLeaseLock,
    FencingTokenMismatchError,
    LeaseHeartbeat,
)


@pytest.mark.windows_smoke
def test_lease_lock_atomic_acquire_pid_guard_fencing_and_reclaim(tmp_path):
    """Verify:
    1) Active lease blocks a second concurrent owner.
    2) Expired lease with ALIVE owner PID still blocks takeover (prevents split-brain).
    3) Expired lease with DEAD owner PID allows reclaim with incremented fencing_token.
    4) Old owner fails assert_fencing_token() and cannot commit/push after losing lease.
    """
    lock = AutopilotLeaseLock(str(tmp_path / "git-common"))
    t0 = datetime(2026, 12, 2, 10, 0, 0, tzinfo=timezone.utc)

    # 1. Owner A acquires lease (token=1)
    ok1, rec1, reason1 = lock.try_acquire(
        slice_id="M1-W3",
        ttl_seconds=3000,
        owner_id="owner-A",
        pid=12345,
        now_dt=t0,
        pid_probe=lambda _p: True,
    )
    assert ok1 is True and reason1 == "acquired"
    assert rec1.fencing_token == 1

    # 2. Owner B attempts acquire while lease is active -> rejected
    ok2, rec2, reason2 = lock.try_acquire(
        slice_id="M1-W3",
        ttl_seconds=3000,
        owner_id="owner-B",
        pid=23456,
        now_dt=t0 + timedelta(minutes=20),
        pid_probe=lambda _p: True,
    )
    assert ok2 is False and reason2 == "lease_active"
    assert rec2.owner_id == "owner-A"

    # 3. Lease expired (t0 + 60m), BUT Owner A PID is STILL ALIVE -> rejected (no split-brain!)
    ok3, rec3, reason3 = lock.try_acquire(
        slice_id="M1-W3",
        ttl_seconds=3000,
        owner_id="owner-B",
        pid=23456,
        now_dt=t0 + timedelta(minutes=60),
        pid_probe=lambda p: p == 12345,
    )
    assert ok3 is False and reason3 == "lease_expired_but_owner_pid_still_alive"
    assert rec3.fencing_token == 1

    # 4. Lease expired AND Owner A PID is DEAD -> Owner B reclaims with token=2
    ok4, rec4, reason4 = lock.try_acquire(
        slice_id="M1-W3",
        ttl_seconds=3000,
        owner_id="owner-B",
        pid=23456,
        now_dt=t0 + timedelta(minutes=60),
        pid_probe=lambda _p: False,
    )
    assert ok4 is True and reason4 == "acquired"
    assert rec4.owner_id == "owner-B"
    assert rec4.fencing_token == 2

    # 5. Stale Owner A fails fencing token verification before commit/push
    with pytest.raises(FencingTokenMismatchError):
        lock.assert_fencing_token("owner-A", 1)

    # Active Owner B passes verification and releases cleanly
    assert lock.assert_fencing_token("owner-B", 2).fencing_token == 2
    assert lock.release("owner-A", 1) is False
    assert lock.release("owner-B", 2) is True
    final_rec = lock.read_status()
    assert final_rec is not None and final_rec.status == "idle"


def test_lease_background_heartbeat_renews_independently(tmp_path):
    """Verify background heartbeat thread renews last_heartbeat_at periodically without step completion."""
    lock = AutopilotLeaseLock(str(tmp_path / "git-common"))
    ok, rec, _ = lock.try_acquire(slice_id="M1-W3", ttl_seconds=60, owner_id="owner-hb")
    assert ok is True
    initial_hb = rec.last_heartbeat_at

    hb = LeaseHeartbeat(lock, owner_id=rec.owner_id, fencing_token=rec.fencing_token, interval_seconds=0.06)
    hb.start()
    try:
        time.sleep(0.22)
    finally:
        hb.stop()

    assert hb.renew_count >= 2
    assert hb.lost_lease is False
    after = lock.read_status()
    assert after is not None and after.last_heartbeat_at > initial_hb
    assert lock.release(rec.owner_id, rec.fencing_token) is True
