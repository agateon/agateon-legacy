"""Agateon v0.9.0 Deterministic Runtime Lifecycle Engine (Single Domain Entrypoint)."""

from __future__ import annotations

import os
from datetime import datetime
from typing import Callable

from agate.adapters.base import ExecutionAdapter
from agate.assurance.semantic_reviewer import IndependentSemanticReviewer
from agate.assurance.verifier import DeterministicVerifier
from agate.core.models import (
    AssuranceRecord,
    CandidateSpec,
    Dispatch,
    DispatchContract,
    EvidenceItem,
    IntentSpec,
    OutcomeSpec,
    ProfileSpec,
    ScopeSpec,
    Task,
    VerifySpec,
    WorkUnit,
    canonical_json,
    lf_normalized_sha256,
)
from agate.core.states import can_fallback_candidate
from agate.runtime.cooldown import CooldownManager
from agate.runtime.store import RuntimeStore, utc_now_iso
from agate.runtime.worktree import (
    ChangesetAudit,
    WorkspaceConflictError,
    WorktreeManager,
    normalize_rel_path,
)

VerifierCallable = Callable[[Dispatch, WorkUnit, str], AssuranceRecord]


def render_context_view_markdown(
    task: Task,
    wu: WorkUnit,
    profile: ProfileSpec,
    candidate: CandidateSpec,
    dispatch_id: str,
) -> str:
    """Generate deterministic Agent-readable Markdown Context View embedding structured JSON."""
    header = {
        "dispatch_id": dispatch_id,
        "task_id": task.task_id,
        "work_unit_id": wu.wu_id,
        "profile_id": profile.profile_id,
        "profile_version": profile.profile_version,
        "candidate_id": candidate.candidate_id,
        "adapter_name": candidate.adapter_name,
    }
    lines = [
        f"# Agateon Context View — `{dispatch_id}`",
        "",
        "## 1. Metadata",
        "```json",
        canonical_json(header),
        "```",
        "",
        "## 2. Task Intent & Objective",
        f"- **Task Title**: {task.title}",
        f"- **Raw Intent**: {task.intent.raw_input}",
        f"- **WorkUnit Objective**: {wu.objective}",
        "",
        "## 3. Scope & Verification Contract",
        "```json",
        canonical_json(
            {
                "scope": wu.scope.to_dict(),
                "expected_outputs": wu.expected_outputs,
                "verify_spec": wu.verify_spec.to_dict(),
            }
        ),
        "```",
        "",
        "## 4. Profile Role Instructions & Assurance Rules",
        "```json",
        canonical_json(
            {
                "isolation_mode": profile.isolation_mode,
                "require_worktree_scope_audit": profile.require_worktree_scope_audit,
                "require_claims_evidence": profile.require_claims_evidence,
                "require_semantic_review": profile.require_semantic_review,
                "default_verify_commands": list(profile.default_verify_commands),
            }
        ),
        "```",
        "",
    ]
    if profile.role_templates:
        for rname, rtpl in sorted(profile.role_templates.items()):
            lines.append(f"### Role Template: `{rname}`")
            lines.append(rtpl)
            lines.append("")
    return "\n".join(lines)


