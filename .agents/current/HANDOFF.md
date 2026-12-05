# G1 Handoff Snapshot

- **Goal**: `G1`（Agateon v1.0.0 Prototype 1 — Linux/WSL2 + OpenCode 可信核心闭环）
- **Branch**: `dev/auto-dev`（切自 `main` @ `9f2e5493`）
- **Last Action**: `T000` bootstrap 完成；基线 `init.sh` 全绿；锁状态 `unlocked`（`fencing_token: 0`）。
- **Next Entry Point**: 任意可用节点（Gemini Task / DSH / OpenCode）抢锁后直接认领 **`T001`**（实现 `src/agateon/domain/` 9 概念纯净模型与 `src/agateon/plugins/` 四缝轻量扩展注册表）。
- **Notes**:
  - `T001` 完成后，`T002`（OS 沙箱与正反向 5 项探针）和 `T004`（SQLite WAL 哈希链与 Pre-Action Gate）依赖均满足，可按顺序推进。
  - `T999` 必须由装有真实 `opencode` 登录态的 Linux/WSL2 节点执行并落盘 `.agents/current/L3-EVIDENCE.md`。
