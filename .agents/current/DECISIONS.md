# Cross-Session Decisions Ledger — Goal G2（<= 80 行）

> 追加式记录跨轮架构/接口决策与环境避坑点（每条 1–2 行，带任务 ID），防止隐式决策漂移与重复踩坑。开新 Goal 时随 `.agents/current/` 整目录归档。

- **[T000]** 严守六边形依赖倒置：`control/` 仅导入 `domain/` 与 `plugins/` 抽象端口；所有 M2 新增持久化接口必须先在 `src/agateon/plugins/protocols.py` 的 `StoragePort` 声明，再由 `src/agateon/storage/ledger.py` 实现。
- **[T000]** 严禁扩张 9 个一等概念：`Profile`、`Skill`、`PlanRevision`、`WorkUnit`、`MemoryEntry` 复用 `src/agateon/domain/models.py` 已有领域模型，如需增补字段保持向后兼容默认参数。
- **[T000]** DSH CmdStream 解析优先读 `message.isError`（顶层）与退出码信号，不可仅读 `content[0].isError`（历史实测该字段在顶层）。
- **[T101]** `src/agateon/plugins/protocols.py` 新增 `ControlPlaneStoragePort(GateStoragePort, Protocol)`，`SqliteLedgerStore` 通过幂等 `_SCHEMA_V2_SQL` 落地 `profiles`/`skills`/`plan_revisions`/`work_units`/`memory_entries`/`attempts` 六表；`COMPLETED` 态 `WorkUnit` 写保护与 `record_attempt_intent`/`recover_pending_attempts`（`PENDING`→`UNKNOWN`）已全量走 WAL 与哈希链审计。
