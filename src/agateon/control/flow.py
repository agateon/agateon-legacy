"""End-to-end Prototype 1 & M2 tiered-assurance vertical flow orchestrator and offline receipt verifier.

Strict hexagonal boundary:
- Only imports stdlib, `agateon.domain`, `agateon.plugins`, and sibling `agateon.control` modules.
- Never imports `agateon.storage`, `agateon.isolation`, or `agateon.adapters`.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agateon.control.assurance import (
    AssuranceEngine,
    GoalAssuranceReport,
    ReviewDefect,
    ReviewerIdentity,
    TieredReviewOutcome,
)
from agateon.control.contract import ContractManager
from agateon.control.skills import SkillInjectionManifest, SkillProvisioner
from agateon.domain.models import (
    Artifact,
    AttemptRequest,
    CmdStreamEvent,
    ContractClause,
    Evidence,
    OutcomeContract,
    RiskLevel,
    SandboxPolicy,
    SandboxProbeReport,
    SandboxStatus,
    SkillPackage,
    Verdict,
    VerifiableReceipt,
    WorkspaceDiff,
    WriteBackResult,
)
from agateon.plugins.protocols import GateStoragePort, Verifier
from agateon.plugins.registry import ExtensionRegistry


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class SandboxEnforcementError(RuntimeError):
    """Raised when OS sandbox probe fails or blocks execution (never falls back to bare host)."""


@dataclass(frozen=True, slots=True)
class ReceiptVerificationResult:
    """Offline verification result for an exported VerifiableReceipt + SQLite ledger."""

    valid: bool
    ledger_chain_valid: bool
    head_hash_matched: bool
    artifact_hash_matched: bool
    receipt_goal_id: str
    reasons: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "ledger_chain_valid": self.ledger_chain_valid,
            "head_hash_matched": self.head_hash_matched,
            "artifact_hash_matched": self.artifact_hash_matched,
            "receipt_goal_id": self.receipt_goal_id,
            "reasons": list(self.reasons),
        }


@dataclass(frozen=True, slots=True)
class PrototypeRunResult:
    """Complete result of one vertical execution loop."""

    goal_id: str
    contract: OutcomeContract
    probe_report: SandboxProbeReport
    diff: WorkspaceDiff
    assurance: GoalAssuranceReport
    write_back: WriteBackResult
    receipt: VerifiableReceipt
    receipt_path: str
    receipt_artifact: Artifact
    events_parsed: tuple[CmdStreamEvent, ...]
    harness_exit_code: int
    review_outcome: TieredReviewOutcome | None = None

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "goal_id": self.goal_id,
            "contract_version": self.contract.version,
            "contract_hash": self.contract.content_hash,
            "sandbox_backend": self.probe_report.backend,
            "sandbox_status": self.probe_report.status.value,
            "verdict": self.assurance.verdict.value,
            "write_back_applied": self.write_back.applied,
            "diff": {
                "added": list(self.diff.added),
                "modified": list(self.diff.modified),
                "deleted": list(self.diff.deleted),
            },
            "receipt_path": self.receipt_path,
            "receipt_artifact_id": self.receipt_artifact.artifact_id,
            "ledger_head_hash": self.receipt.ledger_head_hash,
            "event_count": self.receipt.event_count,
            "harness_exit_code": self.harness_exit_code,
        }
        if self.review_outcome is not None:
            data["review_outcome"] = self.review_outcome.to_dict()
        return data


def verify_receipt_offline(
    receipt_path: Path,
    storage: GateStoragePort,
) -> ReceiptVerificationResult:
    """Verify an exported VerifiableReceipt JSON offline against the SHA-256 ledger."""
    reasons: list[str] = []
    if not receipt_path.is_file():
        return ReceiptVerificationResult(
            valid=False,
            ledger_chain_valid=False,
            head_hash_matched=False,
            artifact_hash_matched=False,
            receipt_goal_id="",
            reasons=(f"Receipt file not found: {receipt_path}",),
        )

    raw_bytes = receipt_path.read_bytes()
    actual_file_sha = _sha256_bytes(raw_bytes)
    try:
        receipt = VerifiableReceipt.from_dict(json.loads(raw_bytes.decode("utf-8")))
    except (ValueError, KeyError, TypeError) as exc:
        return ReceiptVerificationResult(
            valid=False,
            ledger_chain_valid=False,
            head_hash_matched=False,
            artifact_hash_matched=False,
            receipt_goal_id="",
            reasons=(f"Invalid receipt JSON schema: {exc}",),
        )

    ledger_ok = storage.verify_ledger_chain()
    if not ledger_ok:
        reasons.append("SQLite ledger SHA-256 hash chain verification failed (tampering detected)")

    events = storage.list_events()
    head_matched = False
    for ev in events:
        if ev.event_hash == receipt.ledger_head_hash and ev.seq == receipt.event_count:
            head_matched = True
            break
    if not head_matched:
        reasons.append(
            f"Receipt ledger_head_hash={receipt.ledger_head_hash} / "
            f"event_count={receipt.event_count} does not match ledger chain"
        )

    artifacts = storage.list_artifacts(receipt.goal_id)
    receipt_artifacts = [a for a in artifacts if a.kind == "receipt"]
    artifact_matched = any(a.sha256 == actual_file_sha for a in receipt_artifacts)
    if not artifact_matched:
        reasons.append("Receipt file SHA-256 does not match any registered kind=receipt Artifact")

    valid = ledger_ok and head_matched and artifact_matched
    return ReceiptVerificationResult(
        valid=valid,
        ledger_chain_valid=ledger_ok,
        head_hash_matched=head_matched,
        artifact_hash_matched=artifact_matched,
        receipt_goal_id=receipt.goal_id,
        reasons=tuple(reasons),
    )


class PrototypeFlowRunner:
    """Orchestrates the full vertical loop purely via Registry Ports."""

    def __init__(
        self,
        registry: ExtensionRegistry,
        *,
        contract_manager: ContractManager | None = None,
        assurance_engine: AssuranceEngine | None = None,
        skill_provisioner: SkillProvisioner | None = None,
    ) -> None:
        self._registry = registry
        self._contracts = contract_manager or ContractManager()
        self._assurance = assurance_engine or AssuranceEngine()
        self._skills = skill_provisioner or SkillProvisioner()

    def run_goal_loop(
        self,
        *,
        goal_id: str,
        prompt: str,
        source_dir: Path,
        clauses: Sequence[ContractClause],
        isolator_kind: str,
        sandbox_name: str,
        harness_id: str,
        receipt_output_path: Path,
        probe_dir: Path,
        skills: Sequence[tuple[SkillPackage, Path]] = (),
        verifiers: Sequence[Verifier] = (),
        extra_evidence: Sequence[Evidence] = (),
        allow_network: bool = False,
        allow_degraded_no_sandbox: bool = False,
        minimal_credential_mounts: Sequence[str] = (),
        minimal_env: dict[str, str] | None = None,
        timeout_seconds: float = 30.0,
        enable_tiered_review: bool = False,
        worker_model_family: str = "",
        available_reviewers: Sequence[ReviewerIdentity] = (),
        review_defects: Sequence[ReviewDefect] | None = None,
        review_usage: Mapping[str, Any] | None = None,
        revision_count: int = 1,
    ) -> PrototypeRunResult:
        """Execute: isolate -> inject skills -> sandboxed harness -> verify -> strip & write-back -> receipt."""
        storage = self._registry.get_storage()
        if not isinstance(storage, GateStoragePort):
            raise TypeError("Configured StoragePort must implement GateStoragePort")

        sandbox = self._registry.get_sandbox(sandbox_name)
        isolator = self._registry.get_isolator(isolator_kind)
        harness = self._registry.get_adapter(harness_id)

        # 1. Create immutable v1 OutcomeContract
        contract = self._contracts.create_initial_contract(
            goal_id,
            clauses,
            approved_by="human-cli",
            storage=storage,
        )

        # 2. Run OS sandbox probe
        probe_report = sandbox.probe(probe_dir)
        storage.append_event(
            goal_id,
            "sandbox_probed",
            {
                "backend": probe_report.backend,
                "status": probe_report.status.value,
                "fs_isolated": probe_report.fs_isolated,
                "net_isolated": probe_report.net_isolated,
            },
        )

        # Hard sandbox enforcement: NEVER fall back to unsandboxed host execution on FAIL/BLOCKED.
        has_high_risk_clause = any(c.risk == RiskLevel.HIGH for c in contract.clauses)
        has_script_skill = any(
            bool(skill.declared_permissions.get("scripts", False)) for skill, _ in skills
        )
        block_reason = ""
        if probe_report.status in {SandboxStatus.FAIL, SandboxStatus.BLOCKED}:
            block_reason = (
                f"OS sandbox probe returned {probe_report.status.value} "
                f"(backend={probe_report.backend}); refusing unsandboxed execution."
            )
        elif probe_report.status == SandboxStatus.DEGRADED and (
            has_high_risk_clause or has_script_skill
        ):
            block_reason = (
                f"OS sandbox is DEGRADED (backend={probe_report.backend}); "
                "high-risk clauses or script skills are BLOCKED."
            )
        elif probe_report.backend == "none" and not allow_degraded_no_sandbox:
            block_reason = (
                "No OS sandbox backend available (backend=none) and "
                "allow_degraded_no_sandbox is False; refusing unsandboxed execution."
            )

        if block_reason:
            storage.append_event(
                goal_id,
                "sandbox_execution_blocked",
                {
                    "backend": probe_report.backend,
                    "status": probe_report.status.value,
                    "reason": block_reason,
                },
            )
            raise SandboxEnforcementError(block_reason)

        run_id = f"run-{uuid.uuid4().hex[:10]}"
        ws = isolator.prepare(source_dir, run_id)
        manifest: SkillInjectionManifest | None = None
        events_parsed: list[CmdStreamEvent] = []
        harness_rc = -1

        try:
            # 3. Verify and inject skills into isolated workspace `.agents/skills/`
            if skills:
                manifest = self._skills.inject_into_workspace(
                    ws,
                    skills,
                    sandbox_status=probe_report.status,
                )
                storage.append_event(
                    goal_id,
                    "skills_injected",
                    {
                        "skill_ids": list(manifest.injected_skill_ids),
                        "hashes": list(manifest.injected_hashes),
                    },
                )

            # 4. Build Harness command and run inside OS sandbox
            cmd = harness.build_command(
                AttemptRequest(prompt=prompt, working_dir=ws.working_dir, tier="standard")
            )
            ro_paths: list[str] = [str(Path(ws.source_dir).resolve())]
            for key in ("main_git_dir", "worktree_git_file"):
                val = ws.metadata.get(key)
                if val:
                    ro_paths.append(str(val))

            cred_mounts: list[str] = list(minimal_credential_mounts)
            if not cred_mounts:
                mount_fn = getattr(harness, "minimal_runtime_mounts", None) or getattr(
                    harness, "minimal_credential_mounts", None
                )
                if callable(mount_fn):
                    cred_mounts.extend(mount_fn())

            policy = SandboxPolicy(
                writable_dir=ws.working_dir,
                allow_network=allow_network,
                readonly_paths=tuple(dict.fromkeys(ro_paths)),
                minimal_env=dict(minimal_env or {}),
                minimal_credential_mounts=tuple(dict.fromkeys(cred_mounts)),
                hide_host_home=True,
            )
            wrapped_cmd = (
                cmd
                if probe_report.backend == "none" and allow_degraded_no_sandbox
                else sandbox.wrap_command(cmd, policy)
            )
            proc = subprocess.run(
                wrapped_cmd,
                cwd=ws.working_dir,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                check=False,
            )
            harness_rc = proc.returncode
            for line in proc.stdout.splitlines():
                ev = harness.parse_stream_line(line)
                if ev is not None:
                    events_parsed.append(ev)

            storage.append_event(
                goal_id,
                "attempt_executed",
                {
                    "harness_id": harness.harness_id,
                    "exit_code": harness_rc,
                    "event_count": len(events_parsed),
                },
            )

            # 5. Strip injected skills before diffing and verification
            strip_paths = list(manifest.strip_paths) if manifest else []
            if manifest is not None:
                self._skills.strip_injected_skills(ws, manifest)

            diff = isolator.diff_summary(ws)

            # 6. Collect Tier 1 verifier Evidence + optional Tier 2/3 review and adjudicate Goal
            evidence_list: list[Evidence] = []
            for verifier in verifiers:
                evidence_list.append(verifier.run(ws, contract))
            evidence_list.extend(extra_evidence)

            review_outcome: TieredReviewOutcome | None = None
            adjudication_tier = 1
            worker_id: ReviewerIdentity | None = None
            reviewer_id: ReviewerIdentity | None = None

            if enable_tiered_review or review_defects is not None or available_reviewers:
                worker_id = ReviewerIdentity(
                    harness_id=harness.harness_id,
                    model_family=worker_model_family,
                )
                selection = self._assurance.select_review_tier(
                    contract,
                    worker=worker_id,
                    available_reviewers=available_reviewers,
                )
                review_outcome = self._assurance.evaluate_review_defects(
                    selection,
                    defects=tuple(review_defects or ()),
                    scope_covered=contract.clause_ids(),
                    usage=review_usage,
                    revision_count=revision_count,
                )
                evidence_list.append(review_outcome.evidence)
                adjudication_tier = selection.selected_tier
                reviewer_id = selection.reviewer
                storage.append_event(
                    goal_id,
                    "tiered_review_completed",
                    review_outcome.to_dict(),
                )

            assurance = self._assurance.adjudicate_goal(
                contract,
                evidence_list,
                tier=adjudication_tier,
                storage=storage,
                worker=worker_id,
                reviewer=reviewer_id,
            )

            # 7. Controlled out-of-sandbox write-back ONLY on PASS
            if assurance.verdict == Verdict.PASS and harness_rc == 0:
                write_back = isolator.write_back(ws, strip_paths=strip_paths)
            else:
                write_back = WriteBackResult(
                    applied=False,
                    message=f"Skipped write-back: verdict={assurance.verdict.value}, rc={harness_rc}",
                )

            storage.append_event(
                goal_id,
                "write_back_completed",
                {
                    "applied": write_back.applied,
                    "conflict_files": list(write_back.conflict_files),
                    "message": write_back.message,
                },
            )

            # 8. Export VerifiableReceipt anchored by current ledger head hash & register Artifact
            ledger_events = storage.list_events()
            head_hash = ledger_events[-1].event_hash if ledger_events else ("0" * 64)
            event_count = ledger_events[-1].seq if ledger_events else 0

            follow_ups = review_outcome.receipt_notes() if review_outcome is not None else ()

            receipt = VerifiableReceipt(
                receipt_version=1,
                goal_id=goal_id,
                contract_version=contract.version,
                contract_hash=contract.content_hash,
                verdict=assurance.verdict,
                clause_results=tuple(
                    {"id": cid, "status": st} for cid, st in assurance.clause_statuses.items()
                ),
                unconfirmed_assumptions=assurance.high_risk_unconfirmed,
                diff_summary={
                    "added": len(diff.added),
                    "modified": len(diff.modified),
                    "deleted": len(diff.deleted),
                },
                artifact_ids=(),
                follow_up_proposals=follow_ups,
                ledger_head_hash=head_hash,
                event_count=event_count,
            )

            receipt_output_path.parent.mkdir(parents=True, exist_ok=True)
            receipt_bytes = (
                json.dumps(receipt.to_dict(), indent=2, ensure_ascii=False) + "\n"
            ).encode("utf-8")
            receipt_output_path.write_bytes(receipt_bytes)

            artifact_meta: dict[str, Any] = {
                "verdict": receipt.verdict.value,
                "ledger_head_hash": head_hash,
                "event_count": event_count,
                "assurance_tier": assurance.record.tier,
            }
            if review_outcome is not None:
                artifact_meta["review_outcome"] = review_outcome.to_dict()

            receipt_artifact = Artifact(
                artifact_id=f"art-{uuid.uuid4().hex[:12]}",
                goal_id=goal_id,
                kind="receipt",
                media_type="application/json",
                path_or_uri=str(receipt_output_path.resolve()),
                sha256=_sha256_bytes(receipt_bytes),
                metadata=artifact_meta,
                created_at=_utc_now_iso(),
            )
            storage.save_artifact(receipt_artifact)

            return PrototypeRunResult(
                goal_id=goal_id,
                contract=contract,
                probe_report=probe_report,
                diff=diff,
                assurance=assurance,
                write_back=write_back,
                receipt=receipt,
                receipt_path=str(receipt_output_path.resolve()),
                receipt_artifact=receipt_artifact,
                events_parsed=tuple(events_parsed),
                harness_exit_code=harness_rc,
                review_outcome=review_outcome,
            )
        finally:
            isolator.cleanup(ws)
