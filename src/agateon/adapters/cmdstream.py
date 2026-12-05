"""Normalized CmdStream JSON-line parser for Harness adapters.

Strict hexagonal boundary:
- Only imports stdlib and `agateon.domain`.
"""

from __future__ import annotations

import json
from typing import Any

from agateon.domain.models import CmdStreamEvent


def _truncate(text: str, limit: int = 240) -> str:
    cleaned = " ".join(text.split())
    if len(cleaned) <= limit:
        return cleaned
    return f"{cleaned[: limit - 3]}..."


def parse_opencode_json_line(line: str) -> CmdStreamEvent | None:
    """Parse a single line of `opencode run --format json` output into a CmdStreamEvent."""
    stripped = line.strip()
    if not stripped:
        return None

    try:
        payload = json.loads(stripped)
    except ValueError:
        return CmdStreamEvent(
            kind="raw_output",
            summary=_truncate(stripped),
            raw_type="text/plain",
        )

    if not isinstance(payload, dict):
        return CmdStreamEvent(
            kind="raw_output",
            summary=_truncate(str(payload)),
            raw_type=type(payload).__name__,
        )

    raw_type = str(payload.get("type") or payload.get("event") or "unknown")
    part: dict[str, Any] = payload.get("part") if isinstance(payload.get("part"), dict) else {}

    if raw_type in {"text", "message", "assistant_text"}:
        text = str(part.get("text") or payload.get("text") or payload.get("content") or "")
        return CmdStreamEvent(kind="assistant_text", summary=_truncate(text), raw_type=raw_type)

    if raw_type in {"tool_use", "tool_call"}:
        tool_name = str(part.get("tool") or payload.get("tool") or payload.get("name") or "tool")
        state = part.get("state") if isinstance(part.get("state"), dict) else {}
        status = str(state.get("status") or payload.get("status") or "called")
        return CmdStreamEvent(
            kind="tool_call",
            summary=_truncate(f"{tool_name} ({status})"),
            raw_type=raw_type,
        )

    if raw_type in {"tool_result"}:
        tool_name = str(part.get("tool") or payload.get("tool") or "tool")
        output = str(part.get("output") or payload.get("output") or "")
        return CmdStreamEvent(
            kind="tool_result",
            summary=_truncate(f"{tool_name}: {output}" if output else tool_name),
            raw_type=raw_type,
        )

    if raw_type in {"step_start", "step_finish"}:
        reason = str(part.get("reason") or payload.get("reason") or raw_type)
        return CmdStreamEvent(kind="lifecycle", summary=_truncate(reason), raw_type=raw_type)

    if raw_type in {"error", "fatal"}:
        err = payload.get("error")
        if isinstance(err, dict):
            msg = str(err.get("message") or err.get("name") or err)
        else:
            msg = str(err or payload.get("message") or "unknown error")
        return CmdStreamEvent(kind="error", summary=_truncate(msg), raw_type=raw_type)

    return CmdStreamEvent(
        kind="event",
        summary=_truncate(str(payload.get("message") or payload.get("summary") or raw_type)),
        raw_type=raw_type,
    )
