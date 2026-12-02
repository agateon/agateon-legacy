"""Integration tests for Agateon v0.9.0 M2 Wave 3: Generalized Independent Semantic Reviewer
and Unified Human Attention Queue."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from agate.adapters.mock import MockBehavior, MockHarnessAdapter
from agate.assurance.semantic_reviewer import (
    IndependentSemanticReviewer,
    ReviewerIndependenceError,
    SemanticReviewFinding,
    SemanticReviewOutcome,
)
from agate.core.claims import Claim, classify_scope_change
from agate.core.models import (
    CandidateSpec,
    IntentSpec,
    OutcomeCriterion,
    OutcomeSpec,
    ProfileSpec,
    ScopeSpec,
    VerifySpec,
)
from agate.runtime.attention import HumanAttentionQueue
from agate.runtime.engine import RuntimeEngine
from agate.runtime.store import RuntimeStore


def _make_profile(cand_id: str = "worker-primary") -> ProfileSpec:
    return ProfileSpec(
        profile_id="research-evidence+software-task",
        profile_version="0.9.0-m2",
        policy_version="1.0",
        description="M2 test profile",
        candidates=[CandidateSpec(candidate_id=cand_id, adapter_name="mock")],
        max_attempts=1,
    )


def test_semantic_reviewer_enforces_worker_independence_and_ignores_p3(tmp_path: Path) -> None:
    store = RuntimeStore(str(tmp_path / "rt" / "state.db"))
    try:
        mock = MockHarnessAdapter(
            default_behavior=MockBehavior(write_files={"report.md": "# Benchmark Results\n"})
        )
        prof = _make_profile(cand_id="worker-primary")

        # 1. Same reviewer_candidate_id as worker-primary -> ReviewerIndependenceError -> UNKNOWN(verifier_crashed)
        bad_reviewer = IndependentSemanticReviewer(reviewer_candidate_id="worker-primary")
        engine = RuntimeEngine(
            store,
            str(tmp_path / "rt"),
            adapters={"mock": mock},
            semantic_reviewer=bad_reviewer,
        )
        engine.create_task(
            "T-SEM-1",
            "Independence guard",
            IntentSpec(raw_input="write report"),
            OutcomeSpec(criteria=[OutcomeCriterion("c1", "report exists")]),
            prof,
        )
        engine.plan_work_unit(
            "wu_sem_bad",
            "T-SEM-1",
            "write report.md",
            ScopeSpec(included_paths=["report.md"]),
            expected_outputs=["report.md"],
            verify_spec=VerifySpec(commands=[]),
        )
        disp1, rec1 = engine.execute_work_unit("wu_sem_bad", prof)
        with pytest.raises(ReviewerIndependenceError, match="不能与执行该 Dispatch 的 Worker"):
            bad_reviewer.review(
                store.get_task("T-SEM-1"),  # type: ignore[arg-type]
                store.get_work_unit("wu_sem_bad"),  # type: ignore[arg-type]
                disp1,
                str(tmp_path / "rt"),
                rec1,  # type: ignore[arg-type]
            )

        # 2. P3 cosmetic findings do NOT change substantive digest or block PASS
        out_a = SemanticReviewOutcome(
            verdict="PASS",
            reviewer_candidate_id="deep-judge",
            evaluated_claims=[Claim("CL-1", "Fast", status="VERIFIED", evidence_refs=["report.md"])],
            findings=[SemanticReviewFinding("f1", "P3", "CL-1", "Minor comma style")],
        )
        out_b = SemanticReviewOutcome(
            verdict="PASS",
            reviewer_candidate_id="deep-judge",
            evaluated_claims=[Claim("CL-1", "Fast", status="VERIFIED", evidence_refs=["report.md"])],
            findings=[SemanticReviewFinding("f2", "P3", "CL-1", "Different table spacing")],
        )
        assert out_a.substantive_digest() == out_b.substantive_digest()
    finally:
        store.close()


@pytest.mark.windows_smoke
def test_semantic_reviewer_and_human_attention_queue_end_to_end(tmp_path: Path) -> None:
    store = RuntimeStore(str(tmp_path / "rt" / "state.db"))
    try:
        # Worker writes report.md and .agate-claims.json where CL-2 is CONTESTED
        claims_manifest = {
            "CL-1": {
                "status": "VERIFIED",
                "evidence_refs": ["report.md"],
                "uncertainty_note": "Verified on Linux & Windows",
            },
            "CL-2": {
                "status": "CONTESTED",
                "evidence_refs": ["report.md"],
                "uncertainty_note": "Counter-evidence observed under high lock contention",
            },
        }
        mock = MockHarnessAdapter(
            default_behavior=MockBehavior(
                write_files={
                    "report.md": "# Research Synthesis\n",
                    ".agate-claims.json": json.dumps(claims_manifest),
                }
            )
        )
        reviewer = IndependentSemanticReviewer(reviewer_candidate_id="deep-semantic-judge")
        engine = RuntimeEngine(
            store,
            str(tmp_path / "rt"),
            adapters={"mock": mock},
            semantic_reviewer=reviewer,
        )
        queue = HumanAttentionQueue(engine)
        prof = _make_profile(cand_id="worker-primary")

        engine.create_task(
            "T-ATTN",
            "Research & Engineering Task with Contested Claim",
            IntentSpec(raw_input="evaluate lock contention", non_goals=["no distributed lock"]),
            OutcomeSpec(
                criteria=[OutcomeCriterion("c1", "report.md produced")],
                claims=[
                    Claim("CL-1", "Zero reader blocking"),
                    Claim("CL-2", "Linear scaling at 64 writers"),
                ],
            ),
            prof,
        )
        engine.plan_work_unit(
            "wu_res",
            "T-ATTN",
            "produce research synthesis",
            ScopeSpec(included_paths=["report.md"], excluded_paths=["secrets/"]),
            expected_outputs=["report.md"],
            verify_spec=VerifySpec(commands=[]),
        )

        # Execute WorkUnit -> mechanical verify PASS, semantic reviewer sees CONTESTED claim -> NEEDS_HUMAN_DECISION
        _disp, rec = engine.execute_work_unit("wu_res", prof)
        assert rec is not None
        assert rec.verdict == "NEEDS_HUMAN_DECISION"
        assert store.get_work_unit("wu_res").status == "BLOCKED"  # type: ignore[union-attr]
        assert store.get_task("T-ATTN").status == "BLOCKED"  # type: ignore[union-attr]

        # Inspect Human Attention Queue
        items = queue.list_pending_items("T-ATTN")
        assert len(items) == 1
        assert items[0].category == "ASSURANCE_HUMAN_DECISION"
        assert items[0].wu_id == "wu_res"

        # Operator resolves item with APPROVE (accepting explicit uncertainty disclosure)
        new_state = queue.resolve_item("wu_res", "APPROVE", operator_note="Accepted with uncertainty note")
        assert new_state == "SUCCEEDED"
        assert store.get_work_unit("wu_res").status == "SUCCEEDED"  # type: ignore[union-attr]
        assert store.get_task("T-ATTN").status == "COMPLETED"  # type: ignore[union-attr]
        assert queue.list_pending_items("T-ATTN") == []

        # Also test scope change escalation & rejection in Human Attention Queue
        engine.plan_work_unit(
            "wu_scope_risk",
            "T-ATTN",
            "attempt to touch excluded secrets/",
            ScopeSpec(included_paths=["report.md"], excluded_paths=["secrets/"]),
            expected_outputs=["report.md"],
            verify_spec=VerifySpec(commands=[]),
        )
        assess = classify_scope_change(
            ScopeSpec(included_paths=["report.md"], excluded_paths=["secrets/"]),
            ScopeSpec(included_paths=["report.md", "secrets/key.pem"], excluded_paths=[]),
        )
        attn_item = queue.enqueue_scope_change_if_needed("T-ATTN", "wu_scope_risk", assess)
        assert attn_item is not None and attn_item.category == "SCOPE_CHANGE_APPROVAL"
        assert len(queue.list_pending_items("T-ATTN")) == 1

        res_rej = queue.resolve_item("wu_scope_risk", "REJECT", operator_note="Forbidden path")
        assert res_rej == "FAILED"
        assert store.get_work_unit("wu_scope_risk").status == "FAILED"  # type: ignore[union-attr]
    finally:
        store.close()


def _init_git_repo(repo: Path) -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    for args in (
        ["init"],
        ["config", "core.autocrlf", "false"],
        ["config", "user.name", "Agateon M2"],
        ["config", "user.email", "m2@agateon.local"],
    ):
        subprocess.run(["git", *args], cwd=str(repo), capture_output=True, check=True)
    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "doc.md").write_text("# Old\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=str(repo), capture_output=True, check=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=str(repo), capture_output=True, check=True)
    return repo


@pytest.mark.windows_smoke
def test_p1_1_and_p1_2_attention_worktree_import_options_and_restart_persistence(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path / "repo")
    db_path = tmp_path / "rt" / "state.db"
    store = RuntimeStore(str(db_path))
    try:
        # 1. P1-1: Git Worktree + NEEDS_HUMAN_DECISION -> APPROVE imports changeset to main repo
        claims_manifest = {
            "CL-WT": {"status": "CONTESTED", "evidence_refs": ["src/doc.md"]},
        }
        mock = MockHarnessAdapter(
            default_behavior=MockBehavior(
                write_files={
                    "src/doc.md": "# Approved Update\n",
                    ".agate-claims.json": json.dumps(claims_manifest),
                }
            )
        )
        reviewer = IndependentSemanticReviewer(reviewer_candidate_id="deep-judge")
        engine = RuntimeEngine(
            store,
            str(tmp_path / "rt"),
            adapters={"mock": mock},
            repo_dir=str(repo),
            semantic_reviewer=reviewer,
        )
        prof = _make_profile(cand_id="worker-primary")
        engine.create_task(
            "T-P1-ATTN",
            "Worktree human approval",
            IntentSpec(raw_input="update src/doc.md"),
            OutcomeSpec(
                criteria=[OutcomeCriterion("c1", "src/doc.md updated")],
                claims=[Claim("CL-WT", "Claim needs human review")],
            ),
            prof,
        )
        engine.plan_work_unit(
            "wu_wt",
            "T-P1-ATTN",
            "update src/doc.md",
            ScopeSpec(included_paths=["src/", ".agate-claims.json"]),
            expected_outputs=["src/doc.md"],
            verify_spec=VerifySpec(commands=[]),
        )
        _disp, rec = engine.execute_work_unit("wu_wt", prof)
        assert rec is not None and rec.verdict == "NEEDS_HUMAN_DECISION"
        # Before approval, main repo is still untouched
        assert (repo / "src" / "doc.md").read_text(encoding="utf-8") == "# Old\n"

        queue = HumanAttentionQueue(engine)
        res = queue.resolve_item("wu_wt", "APPROVE", operator_note="Looks good")
        assert res == "SUCCEEDED"
        assert (repo / "src" / "doc.md").read_text(encoding="utf-8") == "# Approved Update\n"

        # 2. P1-1: Disallowed option (APPROVE on QUOTA_OR_HARNESS_BLOCKED) raises ValueError
        mock_quota = MockHarnessAdapter(
            default_behavior=MockBehavior(exit_code=1, failure_class="quota_exhausted")
        )
        engine.register_adapter(mock_quota)
        engine.plan_work_unit(
            "wu_quota",
            "T-P1-ATTN",
            "quota blocked wu",
            ScopeSpec(included_paths=["src/"]),
            expected_outputs=["src/doc.md"],
            verify_spec=VerifySpec(commands=[]),
        )
        engine.execute_work_unit("wu_quota", prof)
        with pytest.raises(ValueError, match="不允许动作 'APPROVE'"):
            queue.resolve_item("wu_quota", "APPROVE")

        # 3. P1-2: Scope change approval persists across HumanAttentionQueue restarts
        engine.plan_work_unit(
            "wu_scope_persist",
            "T-P1-ATTN",
            "scope change persistence",
            ScopeSpec(included_paths=["src/"], excluded_paths=["secrets/"]),
            expected_outputs=["src/doc.md"],
            verify_spec=VerifySpec(commands=[]),
        )
        assess = classify_scope_change(
            ScopeSpec(included_paths=["src/"], excluded_paths=["secrets/"]),
            ScopeSpec(included_paths=[], excluded_paths=["secrets/"]),
        )
        queue.enqueue_scope_change_if_needed("T-P1-ATTN", "wu_scope_persist", assess)

        # Simulate restart by constructing a brand-new HumanAttentionQueue instance
        queue_restarted = HumanAttentionQueue(engine)
        pending = [it for it in queue_restarted.list_pending_items("T-P1-ATTN") if it.wu_id == "wu_scope_persist"]
        assert len(pending) == 1
        assert pending[0].category == "SCOPE_CHANGE_APPROVAL"
        assert queue_restarted.resolve_item("wu_scope_persist", "APPROVE") == "READY"
    finally:
        store.close()
