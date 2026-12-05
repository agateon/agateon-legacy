# G1 Handoff Snapshot

- **Goal**: `G1`（Agateon v1.0.0 Prototype 1 — Linux/WSL2 + OpenCode 可信核心闭环）
- **Branch**: `dev/auto-dev`
- **Last Action**:
  - 槽位 `Agateon_gabc_20`（epoch 14）完成 **`T007`** 实施并置 **`IN_REVIEW`**：
    - `src/agateon/control/flow.py`：实现 `PrototypeFlowRunner`（纯通过 `ExtensionRegistry` 端口编排 隔离→技能注入→沙箱执行→分级验证→剥离回写→Receipt 导出与 `kind=receipt` Artifact 登记）与 `verify_receipt_offline`（校验 SQLite 哈希链、head hash/seq 与 Receipt 文件 SHA-256 篡改检测）；
    - `src/agateon/cli/{composition,main}.py`：实现 CLI 组合根装配与 `agateon probe`、`agateon verify-receipt`、`agateon run-proto`（均支持 `--json`）；
    - `tests/unit/test_architecture_boundaries.py`：全仓 AST 依赖倒置守卫（覆盖 `domain`/`plugins`/`control`/`storage`/`isolation`/`adapters`）；
    - `tests/integration/test_proto1_end_to_end.py`：跑通 Git 与非 Git 两条完整闭环、零 `.agents/` 污染校验、Receipt JSON 与 SQLite `events` 双篡改检出及 CLI `--json` 命令；实跑 `ruff check src tests` 零告警，`pytest -m "not real_harness" -v` `45 passed in 5.06s`。
- **Next Entry Point**: 下一轮节点优先对 **`T007`** 执行跨轮独立评审（核查云端 CI 绿灯与测试 diff 后置 `DONE`）；`T007` 置 `DONE` 后，云端无 `opencode` 节点遇仅剩 `T999`（`node_requirement: local_opencode`）将自动 `SKIP`，等待本地 Linux/WSL2 OpenCode 节点执行 L3 实测收口。
