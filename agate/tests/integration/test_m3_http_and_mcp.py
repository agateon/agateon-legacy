"""Integration tests for Agateon v0.9.0 M3 Wave 2: Local HTTP API & MCP Server
sharing a single RuntimeEngine and HumanAttentionQueue."""

from __future__ import annotations

import io
import json
import urllib.request
from pathlib import Path

import pytest
from agate.adapters.mock import MockBehavior, MockHarnessAdapter
from agate.core.models import canonical_json
from agate.interfaces.http_api import LocalRuntimeHttpServer, RuntimeHttpController
from agate.interfaces.mcp_server import AgateMcpServer
from agate.runtime.engine import RuntimeEngine
from agate.runtime.store import RuntimeStore


def _http_json(
    method: str,
    url: str,
    payload: dict[str, object] | None = None,
) -> tuple[int, dict[str, object]]:
    data = canonical_json(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        body = json.loads(resp.read().decode("utf-8"))
        return resp.status, body


@pytest.mark.windows_smoke
def test_local_http_api_and_mcp_server_share_single_runtime_engine(tmp_path: Path) -> None:
    store = RuntimeStore(str(tmp_path / "rt" / "state.db"))
    try:
        mock = MockHarnessAdapter(
            default_behavior=MockBehavior(write_files={"src/out.txt": "hello http & mcp\n"})
        )
        engine = RuntimeEngine(
            store,
            str(tmp_path / "rt"),
            adapters={"mock": mock, "subprocess_cli": mock},
        )
        controller = RuntimeHttpController(engine)
        http_server = LocalRuntimeHttpServer(controller, host="127.0.0.1", port=0)
        mcp_server = AgateMcpServer(controller)

        base_url = http_server.start_in_background()
        try:
            # 1. Health check over real loopback HTTP
            st, health = _http_json("GET", f"{base_url}/api/v1/health")
            assert st == 200
            assert health["ok"] is True

            # 2. Create Task over HTTP POST
            st_c, created = _http_json(
                "POST",
                f"{base_url}/api/v1/tasks",
                {
                    "task_id": "TAG0054",
                    "title": "HTTP + MCP Shared Control Plane",
                    "intent": "Verify HTTP and MCP mutate the exact same RuntimeEngine",
                    "criteria": ["src/out.txt is created"],
                },
            )
            assert st_c == 201
            assert created["status"] == "READY"

            # 3. Plan WorkUnit via MCP `agate_plan_work_unit`
            mcp_init = mcp_server.handle_jsonrpc({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
            assert mcp_init is not None and mcp_init["result"]["serverInfo"]["name"] == "agateon-runtime-mcp"

            mcp_tools = mcp_server.handle_jsonrpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
            assert mcp_tools is not None and len(mcp_tools["result"]["tools"]) >= 8

            mcp_plan = mcp_server.handle_jsonrpc(
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {
                        "name": "agate_plan_work_unit",
                        "arguments": {
                            "wu_id": "wu_surface_1",
                            "task_id": "TAG0054",
                            "objective": "Write src/out.txt",
                            "included_paths": ["src/"],
                            "expected_outputs": ["src/out.txt"],
                        },
                    },
                }
            )
            assert mcp_plan is not None
            assert mcp_plan["result"]["isError"] is False
            assert mcp_plan["result"]["structuredContent"]["status"] == "READY"

            # 4. Dispatch WorkUnit via HTTP POST `/api/v1/work-units/wu_surface_1/dispatch`
            st_d, disp_res = _http_json(
                "POST",
                f"{base_url}/api/v1/work-units/wu_surface_1/dispatch",
                {},
            )
            assert st_d == 200
            assert disp_res["wu_status"] == "SUCCEEDED"
            assert disp_res["verdict"] == "PASS"

            # 5. Inspect full Task snapshot via MCP stdio stream (`serve_stdio`)
            in_buf = io.StringIO(
                canonical_json(
                    {
                        "jsonrpc": "2.0",
                        "id": 4,
                        "method": "tools/call",
                        "params": {
                            "name": "agate_get_task_snapshot",
                            "arguments": {"task_id": "TAG0054"},
                        },
                    }
                )
                + "\n"
            )
            out_buf = io.StringIO()
            mcp_server.serve_stdio(in_stream=in_buf, out_stream=out_buf)
            stdio_resp = json.loads(out_buf.getvalue().strip())
            snap = stdio_resp["result"]["structuredContent"]
            assert snap["status"] == "COMPLETED"
            assert len(snap["work_units"]) == 1
            assert snap["work_units"][0]["status"] == "SUCCEEDED"
            assert len(snap["events"]) >= 7
        finally:
            http_server.shutdown()
    finally:
        store.close()
