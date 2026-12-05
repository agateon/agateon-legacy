"""Vendor-neutral 3-layer local AUDN memory library (T105 / G2-C4).

Implements Agateon v1.0.0 Concept 9 (`MemoryEntry`) control-plane management:
- Three transparent layers backed by `ControlPlaneStoragePort` (SQLite WAL):
  1. `user_preference`: user preferences & episodic conventions
  2. `workspace_knowledge`: project/workspace knowledge shared across all Harnesses
  3. `capability_index`: procedural capability index (verified Profiles & Skills)
- Write-time AUDN (Add / Update / Delete / Noop) conflict resolution keyed by
  `(layer, scope_key)` so repeated writes never produce dirty duplicates.
- Every mutating write (and AUDN decision) is anchored in the SHA-256 hash-chain
  audit ledger without writing any state files into the user's project directory.
- Vendor-neutral retrieval and read-only context bundle rendering for cross-Harness
  sharing (`opencode`, `dsh`, etc.).

Strict hexagonal boundary:
- Only imports stdlib, `agateon.domain`, and `agateon.plugins`.
- Never imports `agateon.storage`, `agateon.isolation`, or `agateon.adapters`.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from agateon.domain.models import MemoryEntry, MemoryLayer
from agateon.plugins.protocols import ControlPlaneStoragePort


class MemoryAction(StrEnum):
    """Write-time AUDN conflict resolution decision."""

    ADD = "ADD"
    UPDATE = "UPDATE"
    DELETE = "DELETE"
    NOOP = "NOOP"


class MemoryValidationError(ValueError):
    """Raised when a memory write proposal violates schema or key invariants."""


@dataclass(frozen=True, slots=True)
class MemoryWriteProposal:
    """Candidate memory write submitted by a user, control plane, or Harness."""

    layer: MemoryLayer
    scope_key: str
    content: str = ""
    source_ref: str = ""
    delete: bool = False
    goal_id: str = "system"


@dataclass(frozen=True, slots=True)
class MemoryAudnResult:
    """Outcome of write-time AUDN conflict resolution."""

    action: MemoryAction
    entry: MemoryEntry | None
    previous_entry: MemoryEntry | None
    deduplicated_ids: tuple[str, ...] = ()
    event_hash: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "action": self.action.value,
            "entry": _entry_to_dict(self.entry) if self.entry is not None else None,
            "previous_entry": (
                _entry_to_dict(self.previous_entry) if self.previous_entry is not None else None
            ),
            "deduplicated_ids": list(self.deduplicated_ids),
            "event_hash": self.event_hash,
        }


@dataclass(frozen=True, slots=True)
class MemoryContextBundle:
    """Vendor-neutral read-only memory bundle prepared for any Harness."""

    harness_id: str
    entries: tuple[MemoryEntry, ...]
    rendered_markdown: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "harness_id": self.harness_id,
            "entry_ids": [e.entry_id for e in self.entries],
            "entries": [_entry_to_dict(e) for e in self.entries],
            "rendered_markdown": self.rendered_markdown,
        }


_WHITESPACE_RE = re.compile(r"\s+")
_TOKEN_RE = re.compile(r"[A-Za-z0-9_.\-/]+|[\u4e00-\u9fff]+")


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _normalize_scope_key(scope_key: str) -> str:
    cleaned = scope_key.strip()
    if not cleaned:
        raise MemoryValidationError("MemoryEntry.scope_key must not be empty")
    return cleaned


def _normalize_content_for_compare(content: str) -> str:
    return _WHITESPACE_RE.sub(" ", content.strip())


def _entry_to_dict(entry: MemoryEntry) -> dict[str, Any]:
    return {
        "entry_id": entry.entry_id,
        "layer": entry.layer.value,
        "scope_key": entry.scope_key,
        "content": entry.content,
        "source_ref": entry.source_ref,
        "updated_at": entry.updated_at,
    }


def compute_memory_entry_id(layer: MemoryLayer, scope_key: str) -> str:
    """Compute a deterministic canonical entry_id for `(layer, scope_key)`."""
    normalized_key = _normalize_scope_key(scope_key)
    digest = _sha256_text(f"{layer.value}:{normalized_key}")[:16]
    return f"mem_{digest}"


class MemoryManager:
    """Transparent 3-layer local memory manager with write-time AUDN conflict resolution."""

    def __init__(self, storage: ControlPlaneStoragePort) -> None:
        self._storage = storage

    # ------------------------------------------------------------------
    # Write-time AUDN conflict resolution
    # ------------------------------------------------------------------

    def apply_audn(self, proposal: MemoryWriteProposal) -> MemoryAudnResult:
        """Apply a single AUDN (Add / Update / Delete / Noop) memory transition."""
        if not isinstance(proposal.layer, MemoryLayer):
            raise MemoryValidationError(f"Invalid MemoryLayer: {proposal.layer!r}")

        scope_key = _normalize_scope_key(proposal.scope_key)
        cleaned_content = proposal.content.strip()
        source_ref = proposal.source_ref.strip()
        goal_id = proposal.goal_id.strip() or "system"

        if not proposal.delete and not cleaned_content:
            raise MemoryValidationError(
                f"Memory content must not be empty for non-delete write ({proposal.layer.value}:{scope_key})"
            )

        existing = self._storage.list_memory_entries(layer=proposal.layer, scope_key=scope_key)
        canonical_id = compute_memory_entry_id(proposal.layer, scope_key)
        primary = existing[-1] if existing else None

        if proposal.delete:
            if not existing:
                event_hash = self._storage.append_event(
                    goal_id,
                    "memory_audn_noop",
                    {
                        "action": MemoryAction.NOOP.value,
                        "reason": "delete_target_absent",
                        "layer": proposal.layer.value,
                        "scope_key": scope_key,
                        "source_ref": source_ref,
                    },
                )
                return MemoryAudnResult(
                    action=MemoryAction.NOOP,
                    entry=None,
                    previous_entry=None,
                    deduplicated_ids=(),
                    event_hash=event_hash,
                )

            deleted_ids: list[str] = []
            for item in existing:
                if self._storage.delete_memory_entry(item.entry_id):
                    deleted_ids.append(item.entry_id)

            event_hash = self._storage.append_event(
                goal_id,
                "memory_deleted",
                {
                    "action": MemoryAction.DELETE.value,
                    "entry_ids": deleted_ids,
                    "layer": proposal.layer.value,
                    "scope_key": scope_key,
                    "source_ref": source_ref,
                    "previous_content_sha256": _sha256_text(primary.content) if primary else "",
                },
            )
            return MemoryAudnResult(
                action=MemoryAction.DELETE,
                entry=None,
                previous_entry=primary,
                deduplicated_ids=tuple(deleted_ids[1:]) if len(deleted_ids) > 1 else (),
                event_hash=event_hash,
            )

        now = _utc_now_iso()

        # ADD: no existing record for (layer, scope_key)
        if primary is None:
            new_entry = MemoryEntry(
                entry_id=canonical_id,
                layer=proposal.layer,
                scope_key=scope_key,
                content=cleaned_content,
                source_ref=source_ref,
                updated_at=now,
            )
            self._storage.save_memory_entry(new_entry)
            event_hash = self._storage.append_event(
                goal_id,
                "memory_added",
                {
                    "action": MemoryAction.ADD.value,
                    "entry_id": new_entry.entry_id,
                    "layer": new_entry.layer.value,
                    "scope_key": new_entry.scope_key,
                    "source_ref": new_entry.source_ref,
                    "content_sha256": _sha256_text(new_entry.content),
                },
            )
            return MemoryAudnResult(
                action=MemoryAction.ADD,
                entry=new_entry,
                previous_entry=None,
                deduplicated_ids=(),
                event_hash=event_hash,
            )

        # Clean up any legacy duplicate rows sharing the same (layer, scope_key)
        dedup_ids: list[str] = []
        for item in existing:
            if (
                item.entry_id not in {canonical_id, primary.entry_id}
                and self._storage.delete_memory_entry(item.entry_id)
            ):
                    dedup_ids.append(item.entry_id)

        same_content = _normalize_content_for_compare(primary.content) == _normalize_content_for_compare(
            cleaned_content
        )

        # NOOP: identical semantic content and already canonical with no duplicates
        if same_content and primary.entry_id == canonical_id and not dedup_ids:
            event_hash = self._storage.append_event(
                goal_id,
                "memory_audn_noop",
                {
                    "action": MemoryAction.NOOP.value,
                    "reason": "unchanged_content",
                    "entry_id": primary.entry_id,
                    "layer": primary.layer.value,
                    "scope_key": primary.scope_key,
                    "source_ref": source_ref or primary.source_ref,
                    "content_sha256": _sha256_text(primary.content),
                },
            )
            return MemoryAudnResult(
                action=MemoryAction.NOOP,
                entry=primary,
                previous_entry=primary,
                deduplicated_ids=(),
                event_hash=event_hash,
            )

        # UPDATE: replace in place under canonical_id and eliminate legacy id if different
        if primary.entry_id != canonical_id and self._storage.delete_memory_entry(primary.entry_id):
            dedup_ids.append(primary.entry_id)

        updated_entry = MemoryEntry(
            entry_id=canonical_id,
            layer=proposal.layer,
            scope_key=scope_key,
            content=cleaned_content,
            source_ref=source_ref or primary.source_ref,
            updated_at=now,
        )
        self._storage.save_memory_entry(updated_entry)
        event_hash = self._storage.append_event(
            goal_id,
            "memory_updated",
            {
                "action": MemoryAction.UPDATE.value,
                "entry_id": updated_entry.entry_id,
                "layer": updated_entry.layer.value,
                "scope_key": updated_entry.scope_key,
                "source_ref": updated_entry.source_ref,
                "previous_content_sha256": _sha256_text(primary.content),
                "content_sha256": _sha256_text(updated_entry.content),
                "deduplicated_ids": dedup_ids,
            },
        )
        return MemoryAudnResult(
            action=MemoryAction.UPDATE,
            entry=updated_entry,
            previous_entry=primary,
            deduplicated_ids=tuple(dedup_ids),
            event_hash=event_hash,
        )

    def put(
        self,
        layer: MemoryLayer,
        scope_key: str,
        content: str,
        *,
        source_ref: str = "",
        goal_id: str = "system",
    ) -> MemoryAudnResult:
        """Convenience AUDN upsert for `(layer, scope_key)`."""
        return self.apply_audn(
            MemoryWriteProposal(
                layer=layer,
                scope_key=scope_key,
                content=content,
                source_ref=source_ref,
                delete=False,
                goal_id=goal_id,
            )
        )

    def delete(
        self,
        layer: MemoryLayer,
        scope_key: str,
        *,
        source_ref: str = "",
        goal_id: str = "system",
    ) -> MemoryAudnResult:
        """Convenience AUDN deletion for `(layer, scope_key)`."""
        return self.apply_audn(
            MemoryWriteProposal(
                layer=layer,
                scope_key=scope_key,
                content="",
                source_ref=source_ref,
                delete=True,
                goal_id=goal_id,
            )
        )

    def delete_by_id(self, entry_id: str, *, goal_id: str = "system") -> bool:
        """Transparently delete a memory record by its `entry_id` with audit logging."""
        existing = self._storage.get_memory_entry(entry_id)
        if existing is None:
            return False
        deleted = self._storage.delete_memory_entry(entry_id)
        if deleted:
            self._storage.append_event(
                goal_id.strip() or "system",
                "memory_deleted",
                {
                    "action": MemoryAction.DELETE.value,
                    "entry_ids": [entry_id],
                    "layer": existing.layer.value,
                    "scope_key": existing.scope_key,
                    "source_ref": existing.source_ref,
                    "previous_content_sha256": _sha256_text(existing.content),
                },
            )
        return deleted

    # ------------------------------------------------------------------
    # Transparent Inspection, Retrieval & Cross-Harness Context Injection
    # ------------------------------------------------------------------

    def get(self, entry_id: str) -> MemoryEntry | None:
        return self._storage.get_memory_entry(entry_id)

    def get_by_key(self, layer: MemoryLayer, scope_key: str) -> MemoryEntry | None:
        normalized_key = _normalize_scope_key(scope_key)
        matches = self._storage.list_memory_entries(layer=layer, scope_key=normalized_key)
        return matches[-1] if matches else None

    def list_entries(
        self,
        *,
        layer: MemoryLayer | None = None,
        scope_key: str | None = None,
    ) -> list[MemoryEntry]:
        normalized_key = scope_key.strip() if scope_key is not None else None
        return self._storage.list_memory_entries(layer=layer, scope_key=normalized_key)

    def search(
        self,
        query: str = "",
        *,
        layers: Sequence[MemoryLayer] | None = None,
        scope_prefix: str | None = None,
        limit: int = 20,
    ) -> list[MemoryEntry]:
        """Search local memories deterministically across one or more layers."""
        if limit <= 0:
            return []

        layer_set = set(layers) if layers is not None else None
        prefix = scope_prefix.strip() if scope_prefix is not None else ""
        tokens = [t.lower() for t in _TOKEN_RE.findall(query)]

        candidates = self._storage.list_memory_entries()
        scored: list[tuple[int, str, MemoryEntry]] = []

        for entry in candidates:
            if layer_set is not None and entry.layer not in layer_set:
                continue
            if prefix and not entry.scope_key.startswith(prefix):
                continue

            if not tokens:
                scored.append((1, entry.updated_at, entry))
                continue

            haystack = f"{entry.scope_key} {entry.content} {entry.source_ref}".lower()
            hits = sum(1 for tok in tokens if tok in haystack)
            if hits > 0:
                scored.append((hits, entry.updated_at, entry))

        scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [item[2] for item in scored[:limit]]

    def build_harness_context_bundle(
        self,
        *,
        harness_id: str,
        workspace_key: str | None = None,
        query: str = "",
        layers: Sequence[MemoryLayer] | None = None,
        max_entries: int = 20,
    ) -> MemoryContextBundle:
        """Assemble a vendor-neutral, read-only memory bundle for any Harness."""
        cleaned_harness = harness_id.strip()
        if not cleaned_harness:
            raise MemoryValidationError("harness_id must not be empty")

        target_layers = tuple(layers) if layers is not None else (
            MemoryLayer.USER_PREFERENCE,
            MemoryLayer.WORKSPACE_KNOWLEDGE,
            MemoryLayer.CAPABILITY_INDEX,
        )

        selected: list[MemoryEntry] = []
        seen_ids: set[str] = set()

        for layer in target_layers:
            prefix = (
                workspace_key.strip()
                if (layer == MemoryLayer.WORKSPACE_KNOWLEDGE and workspace_key)
                else None
            )
            layer_matches = self.search(
                query=query,
                layers=(layer,),
                scope_prefix=prefix,
                limit=max_entries,
            )
            for entry in layer_matches:
                if entry.entry_id not in seen_ids and len(selected) < max_entries:
                    seen_ids.add(entry.entry_id)
                    selected.append(entry)

        lines: list[str] = [f"# Agateon Shared Memory Context (harness={cleaned_harness})"]
        for layer in target_layers:
            layer_items = [e for e in selected if e.layer == layer]
            if not layer_items:
                continue
            lines.append(f"## {layer.value}")
            for item in layer_items:
                suffix = f" (source: {item.source_ref})" if item.source_ref else ""
                lines.append(f"- [{item.scope_key}] {item.content}{suffix}")

        rendered = "\n".join(lines) + "\n"
        return MemoryContextBundle(
            harness_id=cleaned_harness,
            entries=tuple(selected),
            rendered_markdown=rendered,
        )
