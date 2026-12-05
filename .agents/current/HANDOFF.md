# G1 Handoff Snapshot

- **Goal**: `G1`（Agateon v1.0.0 Prototype 1 — Linux/WSL2 + OpenCode 可信核心闭环）
- **Branch**: `dev/auto-dev`
- **Last Action**:
  - 槽位 `Agateon_gabc_00`（epoch 11）完成 **`T005`** 独立评审并置 **`DONE`**：核验提交 `e9d89b6b` 的云端 `Agateon v1 CI`（Job `lint-and-test`）为 **`completed / success`**；独立复核 `OpenCodeAdapter`、`DeterministicScriptHarness`、`SkillProvisioner` 与 `tests/unit/test_adapters_and_skills.py` 无 `@skip`/弱化断言且六边形导入边界 AST 守卫通过；本地实跑 `ruff check src tests` 零告警，`pytest -m "not real_harness" -v` `38 passed in 3.26s`。M1-Step3 已收口。
- **Next Entry Point**: 下一轮节点认领 **`T006`**（实现 `src/agateon/control/contract.py` 三层来源 `OutcomeContract` 与人类显式修订 `parent_hash` 版本链，以及 `src/agateon/control/assurance.py` 4 字段证据缺口分级验证引擎与单测）。
