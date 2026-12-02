"""Agateon v0.9.0 M4 Read-Only Legacy Workspace Task & Ledger Importer (TAG0055 Wave 1).

Imports historical v0.8x / v0.9x `agate-workspace/tasks/<TASK_DIR>/` directories
(`.state.yaml`, `P0-brief.md` / `P1-requirements.md`, and `gate-events.jsonl`) into
the v0.9.0 SQLite `RuntimeStore` while strictly guaranteeing **zero mutation** of any
files on disk in `agate-workspace/tasks/`.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from typing import Any

import yaml
from agate.core.models import (
    IntentSpec,
    OutcomeCriterion,
    OutcomeSpec,
    Task,
)
from agate.profiles.loader import load_builtin_profile
from agate.runtime.store import RuntimeStore


@dataclass
class LegacyImportSummary:
    """Summary of a read-only legacy tasks import run."""

    tasks_dir: str
    imported_tasks: int = 0
    skipped_existing_tasks: int = 0
    imported_ledger_files: int = 0
    imported_events: int = 0
    task_ids: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _map_legacy_phase_to_v09_status(phase: str, raw_status: str) -> str:
    st_low = raw_status.strip().lower()
    ph_up = phase.strip().upper()
    if st_low in ("done", "complete", "completed", "merged", "released") or ph_up in ("READY", "DONE", "COMPLETED"):
        return "COMPLETED"
    if st_low in ("blocked", "waiting"):
        return "BLOCKED"
    if st_low in ("failed", "error"):
        return "FAILED"
    if ph_up in ("P0", "DRAFT"):
        return "READY"
    return "ACTIVE"


def _extract_first_heading_or_title(task_dir: str, fallback: str) -> str:
    for fname in ("P0-brief.md", "P1-requirements.md", "P2-design.md"):
        fpath = os.path.join(task_dir, fname)
        if not os.path.isfile(fpath):
            continue
        try:
            with open(fpath, encoding="utf-8", errors="replace") as fh:
                for raw_line in fh:
                    line = raw_line.strip()
                    if line.startswith("#"):
                        return line.lstrip("#").strip()[:200] or fallback
        except OSError:
            continue
    return fallback


class LegacyWorkspaceImporter:
    """Read-only importer from `agate-workspace/tasks/` into `RuntimeStore`."""

    def __init__(self, store: RuntimeStore, default_profile_id: str = "software-task") -> None:
        self.store = store
        self.default_profile = load_builtin_profile(default_profile_id)

    def import_tasks_directory(
        self,
        tasks_root_dir: str,
        max_task_id: str | None = None,
    ) -> LegacyImportSummary:
        """Scan `tasks_root_dir` read-only and import tasks & `gate-events.jsonl` into SQLite.

        If `max_task_id` is provided (e.g. `'TAG0051'`), only directories whose task ID prefix
        is `<= max_task_id` are imported (allowing deterministic verification of the 44 historical
        pre-v0.9.0 tasks and 473 ledger events).
        """
        root_abs = os.path.abspath(tasks_root_dir)
        summary = LegacyImportSummary(tasks_dir=root_abs)
        if not os.path.isdir(root_abs):
            return summary

        entries = sorted(os.listdir(root_abs))
        for entry in entries:
            t_dir = os.path.join(root_abs, entry)
            if not os.path.isdir(t_dir):
                continue

            task_id_prefix = entry.split("-", 1)[0].strip()
            if max_task_id is not None and task_id_prefix > max_task_id:
                continue

            state_path = os.path.join(t_dir, ".state.yaml")
            raw_state: dict[str, Any] = {}
            if os.path.isfile(state_path):
                try:
                    with open(state_path, encoding="utf-8", errors="replace") as sf:
                        loaded = yaml.safe_load(sf.read())
                    if isinstance(loaded, dict):
                        raw_state = loaded
                except Exception:
                    raw_state = {}

            task_id = str(raw_state.get("task_id") or task_id_prefix or entry).strip()
            if self.store.get_task(task_id) is not None:
                summary.skipped_existing_tasks += 1
                continue

            phase = str(raw_state.get("phase") or "READY")
            raw_status = str(raw_state.get("status") or "")
            mapped_status = _map_legacy_phase_to_v09_status(phase, raw_status)
            title = _extract_first_heading_or_title(t_dir, fallback=entry)

            task = Task(
                task_id=task_id,
                title=title,
                intent=IntentSpec(
                    raw_input=f"Imported legacy task {entry} (phase={phase})",
                    source_refs=[entry],
                ),
                outcome=OutcomeSpec(
                    criteria=[
                        OutcomeCriterion(
                            criterion_id="legacy_audit",
                            description=f"Legacy task {entry} state={mapped_status}",
                        )
                    ]
                ),
                profile_id=self.default_profile.profile_id,
                profile_version=self.default_profile.profile_version,
                profile_sha256=self.default_profile.compute_sha256(),
                status="DRAFT",
            )
            self.store.create_task(task)
            self.store.transition_task(task_id, "READY", reason="legacy_import_ready")
            if mapped_status != "READY":
                self.store.transition_task(task_id, "ACTIVE", reason="legacy_import_active")
                if mapped_status in ("COMPLETED", "BLOCKED", "FAILED"):
                    self.store.transition_task(task_id, mapped_status, reason=f"legacy_phase:{phase}")

            summary.imported_tasks += 1
            summary.task_ids.append(task_id)

            ledger_path = os.path.join(t_dir, "gate-events.jsonl")
            if os.path.isfile(ledger_path):
                imported_ev = self._import_ledger_file_readonly(task_id, ledger_path)
                if imported_ev > 0:
                    summary.imported_ledger_files += 1
                    summary.imported_events += imported_ev

        return summary

    def _import_ledger_file_readonly(self, task_id: str, ledger_path: str) -> int:
        count = 0
        with open(ledger_path, encoding="utf-8", errors="replace") as lf:
            for line_no, raw_line in enumerate(lf, start=1):
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    ev_obj = json.loads(line)
                except Exception:
                    continue
                if not isinstance(ev_obj, dict):
                    continue
                ev_type = str(ev_obj.get("event") or "legacy_event")
                self.store.append_event(
                    task_id=task_id,
                    entity_type="legacy_ledger",
                    entity_id=f"{task_id}:L{line_no}",
                    event_type=f"legacy_{ev_type}",
                    payload=ev_obj,
                )
                count += 1
        return count
