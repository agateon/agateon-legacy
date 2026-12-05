"""Skill supply-chain verification and zero-pollution `.agents/skills/` provisioning.

Implements T005 control-plane skill governance:
- Verifies SKILL.md source_uri, pinned_version, SHA-256 digest, lifecycle state,
  and declared_permissions (third-party executable scripts are BLOCKED unless OS
  sandbox status is PASS).
- Injects verified skills exclusively into the isolated workspace's `.agents/skills/`
  directory (never mutating `source_dir`).
- Strips injected `.agents/skills/` cleanly before controlled write-back so user
  project directories remain 100% free of skill residue.

Strict hexagonal boundary:
- Only imports stdlib, `agateon.domain`, and `agateon.plugins`.
- Never imports `agateon.storage`, `agateon.isolation`, or `agateon.adapters`.
"""

from __future__ import annotations

import contextlib
import hashlib
import shutil
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from agateon.domain.models import (
    IsolatedWorkspace,
    SandboxStatus,
    SkillLifecycle,
    SkillPackage,
)

SKILL_INJECTION_ROOT = ".agents/skills"


class SkillSupplyChainError(ValueError):
    """Raised when a SkillPackage fails supply-chain, integrity, or permission checks."""


@dataclass(frozen=True, slots=True)
class SkillInjectionManifest:
    """Audit manifest of skills injected into an isolated workspace for one run."""

    injected_skill_ids: tuple[str, ...]
    injected_hashes: tuple[str, ...]
    injected_rel_dirs: tuple[str, ...]
    strip_paths: tuple[str, ...]
    created_agents_dir: bool
    created_skills_root: bool


def compute_skill_sha256(content: bytes | str) -> str:
    """Compute canonical SHA-256 hex digest for SKILL.md content."""
    raw = content.encode("utf-8") if isinstance(content, str) else content
    return hashlib.sha256(raw).hexdigest()


def parse_skill_frontmatter(content: str) -> dict[str, Any]:
    """Parse minimal YAML frontmatter from SKILL.md without third-party dependencies."""
    lines = content.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    meta: dict[str, Any] = {}
    for line in lines[1:]:
        stripped = line.strip()
        if stripped == "---":
            return meta
        if not stripped or stripped.startswith("#") or ":" not in stripped:
            continue
        key, raw_val = stripped.split(":", 1)
        key = key.strip()
        val = raw_val.strip().strip('"').strip("'")
        if val.lower() == "true":
            meta[key] = True
        elif val.lower() == "false":
            meta[key] = False
        else:
            meta[key] = val
    return {}


def _validate_skill_name(name: str) -> str:
    cleaned = name.strip()
    if not cleaned or "/" in cleaned or "\\" in cleaned or ".." in cleaned or cleaned in {".", ""}:
        raise SkillSupplyChainError(f"Invalid skill name (path traversal blocked): {name!r}")
    return cleaned


def verify_skill_package(
    skill: SkillPackage,
    skill_file: Path,
    *,
    sandbox_status: SandboxStatus = SandboxStatus.PASS,
    require_verified_lifecycle: bool = False,
) -> str:
    """Verify SkillPackage supply-chain metadata, SHA-256 integrity, and sandbox permissions.

    Returns the verified SHA-256 digest of `skill_file`.
    """
    _validate_skill_name(skill.name)

    if not skill.source_uri.strip():
        raise SkillSupplyChainError(f"Skill {skill.skill_id} missing source_uri")
    if not skill.pinned_version.strip():
        raise SkillSupplyChainError(f"Skill {skill.skill_id} missing pinned_version")

    if skill.lifecycle_state == SkillLifecycle.REVOKED:
        raise SkillSupplyChainError(f"Skill {skill.skill_id} ({skill.name}) is REVOKED")
    if require_verified_lifecycle and skill.lifecycle_state != SkillLifecycle.VERIFIED:
        raise SkillSupplyChainError(
            f"Skill {skill.skill_id} lifecycle is {skill.lifecycle_state.value}, expected verified"
        )

    has_scripts = bool(skill.declared_permissions.get("scripts", False))
    if has_scripts and sandbox_status != SandboxStatus.PASS:
        raise SkillSupplyChainError(
            f"Skill {skill.skill_id} declares executable scripts and is BLOCKED "
            f"under non-PASS sandbox status ({sandbox_status.value})"
        )

    if not skill_file.is_file():
        raise SkillSupplyChainError(f"Skill file not found: {skill_file}")

    actual_bytes = skill_file.read_bytes()
    actual_sha = compute_skill_sha256(actual_bytes)
    if actual_sha != skill.sha256:
        raise SkillSupplyChainError(
            f"SHA-256 mismatch for skill {skill.skill_id}: "
            f"expected {skill.sha256}, got {actual_sha}"
        )

    frontmatter = parse_skill_frontmatter(actual_bytes.decode("utf-8"))
    if frontmatter.get("name") and str(frontmatter["name"]) != skill.name:
        raise SkillSupplyChainError(
            f"SKILL.md frontmatter name {frontmatter['name']!r} does not match "
            f"SkillPackage.name {skill.name!r}"
        )

    return actual_sha


