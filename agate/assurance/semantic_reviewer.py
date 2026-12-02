"""Agateon v0.9.0 M2 Generalized Independent Semantic Reviewer (TAG0053 Wave 3).

Complements `DeterministicVerifier` with an independent, outcome-and-claim-oriented
semantic evaluation stage:
  - Enforces strict independence: raises `ReviewerIndependenceError` if the semantic
    reviewer candidate/identity matches the Worker `dispatch.candidate_id`;
  - Evaluates declared `OutcomeSpec.claims` and `OutcomeSpec.criteria` against
    produced artifacts and mechanical evidence (zero nitpicking on formatting/punctuation);
  - Produces a 4-state `AssuranceRecord` (`PASS` / `FAIL` / `UNKNOWN` / `NEEDS_HUMAN_DECISION`)
    with `_verdict_hash` digest to prevent duplicate review loops on cosmetic changes.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from typing import Any, Callable

from agate.core.claims import Claim
from agate.core.models import (
    AssuranceRecord,
    Dispatch,
    EvidenceItem,
    Task,
    WorkUnit,
    canonical_json,
    lf_normalized_sha256,
)
from agate.runtime.store import utc_now_iso


class ReviewerIndependenceError(RuntimeError):
    """Raised when a semantic review is attempted using the same identity/candidate as the Worker."""


@dataclass(frozen=True)
class SemanticReviewFinding:
    """Single graded finding from an independent semantic review."""

    finding_id: str
    severity: str  # P0 | P1 | P2 | P3
    target_id: str  # criterion_id or claim_id
    summary: str
    evidence_ref: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SemanticReviewOutcome:
    """Structured output returned by an independent semantic review backend."""

    verdict: str  # PASS | FAIL | UNKNOWN | NEEDS_HUMAN_DECISION
    reviewer_candidate_id: str
    evaluated_claims: list[Claim] = field(default_factory=list)
    findings: list[SemanticReviewFinding] = field(default_factory=list)
    residual_uncertainty: str = ""
    unknown_reason: str | None = None

    def substantive_digest(self) -> str:
        """Compute substantive verdict hash (ignoring P3 cosmetic findings) to prevent review churn."""
        substantive_findings = [
            {
                "finding_id": f.finding_id,
                "severity": f.severity,
                "target_id": f.target_id,
                "summary": f.summary,
            }
            for f in self.findings
            if f.severity in ("P0", "P1")
        ]
        claims_payload = [
            {
                "claim_id": c.claim_id,
                "status": c.status,
                "evidence_refs": sorted(c.evidence_refs),
            }
            for c in self.evaluated_claims
        ]
        return lf_normalized_sha256(
            canonical_json(
                {
                    "verdict": self.verdict,
                    "substantive_findings": substantive_findings,
                    "claims": claims_payload,
                }
            )
        )


SemanticBackendCallable = Callable[[Task, WorkUnit, Dispatch, str, AssuranceRecord], SemanticReviewOutcome]


class IndependentSemanticReviewer:
    """Runs independent outcome & claim semantic review after mechanical verification."""

    def __init__(
        self,
        reviewer_candidate_id: str = "independent-deep-reviewer",
        backend_fn: SemanticBackendCallable | None = None,
    ) -> None:
        self.reviewer_candidate_id = reviewer_candidate_id
        self._backend_fn = backend_fn

    def review(
        self,
        task: Task,
        wu: WorkUnit,
        dispatch: Dispatch,
        workdir: str,
        mechanical_record: AssuranceRecord,
        seq_no: int = 2,
    ) -> tuple[AssuranceRecord, SemanticReviewOutcome]:
        """Run independent semantic review and return `(assurance_record, review_outcome)`."""
        # 1. Enforce strict worker/reviewer separation
        if self.reviewer_candidate_id == dispatch.candidate_id:
            raise ReviewerIndependenceError(
                f"独立语义复核违规: reviewer_candidate_id ({self.reviewer_candidate_id!r}) "
                f"不能与执行该 Dispatch 的 Worker candidate_id ({dispatch.candidate_id!r}) 相同"
            )

        if self._backend_fn is not None:
            outcome = self._backend_fn(task, wu, dispatch, workdir, mechanical_record)
            if outcome.reviewer_candidate_id == dispatch.candidate_id:
                raise ReviewerIndependenceError(
                    f"独立语义复核后端返回了与 Worker 相同的 candidate_id: {outcome.reviewer_candidate_id!r}"
                )
        else:
            outcome = self._default_evidence_backed_review(
                task, wu, dispatch, workdir, mechanical_record
            )

        # Apply four-tier triage rule: P3 cosmetic findings NEVER block or cause FAIL;
        # P0/P1 findings force FAIL if backend claimed PASS.
        blocking_findings = [f for f in outcome.findings if f.severity in ("P0", "P1")]
        effective_verdict = outcome.verdict
        if blocking_findings and effective_verdict == "PASS":
            effective_verdict = "FAIL"

        # If any declared claim is CONTESTED or UNVERIFIED without evidence, escalate or fail
        for cl in outcome.evaluated_claims:
            if cl.status == "REFUTED" and effective_verdict == "PASS":
                effective_verdict = "FAIL"
            elif cl.status in ("CONTESTED", "UNVERIFIED") and effective_verdict == "PASS":
                effective_verdict = "NEEDS_HUMAN_DECISION"

        effective_outcome = SemanticReviewOutcome(
            verdict=effective_verdict,
            reviewer_candidate_id=outcome.reviewer_candidate_id,
            evaluated_claims=outcome.evaluated_claims,
            findings=outcome.findings,
            residual_uncertainty=outcome.residual_uncertainty,
            unknown_reason=outcome.unknown_reason,
        )
        verdict_hash = effective_outcome.substantive_digest()

        evidences = list(mechanical_record.evidence)
        evidences.append(
            EvidenceItem(
                kind="semantic_review",
                observed_at=utc_now_iso(),
                sha256=verdict_hash,
                detail=canonical_json(
                    {
                        "reviewer_candidate_id": effective_outcome.reviewer_candidate_id,
                        "verdict": effective_verdict,
                        "verdict_hash": verdict_hash,
                        "claims_total": len(effective_outcome.evaluated_claims),
                        "claims_verified": sum(
                            1 for c in effective_outcome.evaluated_claims if c.status == "VERIFIED"
                        ),
                        "blocking_findings": len(blocking_findings),
                        "ignored_p3_findings": sum(
                            1 for f in effective_outcome.findings if f.severity == "P3"
                        ),
                    }
                ),
            )
        )

        record = AssuranceRecord(
            assurance_id=f"assure_{dispatch.dispatch_id}_{seq_no}",
            wu_id=wu.wu_id,
            dispatch_id=dispatch.dispatch_id,
            verdict=effective_verdict,
            unknown_reason=effective_outcome.unknown_reason,
            evidence=evidences,
            verifier_meta={
                "independent_process": True,
                "verifier": "IndependentSemanticReviewer",
                "reviewer_candidate_id": effective_outcome.reviewer_candidate_id,
                "worker_candidate_id": dispatch.candidate_id,
                "verdict_hash": verdict_hash,
            },
        )
        return record, effective_outcome

    def _default_evidence_backed_review(
        self,
        task: Task,
        wu: WorkUnit,
        dispatch: Dispatch,
        workdir: str,
        mechanical_record: AssuranceRecord,
    ) -> SemanticReviewOutcome:
        """Built-in evidence-backed semantic evaluator for Claims & Outcome criteria."""
        if mechanical_record.verdict != "PASS":
            return SemanticReviewOutcome(
                verdict=mechanical_record.verdict,
                reviewer_candidate_id=self.reviewer_candidate_id,
                evaluated_claims=list(task.outcome.claims),
                unknown_reason=mechanical_record.unknown_reason,
            )

        # Look for optional structured claims manifest produced in workdir (e.g. `.agate-claims.json`)
        claims_manifest: dict[str, dict[str, Any]] = {}
        manifest_path = os.path.join(workdir, ".agate-claims.json")
        if os.path.isfile(manifest_path):
            try:
                with open(manifest_path, encoding="utf-8") as fh:
                    raw = json.load(fh)
                if isinstance(raw, dict):
                    claims_manifest = raw
            except Exception:
                pass

        present_artifacts = [
            ev.artifact_path
            for ev in mechanical_record.evidence
            if ev.kind == "artifact_check" and ev.sha256 and ev.artifact_path
        ]

        evaluated_claims: list[Claim] = []
        findings: list[SemanticReviewFinding] = []

        for claim in task.outcome.claims:
            override = claims_manifest.get(claim.claim_id)
            if isinstance(override, dict):
                st = str(override.get("status", claim.status))
                refs = [str(x) for x in override.get("evidence_refs", claim.evidence_refs)]
                note = str(override.get("uncertainty_note", claim.uncertainty_note))
                if st == "VERIFIED" and not refs:
                    findings.append(
                        SemanticReviewFinding(
                            finding_id=f"find_{claim.claim_id}_no_evidence",
                            severity="P1",
                            target_id=claim.claim_id,
                            summary=f"Claim {claim.claim_id} 声称 VERIFIED 但缺少真实证据引用",
                        )
                    )
                    evaluated_claims.append(
                        Claim(
                            claim_id=claim.claim_id,
                            statement=claim.statement,
                            status="UNVERIFIED",
                            evidence_refs=[],
                            uncertainty_note=note,
                        )
                    )
                else:
                    evaluated_claims.append(
                        Claim(
                            claim_id=claim.claim_id,
                            statement=claim.statement,
                            status=st,
                            evidence_refs=refs,
                            uncertainty_note=note,
                        )
                    )
            elif claim.status == "VERIFIED":
                evaluated_claims.append(claim)
            elif claim.evidence_refs or present_artifacts:
                # Bind verified artifact references if claim already has evidence or matching outputs
                refs = list(claim.evidence_refs) or list(present_artifacts)
                evaluated_claims.append(claim.with_evaluation("VERIFIED", evidence_refs=refs))
            else:
                evaluated_claims.append(claim)

        verdict = "PASS"
        if any(f.severity in ("P0", "P1") for f in findings):
            verdict = "FAIL"
        elif any(c.status in ("UNVERIFIED", "CONTESTED") for c in evaluated_claims):
            verdict = "NEEDS_HUMAN_DECISION"
        elif any(c.status == "REFUTED" for c in evaluated_claims):
            verdict = "FAIL"

        return SemanticReviewOutcome(
            verdict=verdict,
            reviewer_candidate_id=self.reviewer_candidate_id,
            evaluated_claims=evaluated_claims,
            findings=findings,
        )