class RuntimeEngine:
    """Single deterministic domain entrypoint for Task, WorkUnit, Dispatch, Verification & Recovery."""

    def __init__(
        self,
        store: RuntimeStore,
        runtime_dir: str,
        adapters: dict[str, ExecutionAdapter] | None = None,
        verifier_fn: VerifierCallable | None = None,
        repo_dir: str | None = None,
        deterministic_verifier: DeterministicVerifier | None = None,
        semantic_reviewer: IndependentSemanticReviewer | None = None,
        cleanup_worktrees: bool = True,
    ) -> None:
        self.store = store
        self.runtime_dir = os.path.abspath(runtime_dir)
        self.views_dir = os.path.join(self.runtime_dir, "views")
        self.worktrees_dir = os.path.join(self.runtime_dir, "worktrees")
        os.makedirs(self.views_dir, exist_ok=True)
        os.makedirs(self.worktrees_dir, exist_ok=True)
        self.cooldowns = CooldownManager(store)
        self._adapters: dict[str, ExecutionAdapter] = dict(adapters or {})
        self._verifier_fn = verifier_fn
        self.deterministic_verifier = deterministic_verifier or DeterministicVerifier()
        self.semantic_reviewer = semantic_reviewer
        self.repo_dir = os.path.abspath(repo_dir) if repo_dir is not None else None
        self.worktree_manager = (
            WorktreeManager(self.repo_dir, self.worktrees_dir)
            if self.repo_dir is not None
            else None
        )
        self.cleanup_worktrees = cleanup_worktrees

    def set_semantic_reviewer(self, reviewer: IndependentSemanticReviewer | None) -> None:
        self.semantic_reviewer = reviewer

    def register_adapter(self, adapter: ExecutionAdapter) -> None:
        self._adapters[adapter.name] = adapter

    def set_verifier(self, verifier_fn: VerifierCallable) -> None:
        self._verifier_fn = verifier_fn

    def _get_adapter(self, adapter_name: str) -> ExecutionAdapter:
        adapter = self._adapters.get(adapter_name)
        if adapter is None:
            raise KeyError(f"未注册的 ExecutionAdapter: {adapter_name}")
        return adapter

    def _maybe_inspect_worktree(
        self,
        dispatch: Dispatch,
        wu: WorkUnit,
        workdir: str,
    ) -> ChangesetAudit | None:
        if (
            self.worktree_manager is None
            or not dispatch.base_commit_sha
            or not os.path.isdir(workdir)
        ):
            return None
        return self.worktree_manager.inspect_changeset(workdir, dispatch.base_commit_sha, wu.scope)

    def _maybe_cleanup_worktree(self, workdir: str) -> None:
        if self.worktree_manager is not None and self.cleanup_worktrees and os.path.exists(workdir):
            self.worktree_manager.remove_worktree(workdir)

    # ---- Step 1 & 2: Create Task & Plan WorkUnit ----

    def create_task(
        self,
        task_id: str,
        title: str,
        intent: IntentSpec,
        outcome: OutcomeSpec,
        profile: ProfileSpec,
    ) -> Task:
        task = Task(
            task_id=task_id,
            title=title,
            intent=intent,
            outcome=outcome,
            profile_id=profile.profile_id,
            profile_version=profile.profile_version,
            profile_sha256=profile.compute_sha256(),
            status="DRAFT",
        )
        self.store.create_task(task)
        return self.store.transition_task(task_id, "READY", reason="task_initialized")

    def plan_work_unit(
        self,
        wu_id: str,
        task_id: str,
        objective: str,
        scope: ScopeSpec,
        expected_outputs: list[str],
        verify_spec: VerifySpec,
        profile_id: str | list[str] = "software-task",
        max_verify_retries: int = 1,
        depends_on: list[str] | None = None,
        tier: str | None = None,
        role: str | None = None,
    ) -> WorkUnit:
        bindings = [profile_id] if isinstance(profile_id, str) else list(profile_id)
        policy: dict[str, object] = {"max_verify_retries": int(max_verify_retries)}
        if depends_on:
            policy["depends_on"] = [str(x) for x in depends_on]
        if tier:
            policy["tier"] = str(tier)
        if role:
            policy["role"] = str(role)
        wu = WorkUnit(
            wu_id=wu_id,
            task_id=task_id,
            objective=objective,
            profile_bindings=bindings,
            scope=scope,
            expected_outputs=expected_outputs,
            verify_spec=verify_spec,
            recovery_policy=policy,
            status="PENDING",
        )
        self.store.create_work_unit(wu)
        return self.store.transition_work_unit(wu_id, "READY", reason="work_unit_planned")

    # ---- Step 3: Dispatch & Fallback Loop (BDD-3, BDD-5, BDD-8) ----

    def execute_work_unit(
        self,
        wu_id: str,
        profile: ProfileSpec,
        now_dt: datetime | None = None,
        crash_after_intent: bool = False,
        crash_after_launch: bool = False,
        custom_idempotency_key: str | None = None,
    ) -> tuple[Dispatch, AssuranceRecord | None]:
        """Run dispatch attempts for a WorkUnit with candidate cooldown & strict fallback rules."""
        wu = self.store.get_work_unit(wu_id)
        if wu is None:
            raise KeyError(f"WorkUnit 不存在: {wu_id}")
        task = self.store.get_task(wu.task_id)
        if task is None:
            raise KeyError(f"Task 不存在: {wu.task_id}")

        # Idempotency check if caller passes an explicit idempotency key (BDD-3)
        if custom_idempotency_key is not None:
            existing_disp = self.store.get_dispatch_by_idempotency_key(custom_idempotency_key)
            if existing_disp is not None:
                assurances = self.store.list_assurance_records(wu_id)
                latest_assurance = assurances[-1] if assurances else None
                return existing_disp, latest_assurance

        if task.status in ("READY", "BLOCKED", "FAILED", "COMPLETED"):
            self.store.transition_task(task.task_id, "ACTIVE", reason=f"start_work_unit:{wu_id}")
        if wu.status in ("FAILED", "BLOCKED"):
            self.store.transition_work_unit(wu_id, "READY", reason="retry_work_unit")

        existing_attempts = self.store.list_dispatches_for_work_unit(wu_id)
        attempt_offset = len(existing_attempts)
        tried_candidates: list[str] = []
        last_dispatch: Dispatch | None = None
        route_reason = "initial_dispatch"

        for rel_idx in range(profile.max_attempts):
            attempt_no = attempt_offset + rel_idx + 1
            candidate = self.cooldowns.select_next_available_candidate(
                profile.candidates,
                excluded_candidate_ids=tried_candidates,
                now_dt=now_dt,
            )
            if candidate is None:
                self.store.transition_work_unit(wu_id, "BLOCKED", reason="no_available_candidate")
                self.store.transition_task(task.task_id, "BLOCKED", reason="no_available_candidate")
                if last_dispatch is None:
                    raise RuntimeError("所有候选均处于冷却中，无法派发")
                return last_dispatch, None

            tried_candidates.append(candidate.candidate_id)
            dispatch_id = f"disp_{wu_id}_a{attempt_no}"
            idem_key = (
                custom_idempotency_key
                if (custom_idempotency_key is not None and rel_idx == 0)
                else f"idem_{wu_id}_a{attempt_no}_{candidate.candidate_id}"
            )

            base_commit_sha: str | None = None
            if self.worktree_manager is not None and profile.isolation_mode == "git_worktree":
                workdir, base_commit_sha = self.worktree_manager.create_worktree(dispatch_id)
            else:
                workdir = os.path.join(self.worktrees_dir, dispatch_id)
                os.makedirs(workdir, exist_ok=True)

            merged_cmds = list(wu.verify_spec.commands)
            for cmd in profile.default_verify_commands:
                if cmd and cmd not in merged_cmds:
                    merged_cmds.append(cmd)
            effective_verify_spec = VerifySpec(
                commands=merged_cmds,
                timeout_seconds=max(
                    wu.verify_spec.timeout_seconds,
                    profile.default_verify_timeout_seconds,
                ),
            )

            view_text = render_context_view_markdown(task, wu, profile, candidate, dispatch_id)
            view_path = os.path.join(self.views_dir, f"{dispatch_id}.md")
            with open(view_path, "w", encoding="utf-8") as vf:
                vf.write(view_text)
            view_sha = lf_normalized_sha256(view_text)

            contract = DispatchContract(
                contract_schema_version="1.0",
                dispatch_id=dispatch_id,
                task_id=task.task_id,
                work_unit_id=wu_id,
                profile_id=profile.profile_id,
                profile_version=profile.profile_version,
                profile_content_sha256=profile.compute_sha256(),
                policy_version=profile.policy_version,
                context_view_path=view_path,
                context_view_sha256=view_sha,
                candidate_id=candidate.candidate_id,
                adapter_name=candidate.adapter_name,
                objective=wu.objective,
                scope=wu.scope,
                expected_outputs=wu.expected_outputs,
                verify_spec=effective_verify_spec,
            )
            disp = Dispatch(
                dispatch_id=dispatch_id,
                wu_id=wu_id,
                idempotency_key=idem_key,
                attempt_no=attempt_no,
                adapter_name=candidate.adapter_name,
                candidate_id=candidate.candidate_id,
                contract_schema_version="1.0",
                profile_id=profile.profile_id,
                profile_version=profile.profile_version,
                profile_content_sha256=profile.compute_sha256(),
                policy_version=profile.policy_version,
                contract=contract,
                context_view_path=view_path,
                context_view_sha256=view_sha,
                worktree_path=workdir,
                base_commit_sha=base_commit_sha,
            )

            # 1. Persist intent BEFORE external launch (BDD-3 prevent duplicate side effects)
            self.store.create_dispatch_intent(disp, route_reason=route_reason)
            cur_wu = self.store.get_work_unit(wu_id)
            assert cur_wu is not None
            if cur_wu.status == "READY":
                self.store.transition_work_unit(wu_id, "DISPATCHED", reason=f"dispatch:{dispatch_id}")

            if crash_after_intent:
                raise RuntimeError("simulated_crash_after_intent_before_launch")

            adapter = self._get_adapter(candidate.adapter_name)
            try:
                handle = adapter.launch(
                    contract=contract,
                    context_view_path=view_path,
                    workdir=workdir,
                    timeout_seconds=wu.verify_spec.timeout_seconds,
                )
            except Exception as exc:
                self._maybe_cleanup_worktree(workdir)
                last_dispatch = self.store.update_dispatch_state(
                    dispatch_id,
                    "FAILED",
                    failure_class="launch_fail",
                    finished=True,
                )
                if can_fallback_candidate("launch_fail") and (rel_idx + 1) < profile.max_attempts:
                    self.cooldowns.record_cooldown(
                        candidate.candidate_id,
                        candidate.adapter_name,
                        f"launch_fail:{exc}",
                        profile.cooldown_seconds,
                        now_dt=now_dt,
                    )
                    route_reason = "fallback_after_launch_fail"
                    continue
                self.store.transition_work_unit(wu_id, "FAILED", reason="launch_fail_exhausted")
                self.store.transition_task(task.task_id, "FAILED", reason="launch_fail_exhausted")
                return last_dispatch, None

            # Record external_ref and move to RUNNING
            self.store.update_dispatch_state(
                dispatch_id,
                "RUNNING",
                external_ref=handle.external_ref,
            )
            cur_wu = self.store.get_work_unit(wu_id)
            if cur_wu is not None and cur_wu.status == "DISPATCHED":
                self.store.transition_work_unit(wu_id, "RUNNING", reason=f"running:{dispatch_id}")

            if crash_after_launch:
                raise RuntimeError("simulated_crash_after_launch_while_running")

            # Collect execution result
            outcome = adapter.collect(handle.external_ref, workdir)
            if outcome.failure_class is not None:
                self._maybe_cleanup_worktree(workdir)
                term_state = "TIMED_OUT" if outcome.failure_class == "timeout" else "FAILED"
                last_dispatch = self.store.update_dispatch_state(
                    dispatch_id,
                    term_state,
                    failure_class=outcome.failure_class,
                    artifacts=outcome.artifacts,
                    finished=True,
                )
                has_other_adapter_cand = False
                if outcome.failure_class == "rate_limited_candidate":
                    self.cooldowns.record_cooldown(
                        candidate.candidate_id,
                        candidate.adapter_name,
                        "rate_limited_candidate",
                        profile.cooldown_seconds,
                        now_dt=now_dt,
                    )
                elif outcome.failure_class == "harness_unavailable":
                    self.cooldowns.record_adapter_wide_cooldown(
                        profile.candidates,
                        candidate.adapter_name,
                        "harness_unavailable",
                        profile.cooldown_seconds,
                        now_dt=now_dt,
                    )
                    next_diff_cand = self.cooldowns.select_next_available_candidate(
                        [c for c in profile.candidates if c.adapter_name != candidate.adapter_name],
                        excluded_candidate_ids=tried_candidates,
                        now_dt=now_dt,
                    )
                    has_other_adapter_cand = next_diff_cand is not None
                elif outcome.failure_class == "quota_exhausted":
                    self.store.transition_work_unit(wu_id, "BLOCKED", reason="quota_exhausted")
                    self.store.transition_task(task.task_id, "BLOCKED", reason="quota_exhausted")
                    return last_dispatch, None

                if (
                    can_fallback_candidate(
                        outcome.failure_class,
                        has_other_adapter_candidate=has_other_adapter_cand,
                    )
                    and (rel_idx + 1) < profile.max_attempts
                ):
                    route_reason = f"fallback_after_{outcome.failure_class}"
                    continue

                if outcome.failure_class == "harness_unavailable":
                    self.store.transition_work_unit(wu_id, "BLOCKED", reason="harness_unavailable")
                    self.store.transition_task(task.task_id, "BLOCKED", reason="harness_unavailable")
                    return last_dispatch, None

                self.store.transition_work_unit(
                    wu_id, "FAILED", reason=f"dispatch_failed:{outcome.failure_class}"
                )
                self.store.transition_task(
                    task.task_id, "FAILED", reason=f"dispatch_failed:{outcome.failure_class}"
                )
                return last_dispatch, None

            # Worker execution succeeded -> audit worktree changeset (if git-isolated) & move to verification
            audit = self._maybe_inspect_worktree(disp, wu, workdir)
            scope_fail_class = (
                "scope_violation" if (audit is not None and not audit.scope_ok) else None
            )
            last_dispatch = self.store.update_dispatch_state(
                dispatch_id,
                "SUCCEEDED",
                failure_class=scope_fail_class,
                artifacts=outcome.artifacts,
                changeset=audit.to_dict() if audit is not None else None,
                finished=True,
            )
            assurance = self._run_verification_for_dispatch(
                last_dispatch, wu, workdir, changeset_audit=audit, profile=profile
            )
            # CRITICAL BDD-5 invariant: If Assurance is FAIL (business/verification failure),
            # NEVER fallback to another candidate model!
            return last_dispatch, assurance

        assert last_dispatch is not None
        return last_dispatch, None

    # ---- Step 4: Independent Verification & Controlled Worktree Import (BDD-4, BDD-8, BDD-9) ----

    def verify_work_unit(self, wu_id: str) -> AssuranceRecord:
        """Public entrypoint to re-verify the latest Dispatch of a WorkUnit."""
        wu = self.store.get_work_unit(wu_id)
        if wu is None:
            raise KeyError(f"WorkUnit 不存在: {wu_id}")
        dispatches = self.store.list_dispatches_for_work_unit(wu_id)
        if not dispatches:
            raise RuntimeError(f"WorkUnit {wu_id} 无 Dispatch 记录")
        latest = dispatches[-1]
        workdir = latest.worktree_path or os.path.join(self.worktrees_dir, latest.dispatch_id)
        audit = self._maybe_inspect_worktree(latest, wu, workdir)
        return self._run_verification_for_dispatch(latest, wu, workdir, changeset_audit=audit)

    def _run_verification_for_dispatch(
        self,
        dispatch: Dispatch,
        wu: WorkUnit,
        workdir: str,
        changeset_audit: ChangesetAudit | None = None,
        profile: ProfileSpec | None = None,
    ) -> AssuranceRecord:
        cur_task = self.store.get_task(wu.task_id)
        if cur_task is not None and cur_task.status in ("READY", "BLOCKED", "FAILED", "COMPLETED"):
            self.store.transition_task(wu.task_id, "ACTIVE", reason=f"verify_work_unit:{wu.wu_id}")
        cur_wu = self.store.get_work_unit(wu.wu_id)
        if cur_wu is not None and cur_wu.status in ("DISPATCHED", "RUNNING", "BLOCKED"):
            self.store.transition_work_unit(wu.wu_id, "VERIFYING", reason=f"verify:{dispatch.dispatch_id}")

        seq_no = len(self.store.list_assurance_records(wu.wu_id)) + 1
        try:
            if self._verifier_fn is not None:
                record = self._verifier_fn(dispatch, wu, workdir)
            else:
                effective_wu = wu
                if profile is not None and profile.default_verify_commands:
                    merged_cmds = list(wu.verify_spec.commands)
                    for cmd in profile.default_verify_commands:
                        if cmd and cmd not in merged_cmds:
                            merged_cmds.append(cmd)
                    effective_wu = WorkUnit(
                        wu_id=wu.wu_id,
                        task_id=wu.task_id,
                        objective=wu.objective,
                        profile_bindings=wu.profile_bindings,
                        scope=wu.scope,
                        expected_outputs=wu.expected_outputs,
                        verify_spec=VerifySpec(
                            commands=merged_cmds,
                            timeout_seconds=max(
                                wu.verify_spec.timeout_seconds,
                                profile.default_verify_timeout_seconds,
                            ),
                        ),
                        recovery_policy=wu.recovery_policy,
                        status=wu.status,
                    )
                record = self.deterministic_verifier.verify(
                    dispatch,
                    effective_wu,
                    workdir,
                    changeset_audit=changeset_audit,
                    seq_no=seq_no,
                )
                if record.verdict == "PASS" and self.semantic_reviewer is not None:
                    cur_t = self.store.get_task(wu.task_id)
                    if cur_t is not None:
                        record, _sem_out = self.semantic_reviewer.review(
                            cur_t,
                            wu,
                            dispatch,
                            workdir,
                            record,
                            seq_no=seq_no,
                        )
                elif (
                    record.verdict == "PASS"
                    and profile is not None
                    and profile.require_semantic_review
                ):
                    record = AssuranceRecord(
                        assurance_id=record.assurance_id,
                        wu_id=record.wu_id,
                        dispatch_id=record.dispatch_id,
                        verdict="NEEDS_HUMAN_DECISION",
                        unknown_reason=record.unknown_reason,
                        evidence=[
                            *record.evidence,
                            EvidenceItem(
                                kind="profile_semantic_review_required",
                                observed_at=utc_now_iso(),
                                detail=(
                                    f"Profile {profile.profile_id!r} requires independent semantic review "
                                    "(--semantic-review / IndependentSemanticReviewer) before auto-passing."
                                ),
                            )
                        ],
                        verifier_meta=dict(record.verifier_meta, profile_policy_escalated=True),
                    )
                if (
                    record.verdict == "PASS"
                    and profile is not None
                    and profile.require_claims_evidence
                ):
                    cur_t = self.store.get_task(wu.task_id)
                    if cur_t is not None and cur_t.outcome.claims:
                        unbacked = [
                            c.claim_id
                            for c in cur_t.outcome.claims
                            if c.status != "VERIFIED" or not c.evidence_refs
                        ]
                        if unbacked:
                            record = AssuranceRecord(
                                assurance_id=record.assurance_id,
                                wu_id=record.wu_id,
                                dispatch_id=record.dispatch_id,
                                verdict="NEEDS_HUMAN_DECISION",
                                unknown_reason=record.unknown_reason,
                                evidence=[
                                    *record.evidence,
                                    EvidenceItem(
                                        kind="profile_claims_evidence_gate",
                                        observed_at=utc_now_iso(),
                                        detail=(
                                            f"Profile {profile.profile_id!r} requires evidence-backed claims; "
                                            f"unverified/unbacked claims: {unbacked}"
                                        ),
                                    )
                                ],
                                verifier_meta=dict(record.verifier_meta, claims_gate_escalated=True),
                            )
        except Exception as exc:
            # Verifier itself crashed -> record UNKNOWN(verifier_crashed), do not rerun worker!
            record = AssuranceRecord(
                assurance_id=f"assure_{dispatch.dispatch_id}_{seq_no}",
                wu_id=wu.wu_id,
                dispatch_id=dispatch.dispatch_id,
                verdict="UNKNOWN",
                unknown_reason="verifier_crashed",
                evidence=[
                    EvidenceItem(
                        kind="verifier_exception",
                        observed_at=utc_now_iso(),
                        detail=f"verifier_crashed: {exc}",
                    )
                ],
                verifier_meta={"independent_process": True, "verifier_error": True},
            )
            self.store.record_assurance(record)
            self.store.transition_work_unit(wu.wu_id, "BLOCKED", reason="verifier_crashed")
            self.store.transition_task(wu.task_id, "BLOCKED", reason="verifier_crashed")
            return record

        self.store.record_assurance(record)
        if record.verdict == "PASS":
            if self.worktree_manager is not None and changeset_audit is not None:
                try:
                    self.worktree_manager.import_changeset_to_main(workdir, changeset_audit)
                except WorkspaceConflictError:
                    # Preserve main dirty files & keep worktree for human inspection
                    self.store.transition_work_unit(wu.wu_id, "BLOCKED", reason="workspace_conflict")
                    self.store.transition_task(wu.task_id, "BLOCKED", reason="workspace_conflict")
                    return record
                self._maybe_cleanup_worktree(workdir)
            self.store.transition_work_unit(wu.wu_id, "SUCCEEDED", reason="assurance_pass")
            all_wus = self.store.list_work_units(wu.task_id)
            if all(w.status == "SUCCEEDED" for w in all_wus):
                self.store.transition_task(wu.task_id, "COMPLETED", reason="all_work_units_succeeded")
        elif record.verdict == "FAIL":
            self._maybe_cleanup_worktree(workdir)
            self.store.transition_work_unit(wu.wu_id, "FAILED", reason="assurance_fail")
            self.store.transition_task(wu.task_id, "FAILED", reason="assurance_fail")
        else:
            # UNKNOWN or NEEDS_HUMAN_DECISION -> keep worktree intact for recovery / inspection
            self.store.transition_work_unit(wu.wu_id, "BLOCKED", reason=f"assurance_{record.verdict.lower()}")
            self.store.transition_task(wu.task_id, "BLOCKED", reason=f"assurance_{record.verdict.lower()}")
        return record

    def _default_deterministic_verify(
        self,
        dispatch: Dispatch,
        wu: WorkUnit,
        workdir: str,
        changeset_audit: ChangesetAudit | None = None,
    ) -> AssuranceRecord:
        """Delegate to independent DeterministicVerifier (backward-compatible helper)."""
        seq_no = len(self.store.list_assurance_records(wu.wu_id)) + 1
        return self.deterministic_verifier.verify(
            dispatch,
            wu,
            workdir,
            changeset_audit=changeset_audit,
            seq_no=seq_no,
        )

    # ---- Step 5: Crash Recovery & 5-Way UNKNOWN Reconcile (BDD-3, BDD-10) ----

    def reconcile_and_resume(self, wu_id: str) -> tuple[Dispatch, AssuranceRecord | None, str]:
        """Reconcile interrupted or UNKNOWN state for a WorkUnit without duplicating side effects.

        Returns `(dispatch, assurance_record_or_none, recovery_action_taken)`.
        """
        wu = self.store.get_work_unit(wu_id)
        if wu is None:
            raise KeyError(f"WorkUnit 不存在: {wu_id}")
        dispatches = self.store.list_dispatches_for_work_unit(wu_id)
        if not dispatches:
            raise RuntimeError(f"WorkUnit {wu_id} 尚无任何 Dispatch 记录，无法 resume")

        latest = dispatches[-1]
        workdir = latest.worktree_path or os.path.join(self.worktrees_dir, latest.dispatch_id)
        assurances = self.store.list_assurance_records(wu_id)
        latest_assurance = assurances[-1] if assurances else None

        # Case 1: Worker already succeeded, check if blocked on workspace_conflict or verifier_crashed
        if latest.status == "SUCCEEDED":
            if (
                latest_assurance is not None
                and latest_assurance.verdict == "PASS"
                and wu.status == "BLOCKED"
                and self.worktree_manager is not None
            ):
                audit = self._maybe_inspect_worktree(latest, wu, workdir)
                if audit is not None:
                    self.worktree_manager.import_changeset_to_main(workdir, audit)
                    self._maybe_cleanup_worktree(workdir)
                    cur_task = self.store.get_task(wu.task_id)
                    if cur_task is not None and cur_task.status == "BLOCKED":
                        self.store.transition_task(wu.task_id, "ACTIVE", reason=f"resume_import:{wu_id}")
                    self.store.transition_work_unit(wu_id, "VERIFYING", reason="resume_after_conflict_resolved")
                    self.store.transition_work_unit(wu_id, "SUCCEEDED", reason="workspace_conflict_resolved")
                    self.store.transition_task(wu.task_id, "COMPLETED", reason="all_work_units_succeeded")
                    return latest, latest_assurance, "imported_after_conflict_resolved"

            if latest_assurance is None or latest_assurance.unknown_reason == "verifier_crashed":
                max_verify_retries = int(wu.recovery_policy.get("max_verify_retries", 1))
                prior_crashes = sum(
                    1
                    for a in assurances
                    if a.dispatch_id == latest.dispatch_id and a.unknown_reason == "verifier_crashed"
                )
                # Initial run crash counts as 1; each retry crash increments prior_crashes.
                # When prior_crashes > max_verify_retries, budget is exhausted -> NEEDS_HUMAN_DECISION
                if prior_crashes > max_verify_retries:
                    rec_hd = AssuranceRecord(
                        assurance_id=f"assure_{latest.dispatch_id}_{len(assurances) + 1}",
                        wu_id=wu.wu_id,
                        dispatch_id=latest.dispatch_id,
                        verdict="NEEDS_HUMAN_DECISION",
                        evidence=[
                            EvidenceItem(
                                kind="verifier_retry_budget_exhausted",
                                observed_at=utc_now_iso(),
                                detail=(
                                    f"verifier_crashed retries exhausted "
                                    f"(prior_crashes={prior_crashes}, max_verify_retries={max_verify_retries})"
                                ),
                            )
                        ],
                        verifier_meta={"reconcile": True, "budget_exhausted": True},
                    )
                    self.store.record_assurance(rec_hd)
                    if wu.status != "BLOCKED":
                        self.store.transition_work_unit(wu_id, "BLOCKED", reason="verifier_retries_exhausted")
                    cur_task = self.store.get_task(wu.task_id)
                    if cur_task is not None and cur_task.status != "BLOCKED":
                        self.store.transition_task(wu.task_id, "BLOCKED", reason="verifier_retries_exhausted")
                    return latest, rec_hd, "verifier_retry_budget_exhausted"

                audit = self._maybe_inspect_worktree(latest, wu, workdir)
                new_assurance = self._run_verification_for_dispatch(
                    latest, wu, workdir, changeset_audit=audit
                )
                return latest, new_assurance, "rerun_verifier_only"

        # Case 2: Crash happened in CREATED->SUBMITTED window with no external_ref
        # -> Check if all expected outputs were genuinely produced; if not, side_effect_unverifiable (NO blind retry!)
        if latest.status == "CREATED" and not latest.external_ref:
            if self._all_expected_outputs_produced(latest, wu, workdir):
                audit = self._maybe_inspect_worktree(latest, wu, workdir)
                scope_fail_class = (
                    "scope_violation" if (audit is not None and not audit.scope_ok) else None
                )
                updated = self.store.update_dispatch_state(
                    latest.dispatch_id,
                    "SUCCEEDED",
                    failure_class=scope_fail_class,
                    artifacts=list(wu.expected_outputs),
                    changeset=audit.to_dict() if audit is not None else None,
                    finished=True,
                )
                assurance = self._run_verification_for_dispatch(
                    updated, wu, workdir, changeset_audit=audit
                )
                return updated, assurance, "harvested_artifacts_after_callback_loss"

            updated = self.store.update_dispatch_state(
                latest.dispatch_id,
                "UNKNOWN",
                unknown_reason="side_effect_unverifiable",
            )
            rec = AssuranceRecord(
                assurance_id=f"assure_{latest.dispatch_id}_{len(assurances) + 1}",
                wu_id=wu.wu_id,
                dispatch_id=latest.dispatch_id,
                verdict="UNKNOWN",
                unknown_reason="side_effect_unverifiable",
                evidence=[
                    EvidenceItem(
                        kind="reconcile_audit",
                        observed_at=utc_now_iso(),
                        detail="Dispatch interrupted in CREATED state without external_ref; blind retry forbidden",
                    )
                ],
                verifier_meta={"reconcile": True},
            )
            self.store.record_assurance(rec)
            self.store.transition_work_unit(wu_id, "BLOCKED", reason="side_effect_unverifiable")
            self.store.transition_task(wu.task_id, "BLOCKED", reason="side_effect_unverifiable")
            return updated, rec, "halted_side_effect_unverifiable"

        # Case 3: Dispatch is SUBMITTED / RUNNING / UNKNOWN with external_ref -> poll adapter
        adapter = self._get_adapter(latest.adapter_name)
        ext_ref = latest.external_ref or ""
        poll_res = adapter.poll(ext_ref)

        # 3a: Process exited -> harvest & verify (or mark failed) without re-launching worker
        if poll_res.state == "EXITED":
            outcome = adapter.collect(ext_ref, workdir)
            if outcome.failure_class is None and (poll_res.exit_code == 0 or outcome.exit_code == 0):
                audit = self._maybe_inspect_worktree(latest, wu, workdir)
                scope_fail_class = (
                    "scope_violation" if (audit is not None and not audit.scope_ok) else None
                )
                updated = self.store.update_dispatch_state(
                    latest.dispatch_id,
                    "SUCCEEDED",
                    failure_class=scope_fail_class,
                    artifacts=outcome.artifacts,
                    changeset=audit.to_dict() if audit is not None else None,
                    finished=True,
                )
                assurance = self._run_verification_for_dispatch(
                    updated, wu, workdir, changeset_audit=audit
                )
                return updated, assurance, "reconciled_exited_process_and_verified"

            self._maybe_cleanup_worktree(workdir)
            updated = self.store.update_dispatch_state(
                latest.dispatch_id,
                "FAILED",
                failure_class=outcome.failure_class or "execution_error",
                artifacts=outcome.artifacts,
                finished=True,
            )
            cur_task = self.store.get_task(wu.task_id)
            if cur_task is not None and cur_task.status in ("READY", "BLOCKED", "COMPLETED"):
                self.store.transition_task(wu.task_id, "ACTIVE", reason=f"reconcile_work_unit:{wu_id}")
            self.store.transition_work_unit(wu_id, "FAILED", reason="reconciled_process_failed")
            self.store.transition_task(wu.task_id, "FAILED", reason="reconciled_process_failed")
            return updated, None, "reconciled_exited_process_failed"

        # 3b: Process unresponsive -> cancel if supported, else mark UNKNOWN(process_unresponsive)
        if poll_res.state == "UNRESPONSIVE":
            caps = adapter.discover_capabilities()
            if caps.supports_cancel:
                cancel_res = adapter.cancel(ext_ref)
                if cancel_res.cancelled:
                    self._maybe_cleanup_worktree(workdir)
                    updated = self.store.update_dispatch_state(
                        latest.dispatch_id,
                        "TIMED_OUT",
                        failure_class="timeout",
                        finished=True,
                    )
                    cur_task = self.store.get_task(wu.task_id)
                    if cur_task is not None and cur_task.status in ("READY", "BLOCKED", "COMPLETED"):
                        self.store.transition_task(wu.task_id, "ACTIVE", reason=f"reconcile_work_unit:{wu_id}")
                    self.store.transition_work_unit(wu_id, "FAILED", reason="cancelled_unresponsive_process")
                    self.store.transition_task(wu.task_id, "FAILED", reason="cancelled_unresponsive_process")
                    return updated, None, "cancelled_unresponsive_process"

            updated = self.store.update_dispatch_state(
                latest.dispatch_id,
                "UNKNOWN",
                unknown_reason="process_unresponsive",
            )
            rec = AssuranceRecord(
                assurance_id=f"assure_{latest.dispatch_id}_{len(assurances) + 1}",
                wu_id=wu.wu_id,
                dispatch_id=latest.dispatch_id,
                verdict="UNKNOWN",
                unknown_reason="process_unresponsive",
                evidence=[
                    EvidenceItem(
                        kind="reconcile_poll",
                        observed_at=utc_now_iso(),
                        detail="Process unresponsive and could not be cancelled",
                    )
                ],
                verifier_meta={"reconcile": True},
            )
            self.store.record_assurance(rec)
            self.store.transition_work_unit(wu_id, "BLOCKED", reason="process_unresponsive")
            self.store.transition_task(wu.task_id, "BLOCKED", reason="process_unresponsive")
            return updated, rec, "marked_process_unresponsive"

        # 3c: Poll returned UNKNOWN (e.g. callback/handle lost after restart),
        # check if artifacts already landed on disk (callback_lost_artifacts_present)
        if poll_res.state == "UNKNOWN":
            if self._all_expected_outputs_produced(latest, wu, workdir):
                outcome = adapter.collect(ext_ref, workdir)
                audit = self._maybe_inspect_worktree(latest, wu, workdir)
                scope_fail_class = (
                    "scope_violation" if (audit is not None and not audit.scope_ok) else None
                )
                updated = self.store.update_dispatch_state(
                    latest.dispatch_id,
                    "SUCCEEDED",
                    failure_class=scope_fail_class,
                    artifacts=outcome.artifacts or list(wu.expected_outputs),
                    changeset=audit.to_dict() if audit is not None else None,
                    finished=True,
                )
                assurance = self._run_verification_for_dispatch(
                    updated, wu, workdir, changeset_audit=audit
                )
                return updated, assurance, "harvested_artifacts_after_callback_loss"

            updated = self.store.update_dispatch_state(
                latest.dispatch_id,
                "UNKNOWN",
                unknown_reason="process_status_unverifiable",
            )
            rec = AssuranceRecord(
                assurance_id=f"assure_{latest.dispatch_id}_{len(assurances) + 1}",
                wu_id=wu.wu_id,
                dispatch_id=latest.dispatch_id,
                verdict="UNKNOWN",
                unknown_reason="process_status_unverifiable",
                evidence=[
                    EvidenceItem(
                        kind="reconcile_poll",
                        observed_at=utc_now_iso(),
                        detail=f"External process {ext_ref} status unverifiable and artifacts absent",
                    )
                ],
                verifier_meta={"reconcile": True},
            )
            self.store.record_assurance(rec)
            self.store.transition_work_unit(wu_id, "BLOCKED", reason="process_status_unverifiable")
            self.store.transition_task(wu.task_id, "BLOCKED", reason="process_status_unverifiable")
            return updated, rec, "marked_process_status_unverifiable"

        return latest, latest_assurance, "still_running"

    def _all_expected_outputs_produced(
        self,
        dispatch: Dispatch,
        wu: WorkUnit,
        workdir: str,
    ) -> bool:
        """Check whether all expected_outputs exist AND (in Git Worktree mode) were actually modified/added since base_commit_sha (P0-1)."""
        if not wu.expected_outputs:
            return False
        if not all(os.path.isfile(os.path.join(workdir, rel)) for rel in wu.expected_outputs):
            return False
        audit = self._maybe_inspect_worktree(dispatch, wu, workdir)
        if audit is not None:
            present_changed = {p.lower() for p in audit.present_output_paths()}
            return all(normalize_rel_path(rel).lower() in present_changed for rel in wu.expected_outputs)
        return True
