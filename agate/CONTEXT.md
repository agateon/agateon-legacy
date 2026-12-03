# Agateon 术语表 + 上下文

> 统一定义 Agateon 控制面运行时与 Markdown 协议中的关键术语。定义的权威来源是对应代码模块与协议文件，本表是快速入口。

## 控制面运行时核心术语

| 术语 | 定义 | 权威定义位置 |
|------|------|------------|
| `Task` | 顶层履约任务实体，承载结构化 `IntentSpec`（原始意图/约束/非目标）、`OutcomeSpec`（验收标准与 `Claim` 清单）及绑定的 `ProfileSpec` 指纹 | `agate/core/models.py` |
| `WorkUnit` | 任务下拆解出的有界可验证工作单元，自带 `ScopeSpec`（允许/排除路径）、`depends_on`、`expected_outputs`、`VerifySpec` 与 `tier`/`role` | `agate/core/models.py` |
| `Dispatch` | 对单个 `WorkUnit` 的一次不可变派发尝试，记录冻结的 `DispatchContract` SHA-256、候选 ID、适配器、隔离目录与变更集审计 | `agate/core/models.py` |
| `AssuranceRecord` | 独立验证层产出的四态裁决记录（`PASS` / `FAIL` / `UNKNOWN` / `NEEDS_HUMAN_DECISION`）及结构化 `EvidenceItem` 证据列表 | `agate/core/models.py` |
| `Event` | 本地 SQLite WAL 中与实体状态变更同事务落盘的单调递增审计事件，可只读导出为哈希链 `gate-events.jsonl` | `agate/runtime/store.py` |
| `ProfileSpec` | 版本化策略契约（内置 `general-task` / `research-evidence` / `software-task`），驱动隔离模式（`git_worktree` vs `workspace`）、默认验证规则、语义/声称门禁与角色模板；支持 `a+b` 取严叠加组合 | `agate/profiles/` |
| `Claim` | 任务声明的可证伪事实/成果声称，要求绑定具体证据引用（`evidence_refs`），在 `require_claims_evidence` 启用时未验证不得自动放行 | `agate/core/claims.py` |
| `WorkUnitScheduler` | 多 WorkUnit 波次调度器，负责依赖环检测、按依赖就绪筛选与文件域不重叠并发分批，结合 `DispatchTierRouter` 路由候选 | `agate/runtime/scheduler.py` |
| `HumanAttentionQueue` | SQLite 持久化的统一人工介入队列，收敛范围越界、工作区冲突、无证据 Claim 与 `NEEDS_HUMAN_DECISION`，支持 `APPROVE` / `REJECT` / `RETRY` | `agate/runtime/attention.py` |
| `ExecutionAdapter` | 可插拔执行适配器接口，统一封装多 Harness CLI / Headless / Subprocess / Mock 的启动、轮询、取消与结果采集 | `agate/adapters/` |
| `DeterministicVerifier` | 运行在 Worker 上下文之外的独立确定性校验器，通过非 shell `argv` 执行验证命令并核验产物 SHA-256 与变更集边界 | `agate/assurance/verifier.py` |
| `IndependentSemanticReviewer` | 独立语义复核框架：内置确定性证据/Claim 核验器并强制禁止同 candidate 自审（`ReviewerIndependenceError`），预留可插拔 `backend_fn`（`SemanticBackendCallable`）供接入外部 LLM 复核后端（CLI 默认未内置外部 LLM 调用器） | `agate/assurance/semantic_reviewer.py` |
| `agate-rt.py` | 控制面运行时薄 CLI 入口，提供 `create` / `plan` / `schedule` / `dispatch` / `attention` / `resume` / `serve-http` / `serve-mcp` / `import-legacy` / `export-ledger` 等全部操作 | `agate/scripts/agate-rt.py` |

## 经典 Markdown 协议术语（P0–P8 兼容模式）