class SkillProvisioner:
    """Injects verified AAIF SKILL.md packages into isolated workspaces with zero residue."""

    def inject_into_workspace(
        self,
        ws: IsolatedWorkspace,
        skills: Sequence[tuple[SkillPackage, Path]],
        *,
        sandbox_status: SandboxStatus = SandboxStatus.PASS,
        require_verified_lifecycle: bool = False,
    ) -> SkillInjectionManifest:
        """Verify and inject skills into `<ws.working_dir>/.agents/skills/<name>/SKILL.md`."""
        working_root = Path(ws.working_dir).resolve()
        agents_dir = working_root / ".agents"
        skills_root = working_root / SKILL_INJECTION_ROOT

        created_agents_dir = not agents_dir.exists()
        created_skills_root = not skills_root.exists()

        verified_entries: list[tuple[SkillPackage, Path, str]] = []
        seen_names: set[str] = set()
        for skill, skill_file in skills:
            safe_name = _validate_skill_name(skill.name)
            if safe_name in seen_names:
                raise SkillSupplyChainError(f"Duplicate skill name in injection set: {safe_name}")
            seen_names.add(safe_name)
            digest = verify_skill_package(
                skill,
                skill_file,
                sandbox_status=sandbox_status,
                require_verified_lifecycle=require_verified_lifecycle,
            )
            verified_entries.append((skill, skill_file, digest))

        injected_ids: list[str] = []
        injected_hashes: list[str] = []
        injected_rel_dirs: list[str] = []

        for skill, skill_file, digest in verified_entries:
            target_dir = (skills_root / skill.name).resolve()
            try:
                target_dir.relative_to(working_root)
            except ValueError as exc:
                raise SkillSupplyChainError(f"Skill target escapes workspace: {target_dir}") from exc

            target_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(skill_file, target_dir / "SKILL.md")
            injected_ids.append(skill.skill_id)
            injected_hashes.append(digest)
            injected_rel_dirs.append(f"{SKILL_INJECTION_ROOT}/{skill.name}")

        strip_paths: tuple[str, ...] = tuple(injected_rel_dirs)
        if created_skills_root and injected_rel_dirs:
            strip_paths = (SKILL_INJECTION_ROOT, *injected_rel_dirs)

        return SkillInjectionManifest(
            injected_skill_ids=tuple(injected_ids),
            injected_hashes=tuple(injected_hashes),
            injected_rel_dirs=tuple(injected_rel_dirs),
            strip_paths=strip_paths,
            created_agents_dir=created_agents_dir,
            created_skills_root=created_skills_root,
        )

    def strip_injected_skills(
        self,
        ws: IsolatedWorkspace,
        manifest: SkillInjectionManifest,
    ) -> list[str]:
        """Remove all injected skill files from `ws.working_dir`, leaving zero residue."""
        working_root = Path(ws.working_dir).resolve()
        removed: list[str] = []

        for rel_dir in manifest.injected_rel_dirs:
            target = (working_root / rel_dir).resolve()
            try:
                target.relative_to(working_root)
            except ValueError:
                continue
            if target.exists():
                shutil.rmtree(target)
                removed.append(rel_dir)

        skills_root = working_root / SKILL_INJECTION_ROOT
        if manifest.created_skills_root and skills_root.exists():
            with contextlib.suppress(OSError):
                skills_root.rmdir()

        agents_dir = working_root / ".agents"
        if manifest.created_agents_dir and agents_dir.exists():
            with contextlib.suppress(OSError):
                agents_dir.rmdir()

        return removed
