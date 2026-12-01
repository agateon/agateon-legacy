"""Agateon v0.9.0 Profile YAML Loader & LF-Normalized Hash Computation."""

from __future__ import annotations

import os
from typing import Any

import yaml
from agate.core.models import CandidateSpec, ProfileSpec, lf_normalized_sha256

BUILTIN_PROFILES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "builtin")


class ProfileLoadError(ValueError):
    """Raised when a Profile YAML file is missing, malformed, or fails validation."""


def load_profile_from_yaml_text(yaml_text: str, source_name: str = "<memory>") -> ProfileSpec:
    if not isinstance(yaml_text, str) or not yaml_text.strip():
        raise ProfileLoadError(f"Profile {source_name} 内容为空")
    try:
        raw: Any = yaml.safe_load(yaml_text)
    except yaml.YAMLError as exc:
        raise ProfileLoadError(f"Profile {source_name} YAML 解析失败: {exc}") from exc
    if not isinstance(raw, dict):
        raise ProfileLoadError(f"Profile {source_name} 顶层必须为字典映射")

    profile_id = str(raw.get("profile_id") or "").strip()
    profile_version = str(raw.get("profile_version") or "").strip()
    policy_version = str(raw.get("policy_version") or "1.0").strip()
    description = str(raw.get("description") or "").strip()
    if not profile_id or not profile_version:
        raise ProfileLoadError(f"Profile {source_name} 缺少必填字段 profile_id 或 profile_version")

    raw_candidates = raw.get("candidates")
    if not isinstance(raw_candidates, list) or not raw_candidates:
        raise ProfileLoadError(f"Profile {source_name} 必须包含非空 candidates 列表")

    candidates: list[CandidateSpec] = []
    seen_ids = set()
    for idx, item in enumerate(raw_candidates):
        if not isinstance(item, dict):
            raise ProfileLoadError(f"Profile {source_name} candidates[{idx}] 必须为字典")
        cid = str(item.get("candidate_id") or "").strip()
        aname = str(item.get("adapter_name") or "").strip()
        if not cid or not aname:
            raise ProfileLoadError(f"Profile {source_name} candidates[{idx}] 缺少 candidate_id 或 adapter_name")
        if cid in seen_ids:
            raise ProfileLoadError(f"Profile {source_name} candidate_id 重复: {cid}")
        seen_ids.add(cid)
        candidates.append(CandidateSpec.from_dict(item))

    max_attempts = int(raw.get("max_attempts", len(candidates)))
    cooldown_seconds = int(raw.get("cooldown_seconds", 120))
    default_verify_timeout_seconds = int(raw.get("default_verify_timeout_seconds", 120))
    if max_attempts < 1:
        raise ProfileLoadError(f"Profile {source_name} max_attempts 必须 >= 1")
    if cooldown_seconds < 0:
        raise ProfileLoadError(f"Profile {source_name} cooldown_seconds 不能为负数")

    content_sha256 = lf_normalized_sha256(yaml_text)
    return ProfileSpec(
        profile_id=profile_id,
        profile_version=profile_version,
        policy_version=policy_version,
        description=description,
        candidates=candidates,
        max_attempts=max_attempts,
        cooldown_seconds=cooldown_seconds,
        default_verify_timeout_seconds=default_verify_timeout_seconds,
        raw_content_sha256=content_sha256,
    )


def load_profile_from_file(path: str) -> ProfileSpec:
    if not os.path.isfile(path):
        raise ProfileLoadError(f"Profile 文件不存在: {path}")
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    return load_profile_from_yaml_text(text, source_name=path)


def load_builtin_profile(profile_id: str = "software-task", custom_dir: str = "") -> ProfileSpec:
    base_dir = custom_dir if custom_dir else BUILTIN_PROFILES_DIR
    path = os.path.join(base_dir, f"{profile_id}.yaml")
    return load_profile_from_file(path)