| 术语 | 定义 | 首次定义位置 |
|------|------|------------|
| gate | 阶段门槛检查，由脚本 exit code 判定。**通过码因 phase 而异**——见 `phases.yaml` 的 `gate_pass_exit`：多数 phase（P0-P3/P5/P6/P8）以 exit 2 为正常通过，P4/P7/P6.5 以 exit 0 为通过；exit 1 一律不通过；某 phase 的 `pass_set` 不含且 ≠1 才是真暂停 / 需人工。`agate-next` 按 `pass_set` 三态消费 | WORKFLOW.md / phases.yaml / check-gate.py |
| 裁剪 | 跳过某个阶段，须在 P1 裁剪说明里写明理由 | WORKFLOW.md §可裁剪的阶段 |
| 机制交叉 | ≥2 个子系统交互、时序依赖、跨层影响的改动 | WORKFLOW.md §改动性质判断 |
| 声明性改动 | 不改变程序运行时控制流的改动（改前改后控制流相同） | WORKFLOW.md §改动性质判断 |
| 行为逻辑改动 | 改变程序运行时控制流的改动（条件分支、状态转换、数据处理） | WORKFLOW.md §改动性质判断 |
| BDD | Behavior-Driven Development，`#### BDD-NN:` 标题编号 + 一条 Given/When/Then 的验收条件 | WORKFLOW.md §需求基线 |
| NEED_CONFIRM | 需人工确认的标记（行首声明格式），subagent 拿不准方向时标注；无待确认项写 `[NO_NEED_CONFIRM]`。另有 `[SUGGEST: 推荐 X，理由 Y]`——有倾向但求确认，主 Agent 可自行采纳、不阻塞 | WORKFLOW.md §[NEED_CONFIRM] |
| SCOPE+ | 新发现的隐含需求标记，任何阶段 subagent 可标注，主 Agent 增补 P1 基线 | WORKFLOW.md §[SCOPE+] |
| SCOPE_GAP | 主 Agent 派发 prompt 漏了 P2 已声明的改动，subagent 标注 | dispatch-protocol.md |
| C8 域 | role-system.md 定义的协作域，命中时触发 P2/P4 评审 | role-system.md |
| agent 字段 | 阶段产出文件 Header 的角色标识（如 `agent: verifier`），`agent=main` 表示自审 | orchestrator-template.md |
| PAUSED | 任务暂停状态，需人工介入后才能继续。不是失败，是正确路由 | state-machine.md |
| READY | 任务完成所有 gate、准备发布的状态。实际发布由人手动触发 | state-machine.md |
| dispatch-context | 派发前主 Agent 写的核心信息源，含派发指引（目标/约束/上游关联/输入文件）+ 阶段卡片 + 客观查证信息。文件名 P{N}-dispatch-context-{role}.md，每个 subagent 一个。禁止含 PASS/FAIL 预判 | dispatch-protocol.md |
| PROD_TOUCHED | subagent 意外接触生产环境时标注的标记（二值格式：触发写 `[PROD_TOUCHED] {描述}`，未触发写 `[PROD_NOT_TOUCHED]`），触发 PAUSED | dispatch-protocol.md |
| DESIGN_GAP | P4 实现中发现的设计偏差声明，须在 P7 被转抄 + 配对 DESIGN_GAP_REVIEWED | state-machine.md |
| 自审 | agent=main 的评审，被 check-gate.py 硬拦截（exit 1） | orchestrator-template.md |
| 裁剪说明 | P1-requirements.md 中声明跳过阶段及理由的节 | WORKFLOW.md §可裁剪的阶段 |
| 风险等级 | P1 声明的 risk_level 字段（low/medium/high），影响裁剪和评审触发 | WORKFLOW.md §裁剪风险维度 |
| ceremony | P1 frontmatter 声明的仪式深度档位（thin / standard / full），缺省 standard（fail-closed：不声明或声明要素不满足一律按 standard 处理，不做薄化）；声明 thin 须四要素 checklist（coupling_checklist 流式 + 跳过风险 + P5/P6 保留），缺一回退 standard；full 档任务 P7 不可裁 | phase-cards/P1-requirements.md §ceremony fail-closed 声明 checklist |
| P6.5 / judge | 挂载于 P6→P7 转移的**强门槛子阶段**（非独立 phase 值，`.state.yaml` phase 保持 P6 直至 P7），所有机制后新任务强制。judge 角色以 fresh context 只凭 `P6-evidence/` 证据与 git log 逐条重验全部 BDD（含已 PASS 项，零挑验），信息隔离白名单由 `check-judge-verdict.py` 机械校验；exit code（`check-judge-verdict.py` + `check-events.py` 双 0）才是门槛，judge 的 LLM 结论不单独放行 | state-machine.md / phases.yaml / role-system.md |
| gate-events.jsonl（事件账本）| 每任务 append-only 事件账本（`gate_run` / `judge_verdict` / `state_transition` / `dispatch_route` / `cmd_run`），逐行 `prev_hash` 哈希链 + ts 单调。`check-events.py` 审计（链完整性 / judge 轮次去重计数 ≤2 / dispatch_route 理由码枚举）。是 P6.5 gate 前置 | state-machine.md / check-events.py |
| 命令流日志（cmdstream）| subagent 存活/卡死可观测性机制（RM-AG0055）：从平台会话记录外部读取活动信号，统一为 `CommandRecord` IR，检测引擎判「调用冻结 / 活动冻结 / 逻辑空转」三态。**证据 + 触发核查、不自动判死**；每平台一个适配器（`agate-cmdstream-adapters.py`，claude-code/opencode/dsh/codex）| docs/design-notes/260903-design-subagent-liveness-and-self-dispatch/ |
| agate-next / agate-advance | 状态推进侧 CLI（RM-AG0054；TAG0042 批 1）：查 `phases.yaml` 表机械推进一个 phase（跑 gate → 按 `next`/`retreat`/`gate_pass_exit` 算下一状态 → 输出「下一阶段建议」+ 追加 `state_transition` 事件，**不预写** `.state.yaml` 的 `phase`、不 `git add`——`phase` 由下一阶段产出 commit 写入），不做临场判断。`agate-next` = 前进，回退委托 `agate-retreat-to.py`。手工推进为 fallback（手工 fallback 按 state-machine.md 手工规格写 `phase`） | state-machine.md §主 Agent 的单步执行 |
| 派发路由 / tier | 可选机制（RM-AG0060）：`agate-workspace/dispatch-routing.yaml` 按 `(phase, role)` 查表把某角色的 subagent 派到不同 CLI+model（`tier` 能力档 bulk/standard/deep + `effort` 两正交轴，或直接 `candidates`）→ try-and-fall 逐级回落 → 全落空回落默认派发。**不配置 = 逐字节现状**；`dispatch_route` 事件留痕；gate 不认「谁生产的」 | dispatch-protocol.md §派发路由 / rules/dispatch-tiers.yaml |
| pytest | agate 测试框架。开发者在 Linux 全量 `python3 -m pytest agate/tests/`，Windows 只跑冒烟；用例数以 `bash agate/tests/scripts/count-tests.sh` 为准 | AGENTS.md §测试约定 |
| windows_smoke marker | `@pytest.mark.windows_smoke`，Windows CI 冒烟代表（每文件第 1 个用例 + 平台敏感关键词用例），Linux 全量覆盖、Windows 只验证平台敏感机制成立 | AGENTS.md §测试约定 |
| conftest | agate/tests/conftest.py，全局 fixture（agate_root / task_dir / git_repo / run_cli / py_path），根目录自动加载，test_*.py 无需 load 语句 | tests/README.md（仅仓库开发者可用，安装包不含） |
| MVWU | 最小可验证工作单元：P4 批内一次可独立验证的交付面，由批 `id`、该批 `tests_filter` 与 `P4-evidence/{batch}.log` 证据构成；MVWU 观测只记录、不阻断 | docs/design-notes/design-mvwu-protocol.md |
| tests_filter | `dispatch_plan.batches[]` 的可选键，声明该批交付面的测试过滤命令（双引号包裹、只覆盖本批、禁止全量套件），供批级绿灯确认；缺省时 gate 行为不变 | phase-cards/P2-design.md |
| P4-evidence | 任务目录下 `P4-evidence/{batch}.log`，主 Agent 在批 commit 前机械转录该批 `tests_filter` 的实际运行结果（命令 / exit_code / git_head / expected_red 等）；记录不阻断 | phase-cards/P4-implementation.md |
| 四态 verdict | `check-mvwu.py` 对每批的观测结论：`PASS` / `FAIL` / `EXPECTED_RED`（红灯全部命中预期）/ `UNKNOWN`（无法核对）。UNKNOWN 不等价于 PASS，无法核对时不得当作通过 | scripts/check-mvwu.py |
| boundary(I1) | MVWU 不变量 I1：批声明的 `output` 文件集与该批 commit 实际改动集的比对（相等为 PASS，改了未声明的文件为 FAIL），仅由 `check-mvwu.py --observe` 观察，不新增 gate 校验（`--observe` 列取值 `exact` / `mismatch` / `UNKNOWN`；不参与 verdict） | docs/design-notes/design-mvwu-protocol.md |
