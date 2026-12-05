"""Agateon v1.0.0 CLI entrypoint (`probe`, `verify-receipt`, `run-proto`, `--version`)."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import uuid
from pathlib import Path

from agateon import __version__
from agateon.cli.composition import build_runtime_registry
from agateon.control.flow import PrototypeFlowRunner, verify_receipt_offline
from agateon.domain.models import (
    ClauseProvenance,
    ContractClause,
    Evidence,
    IsolatedWorkspace,
    OutcomeContract,
    RiskLevel,
    SandboxStatus,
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
        choices=["script_harness", "opencode"],
        help="Harness adapter to use (default: script_harness testing stub).",
    )
    p_run.add_argument("--prompt", default="Prototype 1 verification run", help="Task prompt.")
    p_run.add_argument("--output-file", default="agateon_proto_output.txt", help="Expected stub file.")
    p_run.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")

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

    if args.as_json:
        print(json.dumps(report.to_dict(), ensure_ascii=False))
    else:
        print(
            f"sandbox={report.backend} status={report.status.value} "
            f"fs_isolated={report.fs_isolated} net_isolated={report.net_isolated}"
        )
    return 0 if report.status in {SandboxStatus.PASS, SandboxStatus.DEGRADED} else 1


def _cmd_verify_receipt(args: argparse.Namespace) -> int:
    ledger = SQLiteLedger(Path(args.db))
    result = verify_receipt_offline(Path(args.receipt), ledger)
    if args.as_json:
        print(json.dumps(result.to_dict(), ensure_ascii=False))
    else:
        print(f"valid={result.valid} goal_id={result.receipt_goal_id} reasons={list(result.reasons)}")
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
        allow_network=(args.harness == "opencode"),
    )

    if args.as_json:
        print(json.dumps(result.to_dict(), ensure_ascii=False))
    else:
        print(
            f"goal={result.goal_id} verdict={result.assurance.verdict.value} "
            f"write_back={result.write_back.applied} receipt={result.receipt_path}"
        )
    return 0 if result.assurance.verdict.value == "PASS" and result.write_back.applied else 1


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
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
