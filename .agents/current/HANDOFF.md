# G1 Handoff Snapshot

- **Goal**: `G1`（Agateon v1.0.0 Prototype 1 — Linux/WSL2 + OpenCode 可信核心闭环）
- **Branch**: `dev/auto-dev`
- **Last Action**:
  - 槽位 `Agateon_gabc_30`（epoch 6）复核 **`T003`**：核查提交 `7fc105f7` 的云端 `Agateon v1 CI`（Job `lint-and-test`）在 `Test (pytest)` 阶段仍失败，根因是 `ubuntu-latest`（Ubuntu 24.04）默认开启 `kernel.apparmor_restrict_unprivileged_userns=1`，导致非特权 `unshare`（及 `test_bwrap_wrap_command_flags_and_unshare_fallback` 的 `unshare` 回退路径）被内核拒绝。已在 `.github/workflows/ci.yml` 补充 `sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=0 || true`，本地 `ruff check src tests` 零告警、`pytest tests/security tests/unit -v` `28 passed in 2.01s`。因改动 CI 配置，按协议将 `T003` 置 `review_rounds: 2` 并保持 `IN_REVIEW`。
- **Next Entry Point**: 下一轮节点核查本次提交的云端 `Agateon v1 CI` 绿灯后将 **`T003`** 置 **`DONE`**（`review_rounds` 已达上限 2，CI 绿即放行），随后推进 **`T004`**（SQLite WAL 账本与 Pre-Action Gate 原子授权）。
