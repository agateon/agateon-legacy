"""Agateon v0.9.0 M3 Local Control-Plane HTTP API (TAG0054 Wave 2).

Zero-dependency stdlib (`http.server` + `urllib.parse`) JSON HTTP API sharing a single
`RuntimeEngine` and `HumanAttentionQueue` instance:
  - `GET  /api/v1/health` -> health & schema version
  - `GET  /api/v1/tasks` -> list Tasks (optional `status`, `limit`)
  - `POST /api/v1/tasks` -> create Task
  - `POST /api/v1/tasks/<task_id>/schedule` -> run multi-WorkUnit dependency & scope-disjoint scheduler
  - `GET  /api/v1/tasks/<task_id>` -> full Task snapshot (WorkUnits, Dispatches, Assurances, Events)
  - `POST /api/v1/work-units` -> plan WorkUnit
  - `POST /api/v1/work-units/<wu_id>/dispatch` -> execute WorkUnit
  - `POST /api/v1/work-units/<wu_id>/verify` -> re-run independent verification
  - `POST /api/v1/work-units/<wu_id>/resume` -> reconcile & resume interrupted/UNKNOWN WorkUnit
  - `GET  /api/v1/tasks/<task_id>/attention` -> list pending Human Attention Queue items
  - `POST /api/v1/attention/<wu_id>/resolve` -> resolve attention item (`APPROVE`/`REJECT`/`RETRY`)
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from agate.core.claims import Claim
from agate.core.models import (
    IntentSpec,
    OutcomeCriterion,
    OutcomeSpec,
    ScopeSpec,
    VerifySpec,
    canonical_json,
)
from agate.interfaces.web_ui import render_task_dashboard_html
from agate.profiles.composer import resolve_and_compose_profiles
from agate.runtime.attention import HumanAttentionQueue
from agate.runtime.engine import RuntimeEngine
from agate.runtime.scheduler import WorkUnitScheduler
from agate.runtime.tier_router import DispatchTierRouter, load_tier_routing_config


class RuntimeHttpController:
    """Pure routing controller usable both directly in-memory and via BaseHTTPRequestHandler."""

    def __init__(
        self,
        engine: RuntimeEngine,
        attention_queue: HumanAttentionQueue | None = None,
    ) -> None:
        self.engine = engine
        self.store = engine.store
        self.attention = attention_queue or HumanAttentionQueue(engine)
        self._lock = threading.RLock()

    def handle_request(
        self,
        method: str,
        path: str,
        body: dict[str, Any] | None = None,
    ) -> tuple[int, dict[str, Any]]:
        """Dispatch an HTTP request and return `(status_code, json_payload)`."""
        with self._lock:
            return self._handle_request_unlocked(method, path, body)

    def _handle_request_unlocked(
        self,
        method: str,
        path: str,
        body: dict[str, Any] | None = None,
    ) -> tuple[int, dict[str, Any]]:
        parsed = urlparse(path)
        clean_path = parsed.path.rstrip("/") or "/"
        parts = [unquote(p) for p in clean_path.split("/") if p]
        payload = body or {}

        try:
            if method == "GET" and parts == ["api", "v1", "health"]:
                return 200, {"ok": True, "service": "agateon-runtime-api", "version": "0.9.0"}

            if method == "GET" and (
                parts == []
                or parts == ["ui"]
                or (len(parts) == 3 and parts[:2] == ["ui", "tasks"])
            ):
                qs = parse_qs(parsed.query)
                tid = (
                    parts[2]
                    if len(parts) == 3
                    else (qs.get("task_id", [""])[0] or self._first_task_id())
                )
                if not tid:
                    return 200, {
                        "ok": True,
                        "_content_type": "text/html; charset=utf-8",
                        "_html": "<!DOCTYPE html><html><body><h1>Agateon v0.9.0 Control Plane</h1><p>No active tasks.</p></body></html>",
                    }
                snap = self.get_task_snapshot(tid)
                all_tasks = [
                    {"task_id": t.task_id, "title": t.title, "status": t.status}
                    for t in self.store.list_tasks(limit=50)
                ]
                return 200, {
                    "ok": True,
                    "_content_type": "text/html; charset=utf-8",
                    "_html": render_task_dashboard_html(snap, all_tasks=all_tasks),
                }

            if method == "GET" and parts == ["api", "v1", "tasks"]:
                qs = parse_qs(parsed.query)
                status_filter = qs.get("status", [""])[0].strip() or None
                raw_limit = qs.get("limit", ["100"])[0]
                limit = int(raw_limit) if raw_limit.isdigit() else 100
                return 200, self._list_tasks(status=status_filter, limit=limit)

            if method == "POST" and parts == ["api", "v1", "tasks"]:
                return 201, self._create_task(payload)

            if method == "GET" and len(parts) == 4 and parts[:3] == ["api", "v1", "tasks"]:
                return 200, self.get_task_snapshot(parts[3])

            if (
                method == "POST"
                and len(parts) == 5
                and parts[:3] == ["api", "v1", "tasks"]
                and parts[4] == "schedule"
            ):
                return 200, self._schedule_task(parts[3], payload)

            if (
                method == "GET"
                and len(parts) == 5
                and parts[:3] == ["api", "v1", "tasks"]
                and parts[4] == "attention"
            ):
                task_id = parts[3]
                items = [it.to_dict() for it in self.attention.list_pending_items(task_id)]
                return 200, {"ok": True, "task_id": task_id, "items": items}

            if method == "POST" and parts == ["api", "v1", "work-units"]:
                return 201, self._plan_work_unit(payload)

            if (
                method == "POST"
                and len(parts) == 5
                and parts[:3] == ["api", "v1", "work-units"]
            ):
                wu_id, action = parts[3], parts[4]
                if action == "dispatch":
                    return 200, self._dispatch_work_unit(wu_id, payload)
                if action == "verify":
                    return 200, self._verify_work_unit(wu_id)
                if action == "resume":
                    return 200, self._resume_work_unit(wu_id)

            if (
                method == "POST"
                and len(parts) == 5
                and parts[:3] == ["api", "v1", "attention"]
                and parts[4] == "resolve"
            ):
                return 200, self._resolve_attention(parts[3], payload)

            return 404, {"ok": False, "error": f"未知路由: {method} {clean_path}"}
        except KeyError as exc:
            return 404, {"ok": False, "error": str(exc)}
        except ValueError as exc:
            return 400, {"ok": False, "error": str(exc)}
        except Exception as exc:
            return 500, {"ok": False, "error": str(exc)}

    def _create_task(self, data: dict[str, Any]) -> dict[str, Any]:
        task_id = str(data.get("task_id") or "").strip()
        title = str(data.get("title") or "").strip()
        raw_intent = str(data.get("intent") or "").strip()
        if not task_id or not title or not raw_intent:
            raise ValueError("create_task 必须提供非空 task_id, title, intent")

        prof_ref = str(data.get("profile_id") or "software-task")
        prof = resolve_and_compose_profiles([p.strip() for p in prof_ref.split("+") if p.strip()] or ["software-task"])
        intent = IntentSpec(
            raw_input=raw_intent,
            constraints=[str(x) for x in data.get("constraints", [])],
            non_goals=[str(x) for x in data.get("non_goals", [])],
        )
        raw_criteria = data.get("criteria") or ["default_criterion"]
        criteria = [
            OutcomeCriterion(criterion_id=f"c{idx + 1}", description=str(c))
            for idx, c in enumerate(raw_criteria)
        ]
        raw_claims = data.get("claims") or []
        claims = [
            Claim.from_dict(cl) if isinstance(cl, dict) else Claim(f"cl{i + 1}", str(cl))
            for i, cl in enumerate(raw_claims)
        ]
        outcome = OutcomeSpec(
            criteria=criteria,
            non_goals=[str(x) for x in data.get("non_goals", [])],
            claims=claims,
        )
        task = self.engine.create_task(task_id, title, intent, outcome, prof)
        return {
            "ok": True,
            "task_id": task.task_id,
            "status": task.status,
            "profile_id": task.profile_id,
            "profile_sha256": task.profile_sha256,
        }

    def get_task_snapshot(self, task_id: str) -> dict[str, Any]:
        task = self.store.get_task(task_id)
        if task is None:
            raise KeyError(f"Task 不存在: {task_id}")
        wus = self.store.list_work_units(task_id)
        wu_snapshots: list[dict[str, Any]] = []
        for w in wus:
            disps = self.store.list_dispatches_for_work_unit(w.wu_id)
            assures = self.store.list_assurance_records(w.wu_id)
            wu_snapshots.append(
                {
                    "wu_id": w.wu_id,
                    "objective": w.objective,
                    "status": w.status,
                    "profile_bindings": w.profile_bindings,
                    "scope": w.scope.to_dict(),
                    "expected_outputs": w.expected_outputs,
                    "recovery_policy": w.recovery_policy,
                    "dispatches": [
                        {
                            "dispatch_id": d.dispatch_id,
                            "attempt_no": d.attempt_no,
                            "candidate_id": d.candidate_id,
                            "adapter_name": d.adapter_name,
                            "status": d.status,
                            "failure_class": d.failure_class,
                            "unknown_reason": d.unknown_reason,
                            "artifacts": d.artifacts,
                        }
                        for d in disps
                    ],
                    "assurances": [
                        {
                            "assurance_id": a.assurance_id,
                            "dispatch_id": a.dispatch_id,
                            "verdict": a.verdict,
                            "unknown_reason": a.unknown_reason,
                            "evidence": [ev.to_dict() for ev in a.evidence],
                        }
                        for a in assures
                    ],
                }
            )
        events = [
            {
                "seq": ev.seq,
                "entity_type": ev.entity_type,
                "entity_id": ev.entity_id,
                "event_type": ev.event_type,
                "payload": ev.payload,
                "ts": ev.ts,
            }
            for ev in self.store.list_events(task_id)
        ]
        attention_items = [it.to_dict() for it in self.attention.list_pending_items(task_id)]
        return {
            "ok": True,
            "task_id": task.task_id,
            "title": task.title,
            "status": task.status,
            "profile_id": task.profile_id,
            "profile_version": task.profile_version,
            "intent": task.intent.to_dict(),
            "outcome": task.outcome.to_dict(),
            "work_units": wu_snapshots,
            "attention_items": attention_items,
            "events": events,
        }

    def _plan_work_unit(self, data: dict[str, Any]) -> dict[str, Any]:
        wu_id = str(data.get("wu_id") or "").strip()
        task_id = str(data.get("task_id") or "").strip()
        objective = str(data.get("objective") or "").strip()
        if not wu_id or not task_id or not objective:
            raise ValueError("plan_work_unit 必须提供非空 wu_id, task_id, objective")
        task = self.store.get_task(task_id)
        if task is None:
            raise KeyError(f"Task 不存在: {task_id}")
        scope = ScopeSpec(
            included_paths=[str(x) for x in data.get("included_paths", [])],
            excluded_paths=[str(x) for x in data.get("excluded_paths", [])],
        )
        verify_spec = VerifySpec(
            commands=[str(x) for x in data.get("verify_commands", [])],
            timeout_seconds=int(data.get("timeout_seconds", 120)),
        )
        wu = self.engine.plan_work_unit(
            wu_id=wu_id,
            task_id=task_id,
            objective=objective,
            scope=scope,
            expected_outputs=[str(x) for x in data.get("expected_outputs", [])],
            verify_spec=verify_spec,
            profile_id=str(data.get("profile_id") or task.profile_id),
            depends_on=[str(x) for x in data.get("depends_on", [])] if data.get("depends_on") else None,
            tier=str(data["tier"]) if data.get("tier") else None,
            role=str(data["role"]) if data.get("role") else None,
        )
        return {"ok": True, "wu_id": wu.wu_id, "task_id": wu.task_id, "status": wu.status}

    def _dispatch_work_unit(self, wu_id: str, data: dict[str, Any]) -> dict[str, Any]:
        wu = self.store.get_work_unit(wu_id)
        if wu is None:
            raise KeyError(f"WorkUnit 不存在: {wu_id}")
        task = self.store.get_task(wu.task_id)
        if task is None:
            raise KeyError(f"Task 不存在: {wu.task_id}")
        prof_ref = str(data.get("profile_id") or (wu.profile_bindings[0] if wu.profile_bindings else task.profile_id))
        prof = resolve_and_compose_profiles([p.strip() for p in prof_ref.split("+") if p.strip()] or ["software-task"])
        disp, rec = self.engine.execute_work_unit(
            wu_id,
            prof,
            custom_idempotency_key=str(data["idempotency_key"]) if data.get("idempotency_key") else None,
        )
        wu_after = self.store.get_work_unit(wu_id)
        return {
            "ok": True,
            "wu_id": wu_id,
            "wu_status": wu_after.status if wu_after else None,
            "dispatch_id": disp.dispatch_id,
            "dispatch_status": disp.status,
            "verdict": rec.verdict if rec else None,
        }

    def _verify_work_unit(self, wu_id: str) -> dict[str, Any]:
        rec = self.engine.verify_work_unit(wu_id)
        wu_after = self.store.get_work_unit(wu_id)
        return {
            "ok": True,
            "wu_id": wu_id,
            "wu_status": wu_after.status if wu_after else None,
            "assurance_id": rec.assurance_id,
            "verdict": rec.verdict,
        }

    def _resume_work_unit(self, wu_id: str) -> dict[str, Any]:
        disp, rec, action = self.engine.reconcile_and_resume(wu_id)
        wu_after = self.store.get_work_unit(wu_id)
        return {
            "ok": True,
            "wu_id": wu_id,
            "wu_status": wu_after.status if wu_after else None,
            "dispatch_id": disp.dispatch_id,
            "recovery_action": action,
            "verdict": rec.verdict if rec else None,
        }

    def _list_tasks(self, status: str | None = None, limit: int = 100) -> dict[str, Any]:
        tasks = self.store.list_tasks(status=status, limit=limit)
        return {
            "ok": True,
            "count": len(tasks),
            "tasks": [
                {
                    "task_id": t.task_id,
                    "title": t.title,
                    "status": t.status,
                    "profile_id": t.profile_id,
                    "profile_version": t.profile_version,
                    "created_at": t.created_at,
                    "updated_at": t.updated_at,
                }
                for t in tasks
            ],
        }

    def _schedule_task(self, task_id: str, data: dict[str, Any]) -> dict[str, Any]:
        task = self.store.get_task(task_id)
        if task is None:
            raise KeyError(f"Task 不存在: {task_id}")
        prof_ref = str(data.get("profile_id") or task.profile_id or "software-task")
        prof = resolve_and_compose_profiles([p.strip() for p in prof_ref.split("+") if p.strip()] or ["software-task"])
        tiers_file = Path(__file__).resolve().parents[1] / "rules" / "dispatch-tiers.yaml"
        tier_cfg = load_tier_routing_config(rules_tiers_path=str(tiers_file)) if tiers_file.is_file() else None
        scheduler = WorkUnitScheduler(self.engine, DispatchTierRouter(tier_cfg))
        summaries = scheduler.run_task_until_settled(task_id, prof)
        task_after = self.store.get_task(task_id)
        waves = [
            {
                "batch_no": s.batch_no,
                "scheduled_wu_ids": s.scheduled_wu_ids,
                "results": {
                    wid: {
                        "dispatch_id": disp.dispatch_id,
                        "dispatch_status": disp.status,
                        "verdict": rec.verdict if rec else None,
                    }
                    for wid, (disp, rec) in s.results.items()
                },
            }
            for s in summaries
        ]
        return {
            "ok": True,
            "task_id": task_id,
            "task_status": task_after.status if task_after else task.status,
            "waves": waves,
        }

    def _first_task_id(self) -> str:
        tasks = self.store.list_tasks(limit=1)
        return tasks[0].task_id if tasks else ""

    def _resolve_attention(self, wu_id: str, data: dict[str, Any]) -> dict[str, Any]:
        decision = str(data.get("decision") or "").strip().upper()
        note = str(data.get("operator_note") or "")
        new_state = self.attention.resolve_item(wu_id, decision, operator_note=note)
        return {"ok": True, "wu_id": wu_id, "decision": decision, "new_status": new_state}


class LocalRuntimeHttpServer:
    """Thread-backed local `127.0.0.1` HTTP server exposing `RuntimeHttpController`."""

    def __init__(
        self,
        controller: RuntimeHttpController,
        host: str = "127.0.0.1",
        port: int = 0,
    ) -> None:
        self.controller = controller
        ctrl = controller

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                return

            def _dispatch(self, method: str) -> None:
                length = int(self.headers.get("Content-Length", "0") or "0")
                raw_body = self.rfile.read(length) if length > 0 else b""
                body: dict[str, Any] = {}
                if raw_body:
                    try:
                        parsed_body = json.loads(raw_body.decode("utf-8", errors="replace"))
                        if isinstance(parsed_body, dict):
                            body = parsed_body
                    except Exception:
                        pass
                status, resp = ctrl.handle_request(method, self.path, body)
                if isinstance(resp, dict) and "_html" in resp:
                    ctype = str(resp.get("_content_type") or "text/html; charset=utf-8")
                    body_bytes = str(resp["_html"]).encode("utf-8")
                else:
                    ctype = "application/json; charset=utf-8"
                    body_bytes = canonical_json(resp).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body_bytes)))
                self.end_headers()
                self.wfile.write(body_bytes)

            def do_GET(self) -> None:
                self._dispatch("GET")

            def do_POST(self) -> None:
                self._dispatch("POST")

        self._server = HTTPServer((host, port), _Handler)
        self._thread: threading.Thread | None = None

    @property
    def base_url(self) -> str:
        host, port = self._server.server_address[:2]
        return f"http://{host}:{port}"

    def start_in_background(self) -> str:
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self.base_url

    def shutdown(self) -> None:
        self._server.shutdown()
        self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=3.0)
