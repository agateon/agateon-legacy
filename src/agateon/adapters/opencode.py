"""Thin OpenCode HarnessAdapter implementation for Agateon v1.0.0.

Strict hexagonal boundary:
- Only imports stdlib, `agateon.domain`, `agateon.plugins`, and `agateon.adapters.cmdstream`.
- Never imports `agateon.storage`, `agateon.isolation`, or `agateon.control`.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from agateon.adapters.cmdstream import parse_opencode_json_line
from agateon.domain.models import (
    AttemptRequest,
    CmdStreamEvent,
    HarnessCapabilities,
    IsolatedWorkspace,
    SkillPackage,
)

# Minimal OpenCode auth/config paths relative to host $HOME.
# Explicitly excludes ~/.ssh, ~/.aws, ~/.gnupg, and ~/.config/agateon.
_MINIMAL_CREDENTIAL_RELPATHS: tuple[str, ...] = (
    ".local/share/opencode/auth.json",
    ".config/opencode/opencode.json",
    ".config/opencode/auth.json",
)

# Standard user-level installation paths for opencode when not on default PATH.
_FALLBACK_BIN_RELPATHS: tuple[str, ...] = (
    ".local/bin/opencode",
    ".opencode/bin/opencode",
)


def _is_under(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


class OpenCodeAdapter:
    """Real OpenCode CLI adapter implementing `HarnessAdapter` Protocol."""

    harness_id: str = "opencode"
    IS_REAL_HARNESS: bool = True

    def __init__(
        self,
        *,
        binary_path: str | None = None,
        tier_models: dict[str, str] | None = None,
    ) -> None:
        self._binary_path = binary_path
        self._tier_models: dict[str, str] = dict(tier_models or {})

    def _resolve_binary(self) -> str | None:
        if self._binary_path:
            candidate = Path(self._binary_path)
            if candidate.is_file():
                return str(candidate)
            return shutil.which(self._binary_path)
        found = shutil.which("opencode")
        if found:
            return found
        home = Path.home().expanduser().resolve()
        for rel in _FALLBACK_BIN_RELPATHS:
            candidate = home / rel
            if candidate.is_file():
                return str(candidate)
        return None

    def minimal_credential_mounts(self, host_home: Path | None = None) -> tuple[str, ...]:
        """Return existing minimal OpenCode credential/config paths for OS sandbox RO mounts."""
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
            bin_path = Path(binary)
            local_bin = base / ".local" / "bin"
            node_modules = base / ".local" / "lib" / "node_modules"
            if _is_under(bin_path, local_bin) and node_modules.is_dir():
                candidates.append(local_bin)
                candidates.append(node_modules)
            else:
                resolved = bin_path.resolve()
                if _is_under(resolved, base) and resolved.exists():
                    candidates.append(resolved)

        # Deduplicate and drop paths already covered by a mounted parent directory.
        unique = list(dict.fromkeys(candidates))
        dirs = [p for p in unique if p.is_dir()]
        filtered: list[str] = []
        for p in unique:
            if any(p != d and _is_under(p, d) for d in dirs):
                continue
            filtered.append(str(p))
        return tuple(filtered)

    def probe_capabilities(self) -> HarnessCapabilities:
        """Probe local `opencode` binary availability, version, and `--format json` support."""
        binary = self._resolve_binary()
        if not binary:
            return HarnessCapabilities(
                harness_id=self.harness_id,
                available=False,
                version="",
                supports_json_stream=False,
                supports_worktree=True,
                supports_os_sandbox=True,
                supports_skill_dir=True,
                tiers=("fast", "standard", "deep"),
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
                version = (ver_proc.stdout.strip() or ver_proc.stderr.strip()).splitlines()[0]
        except (OSError, subprocess.SubprocessError, IndexError):
            version = ""

        supports_json = False
        try:
            help_proc = subprocess.run(
                [binary, "run", "--help"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            combined_help = f"{help_proc.stdout}\n{help_proc.stderr}"
            supports_json = "--format" in combined_help and "json" in combined_help.lower()
        except (OSError, subprocess.SubprocessError):
            supports_json = False

        return HarnessCapabilities(
            harness_id=self.harness_id,
            available=True,
            version=version,
            supports_json_stream=supports_json,
            supports_worktree=True,
            supports_os_sandbox=True,
            supports_skill_dir=True,
            tiers=("fast", "standard", "deep"),
        )

    def prepare_skills(self, skills: list[SkillPackage], ws: IsolatedWorkspace) -> list[str]:
        """Return standard `.agents/skills` strip paths for OpenCode skill injection."""
        if not skills:
            return []
        return [".agents/skills"]

    def build_command(self, request: AttemptRequest) -> list[str]:
        """Build deterministic argv for `opencode run --format json`."""
        if not request.prompt.strip():
            raise ValueError("AttemptRequest.prompt must not be empty")
        binary = self._resolve_binary() or "opencode"
        argv: list[str] = [binary, "run", "--format", "json"]
        model = self._tier_models.get(request.tier)
        if model:
            argv.extend(["--model", model])
        argv.append(request.prompt)
        return argv

    def parse_stream_line(self, line: str) -> CmdStreamEvent | None:
        """Parse a JSON-line emitted by `opencode run --format json`."""
        return parse_opencode_json_line(line)
