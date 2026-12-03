"""End-to-end user-workflow integration tests for Agateon v0.9.0 CLI, HTTP API, MCP, Web UI, and Profile-driven policies."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from agate.adapters.mock import MockBehavior, MockHarnessAdapter
from agate.core.claims import Claim
from agate.core.models import (
    IntentSpec,
    OutcomeCriterion,
    OutcomeSpec,
    ScopeSpec,
    VerifySpec,
)
from agate.interfaces.http_api import RuntimeHttpController
from agate.interfaces.mcp_server import AgateMcpServer
from agate.profiles.composer import resolve_and_compose_profiles
from agate.profiles.loader import load_builtin_profile, load_profile_from_yaml_text
from agate.runtime.engine import RuntimeEngine
from agate.runtime.store import RuntimeStore

REPO_ROOT = Path(__file__).resolve().parents[3]
AGATE_RT = REPO_ROOT / "agate" / "scripts" / "agate-rt.py"


def _init_git_repo(repo: Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "test@agateon.local"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Agateon Test"], cwd=repo, check=True)
    (repo / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True)


def _run_cli(repo: Path, db_path: Path, *args: str, expect_ok: bool = True) -> dict:
    cmd = [
        sys.executable,
        str(AGATE_RT),
        "--repo",
        str(repo),
        "--db",
        str(db_path),
        *args,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    if expect_ok:
        assert proc.returncode == 0, f"CLI failed ({proc.returncode}): stdout={proc.stdout}\nstderr={proc.stderr}"
    return json.loads(proc.stdout)


@pytest.mark.windows_smoke
def test_cli_v090_full_user_workflow_compose_schedule_attention_list(tmp_path: Path) -> None:
    """Verify agate-rt.py exposes profile composition, claims, dependency scheduling, list-tasks, and attention."""
    repo = tmp_path / "repo"
    _init_git_repo(repo)
    db_path = tmp_path / "runtime.sqlite"

    # 1. Create Task with composed profile + explicit claim
    created = _run_cli(
        repo,
        db_path,
        "create",
        "--task-id",
        "T-CLI-1",
        "--title",
        "Composed CLI Workflow",
        "--intent",
        "Deliver two sequential WorkUnits with composed profile",
        "--profile",
        "general-task+software-task",
        "--criterion",
        "Both steps verified",
        "--claim",
        "Artifact chain verified",
    )
    assert created["task_id"] == "T-CLI-1"
    assert "+" in created["profile_id"]

    # 2. Plan two dependent WorkUnits with tier/role
    wu1 = _run_cli(
        repo,
        db_path,
        "plan",
        "--wu-id",
        "WU-CLI-1",
        "--task-id",
        "T-CLI-1",
        "--objective",
        "Run first work unit",
        "--include",
        "out/a.txt",
        "--tier",
        "fast",
        "--role",
        "worker",
    )
    assert wu1["status"] == "READY"

    wu2 = _run_cli(
        repo,
        db_path,
        "plan",
        "--wu-id",
        "WU-CLI-2",
        "--task-id",
        "T-CLI-1",
        "--objective",
        "Run second work unit after first",
        "--include",
        "out/b.txt",
        "--depends-on",
        "WU-CLI-1",
        "--tier",
        "deep",
        "--role",
        "worker",
    )
    assert wu2["status"] == "READY"

    # 3. Schedule waves until settled
    sched = _run_cli(repo, db_path, "schedule", "--task-id", "T-CLI-1")
    assert sched["task_status"] == "COMPLETED"
    assert len(sched["waves"]) == 2
    assert sched["waves"][0]["scheduled_wu_ids"] == ["WU-CLI-1"]
    assert sched["waves"][1]["scheduled_wu_ids"] == ["WU-CLI-2"]

    # 4. List tasks
    listed = _run_cli(repo, db_path, "list-tasks", "--status", "COMPLETED")
    assert listed["count"] == 1
    assert listed["tasks"][0]["task_id"] == "T-CLI-1"

    # 5. Attention queue check (empty on clean pass)
    attn = _run_cli(repo, db_path, "attention", "--task-id", "T-CLI-1")
    assert attn["items"] == []


@pytest.mark.windows_smoke
def test_profile_driven_isolation_role_templates_and_assurance_gates(tmp_path: Path) -> None:
    """Verify Profiles drive isolation_mode, role templates in context views, default verify commands, and claim/semantic gates."""
    # 1. Builtin profiles declare distinct isolation modes, assurance rules, and role templates
    p_gen = load_builtin_profile("general-task")
    p_res = load_builtin_profile("research-evidence")
    p_sw = load_builtin_profile("software-task")
    assert p_gen.isolation_mode == "workspace"
    assert p_res.isolation_mode == "workspace"
    assert p_sw.isolation_mode == "git_worktree"
    assert p_res.require_claims_evidence is True
    assert p_res.require_semantic_review is True
    assert "worker" in p_sw.role_templates and "reviewer" in p_sw.role_templates

    # 2. Composing research-evidence+software-task applies strictest-wins semantics
    composed = resolve_and_compose_profiles(["research-evidence+software-task"])
    assert composed.isolation_mode == "git_worktree"
    assert composed.require_worktree_scope_audit is True
    assert composed.require_claims_evidence is True
    assert composed.require_semantic_review is True
    assert "[research-evidence]" in composed.role_templates["worker"]
    assert "[software-task]" in composed.role_templates["worker"]

    # 3. general-task runs cleanly in a non-git workspace (no git worktree required)
    non_git_dir = tmp_path / "non_git_workspace"
    non_git_dir.mkdir()
    store = RuntimeStore(tmp_path / "runtime.sqlite")
    try:
        adapter = MockHarnessAdapter(default_behavior=MockBehavior(poll_state="EXITED", exit_code=0, write_files={"checklist.md": "# Checklist\n- Done\n", "report.md": "# Report\n"}))
        engine = RuntimeEngine(
            store=store,
            runtime_dir=str(tmp_path / "rt"),
            adapters={"mock": adapter, "subprocess_cli": adapter},
            repo_dir=str(non_git_dir),
        )
        engine.create_task(
            "T-GEN",
            "Non-Git General Task",
            IntentSpec(raw_input="Draft operational checklist"),
            OutcomeSpec(criteria=[OutcomeCriterion("c1", "Checklist delivered")]),
            p_gen,
        )
        engine.plan_work_unit(
            "WU-GEN-1",
            "T-GEN",
            "Write checklist",
            ScopeSpec(included_paths=["checklist.md"]),
            ["checklist.md"],
            VerifySpec(commands=[]),
            profile_id="general-task",
        )
        disp_gen, rec_gen = engine.execute_work_unit("WU-GEN-1", p_gen)
        assert rec_gen is not None and rec_gen.verdict == "PASS"
        # Context view embeds Profile Role Instructions
        view_text = Path(disp_gen.context_view_path).read_text(encoding="utf-8")
        assert "## 4. Profile Role Instructions & Assurance Rules" in view_text
        assert "### Role Template: `worker`" in view_text

        # 4. research-evidence without semantic reviewer fail-closes to NEEDS_HUMAN_DECISION
        engine.create_task(
            "T-RES",
            "Research Task",
            IntentSpec(raw_input="Verify market hypothesis"),
            OutcomeSpec(
                criteria=[OutcomeCriterion("c1", "Evidence backed")],
                claims=[Claim("cl1", "Market grew 20%")],
            ),
            p_res,
        )
        engine.plan_work_unit(
            "WU-RES-1",
            "T-RES",
            "Gather evidence",
            ScopeSpec(included_paths=["report.md"]),
            ["report.md"],
            VerifySpec(commands=[]),
            profile_id="research-evidence",
        )
        _disp_res, rec_res = engine.execute_work_unit("WU-RES-1", p_res)
        assert rec_res is not None
        assert rec_res.verdict == "NEEDS_HUMAN_DECISION"
        assert any(ev.kind == "profile_semantic_review_required" for ev in rec_res.evidence)

        # 5. Custom profile default_verify_commands are automatically executed
        custom_prof = load_profile_from_yaml_text(
            """
