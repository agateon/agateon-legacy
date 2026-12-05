"""Agateon v1.0.0 thin CLI entrypoint (`probe`, `verify-receipt`, `run-proto`, `run-flow`, `profile`, `skill`, `memory`).

Strictly thin delivery layer: parses arguments, delegates to `ControlPlaneServices`
built by `cli/composition.py`, and formats human or `--json` output without embedding
business state-machine logic.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Any

from agateon import __version__
from agateon.cli.composition import build_control_plane_services, build_runtime_registry
from agateon.control.assurance import ReviewerIdentity
from agateon.control.flow import PrototypeFlowRunner, verify_receipt_offline
from agateon.control.planner import ChangeBoundaryKind, NodePatch, PlanChangeRequest
from agateon.domain.models import (
    ClauseProvenance,
    ContractClause,
    Evidence,
    IsolatedWorkspace,
    MemoryEntry,
    MemoryLayer,
    OutcomeContract,
    Profile,
    RiskLevel,
    SandboxStatus,
    SkillLifecycle,
    SkillPackage,
)
from agateon.isolation import LinuxSandboxBackend
from agateon.storage import SQLiteLedger


class _FilePresenceVerifier:
    """Minimal deterministic Tier 1 verifier checking expected file existence in workspace."""

    verifier_id: str = "tier1:file-check"

    def __init__(self, expected_relpath: str, clause_id: str) -> None:
        self._expected_relpath = expected_relpath
        self._clause_id = clause_id

    def run(self, ws: IsolatedWorkspace, contract: OutcomeContract) -> Evidence:
        target = Path(ws.working_dir) / self._expected_relpath
        exists = target.is_file()
        return Evidence(
            verifier_id=self.verifier_id,
            executed=True,
            exit_code=0 if exists else 1,
            duration_ms=1,
            scope_covered=(self._clause_id,),
            claims_proven=(f"{self._expected_relpath} created",) if exists else (),
            uncovered_gaps=() if exists else (self._clause_id,),
        )


def _detect_isolator_kind(workspace: Path) -> str:
    return "git_worktree" if (workspace / ".git").exists() else "staged_cow"


def _emit(payload: dict[str, Any], *, as_json: bool, text: str) -> None:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False))
    else:
        print(text)


def _emit_error(message: str, *, as_json: bool) -> int:
    if as_json:
        print(json.dumps({"ok": False, "error": message}, ensure_ascii=False))
    else:
        print(f"error: {message}", file=sys.stderr)
    return 1


def _memory_entry_dict(entry: MemoryEntry) -> dict[str, Any]:
    return {
        "entry_id": entry.entry_id,
        "layer": entry.layer.value,
        "scope_key": entry.scope_key,
        "content": entry.content,
        "source_ref": entry.source_ref,
        "updated_at": entry.updated_at,
    }


def _add_profile_subparser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p_profile = subparsers.add_parser("profile", help="Manage 6-element Profile blueprints.")
    prof_sub = p_profile.add_subparsers(dest="profile_action")

    p_reg = prof_sub.add_parser("register", help="Validate and persist a Profile JSON file.")
    p_reg.add_argument("--db", required=True, help="Path to SQLite ledger database.")
    p_reg.add_argument("--file", required=True, help="Path to Profile JSON file.")
    p_reg.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")

    p_val = prof_sub.add_parser("validate", help="Validate a 6-element Profile JSON file.")
    p_val.add_argument("--db", required=True, help="Path to SQLite ledger database.")
    p_val.add_argument("--file", required=True, help="Path to Profile JSON file.")
    p_val.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")

    p_list = prof_sub.add_parser("list", help="List persisted Profiles.")
    p_list.add_argument("--db", required=True, help="Path to SQLite ledger database.")
    p_list.add_argument(
        "--state",
        default="",
        choices=["", "candidate", "experimental", "verified", "revoked"],
        help="Optional lifecycle filter.",
    )
    p_list.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")


def _add_skill_subparser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p_skill = subparsers.add_parser("skill", help="Manage AAIF SKILL.md lifecycle and scanning.")
    skill_sub = p_skill.add_subparsers(dest="skill_action")

    p_reg = skill_sub.add_parser("register", help="Scan, remediate, and register a SKILL.md file.")
    p_reg.add_argument("--db", required=True, help="Path to SQLite ledger database.")
    p_reg.add_argument("--id", required=True, dest="skill_id", help="Unique skill ID.")
    p_reg.add_argument("--name", required=True, help="Skill directory/package name.")
    p_reg.add_argument("--source-uri", required=True, help="Pinned provenance source URI.")
    p_reg.add_argument("--version", required=True, dest="pinned_version", help="Pinned version.")
    p_reg.add_argument("--file", required=True, help="Path to raw SKILL.md file.")
    p_reg.add_argument("--description", default="", help="Optional skill description.")
    p_reg.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")

    p_list = skill_sub.add_parser("list", help="List persisted Skill packages.")
    p_list.add_argument("--db", required=True, help="Path to SQLite ledger database.")
    p_list.add_argument(
        "--state",
        default="",
        choices=["", "candidate", "experimental", "verified", "revoked"],
        help="Optional lifecycle filter.",
    )
    p_list.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")

    p_trans = skill_sub.add_parser("transition", help="Advance or revoke a Skill lifecycle state.")
    p_trans.add_argument("--db", required=True, help="Path to SQLite ledger database.")
    p_trans.add_argument("--id", required=True, dest="skill_id", help="Target skill ID.")
    p_trans.add_argument(
        "--to",
        required=True,
        dest="target_state",
        choices=["experimental", "verified", "revoked"],
        help="Target lifecycle state.",
    )
    p_trans.add_argument("--reason", default="", help="Transition or revocation reason.")
    p_trans.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")


def _add_memory_subparser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p_mem = subparsers.add_parser("memory", help="Manage vendor-neutral 3-layer AUDN memory.")
    mem_sub = p_mem.add_subparsers(dest="memory_action")

    layers = [layer.value for layer in MemoryLayer]

    p_put = mem_sub.add_parser("put", help="Upsert a memory entry via write-time AUDN.")
    p_put.add_argument("--db", required=True, help="Path to SQLite ledger database.")
    p_put.add_argument("--layer", required=True, choices=layers, help="Target memory layer.")
    p_put.add_argument("--key", required=True, dest="scope_key", help="Memory scope key.")
    p_put.add_argument("--content", required=True, help="Memory content.")
    p_put.add_argument("--source-ref", default="", help="Optional provenance reference.")
    p_put.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")

    p_list = mem_sub.add_parser("list", help="List memory entries.")
    p_list.add_argument("--db", required=True, help="Path to SQLite ledger database.")
    p_list.add_argument("--layer", default="", choices=["", *layers], help="Optional layer filter.")
    p_list.add_argument("--key", default="", dest="scope_key", help="Optional scope key filter.")
    p_list.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")

    p_search = mem_sub.add_parser("search", help="Search memory entries.")
    p_search.add_argument("--db", required=True, help="Path to SQLite ledger database.")
    p_search.add_argument("--query", default="", help="Search query text.")
    p_search.add_argument(
        "--layer", default="", choices=["", *layers], help="Optional layer filter."
    )
    p_search.add_argument("--limit", type=int, default=20, help="Maximum entries to return.")
    p_search.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")

    p_del = mem_sub.add_parser("delete", help="Delete a memory entry via AUDN.")
    p_del.add_argument("--db", required=True, help="Path to SQLite ledger database.")
    p_del.add_argument("--layer", required=True, choices=layers, help="Target memory layer.")
    p_del.add_argument("--key", required=True, dest="scope_key", help="Memory scope key.")
    p_del.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")


def _add_run_flow_subparser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p_flow = subparsers.add_parser(
        "run-flow",
        help="Run full M2 flow (Profile DAG -> PlanRevision -> Skill -> AUDN Memory -> Tier 2/3 -> Receipt).",
    )
    p_flow.add_argument("--workspace", required=True, help="Target workspace directory.")
    p_flow.add_argument("--db", required=True, help="Path to SQLite ledger database.")
    p_flow.add_argument("--receipt", required=True, help="Output path for VerifiableReceipt JSON.")
    p_flow.add_argument("--profile-id", default="", help="Persisted Profile ID in SQLite.")
    p_flow.add_argument("--profile-file", default="", help="Optional Profile JSON file path.")
    p_flow.add_argument("--staging-root", default="", help="Staging directory for isolated workspaces.")
    p_flow.add_argument(
        "--harness",
        default="script_harness",
        choices=["script_harness", "opencode", "dsh"],
        help="Worker harness adapter ID.",
    )
    p_flow.add_argument("--worker-family", default="claude", help="Worker model family label.")
    p_flow.add_argument("--reviewer-harness", default="", help="Optional heterogeneous Tier 3 reviewer harness.")
    p_flow.add_argument("--reviewer-family", default="", help="Optional heterogeneous Tier 3 reviewer model family.")
    p_flow.add_argument("--skill-id", default="", help="Optional persisted Skill ID to authorize & inject.")
    p_flow.add_argument("--skill-file", default="", help="Path to normalized SKILL.md matching --skill-id.")
    p_flow.add_argument("--replan-node", default="", help="Optional unstarted node ID to replan (v1 -> v2).")
    p_flow.add_argument("--replan-note", default="", help="Context note applied during replanning.")
    p_flow.add_argument("--memory-workspace-key", default="", help="Optional workspace_knowledge prefix filter.")
    p_flow.add_argument("--prompt", default="M2 profile flow execution", help="Goal prompt.")
    p_flow.add_argument("--output-file", default="agateon_flow_output.txt", help="Expected output artifact.")
    p_flow.add_argument(
        "--risk",
        default="high",
        choices=["low", "medium", "high"],
        help="Primary contract clause risk level (default: high).",
    )
    p_flow.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agateon",
        description="Agateon v1.0.0 — Goal-Driven, Verifiable Control Plane Above AI Harnesses",
    )
    parser.add_argument("--version", action="store_true", help="Print Agateon version and exit.")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")

    subparsers = parser.add_subparsers(dest="command")

    p_probe = subparsers.add_parser("probe", help="Run positive + 5-item negative OS sandbox probe.")
    p_probe.add_argument("--dir", dest="probe_dir", default="", help="Temporary probe directory.")
    p_probe.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")

    p_verify = subparsers.add_parser(
        "verify-receipt",
        help="Verify exported VerifiableReceipt JSON offline against SQLite ledger.",
    )
    p_verify.add_argument("--receipt", required=True, help="Path to receipt JSON file.")
    p_verify.add_argument("--db", required=True, help="Path to SQLite ledger database.")
    p_verify.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")

    p_run = subparsers.add_parser(
        "run-proto",
        help="Run a Prototype 1 vertical loop (isolate -> execute -> verify -> write-back -> receipt).",
    )
    p_run.add_argument("--workspace", required=True, help="Target workspace directory.")
    p_run.add_argument("--db", required=True, help="Path to SQLite ledger database.")
    p_run.add_argument("--receipt", required=True, help="Output path for VerifiableReceipt JSON.")
    p_run.add_argument("--staging-root", default="", help="Staging directory for isolated workspaces.")
    p_run.add_argument(
        "--harness",
        default="script_harness",
        choices=["script_harness", "opencode", "dsh"],
        help="Harness adapter to use (default: script_harness testing stub).",
    )
    p_run.add_argument("--prompt", default="Prototype 1 verification run", help="Task prompt.")
    p_run.add_argument("--output-file", default="agateon_proto_output.txt", help="Expected stub file.")
    p_run.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")

    _add_run_flow_subparser(subparsers)
    _add_profile_subparser(subparsers)
    _add_skill_subparser(subparsers)
    _add_memory_subparser(subparsers)

    return parser


def _cmd_probe(args: argparse.Namespace) -> int:
    backend = LinuxSandboxBackend()
    if args.probe_dir:
        probe_dir = Path(args.probe_dir)
        probe_dir.mkdir(parents=True, exist_ok=True)
        report = backend.probe(probe_dir)
    else:
        with tempfile.TemporaryDirectory(prefix="agateon-probe-") as td:
            report = backend.probe(Path(td))

    _emit(
        report.to_dict(),
        as_json=args.as_json,
        text=(
            f"sandbox={report.backend} status={report.status.value} "
            f"fs_isolated={report.fs_isolated} net_isolated={report.net_isolated}"
        ),
    )
    return 0 if report.status in {SandboxStatus.PASS, SandboxStatus.DEGRADED} else 1


def _cmd_verify_receipt(args: argparse.Namespace) -> int:
    ledger = SQLiteLedger(Path(args.db))
    result = verify_receipt_offline(Path(args.receipt), ledger)
    _emit(
        result.to_dict(),
        as_json=args.as_json,
        text=f"valid={result.valid} goal_id={result.receipt_goal_id} reasons={list(result.reasons)}",
    )
    return 0 if result.valid else 1


def _cmd_run_proto(args: argparse.Namespace) -> int:
    workspace = Path(args.workspace).resolve()
    db_path = Path(args.db).resolve()
    receipt_path = Path(args.receipt).resolve()
    staging_root = (
        Path(args.staging_root).resolve()
        if args.staging_root
        else db_path.parent / "sandboxes"
    )
    probe_dir = db_path.parent / "probe"
    probe_dir.mkdir(parents=True, exist_ok=True)

    registry = build_runtime_registry(
        db_path=db_path,
        staging_root=staging_root,
        script_writes={args.output_file: f"verified: {args.prompt}\n"},
    )
    sandbox_name = registry.list_names()["sandboxes"][0]
    isolator_kind = _detect_isolator_kind(workspace)

    clauses = (
        ContractClause(
            id="C1",
            text=f"Produce expected artifact {args.output_file}",
            provenance=ClauseProvenance.USER_EXPLICIT,
            risk=RiskLevel.MEDIUM,
            verifiable_by=("tier1:file-check",),
        ),
    )
    runner = PrototypeFlowRunner(registry)
    result = runner.run_goal_loop(
        goal_id=f"goal-{uuid.uuid4().hex[:8]}",
        prompt=args.prompt,
        source_dir=workspace,
        clauses=clauses,
        isolator_kind=isolator_kind,
        sandbox_name=sandbox_name,
        harness_id=args.harness,
        receipt_output_path=receipt_path,
        probe_dir=probe_dir,
        verifiers=(_FilePresenceVerifier(args.output_file, "C1"),),
        allow_network=(args.harness in {"opencode", "dsh"}),
    )

    _emit(
        result.to_dict(),
        as_json=args.as_json,
        text=(
            f"goal={result.goal_id} verdict={result.assurance.verdict.value} "
            f"write_back={result.write_back.applied} receipt={result.receipt_path}"
        ),
    )
    return 0 if result.assurance.verdict.value == "PASS" and result.write_back.applied else 1


def _cmd_run_flow(args: argparse.Namespace) -> int:
    workspace = Path(args.workspace).resolve()
    db_path = Path(args.db).resolve()
    receipt_path = Path(args.receipt).resolve()
    staging_root = (
        Path(args.staging_root).resolve()
        if args.staging_root
        else db_path.parent / "sandboxes"
    )
    probe_dir = db_path.parent / "probe"
    probe_dir.mkdir(parents=True, exist_ok=True)

    services = build_control_plane_services(
        db_path=db_path,
        staging_root=staging_root,
        script_writes={args.output_file: f"flow-verified: {args.prompt}\n"},
    )
    try:
        # 1. Load & validate 6-element Profile -> expand PlanRevision v1 DAG
        if args.profile_file:
            raw_prof = json.loads(Path(args.profile_file).read_text(encoding="utf-8"))
            profile = Profile.from_dict(raw_prof)
        elif args.profile_id:
            loaded = services.storage.get_profile(args.profile_id)
            if loaded is None:
                return _emit_error(f"Unknown profile_id: {args.profile_id}", as_json=args.as_json)
            profile = loaded
        else:
            return _emit_error("Provide either --profile-id or --profile-file", as_json=args.as_json)

        goal_id = f"goal-{uuid.uuid4().hex[:8]}"
        expanded = services.profile_engine.expand_plan_v1(
            profile, goal_id=goal_id, storage=services.storage
        )
        active_revision = expanded.revision
        active_batches = expanded.batches

        # 2. Optional dynamic PlanRevision replanning (v1 -> v2)
        if args.replan_node:
            replan_outcome = services.planner.apply_change(
                active_revision,
                PlanChangeRequest(
                    kind=ChangeBoundaryKind.CONTEXT_UPDATE,
                    reason=args.replan_note or "CLI flow context update",
                    node_patches=(
                        NodePatch(
                            node_id=args.replan_node,
                            context_notes=args.replan_note or "Updated via run-flow",
                        ),
                    ),
                ),
                current_units=expanded.work_units,
                storage=services.storage,
            )
            if replan_outcome.applied and replan_outcome.revision is not None:
                active_revision = replan_outcome.revision
                active_batches = replan_outcome.batches

        # 3. Optional Skill authorization via persisted 4-state lifecycle
        skills_to_inject: list[tuple[SkillPackage, Path]] = []
        if args.skill_id:
            if not args.skill_file:
                return _emit_error("--skill-file is required with --skill-id", as_json=args.as_json)
            skill_path = Path(args.skill_file).resolve()
            pkg, _digest = services.skill_lifecycle.authorize_for_execution(
                args.skill_id,
                skill_path,
                sandbox_status=SandboxStatus.PASS,
            )
            skills_to_inject.append((pkg, skill_path))

        # 4. Vendor-neutral 3-layer AUDN memory retrieval
        mem_bundle = services.memory_manager.build_harness_context_bundle(
            harness_id=args.harness,
            workspace_key=args.memory_workspace_key or None,
        )
        enriched_prompt = (
            f"{args.prompt}\n\n{mem_bundle.rendered_markdown}"
            if mem_bundle.entries
            else args.prompt
        )

        # 5. Execute isolated vertical loop with optional Tier 3 / single-harness Tier 2 review
        sandbox_name = services.registry.list_names()["sandboxes"][0]
        isolator_kind = _detect_isolator_kind(workspace)
        reviewers: list[ReviewerIdentity] = [
            ReviewerIdentity(harness_id=args.harness, model_family=args.worker_family)
        ]
        if args.reviewer_harness:
            reviewers.append(
                ReviewerIdentity(
                    harness_id=args.reviewer_harness,
                    model_family=args.reviewer_family,
                )
            )

        clauses = (
            ContractClause(
                id="C1",
                text=f"Produce expected artifact {args.output_file}",
                provenance=ClauseProvenance.USER_EXPLICIT,
                risk=RiskLevel(args.risk),
                verifiable_by=("tier1:file-check",),
            ),
        )
        run_res = services.flow_runner.run_goal_loop(
            goal_id=goal_id,
            prompt=enriched_prompt,
            source_dir=workspace,
            clauses=clauses,
            isolator_kind=isolator_kind,
            sandbox_name=sandbox_name,
            harness_id=args.harness,
            receipt_output_path=receipt_path,
            probe_dir=probe_dir,
            skills=skills_to_inject,
            verifiers=(_FilePresenceVerifier(args.output_file, "C1"),),
            allow_network=(args.harness in {"opencode", "dsh"}),
            enable_tiered_review=True,
            worker_model_family=args.worker_family,
            available_reviewers=reviewers,
            revision_count=active_revision.version,
        )

        # 6. Persist post-run workspace knowledge via AUDN & verify receipt offline
        audn_res = services.memory_manager.put(
            MemoryLayer.WORKSPACE_KNOWLEDGE,
            f"flow/{profile.profile_id}/last_verdict",
            f"verdict={run_res.assurance.verdict.value} output={args.output_file}",
            source_ref=f"goal:{goal_id}",
            goal_id=goal_id,
        )
        offline_check = verify_receipt_offline(receipt_path, services.storage)

        payload = {
            "ok": run_res.assurance.verdict.value == "PASS"
            and run_res.write_back.applied
            and offline_check.valid,
            "goal_id": goal_id,
            "profile_id": profile.profile_id,
            "plan_revision_version": active_revision.version,
            "batches_count": len(active_batches),
            "skill_ids": [pkg.skill_id for pkg, _ in skills_to_inject],
            "memory_entries_loaded": len(mem_bundle.entries),
            "post_run_memory_action": audn_res.action.value,
            "review_tier": run_res.assurance.record.tier,
            "degraded_from_tier3": (
                run_res.review_outcome.selection.degraded_from_tier3
                if run_res.review_outcome is not None
                else False
            ),
            "verdict": run_res.assurance.verdict.value,
            "write_back_applied": run_res.write_back.applied,
            "receipt_path": str(run_res.receipt_path),
            "offline_verified": offline_check.valid,
            "run": run_res.to_dict(),
        }
        _emit(
            payload,
            as_json=args.as_json,
            text=(
                f"goal={goal_id} profile={profile.profile_id} rev=v{active_revision.version} "
                f"tier={payload['review_tier']} verdict={payload['verdict']} "
                f"offline_verified={offline_check.valid}"
            ),
        )
        return 0 if payload["ok"] else 1
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return _emit_error(str(exc), as_json=args.as_json)


def _cmd_profile(args: argparse.Namespace) -> int:
    action = getattr(args, "profile_action", None)
    if not action:
        return _emit_error("Missing profile subcommand (register|validate|list)", as_json=args.as_json)

    services = build_control_plane_services(db_path=Path(args.db).resolve())
    try:
        if action in {"register", "validate"}:
            raw = json.loads(Path(args.file).read_text(encoding="utf-8"))
            profile = Profile.from_dict(raw)
            nodes = services.profile_engine.validate(profile)
            if action == "register":
                services.storage.save_profile(profile)
            payload = {
                "ok": True,
                "action": action,
                "profile": profile.to_dict(),
                "node_count": len(nodes),
            }
            _emit(
                payload,
                as_json=args.as_json,
                text=f"profile={profile.profile_id} action={action} nodes={len(nodes)}",
            )
            return 0

        if action == "list":
            state = SkillLifecycle(args.state) if args.state else None
            items = services.storage.list_profiles(lifecycle_state=state)
            payload = {"ok": True, "count": len(items), "profiles": [p.to_dict() for p in items]}
            _emit(payload, as_json=args.as_json, text=f"profiles={len(items)}")
            return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return _emit_error(str(exc), as_json=args.as_json)

    return _emit_error(f"Unknown profile action: {action}", as_json=args.as_json)


def _cmd_skill(args: argparse.Namespace) -> int:
    action = getattr(args, "skill_action", None)
    if not action:
        return _emit_error("Missing skill subcommand (register|list|transition)", as_json=args.as_json)

    services = build_control_plane_services(db_path=Path(args.db).resolve())
    try:
        if action == "register":
            raw_content = Path(args.file).read_text(encoding="utf-8")
            pkg, remediation = services.skill_lifecycle.register_skill(
                skill_id=args.skill_id,
                name=args.name,
                source_uri=args.source_uri,
                pinned_version=args.pinned_version,
                raw_content=raw_content,
                description=args.description,
            )
            payload = {
                "ok": True,
                "skill": pkg.to_dict(),
                "scan_report": remediation.scan_report.to_dict(),
            }
            _emit(
                payload,
                as_json=args.as_json,
                text=f"skill={pkg.skill_id} state={pkg.lifecycle_state.value} sha256={pkg.sha256[:12]}",
            )
            return 0

        if action == "list":
            state = SkillLifecycle(args.state) if args.state else None
            items = services.skill_lifecycle.list_skills(lifecycle_state=state)
            payload = {"ok": True, "count": len(items), "skills": [s.to_dict() for s in items]}
            _emit(payload, as_json=args.as_json, text=f"skills={len(items)}")
            return 0

        if action == "transition":
            target = SkillLifecycle(args.target_state)
            if target == SkillLifecycle.EXPERIMENTAL:
                updated = services.skill_lifecycle.promote_to_experimental(
                    args.skill_id, reason=args.reason or "cli_promote"
                )
            elif target == SkillLifecycle.VERIFIED:
                updated = services.skill_lifecycle.promote_to_verified(
                    args.skill_id, reason=args.reason or "cli_verify"
                )
            else:
                updated = services.skill_lifecycle.revoke(args.skill_id, reason=args.reason)
            payload = {"ok": True, "skill": updated.to_dict()}
            _emit(
                payload,
                as_json=args.as_json,
                text=f"skill={updated.skill_id} state={updated.lifecycle_state.value}",
            )
            return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return _emit_error(str(exc), as_json=args.as_json)

    return _emit_error(f"Unknown skill action: {action}", as_json=args.as_json)


def _cmd_memory(args: argparse.Namespace) -> int:
    action = getattr(args, "memory_action", None)
    if not action:
        return _emit_error(
            "Missing memory subcommand (put|list|search|delete)", as_json=args.as_json
        )

    services = build_control_plane_services(db_path=Path(args.db).resolve())
    try:
        if action == "put":
            res = services.memory_manager.put(
                MemoryLayer(args.layer),
                args.scope_key,
                args.content,
                source_ref=args.source_ref,
            )
            payload = {"ok": True, "result": res.to_dict()}
            _emit(
                payload,
                as_json=args.as_json,
                text=f"action={res.action.value} key={args.scope_key}",
            )
            return 0

        if action == "list":
            layer = MemoryLayer(args.layer) if args.layer else None
            scope_key = args.scope_key or None
            entries = services.memory_manager.list_entries(layer=layer, scope_key=scope_key)
            payload = {
                "ok": True,
                "count": len(entries),
                "entries": [_memory_entry_dict(e) for e in entries],
            }
            _emit(payload, as_json=args.as_json, text=f"memories={len(entries)}")
            return 0

        if action == "search":
            layers = (MemoryLayer(args.layer),) if args.layer else None
            entries = services.memory_manager.search(args.query, layers=layers, limit=args.limit)
            payload = {
                "ok": True,
                "count": len(entries),
                "entries": [_memory_entry_dict(e) for e in entries],
            }
            _emit(payload, as_json=args.as_json, text=f"matches={len(entries)}")
            return 0

        if action == "delete":
            res = services.memory_manager.delete(MemoryLayer(args.layer), args.scope_key)
            payload = {"ok": True, "result": res.to_dict()}
            _emit(
                payload,
                as_json=args.as_json,
                text=f"action={res.action.value} key={args.scope_key}",
            )
            return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return _emit_error(str(exc), as_json=args.as_json)

    return _emit_error(f"Unknown memory action: {action}", as_json=args.as_json)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.version:
        if args.as_json:
            print(json.dumps({"name": "agateon", "version": __version__}))
        else:
            print(f"agateon {__version__}")
        return 0
    if args.command == "probe":
        return _cmd_probe(args)
    if args.command == "verify-receipt":
        return _cmd_verify_receipt(args)
    if args.command == "run-proto":
        return _cmd_run_proto(args)
    if args.command == "run-flow":
        return _cmd_run_flow(args)
    if args.command == "profile":
        return _cmd_profile(args)
    if args.command == "skill":
        return _cmd_skill(args)
    if args.command == "memory":
        return _cmd_memory(args)
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
