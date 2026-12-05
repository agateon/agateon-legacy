# G1 Handoff Snapshot

- **Goal**: `G1`（Agateon v1.0.0 Prototype 1 — Linux/WSL2 + OpenCode 可信核心闭环）
- **Branch**: `dev/auto-dev`
- **Last Action**:
  - 槽位 `Agateon_gxw_35`（epoch 4）完成 **`T003`** 实施并置 **`IN_REVIEW`**：交付 `src/agateon/isolation/workspace.py`（`GitWorktreeIsolator` 保护主仓 `.git` 与 worktree `.git` 只读 + 沙箱外 diff/受控原子回写/并发 `HEAD` 与文件冲突中止、`StagedWorkspaceIsolator` 优先 CoW `cp -a --reflink=auto` 回退 `copytree` + 基准哈希并发冲突检测 + 符号链接越界拦截 + 失败丢弃零变化、`select_workspace_isolator`）及 8 项单测（`tests/unit/test_workspace_isolator.py`）+ 2 项真实 OS 命名空间越权安全测试（`tests/security/test_workspace_security.py`）；实跑 `ruff check src tests` 零告警，`pytest tests/security tests/unit -v` `28 passed in 1.99s`。
- **Next Entry Point**: 下一轮节点优先对 **`T003`**（`IN_REVIEW`）执行跨轮独立评审；通过后再推进 **`T004`**（SQLite WAL 账本与 Pre-Action Gate 原子授权）。
