"""Normalized CmdStream JSON-line parsers and liveness/stall tracker for Harness adapters.

Strict hexagonal boundary:
- Only imports stdlib and `agateon.domain`.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from typing import Any

from agateon.domain.models import CmdStreamEvent


def _truncate(text: str, limit: int = 240) -> str:
    cleaned = " ".join(text.split())
    if len(cleaned) <= limit:
        return cleaned
    return f"{cleaned[: limit - 3]}..."


def _extract_content_text(content: Any) -> str:
    """Extract human-readable text from string or structured content blocks."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, Mapping):
                text = item.get("text") or item.get("content") or item.get("message")
                if text:
                    parts.append(str(text))
        return " ".join(parts)
    if isinstance(content, Mapping):
        return str(content.get("text") or content.get("message") or content)
    return ""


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


def extract_dsh_usage(payload: Mapping[str, Any]) -> dict[str, int] | None:
    """Extract normalized token usage counters from a DSH JSON payload if present."""
    candidates: list[Any] = [payload.get("usage")]
    msg = payload.get("message")
    if isinstance(msg, Mapping):
        candidates.append(msg.get("usage"))
    for raw in candidates:
        if not isinstance(raw, Mapping):
            continue
        inp = raw.get("input_tokens", raw.get("prompt_tokens"))
        out = raw.get("output_tokens", raw.get("completion_tokens"))
        total = raw.get("total_tokens")
        if inp is None and out is None and total is None:
            continue
        input_tokens = int(inp or 0)
        output_tokens = int(out or 0)
        total_tokens = int(total) if total is not None else input_tokens + output_tokens
        return {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": total_tokens,
        }
    return None


def extract_dsh_exit_code(payload: Mapping[str, Any]) -> int | None:
    """Extract integer exit code from a DSH JSON event if present."""
    raw = payload.get("exit_code", payload.get("exitCode"))
    if raw is None and isinstance(payload.get("result"), Mapping):
        res = payload["result"]
        raw = res.get("exit_code", res.get("exitCode"))
    if isinstance(raw, bool) or raw is None:
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def parse_dsh_json_line(line: str) -> CmdStreamEvent | None:
    """Parse a single line of DSH JSON-line output into normalized CmdStream IR.

    Priority rules (per DECISIONS.md [T000]):
    1. Always inspect top-level `message.isError` (and top-level `isError`) first;
       never rely solely on `content[0].isError`.
    2. Detect exit signals (`exit_code` / `exitCode` / `exit` / `done` / `result`).
    3. Tolerate malformed JSON and non-dict lines gracefully as `raw_output`.
    """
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
    msg = payload.get("message") if isinstance(payload.get("message"), dict) else None

    # 1. Top-level message.isError / isError takes strict precedence.
    top_msg_error = bool(msg is not None and msg.get("isError") is True)
    top_level_error = payload.get("isError") is True
    if top_msg_error or top_level_error:
        detail = ""
        if msg is not None:
            err_obj = msg.get("error")
            if isinstance(err_obj, dict):
                detail = str(err_obj.get("message") or err_obj.get("name") or err_obj)
            elif err_obj:
                detail = str(err_obj)
            if not detail:
                detail = str(msg.get("errorMessage") or _extract_content_text(msg.get("content")))
        if not detail:
            err_top = payload.get("error")
            if isinstance(err_top, dict):
                detail = str(err_top.get("message") or err_top.get("name") or err_top)
            elif err_top:
                detail = str(err_top)
            else:
                detail = _extract_content_text(payload.get("content")) or "DSH message error"
        return CmdStreamEvent(
            kind="error",
            summary=_truncate(detail),
            raw_type="message.isError" if top_msg_error else "isError",
        )

    # 2. Explicit exit signal events or exit_code fields.
    exit_code = extract_dsh_exit_code(payload)
    if exit_code is not None or raw_type in {"exit", "done", "session_end", "complete", "result"}:
        status_str = str(payload.get("status") or "").strip().lower()
        reason = str(payload.get("reason") or payload.get("status") or "")
        if (exit_code is not None and exit_code != 0) or (
            exit_code is None and status_str in {"error", "failed", "failure", "fatal", "timeout"}
        ):
            code_label = f"exit_code={exit_code}" if exit_code is not None else f"status={status_str}"
            summary = f"{code_label} ({reason})" if reason else code_label
            return CmdStreamEvent(kind="error", summary=_truncate(summary), raw_type="exit_signal")
        code_val = 0 if exit_code is None else exit_code
        summary = f"exit_code={code_val} ({reason})" if reason else f"exit_code={code_val}"
        return CmdStreamEvent(
            kind="lifecycle",
            summary=_truncate(summary),
            raw_type=raw_type if raw_type != "unknown" else "exit_signal",
        )

    # 3. Tool calls and tool results.
    if raw_type in {"tool_use", "tool_call"}:
        tool_name = str(payload.get("tool") or payload.get("name") or "tool")
        status = str(payload.get("status") or "called")
        return CmdStreamEvent(
            kind="tool_call",
            summary=_truncate(f"{tool_name} ({status})"),
            raw_type=raw_type,
        )

    if raw_type == "tool_result":
        tool_name = str(payload.get("tool") or payload.get("name") or "tool")
        output = _extract_content_text(payload.get("output") or payload.get("content"))
        summary = f"{tool_name}: {output}" if output else tool_name
        return CmdStreamEvent(kind="tool_result", summary=_truncate(summary), raw_type=raw_type)

    # 4. Explicit error/fatal event types.
    if raw_type in {"error", "fatal"}:
        err = payload.get("error")
        if isinstance(err, dict):
            detail = str(err.get("message") or err.get("name") or err)
        else:
            detail = str(err or payload.get("message") or "unknown error")
        return CmdStreamEvent(kind="error", summary=_truncate(detail), raw_type=raw_type)

    # 5. Assistant text / message events.
    if raw_type in {"assistant", "assistant_text", "text", "message"} or msg is not None:
        text = ""
        if msg is not None:
            text = _extract_content_text(msg.get("content")) or str(msg.get("text") or "")
        if not text:
            text = str(payload.get("text") or _extract_content_text(payload.get("content")) or "")
        return CmdStreamEvent(
            kind="assistant_text",
            summary=_truncate(text or raw_type),
            raw_type=raw_type,
        )

    if raw_type in {"step_start", "step_finish", "session_start", "heartbeat"}:
        reason = str(payload.get("reason") or payload.get("status") or raw_type)
        return CmdStreamEvent(kind="lifecycle", summary=_truncate(reason), raw_type=raw_type)

    return CmdStreamEvent(
        kind="event",
        summary=_truncate(str(payload.get("summary") or payload.get("status") or raw_type)),
        raw_type=raw_type,
    )


