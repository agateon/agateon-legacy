"""Agateon v0.9.0 Split-Brain-Safe Atomic Lease Lock with Fencing Token & Background Heartbeat.

Design invariants:
1. Lock path is anchored to the stable git common dir (`git rev-parse --git-common-dir`),
   never to an ephemeral chat/session path.
2. Acquisition uses an OS-level atomic mutex file (`os.O_CREAT | os.O_EXCL`) to prevent
   read-modify-write races between concurrent hourly wakeups.
3. Every acquisition increments a monotonic `fencing_token` stored on disk; callers MUST
   verify `assert_fencing_token(expected_token)` before commit/push so a stale process that
   lost its lease cannot overwrite newer work.
4. Expired leases do NOT blindly assume the old owner is dead: POSIX `os.kill(pid, 0)` probes
   process liveness first; if the old PID is still alive, acquisition refuses with an active-owner
   result instead of causing split-brain.
5. `LeaseHeartbeat` runs a daemon thread that renews `last_heartbeat_at` and `lease_expires_at`
   periodically (default every 30s) independently of step completion.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import subprocess
import sys
import threading
import time
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone


class FencingTokenMismatchError(RuntimeError):
    """Raised when a process attempts to mutate/push after losing its lease fencing token."""


@dataclass
class LeaseRecord:
    status: str  # "running" | "idle"
    owner_id: str
    pid: int
    fencing_token: int
    slice_id: str
    started_at: str
    last_heartbeat_at: str
    lease_expires_at: str
    ttl_seconds: int


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _fmt_iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _parse_iso(ts: str) -> datetime:
    s = ts.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    return datetime.fromisoformat(s)


def resolve_stable_lock_dir(repo_dir: str) -> str:
    """Resolve lock directory anchored to stable git common dir (fallback to repo_dir/.git)."""
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--git-common-dir"],
            cwd=repo_dir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            raw = proc.stdout.strip()
            return raw if os.path.isabs(raw) else os.path.abspath(os.path.join(repo_dir, raw))
    except OSError:
        pass
    return os.path.abspath(os.path.join(repo_dir, ".git"))


def is_pid_alive(pid: int) -> bool:
    """Best-effort cross-platform PID liveness probe."""
    if pid <= 0:
        return False
    if os.name == "nt":
        # On Windows, os.kill(pid, 0) is not reliable for arbitrary PIDs; treat as unknown/alive only if current PID.
        return pid == os.getpid()
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


class AutopilotLeaseLock:
    """Atomic file-backed lease lock with monotonic fencing token and PID liveness guard."""

    def __init__(self, lock_dir: str, name: str = "agateon-autopilot") -> None:
        self.lock_dir = os.path.abspath(lock_dir)
        os.makedirs(self.lock_dir, exist_ok=True)
        self.lock_path = os.path.join(self.lock_dir, f"{name}.lock.json")
        self.mutex_path = os.path.join(self.lock_dir, f"{name}.mutex")
        self.fence_path = os.path.join(self.lock_dir, f"{name}.fence")

    def _acquire_mutex(self, timeout_seconds: float = 5.0) -> int:
        deadline = time.monotonic() + timeout_seconds
        while True:
            try:
                return os.open(self.mutex_path, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)
            except FileExistsError:
                # Reclaim stale mutex older than 30s left by SIGKILL
                try:
                    if time.time() - os.path.getmtime(self.mutex_path) > 30.0:
                        os.unlink(self.mutex_path)
                        continue
                except OSError:
                    pass
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"无法在 {timeout_seconds}s 内获取原子互斥锁: {self.mutex_path}") from None
                time.sleep(0.02)

    def _release_mutex(self, fd: int) -> None:
        with contextlib.suppress(OSError):
            os.close(fd)
        with contextlib.suppress(OSError):
            os.unlink(self.mutex_path)

    def _read_record_unlocked(self) -> LeaseRecord | None:
        if not os.path.isfile(self.lock_path):
            return None
        try:
            with open(self.lock_path, encoding="utf-8") as fh:
                data = json.load(fh)
            return LeaseRecord(
                status=str(data["status"]),
                owner_id=str(data["owner_id"]),
                pid=int(data["pid"]),
                fencing_token=int(data["fencing_token"]),
                slice_id=str(data["slice_id"]),
                started_at=str(data["started_at"]),
                last_heartbeat_at=str(data["last_heartbeat_at"]),
                lease_expires_at=str(data["lease_expires_at"]),
                ttl_seconds=int(data["ttl_seconds"]),
            )
        except (OSError, ValueError, KeyError):
            return None

    def _write_record_atomic_unlocked(self, rec: LeaseRecord) -> None:
        tmp_path = f"{self.lock_path}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp"
        payload = json.dumps(asdict(rec), sort_keys=True, ensure_ascii=True, indent=2) + "\n"
        with open(tmp_path, "w", encoding="utf-8") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, self.lock_path)

    def _next_fencing_token_unlocked(self, existing: LeaseRecord | None) -> int:
        cur = existing.fencing_token if existing is not None else 0
        if os.path.isfile(self.fence_path):
            with contextlib.suppress(OSError, ValueError), open(self.fence_path, encoding="utf-8") as fh:
                cur = max(cur, int(fh.read().strip() or "0"))
        nxt = cur + 1
        tmp_fence = f"{self.fence_path}.{os.getpid()}.tmp"
        with open(tmp_fence, "w", encoding="utf-8") as fh:
            fh.write(f"{nxt}\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_fence, self.fence_path)
        return nxt

    def read_status(self) -> LeaseRecord | None:
        return self._read_record_unlocked()

    def try_acquire(
        self,
        slice_id: str,
        ttl_seconds: int = 3000,
        owner_id: str | None = None,
        pid: int | None = None,
        now_dt: datetime | None = None,
        pid_probe=is_pid_alive,
    ) -> tuple[bool, LeaseRecord, str]:
        """Atomically acquire lease if idle or expired with dead owner PID.

        Returns `(acquired, record, reason)`.
        """
        fd = self._acquire_mutex()
        try:
            ref_now = now_dt if now_dt is not None else _utc_now()
            existing = self._read_record_unlocked()
            if existing is not None and existing.status == "running":
                expires = _parse_iso(existing.lease_expires_at)
                if ref_now < expires:
                    return False, existing, "lease_active"
                # Lease expired: STILL check whether old PID is actually alive before reclaiming!
                if pid_probe(existing.pid):
                    return False, existing, "lease_expired_but_owner_pid_still_alive"

            new_token = self._next_fencing_token_unlocked(existing)
            now_str = _fmt_iso(ref_now)
            exp_str = _fmt_iso(ref_now + timedelta(seconds=max(1, int(ttl_seconds))))
            rec = LeaseRecord(
                status="running",
                owner_id=owner_id or f"run-{uuid.uuid4().hex[:12]}",
                pid=int(pid) if pid is not None else os.getpid(),
                fencing_token=new_token,
                slice_id=slice_id,
                started_at=now_str,
                last_heartbeat_at=now_str,
                lease_expires_at=exp_str,
                ttl_seconds=int(ttl_seconds),
            )
            self._write_record_atomic_unlocked(rec)
            return True, rec, "acquired"
        finally:
            self._release_mutex(fd)

    def renew(
        self,
        owner_id: str,
        fencing_token: int,
        ttl_seconds: int | None = None,
        now_dt: datetime | None = None,
    ) -> LeaseRecord:
        fd = self._acquire_mutex()
        try:
            existing = self._read_record_unlocked()
            if (
                existing is None
                or existing.status != "running"
                or existing.owner_id != owner_id
                or existing.fencing_token != fencing_token
            ):
                raise FencingTokenMismatchError(
                    f"续约失败：当前持有者已变更（expected owner={owner_id}, token={fencing_token}）"
                )
            ref_now = now_dt if now_dt is not None else _utc_now()
            eff_ttl = int(ttl_seconds) if ttl_seconds is not None else existing.ttl_seconds
            updated = LeaseRecord(
                status="running",
                owner_id=existing.owner_id,
                pid=existing.pid,
                fencing_token=existing.fencing_token,
                slice_id=existing.slice_id,
                started_at=existing.started_at,
                last_heartbeat_at=_fmt_iso(ref_now),
                lease_expires_at=_fmt_iso(ref_now + timedelta(seconds=max(1, eff_ttl))),
                ttl_seconds=eff_ttl,
            )
            self._write_record_atomic_unlocked(updated)
            return updated
        finally:
            self._release_mutex(fd)

    def assert_fencing_token(self, owner_id: str, fencing_token: int) -> LeaseRecord:
        """Verify before commit/push that this owner still holds the active fencing token."""
        existing = self._read_record_unlocked()
        if (
            existing is None
            or existing.status != "running"
            or existing.owner_id != owner_id
            or existing.fencing_token != fencing_token
        ):
            raise FencingTokenMismatchError(
                f"Fencing token 校验失败，禁止提交/推送（expected owner={owner_id}, token={fencing_token}; "
                f"actual={existing}）"
            )
        return existing

    def release(self, owner_id: str, fencing_token: int, now_dt: datetime | None = None) -> bool:
        fd = self._acquire_mutex()
        try:
            existing = self._read_record_unlocked()
            if (
                existing is None
                or existing.owner_id != owner_id
                or existing.fencing_token != fencing_token
            ):
                return False
            ref_now = now_dt if now_dt is not None else _utc_now()
            idle = LeaseRecord(
                status="idle",
                owner_id=existing.owner_id,
                pid=existing.pid,
                fencing_token=existing.fencing_token,
                slice_id=existing.slice_id,
                started_at=existing.started_at,
                last_heartbeat_at=_fmt_iso(ref_now),
                lease_expires_at=_fmt_iso(ref_now),
                ttl_seconds=existing.ttl_seconds,
            )
            self._write_record_atomic_unlocked(idle)
            return True
        finally:
            self._release_mutex(fd)


class LeaseHeartbeat:
    """Independent background daemon thread renewing the lease periodically."""

    def __init__(
        self,
        lock: AutopilotLeaseLock,
        owner_id: str,
        fencing_token: int,
        interval_seconds: float = 30.0,
    ) -> None:
        self._lock = lock
        self._owner_id = owner_id
        self._fencing_token = fencing_token
        self._interval = max(0.05, float(interval_seconds))
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.renew_count: int = 0
        self.lost_lease: bool = False

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="agate-lease-heartbeat", daemon=True)
        self._thread.start()

    def _run(self) -> None:
        while not self._stop.wait(self._interval):
            try:
                self._lock.renew(self._owner_id, self._fencing_token)
                self.renew_count += 1
            except FencingTokenMismatchError:
                self.lost_lease = True
                return
            except Exception:
                # Transient filesystem error: retry next beat
                continue

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)


def _cli_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Agateon Autopilot atomic lease lock CLI")
    parser.add_argument("--repo", default=".", help="Git repository path (anchors lock under git-common-dir)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_acq = sub.add_parser("acquire")
    p_acq.add_argument("--slice", required=True)
    p_acq.add_argument("--ttl", type=int, default=3000)
    p_acq.add_argument("--owner", default=None)

    p_ver = sub.add_parser("verify")
    p_ver.add_argument("--owner", required=True)
    p_ver.add_argument("--token", type=int, required=True)

    p_ren = sub.add_parser("renew")
    p_ren.add_argument("--owner", required=True)
    p_ren.add_argument("--token", type=int, required=True)

    p_rel = sub.add_parser("release")
    p_rel.add_argument("--owner", required=True)
    p_rel.add_argument("--token", type=int, required=True)

    sub.add_parser("status")

    args = parser.parse_args(argv)
    lock = AutopilotLeaseLock(resolve_stable_lock_dir(args.repo))

    if args.cmd == "status":
        rec = lock.read_status()
        print(json.dumps(asdict(rec) if rec else {"status": "idle"}, ensure_ascii=True))
        return 0
    if args.cmd == "acquire":
        ok, rec, reason = lock.try_acquire(slice_id=args.slice, ttl_seconds=args.ttl, owner_id=args.owner)
        print(json.dumps({"acquired": ok, "reason": reason, "record": asdict(rec)}, ensure_ascii=True))
        return 0 if ok else 2
    if args.cmd == "verify":
        try:
            rec = lock.assert_fencing_token(args.owner, args.token)
            print(json.dumps({"valid": True, "record": asdict(rec)}, ensure_ascii=True))
            return 0
        except FencingTokenMismatchError as exc:
            sys.stderr.write(f"{exc}\n")
            return 1
    if args.cmd == "renew":
        try:
            rec = lock.renew(args.owner, args.token)
            print(json.dumps({"renewed": True, "record": asdict(rec)}, ensure_ascii=True))
            return 0
        except FencingTokenMismatchError as exc:
            sys.stderr.write(f"{exc}\n")
            return 1
    if args.cmd == "release":
        released = lock.release(args.owner, args.token)
        print(json.dumps({"released": released}, ensure_ascii=True))
        return 0 if released else 1
    return 1


if __name__ == "__main__":
    raise SystemExit(_cli_main())
