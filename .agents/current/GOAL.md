# Goal G2（M2）：Profile 任务流、Skill 生命周期、三层记忆与 DSH 接入

> **归属里程碑**：`M2（Goal G2）`（上游冻结规格：`docs/v1/PRODUCT-BASELINE.md`、`docs/v1/SYSTEM-TECH-SPEC.md`、`docs/v1/ROADMAP.md`）
> **协议版本**：`.agents/PROTOCOL.md`（v6.4 — 粒度上限、阶段性增量检查点 `T198`、跨会话决策账本 `DECISIONS.md` 与可执行契约门禁）

## 1. 北极星目标

在 G1（Prototype 1 可信核心闭环）基础上，完成 Agateon v1.0.0 的核心智能控制面编排能力：实现 6 要素 `Profile` DAG 编排与动态 `PlanRevision` 重排、空白 Harness 的 `SKILL.md` 静态扫描整改与四态生命周期、厂商中立三层本地 AUDN 记忆库，以及第二家真实 Harness（**DSH / DeepSeekHarness**）薄适配器与可选 Tier 3 异源交叉复核。

## 2. 编号验收条款（Executable Contract Clauses）

以下每条条款均须在 `tests/` 中由对应测试以 `@pytest.mark.contract("G2-Cn")` 显式绑定；Phase 1 在 `T198` 通过 `hygiene_check.py --strict-contracts --phase P1` 核验，终态在 `T998` 通过 `hygiene_check.py --strict-contracts` 100% 核验：

- **G2-C1 [P1]（6 要素 Profile DAG 编排与资源冲突调度）**
  - **正向**：校验 `Profile` 6 要素完整性并将任务流蓝图展开为 `PlanRevision v1` DAG；按上游 `Artifact` 依赖拓扑排序，无写资源冲突节点标记可并行，同资源写冲突节点自动串行化。
  - **负向/边界**：缺失 6 要素、存在环路依赖或引用不存在的节点时必须 Fail-Closed 抛出结构化异常，严禁生成畸形计划。
- **G2-C2 [P1]（动态 PlanRevision 重排与四类变更边界）**
  - **正向**：支持在重排预算内依据上游新发现生成 `PlanRevision v2...` 动态改写下游未开始节点与输入；目标扩张严禁静默执行也不弹窗打断，自动归档为 `Follow-up Proposal`；权限/风险扩张强制暂停转 `Human Inbox`。
  - **负向/边界**：任何尝试篡改已完成（`COMPLETED`）`WorkUnit`、突破重排预算或静默执行目标扩张的调用必须被控制面拦截。
- **G2-C3 [P1]（空白 Harness Skill 静态风险扫描整改与四态生命周期）**
  - **正向**：实现 `Skill` 供应链元数据持久化、`SKILL.md` 静态提示词注入/危险脚本风险扫描（明确仅作风险降低措施）及四态生命周期流转（`candidate → experimental → verified → revoked`）。
  - **负向/边界**：命中高危模式（凭证外传、越权删文件、静默装包）或处于 `revoked` 状态的 Skill 必须被拦截；含脚本 Skill 在非 `PASS` 沙箱下仍硬性阻断。
- **G2-C4 [P1]（厂商中立三层本地 AUDN 记忆库）**
  - **正向**：在 SQLite WAL 实现三层记忆（`user_preference` / `workspace_knowledge` / `capability_index`）的透明 CRUD 与写时 AUDN（Add / Update / Delete / Noop）冲突消解，跨 Harness 共享且可检索注入。
  - **负向/边界**：同键重复写入不产生脏重复，显式删除后彻底不可检索，所有写入经哈希链账本留痕且零用户项目目录污染。
- **G2-C5 [P2]（DSH 薄适配器与能力自探测 / CmdStream 适配）**
  - **正向**：在 `src/agateon/adapters/dsh.py` 实现符合 `HarnessAdapter` 协议的 DSH 薄适配器，支持能力自探测、`fast/standard/deep` 分层档位映射、`SKILL.md` 无污染上下文注入与 CmdStream IR 解析（正确识别 `message.isError` 与退出信号）。
  - **负向/边界**：本机无 `dsh` 二进制或能力缺失时诚实回报 `available=False`，严禁伪造执行成功；严禁导入 `isolation/` 或 `storage/`。
- **G2-C6 [P2]（可选 Tier 3 异源交叉复核与单 Harness 降级诚实边界）**
  - **正向**：`AssuranceEngine` 支持 `Tier 1 + Tier 2`（单 Harness 隔离上下文），并在存在第二可用 Harness 时按高风险策略启用 `Tier 3` 异源交叉复核，结论写入 `AssuranceRecord` 与 `Verifiable Receipt`。
  - **负向/边界**：仅具备单一 Harness 时绝不阻断交付，自动执行 `Tier 1 + Tier 2` 并在凭证中显式标注 `uncovered_gaps` 与复核边界。
- **G2-C7 [P2]（六边形架构守卫、全仓卫生门禁与 CLI 组合根闭环）**
  - **正向**：`agateon` CLI 暴露 `profile` / `skill` / `memory` / `run-flow`（含 `--json`）薄入口并由组合根装配；`ruff`、AST 依赖倒置守卫、`hygiene_check.py --strict-contracts` 与非真实 Harness 全量测试 100% 绿灯。
  - **负向/边界**：`control/` 严禁直接导入 `storage/`、`isolation/`、`adapters/`；基础设施层三者严禁互相导入；严禁破坏 G1 已有 47 条测试。

## 3. Anti-Goals（本期明确不做）

- 不扩张 `docs/v1/PRODUCT-BASELINE.md` 已冻结的 9 个一等概念，不引入 Redis/Kafka/IoC 框架。
- 不实现 M3 的 FastAPI HTTP/SSE 服务、MCP Server 或 Vue 3 Web 工作台。
- 不实现 M4 的 macOS Seatbelt 沙箱或 Claude Code / Codex 适配器。
- 不把 `DeterministicScriptHarness` 当作真实 OpenCode / DSH 的 L3 验收替代品。
