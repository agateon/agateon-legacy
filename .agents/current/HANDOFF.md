# HANDOFF — Goal G2（M2）

- **当前状态**：Goal G2 已按 `.agents/PROTOCOL.md`（v6.3）模板 A 启动完成；G1 状态盒已整目录归档至 `.agents/archive/G1/`；`main`（含 G1 深度安全加固与 PROTOCOL v6.3 门禁）已合入 `dev/auto-dev`。
- **锁状态**：`.agents/lock.json` 已置为 `status: "unlocked"`，延续 `fencing_token: 18`（未归零）。
- **基线验证**：`./.agents/scripts/init.sh` 全绿（`ruff` 通过、`hygiene_check.py` 0 断链 0 陈旧口径、`47 passed`）。
- **下一轮唯一切入点**：认领 `T101`（`StoragePort` 与 SQLite WAL 扩展：`profiles`、`skills`、`plan_revisions`、`work_units`、`memory_entries` 持久化接口与幂等迁移），按 BDD/TDD 推进。
- **v6.3 关键提醒**：
  - `T102`–`T108` 每个任务均须为对应条款添加 `@pytest.mark.contract("G2-Cn")` 标记测试，供 `T998` 阶段 `hygiene_check.py --strict-contracts` 机械验收；
  - 严守六边形依赖倒置：`control/` 仅导入 `domain/` 与 `plugins/`，绝不直接导入 `storage/`、`isolation/`、`adapters/`。
