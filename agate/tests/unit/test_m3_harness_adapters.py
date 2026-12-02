"""Unit tests for Agateon v0.9.0 M3 Wave 1: DSH Adapter (ACP/Headless + Cordis Preset/Plugin),
Claude Code / Codex / OpenCode CLI Harness Adapters, and CmdStreamObserver."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml
from agate.adapters.cli_harnesses import (
    ClaudeCodeAdapter,
    CodexCliAdapter,
    OpenCodeAdapter,
    classify_cli_harness_output,
)
from agate.adapters.cmdstream import CmdStreamObserver
from agate.adapters.dsh import (
    DshAdapter,
    build_dsh_acp_command,
    validate_dsh_cordis_preset_rows,
)
from agate.core.models import (
    CandidateSpec,
    IntentSpec,
    OutcomeCriterion,
    OutcomeSpec,
    ProfileSpec,
    ScopeSpec,
    VerifySpec,
)
from agate.runtime.engine import RuntimeEngine
from agate.runtime.store import RuntimeStore

REPO_ROOT = Path(__file__).resolve().parents[3]


def _load_cordis_yaml_ignoring_js_tag(path: Path) -> list[dict[str, object]]:
    class _CordisLoader(yaml.SafeLoader):
        pass

    _CordisLoader.add_constructor(
        "tag:yaml.org,2002:js",
        lambda loader, node: loader.construct_scalar(node),
    )
    with open(path, encoding="utf-8") as fh:
        return yaml.load(fh.read(), Loader=_CordisLoader)


def test_dsh_cordis_template_and_plugin_contract() -> None:
    cordis_path = REPO_ROOT / "agate" / "assets" / "templates" / "dsh" / "agent.cordis.yml"
    rows = _load_cordis_yaml_ignoring_js_tag(cordis_path)
    errors = validate_dsh_cordis_preset_rows(rows)
    assert errors == [], f"agent.cordis.yml contract violations: {errors}"

    # Verify negative cases caught by validate_dsh_cordis_preset_rows
    bad_rows = [
        {"id": "persona", "config": {"text": "old text key"}},
        {"id": "old-list", "name": "@deepseek-ai/dsh-tool-subagent-control/list-agents"},
        {"id": "tool-subagent", "config": {"backgroundMode": "continuable"}},
    ]
    bad_errs = validate_dsh_cordis_preset_rows(bad_rows)
    assert any("list-agents" in e for e in bad_errs)
    assert any("backgroundMode" in e for e in bad_errs)
    assert any("prefix" in e for e in bad_errs)

    plugin_js = REPO_ROOT / "agate" / "assets" / "templates" / "dsh" / "agate-runtime-plugin.js"
    assert plugin_js.is_file()
    js_text = plugin_js.read_text(encoding="utf-8")
    assert "agateon-runtime-control-plane" in js_text
    assert "ctx.provide('agateonRuntime')" in js_text


def test_cli_harness_output_classification_matrix() -> None:
    # 1. Rate-limit 429
    assert (
        classify_cli_harness_output("claude_code", 1, "", "Error 429: rate_limit exceeded")
        == "rate_limited_candidate"
    )
    # 2. Quota exhausted
    assert (
        classify_cli_harness_output("codex", 1, '{"error": "insufficient_quota"}', "")
        == "quota_exhausted"
    )
    # 3. Claude Code stream-json turn error -> infra_error
    assert (
        classify_cli_harness_output("claude_code", 1, '{"type":"result","is_error":true}', "")
        == "infra_error"
    )
    # 4. Codex bare top-level error -> infra_error
    assert (
        classify_cli_harness_output("codex", 1, '{"type": "error", "status": 400}', "")
        == "infra_error"
    )
    # 5. OpenCode unknown error without auth signal -> no_parseable_output
    assert (
        classify_cli_harness_output("opencode", 1, '{"type":"error","error":{"name":"UnknownError"}}', "")
        == "no_parseable_output"
    )
    # 6. P1-3 regression: exit_code == 0 with prose containing "429" or "502" must return None
    assert (
        classify_cli_harness_output(
            "claude_code",
            0,
            "Fixed HTTP 429 rate_limit retry logic and 502 handling in tests",
            "",
        )
        is None
    )
    # 7. Structured error marker on exit_code == 0 still caught
    assert (
        classify_cli_harness_output(
            "claude_code",
            0,
            '{"type":"result","is_error":true,"error":"429 rate_limit"}',
            "",
        )
        == "rate_limited_candidate"
    )


@pytest.mark.windows_smoke
def test_dsh_and_external_cli_adapters_with_cmdstream_observer(tmp_path: Path) -> None:
    store = RuntimeStore(str(tmp_path / "rt" / "state.db"))
    try:
        # Stub script simulating `dsh acp --headless` writing output and a cmdstream log
        fake_dsh = tmp_path / "fake_dsh.py"
        fake_dsh.write_text(
            "import pathlib, sys\n"
            "assert 'acp' in sys.argv and '--headless' in sys.argv\n"
            "pathlib.Path('dsh_out.txt').write_text('dsh success\\n', encoding='utf-8')\n",
            encoding="utf-8",
        )
        dsh_adapter = DshAdapter(
            custom_command_builder=lambda contract, view, wd: [
                sys.executable,
                str(fake_dsh),
                *build_dsh_acp_command(contract, view, wd, model_override="deepseek-reasoner")[1:],
            ]
        )
        claude_adapter = ClaudeCodeAdapter()
        codex_adapter = CodexCliAdapter()
        opencode_adapter = OpenCodeAdapter()

        assert dsh_adapter.discover_capabilities().supports_model_override is True
        assert claude_adapter.discover_capabilities().supports_model_override is True
        assert codex_adapter.discover_capabilities().supports_model_override is True
        assert opencode_adapter.discover_capabilities().supports_model_override is True

        engine = RuntimeEngine(
            store,
            str(tmp_path / "rt"),
            adapters={"dsh": dsh_adapter},
        )
        prof = ProfileSpec(
            profile_id="dsh-profile",
            profile_version="0.9.0-m3",
            policy_version="1.0",
            description="DSH test profile",
            candidates=[CandidateSpec(candidate_id="dsh-primary", adapter_name="dsh")],
            max_attempts=1,
        )
        engine.create_task(
            "T-DSH",
            "DSH ACP execution",
            IntentSpec(raw_input="run dsh acp headless"),
            OutcomeSpec(criteria=[OutcomeCriterion("c1", "dsh_out.txt created")]),
            prof,
        )
        engine.plan_work_unit(
            "wu_dsh",
            "T-DSH",
            "create dsh_out.txt",
            ScopeSpec(included_paths=["dsh_out.txt"]),
            expected_outputs=["dsh_out.txt"],
            verify_spec=VerifySpec(commands=[]),
            profile_id=prof.profile_id,
        )
        disp, rec = engine.execute_work_unit("wu_dsh", prof)
        assert disp.status == "SUCCEEDED"
        assert rec is not None and rec.verdict == "PASS"

        # Test CmdStreamObserver ingestion into RuntimeStore events
        cmdstream_jsonl = tmp_path / "cmdstream.jsonl"
        cmdstream_jsonl.write_text(
            json.dumps({"cmd": "pytest -q", "exit_code": 0, "duration_ms": 420, "phase": "verify"})
            + "\n",
            encoding="utf-8",
        )
        observer = CmdStreamObserver(store)
        ingested = observer.ingest_jsonl_file("T-DSH", disp.dispatch_id, str(cmdstream_jsonl))
        assert len(ingested) == 1
        assert ingested[0].cmd == "pytest -q"
        events = [e for e in store.list_events("T-DSH") if e.event_type == "cmdstream_observed"]
        assert len(events) == 1
        assert events[0].payload["duration_ms"] == 420
    finally:
        store.close()
