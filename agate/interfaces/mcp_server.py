"""Agateon v0.9.0 M3 Model Context Protocol (MCP) JSON-RPC Server (TAG0054 Wave 2).

Exposes the v0.9.0 Control-Plane (`RuntimeEngine` + `HumanAttentionQueue` via
`RuntimeHttpController`) over standard MCP JSON-RPC 2.0 (`initialize`, `tools/list`,
`tools/call`):
  - `agate_create_task`
  - `agate_plan_work_unit`
  - `agate_dispatch_work_unit`
  - `agate_verify_work_unit`
  - `agate_resume_work_unit`
  - `agate_list_tasks`
  - `agate_schedule_task`
  - `agate_get_task_snapshot`
  - `agate_list_attention_items`
  - `agate_resolve_attention_item`
"""

from __future__ import annotations

import json
import sys
from typing import Any, TextIO
from urllib.parse import quote

from agate.core.models import canonical_json
from agate.interfaces.http_api import RuntimeHttpController

MCP_TOOLS_CATALOG: list[dict[str, Any]] = [
    {
        "name": "agate_create_task",
        "description": "Create an Agateon Task with structured Intent, Outcome criteria, and optional Claims.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string"},
                "title": {"type": "string"},
                "intent": {"type": "string"},
                "profile_id": {"type": "string"},
                "criteria": {"type": "array", "items": {"type": "string"}},
                "claims": {"type": "array", "items": {"type": "string"}},
                "constraints": {"type": "array", "items": {"type": "string"}},
                "non_goals": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["task_id", "title", "intent"],
        },
    },
    {
        "name": "agate_plan_work_unit",
        "description": "Plan a bounded verifiable WorkUnit with ScopeSpec and VerifySpec.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "wu_id": {"type": "string"},
                "task_id": {"type": "string"},
                "objective": {"type": "string"},
                "included_paths": {"type": "array", "items": {"type": "string"}},
                "excluded_paths": {"type": "array", "items": {"type": "string"}},
                "expected_outputs": {"type": "array", "items": {"type": "string"}},
                "verify_commands": {"type": "array", "items": {"type": "string"}},
                "depends_on": {"type": "array", "items": {"type": "string"}},
                "tier": {"type": "string"},
                "role": {"type": "string"},
            },
            "required": ["wu_id", "task_id", "objective"],
        },
    },
    {
        "name": "agate_dispatch_work_unit",
        "description": "Dispatch and verify a planned WorkUnit through the configured ExecutionAdapter.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "wu_id": {"type": "string"},
                "profile_id": {"type": "string"},
                "idempotency_key": {"type": "string"},
            },
            "required": ["wu_id"],
        },
    },
    {
        "name": "agate_verify_work_unit",
        "description": "Re-run independent deterministic and semantic verification for a WorkUnit.",
        "inputSchema": {
            "type": "object",
            "properties": {"wu_id": {"type": "string"}},
            "required": ["wu_id"],
        },
    },
    {
        "name": "agate_resume_work_unit",
        "description": "Reconcile and resume an interrupted or UNKNOWN WorkUnit without duplicate side effects.",
        "inputSchema": {
            "type": "object",
            "properties": {"wu_id": {"type": "string"}},
            "required": ["wu_id"],
        },
    },
    {
        "name": "agate_get_task_snapshot",
        "description": "Retrieve full Task timeline, WorkUnits, Dispatches, Assurances, and Attention items.",
        "inputSchema": {
            "type": "object",
            "properties": {"task_id": {"type": "string"}},
            "required": ["task_id"],
        },
    },
    {
        "name": "agate_list_attention_items",
        "description": "List pending Human Attention Queue items for a Task.",
        "inputSchema": {
            "type": "object",
            "properties": {"task_id": {"type": "string"}},
            "required": ["task_id"],
        },
    },
    {
        "name": "agate_list_tasks",
        "description": "List Tasks in the local SQLite runtime store (optionally filtered by status).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "status": {"type": "string"},
                "limit": {"type": "integer"},
            },
        },
    },
    {
        "name": "agate_schedule_task",
        "description": "Run multi-WorkUnit dependency-gated & scope-disjoint wave scheduling until settled.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string"},
                "profile_id": {"type": "string"},
            },
            "required": ["task_id"],
        },
    },
    {
        "name": "agate_resolve_attention_item",
        "description": "Resolve a blocked WorkUnit in the Human Attention Queue (APPROVE / REJECT / RETRY).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "wu_id": {"type": "string"},
                "decision": {"type": "string", "enum": ["APPROVE", "REJECT", "RETRY"]},
                "operator_note": {"type": "string"},
            },
            "required": ["wu_id", "decision"],
        },
    },
]


