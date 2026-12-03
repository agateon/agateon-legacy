"""Agateon v0.9.0 M2 Multi-Profile Composition & Deterministic Conflict Resolver (TAG0053 Wave 1).

Composes 1..N `ProfileSpec` contracts (e.g., `research-evidence` + `software-task` for
research-driven engineering tasks) into a single deterministic `ProfileSpec`:
  - Raises `ProfileCompositionConflictError` if two profiles declare the same `candidate_id`
    with conflicting `adapter_name` or conflicting `command_template`;
  - Merges candidate lists in declaration order while deduplicating compatible `candidate_id`s;
  - Resolves scalar policy budgets conservatively:
    * `max_attempts`: max across bound profiles
    * `cooldown_seconds`: max across bound profiles (strictest rate-limit protection)
    * `default_verify_timeout_seconds`: max across bound profiles
  - Computes a deterministic `raw_content_sha256` over the composed contract and constituent hashes.
"""

from __future__ import annotations

from agate.core.models import CandidateSpec, ProfileSpec, canonical_json, lf_normalized_sha256
from agate.profiles.loader import load_builtin_profile, load_profile_from_file


class ProfileCompositionConflictError(ValueError):
    """Raised when bound Profiles contain irreconcilable candidate or policy conflicts."""


def compose_profiles(profiles: list[ProfileSpec]) -> ProfileSpec:
    """Deterministically compose multiple ProfileSpecs into an effective ProfileSpec."""
    if not profiles:
        raise ValueError("compose_profiles 至少需要 1 个 ProfileSpec")
    if len(profiles) == 1:
        return profiles[0]

    seen_profile_ids: list[str] = []
    merged_candidates: list[CandidateSpec] = []
    cand_by_id: dict[str, tuple[CandidateSpec, str]] = {}

    for prof in profiles:
        if prof.profile_id not in seen_profile_ids:
            seen_profile_ids.append(prof.profile_id)
        for cand in prof.candidates:
            prev = cand_by_id.get(cand.candidate_id)
            if prev is None:
                cand_by_id[cand.candidate_id] = (cand, prof.profile_id)
                merged_candidates.append(cand)
                continue
            prev_cand, prev_prof_id = prev
            if prev_cand.adapter_name != cand.adapter_name:
                raise ProfileCompositionConflictError(
                    f"Profile 组合冲突: candidate_id={cand.candidate_id!r} 在 {prev_prof_id!r} "
                    f"(adapter={prev_cand.adapter_name!r}) 与 {prof.profile_id!r} "
                    f"(adapter={cand.adapter_name!r}) 中声明了不同的 ExecutionAdapter"
                )
            if (
                prev_cand.command_template is not None
                and cand.command_template is not None
                and prev_cand.command_template != cand.command_template
            ):
                raise ProfileCompositionConflictError(
                    f"Profile 组合冲突: candidate_id={cand.candidate_id!r} 在 {prev_prof_id!r} "
                    f"与 {prof.profile_id!r} 中声明了冲突的 command_template"
                )

    composed_id = "+".join(seen_profile_ids)
    composed_ver = "+".join(f"{p.profile_id}@{p.profile_version}" for p in profiles)
    policy_ver = "+".join(sorted({p.policy_version for p in profiles}))
    desc = " | ".join(f"[{p.profile_id}] {p.description}" for p in profiles)
    max_attempts = max(p.max_attempts for p in profiles)
    cooldown_seconds = max(p.cooldown_seconds for p in profiles)
    verify_timeout = max(p.default_verify_timeout_seconds for p in profiles)

    # Strictest-wins composition for isolation & assurance rules (never downgrade safety)
    isolation_mode = (
        "git_worktree" if any(p.isolation_mode == "git_worktree" for p in profiles) else "workspace"
    )
    require_worktree_scope_audit = any(p.require_worktree_scope_audit for p in profiles)
    require_claims_evidence = any(p.require_claims_evidence for p in profiles)
    require_semantic_review = any(p.require_semantic_review for p in profiles)

    merged_verify_cmds: list[str] = []
    for p in profiles:
        for cmd in p.default_verify_commands:
            if cmd and cmd not in merged_verify_cmds:
                merged_verify_cmds.append(cmd)

    merged_roles: dict[str, list[str]] = {}
    for p in profiles:
        for role_name, tpl in sorted(p.role_templates.items()):
            if not tpl.strip():
                continue
            merged_roles.setdefault(role_name, []).append(f"[{p.profile_id}] {tpl.strip()}")
    composed_role_templates = {
        role_name: "\n\n".join(parts) for role_name, parts in sorted(merged_roles.items())
    }

    manifest = {
        "composed_profile_id": composed_id,
        "constituents": [
            {
                "profile_id": p.profile_id,
                "profile_version": p.profile_version,
                "sha256": p.compute_sha256(),
            }
            for p in profiles
        ],
        "candidates": [c.to_dict() for c in merged_candidates],
        "max_attempts": max_attempts,
        "cooldown_seconds": cooldown_seconds,
        "default_verify_timeout_seconds": verify_timeout,
        "isolation_mode": isolation_mode,
        "default_verify_commands": merged_verify_cmds,
        "require_worktree_scope_audit": require_worktree_scope_audit,
        "require_claims_evidence": require_claims_evidence,
        "require_semantic_review": require_semantic_review,
        "role_templates": composed_role_templates,
    }
    composed_sha = lf_normalized_sha256(canonical_json(manifest))

    return ProfileSpec(
        profile_id=composed_id,
        profile_version=composed_ver,
        policy_version=policy_ver,
        description=desc,
        candidates=merged_candidates,
        max_attempts=max_attempts,
        cooldown_seconds=cooldown_seconds,
        default_verify_timeout_seconds=verify_timeout,
        isolation_mode=isolation_mode,
        default_verify_commands=merged_verify_cmds,
        require_worktree_scope_audit=require_worktree_scope_audit,
        require_claims_evidence=require_claims_evidence,
        require_semantic_review=require_semantic_review,
        role_templates=composed_role_templates,
        raw_content_sha256=composed_sha,
    )


def resolve_and_compose_profiles(
    profile_refs: list[str],
    custom_builtin_dir: str = "",
) -> ProfileSpec:
    """Load and compose 1..N profile IDs or YAML file paths."""
    if not profile_refs:
        raise ValueError("profile_refs 不能为空")
    loaded: list[ProfileSpec] = []
    for ref in profile_refs:
        for part in ref.split("+"):
            item = part.strip()
            if not item:
                continue
            if item.endswith((".yaml", ".yml")):
                loaded.append(load_profile_from_file(item))
            else:
                loaded.append(load_builtin_profile(item, custom_dir=custom_builtin_dir))
    return compose_profiles(loaded)
