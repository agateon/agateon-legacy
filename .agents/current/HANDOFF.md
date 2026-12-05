# G1 Handoff Snapshot

- **Goal**: `G1`（Agateon v1.0.0 Prototype 1 — Linux/WSL2 + OpenCode 可信核心闭环）
- **Branch**: `dev/auto-dev`
- **Last Action**:
  - 槽位 `Agateon_gabc_10`（epoch 12）完成 **`T006`** 实施并置 **`IN_REVIEW`**：
    - `src/agateon/control/contract.py`：实现三层来源 `OutcomeContract`（`user_explicit` / `model_derived` / `unconfirmed_assumption`）、`ContractManager`（仅显式人类可产生带 `parent_hash` 的新版本、高风险未确认假设自动写入 Human Inbox、链式哈希验真与篡改检测）；
    - `src/agateon/control/assurance.py`：实现 `AssuranceEngine`（强制 4 字段 `Evidence` 校验、单测通过但漏掉任意 `user_explicit` 条款绝不误判为 `PASS`、高风险未确认假设阻断为 `NEEDS_HUMAN_DECISION`、`Tier2ReviewPlan` 聚焦 `uncovered_gaps` 并保留高风险 `user_explicit` 抽查）；
    - `tests/unit/test_contract_and_assurance.py`：新增 4 项单测与依赖倒置 AST 守卫；实跑 `ruff check src tests` 零告警，`pytest tests/unit -v` `30 passed in 0.30s`。
- **Next Entry Point**: 下一轮节点优先对 **`T006`** 执行跨轮独立评审（核查云端 CI 绿灯与测试 diff 后置 `DONE`），随后认领 **`T007`**（CLI 组合根装配、全仓 AST 依赖倒置守卫、`VerifiableReceipt` 离线验真与 Git/非 Git 端到端集成测试）。
