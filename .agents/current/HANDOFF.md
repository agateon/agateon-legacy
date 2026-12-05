# HANDOFF — Goal G2（M2）

- **当前状态**：Goal G2 已升级至 `.agents/PROTOCOL.md`（v6.4）并在 `dev/auto-dev` 就绪；G1 状态盒已整目录归档至 `.agents/archive/G1/`。
- **锁状态**：`.agents/lock.json` 为 `status: "unlocked"`，延续 `fencing_token: 18`（未归零）。
- **基线验证**：`./.agents/scripts/init.sh` 全绿（`ruff` 0 告警、`hygiene_check.py` 0 断链 0 陈旧口径、`47 passed`）。
- **下一轮唯一切入点**：认领 `T101`（`StoragePort` 与 SQLite WAL 扩展：`profiles`、`skills`、`plan_revisions`、`work_units`、`memory_entries` 持久化接口与幂等迁移），实名写入 `lock.json`（`task_id: "T101"`）后按 BDD/TDD 推进。
- **v6.4 关键纪律**：
  - 抢锁直写目标 `task_id`（废除 `"acquiring"`），确保超时熔断真实生效；
  - `review_reject` 显式退回 `TODO` 且仅打回时累加 `review_rounds + 1`；
  - 跨轮接口约定与避坑点实时追加 1–2 行到 `.agents/current/DECISIONS.md`；
  - Phase 1（`T101`–`T105`）完成后先过中段增量检查点 `T198`（不合入 `main`），再进入 Phase 2（`T106a`–`T108b` → `T998` → `T999`）。
