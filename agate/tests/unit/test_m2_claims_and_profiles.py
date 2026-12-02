"""Unit tests for Agateon v0.9.0 M2 Wave 1: First-Class Claims, Scope-Change Classifier,
Builtin Profiles (General / Research / Software), and Multi-Profile Composer."""

from __future__ import annotations

import pytest
from agate.core.claims import Claim, classify_scope_change
from agate.core.models import (
    CandidateSpec,
    OutcomeCriterion,
    OutcomeSpec,
    ProfileSpec,
    ScopeSpec,
)
from agate.profiles.composer import (
    ProfileCompositionConflictError,
    compose_profiles,
    resolve_and_compose_profiles,
)
from agate.profiles.loader import load_builtin_profile


def test_claim_requires_evidence_when_verified() -> None:
    c_unv = Claim(claim_id="CL-1", statement="SQLite WAL avoids reader blocking")
    assert c_unv.status == "UNVERIFIED"

    with pytest.raises(ValueError, match="必须绑定至少 1 条非空 evidence_refs"):
        Claim(claim_id="CL-1", statement="SQLite WAL avoids reader blocking", status="VERIFIED")
    with pytest.raises(ValueError, match="必须绑定至少 1 条非空 evidence_refs"):
        Claim(claim_id="CL-1", statement="Blank ref", status="VERIFIED", evidence_refs=["   "])

    c_ver = c_unv.with_evaluation(
        "VERIFIED",
        evidence_refs=["ev_bench_01", "https://sqlite.org/wal.html"],
        uncertainty_note="Tested up to 16 readers",
    )
    assert c_ver.status == "VERIFIED"
    assert len(c_ver.evidence_refs) == 2

    outcome = OutcomeSpec(
        criteria=[OutcomeCriterion("c1", "benchmark report")],
        claims=[c_unv],
    )
    assert outcome.all_claims_verified() is False
    outcome_ok = OutcomeSpec.from_dict(
        {
            "criteria": [{"criterion_id": "c1", "description": "benchmark report"}],
            "claims": [c_ver.to_dict()],
        }
    )
    assert outcome_ok.all_claims_verified() is True


def test_scope_change_three_tier_classification() -> None:
    orig = ScopeSpec(included_paths=["src/runtime/"], excluded_paths=["src/runtime/secrets.py"])
    orig_ng = ["no cloud database"]

    # 1. Sub-path refinement within included_paths -> LOCAL_ADJUSTMENT
    prop_local = ScopeSpec(
        included_paths=["src/runtime/store.py"],
        excluded_paths=["src/runtime/secrets.py"],
    )
    res_local = classify_scope_change(
        orig,
        prop_local,
        original_non_goals=orig_ng,
        proposed_non_goals=orig_ng,
        verified_claim_ids=["CL-1"],
    )
    assert res_local.tier == "LOCAL_ADJUSTMENT"
    assert res_local.preserved_verified_claims == ["CL-1"]

    # 2. Expansion to sibling directory outside included_paths -> REPLAN_REQUIRED
    prop_replan = ScopeSpec(
        included_paths=["src/runtime/", "src/adapters/"],
        excluded_paths=["src/runtime/secrets.py"],
    )
    res_replan = classify_scope_change(
        orig,
        prop_replan,
        original_non_goals=orig_ng,
        proposed_non_goals=orig_ng,
        verified_claim_ids=["CL-1"],
    )
    assert res_replan.tier == "REPLAN_REQUIRED"
    assert "src/adapters/" in res_replan.newly_added_paths
    assert res_replan.preserved_verified_claims == ["CL-1"]

    # 3. Removing excluded_path or dropping non_goal -> HUMAN_APPROVAL_REQUIRED
    prop_human = ScopeSpec(
        included_paths=["src/runtime/"],
        excluded_paths=[],
    )
    res_human = classify_scope_change(
        orig,
        prop_human,
        original_non_goals=orig_ng,
        proposed_non_goals=[],
        verified_claim_ids=["CL-1"],
    )
    assert res_human.tier == "HUMAN_APPROVAL_REQUIRED"
    assert any("removed_excluded_paths" in r for r in res_human.reasons)
    assert any("dropped_non_goals" in r for r in res_human.reasons)


def test_builtin_profiles_and_multi_profile_composition() -> None:
    p_gen = load_builtin_profile("general-task")
    p_res = load_builtin_profile("research-evidence")
    p_sw = load_builtin_profile("software-task")

    assert p_gen.profile_id == "general-task"
    assert p_res.profile_id == "research-evidence"
    assert p_sw.profile_id == "software-task"

    # Compose research-evidence + software-task
    composed = resolve_and_compose_profiles(["research-evidence+software-task"])
    assert composed.profile_id == "research-evidence+software-task"
    assert [c.candidate_id for c in composed.candidates] == [
        "research-primary",
        "primary",
        "fallback",
    ]
    assert composed.max_attempts == 3
    assert composed.default_verify_timeout_seconds == 180
    assert len(composed.compute_sha256()) == 64

    # Conflict detection: same candidate_id with different adapter_name -> ProfileCompositionConflictError
    p_conflict_a = ProfileSpec(
        profile_id="prof-a",
        profile_version="1.0",
        policy_version="1.0",
        description="A",
        candidates=[CandidateSpec(candidate_id="shared", adapter_name="subprocess_cli")],
    )
    p_conflict_b = ProfileSpec(
        profile_id="prof-b",
        profile_version="1.0",
        policy_version="1.0",
        description="B",
        candidates=[CandidateSpec(candidate_id="shared", adapter_name="mock")],
    )
    with pytest.raises(ProfileCompositionConflictError, match="声明了不同的 ExecutionAdapter"):
        compose_profiles([p_conflict_a, p_conflict_b])


def test_p1_3_removing_included_paths_boundary_requires_human_approval() -> None:
    orig = ScopeSpec(included_paths=["src/runtime/"], excluded_paths=["secrets/"])
    proposed_unbounded = ScopeSpec(included_paths=[], excluded_paths=["secrets/"])
    res = classify_scope_change(orig, proposed_unbounded)
    assert res.tier == "HUMAN_APPROVAL_REQUIRED"
    assert "removed_included_paths_boundary" in res.reasons
