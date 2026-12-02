"""Agateon v0.9.0 M2 Dynamic Dispatch-Tiers Router (TAG0053 Wave 2).

Integrates `agate/rules/dispatch-tiers.yaml` (`bulk` / `standard` / `deep`) and workspace
`dispatch-routing.yaml` (`routes` + `tier_bindings`) into the v0.9.0 Control-Plane Runtime:
  - Resolves `(tier, role, profile_id)` to a prioritized `list[CandidateSpec]`;
  - Produces an effective `ProfileSpec` for one WorkUnit dispatch while preserving
    profile hash freezing (`DispatchContract`) and cooldown compatibility;
  - Enforces the core integrity invariant: business/assurance failures NEVER trigger fallback.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any

import yaml
from agate.core.models import CandidateSpec, ProfileSpec, canonical_json, lf_normalized_sha256

VALID_TIERS: tuple[str, ...] = ("bulk", "standard", "deep")

DEFAULT_TIER_DEFINITIONS: dict[str, str] = {
    "bulk": "高吞吐、低成本、产出量大（典型：实现与批量处理）",
    "standard": "默认标准档位（继承 Profile 默认候选链）",
    "deep": "高能力、复杂架构判断与独立深度复核",
}


@dataclass(frozen=True)
class TierRoutingConfig:
    """Parsed tier definitions and workspace routing bindings."""

    tiers: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_TIER_DEFINITIONS))
    defaults: dict[str, str] = field(default_factory=dict)
    routes: dict[str, Any] = field(default_factory=dict)
    tier_bindings: dict[str, list[CandidateSpec]] = field(default_factory=dict)


def load_tier_routing_config(
    rules_tiers_path: str | None = None,
    workspace_routing_path: str | None = None,
) -> TierRoutingConfig:
    """Load `dispatch-tiers.yaml` and optional `dispatch-routing.yaml` with safe fallbacks."""
    tiers = dict(DEFAULT_TIER_DEFINITIONS)
    defaults: dict[str, str] = {}

    if rules_tiers_path and os.path.isfile(rules_tiers_path):
        try:
            with open(rules_tiers_path, encoding="utf-8") as fh:
                raw_rules = yaml.safe_load(fh.read())
            if isinstance(raw_rules, dict):
                raw_t = raw_rules.get("tiers")
                if isinstance(raw_t, dict):
                    for k, v in raw_t.items():
                        if isinstance(v, dict) and "intent" in v:
                            tiers[str(k)] = str(v["intent"])
                raw_d = raw_rules.get("defaults")
                if isinstance(raw_d, dict):
                    defaults = {str(k): str(v) for k, v in raw_d.items()}
        except Exception:
            pass

    routes: dict[str, Any] = {}
    tier_bindings: dict[str, list[CandidateSpec]] = {}

    if workspace_routing_path and os.path.isfile(workspace_routing_path):
        try:
            with open(workspace_routing_path, encoding="utf-8") as fh:
                raw_ws = yaml.safe_load(fh.read())
            if isinstance(raw_ws, dict):
                raw_r = raw_ws.get("routes")
                if isinstance(raw_r, dict):
                    routes = dict(raw_r)
                raw_tb = raw_ws.get("tier_bindings")
                if isinstance(raw_tb, dict):
                    for t_name, cands in raw_tb.items():
                        parsed_cands = _parse_binding_candidates(str(t_name), cands)
                        if parsed_cands:
                            tier_bindings[str(t_name)] = parsed_cands
        except Exception:
            pass

    return TierRoutingConfig(
        tiers=tiers,
        defaults=defaults,
        routes=routes,
        tier_bindings=tier_bindings,
    )


def _parse_binding_candidates(prefix: str, raw_list: Any) -> list[CandidateSpec]:
    if not isinstance(raw_list, list):
        return []
    out: list[CandidateSpec] = []
    for idx, item in enumerate(raw_list):
        if not isinstance(item, dict):
            continue
        cid = str(item.get("candidate_id") or f"{prefix}_cand_{idx + 1}").strip()
        adapter = str(item.get("adapter_name") or item.get("cli") or "subprocess_cli").strip()
        model = str(item["model"]) if item.get("model") is not None else None
        cmd_tpl = item.get("command_template")
        out.append(
            CandidateSpec(
                candidate_id=cid,
                adapter_name=adapter,
                model=model,
                command_template=[str(x) for x in cmd_tpl] if isinstance(cmd_tpl, list) else None,
            )
        )
    return out


class DispatchTierRouter:
    """Resolves a WorkUnit's requested tier/role against TierRoutingConfig and base ProfileSpec."""

    def __init__(self, config: TierRoutingConfig | None = None) -> None:
        self.config = config or TierRoutingConfig()

    def resolve_tier_name(
        self,
        explicit_tier: str | None = None,
        role_or_key: str | None = None,
    ) -> str:
        """Resolve effective tier name using 3-layer precedence:
        1. Explicit tier on WorkUnit (`bulk` / `standard` / `deep`);
        2. Workspace `routes[role_or_key]` (if it maps to a tier string);
        3. Rules `defaults[role_or_key]`;
        4. Fallback to `'standard'`.
        """
        if explicit_tier and explicit_tier in self.config.tiers:
            return explicit_tier
        if role_or_key:
            ws_target = self.config.routes.get(role_or_key)
            if isinstance(ws_target, str) and ws_target in self.config.tiers:
                return ws_target
            def_target = self.config.defaults.get(role_or_key)
            if isinstance(def_target, str) and def_target in self.config.tiers:
                return def_target
        return "standard"

    def route_profile(
        self,
        base_profile: ProfileSpec,
        explicit_tier: str | None = None,
        role_or_key: str | None = None,
    ) -> tuple[ProfileSpec, str]:
        """Return `(routed_profile_spec, resolved_tier_name)`.

        - If `role_or_key` has an explicit candidate chain in `config.routes[role_or_key]`, use it.
        - Otherwise resolve `tier_name`:
          * `'standard'` (or unconfigured binding) preserves `base_profile` byte-for-byte.
          * `'bulk'` or `'deep'` with configured `tier_bindings[tier_name]` prepends the tier
            candidates ahead of `base_profile.candidates` (deduplicating `candidate_id`s).
        """
        if role_or_key and isinstance(self.config.routes.get(role_or_key), list):
            direct_cands = _parse_binding_candidates(role_or_key, self.config.routes[role_or_key])
            if direct_cands:
                return self._derive_profile(base_profile, f"route:{role_or_key}", direct_cands), f"route:{role_or_key}"

        tier_name = self.resolve_tier_name(explicit_tier=explicit_tier, role_or_key=role_or_key)
        if tier_name == "standard" or tier_name not in self.config.tier_bindings:
            return base_profile, tier_name

        bound_cands = list(self.config.tier_bindings[tier_name])
        seen = {c.candidate_id for c in bound_cands}
        for base_c in base_profile.candidates:
            if base_c.candidate_id not in seen:
                bound_cands.append(base_c)
                seen.add(base_c.candidate_id)

        return self._derive_profile(base_profile, tier_name, bound_cands), tier_name

    def _derive_profile(
        self,
        base_profile: ProfileSpec,
        tier_label: str,
        candidates: list[CandidateSpec],
    ) -> ProfileSpec:
        max_att = max(base_profile.max_attempts, len(candidates))
        payload = {
            "base_profile_id": base_profile.profile_id,
            "base_profile_sha256": base_profile.compute_sha256(),
            "tier": tier_label,
            "candidates": [c.to_dict() for c in candidates],
            "max_attempts": max_att,
        }
        return ProfileSpec(
            profile_id=base_profile.profile_id,
            profile_version=f"{base_profile.profile_version}+tier:{tier_label}",
            policy_version=base_profile.policy_version,
            description=f"{base_profile.description} [tier={tier_label}]",
            candidates=candidates,
            max_attempts=max_att,
            cooldown_seconds=base_profile.cooldown_seconds,
            default_verify_timeout_seconds=base_profile.default_verify_timeout_seconds,
            raw_content_sha256=lf_normalized_sha256(canonical_json(payload)),
        )
