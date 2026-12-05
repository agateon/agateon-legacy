"""Local Mock external service security tests for Pre-Action Gate (T004)."""

from __future__ import annotations

import json
import sqlite3
import threading
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

from agateon.control import ActionProposal, PreActionGate
from agateon.domain import InboxType
from agateon.storage import SQLiteLedger, verify_sqlite_ledger_offline


class _MockExternalService:
    """In-process localhost HTTP server simulating a managed external write channel."""

    def __init__(self) -> None:
        self.received: list[dict[str, Any]] = []
        self._lock = threading.Lock()
        outer = self

        class _Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                body = self.rfile.read(length).decode("utf-8") if length else "{}"
                with outer._lock:
                    outer.received.append({"path": self.path, "body": json.loads(body)})
                resp = json.dumps({"status": "accepted"}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(resp)))
                self.end_headers()
                self.wfile.write(resp)

            def log_message(self, format: str, *args: Any) -> None:
                return None

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.base_url = f"http://127.0.0.1:{self._server.server_port}"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self) -> _MockExternalService:
        self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=5)


def _post_mock(proposal: ActionProposal) -> int:
    data = json.dumps(
        {"action": proposal.action, "payload": proposal.payload},
    ).encode("utf-8")
    req = urllib.request.Request(
        proposal.target,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        return int(resp.status)


@pytest.mark.security
def test_pre_action_gate_blocks_unauthorized_forged_expired_revoked_against_mock_service(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "gate_sec.db"
    ledger = SQLiteLedger(db_path)
    gate = PreActionGate(ledger, secret_key=b"super-secret-control-plane-key!!")
    base_time = datetime(2026, 12, 5, 6, 0, 0, tzinfo=UTC)

    with _MockExternalService() as mock_svc:
        endpoint = f"{mock_svc.base_url}/messages"
        grant = gate.issue_grant(
            goal_id="goal-sec",
            scope={"actions": ["send_msg"], "target_prefixes": [mock_svc.base_url]},
            budget_limit=2,
            ttl_seconds=300,
            now=base_time,
        )

        # 1. Pre-authorized call within budget succeeds with zero Human Inbox noise.
        prop = ActionProposal(
            goal_id="goal-sec",
            action="send_msg",
            target=endpoint,
            cost=1,
            payload={"text": "hello"},
        )
        dec, status = gate.execute_guarded(
            prop,
            _post_mock,
            grant_id=grant.grant_id,
            token_hmac=grant.token_hmac,
            now=base_time + timedelta(seconds=5),
        )
        assert dec.allowed is True
        assert status == 200
        assert len(mock_svc.received) == 1
        assert ledger.list_inbox_items(goal_id="goal-sec", inbox_type=InboxType.HUMAN) == []

        # 2. Missing grant -> physically blocked before HTTP call + Human Inbox item.
        dec_no_grant, res_no_grant = gate.execute_guarded(prop, _post_mock, now=base_time)
        assert dec_no_grant.allowed is False
        assert dec_no_grant.reason == "missing_action_grant"
        assert res_no_grant is None
        assert len(mock_svc.received) == 1

        # 3. Forged HMAC token -> physically blocked + Human Inbox item.
        dec_forged, res_forged = gate.execute_guarded(
            prop,
            _post_mock,
            grant_id=grant.grant_id,
            token_hmac="f" * 64,
            now=base_time + timedelta(seconds=10),
        )
        assert dec_forged.allowed is False
        assert dec_forged.reason == "forged_or_tampered_grant_token"
        assert res_forged is None
        assert len(mock_svc.received) == 1

        # 4. Out-of-scope action -> physically blocked + Human Inbox item.
        dec_scope, res_scope = gate.execute_guarded(
            ActionProposal(goal_id="goal-sec", action="wire_transfer", target=endpoint),
            _post_mock,
            grant_id=grant.grant_id,
            token_hmac=grant.token_hmac,
            now=base_time + timedelta(seconds=15),
        )
        assert dec_scope.allowed is False
        assert dec_scope.reason == "action_out_of_grant_scope"
        assert res_scope is None
        assert len(mock_svc.received) == 1

        # 5. Expired grant -> physically blocked + Human Inbox item.
        dec_exp, res_exp = gate.execute_guarded(
            prop,
            _post_mock,
            grant_id=grant.grant_id,
            token_hmac=grant.token_hmac,
            now=base_time + timedelta(seconds=301),
        )
        assert dec_exp.allowed is False
        assert dec_exp.reason == "grant_expired"
        assert res_exp is None
        assert len(mock_svc.received) == 1

        # 6. One-click revoke -> immediate physical block on remaining budget.
        assert gate.revoke_grant(grant.grant_id, now=base_time + timedelta(seconds=20)) is True
        dec_rev, res_rev = gate.execute_guarded(
            prop,
            _post_mock,
            grant_id=grant.grant_id,
            token_hmac=grant.token_hmac,
            now=base_time + timedelta(seconds=21),
        )
        assert dec_rev.allowed is False
        assert dec_rev.reason == "grant_revoked"
        assert res_rev is None
        assert len(mock_svc.received) == 1

        # 7. DB-level budget tampering breaks HMAC verification immediately.
        grant2 = gate.issue_grant(
            goal_id="goal-sec",
            scope={"actions": ["send_msg"], "target_prefixes": [mock_svc.base_url]},
            budget_limit=1,
            ttl_seconds=300,
            now=base_time,
        )
        conn = sqlite3.connect(str(db_path))
        try:
            conn.execute(
                "UPDATE action_grants SET budget_limit = 999 WHERE grant_id = ?",
                (grant2.grant_id,),
            )
            conn.commit()
        finally:
            conn.close()
        dec_tamper, res_tamper = gate.execute_guarded(
            prop,
            _post_mock,
            grant_id=grant2.grant_id,
            token_hmac=grant2.token_hmac,
            now=base_time + timedelta(seconds=25),
        )
        assert dec_tamper.allowed is False
        assert dec_tamper.reason == "forged_or_tampered_grant_token"
        assert res_tamper is None
        assert len(mock_svc.received) == 1

    # All 6 blocked attempts were escalated to Human Inbox and ledger chain is intact.
    human_inbox = ledger.list_inbox_items(goal_id="goal-sec", inbox_type=InboxType.HUMAN)
    assert len(human_inbox) == 6
    assert verify_sqlite_ledger_offline(db_path) is True


@pytest.mark.security
def test_pre_action_gate_atomic_budget_prevents_concurrent_over_deduction(tmp_path: Path) -> None:
    db_path = tmp_path / "gate_race.db"
    ledger = SQLiteLedger(db_path)
    gate = PreActionGate(ledger, secret_key=b"atomic-race-test-secret-key-0001")
    now = datetime(2026, 12, 5, 6, 0, 0, tzinfo=UTC)

    budget_limit = 5
    total_attempts = 20

    with _MockExternalService() as mock_svc:
        endpoint = f"{mock_svc.base_url}/charge"
        grant = gate.issue_grant(
            goal_id="goal-race",
            scope={"actions": ["charge"], "target_prefixes": [mock_svc.base_url]},
            budget_limit=budget_limit,
            ttl_seconds=300,
            now=now,
        )
        barrier = threading.Barrier(total_attempts)

        def _worker(idx: int) -> bool:
            barrier.wait()
            decision, status = gate.execute_guarded(
                ActionProposal(
                    goal_id="goal-race",
                    action="charge",
                    target=endpoint,
                    cost=1,
                    payload={"attempt": idx},
                ),
                _post_mock,
                grant_id=grant.grant_id,
                token_hmac=grant.token_hmac,
                now=now + timedelta(seconds=1),
            )
            if decision.allowed:
                assert status == 200
            else:
                assert status is None
            return decision.allowed

        with ThreadPoolExecutor(max_workers=total_attempts) as pool:
            results = list(pool.map(_worker, range(total_attempts)))

        assert sum(results) == budget_limit
        assert len(mock_svc.received) == budget_limit

    stored = ledger.get_grant(grant.grant_id)
    assert stored is not None
    assert stored.budget_used == budget_limit
    human_inbox = ledger.list_inbox_items(goal_id="goal-race", inbox_type=InboxType.HUMAN)
    assert len(human_inbox) == total_attempts - budget_limit
    assert verify_sqlite_ledger_offline(db_path) is True
