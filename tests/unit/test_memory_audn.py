"""Contract tests for T105 (G2-C4): Vendor-neutral 3-layer local AUDN memory library."""

from __future__ import annotations

from pathlib import Path

import pytest

from agateon.control.memory import (
    MemoryAction,
    MemoryManager,
    MemoryValidationError,
    MemoryWriteProposal,
    compute_memory_entry_id,
)
from agateon.domain.models import MemoryEntry, MemoryLayer
from agateon.storage import SQLiteLedger


def _make_store(tmp_path: Path) -> SQLiteLedger:
    return SQLiteLedger(tmp_path / "agateon_state" / "agateon.sqlite3")


@pytest.mark.contract("G2-C4")
def test_audn_four_actions_idempotency_and_zero_dirty_duplicates(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    manager = MemoryManager(store)

    # 1. ADD
    add_res = manager.put(
        MemoryLayer.USER_PREFERENCE,
        "output.language",
        "Prefer concise Chinese summaries.",
        source_ref="goal:g2-init",
        goal_id="goal-g2",
    )
    assert add_res.action == MemoryAction.ADD
    assert add_res.entry is not None
    assert add_res.previous_entry is None
    assert add_res.event_hash
    assert add_res.entry.entry_id == compute_memory_entry_id(
        MemoryLayer.USER_PREFERENCE, "output.language"
    )

    # 2. NOOP on semantically identical write (whitespace normalized), zero duplicates
    noop_res = manager.put(
        MemoryLayer.USER_PREFERENCE,
        "  output.language  ",
        "Prefer   concise Chinese summaries. ",
        source_ref="goal:g2-repeat",
        goal_id="goal-g2",
    )
    assert noop_res.action == MemoryAction.NOOP
    assert noop_res.entry == add_res.entry
    assert len(manager.list_entries(layer=MemoryLayer.USER_PREFERENCE, scope_key="output.language")) == 1

    # 3. UPDATE overwrites in place under same canonical entry_id without dirty duplicates
    upd_res = manager.put(
        MemoryLayer.USER_PREFERENCE,
        "output.language",
        "Prefer concise Chinese summaries with bullet evidence.",
        source_ref="goal:g2-refine",
        goal_id="goal-g2",
    )
    assert upd_res.action == MemoryAction.UPDATE
    assert upd_res.entry is not None
    assert upd_res.entry.entry_id == add_res.entry.entry_id
    assert upd_res.previous_entry is not None
    assert upd_res.previous_entry.content == "Prefer concise Chinese summaries."
    assert len(manager.list_entries(layer=MemoryLayer.USER_PREFERENCE, scope_key="output.language")) == 1

    # 4. DELETE removes entry completely so it is no longer retrievable
    del_res = manager.delete(
        MemoryLayer.USER_PREFERENCE,
        "output.language",
        source_ref="user:explicit-forget",
        goal_id="goal-g2",
    )
    assert del_res.action == MemoryAction.DELETE
    assert del_res.entry is None
    assert del_res.previous_entry is not None
    assert manager.get_by_key(MemoryLayer.USER_PREFERENCE, "output.language") is None
    assert manager.search("Chinese") == []

    # Deleting an already-absent key is a clean NOOP
    del_noop = manager.delete(
        MemoryLayer.USER_PREFERENCE,
        "output.language",
        goal_id="goal-g2",
    )
    assert del_noop.action == MemoryAction.NOOP
    assert del_noop.entry is None

    # All AUDN writes are anchored in the hash-chain ledger
    events = store.list_events("goal-g2")
    event_types = [e.event_type for e in events]
    assert "memory_added" in event_types
    assert "memory_updated" in event_types
    assert "memory_deleted" in event_types
    assert "memory_audn_noop" in event_types
    assert store.verify_ledger_chain() is True


@pytest.mark.contract("G2-C4")
def test_three_layers_cross_harness_sharing_and_zero_project_pollution(tmp_path: Path) -> None:
    user_project = tmp_path / "user_project"
    user_project.mkdir()
    (user_project / "main.py").write_text("print('hello')\n", encoding="utf-8")

    store = _make_store(tmp_path)
    manager = MemoryManager(store)

    # Write across all 3 layers (simulating discoveries from OpenCode)
    manager.put(
        MemoryLayer.USER_PREFERENCE,
        "style.code_review",
        "Always check hexagonal boundaries first.",
        source_ref="harness:opencode",
        goal_id="goal-g2",
    )
    manager.put(
        MemoryLayer.WORKSPACE_KNOWLEDGE,
        "repo/agateon/test_cmd",
        "Run pytest -q -m 'not real_harness' for fast local regression.",
        source_ref="harness:opencode",
        goal_id="goal-g2",
    )
    manager.put(
        MemoryLayer.WORKSPACE_KNOWLEDGE,
        "repo/other_app/test_cmd",
        "Run npm test for frontend checks.",
        source_ref="harness:opencode",
        goal_id="goal-g2",
    )
    manager.put(
        MemoryLayer.CAPABILITY_INDEX,
        "skill/invoice-audit",
        "Verified AAIF skill for CSV invoice auditing.",
        source_ref="skill:sk-invoice-1",
        goal_id="goal-g2",
    )

    # Cross-Harness retrieval: DSH reads the exact same vendor-neutral local memories
    dsh_bundle = manager.build_harness_context_bundle(
        harness_id="dsh",
        workspace_key="repo/agateon",
    )
    assert dsh_bundle.harness_id == "dsh"
    keys = {e.scope_key for e in dsh_bundle.entries}
    assert keys == {"style.code_review", "repo/agateon/test_cmd", "skill/invoice-audit"}
    assert "repo/other_app/test_cmd" not in keys
    assert "harness=dsh" in dsh_bundle.rendered_markdown
    assert "hexagonal boundaries" in dsh_bundle.rendered_markdown

    # OpenCode reads the same shared memory bundle
    oc_bundle = manager.build_harness_context_bundle(
        harness_id="opencode",
        workspace_key="repo/agateon",
        query="pytest",
    )
    assert [e.scope_key for e in oc_bundle.entries] == ["repo/agateon/test_cmd"]

    # Zero pollution of user project directory
    assert sorted(p.name for p in user_project.iterdir()) == ["main.py"]
    assert store.verify_ledger_chain() is True


@pytest.mark.contract("G2-C4")
def test_audn_deduplicates_legacy_rows_and_validates_inputs(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    manager = MemoryManager(store)

    # Simulate two pre-existing legacy rows with non-canonical IDs for the same (layer, scope_key)
    store.save_memory_entry(
        MemoryEntry(
            entry_id="legacy-1",
            layer=MemoryLayer.WORKSPACE_KNOWLEDGE,
            scope_key="repo/agateon/python",
            content="Python 3.10",
            source_ref="legacy",
            updated_at="2026-12-01T00:00:00Z",
        )
    )
    store.save_memory_entry(
        MemoryEntry(
            entry_id="legacy-2",
            layer=MemoryLayer.WORKSPACE_KNOWLEDGE,
            scope_key="repo/agateon/python",
            content="Python 3.11",
            source_ref="legacy",
            updated_at="2026-12-02T00:00:00Z",
        )
    )

    res = manager.put(
        MemoryLayer.WORKSPACE_KNOWLEDGE,
        "repo/agateon/python",
        "Python 3.11+",
        source_ref="harness:dsh",
        goal_id="goal-g2",
    )
    assert res.action == MemoryAction.UPDATE
    assert set(res.deduplicated_ids) == {"legacy-1", "legacy-2"}
    remaining = manager.list_entries(
        layer=MemoryLayer.WORKSPACE_KNOWLEDGE,
        scope_key="repo/agateon/python",
    )
    assert len(remaining) == 1
    assert remaining[0].entry_id == compute_memory_entry_id(
        MemoryLayer.WORKSPACE_KNOWLEDGE, "repo/agateon/python"
    )

    # Direct delete_by_id removes the record and records audit event
    assert manager.delete_by_id(remaining[0].entry_id, goal_id="goal-g2") is True
    assert manager.get(remaining[0].entry_id) is None
    assert manager.delete_by_id(remaining[0].entry_id, goal_id="goal-g2") is False

    # Fail-Closed validation errors
    with pytest.raises(MemoryValidationError, match="scope_key"):
        manager.put(MemoryLayer.USER_PREFERENCE, "   ", "non-empty")

    with pytest.raises(MemoryValidationError, match="content"):
        manager.apply_audn(
            MemoryWriteProposal(
                layer=MemoryLayer.USER_PREFERENCE,
                scope_key="valid.key",
                content="   ",
                delete=False,
            )
        )

    with pytest.raises(MemoryValidationError, match="harness_id"):
        manager.build_harness_context_bundle(harness_id="   ")
