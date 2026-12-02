"""Agateon v0.9.0 M3 DeepSeek Harness (DSH) ExecutionAdapter & Cordis Plugin Bridge (TAG0054 Wave 1).

Supports two DSH interoperability modes:
  1. `dsh acp` / Headless CLI execution (`DshAdapter`): launches `dsh` in headless/ACP
     mode inside the isolated Git Worktree, parses structured JSONL/exit events, and
     supports model selection (`supports_model_override=True`).
  2. Native Cordis control-plane plugin contract (`validate_dsh_cordis_preset_dict`):
     verifies that DSH preset & control-plane plugin manifests meet DSH >= 0.2.2-rc.5
     invariants (`persona.config.prefix` present, `tool-subagent` declares
     `modelSelection: true` and `modelDiscovery: true`, `tool-subagent-control` declares
     `interrupt: true`, and banned legacy keys `list-agents` / `backgroundMode` are absent).
"""

from __future__ import annotations

from typing import Any

from agate.adapters.base import AdapterCapabilities
from agate.adapters.subprocess_cli import SubprocessCliAdapter
from agate.core.models import DispatchContract


class DshCordisContractError(ValueError):
    """Raised when a DSH Cordis preset or plugin manifest violates DSH >= 0.2.2-rc.5 contract."""


def build_dsh_acp_command(
    contract: DispatchContract,
    context_view_path: str,
    workdir: str,
    dsh_executable: str = "dsh",
    model_override: str | None = None,
) -> list[str]:
    """Construct `dsh acp` headless invocation argv for one Dispatch."""
    cmd = [
        dsh_executable,
        "acp",
        "--headless",
        "--cwd",
        workdir,
        "--context-file",
        context_view_path,
        "--dispatch-id",
        contract.dispatch_id,
    ]
    if model_override:
        cmd.extend(["--model", model_override])
    return cmd


def validate_dsh_cordis_preset_rows(rows: list[dict[str, Any]]) -> list[str]:
    """Validate DSH Cordis preset rows against DSH 0.2.x compatibility invariants.

    Returns a list of error strings (empty list == valid).
    """
    errors: list[str] = []
    if not isinstance(rows, list) or not rows:
        return ["DSH Cordis preset 必须为非空列表"]

    has_persona_prefix = False
    has_subagent_model_sel = False
    has_subagent_interrupt = False

    def _walk(items: list[dict[str, Any]]) -> None:
        nonlocal has_persona_prefix, has_subagent_model_sel, has_subagent_interrupt
        for row in items:
            if not isinstance(row, dict):
                continue
            r_id = str(row.get("id", ""))
            r_name = str(row.get("name", ""))
            cfg = row.get("config")

            if "list-agents" in r_name:
                errors.append(
                    f"禁止挂载已移除的子路径 {r_name!r}（DSH 0.2.2-rc.5 起已由 tool-subagent-control 根入口注册）"
                )
            if r_id == "persona" and isinstance(cfg, dict):
                if isinstance(cfg.get("prefix"), str) and cfg["prefix"].strip():
                    has_persona_prefix = True
                if "text" in cfg:
                    errors.append("DSH persona 禁止使用已废弃的 'text' 字段，必须使用 'prefix'")
            if r_id == "tool-subagent" and isinstance(cfg, dict):
                if "backgroundMode" in cfg or "enableRunInBackground" in cfg:
                    errors.append("DSH tool-subagent 禁止包含已废弃的 backgroundMode / enableRunInBackground")
                if cfg.get("modelSelection") is True and cfg.get("modelDiscovery") is True:
                    has_subagent_model_sel = True
            if r_id == "tool-subagent-control" and isinstance(cfg, dict) and cfg.get("interrupt") is True:
                has_subagent_interrupt = True

            if row.get("group") is True and isinstance(cfg, list):
                _walk(cfg)

    _walk(rows)
    if not has_persona_prefix:
        errors.append("缺少 persona.config.prefix 必填声明")
    if not has_subagent_model_sel:
        errors.append("tool-subagent 必须同时声明 modelSelection: true 与 modelDiscovery: true")
    if not has_subagent_interrupt:
        errors.append("tool-subagent-control 必须显式声明 interrupt: true")
    return errors


class DshAdapter(SubprocessCliAdapter):
    """ExecutionAdapter for DeepSeek Harness (`dsh acp` / Headless CLI)."""

    def __init__(
        self,
        name: str = "dsh",
        dsh_executable: str = "dsh",
        model_override: str | None = None,
        default_timeout_seconds: int = 180,
        custom_command_builder: Any = None,
    ) -> None:
        self.dsh_executable = dsh_executable
        self.model_override = model_override
        builder = custom_command_builder or (
            lambda contract, view_path, wd: build_dsh_acp_command(
                contract,
                view_path,
                wd,
                dsh_executable=self.dsh_executable,
                model_override=self.model_override,
            )
        )
        super().__init__(
            name=name,
            command_builder=builder,
            default_timeout_seconds=default_timeout_seconds,
        )

    def discover_capabilities(self) -> AdapterCapabilities:
        return AdapterCapabilities(
            supports_cancel=True,
            supports_reconcile_by_ref=True,
            supports_timeout=True,
            supports_structured_exit=True,
            supports_model_override=True,
            isolation_mode="worktree",
        )
