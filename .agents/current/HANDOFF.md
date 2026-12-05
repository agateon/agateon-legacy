# G1 Handoff Snapshot

- **Goal**: `G1`（Agateon v1.0.0 Prototype 1 — Linux/WSL2 + OpenCode 可信核心闭环）
- **Branch**: `dev/auto-dev`
- **Last Action**:
  - 槽位 `Agateon_gabc_10`（epoch 10）完成 **`T005`** 实施并置 **`IN_REVIEW`**：
    - `src/agateon/adapters/{cmdstream,opencode,script_harness,__init__}.py`：实现 `OpenCodeAdapter`（二进制/版本/`--format json` 能力探测、最小凭证路径挂载、CmdStream JSON-line 解析）与 `DeterministicScriptHarness`（显式标注 `IS_REAL_HARNESS=False` 仅作控制面测试桩，不可替代真实 Harness L3 验收）；
    - `src/agateon/control/skills.py`：实现 `SKILL.md` 来源/版本/SHA-256/frontmatter/权限校验（非 `PASS` 沙箱阻断含脚本第三方 Skill）、按次无污染注入隔离区 `.agents/skills/` 及回写前自动剥离零残留；
    - `tests/unit/test_adapters_and_skills.py`：新增 5 项单测与六边形导入边界 AST 守卫；实跑 `ruff check src tests` 零告警，`pytest -m "not real_harness" -v` `38 passed in 3.20s`。
- **Next Entry Point**: 下一轮节点优先对 **`T005`** 执行跨轮独立评审（含核查云端 CI 绿灯与测试 diff 完整性，通过后置 `DONE`），随后认领 **`T006`**（三层来源 `OutcomeContract` 与 4 字段证据缺口分级验证引擎）。
