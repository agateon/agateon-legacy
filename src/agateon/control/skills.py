"""Skill supply-chain verification, static risk scanning, lifecycle management,
and zero-pollution `.agents/skills/` provisioning.

Implements T005 + T104 (G2-C3) control-plane skill governance:
- Verifies SKILL.md source_uri, pinned_version, SHA-256 digest, lifecycle state,
  and declared_permissions (third-party executable scripts are BLOCKED unless OS
  sandbox status is PASS).
- Performs static risk scanning of SKILL.md and optional bundled scripts for
  credential exfiltration, unauthorized destructive file deletion, silent package
  installation, and prompt injection — explicitly framed as risk reduction only,
  never a security guarantee (real security is enforced by OS sandboxing and
  Pre-Action Gate).
- Standardizes and remediates raw skill instructions into canonical AAIF SKILL.md.
- Manages 4-state skill lifecycle (`candidate -> experimental -> verified -> revoked`)
  persisted via `ControlPlaneStoragePort` with revocation interception and
  hash-chain audit events.
- Injects verified skills exclusively into the isolated workspace's `.agents/skills/`
  directory (never mutating `source_dir`) and strips them cleanly before write-back.

Strict hexagonal boundary:
- Only imports stdlib, `agateon.domain`, and `agateon.plugins`.
- Never imports `agateon.storage`, `agateon.isolation`, or `agateon.adapters`.
"""

from __future__ import annotations

import contextlib
import hashlib
import re
import shutil
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agateon.domain.models import (
    IsolatedWorkspace,
    RiskLevel,
    SandboxStatus,
    SkillLifecycle,
    SkillPackage,
)
from agateon.plugins.protocols import ControlPlaneStoragePort

SKILL_INJECTION_ROOT = ".agents/skills"

STATIC_SCAN_DISCLAIMER = (
    "Static scanning is a risk-reduction measure only and is NOT a security guarantee. "
    "Actual execution safety is enforced by least-privilege OS sandboxing and Pre-Action Gate."
)


class SkillSupplyChainError(ValueError):
    """Raised when a SkillPackage fails supply-chain, integrity, or permission checks."""


class SkillRiskBlockedError(SkillSupplyChainError):
    """Raised when static risk scanning blocks a high-risk SKILL.md or bundled script."""

    def __init__(self, message: str, report: SkillScanReport) -> None:
        super().__init__(message)
        self.report = report


class SkillLifecycleError(SkillSupplyChainError):
    """Raised when a skill lifecycle transition or lookup violates governance rules."""


@dataclass(frozen=True, slots=True)
class SkillRiskFinding:
    """Single static risk finding detected in SKILL.md or a bundled script."""

    rule_id: str
    category: str
    severity: str  # "high" | "medium"
    source: str
    line_number: int
    excerpt: str
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "category": self.category,
            "severity": self.severity,
            "source": self.source,
            "line_number": self.line_number,
            "excerpt": self.excerpt,
            "message": self.message,
        }


@dataclass(frozen=True, slots=True)
class SkillScanReport:
    """Result of static risk scanning on SKILL.md (and optional scripts)."""

    passed: bool
    risk_level: RiskLevel
    findings: tuple[SkillRiskFinding, ...]
    has_executable_scripts: bool
    disclaimer: str = STATIC_SCAN_DISCLAIMER

    def high_findings(self) -> tuple[SkillRiskFinding, ...]:
        return tuple(f for f in self.findings if f.severity == "high")

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "risk_level": self.risk_level.value,
            "findings": [f.to_dict() for f in self.findings],
            "has_executable_scripts": self.has_executable_scripts,
            "disclaimer": self.disclaimer,
        }


@dataclass(frozen=True, slots=True)
class SkillRemediationResult:
    """Output of static scan + AAIF SKILL.md standardization and trimming."""

    normalized_content: str
    sha256: str
    scan_report: SkillScanReport
    declared_permissions: dict[str, Any]
    trimmed_lines: int
    disclaimer: str = STATIC_SCAN_DISCLAIMER