profile_id: "strict-check"
profile_version: "1.0"
isolation_mode: "workspace"
assurance_rules:
  require_worktree_scope_audit: false
  default_verify_commands:
    - "python3 -c 'import sys; sys.exit(1)'"
candidates:
  - candidate_id: "primary"
    adapter_name: "subprocess_cli"
""",
            source_name="strict-check.yaml",
        )
        engine.create_task(
            "T-CUSTOM",
            "Custom Default Verify",
            IntentSpec(raw_input="Run profile default verify command"),
            OutcomeSpec(criteria=[OutcomeCriterion("c1", "Default cmd runs")]),
            custom_prof,
        )
        engine.plan_work_unit(
            "WU-CUST-1",
            "T-CUSTOM",
            "Execute with empty WU verify_spec",
            ScopeSpec(included_paths=["a.txt"]),
            [],
            VerifySpec(commands=[]),
            profile_id="strict-check",
        )
        _disp_c, rec_c = engine.execute_work_unit("WU-CUST-1", custom_prof)
        assert rec_c is not None and rec_c.verdict == "FAIL"
    finally:
        store.close()


@pytest.mark.windows_smoke
def test_http_mcp_webui_multi_task_and_wave_scheduling(tmp_path: Path) -> None:
    """Verify HTTP API, MCP Server, and Web UI all support task listing, wave scheduling, and task switching."""
    repo = tmp_path / "repo"
    _init_git_repo(repo)
    store = RuntimeStore(tmp_path / "runtime.sqlite")
    try:
        adapter = MockHarnessAdapter(
            default_behavior=MockBehavior(
                poll_state="EXITED",
                exit_code=0,
            )
        )
        engine = RuntimeEngine(
            store=store,
            runtime_dir=str(tmp_path / "rt"),
            adapters={"mock": adapter, "subprocess_cli": adapter},
            repo_dir=str(repo),
        )
        ctrl = RuntimeHttpController(engine)
        mcp = AgateMcpServer(ctrl)

        # Create two tasks via HTTP (one with composed profile)
        st1, t1 = ctrl.handle_request(
            "POST",
            "/api/v1/tasks",
            {
                "task_id": "T-HTTP-1",
                "title": "Wave Scheduled Task",
                "intent": "Run two waves via HTTP/MCP",
                "profile_id": "general-task+software-task",
            },
        )
        assert st1 == 201 and t1["ok"] is True

        st2, t2 = ctrl.handle_request(
            "POST",
            "/api/v1/tasks",
            {
                "task_id": "T-HTTP-2",
                "title": "Second Task",
                "intent": "Verify multi-task switcher",
            },
        )
        assert st2 == 201 and t2["ok"] is True

        # GET /api/v1/tasks lists both tasks
        st_list, listed = ctrl.handle_request("GET", "/api/v1/tasks")
        assert st_list == 200
        assert listed["count"] == 2
        ids = {t["task_id"] for t in listed["tasks"]}
        assert ids == {"T-HTTP-1", "T-HTTP-2"}

        # Plan 2 dependent WorkUnits on T-HTTP-1
        for wid, inc, deps in [
            ("WU-H-1", "pkg/one.txt", []),
            ("WU-H-2", "pkg/two.txt", ["WU-H-1"]),
        ]:
            st_p, _ = ctrl.handle_request(
                "POST",
                "/api/v1/work-units",
                {
                    "wu_id": wid,
                    "task_id": "T-HTTP-1",
                    "objective": f"Process {inc}",
                    "included_paths": [inc],
                    "depends_on": deps,
                },
            )
            assert st_p == 201

        # MCP tools/list exposes agate_list_tasks and agate_schedule_task
        list_resp = mcp.handle_jsonrpc({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert list_resp is not None
        tool_names = {t["name"] for t in list_resp["result"]["tools"]}
        assert "agate_list_tasks" in tool_names
        assert "agate_schedule_task" in tool_names

        # MCP agate_schedule_task runs both waves
        sched_resp = mcp.handle_jsonrpc(
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": "agate_schedule_task", "arguments": {"task_id": "T-HTTP-1"}},
            }
        )
        assert sched_resp is not None
        assert sched_resp["result"]["isError"] is False
        sched_data = sched_resp["result"]["structuredContent"]
        assert sched_data["task_status"] == "COMPLETED"
        assert len(sched_data["waves"]) == 2

        # MCP agate_list_tasks filters by COMPLETED
        mcp_list = mcp.handle_jsonrpc(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "agate_list_tasks", "arguments": {"status": "COMPLETED"}},
            }
        )
        assert mcp_list is not None
        assert mcp_list["result"]["structuredContent"]["count"] == 1
        assert mcp_list["result"]["structuredContent"]["tasks"][0]["task_id"] == "T-HTTP-1"

        # Web UI renders task-switcher containing both tasks
        st_ui, ui_resp = ctrl.handle_request("GET", "/ui/tasks/T-HTTP-1")
        assert st_ui == 200
        html_doc = ui_resp["_html"]
        assert "id='task-switcher'" in html_doc
        assert "/ui/tasks/T-HTTP-1" in html_doc
        assert "/ui/tasks/T-HTTP-2" in html_doc
    finally:
        store.close()
