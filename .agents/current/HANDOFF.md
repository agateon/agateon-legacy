# G1 Handoff Snapshot

- **Goal**: `G1`（Agateon v1.0.0 Prototype 1 — Linux/WSL2 + OpenCode 可信核心闭环）
- **Branch**: `dev/auto-dev`
- **Last Action**:
  1. 统一 `SYSTEM-TECH-SPEC.md` 的 §3.1 / §3.2 / FR-07 安全语义并正式冻结技术方案。
  2. 完成 **`T001`** 实现：`src/agateon/domain/models.py`（9 核心概念纯净模型，AST 守卫验证零 I/O）与 `src/agateon/plugins/{protocols,registry}.py`（5 类端口 Protocol + 支持 `entry_points` 与启停生命周期的 `ExtensionRegistry`）；`ruff check src tests` 零告警，`pytest tests/unit -v` `10 passed`。
  3. 按协议将 `T001` 置为 `IN_REVIEW` 待下轮独立复核。
- **Next Entry Point**: 下一轮节点优先对 **`T001`** 执行跨轮独立评审（核查 `domain` 零 I/O 与单测质量，通过后置 `DONE`），随后认领 **`T002`**（Linux/WSL2 OS 沙箱封装与正反向 5 项越权探针）。
