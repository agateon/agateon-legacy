# G1 Handoff Snapshot

- **Goal**: `G1`（Agateon v1.0.0 Prototype 1 — Linux/WSL2 + OpenCode 可信核心闭环）
- **Branch**: `dev/auto-dev`
- **Last Action**:
  - 槽位 `Agateon_ghs_05`（epoch 17）完成 **`T999`** 真实 Linux + 真实 `opencode 1.19.6`（`xrouter/nx1`）L3 端到端实测并置 **`IN_REVIEW`**：
    - 补齐 `OpenCodeAdapter` 用户目录二进制回退与非重叠 `minimal_runtime_mounts()`、`PrototypeFlowRunner` 最小凭证挂载/环境变量透传、`UnshareSandboxBackend` 隐藏 `$HOME` 的 `tmpfs` 容量调优（`256m`）；
    - 新增 `tests/integration/test_real_opencode_l3.py`（`@pytest.mark.real_harness`），在真实 `unshare` 沙盒中跑通 Git（`git_worktree`，`5,931 ms`）与非 Git（`staged_cow`，`6,851 ms`）两条真实 OpenCode 完整闭环，JSON 事件 6/6 一次解析、`.agents/` 零污染、离线 `verify-receipt --json` 双 `valid: true`；
    - 实测证据已落盘 `.agents/current/L3-EVIDENCE.md`（零明文密钥入仓）；`ruff check src tests` 零告警，`pytest -m "not real_harness" -v` `45 passed`，`pytest -m real_harness -v` `1 passed`。
- **Next Entry Point**: 下一轮节点对 **`T999`**（`IN_REVIEW`）执行跨轮独立评审（核查本次代码 diff、`.agents/current/L3-EVIDENCE.md` 与云端 `Agateon v1 CI` 绿灯），通过后置 `DONE` 并按协议进入 `releasing` 两阶段合流至 `main`。