class DshCmdStreamTracker:
    """Tracks DSH CmdStream liveness, logical stall (repetitive output), exit signals, and usage."""

    def __init__(self, *, stall_threshold: int = 3) -> None:
        if stall_threshold < 2:
            raise ValueError("stall_threshold must be >= 2")
        self._stall_threshold = stall_threshold
        self._events: list[CmdStreamEvent] = []
        self._error_count = 0
        self._malformed_count = 0
        self._exit_code: int | None = None
        self._exited = False
        self._usage: dict[str, int] | None = None
        self._last_sig: tuple[str, str] | None = None
        self._repeat_run = 0
        self._max_repeat_run = 0
        self._stalled = False

    def feed_line(self, line: str) -> CmdStreamEvent | None:
        stripped = line.strip()
        if not stripped:
            return None

        payload: dict[str, Any] | None = None
        try:
            parsed_json = json.loads(stripped)
            if isinstance(parsed_json, dict):
                payload = parsed_json
            else:
                self._malformed_count += 1
        except ValueError:
            self._malformed_count += 1

        if payload is not None:
            usage = extract_dsh_usage(payload)
            if usage is not None:
                self._usage = usage
            code = extract_dsh_exit_code(payload)
            if code is not None:
                self._exit_code = code
                self._exited = True
            raw_type = str(payload.get("type") or payload.get("event") or "")
            if raw_type in {"exit", "done", "session_end", "complete", "result"}:
                self._exited = True

        event = parse_dsh_json_line(line)
        if event is None:
            return None

        self._events.append(event)
        if event.kind == "error":
            self._error_count += 1

        sig = (event.kind, event.summary)
        if sig == self._last_sig:
            self._repeat_run += 1
        else:
            self._last_sig = sig
            self._repeat_run = 1
        if self._repeat_run > self._max_repeat_run:
            self._max_repeat_run = self._repeat_run
        if self._repeat_run >= self._stall_threshold:
            self._stalled = True

        return event

    def feed_lines(self, lines: Iterable[str]) -> list[CmdStreamEvent]:
        out: list[CmdStreamEvent] = []
        for line in lines:
            ev = self.feed_line(line)
            if ev is not None:
                out.append(ev)
        return out

    @property
    def events(self) -> tuple[CmdStreamEvent, ...]:
        return tuple(self._events)

    @property
    def has_error(self) -> bool:
        return self._error_count > 0 or (self._exit_code is not None and self._exit_code != 0)

    @property
    def stalled(self) -> bool:
        return self._stalled

    @property
    def liveness_status(self) -> str:
        if self._stalled:
            return "stalled"
        if self.has_error:
            return "exited_error"
        if self._exited:
            return "completed"
        if self._events:
            return "active"
        return "idle"

    def summary(self) -> dict[str, Any]:
        usage_summary: dict[str, Any] = (
            {"status": "available", **self._usage}
            if self._usage is not None
            else {"status": "unavailable"}
        )
        return {
            "event_count": len(self._events),
            "error_count": self._error_count,
            "malformed_count": self._malformed_count,
            "has_error": self.has_error,
            "exited": self._exited,
            "exit_code": self._exit_code,
            "stalled": self._stalled,
            "max_consecutive_repeats": self._max_repeat_run,
            "liveness_status": self.liveness_status,
            "usage": usage_summary,
        }
