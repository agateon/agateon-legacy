"""Agateon v0.9.0 M3 Command-Stream Observation Adapter (TAG0054 Wave 1).

Bridges passive command-stream telemetry (`agate-cmdstream-*.py` JSONL observations)
into the v0.9.0 Control-Plane `RuntimeStore` as structured `cmdstream_observed` events,
keeping execution control (`ExecutionAdapter`) and telemetry observation cleanly separated.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from typing import Any

from agate.runtime.store import RuntimeStore


@dataclass(frozen=True)
class CmdStreamRecord:
    """Normalized command-stream telemetry entry."""

    cmd: str
    exit_code: int
    duration_ms: int = 0
    phase: str = ""
    ts: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class CmdStreamObserver:
    """Ingests command-stream JSONL logs into RuntimeStore as operational telemetry events."""

    def __init__(self, store: RuntimeStore) -> None:
        self.store = store

    def ingest_jsonl_file(
        self,
        task_id: str,
        dispatch_id: str,
        jsonl_path: str,
    ) -> list[CmdStreamRecord]:
        if not os.path.isfile(jsonl_path):
            return []
        records: list[CmdStreamRecord] = []
        with open(jsonl_path, encoding="utf-8", errors="replace") as fh:
            for raw_line in fh:
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                if not isinstance(obj, dict):
                    continue
                rec = CmdStreamRecord(
                    cmd=str(obj.get("cmd") or obj.get("command") or ""),
                    exit_code=int(obj.get("exit_code", obj.get("rc", 0))),
                    duration_ms=int(obj.get("duration_ms", 0)),
                    phase=str(obj.get("phase", "")),
                    ts=str(obj.get("ts", "")),
                )
                records.append(rec)
                self.store.append_event(
                    task_id=task_id,
                    entity_type="dispatch",
                    entity_id=dispatch_id,
                    event_type="cmdstream_observed",
                    payload=rec.to_dict(),
                )
        return records
