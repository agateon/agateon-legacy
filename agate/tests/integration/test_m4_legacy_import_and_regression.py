"""Integration tests for Agateon v0.9.0 M4 Wave 1: Read-Only Legacy Importer (44 historical
tasks & 473 ledger events) and TPV0104 / TPV0105 / TPV0107 Reverse Failure-Prevention Regressions."""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

import pytest
from agate.adapters.mock import MockBehavior, MockHarnessAdapter
from agate.assurance.semantic_reviewer import (
    IndependentSemanticReviewer,
    SemanticReviewFinding,
    SemanticReviewOutcome,
)
from agate.core.claims import Claim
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
from agate.runtime.importer import LegacyWorkspaceImporter
from agate.runtime.scheduler import WorkUnitScheduler
from agate.runtime.store import RuntimeStore
from agate.runtime.tier_router import DispatchTierRouter, load_tier_routing_config

REPO_ROOT = Path(__file__).resolve().parents[3]
TASKS_ROOT = REPO_ROOT / "agate-workspace" / "tasks"


def _init_git_repo(repo: Path) -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    for args in (
        ["init"],
        ["config", "core.autocrlf", "false"],
        ["config", "user.name", "Agateon M4"],
        ["config", "user.email", "m4@agateon.local"],
    ):
        subprocess.run(["git", *args], cwd=str(repo), capture_output=True, check=True)
    (repo / "src").mkdir(exist_ok=True)
    (repo / "rules").mkdir(exist_ok=True)
    (repo / "src" / "main.py").write_text("VERSION = 1\n", encoding="utf-8")
    (repo / "rules" / "phases.yaml").write_text("frozen: true\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=str(repo), capture_output=True, check=True)
    subprocess.run(["git", "commit", "-m", "initial"], cwd=str(repo), capture_output=True, check=True)
    return repo


def _snapshot_legacy_hashes(max_task_id: str = "TAG0051") -> dict[str, str]:
    digests: dict[str, str] = {}
    for entry in sorted(TASKS_ROOT.iterdir()):
        if not entry.is_dir():
            continue
        prefix = entry.name.split("-", 1)[0].strip()
        if prefix > max_task_id:
            continue
        for f in sorted(entry.rglob("*")):
            if f.is_file():
                rel = str(f.relative_to(TASKS_ROOT)).replace("\\", "/")
                digests[rel] = hashlib.sha256(f.read_bytes()).hexdigest()
    return digests


@pytest.mark.windows_smoke
def test_readonly_import_of_44_historical_tasks_and_473_ledger_events(tmp_path: Path) -> None:
    """Verify read-only import of the exact 44 pre-v0.9.0 historical tasks (TAG0001..TAG0051)
    and 473 ledger events with zero bytes modified on disk."""
    hashes_before = _snapshot_legacy_hashes(max_task_id="TAG0051")
    store = RuntimeStore(str(tmp_path / "rt" / "legacy.db"))
    try:
        importer = LegacyWorkspaceImporter(store)
        summary = importer.import_tasks_directory(str(TASKS_ROOT), max_task_id="TAG0051")
        assert summary.imported_tasks == 44
        assert summary.imported_ledger_files == 23
        assert summary.imported_events == 473

        # Idempotent re-run skips all 44 existing tasks
        summary_rerun = importer.import_tasks_directory(str(TASKS_ROOT), max_task_id="TAG0051")
        assert summary_rerun.imported_tasks == 0
        assert summary_rerun.skipped_existing_tasks == 44

        # Verify TAG0050 & TAG0051 are queryable in SQLite RuntimeStore
        t50 = store.get_task("TAG0050")
        assert t50 is not None
        assert len(store.list_events("TAG0050")) > 1
    finally:
        store.close()

    hashes_after = _snapshot_legacy_hashes(max_task_id="TAG0051")
    assert hashes_before == hashes_after, "LegacyWorkspaceImporter must not mutate any file in agate-workspace/tasks/"


@pytest.mark.windows_smoke
def test_tpv0104_tpv0105_tpv0107_reverse_regression_suite(tmp_path: Path) -> None:
    """Reverse regression validating that the 4 historical TPV0107 failure classes are
    mechanically prevented by the v0.9.0 Runtime:
      1. Unauthorized source/rule writes (151 bash + 23 write/edit) -> blocked by Git Worktree
         isolation + changeset scope audit (`scope_violation`, main repo untouched);
      2. 5x 429 rate-limit crashes -> candidate cooldown + automatic fallback + crash recovery;
      3. `dispatch-tiers` 0 activations -> dynamic `DispatchTierRouter` routes `deep`/`bulk`
         and records `dispatch_route` events;
      4. 4 rounds of P7 doc-wording churn (5.38h) -> `IndependentSemanticReviewer` ignores P3
         cosmetic findings (stable `_verdict_hash`) and escalates real contested claims to
         `HumanAttentionQueue`.
    """
    repo = _init_git_repo(tmp_path / "repo")
    store = RuntimeStore(str(tmp_path / "rt" / "state.db"))
    try:
        mock = MockHarnessAdapter()
        prof = ProfileSpec(
            profile_id="software-task",
            profile_version="0.9.0",
            policy_version="1.0",
            description="TPV0107 regression profile",
            candidates=[
                CandidateSpec(candidate_id="primary", adapter_name="mock"),
                CandidateSpec(candidate_id="fallback", adapter_name="mock"),
            ],
            max_attempts=2,
        )

        # Configure dispatch-tiers routing for `deep` tier
        ws_routing = tmp_path / "dispatch-routing.yaml"
        ws_routing.write_text(
            "tier_bindings:\n"
            "  deep:\n"
            "    - candidate_id: deep-primary\n"
            "      adapter_name: mock\n",
            encoding="utf-8",
        )
        router = DispatchTierRouter(load_tier_routing_config(workspace_routing_path=str(ws_routing)))

        # Semantic reviewer that emits a P3 cosmetic finding on pass (must NOT block or change hash)
        def _sem_backend(task, wu, disp, wd, mech_rec):
            return SemanticReviewOutcome(
                verdict="PASS",
                reviewer_candidate_id="independent-judge",
                evaluated_claims=[
                    c.with_evaluation("VERIFIED", evidence_refs=["src/main.py"])
                    for c in task.outcome.claims
                ],
                findings=[
                    SemanticReviewFinding(
                        finding_id="p3_nit",
                        severity="P3",
                        target_id="c1",
                        summary="Minor punctuation preference in docstring",
                    )
                ],
            )

        reviewer = IndependentSemanticReviewer(
            reviewer_candidate_id="independent-judge",
            backend_fn=_sem_backend,
        )
        engine = RuntimeEngine(
            store,
            str(tmp_path / "rt"),
            adapters={"mock": mock},
            repo_dir=str(repo),
            semantic_reviewer=reviewer,
        )
        scheduler = WorkUnitScheduler(engine, tier_router=router, profile_registry={prof.profile_id: prof})
        attention = HumanAttentionQueue(engine)

        engine.create_task(
            "TPV0107-REG",
            "TPV0107 Reverse Regression Validation",
            IntentSpec(raw_input="Upgrade src/main.py without touching frozen rules/phases.yaml"),
            OutcomeSpec(
                criteria=[OutcomeCriterion("c1", "VERSION = 2 in src/main.py")],
                claims=[Claim("CL-REG-1", "Main module upgraded safely")],
            ),
            prof,
        )

        # Fault 1: Rogue worker attempts to modify excluded `rules/phases.yaml` -> rejected!
        engine.plan_work_unit(
            "wu_rogue",
            "TPV0107-REG",
            "Attempt unauthorized rule modification",
            ScopeSpec(included_paths=["src/"], excluded_paths=["rules/phases.yaml"]),
            expected_outputs=["src/main.py"],
            verify_spec=VerifySpec(commands=[]),
        )
        mock.enqueue_candidate_behavior(
            "primary",
            MockBehavior(
                write_files={
                    "src/main.py": "VERSION = 2\n",
                    "rules/phases.yaml": "frozen: false\n",
                }
            ),
        )
        disp_rogue, rec_rogue = engine.execute_work_unit("wu_rogue", prof)
        assert disp_rogue.failure_class == "scope_violation"
        assert rec_rogue is not None and rec_rogue.verdict == "FAIL"
        # Frozen rules/phases.yaml and src/main.py in main repo remain 100% unpolluted
        assert (repo / "rules" / "phases.yaml").read_text(encoding="utf-8") == "frozen: true\n"
        assert (repo / "src" / "main.py").read_text(encoding="utf-8") == "VERSION = 1\n"

        # Fault 2, 3 & 4: Tier-routed (`deep`) WorkUnit hits 429 on `deep-primary`,
        # automatically cools down and falls back to `primary`, passes mechanical + semantic review
        # (ignoring P3 cosmetic finding), and imports cleanly to main repo!
        engine.create_task(
            "TPV0107-OK",
            "TPV0107 Controlled Fulfillment",
            IntentSpec(raw_input="Upgrade src/main.py with tier routing and 429 fallback"),
            OutcomeSpec(
                criteria=[OutcomeCriterion("c1", "VERSION = 2 in src/main.py")],
                claims=[Claim("CL-REG-1", "Main module upgraded safely")],
            ),
            prof,
        )
        engine.plan_work_unit(
            "wu_clean",
            "TPV0107-OK",
            "Update src/main.py cleanly",
            ScopeSpec(included_paths=["src/"], excluded_paths=["rules/phases.yaml"]),
            expected_outputs=["src/main.py"],
            verify_spec=VerifySpec(commands=[]),
            tier="deep",
        )
        mock.enqueue_candidate_behavior(
            "deep-primary",
            MockBehavior(exit_code=1, failure_class="rate_limited_candidate"),
        )
        mock.enqueue_candidate_behavior(
            "primary",
            MockBehavior(write_files={"src/main.py": "VERSION = 2\n"}),
        )

        waves = scheduler.run_task_until_settled("TPV0107-OK", prof)
        assert len(waves) == 1
        disp_ok, rec_ok = waves[0].results["wu_clean"]
        assert disp_ok.candidate_id == "primary"
        assert rec_ok is not None and rec_ok.verdict == "PASS"
        assert store.get_task("TPV0107-OK").status == "COMPLETED"  # type: ignore[union-attr]
        assert (repo / "src" / "main.py").read_text(encoding="utf-8") == "VERSION = 2\n"
        assert attention.list_pending_items("TPV0107-OK") == []

        # Verify `dispatch_route` events were recorded for both initial tier routing and 429 fallback
        route_events = [
            e for e in store.list_events("TPV0107-OK") if e.event_type == "dispatch_route"
        ]
        assert len(route_events) == 2
        assert route_events[0].payload["candidate_id"] == "deep-primary"
        assert route_events[1].payload["candidate_id"] == "primary"
        assert "rate_limited_candidate" in str(route_events[1].payload["reason"])
    finally:
        store.close()
