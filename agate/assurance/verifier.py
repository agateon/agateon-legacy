"""Agateon v0.9.0 Independent Deterministic Verifier (BDD-4, BDD-9).

Runs outside the Worker execution context to produce objective 4-state AssuranceRecords:
  PASS | FAIL | UNKNOWN | NEEDS_HUMAN_DECISION
"""

from __future__ import annotations

import os
import shlex
import subprocess
import sys
from typing import Any

from agate.core.models import (
    AssuranceRecord,
    Dispatch,
    EvidenceItem,
    WorkUnit,
    lf_normalized_sha256,
)
from agate.runtime.store import utc_now_iso
from agate.runtime.worktree import ChangesetAudit, normalize_rel_path


def _split_command_argv(cmd: str) -> list[str]:
    """Parse a verification command string into argv without shell=True injection risk."""
    if os.name == "nt":
        parts = shlex.split(cmd, posix=False)
        cleaned: list[str] = []
        for tok in parts:
            if len(tok) >= 2 and tok[0] == tok[-1] and tok[0] in ("'", '"'):
                cleaned.append(tok[1:-1])
            else:
                cleaned.append(tok)
        return cleaned
    return shlex.split(cmd, posix=True)


class DeterministicVerifier:
    """Independent mechanical verifier for scope, expected outputs, and verification commands."""

    def verify(
        self,
        dispatch: Dispatch,
        wu: WorkUnit,
        workdir: str,
        changeset_audit: ChangesetAudit | None = None,
        seq_no: int = 1,
    ) -> AssuranceRecord:
        evidences: list[EvidenceItem] = []
        has_failure = False
        wd_real = os.path.realpath(workdir)
        assurance_id = f"assure_{dispatch.dispatch_id}_{seq_no}"

        has_mechanical_criteria = bool(
            wu.expected_outputs or wu.verify_spec.commands or changeset_audit is not None
        )
        if not has_mechanical_criteria:
            evidences.append(
                EvidenceItem(
                    kind="no_mechanical_criteria",
                    observed_at=utc_now_iso(),
                    detail="WorkUnit 既无 expected_outputs、verify_spec.commands 也无 changeset 审计，需人工决策",
                )
            )
            return AssuranceRecord(
                assurance_id=assurance_id,
                wu_id=wu.wu_id,
                dispatch_id=dispatch.dispatch_id,
                verdict="NEEDS_HUMAN_DECISION",
                evidence=evidences,
                verifier_meta={
                    "independent_process": True,
                    "verifier": "DeterministicVerifier",
                    "python_executable": sys.executable,
                    "scope_audited": False,
                },
            )

        # 1. Changeset mechanical scope audit (BDD-9)
        if changeset_audit is not None:
            evidences.append(
                EvidenceItem(
                    kind="changeset_audit",
                    observed_at=utc_now_iso(),
                    detail=(
                        f"touched={len(changeset_audit.all_touched_paths())}, "
                        f"ignored={len(changeset_audit.ignored_written)}, "
                        f"symlinks={len(changeset_audit.symlinks)}, "
                        f"scope_ok={changeset_audit.scope_ok}"
                    ),
                )
            )
            if not changeset_audit.scope_ok:
                has_failure = True
                evidences.append(
                    EvidenceItem(
                        kind="scope_violation",
                        observed_at=utc_now_iso(),
                        detail="; ".join(changeset_audit.scope_violations),
                    )
                )

        # 2. Expected output artifact checks + SHA-256 + symlink boundary check
        for rel in wu.expected_outputs:
            try:
                norm_rel = normalize_rel_path(rel)
            except ValueError as exc:
                has_failure = True
                evidences.append(
                    EvidenceItem(
                        kind="artifact_check",
                        observed_at=utc_now_iso(),
                        artifact_path=rel,
                        detail=f"invalid_artifact_path: {exc}",
                    )
                )
                continue

            full_path = os.path.join(workdir, norm_rel.replace("/", os.sep))
            if os.path.islink(full_path):
                resolved = os.path.realpath(full_path)
                if not (resolved == wd_real or resolved.startswith(wd_real + os.sep)):
                    has_failure = True
                    evidences.append(
                        EvidenceItem(
                            kind="artifact_check",
                            observed_at=utc_now_iso(),
                            artifact_path=norm_rel,
                            detail="symlink_escapes_workdir",
                        )
                    )
                    continue

            exists = os.path.isfile(full_path)
            sha: str | None = None
            if exists:
                with open(full_path, encoding="utf-8", errors="replace") as fh:
                    sha = lf_normalized_sha256(fh.read())
            else:
                has_failure = True
            evidences.append(
                EvidenceItem(
                    kind="artifact_check",
                    observed_at=utc_now_iso(),
                    artifact_path=norm_rel,
                    sha256=sha,
                    detail="present" if exists else "missing_expected_output",
                )
            )

        # 3. Verification commands executed in independent subprocess (argv list, no shell=True)
        for cmd in wu.verify_spec.commands:
            try:
                argv = _split_command_argv(cmd)
                if not argv:
                    raise ValueError(f"空验证命令: {cmd!r}")
                proc = subprocess.run(
                    argv,
                    shell=False,
                    cwd=workdir,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=wu.verify_spec.timeout_seconds,
                )
            except (subprocess.TimeoutExpired, OSError, ValueError) as exc:
                evidences.append(
                    EvidenceItem(
                        kind="verifier_exception",
                        observed_at=utc_now_iso(),
                        command=cmd,
                        detail=f"verifier_crashed: {exc}",
                    )
                )
                return AssuranceRecord(
                    assurance_id=assurance_id,
                    wu_id=wu.wu_id,
                    dispatch_id=dispatch.dispatch_id,
                    verdict="UNKNOWN",
                    unknown_reason="verifier_crashed",
                    evidence=evidences,
                    verifier_meta={
                        "independent_process": True,
                        "verifier": "DeterministicVerifier",
                        "verifier_error": True,
                        "python_executable": sys.executable,
                        "scope_audited": changeset_audit is not None,
                    },
                )

            combined = (proc.stdout + "\n" + proc.stderr).strip()[:300]
            evidences.append(
                EvidenceItem(
                    kind="verify_command",
                    observed_at=utc_now_iso(),
                    command=cmd,
                    exit_code=int(proc.returncode),
                    detail=combined,
                )
            )
            if proc.returncode != 0:
                has_failure = True

        verdict = "FAIL" if has_failure else "PASS"
        meta: dict[str, Any] = {
            "independent_process": True,
            "verifier": "DeterministicVerifier",
            "python_executable": sys.executable,
            "scope_audited": changeset_audit is not None,
        }
        return AssuranceRecord(
            assurance_id=assurance_id,
            wu_id=wu.wu_id,
            dispatch_id=dispatch.dispatch_id,
            verdict=verdict,
            evidence=evidences,
            verifier_meta=meta,
        )
