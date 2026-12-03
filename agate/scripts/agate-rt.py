#!/usr/bin/env python3
"""agate-rt.py — Agateon v0.9.0 Thin Control-Plane CLI Shell (M1–M4 Unified Entrypoint).

All domain mutations and state transitions delegate to `RuntimeEngine`, `WorkUnitScheduler`,
`HumanAttentionQueue`, `export_task_ledger`, and `LegacyWorkspaceImporter`.
"""

from __future__ import annotations

import argparse
import os
import sys
from typing import Any

# Ensure repo root (parent of `agate/`) is on sys.path when invoked as `python3 agate/scripts/agate-rt.py`
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.abspath(os.path.join(_SCRIPT_DIR, "..", ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from agate.adapters.cli_harnesses import (  # noqa: E402
    ClaudeCodeAdapter,
    CodexCliAdapter,
    OpenCodeAdapter,
)
from agate.adapters.dsh import DshAdapter  # noqa: E402
from agate.adapters.mock import MockBehavior, MockHarnessAdapter  # noqa: E402
from agate.adapters.subprocess_cli import SubprocessCliAdapter  # noqa: E402
from agate.assurance.semantic_reviewer import IndependentSemanticReviewer  # noqa: E402
from agate.assurance.verifier import _split_command_argv  # noqa: E402
from agate.core.claims import Claim  # noqa: E402
from agate.core.models import (  # noqa: E402
    CandidateSpec,
    IntentSpec,
    OutcomeCriterion,
    OutcomeSpec,
    ProfileSpec,
    ScopeSpec,
    VerifySpec,
    canonical_json,
)
from agate.interfaces.http_api import LocalRuntimeHttpServer, RuntimeHttpController  # noqa: E402
from agate.interfaces.mcp_server import AgateMcpServer  # noqa: E402
from agate.profiles.composer import resolve_and_compose_profiles  # noqa: E402
from agate.runtime.attention import HumanAttentionQueue  # noqa: E402
from agate.runtime.engine import RuntimeEngine  # noqa: E402
from agate.runtime.exporter import export_task_ledger  # noqa: E402
from agate.runtime.importer import LegacyWorkspaceImporter  # noqa: E402
from agate.runtime.scheduler import WorkUnitScheduler  # noqa: E402
from agate.runtime.store import RuntimeStore  # noqa: E402
from agate.runtime.tier_router import DispatchTierRouter, load_tier_routing_config  # noqa: E402


def _resolve_profile(profile_arg: str, override_cmd: str | None = None) -> ProfileSpec:
    prof = resolve_and_compose_profiles([profile_arg])

    if override_cmd is not None:
        new_candidates = [
            CandidateSpec(
                candidate_id=c.candidate_id,
                adapter_name="subprocess_cli",
                model=c.model,
                command_template=[override_cmd],
            )
            for c in prof.candidates
        ]
        return ProfileSpec(
            profile_id=prof.profile_id,
            profile_version=prof.profile_version,
            policy_version=prof.policy_version,
            description=prof.description,
            candidates=new_candidates,
            max_attempts=prof.max_attempts,
            cooldown_seconds=prof.cooldown_seconds,
            default_verify_timeout_seconds=prof.default_verify_timeout_seconds,
            raw_content_sha256=prof.compute_sha256(),
        )
    return prof


def _build_engine(
    store: RuntimeStore,
    runtime_dir: str,
    repo_dir: str | None,
    cli_command: str | None = None,
    enable_semantic_review: bool = False,
    reviewer_candidate_id: str = "independent-deep-reviewer",
) -> RuntimeEngine:
    cmd_builder = (
        (lambda _contract, _view, _wd: _split_command_argv(cli_command))
        if cli_command
        else None
    )
    subproc = SubprocessCliAdapter(command_builder=cmd_builder)
    mock = MockHarnessAdapter(default_behavior=MockBehavior())
    sem_rev = (
        IndependentSemanticReviewer(reviewer_candidate_id=reviewer_candidate_id)
        if enable_semantic_review
        else None
    )
    return RuntimeEngine(
        store=store,
        runtime_dir=runtime_dir,
        adapters={
            "subprocess_cli": subproc,
            "mock": mock,
            "dsh": DshAdapter(),
            "claude_code": ClaudeCodeAdapter(),
            "codex": CodexCliAdapter(),
            "opencode": OpenCodeAdapter(),
        },
        repo_dir=repo_dir,
        semantic_reviewer=sem_rev,
    )


def _cmd_create(args: argparse.Namespace, store: RuntimeStore, engine: RuntimeEngine) -> dict[str, Any]:
    prof = _resolve_profile(args.profile)
    intent = IntentSpec(
        raw_input=args.intent,
        constraints=list(args.constraint or []),
        non_goals=list(args.non_goal or []),
    )
    criteria = [
        OutcomeCriterion(
            criterion_id=f"c{idx + 1}",
            description=desc,
        )
        for idx, desc in enumerate(args.criterion or ["default_outcome_criterion"])
    ]
    claims = [
        Claim(claim_id=f"CL-{idx + 1}", statement=stmt)
        for idx, stmt in enumerate(args.claim or [])
    ]
    outcome = OutcomeSpec(
        criteria=criteria,
        non_goals=list(args.non_goal or []),
        claims=claims,
    )
    task = engine.create_task(
        task_id=args.task_id,
        title=args.title,
        intent=intent,
        outcome=outcome,
        profile=prof,
    )
    return {
        "ok": True,
        "command": "create",
        "task_id": task.task_id,
        "status": task.status,
        "profile_id": task.profile_id,
        "profile_sha256": task.profile_sha256,
        "claims_count": len(claims),
    }


def _cmd_plan(args: argparse.Namespace, store: RuntimeStore, engine: RuntimeEngine) -> dict[str, Any]:
    task = store.get_task(args.task_id)
    if task is None:
        raise KeyError(f"Task 不存在: {args.task_id}")
    scope = ScopeSpec(
        included_paths=list(args.include or []),
        excluded_paths=list(args.exclude or []),
    )
    verify_spec = VerifySpec(
        commands=list(args.verify_cmd or []),
        timeout_seconds=int(args.timeout),
    )
    wu = engine.plan_work_unit(
        wu_id=args.wu_id,
        task_id=args.task_id,
        objective=args.objective,
        scope=scope,
        expected_outputs=list(args.expected_output or []),
        verify_spec=verify_spec,
        profile_id=args.profile or task.profile_id,
        depends_on=list(args.depends_on or []) or None,
        tier=args.tier,
        role=args.role,
    )
    return {
        "ok": True,
        "command": "plan",
        "wu_id": wu.wu_id,
        "task_id": wu.task_id,
        "status": wu.status,
        "depends_on": wu.recovery_policy.get("depends_on", []),
        "tier": wu.recovery_policy.get("tier"),
    }


def _cmd_dispatch(args: argparse.Namespace, store: RuntimeStore, engine: RuntimeEngine) -> dict[str, Any]:
    wu = store.get_work_unit(args.wu_id)
    if wu is None:
        raise KeyError(f"WorkUnit 不存在: {args.wu_id}")
    task = store.get_task(wu.task_id)
    if task is None:
        raise KeyError(f"Task 不存在: {wu.task_id}")
    prof_arg = args.profile or (wu.profile_bindings[0] if wu.profile_bindings else task.profile_id)
    prof = _resolve_profile(prof_arg, override_cmd=args.cli_cmd)
    disp, assurance = engine.execute_work_unit(
        wu_id=args.wu_id,
        profile=prof,
        custom_idempotency_key=args.idempotency_key,
    )
    wu_after = store.get_work_unit(args.wu_id)
    task_after = store.get_task(wu.task_id)
    return {
        "ok": assurance is not None and assurance.verdict == "PASS" and wu_after is not None and wu_after.status == "SUCCEEDED",
        "command": args.cmd,
        "task_id": wu.task_id,
        "task_status": task_after.status if task_after else None,
        "wu_id": args.wu_id,
        "wu_status": wu_after.status if wu_after else None,
        "dispatch_id": disp.dispatch_id,
        "dispatch_status": disp.status,
        "candidate_id": disp.candidate_id,
        "context_view_path": disp.context_view_path,
        "verdict": assurance.verdict if assurance else None,
        "unknown_reason": assurance.unknown_reason if assurance else disp.unknown_reason,
    }


def _cmd_run(args: argparse.Namespace, store: RuntimeStore, engine: RuntimeEngine) -> dict[str, Any]:
    prof = _resolve_profile(args.profile, override_cmd=args.cli_cmd)
    task = store.get_task(args.task_id)
    if task is None:
        intent = IntentSpec(raw_input=args.intent or args.objective)
        outcome = OutcomeSpec(
            criteria=[OutcomeCriterion(criterion_id="c1", description=args.objective)]
        )
        task = engine.create_task(
            task_id=args.task_id,
            title=args.title or args.objective,
            intent=intent,
            outcome=outcome,
            profile=prof,
        )
    wu = store.get_work_unit(args.wu_id)
    if wu is None:
        wu = engine.plan_work_unit(
            wu_id=args.wu_id,
            task_id=task.task_id,
            objective=args.objective,
            scope=ScopeSpec(
                included_paths=list(args.include or []),
                excluded_paths=list(args.exclude or []),
            ),
            expected_outputs=list(args.expected_output or []),
            verify_spec=VerifySpec(
                commands=list(args.verify_cmd or []),
                timeout_seconds=int(args.timeout),
            ),
            profile_id=prof.profile_id,
        )
    disp, assurance = engine.execute_work_unit(
        wu_id=wu.wu_id,
        profile=prof,
        custom_idempotency_key=args.idempotency_key,
    )
    wu_after = store.get_work_unit(wu.wu_id)
    task_after = store.get_task(task.task_id)
    return {
        "ok": assurance is not None and assurance.verdict == "PASS" and wu_after is not None and wu_after.status == "SUCCEEDED",
        "command": "run",
        "task_id": task.task_id,
        "task_status": task_after.status if task_after else None,
        "wu_id": wu.wu_id,
        "wu_status": wu_after.status if wu_after else None,
        "dispatch_id": disp.dispatch_id,
        "dispatch_status": disp.status,
        "candidate_id": disp.candidate_id,
        "context_view_path": disp.context_view_path,
        "verdict": assurance.verdict if assurance else None,
    }


def _cmd_schedule(args: argparse.Namespace, store: RuntimeStore, engine: RuntimeEngine) -> dict[str, Any]:
    task = store.get_task(args.task_id)
    if task is None:
        raise KeyError(f"Task 不存在: {args.task_id}")
    prof_arg = args.profile or task.profile_id
    prof = _resolve_profile(prof_arg, override_cmd=args.cli_cmd)
    rules_tiers = os.path.join(_REPO_ROOT, "agate", "rules", "dispatch-tiers.yaml")
    tier_cfg = load_tier_routing_config(
        rules_tiers_path=rules_tiers if os.path.isfile(rules_tiers) else None,
        workspace_routing_path=args.routing_file,
    )
    scheduler = WorkUnitScheduler(
        engine=engine,
        tier_router=DispatchTierRouter(tier_cfg),
        profile_registry={prof.profile_id: prof},
    )
    waves = scheduler.run_task_until_settled(args.task_id, prof)
    task_after = store.get_task(args.task_id)
    return {
        "ok": task_after is not None and task_after.status == "COMPLETED",
        "command": "schedule",
        "task_id": args.task_id,
        "task_status": task_after.status if task_after else None,
        "waves": [
            {
                "batch_no": w.batch_no,
                "scheduled_wu_ids": w.scheduled_wu_ids,
                "verdicts": {
                    wid: (res[1].verdict if res[1] is not None else None)
                    for wid, res in w.results.items()
                },
            }
            for w in waves
        ],
    }


def _cmd_attention(args: argparse.Namespace, store: RuntimeStore, engine: RuntimeEngine) -> dict[str, Any]:
    queue = HumanAttentionQueue(engine)
    if args.resolve_wu:
        if not args.decision:
            raise ValueError("使用 --resolve-wu 时必须同时提供 --decision (APPROVE|REJECT|RETRY)")
        new_status = queue.resolve_item(
            args.resolve_wu,
            args.decision.upper(),
            operator_note=args.note or "",
        )
        return {
            "ok": True,
            "command": "attention",
            "action": "resolve",
            "wu_id": args.resolve_wu,
            "decision": args.decision.upper(),
            "new_status": new_status,
        }
    if not args.task_id:
        raise ValueError("attention 子命令需提供 --task-id 或 --resolve-wu")
    items = [it.to_dict() for it in queue.list_pending_items(args.task_id)]
    return {
        "ok": True,
        "command": "attention",
        "action": "list",
        "task_id": args.task_id,
        "items": items,
    }


def _cmd_list_tasks(args: argparse.Namespace, store: RuntimeStore) -> dict[str, Any]:
    tasks = store.list_tasks(status=args.status, limit=int(args.limit))
    return {
        "ok": True,
        "command": "list-tasks",
        "count": len(tasks),
        "tasks": [
            {
                "task_id": t.task_id,
                "title": t.title,
                "status": t.status,
                "profile_id": t.profile_id,
                "created_at": t.created_at,
            }
            for t in tasks
        ],
    }


def _cmd_verify(args: argparse.Namespace, store: RuntimeStore, engine: RuntimeEngine) -> dict[str, Any]:
    rec = engine.verify_work_unit(args.wu_id)
    wu_after = store.get_work_unit(args.wu_id)
    return {
        "ok": rec.verdict == "PASS" and wu_after is not None and wu_after.status == "SUCCEEDED",
        "command": "verify",
        "wu_id": args.wu_id,
        "wu_status": wu_after.status if wu_after else None,
        "assurance_id": rec.assurance_id,
        "verdict": rec.verdict,
        "unknown_reason": rec.unknown_reason,
    }


def _cmd_resume(args: argparse.Namespace, store: RuntimeStore, engine: RuntimeEngine) -> dict[str, Any]:
    disp, rec, action = engine.reconcile_and_resume(args.wu_id)
    wu_after = store.get_work_unit(args.wu_id)
    return {
        "ok": wu_after is not None and wu_after.status == "SUCCEEDED",
        "command": "resume",
        "wu_id": args.wu_id,
        "wu_status": wu_after.status if wu_after else None,
        "dispatch_id": disp.dispatch_id,
        "dispatch_status": disp.status,
        "recovery_action": action,
        "verdict": rec.verdict if rec else None,
        "unknown_reason": rec.unknown_reason if rec else disp.unknown_reason,
    }


def _cmd_export_ledger(args: argparse.Namespace, store: RuntimeStore) -> dict[str, Any]:
    out_file = (
        args.output
        if args.output.endswith(".jsonl")
        else os.path.join(args.output, "gate-events.jsonl")
    )
    res = export_task_ledger(
        store=store,
        task_id=args.task_id,
        output_path=out_file,
        contract_level=int(args.contract_level),
    )
    res["ok"] = True
    res["command"] = "export-ledger"
    return res


def _cmd_status(args: argparse.Namespace, store: RuntimeStore) -> dict[str, Any]:
    task = store.get_task(args.task_id)
    if task is None:
        raise KeyError(f"Task 不存在: {args.task_id}")
    wus = store.list_work_units(args.task_id)
    events = store.list_events(args.task_id)
    return {
        "ok": True,
        "command": "status",
        "task_id": task.task_id,
        "title": task.title,
        "status": task.status,
        "profile_id": task.profile_id,
        "profile_version": task.profile_version,
        "claims_count": len(task.outcome.claims),
        "work_units": [
            {
                "wu_id": w.wu_id,
                "status": w.status,
                "dispatches": len(store.list_dispatches_for_work_unit(w.wu_id)),
                "assurances": [a.verdict for a in store.list_assurance_records(w.wu_id)],
            }
            for w in wus
        ],
        "event_count": len(events),
    }


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Agateon v0.9.0 Control-Plane Runtime CLI")
    p.add_argument(
        "--runtime-dir",
        default=".agate-runtime",
        help="Runtime working directory containing runtime.db, views/, and worktrees/",
    )
    p.add_argument(
        "--db",
        default=None,
        help="Explicit SQLite database file path (defaults to <runtime-dir>/runtime.db)",
    )
    p.add_argument(
        "--repo",
        default=None,
        help="Optional Git repository directory for isolated Git Worktree execution",
    )
    p.add_argument(
        "--semantic-review",
        action="store_true",
        default=False,
        help="Enable IndependentSemanticReviewer (built-in evidence-backed Claim evaluator + pluggable backend_fn; external LLM caller not bundled in CLI)",
    )
    p.add_argument(
        "--reviewer-candidate",
        default="independent-deep-reviewer",
        help="Reviewer candidate_id for IndependentSemanticReviewer (must differ from Worker)",
    )

    sub = p.add_subparsers(dest="cmd", required=True)

    c_create = sub.add_parser("create", help="Create a Task with structured Intent, Outcome & Claims")
    c_create.add_argument("--task-id", required=True)
    c_create.add_argument("--title", required=True)
    c_create.add_argument("--intent", required=True)
    c_create.add_argument("--criterion", action="append", default=[])
    c_create.add_argument("--claim", action="append", default=[])
    c_create.add_argument("--constraint", action="append", default=[])
    c_create.add_argument("--non-goal", action="append", default=[])
    c_create.add_argument("--profile", default="software-task")

    c_plan = sub.add_parser("plan", help="Plan a bounded WorkUnit for a Task")
    c_plan.add_argument("--task-id", required=True)
    c_plan.add_argument("--wu-id", required=True)
    c_plan.add_argument("--objective", required=True)
    c_plan.add_argument("--profile", default=None)
    c_plan.add_argument("--include", action="append", default=[])
    c_plan.add_argument("--exclude", action="append", default=[])
    c_plan.add_argument("--expected-output", action="append", default=[])
    c_plan.add_argument("--verify-cmd", action="append", default=[])
    c_plan.add_argument("--depends-on", action="append", default=[])
    c_plan.add_argument("--tier", default=None)
    c_plan.add_argument("--role", default=None)
    c_plan.add_argument("--timeout", type=int, default=120)

    c_disp = sub.add_parser("dispatch", help="Dispatch and verify a planned WorkUnit")
    c_disp.add_argument("--wu-id", required=True)
    c_disp.add_argument("--profile", default=None)
    c_disp.add_argument("--cli-cmd", default=None)
    c_disp.add_argument("--idempotency-key", default=None)

    c_run = sub.add_parser("run", help="One-shot create/plan/dispatch/verify a WorkUnit")
    c_run.add_argument("--task-id", required=True)
    c_run.add_argument("--wu-id", required=True)
    c_run.add_argument("--title", default=None)
    c_run.add_argument("--intent", default=None)
    c_run.add_argument("--objective", required=True)
    c_run.add_argument("--profile", default="software-task")
    c_run.add_argument("--include", action="append", default=[])
    c_run.add_argument("--exclude", action="append", default=[])
    c_run.add_argument("--expected-output", action="append", default=[])
    c_run.add_argument("--verify-cmd", action="append", default=[])
    c_run.add_argument("--timeout", type=int, default=120)
    c_run.add_argument("--cli-cmd", default=None)
    c_run.add_argument("--idempotency-key", default=None)

    c_sched = sub.add_parser("schedule", help="Run multi-WorkUnit dependency & scope-disjoint wave scheduler")
    c_sched.add_argument("--task-id", required=True)
    c_sched.add_argument("--profile", default=None)
    c_sched.add_argument("--routing-file", default=None)
    c_sched.add_argument("--cli-cmd", default=None)

    c_attn = sub.add_parser("attention", help="List or resolve Human Attention Queue items")
    c_attn.add_argument("--task-id", default=None)
    c_attn.add_argument("--resolve-wu", default=None)
    c_attn.add_argument("--decision", default=None)
    c_attn.add_argument("--note", default="")

    c_lt = sub.add_parser("list-tasks", help="List Tasks stored in the runtime SQLite database")
    c_lt.add_argument("--status", default=None)
    c_lt.add_argument("--limit", type=int, default=50)

    c_ver = sub.add_parser("verify", help="Re-run independent deterministic/semantic verification")
    c_ver.add_argument("--wu-id", required=True)

    c_res = sub.add_parser("resume", help="Reconcile and resume an interrupted or UNKNOWN WorkUnit")
    c_res.add_argument("--wu-id", required=True)

    c_exp = sub.add_parser("export-ledger", help="Read-only export of hash-chained gate-events.jsonl")
    c_exp.add_argument("--task-id", required=True)
    c_exp.add_argument("--output", required=True)
    c_exp.add_argument("--contract-level", type=int, default=2)

    c_st = sub.add_parser("status", help="Show Task, WorkUnits, and event summary")
    c_st.add_argument("--task-id", required=True)

    c_http = sub.add_parser("serve-http", help="Start local HTTP API and standalone Web UI server")
    c_http.add_argument("--host", default="127.0.0.1")
    c_http.add_argument("--port", type=int, default=8765)

    sub.add_parser("serve-mcp", help="Run JSON-RPC 2.0 MCP Server over stdio")

    c_imp = sub.add_parser("import-legacy", help="Read-only import of legacy agate-workspace/tasks into SQLite")
    c_imp.add_argument("--tasks-dir", default="agate-workspace/tasks")
    c_imp.add_argument("--max-task-id", default=None)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    runtime_dir = os.path.abspath(args.runtime_dir)
    os.makedirs(runtime_dir, exist_ok=True)
    db_path = os.path.abspath(args.db) if args.db else os.path.join(runtime_dir, "runtime.db")

    store = RuntimeStore(db_path)
    try:
        cli_cmd = getattr(args, "cli_cmd", None)
        engine = _build_engine(
            store,
            runtime_dir,
            args.repo,
            cli_command=cli_cmd,
            enable_semantic_review=bool(args.semantic_review),
            reviewer_candidate_id=str(args.reviewer_candidate),
        )
        if args.cmd == "create":
            out = _cmd_create(args, store, engine)
        elif args.cmd == "plan":
            out = _cmd_plan(args, store, engine)
        elif args.cmd == "dispatch":
            out = _cmd_dispatch(args, store, engine)
        elif args.cmd == "run":
            out = _cmd_run(args, store, engine)
        elif args.cmd == "schedule":
            out = _cmd_schedule(args, store, engine)
        elif args.cmd == "attention":
            out = _cmd_attention(args, store, engine)
        elif args.cmd == "list-tasks":
            out = _cmd_list_tasks(args, store)
        elif args.cmd == "verify":
            out = _cmd_verify(args, store, engine)
        elif args.cmd == "resume":
            out = _cmd_resume(args, store, engine)
        elif args.cmd == "export-ledger":
            out = _cmd_export_ledger(args, store)
        elif args.cmd == "status":
            out = _cmd_status(args, store)
        elif args.cmd == "serve-http":
            ctrl = RuntimeHttpController(engine)
            srv = LocalRuntimeHttpServer(ctrl, host=args.host, port=int(args.port))
            url = srv.start_in_background()
            sys.stdout.write(canonical_json({"ok": True, "command": "serve-http", "url": url}) + "\n")
            sys.stdout.flush()
            try:
                srv._thread.join()  # type: ignore[union-attr]
            except KeyboardInterrupt:
                srv.shutdown()
            return 0
        elif args.cmd == "serve-mcp":
            ctrl = RuntimeHttpController(engine)
            mcp = AgateMcpServer(ctrl)
            mcp.serve_stdio()
            return 0
        elif args.cmd == "import-legacy":
            importer = LegacyWorkspaceImporter(store)
            summary = importer.import_tasks_directory(
                args.tasks_dir,
                max_task_id=args.max_task_id,
            )
            out = summary.to_dict()
            out["ok"] = True
            out["command"] = "import-legacy"
        else:
            raise ValueError(f"未知命令: {args.cmd}")
        sys.stdout.write(canonical_json(out) + "\n")
        return 0 if out.get("ok", True) else 1
    except Exception as exc:
        sys.stderr.write(canonical_json({"ok": False, "error": str(exc)}) + "\n")
        return 1
    finally:
        store.close()


if __name__ == "__main__":
    sys.exit(main())