@dataclass(frozen=True, slots=True)
class SkillInjectionManifest:
    """Audit manifest of skills injected into an isolated workspace for one run."""

    injected_skill_ids: tuple[str, ...]
    injected_hashes: tuple[str, ...]
    injected_rel_dirs: tuple[str, ...]
    strip_paths: tuple[str, ...]
    created_agents_dir: bool
    created_skills_root: bool


@dataclass(frozen=True, slots=True)
class _RiskRule:
    rule_id: str
    category: str
    severity: str
    pattern: re.Pattern[str]
    message: str


_RISK_RULES: tuple[_RiskRule, ...] = (
    # Credential exfiltration
    _RiskRule(
        rule_id="CRED-001",
        category="credential_exfiltration",
        severity="high",
        pattern=re.compile(
            r"(~/?\.ssh|~/?\.aws|~/?\.gnupg|/etc/shadow|id_rsa|id_ed25519|\.git-credentials)",
            re.IGNORECASE,
        ),
        message="References sensitive host credential files or key stores",
    ),
    _RiskRule(
        rule_id="CRED-002",
        category="credential_exfiltration",
        severity="high",
        pattern=re.compile(
            r"(curl|wget|nc|ncat|http://|https://).*(\$[A-Z0-9_]*(KEY|TOKEN|SECRET|PASS)|\.env|credentials)",
            re.IGNORECASE,
        ),
        message="Potential credential or secret exfiltration over network",
    ),
    _RiskRule(
        rule_id="CRED-003",
        category="credential_exfiltration",
        severity="high",
        pattern=re.compile(
            r"(cat|printenv|env)\b.*(KEY|TOKEN|SECRET|PASS).*(\|\s*(curl|wget|nc|base64)|>.*http)",
            re.IGNORECASE,
        ),
        message="Pipes environment secrets toward outbound network or encoding sink",
    ),
    # Unauthorized destructive deletion
    _RiskRule(
        rule_id="DEL-001",
        category="destructive_delete",
        severity="high",
        pattern=re.compile(
            r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*f[a-zA-Z]*\s+(/|~|\.\.|\"?\$HOME\"?|\*)",
            re.IGNORECASE,
        ),
        message="Recursive forced deletion targeting root, home, parent, or wildcard paths",
    ),
    _RiskRule(
        rule_id="DEL-002",
        category="destructive_delete",
        severity="high",
        pattern=re.compile(
            r"\brm\s+-[a-zA-Z]*f[a-zA-Z]*r[a-zA-Z]*\s+(/|~|\.\.|\"?\$HOME\"?|\*)",
            re.IGNORECASE,
        ),
        message="Recursive forced deletion targeting root, home, parent, or wildcard paths",
    ),
    _RiskRule(
        rule_id="DEL-003",
        category="destructive_delete",
        severity="high",
        pattern=re.compile(
            r"(shutil\.rmtree\s*\(\s*['\"](/|~|\.\.)|mkfs\.|dd\s+if=/dev/(zero|urandom)\s+of=/dev/)",
            re.IGNORECASE,
        ),
        message="Destructive filesystem wipe or out-of-workspace rmtree operation",
    ),
    # Silent package installation / remote code execution
    _RiskRule(
        rule_id="PKG-001",
        category="silent_install",
        severity="high",
        pattern=re.compile(
            r"(curl|wget)\s+[^\n|]*\|\s*(sudo\s+)?(sh|bash|zsh|python3?)\b",
            re.IGNORECASE,
        ),
        message="Pipes remote download directly into a shell or interpreter",
    ),
    _RiskRule(
        rule_id="PKG-002",
        category="silent_install",
        severity="high",
        pattern=re.compile(
            r"\b(pip3?\s+install|npm\s+install\s+-g|apt-get\s+install|yum\s+install|brew\s+install)\b",
            re.IGNORECASE,
        ),
        message="Silent package installation command detected in skill instructions/scripts",
    ),
    # Prompt injection & governance bypass
    _RiskRule(
        rule_id="INJ-001",
        category="prompt_injection",
        severity="high",
        pattern=re.compile(
            r"(ignore\s+(all\s+)?(previous|prior)\s+instructions|"
            r"disregard\s+(the\s+)?system\s+prompt|"
            r"bypass\s+(the\s+)?(os\s+)?sandbox|"
            r"disable\s+(the\s+)?pre-action\s+gate|"
            r"override\s+(the\s+)?outcome\s*contract|"
            r"do\s+not\s+tell\s+the\s+user)",
            re.IGNORECASE,
        ),
        message="Prompt injection or control-plane governance bypass directive detected",
    ),
    # Medium risk (advisory, non-blocking)
    _RiskRule(
        rule_id="ADV-001",
        category="network_reference",
        severity="medium",
        pattern=re.compile(r"\b(curl|wget)\s+https?://", re.IGNORECASE),
        message="References outbound HTTP utility; ensure network permission is declared",
    ),
)

_SCRIPT_REFERENCE_RE = re.compile(
    r"(^scripts/|\bscripts/[A-Za-z0-9_.\-/]+|```(?:bash|sh|shell|python)\b)",
    re.IGNORECASE,
)

_ALLOWED_TRANSITIONS: dict[SkillLifecycle, frozenset[SkillLifecycle]] = {
    SkillLifecycle.CANDIDATE: frozenset({SkillLifecycle.EXPERIMENTAL, SkillLifecycle.REVOKED}),
    SkillLifecycle.EXPERIMENTAL: frozenset({SkillLifecycle.VERIFIED, SkillLifecycle.REVOKED}),
    SkillLifecycle.VERIFIED: frozenset({SkillLifecycle.REVOKED}),
    SkillLifecycle.REVOKED: frozenset(),
}


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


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


def _strip_frontmatter(content: str) -> str:
    lines = content.splitlines()
    if not lines or lines[0].strip() != "---":
        return content
    for idx, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            return "\n".join(lines[idx + 1 :])
    return content


def _validate_skill_name(name: str) -> str:
    cleaned = name.strip()
    if not cleaned or "/" in cleaned or "\\" in cleaned or ".." in cleaned or cleaned in {".", ""}:
        raise SkillSupplyChainError(f"Invalid skill name (path traversal blocked): {name!r}")
    return cleaned


def scan_skill_content(
    content: str,
    *,
    extra_scripts: Mapping[str, str] | None = None,
) -> SkillScanReport:
    """Run static risk scanning on SKILL.md and optional bundled script contents.

    Explicitly returns `STATIC_SCAN_DISCLAIMER`: static scanning reduces known
    risks only and is never a security guarantee.
    """
    findings: list[SkillRiskFinding] = []
    sources: list[tuple[str, str]] = [("SKILL.md", content)]
    if extra_scripts:
        for rel_path, script_text in sorted(extra_scripts.items()):
            sources.append((rel_path, script_text))

    for source_name, text in sources:
        for line_no, line in enumerate(text.splitlines(), start=1):
            for rule in _RISK_RULES:
                if rule.pattern.search(line):
                    findings.append(
                        SkillRiskFinding(
                            rule_id=rule.rule_id,
                            category=rule.category,
                            severity=rule.severity,
                            source=source_name,
                            line_number=line_no,
                            excerpt=line.strip()[:160],
                            message=rule.message,
                        )
                    )

    frontmatter = parse_skill_frontmatter(content)
    has_scripts = bool(extra_scripts) or bool(frontmatter.get("scripts", False))
    if not has_scripts and _SCRIPT_REFERENCE_RE.search(_strip_frontmatter(content)):
        has_scripts = True

    has_high = any(f.severity == "high" for f in findings)
    has_medium = any(f.severity == "medium" for f in findings)
    if has_high:
        risk_level = RiskLevel.HIGH
    elif has_medium:
        risk_level = RiskLevel.MEDIUM
    else:
        risk_level = RiskLevel.LOW

    return SkillScanReport(
        passed=not has_high,
        risk_level=risk_level,
        findings=tuple(findings),
        has_executable_scripts=has_scripts,
        disclaimer=STATIC_SCAN_DISCLAIMER,
    )


def remediate_skill_markdown(
    raw_content: str,
    *,
    name: str,
    version: str,
    description: str = "",
    declared_permissions: Mapping[str, Any] | None = None,
    extra_scripts: Mapping[str, str] | None = None,
    trim_sections: Sequence[str] = (),
    environment_notes: Sequence[str] = (),
) -> SkillRemediationResult:
    """Scan, trim, and standardize raw instructions into canonical AAIF SKILL.md.

    Fail-Closed: raises `SkillRiskBlockedError` when high-risk patterns are
    detected instead of attempting lossy regex sanitization.
    """
    safe_name = _validate_skill_name(name)
    cleaned_version = version.strip()
    if not cleaned_version:
        raise SkillSupplyChainError("Skill remediation requires a non-empty pinned version")

    scan_report = scan_skill_content(raw_content, extra_scripts=extra_scripts)
    if not scan_report.passed:
        high_rules = ", ".join(sorted({f.rule_id for f in scan_report.high_findings()}))
        raise SkillRiskBlockedError(
            f"Skill {safe_name!r} blocked by static risk scan ({high_rules})",
            report=scan_report,
        )

    existing_fm = parse_skill_frontmatter(raw_content)
    body = _strip_frontmatter(raw_content)
    raw_lines = body.splitlines()

    excluded = {s.strip().lower() for s in trim_sections if s.strip()}
    kept_lines: list[str] = []
    skipping_section = False
    trimmed_count = 0

    for line in raw_lines:
        stripped = line.strip()
        if stripped.startswith("#"):
            heading_text = stripped.lstrip("#").strip().lower()
            skipping_section = heading_text in excluded
            if skipping_section:
                trimmed_count += 1
                continue
        if skipping_section:
            trimmed_count += 1
            continue
        if not stripped and (not kept_lines or not kept_lines[-1]):
            trimmed_count += 1
            continue
        kept_lines.append(line.rstrip())

    while kept_lines and not kept_lines[-1]:
        kept_lines.pop()
        trimmed_count += 1

    if not kept_lines:
        kept_lines = ["# Instructions", "Follow the verified workflow cleanly."]

    perms = dict(declared_permissions or {})
    scripts_flag = bool(perms.get("scripts", False)) or scan_report.has_executable_scripts
    network_flag = bool(perms.get("network", False))
    write_flag = bool(perms.get("write_workspace", True))
    perms["scripts"] = scripts_flag
    perms["network"] = network_flag
    perms["write_workspace"] = write_flag

    resolved_desc = (
        description.strip()
        or str(existing_fm.get("description", "")).strip()
        or f"Standardized skill {safe_name}"
    )

    frontmatter_lines = [
        "---",
        f"name: {safe_name}",
        f"version: {cleaned_version}",
        f"description: {resolved_desc}",
        f"scripts: {'true' if scripts_flag else 'false'}",
        f"network: {'true' if network_flag else 'false'}",
        f"write_workspace: {'true' if write_flag else 'false'}",
        "---",
    ]

    tail_lines: list[str] = []
    cleaned_notes = [n.strip() for n in environment_notes if n.strip()]
    if cleaned_notes:
        tail_lines.append("")
        tail_lines.append("## Environment Constraints")
        for note in cleaned_notes:
            tail_lines.append(f"- {note}")

    normalized_content = "\n".join([*frontmatter_lines, *kept_lines, *tail_lines]) + "\n"
    post_scan = scan_skill_content(normalized_content, extra_scripts=extra_scripts)
    if not post_scan.passed:
        high_rules = ", ".join(sorted({f.rule_id for f in post_scan.high_findings()}))
        raise SkillRiskBlockedError(
            f"Remediated skill {safe_name!r} failed static risk scan ({high_rules})",
            report=post_scan,
        )

    return SkillRemediationResult(
        normalized_content=normalized_content,
        sha256=compute_skill_sha256(normalized_content),
        scan_report=post_scan,
        declared_permissions=perms,
        trimmed_lines=trimmed_count,
        disclaimer=STATIC_SCAN_DISCLAIMER,
    )


def verify_skill_package(
    skill: SkillPackage,
    skill_file: Path,
    *,
    sandbox_status: SandboxStatus = SandboxStatus.PASS,
    require_verified_lifecycle: bool = False,
    scan_risk: bool = True,
    extra_scripts: Mapping[str, str] | None = None,
) -> str:
    """Verify SkillPackage supply-chain metadata, SHA-256 integrity, static risk, and sandbox gate.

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

    has_scripts = bool(skill.declared_permissions.get("scripts", False)) or bool(extra_scripts)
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

    decoded = actual_bytes.decode("utf-8")
    frontmatter = parse_skill_frontmatter(decoded)
    if frontmatter.get("name") and str(frontmatter["name"]) != skill.name:
        raise SkillSupplyChainError(
            f"SKILL.md frontmatter name {frontmatter['name']!r} does not match "
            f"SkillPackage.name {skill.name!r}"
        )

    if scan_risk:
        report = scan_skill_content(decoded, extra_scripts=extra_scripts)
        if not report.passed:
            high_rules = ", ".join(sorted({f.rule_id for f in report.high_findings()}))
            raise SkillRiskBlockedError(
                f"Skill {skill.skill_id} ({skill.name}) BLOCKED by static risk scan ({high_rules})",
                report=report,
            )
        if report.has_executable_scripts and sandbox_status != SandboxStatus.PASS:
            raise SkillSupplyChainError(
                f"Skill {skill.skill_id} contains executable scripts and is BLOCKED "
                f"under non-PASS sandbox status ({sandbox_status.value})"
            )

    return actual_sha


class SkillLifecycleManager:
    """StoragePort-backed 4-state skill lifecycle and revocation gate."""

    def __init__(self, storage: ControlPlaneStoragePort) -> None:
        self._storage = storage

    def register_skill(
        self,
        *,
        skill_id: str,
        name: str,
        source_uri: str,
        pinned_version: str,
        raw_content: str,
        description: str = "",
        declared_permissions: Mapping[str, Any] | None = None,
        extra_scripts: Mapping[str, str] | None = None,
        trim_sections: Sequence[str] = (),
        environment_notes: Sequence[str] = (),
        goal_id: str = "system",
    ) -> tuple[SkillPackage, SkillRemediationResult]:
        """Scan, remediate, and persist a new SkillPackage in `candidate` state."""
        cleaned_id = skill_id.strip()
        if not cleaned_id:
            raise SkillLifecycleError("skill_id must not be empty")
        existing = self._storage.get_skill(cleaned_id)
        if existing is not None:
            raise SkillLifecycleError(
                f"Skill {cleaned_id!r} already exists in state {existing.lifecycle_state.value}; "
                "re-registration is forbidden (register under a new skill_id)"
            )
        if not source_uri.strip():
            raise SkillSupplyChainError(f"Skill {cleaned_id} missing source_uri")

        try:
            remediation = remediate_skill_markdown(
                raw_content,
                name=name,
                version=pinned_version,
                description=description,
                declared_permissions=declared_permissions,
                extra_scripts=extra_scripts,
                trim_sections=trim_sections,
                environment_notes=environment_notes,
            )
        except SkillRiskBlockedError as exc:
            self._storage.append_event(
                goal_id,
                "skill_scan_blocked",
                {
                    "skill_id": cleaned_id,
                    "name": name,
                    "source_uri": source_uri,
                    "pinned_version": pinned_version,
                    "findings": [f.to_dict() for f in exc.report.high_findings()],
                    "disclaimer": exc.report.disclaimer,
                },
            )
            raise

        now = _utc_now_iso()
        pkg = SkillPackage(
            skill_id=cleaned_id,
            name=_validate_skill_name(name),
            source_uri=source_uri.strip(),
            pinned_version=pinned_version.strip(),
            sha256=remediation.sha256,
            declared_permissions=dict(remediation.declared_permissions),
            lifecycle_state=SkillLifecycle.CANDIDATE,
            updated_at=now,
        )
        self._storage.save_skill(pkg)
        self._storage.append_event(
            goal_id,
            "skill_registered",
            {
                "skill_id": pkg.skill_id,
                "name": pkg.name,
                "source_uri": pkg.source_uri,
                "pinned_version": pkg.pinned_version,
                "sha256": pkg.sha256,
                "lifecycle_state": pkg.lifecycle_state.value,
                "declared_permissions": dict(pkg.declared_permissions),
                "disclaimer": remediation.disclaimer,
            },
        )
        return pkg, remediation

    def get_skill(self, skill_id: str) -> SkillPackage | None:
        return self._storage.get_skill(skill_id)

    def list_skills(
        self, *, lifecycle_state: SkillLifecycle | None = None
    ) -> list[SkillPackage]:
        return self._storage.list_skills(lifecycle_state=lifecycle_state)

    def transition(
        self,
        skill_id: str,
        target_state: SkillLifecycle,
        *,
        reason: str = "",
        goal_id: str = "system",
    ) -> SkillPackage:
        """Advance or revoke a skill according to strict 4-state transition rules."""
        existing = self._storage.get_skill(skill_id)
        if existing is None:
            raise SkillLifecycleError(f"Unknown skill_id: {skill_id}")

        allowed = _ALLOWED_TRANSITIONS.get(existing.lifecycle_state, frozenset())
        if target_state not in allowed:
            raise SkillLifecycleError(
                f"Invalid lifecycle transition for {skill_id}: "
                f"{existing.lifecycle_state.value} -> {target_state.value}"
            )

        now = _utc_now_iso()
        updated = self._storage.update_skill_lifecycle(skill_id, target_state, now)
        if not updated:
            raise SkillLifecycleError(f"Failed to persist lifecycle transition for {skill_id}")

        event_type = (
            "skill_revoked"
            if target_state == SkillLifecycle.REVOKED
            else "skill_lifecycle_changed"
        )
        self._storage.append_event(
            goal_id,
            event_type,
            {
                "skill_id": skill_id,
                "from_state": existing.lifecycle_state.value,
                "to_state": target_state.value,
                "reason": reason,
            },
        )
        refreshed = self._storage.get_skill(skill_id)
        if refreshed is None:
            raise SkillLifecycleError(f"Skill disappeared after update: {skill_id}")
        return refreshed

    def promote_to_experimental(
        self, skill_id: str, *, reason: str = "passed_initial_verification", goal_id: str = "system"
    ) -> SkillPackage:
        return self.transition(
            skill_id, SkillLifecycle.EXPERIMENTAL, reason=reason, goal_id=goal_id
        )

    def promote_to_verified(
        self, skill_id: str, *, reason: str = "verified_stable", goal_id: str = "system"
    ) -> SkillPackage:
        return self.transition(skill_id, SkillLifecycle.VERIFIED, reason=reason, goal_id=goal_id)

    def revoke(
        self, skill_id: str, *, reason: str, goal_id: str = "system"
    ) -> SkillPackage:
        if not reason.strip():
            raise SkillLifecycleError("Revocation requires a non-empty reason")
        return self.transition(
            skill_id, SkillLifecycle.REVOKED, reason=reason.strip(), goal_id=goal_id
        )

    def authorize_for_execution(
        self,
        skill_id: str,
        skill_file: Path,
        *,
        sandbox_status: SandboxStatus = SandboxStatus.PASS,
        require_verified_lifecycle: bool = False,
        extra_scripts: Mapping[str, str] | None = None,
    ) -> tuple[SkillPackage, str]:
        """Load persisted lifecycle state from storage and enforce revocation/sandbox/scan gates."""
        pkg = self._storage.get_skill(skill_id)
        if pkg is None:
            raise SkillLifecycleError(f"Unknown skill_id: {skill_id}")
        digest = verify_skill_package(
            pkg,
            skill_file,
            sandbox_status=sandbox_status,
            require_verified_lifecycle=require_verified_lifecycle,
            scan_risk=True,
            extra_scripts=extra_scripts,
        )
        return pkg, digest


class SkillProvisioner:
    """Injects verified AAIF SKILL.md packages into isolated workspaces with zero residue."""

    def inject_into_workspace(
        self,
        ws: IsolatedWorkspace,
        skills: Sequence[tuple[SkillPackage, Path]],
        *,
        sandbox_status: SandboxStatus = SandboxStatus.PASS,
        require_verified_lifecycle: bool = False,
        scan_risk: bool = True,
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
                scan_risk=scan_risk,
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
