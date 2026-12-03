# 决策记录索引

记录 agate 协议演进过程中讨论过、做出过决策的问题——包括被否决的方案和否决的理由。目的是防止同一个问题被反复重新讨论一遍（每份记录都应该写清楚"为什么否决 A/B/C，为什么采纳 D"，不只是写结论）。

| 文档 | 问题 | 状态 |
|------|------|------|
| `agent-file-reading-guarantee.md` | 主 Agent 会不会真的去读协议文件，"按需读取"为何不可靠 | 已落地 |
| `main-agent-oversight.md` | 谁来监督主 Agent 自己的判断，LLM 裁判员是否可行 | 部分落地，方案C降级为开放问题 |
| `production-isolation-origin.md` | `[PROD_TOUCHED]` 机制的来历，T005/T006 生产环境事故的通用教训 | 已落地 |
| `subagent-empty-return-root-cause.md` | subagent 空返回的根因分析（落盘指令可缓解）| 已落地（dispatch-protocol.md 派发模板默认含分阶段落盘指令）|
| `subagent-context-mechanism.md` | OpenCode/Claude Code subagent context 真实构成与平台差异 | 事实记录 |
| `agate-workspace/archived/reviews/agate-postmortem-T019-meta-review-2026-06-24.md` | T016+T019 两个案例的跨任务模式：主 Agent 系统性绕过现成安全网 | 已落地 |
| `design-structured-layer.md` | 协议规则结构化层设计（rules/*.yaml + S-1~S-6 双向一致性 gate，M0-M3 渐进） | 已落地（TAG0021，v0.60.0）|
| `design-risk-routing.md` | 风险分路由（ceremony routing）设计：客观信号算分，analyst 只解释不决定 | 已落地（TAG0019，v0.58.0）|
| `design-independent-judge.md` | 独立 Judge 机制设计（P6.5 信息隔离 + 三层防造假 + 事件账本） | 已落地（TAG0020，v0.59.0）|
| `260903-design-subagent-liveness-and-self-dispatch/` | subagent 存活可观测性（命令流日志机制：三平台数据源适配器 + 冻结/空转检测 + 截断排除）+ 受控自主再派发 | 已落地（TAG0028，v0.67.0，RM-AG0055）|
| `dsh-integration.md` | DSH 深度集成扩展点清单（cordis 插件 / session hooks / workflow 派发） | 未排期（无当前驱动）|
| `platform-extension-research.md` | 第四平台扩展调研（Codex/Cursor/Gemini CLI 能力对照 + 优先级建议） | 调研完成（素材）|
| `agateon-trademark-research.md` | Agateon 商标四辖区调研 + 注册建议 | 调研完成（RM-AG0035 前置）|
| `rename-recommendation.md` | 品牌改名决策记录（gatewise/agaton/turngate 淘汰原因 → 拍板 Agateon） | 已决策（RM-AG0035 转执行型）|
| `design-rename-execution.md` | Agateon 改名执行设计（三层解耦：品牌名/仓库名/目录名 + 分层迁移 + 基础设施层兼容策略） | 设计草案（RM-AG0035 执行地基）|
| `design-agateon-portal.md` | Agateon 门户设计（git 之于 GitHub：数据面/控制面分离 + 可验证性三层同构） | 未排期（后续，无当前驱动）|
| `design-maintainability-gate.md` | 维护性反模式 gate 设计（模式层/检测器层分离，协议定义反模式语义） | 已落地（TAG0026，v0.65.0）|
| `rm-ag0046-maintainability-gate-plan.md` | RM-AG0046 落地计划 v3（G0 优先 diff 驱动：god-file 跨越 + fuzzy-boundary，P4 挂载 + 登记/P4 评审三重门槛） | 已落地（TAG0026，v0.65.0）|
| `design-md-field-set.md` | 结构化字段写入工具设计（agate-md-field-set：写入即校验 + 自描述 + 权限引导，消灭手写 frontmatter 摩擦） | RM-AG0048 一期已落地（TAG0024，v0.63.0）；二期 backlog |
| `archived/design-notes-2026-09/return-to-zero-proposal.md` | 双归零方法论引入失败处理闭环（PeekView 提案收编：known-failures 补复现证据/举一反三 + 归零检查单，方案 B 参考工具非强制 gate） | backlog（RM-AG0053 参考输入）|
| `design-orchestration-semantics.md` | 编排语义统一设计（自动化在协议内，平台只做执行环境：dispatch 五模式为唯一语义锚点 + 状态机 CLI 推进侧落地 `agate next`/`agate advance`，复用 check-state-transition.py/phases.yaml，CLI 为 /loop 档位 C 可观测层） | 已落地（TAG0027，v0.66.0，RM-AG0054）|
| `design-dispatch-routing.md` | 派发路由设计（两机制：① `rules/dispatch-routing.yaml` 候选 `{cli, model}` 表——用户编码"复杂/专业阶段配高级模型、大批量阶段配便宜模型"，`cli` 可为 `native` 或另一个 CLI，全阶段适用，只查表不按任务内容选型，按序探测→逐级回落终点恒为同平台同 model，`dispatch_route` 留痕，决策机械化落 CLI/子进程形式可端到端自动化；② CLI 子进程形式的 tmux 观测层。动机=给角色隔离补模型维度缓解局限 2）| 设计收敛（跨 CLI 线 v1 FAIL→…→v5 + 角色-模型线 v1 FAIL→v2 PASS，2026-09-08 合并精简为两机制；两轮外部独立评审 FAIL→PASS + 一轮内部；机制三平台端到端实测，见 `docs/research/cross-platform-dispatch-mechanics.md`）| 已落地（TAG0034，v0.71.0，RM-AG0060；本文档 2026-09-09 重写为定案版，见头部「本任务定案」）|

| `archived/design-notes-2026-09/doc-consistency-audit-2026-09.md` | 门面 + `agate/*.md` 协议文档 文实一致性审计：逐文件裁定 + 四跨文档不一致（平台表行集 + Codex 权威源 / P6.5 门面·orchestrator-template 缺席 / `agate next` 四文档缺席 / CONTEXT exit-code 矛盾）+ LIMITATIONS 精简重构 + 历史/失效文件存档移除（§8）+ 5 批修改计划 | **已执行**（批 A-E，2026-09-10，分支 `docs/protocol-doc-refresh`；两轮独立评审见 `docs/reviews/review-doc-consistency-audit-2026-09.md` + `review-doc-refresh-execution-2026-09-10.md`）→ 历史快照 |
| `design-orchestration-evolution-analysis.md` | 编排模型演进分析（阶段屏障 → DAG？）：实测 13 任务事件流 / 490 条批级 commit / 34 任务 dispatch_plan + PeekView 94 任务跨项目验证 → DAG 收益被三重天花板压缩（真依赖 / P5 全量验证不可切片 / judge 全局屏障），收益池 11/34，关键路径弹性 ≈0；确立「并行执行 ≠ 可独立验证 ≠ 可独立归属」；提出 MVWU 为下一层抽象 | 研究完成（三轮外部评审，见 `docs/reviews/review-260915-2300.md` / `review-260615-2339.md` / `review-260916-0828.md`）；DAG 降为条件触发（`E_pipeline` 超阈值） |
| `design-mvwu-protocol.md` | MVWU（Minimum Verifiable Work Unit）协议设计：把既有 batch 实践升格为协议原语——四不变量（Boundary/Verification/Provenance/Composability）+ 最小契约（`P2-design.md` frontmatter 的 `batches[].tests_filter` + `P4-evidence/{batch}.log`）+ 字段预算（既有权 2 + 新增 ≤3）+ 四态 verdict（`UNKNOWN ≠ PASS`）+ 三阶段实施（阶段 1 零内核改动）；含 I1 可归属性的同轴口径实证（16 个多批任务仅 2 个 = 13% 逐批 commit） | 设计定稿，待立项（TAG-MVWU-001 试点方案见 §7） |
| `design-scope-plus-declaration-form.md` | SCOPE+ 行首声明形态的判据与文档对齐（为何必须**双侧协同**放宽 `SCOPE_PLUS_RE`/`SCOPE_RESOLVED_RE`；为何**刻意不覆盖**标题形态与行首反引号形态——含量化取舍（标题 4／反引号 5 个任务转红）与仍未覆盖的真声明如实登记） | 已落地（2026-10-01 hotfix，RM-AG0077⑦ 遗留项收尾）|
| `design-marker-single-source.md` | **正文标记形态单源**：形态判据收敛为 `rules/markers.yaml` + `agate_markers.py`（取值）+ `agate-mark.py`（生成）；动机是实测发现同一「行首」概念已有 3 套实现（6 种形态 3 种分叉，粗体 `**[DESIGN_GAP: x]**` 静默计 0）。含 mk_1~mk_5 守护、非目标划界（不统一语法/不消灭文档复述/不机械化语义判断） | 已落地（2026-10-02）|
| `design-tag0050-task-data-contract.md` | **任务数据契约：结构化判定 + 可信写入 + 任务版本**（TAG0050 设计，10 批 A0–A4/B/C/D/E/F）：判定只读结构化数据、正则只作绊线；任务数据分「系统事实 / agent 声明 / 叙事」三类各一写入方；契约按等级冻结（`rules/task-data/level-N.yaml` + 黄金 fixture）；任务以账本首行 `task_created` 记等级（只升不降）取代日期门槛与 judge 开关；可信锚点为 `agate-ci-verify` 逐提交回放 CI。配套：实验需求 `exp-tag0050-task-data-contract.md`、复现脚本 `archived/design-notes-2026-09/repro-tag0050.sh`、独立评审 `archived/design-notes-2026-09/review-r1..r4.md`、前置评审 `review-tag0042-implementation.md` | 设计待落地（TAG0050 立项，RM-AG0099；r4 APPROVE WITH CHANGES）|
| `r6-differential.sh` + `r6-allowlist.yaml` | **R6 双向差分可执行判据**（TAG0050 批 A1 交付物，设计 §8 / P2 §3.2-3.3）：把「legacy 任务的 gate 退出码与 ERROR 集合不变」变成机械判据——对每个 legacy 任务、其阶段 gate 比较 before/after 协议的 (rc, ERROR 集合)，差异须匹配 allowlist 某条规则否则 exit 1；脚本自核验每个 corpus 原仓库 `git status --porcelain` 为空；负向用例=删 allowlist 必需规则即变红。接口 `--before/--after/--corpus/--allow` | 已落地（TAG0050 批 A1）|
| `review-tag0042-implementation.md` | TAG0042（v0.79.0）实施后独立评审：I-1–I-9 发现清单（P8 `delivery` 子串判定、义务 M 由作者自标、`agate-ci-verify` 恒 SKIP/假 PASS、`gate_layer` 无消费方、`release.preset` 无消费方、`agate-run` 基线比对恒失败等） | TAG0050 承接 I-1/2/4/5/6/7/8；I-3/I-9 另议 |
| `v0.9.0-master-plan.md` | **Agateon v0.9.0 总计划（M1–M4 自主迭代交付蓝图）**：从纯文档协议演进为 Intent-to-Outcome 有状态控制面运行时（SQLite WAL + Git Worktree 隔离 + 4 态独立验证 + 多 WorkUnit 调度 + 多 Harness 适配 + HTTP/MCP/Web UI + 历史只读导入），同时保持 100% 兼容既有 `P0–P8` 协议 | 已落地（TAG0052–TAG0055，v0.9.0 READY）|
| `design-tag0052-runtime-vertical-slice.md` | **TAG0052 M1 垂直切片规格**：5 核心持久化实体（Task/WorkUnit/Dispatch/AssuranceRecord/Event）+ ProfileSpec 契约、SQLite WAL 单事务落盘、Intent-Before-Launch 幂等、5 路 UNKNOWN 崩溃恢复与机械变更集越权审计 | 已落地（TAG0052 M1）|

新增决策记录时，按这个格式写：问题是什么 → 讨论过哪些方案及为何否决 → 最终采纳的方案及理由 → 状态（已决策待落地 / 已落地，落地位置写清楚）。
