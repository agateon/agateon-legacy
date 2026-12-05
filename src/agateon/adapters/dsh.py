"""Thin DSH (DeepSeekHarness) HarnessAdapter implementation for Agateon v1.0.0.

Implements T106a (G2-C5):
- Executable probing (`dsh`) with honest `available=False` reporting when missing.
- Capability matrix detection (JSON stream, skill dir, worktree, OS sandbox).
- Behavioral `fast` / `standard` / `deep` tier routing (anti-fake-knob: every tier
  produces concrete model/budget/flag differences in `build_command`).
- Zero-pollution skill context provisioning strictly inside `ws.working_dir`
  (never touching `ws.source_dir`), returning exact `strip_paths` for write-back.

Strict hexagonal boundary:
- Only imports stdlib and `agateon.domain`.
- Never imports `agateon.storage`, `agateon.isolation`, or `agateon.control`.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from agateon.domain.models import (
    AttemptRequest,
    CmdStreamEvent,
    HarnessCapabilities,
    IsolatedWorkspace,
    SkillPackage,
)

# Minimal DSH auth/config paths relative to host $HOME.
# Explicitly excludes ~/.ssh, ~/.aws, ~/.gnupg, and ~/.config/agateon.
_MINIMAL_CREDENTIAL_RELPATHS: tuple[str, ...] = (
    ".config/dsh/config.json",
    ".config/dsh/auth.json",
    ".local/share/dsh/auth.json",
    ".dsh/config.json",
)

# Standard user-level installation paths for dsh when not on default PATH.
_FALLBACK_BIN_RELPATHS: tuple[str, ...] = (
    ".local/bin/dsh",
    ".dsh/bin/dsh",
    ".cargo/bin/dsh",
)

DSH_CONTEXT_SKILL_RELPATH = ".agents/dsh-skills-context.md"
DSH_SKILL_DIR_RELPATH = ".agents/skills"


@dataclass(frozen=True, slots=True)
class DshTierRoute:
    """Concrete CLI routing parameters for a DSH execution tier."""

    tier: str
    model: str
    max_turns: int
    reasoning_effort: str


DEFAULT_DSH_TIER_ROUTES: dict[str, DshTierRoute] = {
    "fast": DshTierRoute(
        tier="fast",
        model="deepseek-chat",
        max_turns=4,
        reasoning_effort="low",
    ),
    "standard": DshTierRoute(
        tier="standard",
        model="deepseek-chat",
        max_turns=12,
        reasoning_effort="medium",
    ),
    "deep": DshTierRoute(
        tier="deep",
        model="deepseek-reasoner",
        max_turns=24,
        reasoning_effort="high",
    ),
}


def _is_under(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


class DshAdapter:
    """Real DSH (DeepSeekHarness) CLI thin adapter implementing `HarnessAdapter` Protocol."""

    harness_id: str = "dsh"
    IS_REAL_HARNESS: bool = True

    def __init__(
        self,
        *,
        binary_path: str | None = None,
        tier_models: Mapping[str, str] | None = None,
        tier_routes: Mapping[str, DshTierRoute] | None = None,
        prefer_context_file_fallback: bool = False,
    ) -> None:
        self._binary_path = binary_path
        routes = dict(DEFAULT_DSH_TIER_ROUTES)
        if tier_routes:
            routes.update(tier_routes)
        if tier_models:
            for tier_name, model_name in tier_models.items():
                if tier_name not in routes:
                    raise ValueError(f"Unsupported DSH tier: {tier_name!r}")
                base = routes[tier_name]
                routes[tier_name] = DshTierRoute(
                    tier=base.tier,
                    model=model_name,
                    max_turns=base.max_turns,
                    reasoning_effort=base.reasoning_effort,
                )
        self._tier_routes: dict[str, DshTierRoute] = routes
        self._prefer_context_file_fallback = prefer_context_file_fallback

    def _resolve_binary(self) -> str | None:
        if self._binary_path:
            candidate = Path(self._binary_path)
            if candidate.is_file():
                return str(candidate)
            return shutil.which(self._binary_path)
        found = shutil.which("dsh")
        if found:
            return found
        home = Path.home().expanduser().resolve()
        for rel in _FALLBACK_BIN_RELPATHS:
            candidate = home / rel
            if candidate.is_file():
                return str(candidate)
        return None

    def minimal_credential_mounts(self, host_home: Path | None = None) -> tuple[str, ...]:
        """Return existing minimal DSH credential/config paths for OS sandbox RO mounts."""
        base = (host_home or Path.home()).expanduser().resolve()
        mounts: list[str] = []
        for rel in _MINIMAL_CREDENTIAL_RELPATHS:
            candidate = (base / rel).resolve()
            if _is_under(candidate, base) and candidate.exists():
                mounts.append(str(candidate))
        return tuple(mounts)

    def minimal_runtime_mounts(self, host_home: Path | None = None) -> tuple[str, ...]:
        """Return minimal credential mounts plus non-overlapping user-local binary mounts."""
        base = (host_home or Path.home()).expanduser().resolve()
        candidates: list[Path] = [Path(p) for p in self.minimal_credential_mounts(base)]

        binary = self._resolve_binary()
        if binary:
            resolved = Path(binary).resolve()
            if _is_under(resolved, base) and resolved.exists():
                candidates.append(resolved)

        unique = list(dict.fromkeys(candidates))
        dirs = [p for p in unique if p.is_dir()]
        filtered: list[str] = []
        for p in unique:
            if any(p != d and _is_under(p, d) for d in dirs):
                continue
            filtered.append(str(p))
        return tuple(filtered)

    def probe_capabilities(self) -> HarnessCapabilities:
        """Probe local `dsh` binary availability, version, and CLI capabilities honestly."""
        binary = self._resolve_binary()
        if not binary:
            return HarnessCapabilities(
                harness_id=self.harness_id,
                available=False,
                version="",
                supports_json_stream=False,
                supports_worktree=False,
                supports_os_sandbox=False,
                supports_skill_dir=False,
                tiers=tuple(self._tier_routes.keys()),
            )

        version = ""
        try:
            ver_proc = subprocess.run(
                [binary, "--version"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if ver_proc.returncode == 0:
                output = ver_proc.stdout.strip() or ver_proc.stderr.strip()
                if output:
                    version = output.splitlines()[0]
        except (OSError, subprocess.SubprocessError):
            version = ""

        combined_help = ""
        for help_args in (["run", "--help"], ["--help"]):
            try:
                help_proc = subprocess.run(
                    [binary, *help_args],
                    capture_output=True,
                    text=True,
                    timeout=5,
                    check=False,
                )
                combined_help += f"\n{help_proc.stdout}\n{help_proc.stderr}"
            except (OSError, subprocess.SubprocessError):
                continue

        lower_help = combined_help.lower()
        supports_json = (
            ("--output-format" in lower_help and "json" in lower_help)
            or ("--format" in lower_help and "json" in lower_help)
            or ("--json" in lower_help)
        )
        supports_skill_dir = (
            not self._prefer_context_file_fallback
            and (
                "--skill-dir" in lower_help
                or ".agents/skills" in lower_help
                or "--skills" in lower_help
            )
        )
        supports_worktree = "--worktree" in lower_help
        supports_os_sandbox = "--sandbox" in lower_help

        return HarnessCapabilities(
            harness_id=self.harness_id,
            available=True,
            version=version,
            supports_json_stream=supports_json,
            supports_worktree=supports_worktree,
            supports_os_sandbox=supports_os_sandbox,
            supports_skill_dir=supports_skill_dir,
            tiers=tuple(self._tier_routes.keys()),
        )

    def resolve_tier_route(self, tier: str) -> DshTierRoute:
        """Resolve concrete behavioral routing parameters for `fast`/`standard`/`deep`."""
        cleaned = tier.strip().lower()
        if cleaned not in self._tier_routes:
            supported = ", ".join(sorted(self._tier_routes))
            raise ValueError(f"Unsupported DSH tier {tier!r}; expected one of: {supported}")
        return self._tier_routes[cleaned]

    def prepare_skills(self, skills: list[SkillPackage], ws: IsolatedWorkspace) -> list[str]:
        """Prepare zero-pollution skill context strictly inside `ws.working_dir`.

        Returns the exact relative `strip_paths` to remove before controlled write-back
        so `ws.source_dir` remains 100% free of skill residue.
        """
        if not skills:
            return []

        working_root = Path(ws.working_dir).resolve()
        strip_paths: list[str] = [DSH_SKILL_DIR_RELPATH]

        if self._prefer_context_file_fallback or not (working_root / DSH_SKILL_DIR_RELPATH).is_dir():
            context_file = (working_root / DSH_CONTEXT_SKILL_RELPATH).resolve()
            if not _is_under(context_file, working_root):
                raise ValueError(f"Context skill file escapes workspace: {context_file}")
            context_file.parent.mkdir(parents=True, exist_ok=True)
            lines = [
                "# Agateon Ephemeral Skill Context (DSH)",
                "",
                "Attached verified skills for this isolated attempt:",
            ]
            for sk in skills:
                lines.append(
                    f"- `{sk.name}` (id={sk.skill_id}, version={sk.pinned_version}, "
                    f"lifecycle={sk.lifecycle_state.value}, sha256={sk.sha256[:12]})"
                )
            context_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
            strip_paths.append(DSH_CONTEXT_SKILL_RELPATH)

        return strip_paths

    def build_command(self, request: AttemptRequest) -> list[str]:
        """Build deterministic argv for `dsh` with behavioral tier routing."""
        if not request.prompt.strip():
            raise ValueError("AttemptRequest.prompt must not be empty")

        route = self.resolve_tier_route(request.tier)
        binary = self._resolve_binary() or "dsh"
        argv: list[str] = [
            binary,
            "run",
            "--output-format",
            "json",
            "--tier",
            route.tier,
            "--model",
            route.model,
            "--max-turns",
            str(route.max_turns),
            "--reasoning-effort",
            route.reasoning_effort,
        ]
        if request.read_only:
            argv.append("--read-only")
        if request.output_schema is not None:
            argv.extend(
                [
                    "--output-schema",
                    json.dumps(request.output_schema, sort_keys=True, separators=(",", ":")),
                ]
            )
        argv.append(request.prompt)
        return argv

    def parse_stream_line(self, line: str) -> CmdStreamEvent | None:
        """Basic JSON-line parser for DSH events (extended in T106b)."""
        stripped = line.strip()
        if not stripped:
            return None
        try:
            payload = json.loads(stripped)
        except ValueError:
            return CmdStreamEvent(kind="raw_output", summary=stripped[:240], raw_type="text/plain")
        if not isinstance(payload, dict):
            return CmdStreamEvent(
                kind="raw_output",
                summary=str(payload)[:240],
                raw_type=type(payload).__name__,
            )
        msg = payload.get("message")
        if isinstance(msg, dict) and msg.get("isError") is True:
            err_text = str(msg.get("error") or msg.get("content") or payload.get("error") or "error")
            return CmdStreamEvent(kind="error", summary=err_text[:240], raw_type="message.isError")
        raw_type = str(payload.get("type") or payload.get("event") or "unknown")
        summary = str(payload.get("text") or payload.get("summary") or raw_type)
        return CmdStreamEvent(kind="event", summary=summary[:240], raw_type=raw_type)
