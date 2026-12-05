# G1 Handoff Snapshot

- **Goal**: `G1`（Agateon v1.0.0 Prototype 1 — Linux/WSL2 + OpenCode 可信核心闭环）
- **Branch**: `dev/auto-dev`
- **Last Action**:
  - 槽位 `Agateon_gabc_20`（epoch 3）完成 **`T002`** 跨轮独立评审并置 **`DONE`**：核验 `BwrapSandboxBackend` / `UnshareSandboxBackend` / `DegradedNoSandboxBackend`、5 项正向对照 + 5 项真实内核越权探针（原目录绝对/相对/符号链接写拒与 SHA-256 零变化、隐藏 `$HOME`、`--net` 断网、孙进程继承、`SIGKILL` 零残留）、`allow_network=True` 诚实 `DEGRADED` / 高风险 `BLOCKED`、漏沙箱 `FAIL` 检出与 `isolation/` 零跨层导入 AST 守卫；无 `@skip`/弱化断言；实跑 `ruff check src tests` 零告警，`pytest tests/security -m security -v` `8 passed in 1.65s`。
- **Next Entry Point**: 下一轮节点认领 **`T003`**（实现 `GitWorktreeIsolator` 保护主仓 `.git` 只读与 `StagedWorkspaceIsolator` CoW/并发回写冲突检测）或并行的 **`T004`**（SQLite WAL 账本与 Pre-Action Gate 原子授权）。
