# G1 Handoff Snapshot

- **Goal**: `G1`（Agateon v1.0.0 Prototype 1 — Linux/WSL2 + OpenCode 可信核心闭环）
- **Branch**: `dev/auto-dev`
- **Last Action**:
  - 槽位 `Agateon_ghs_05`（epoch 2）完成 **`T002`** 实施并置 **`IN_REVIEW`**：
    - `src/agateon/isolation/sandbox.py`：实现 `BwrapSandboxBackend`（优先）、`UnshareSandboxBackend`（`unshare --user --map-root-user --mount --pid --fork` + 可选 `--net` 回退）、`DegradedNoSandboxBackend`（诚实降级不假判 `PASS`）及 `LinuxSandboxBackend` / `select_sandbox_backend`，默认 `tmpfs` 隐藏 `$HOME` 并支持最小凭证只读挂载；
    - `src/agateon/isolation/probe.py`：实现 5 项正向对照 + 5 项真实内核反向越权探针（原目录绝对/相对/符号链接写拒与 SHA-256 零变化、敏感 `$HOME` 隐藏、`--net` 断网阻断、`sh -c` 孙进程继承、`SIGKILL` 零孤儿残留）及 `PASS`/`DEGRADED`/`FAIL`/`BLOCKED` 四态判定；
    - `tests/security/test_sandbox_isolation.py`：8 项真实命名空间安全测试全部通过；`ruff check src tests` 零告警，`pytest -m "not real_harness" -v` 全量 `18 passed`。
- **Next Entry Point**: 下一轮节点优先对 **`T002`**（`IN_REVIEW`）执行独立评审（核查 `src/agateon/isolation/`、`tests/security/test_sandbox_isolation.py` 及实跑 `ruff check src tests && pytest tests/security -m security -v`），通过后置 `DONE`。
