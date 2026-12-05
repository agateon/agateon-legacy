# HANDOFF — Goal G2（M2）

- **当前状态**：`T101`（`ControlPlaneStoragePort` 与 SQLite WAL Schema v2 持久化扩展及 Intent-Before-Dispatch `PENDING`→`UNKNOWN` 崩溃恢复）已由 `Agateon_gabc_00`（epoch 19）完成实施并流转至 `IN_REVIEW`。
- **锁状态**：本轮收口后将通过 `proto.py unlock` 释放为 `status: "unlocked"`，保留 `fencing_token: 19`。
- **关键变更**：
  - `src/agateon/plugins/protocols.py`：新增 `ControlPlaneStoragePort(GateStoragePort, Protocol)`，覆盖 Profile/Skill/PlanRevision/WorkUnit/MemoryEntry 与 Attempt Intent 持久化接口；
  - `src/agateon/storage/ledger.py`：新增幂等 `_SCHEMA_V2_SQL`（v1→v2 迁移）、六表 CRUD、`COMPLETED` 态 `WorkUnit` 不可变写保护及 `record_attempt_intent`/`complete_attempt`/`recover_pending_attempts`；
  - `tests/unit/test_ledger_and_gate.py`：补齐迁移兼容性、五实体读写更新、`COMPLETED` 不可变守卫及 Intent-Before-Dispatch 崩溃恢复单测。
- **下一轮唯一切入点**：认领 `T101` 的独立评审（`REVIEW` 模式），核查 `ControlPlaneStoragePort` 依赖倒置、Schema v2 迁移幂等性、`WorkUnit` 不可变守卫与 `PENDING`→`UNKNOWN` 恢复语义；通过则流转 `DONE` 并解锁 `T102`/`T104`/`T105`，不通过则退回 `TODO` 并令 `review_rounds + 1`。
