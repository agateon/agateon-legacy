# G1 Handoff Snapshot

- **Goal**: `G1`（Agateon v1.0.0 Prototype 1 — Linux/WSL2 + OpenCode 可信核心闭环）
- **Branch**: `dev/auto-dev`
- **Last Action**:
  - 槽位 `Agateon_gxw_55`（epoch 8）完成 **`T004`** 实施并置 **`IN_REVIEW`**：在 `src/agateon/plugins/protocols.py` 扩展 `GateStoragePort`（保持 `StoragePort` 向后兼容）；实现 `src/agateon/storage/ledger.py`（SQLite WAL、幂等迁移、SHA-256 哈希链 `events` 及离线验真 `verify_sqlite_ledger_offline`、`artifacts`、统一双收件箱 `inbox_items`、单条原子 SQL 预算扣减 `consume_grant_budget_atomic`）；实现 `src/agateon/control/gate.py`（仅依赖 `GateStoragePort`，HMAC-SHA256 不可伪造 `ActionGrant`、三类动作判定、目标扩张归档与 `execute_guarded` 物理拦截）；新增 3 项单测含 AST 六边形边界守卫（`tests/unit/test_ledger_and_gate.py`）+ 2 项本地 Mock HTTP 外部服务安全测试含 20 线程并发原子扣减竞态实测（`tests/security/test_pre_action_gate_security.py`）；实跑 `ruff check src tests` 零告警，`pytest tests/unit tests/security -v` `33 passed in 3.05s`。
- **Next Entry Point**: 下一轮节点优先对 **`T004`**（`IN_REVIEW`）执行跨轮独立评审并核验云端 CI 绿灯；通过后推进 **`T005`**（OpenCode 真实适配器、Skill 供应链与无污染 `.agents/skills/` 注入）。
