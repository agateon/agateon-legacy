# G1 Handoff Snapshot

- **Goal**: `G1`（Agateon v1.0.0 Prototype 1 — Linux/WSL2 + OpenCode 可信核心闭环）
- **Branch**: `dev/auto-dev`
- **Last Action**:
  - 槽位 `Agateon_TestRun`（epoch 1）完成 **`T001`** 跨轮独立评审并置 **`DONE`**：核验 9 核心概念纯净模型、零 I/O AST 守卫、5 端口 Protocol 与 `ExtensionRegistry` 生命周期及 `entry_points` 发现机制，无 `@skip`/弱化断言；实跑 `ruff check src tests` 与 `pytest tests/unit -v`（`10 passed`）全绿。
- **Next Entry Point**: 下一轮节点认领 **`T002`**（`src/agateon/isolation/sandbox.py` 支持 `bwrap` 优先与 `unshare --user --map-root-user --mount` 回退、`probe.py` 正反向 5 项越权探针及 `tests/security/` 真实内核越权测试）。
