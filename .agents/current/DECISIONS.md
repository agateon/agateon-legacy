# Cross-Session Decisions Ledger — Goal G2（<= 80 行）

> 追加式记录跨轮架构/接口决策与环境避坑点（每条 1–2 行，带任务 ID），防止隐式决策漂移与重复踩坑。开新 Goal 时随 `.agents/current/` 整目录归档。

- **[T000]** 严守六边形依赖倒置：`control/` 仅导入 `domain/` 与 `plugins/` 抽象端口；所有 M2 新增持久化接口必须先在 `src/agateon/plugins/protocols.py` 的 `StoragePort` 声明，再由 `src/agateon/storage/ledger.py` 实现。
- **[T000]** 严禁扩张 9 个一等概念：`Profile`、`Skill`、`PlanRevision`、`WorkUnit`、`MemoryEntry` 复用 `src/agateon/domain/models.py` 已有领域模型，如需增补字段保持向后兼容默认参数。
- **[T000]** DSH CmdStream 解析优先读 `message.isError`（顶层）与退出码信号，不可仅读 `content[0].isError`（历史实测该字段在顶层）。
- **[T101]** `src/agateon/plugins/protocols.py` 新增 `ControlPlaneStoragePort(GateStoragePort, Protocol)`，`SqliteLedgerStore` 通过幂等 `_SCHEMA_V2_SQL` 落地 `profiles`/`skills`/`plan_revisions`/`work_units`/`memory_entries`/`attempts` 六表；`COMPLETED` 态 `WorkUnit` 写保护与 `record_attempt_intent`/`recover_pending_attempts`（`PENDING`→`UNKNOWN`）已全量走 WAL 与哈希链审计。
- **[T102]** `src/agateon/control/profile.py` 固定 6 要素键名（`intent_contract_template`/`task_flow_blueprint`/`stage_skills`/`isolation_policy`/`verification_contract`/`routing_and_budget`），`schedule_dag_batches` 同时合并显式 `depends_on` 与 `artifact_outputs`→`artifact_inputs` 边，按 POSIX 路径前缀检测 `write_resources` 冲突并自动串行化，`PlanRevision.graph` 持久化 `nodes`/`edges`/`topo_order`/`batches`/`serialized_conflicts`/`routing_and_budget` 供 `T103` 直接复用。
- **[T103]** `src/agateon/control/planner.py` 实现 `DynamicPlanner.apply_change`，复用了 `profile.schedule_dag_batches` 做 DAG 合法性与写资源冲突重排；严格区分 4 类变更边界（`CONTEXT_UPDATE`/`PLAN_ADJUSTMENT` 预算内自主升版 `PlanRevision v2+`、`GOAL_EXPANSION` 静默归档 `follow_up_proposal_archived` 不打扰 `Human Inbox`、`PERMISSION_OR_RISK_EXPANSION` 与超 `max_replan_rounds` 强制转 `Human Inbox`），并保护 `COMPLETED` 态 `WorkUnit` 不可变。
- **[T104]** `src/agateon/control/skills.py` 新增 `scan_skill_content`、`remediate_skill_markdown` 与 `SkillLifecycleManager(ControlPlaneStoragePort)`：明示静态扫描仅作风险降低措施（`STATIC_SCAN_DISCLAIMER`），对凭证外传/越权删文件/静默装包/提示词注入 Fail-Closed 拦截，强制 `candidate→experimental→verified→revoked` 四态单向流转与撤销拦截，含脚本 Skill 在非 `PASS` 沙箱仍硬阻断。
- **[T105]** `src/agateon/control/memory.py` 新增 `MemoryManager(ControlPlaneStoragePort)`：以规范化 `(layer, scope_key)` 的确定性哈希 `mem_<16hex>` 为主键实现写时 AUDN（`ADD`/`UPDATE`/`DELETE`/`NOOP`）冲突消解、遗留重复行自动清理、全写入哈希链账本留痕与跨 Harness 只读上下文包 `build_harness_context_bundle`（零用户项目目录污染）。
