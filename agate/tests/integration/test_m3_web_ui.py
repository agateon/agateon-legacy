"""Integration tests for Agateon v0.9.0 M3 Wave 3: Standalone Local Control-Plane Web UI."""

from __future__ import annotations

import json
import urllib.request
from pathlib import Path

import pytest
from agate.adapters.mock import MockBehavior, MockHarnessAdapter
from agate.assurance.semantic_reviewer import IndependentSemanticReviewer
from agate.core.models import canonical_json
from agate.interfaces.http_api import LocalRuntimeHttpServer, RuntimeHttpController
from agate.runtime.engine import RuntimeEngine
from agate.runtime.store import RuntimeStore


def _http_get_text(url: str) -> tuple[int, str, str]:
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=10) as resp:
        ctype = str(resp.headers.get("Content-Type", ""))
        return resp.status, ctype, resp.read().decode("utf-8")


def _http_post_json(url: str, payload: dict[str, object]) -> tuple[int, dict[str, object]]:
    req = urllib.request.Request(
        url,
        data=canonical_json(payload).encode("utf-8"),
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


@pytest.mark.windows_smoke
def test_standalone_local_web_ui_renders_timeline_evidence_and_intervention_inbox(tmp_path: Path) -> None:
    store = RuntimeStore(str(tmp_path / "rt" / "state.db"))
    try:
        # Worker produces CONTESTED claim so it lands in Intervention Inbox
        claims_manifest = {
            "CL-UI-1": {"status": "CONTESTED", "evidence_refs": ["ui_report.md"]},
        }
        mock = MockHarnessAdapter(
            default_behavior=MockBehavior(
                write_files={
                    "ui_report.md": "# UI Test\n",
                    ".agate-claims.json": json.dumps(claims_manifest),
                }
            )
        )
        reviewer = IndependentSemanticReviewer(reviewer_candidate_id="deep-ui-judge")
        engine = RuntimeEngine(
            store,
            str(tmp_path / "rt"),
            adapters={"mock": mock, "subprocess_cli": mock},
            semantic_reviewer=reviewer,
        )
        controller = RuntimeHttpController(engine)
        server = LocalRuntimeHttpServer(controller, host="127.0.0.1", port=0)
        base_url = server.start_in_background()

        try:
            # 1. Empty state page before any Task exists
            st0, ctype0, html0 = _http_get_text(f"{base_url}/ui")
            assert st0 == 200
            assert "text/html" in ctype0
            assert "No active tasks." in html0

            # 2. Create Task with Claim & plan/dispatch WorkUnit
            _http_post_json(
                f"{base_url}/api/v1/tasks",
                {
                    "task_id": "TAG0054-UI",
                    "title": "Standalone Local Web UI Dashboard",
                    "intent": "Verify Web UI renders Task Timeline, WorkUnits, Evidence, and Intervention Inbox",
                    "criteria": ["ui_report.md exists"],
                    "claims": [{"claim_id": "CL-UI-1", "statement": "UI shares RuntimeEngine"}],
                },
            )
            _http_post_json(
                f"{base_url}/api/v1/work-units",
                {
                    "wu_id": "wu_ui_1",
                    "task_id": "TAG0054-UI",
                    "objective": "Produce ui_report.md",
                    "included_paths": ["ui_report.md"],
                    "expected_outputs": ["ui_report.md"],
                },
            )
            _http_post_json(f"{base_url}/api/v1/work-units/wu_ui_1/dispatch", {})

            # 3. Fetch `/ui/tasks/TAG0054-UI` and verify all 4 required views render
            st1, ctype1, html1 = _http_get_text(f"{base_url}/ui/tasks/TAG0054-UI")
            assert st1 == 200
            assert "text/html" in ctype1
            assert 'id="task-header"' in html1
            assert 'data-task-status="BLOCKED"' in html1
            assert 'id="intervention-inbox"' in html1
            assert "ASSURANCE_HUMAN_DECISION" in html1
            assert 'id="claims-view"' in html1
            assert "CL-UI-1" in html1
            assert 'id="work-units-view"' in html1
            assert "NEEDS_HUMAN_DECISION" in html1
            assert 'id="task-timeline"' in html1

            # 4. Trigger Intervention Inbox APPROVE action via HTTP endpoint used by Web UI button
            st_res, res_json = _http_post_json(
                f"{base_url}/api/v1/attention/wu_ui_1/resolve",
                {"decision": "APPROVE", "operator_note": "Approved from Web UI"},
            )
            assert st_res == 200
            assert res_json["new_status"] == "SUCCEEDED"

            # 5. Re-fetch Web UI -> Task is COMPLETED and Intervention Inbox is empty
            st2, _, html2 = _http_get_text(f"{base_url}/ui/tasks/TAG0054-UI")
            assert st2 == 200
            assert 'data-task-status="COMPLETED"' in html2
            assert "Zero pending human interventions." in html2
        finally:
            server.shutdown()
    finally:
        store.close()


def test_p1_1_web_ui_onclick_prevents_js_injection_xss() -> None:
    from agate.interfaces.web_ui import render_task_dashboard_html

    evil_wu_id = "w1');alert(1);//<script>bad()</script>"
    html_out = render_task_dashboard_html(
        {
            "task_id": "T-XSS",
            "title": "XSS check",
            "status": "BLOCKED",
            "profile_id": "software-task",
            "profile_version": "0.9.0",
            "intent": {"raw_input": "test"},
            "outcome": {"claims": []},
            "work_units": [],
            "attention_items": [
                {
                    "item_id": "attn_1",
                    "wu_id": evil_wu_id,
                    "category": "ASSURANCE_HUMAN_DECISION",
                    "summary": "Check escaping",
                    "options": ["APPROVE"],
                }
            ],
            "events": [],
        }
    )
    assert "resolveAttention(this.dataset.wu, this.dataset.decision)" in html_out
    assert "<script>bad()</script>" not in html_out
    assert "resolveAttention('w1" not in html_out