class AgateMcpServer:
    """JSON-RPC 2.0 MCP Server sharing `RuntimeHttpController` / `RuntimeEngine`."""

    def __init__(self, controller: RuntimeHttpController) -> None:
        self.controller = controller

    def handle_jsonrpc(self, request: dict[str, Any]) -> dict[str, Any] | None:
        """Process a single JSON-RPC 2.0 request dict and return response dict (or None for notifications)."""
        req_id = request.get("id")
        method = str(request.get("method") or "")
        params = request.get("params") or {}

        if "id" not in request or method.startswith("notifications/"):
            return None

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "serverInfo": {"name": "agateon-runtime-mcp", "version": "0.9.0"},
                    "capabilities": {"tools": {}},
                },
            }

        if method == "tools/list":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"tools": MCP_TOOLS_CATALOG},
            }

        if method == "tools/call":
            tool_name = str(params.get("name") or "")
            args = params.get("arguments") or {}
            status_code, payload = self._call_tool(tool_name, args)
            is_error = status_code >= 400 or not payload.get("ok", True)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": canonical_json(payload)}],
                    "structuredContent": payload,
                    "isError": is_error,
                },
            }

        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    def _call_tool(self, tool_name: str, args: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        if tool_name == "agate_create_task":
            return self.controller.handle_request("POST", "/api/v1/tasks", args)
        if tool_name == "agate_plan_work_unit":
            return self.controller.handle_request("POST", "/api/v1/work-units", args)
        if tool_name == "agate_dispatch_work_unit":
            wu_id = str(args.get("wu_id") or "")
            return self.controller.handle_request("POST", f"/api/v1/work-units/{quote(wu_id, safe='')}/dispatch", args)
        if tool_name == "agate_verify_work_unit":
            wu_id = str(args.get("wu_id") or "")
            return self.controller.handle_request("POST", f"/api/v1/work-units/{quote(wu_id, safe='')}/verify", {})
        if tool_name == "agate_resume_work_unit":
            wu_id = str(args.get("wu_id") or "")
            return self.controller.handle_request("POST", f"/api/v1/work-units/{quote(wu_id, safe='')}/resume", {})
        if tool_name == "agate_get_task_snapshot":
            task_id = str(args.get("task_id") or "")
            return self.controller.handle_request("GET", f"/api/v1/tasks/{quote(task_id, safe='')}")
        if tool_name == "agate_list_attention_items":
            task_id = str(args.get("task_id") or "")
            return self.controller.handle_request("GET", f"/api/v1/tasks/{quote(task_id, safe='')}/attention")
        if tool_name == "agate_list_tasks":
            qs_parts: list[str] = []
            if args.get("status"):
                qs_parts.append(f"status={quote(str(args['status']), safe='')}")
            if args.get("limit") is not None:
                try:
                    qs_parts.append(f"limit={int(args['limit'])}")
                except (TypeError, ValueError):
                    return 400, {"ok": False, "error": f"无效的 limit 参数: {args['limit']!r}"}
            suffix = ("?" + "&".join(qs_parts)) if qs_parts else ""
            return self.controller.handle_request("GET", f"/api/v1/tasks{suffix}")
        if tool_name == "agate_schedule_task":
            task_id = str(args.get("task_id") or "")
            return self.controller.handle_request("POST", f"/api/v1/tasks/{quote(task_id, safe='')}/schedule", args)
        if tool_name == "agate_resolve_attention_item":
            wu_id = str(args.get("wu_id") or "")
            return self.controller.handle_request("POST", f"/api/v1/attention/{quote(wu_id, safe='')}/resolve", args)
        return 404, {"ok": False, "error": f"Unknown MCP tool: {tool_name}"}

    def serve_stdio(
        self,
        in_stream: TextIO | None = None,
        out_stream: TextIO | None = None,
    ) -> None:
        """Run line-delimited JSON-RPC over stdio."""
        reader = in_stream or sys.stdin
        writer = out_stream or sys.stdout
        for raw_line in reader:
            line = raw_line.strip()
            if not line:
                continue
            try:
                req = json.loads(line)
            except Exception as exc:
                err_resp = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": f"Parse error: {exc}"},
                }
                writer.write(canonical_json(err_resp) + "\n")
                writer.flush()
                continue
            resp = self.handle_jsonrpc(req)
            if resp is not None:
                writer.write(canonical_json(resp) + "\n")
                writer.flush()
