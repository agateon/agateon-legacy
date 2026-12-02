"""Agateon v0.9.0 Read-Only Hash-Chain Ledger Exporter (BDD-6).

Exports SQLite `events` for a Task into a deterministic, hash-chained `gate-events.jsonl`
file that passes `agate/scripts/check-events.py` while strictly preserving SQLite DB bytes.
"""

from __future__ import annotations

import hashlib
import os
from typing import Any

from agate.core.models import canonical_json
from agate.runtime.store import RuntimeStore

# Same SHA-256("") constant used by agate_common.py and check-events.py
GENESIS_HASH = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
ALLOWED_DISPATCH_ROUTE_REASONS = {"launch_fail", "infra_error", "no_parseable_output"}


def _map_route_reason_to_legacy_code(reason: str) -> str | None:
    if not reason or reason == "initial_dispatch":
        return None
    if "launch_fail" in reason:
        return "launch_fail"
    if "no_parseable_output" in reason:
        return "no_parseable_output"
    return "infra_error"


def export_task_ledger(
    store: RuntimeStore,
    task_id: str,
    output_path: str,
    contract_level: int = 2,
) -> dict[str, Any]:
    """Read events for `task_id` from `store` and write hash-chained `gate-events.jsonl`.

    Read-only with respect to SQLite: performs zero writes to `store`.
    """
    events = store.list_events(task_id=task_id)
    out_abs = os.path.abspath(output_path)
    parent = os.path.dirname(out_abs)
    if parent:
        os.makedirs(parent, exist_ok=True)

    prev_hash = GENESIS_HASH
    lines: list[str] = []
    failed_by_wu: dict[str, list[dict[str, str]]] = {}
    last_cand_by_wu: dict[str, str] = {}

    for idx, ev in enumerate(events):
        record: dict[str, Any] = {
            "event": ev.event_type,
            "seq": ev.seq,
            "task_id": ev.task_id,
            "entity_type": ev.entity_type,
            "entity_id": ev.entity_id,
            "ts": ev.ts,
            "prev_hash": prev_hash,
        }
        if idx == 0 and ev.event_type == "task_created":
            record["contract_level"] = int(contract_level)
            record["resolver"] = "agate-rt"
            record["agate_version"] = "0.9.0"

        for k, v in ev.payload.items():
            if k not in record:
                record[k] = v

        if ev.event_type == "dispatch_route":
            wu_key = str(ev.payload.get("wu_id") or "_default_")
            wu_history = failed_by_wu.setdefault(wu_key, [])
            raw_reason = str(ev.payload.get("reason", ""))
            cur_cand = str(ev.payload.get("candidate_id", ""))
            legacy_code = _map_route_reason_to_legacy_code(raw_reason)
            if legacy_code is not None and legacy_code in ALLOWED_DISPATCH_ROUTE_REASONS:
                wu_history.append(
                    {
                        "candidate": last_cand_by_wu.get(wu_key) or cur_cand,
                        "reason": legacy_code,
                    }
                )
            last_cand_by_wu[wu_key] = cur_cand
            record["candidates_tried"] = list(wu_history)

        line_str = canonical_json(record)
        lines.append(line_str)
        prev_hash = hashlib.sha256(line_str.encode("utf-8")).hexdigest()

    content = ("\n".join(lines) + "\n") if lines else ""
    with open(out_abs, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)

    return {
        "task_id": task_id,
        "output_path": out_abs,
        "event_count": len(lines),
        "head_hash": prev_hash,
    }
