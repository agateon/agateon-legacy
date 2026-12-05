# Agateon v1.0.0 产品与架构完整蓝图（Draft v10 · 系统校准冻结版）

> **文档状态**：产品设计系统校准冻结版（Draft v10 — 结合 2026 年底 Harness/控制面真实水位与红队审计完成整体顺通：明晰“是什么 / 为什么 / 怎么用”与日常双轨工作流、引入 `Workspace` 活项目边界与 `Fast-Path / Contract-Path` 双轨、将沙箱外 LLM Egress/Auth Proxy 纳入安全闭环、校准竞品与 `Profile` 边界、瘦身 M3 前端并保持 M2 范围不变）  
> **核心定位**：**在 Harness 之上的本地优先、跨 Harness、开放域可验证智能控制面（Local-First, Cross-Harness, Open-Domain Verifiable Control Plane）**  
> **根本设计信条**：**人类的注意力将越来越昂贵。Agateon 的终极目标，是在严格保护人类注意力的前提下，以极低日常摩擦和可验证的信任，把复杂目标真正做到位。**  
> **断代口径**：彻底重建基础设施，不兼容 `v0.90.0` 的历史数据、`agate-workspace/`、`P0–P8` Markdown 协议与 `git commit` 钩子；仅吸收旧版经过实战验证的工程机制（CmdStream 存活与空转检测、四态验收裁决、幂等意图书写、哈希链账本与跨平台 Harness 适配经验）。  
> **文档维护铁律（严禁打补丁）**：本文件是 `v1.0.0` 的单一权威设计源。每次迭代均通盘检查跨章节联动并整体重构，严禁叠加碎片补丁或保留前后矛盾条款。

---

## 1. Agateon 是什么、目的何在、用户怎么用

### 1.1 第一性原理：用「可验证信任 + 极低日常摩擦」保护人类注意力

2026 年底，AI 编码与工具调用的“生成能力”已经严重过剩，真正的瓶颈全面转移到了**人类注意力与交付验收**：
- 人们不敢放心放手，是因为底层 Agent 执行期缺少硬隔离（可能破坏原文件、读取 `~/.ssh` 等敏感凭证、或通过外联触发不可逆外部副作用）；
- 人们被迫花数倍时间审阅产物，是因为 Agent 擅长“静态看起来合理、实际没跑通”或“子任务全绿但总目标有缺口”；
- 同时，如果控制面把每一次随手微调都包装成重型审批与多轮冷启动仪式，系统本身反而会成为新的注意力消耗源。

**Agateon v1 的核心存在价值**：做一层架在任意底层 Harness 之上的**本地零信任治理与可验证交付控制面**——**没凑齐客观验收证据绝不打扰人，日常小活零仪式快跑，复杂与高风险目标强契约闭环**，让人真正做到“放心走开，只看经过验证的结果”。

### 1.2 用户怎么用：三条核心日常工作流

Agateon 不强迫用户改变工作习惯，围绕持久化 **`Workspace`（活项目容器）** 提供三条低摩擦使用路径：

1. **日常高频微调（`Fast-Path` 零调用税快轨）**  
   用户在 CLI（`agateon run ...`）或单页焦点面板对着已绑定的 `Workspace` 下达低风险单步指令（如“修一下这个单测”“把这批发票按月份重命名归类”）。控制面 **0 次额外 LLM 冷启动**，直接获取 `Workspace` 写互斥锁 → 拉起隔离区与 OS 沙箱驱动底层 Harness → 跑 Tier 1 确定性校验 → 通过即按策略自动回写（或置 `auto_writeback: false` 留隔离区只出 Diff 与回执供一键签收）。
2. **复杂 / 跨步骤 / 开放域目标（`Contract-Path` 强契约闭环）**  
   用户下达复杂目标（如“重构模块并补齐安全测试”“调研竞品并产出带引文核查的报告”）。控制面合并意图对齐与初始规划（前置控制面调用 ≤ 1 次），固化带三层条款来源的 `OutcomeContract`（仅高风险 `unconfirmed_assumption` 才问 1 个带默认项的问题），按 `Profile` 展开 `PlanRevision` DAG 并无污染挂载 `Skill`，在 OS 沙箱 + 沙箱外 Egress/Auth Proxy 中推进；运行中用户可随时 `followup` / `steer_now`（控制面确定性落账并原地升版契约）或合盖休眠后凭底层会话 ID 断点续跑；完结时强制通过分级验证与 Goal 级终验，交付精炼可读的 `Verifiable Receipt`。
3. **被上游 IM / 个人助手调用（受控履约后端）**  
   OpenClaw 或其他上游 Agent 通过 MCP / REST 提交目标，遇到高风险假设或外部不可逆写动作时，控制面通过带 `correlation_id` 的双向 Webhook 回调把 1 句话证据卡片送到用户手机/IM，用户点一下即可放行或否决，无需切回桌面工作台。

### 1.3 清晰划界：核心护城河 vs. 支撑层 vs. 行业标配

为了避免把底层厂商已经商品化的能力当卖点，Agateon 严格区分以下三层：

| 能力分层 | 具体内容 | Agateon 的定位与策略 |
| --- | --- | --- |
| **1. 底层 Harness 原生能力**（优先驱动，绝不重写） | 代码读写与工具调用、Git `--worktree`、Subagents / `Agent Teams`、原生结构化 JSON 输出、原生 `SKILL.md` / `AGENTS.md` / MCP 加载与会话续传（`--resume` / `--session`） | **视为无状态可热替换的算力 Worker**；启动期做能力探测并优先驱动原生能力，不造轮子也不绑死单厂商 |
| **2. 轻量支撑层**（必须好用、兼容开放标准，但不当噱头） | 遵循 AAIF 标准的 `SKILL.md` 无污染装配、控制面 `Profile` 治理剧本、厂商中立本地三层记忆、单页焦点工作台与低噪 Webhook | **克制实用、兼容开放标准**：服务于“只订 1 家空白 Harness 即可开箱武装”与跨 Harness 资产可携带，绝不堆砌重型审批与前端花活 |
| **3. Agateon 核心护城河**（真正不可替代的控制面价值） | ① **可运行证据驱动的 `OutcomeContract` + 分级验证 + `Verifiable Receipt`**（直击 AI 交付审查瓶颈）；② **本地零信任执行网关**（工作区分离 + OS 沙箱 5 项正反向实测探针 + 沙箱外 LLM Egress/Auth Proxy 凭证零进沙箱 + `Pre-Action Gate`）；③ **脱离纯 Git 仓的本地开放域持久化作业面**（一等 `Workspace` 并发写锁 + `Fast-Path / Contract-Path` 双轨 + `events.seq` 确定性干预闭环 + 崩溃/休眠恢复） | **全部架构打磨与工程投入的第一焦距** |

### 1.4 客观校准主流竞品的真实能力与分层关系（2026 年底水位）

| 产品 / 范式 | 真实强项（客观校准） | 与 Agateon 的核心差异 | Agateon 与其关系 |
| --- | --- | --- | --- |
| **Claude Code / OpenAI Codex / DSH / OpenCode** | 顶级底层执行引擎；具备强工具执行、原生 Worktree、后台子代理、文件式记忆（如 Claude Dreaming）与 `dsh --profile` 运行时插件叠层 | 强厂商绑定或偏单会话/编码视角；静态 Review 多不跑运行态验证；本地默认沙箱仍存在读 `~/.ssh` 或共享守护进程绕过缺口 | **底层执行引擎（驱动与放大，绝不竞争）**。只订阅 1 家空白 Harness 即可用满 Agateon 核心能力 |
| **DeepSeek Super-agent / Anthropic Claude Tag** | 多渠道常驻前厅调度层（Router–Worker 双层并发、Thread 订阅直通、群聊异步协作） | 核心是“24×7 常驻前厅接单派活”，代价是读缓存 Token 成倍放大且面临群聊不可信输入与权限裸奔风险；Agateon **不做 24×7 常驻群聊 LLM Router，也不默认开启后台投机执行** | **上下层互补**：Agateon 专注确定性治理与可验证交付，未来可作其下游受控履约后端 |
| **Anthropic Managed Agents / Cloudflare Durable Agents** | 云端三分离基础设施（Append-only Session Log + Stateless Harness + Disposable Sandbox，凭证锁在沙箱外 Proxy Vault） | 托管云原生或单厂商强绑定，无法直接安全操作用户本地私密文件与多 Harness 订阅 | **吸收其架构精髓（日志/执行分离、凭证不进沙箱）**，落地为本地优先、跨 Harness 形态 |
| **OpenClaw Gateway / Paperclip AI** | OpenClaw 强在个人多渠道随身触发；Paperclip 强在公司组织架构式多 Agent 编排与预算熔断 | OpenClaw 偏高权限通道网关（安全面大）；Paperclip 偏拟人公司岗位管理台且将验收重担留给人类；Agateon 拒绝 20-Agent 拟人工厂与重型组织配置 | 边界清晰；通过双向 Webhook/MCP 协同而非竞争 |
| **Cursor Cloud Agents / Conductor** | 云端 VM 并行编码与 Git Worktree 审阅面板（Conductor 已于 2026 年 11 月被 Meta 收购退场） | 强绑定 Git 仓库与无状态云端环境，难以覆盖本地私密资产与开放域工作流 | 不进入纯代码 Diff 看板红海 |

### 1.5 开放域能力的诚实边界与明确不做什么

- **开放域诚实边界**：Agateon 不做封闭任务类型枚举，覆盖软件工程、深度研究、文档/多模态创作、本地大批量文件整理与外部信息采集。但严格受限于宿主机实际具备的 **CLI/MCP/软件能力、OS 权限与可观测验证手段**；调研发现缺工具或无可验证手段时，必须如实报告缺口或降级为“仅产出方案与脚本”，绝不伪造完成。
- **目标用户**：同时推进多项目、日常混杂“代码工程 + 开放域非代码任务”的**重度个人开发者、独立构建者及小型技术/跨职能团队**。
- **明确不做什么**：不做 LLM API 代理/模型网关；不做底层 Coding Harness；不做 24×7 常驻群聊 LLM Router 与无授权后台投机执行；不做重型代码 Diff IDE 或多视图瀑布看板；不做拟人化公司组织 ERP。

---

## 2. Harness-First 架构：原生能力驱动与职责边界

**核心原则**：Agateon 不要求用户额外配置裸 LLM API Key。**底层 Harness 负责“智能推理、工具执行与原生运行时能力”，Agateon 控制面负责“确定性治理、双轨任务流编排、Skill 无污染装配、零信任安全隔离编排、分级验证与审计”。**

### 2.1 职责切分矩阵

| 维度 | 底层 Harness 负责（优先驱动原生能力） | Agateon 控制面确定性负责（绝不交给模型自由发挥） |
| --- | --- | --- |
| **意图与目标契约** | `Contract-Path` 下协助将大白话整理为结构化草案，显式区分用户明确要求、推导项与待确认假设 | 维护 `Workspace` 写互斥锁与双轨路由；锁定版本化 `OutcomeContract` 与条款来源；高风险待确认假设交人确认；执行 4 类变更边界 |
| **Skill 装备与执行** | 加载无污染注入的 `SKILL.md` 装备，在受限沙箱内调用工具完成任务 | 执行 Skill 调研、整改与风险扫描；锁定版本/SHA-256 与声明权限；按次无污染注入并在验收后剥离 |
| **隔离与权限执行** | 按控制面指令启用原生 Worktree 与 OS 沙箱参数（若支持） | 编排“工作区分离 + OS/容器沙箱 + 沙箱外 LLM Egress/Auth Proxy”；模型之外物理拦截外部不可逆动作（`Pre-Action Gate`）；带 `realpath` 路径锁与并发冲突检测的受控回写 |
| **过程观测、干预与恢复** | 输出原生 CLI 事件流 / 日志 / 退出码，提供原生 `session_id` 续跑能力 | 经 CmdStream IR 实时判定活跃/卡死/重复空转；以单调 `events.seq` + `idempotency_key` 确定性处理 `followup`/`steer_now`/急停并返回状态回执；记录 `harness_session_id` 支撑休眠/断网续跑 |
| **分级验证与交付** | 在 Tier 2/3 中以全新只读上下文（Fresh Context + Read-Only）担任复核者，输出 P0–P3 缺陷 | 运行 Tier 1 确定性校验与运行态证据采集；按“风险 × 证据质量 × 成本”决策验证强度；执行四态裁决、P0/P1 停止规则与 Goal 终态验收 |
| **记忆与审计** | 提出记忆增量/更新候选（AUDN） | SQLite WAL 持久化三层可控记忆（用户透明可查改删）；记录防误损事件账本并生成精炼 `Verifiable Receipt` |

### 2.2 Harness-First 工程落地纪律

1. **粗粒度调用与调用税红线**：所有确定性控制面逻辑（状态流转、Workspace 锁、依赖调度、路径锁、Tier 1 机械校验、CmdStream 心跳、事件落库与干预回执）均由控制面本地代码毫秒级完成。`Fast-Path` 额外控制面 LLM 调用必须为 **0 次**；`Contract-Path` 合并意图对齐与初始计划，前置控制面 LLM 调用 **≤ 1 次**，严禁靠低频 LLM 轮询盯梢（拒绝语义 Watchdog 噪音与调用税）。
2. **分层档位路由（防假旋钮铁律）**：适配器声明可用档位（`fast` / `standard` / `deep`），所有在 `Profile` 或适配器中声明的路由与治理旋钮必须被控制面真实消费并配行为级测试，严禁留存“声明但零消费”的空旋钮。
3. **原生结构化契约 + 薄适配器屏蔽怪癖**：优先使用原生结构化输出配合 Schema 校验；已知平台差异统一收敛在薄适配器层，启动时执行能力自探测（Capability Probing）。
4. **可选 `BrainProvider` 逃生口**：默认 100% `HarnessBrainProvider`（零额外 API Key）；仅当高级用户主动配置轻量模型接口追求更低控制面延迟时作为可选加速，绝非前提。

---

## 3. 核心概念：`Workspace`、`Profile` ≠ `Skill`、Skill 安全与三层记忆

### 3.1 清晰划界：`Profile`、`Skill`、DSH `--profile` 与控制面元协议

| 概念 | 给谁用？ | 本质是什么？ | 区别与举例 |
| --- | --- | --- | --- |
| **`Profile`（治理与验收任务流剧本）** | **给 Agateon 控制面用** | 面向一类目标的**端到端编排、隔离与验证剧本**：承接 `Contract-Path` 意图、展开 `PlanRevision` DAG、规定每步挂载的 `Skill`、隔离策略、分级验证项与预算红线 | 与 DeepSeek Harness 的运行时插件启动叠层 `dsh --profile`（`web`/`headless`/`sdk`）**完全不同**；例如“软件功能迭代 Profile”“深度竞品研究 Profile” |
| **`Skill`（专项执行装备）** | **给底层 Harness 用**（由 Agateon 无污染装配） | 遵循 AAIF 开放标准的便携能力包（`SKILL.md` + 可选 `scripts/`/`references/`/`assets/`），教 **Harness** *怎么做某件专业活* | `blender-python-cad`、`pdf-invoice-extractor`、整改后的 `agency-agents` 领域专家 Skill |
| **控制面元协议（Meta-Protocol）** | **Agateon 内部私有** | 控制面调用只读 Harness 做意图/计划对齐、Skill 风险体检、Tier 2/3 复核时注入的标准指令与 JSON Schema | `intent-align-v1`、`isolated-review-v1`、`skill-triage-v1` |

### 3.2 `Profile` 的六要素结构（`Contract-Path` 驱动，`Fast-Path` 零负担绕过）

对普通用户默认隐藏技术细节；在 `Contract-Path` 下由 6 要素构成，而 `Fast-Path` 直接套用极简默认策略跳过编排仪式：
1. **意图与终态契约模板**：指导将大白话整理为带条款来源标注的 `OutcomeContract`；
2. **任务流拓扑蓝图（Task Flow Blueprint）**：定义默认阶段流转、串并行关系与上下游 `Artifact` 传递边；
3. **阶段 Skill 装备清单**：声明各阶段给底层 Harness 挂载的 `Skill`；
4. **原生能力驱动与安全隔离策略**：声明隔离形态、OS 沙箱/Egress 策略与 `Pre-Action Gate` 规则；
5. **分级验证契约**：声明 Tier 1 确定性校验项与 Tier 2/3 复核关注维度；
6. **路由与预算策略**：推荐各阶段档位（`fast`/`standard`/`deep`）、步数/超时防空转阈值与重排/重试上限。

### 3.3 空白 Harness 的 Skill 装配、安全边界与生命周期管理

即使用户只装了**完全空白的 Harness**，Agateon 也能按需为其武装领域 Skill，同时坚守严格的供应链与执行安全纪律：
1. **完整元数据与来源锁定（Provenance & Pinning）**：强制记录来源标识（URL/Commit/时间戳）、整包 SHA-256 锁定、声明权限边界（Shell/脚本/联网/读写）与四态生命周期（`candidate` → `experimental` → `verified` → `revoked`）。
2. **风险降低而非安全保证（扫描 + 隔离双防线）**：静态整改与风险扫描（凭证外传、越权删文件、静默装包）**仅作风险降低措施，绝不视为安全保证**；真实安全由执行期最小权限沙箱 + Egress/Auth Proxy + `Pre-Action Gate` 兜底，含脚本第三方 Skill 在非 `PASS` 沙箱下硬阻断。
3. **无污染按次装配（Scoped Ephemeral Provisioning）**：绝不污染用户原项目仓库或全局 `~/.claude/`、`~/.codex/` 配置；按适配器能力临时挂载并在受控回写前 100% 剥离。

### 3.4 厂商中立三层本地记忆、长程上下文装配与 9 个一等概念

- **三层本地可控记忆**（SQLite 存储，透明可查/改/删，写时执行 AUDN 冲突消解，跨 Harness 自动共享）：① 用户偏好与情景记忆；② 项目与工作区知识；③ 程序化能力资产库（`Profile` 与带版本/权限元数据的 `Skill`）。
- **长程上下文装配原则（Inline 摘要 + Spill 指针）**：多 `PlanRevision` 或大体积 `Artifact` 向下游传递时，控制面仅将“当前有效条款 + 上游 `Artifact` 路径清单与精简摘要”内联进提示词，大日志与完整历史保留在隔离区只读路径供 Harness 按需读取，防止缓存失效与长提示稀释硬约束。
- **稳定不变的 9 个一等领域概念**（辅以工程容器 `Workspace` 承载跨天活项目与并发写互斥锁、运行节点抽象 `Runner` 预留跨机扩展）：`Goal`、`Profile`、`Skill`、`PlanRevision`、`WorkUnit`、`Attempt`、`Artifact`、`AssuranceRecord & Evidence`、`MemoryEntry`。

---

## 4. 核心智能闭环：可信目标契约与效果导向分级验证

### 4.1 双轨入口与 `OutcomeContract` 可信度分层

- **`Fast-Path`（低风险单步微调）**：跳过前置 LLM 契约对齐仪式，由控制面代码确定性合成“单条 `user_explicit` 隐式 `OutcomeContract v1`（取原始指令）+ 单节点 `PlanRevision v1`”（0 次额外 LLM 调用），直接持 `Workspace` 写锁进沙箱执行 + Tier 1 校验 + 按 `auto_writeback` 策略落盘或留隔离区待一键确认。
- **`Contract-Path`（复杂 / 高风险 / 开放域目标）**：固化版本化 `OutcomeContract`，每条验收条款必须显式标注三类来源之一，杜绝“模型自己编造验收标准”：

| 条款来源分层 | 含义 | 控制面处置与权威级别 |
| --- | --- | --- |
| **`user_explicit`（用户明确要求）** | 直接来自用户本轮指令或用户显式确认的硬偏好/红线 | **最高权威，模型不可静默删改或放宽**；仅允许人类通过 `steer_now` 主动升版契约，客观无法达成时产出 `NEEDS_HUMAN_DECISION` |
| **`model_derived`（模型操作化推导）** | 控制面为把大白话落成可执行、可机械校验的具体条目而推导出的细化标准 | 低/中风险下可随默认策略生效，但在契约与交付凭证中必须明确标出为“推导条款”，绝不可与 `user_explicit` 冲突 |
| **`unconfirmed_assumption`（待确认假设）** | 用户未言明、存在多解或影响交付方向的隐含前提 | 低风险且完全可逆时可采用默认假设先跑并在交付凭证置顶高亮；**高风险、不可逆或返工代价高时严禁模型拍板，启动前以 1 个带默认推荐项的聚焦问题交人确认** |

### 4.2 效果导向的分级验证（直击 AI 交付审查瓶颈）

核心原则：**用可运行客观证据替代人工逐行看 Diff；按「任务风险 × 证据质量 × 成本」动态决定验证强度**；单 Harness 完整可用，异源复核是高风险场景下的可选增强。

| 验证层级 | 准确定义与机制 | 独立性诚实边界 | 所需条件 |
| --- | --- | --- | --- |
| **Tier 1：外部确定性验证**（必选基线） | 在 Worker 之外由控制面机械执行：单测/构建/Lint、端到端运行态抽测、Schema 与引文核查、文件/媒体元数据校验、变更范围审计、`Dry-Run` 清单校验，输出 4 字段 `Evidence`（`executed / scope_covered / claims_proven / uncovered_gaps`） | **最强客观独立性**（不依赖任何模型判断） | 零额外模型成本 |
| **Tier 2：单 Harness 隔离上下文复核**（默认语义复核） | 控制面开启**全新无历史对话的只读上下文（Fresh Context + Read-Only）**，仅投喂 `OutcomeContract` + 最终 `Artifact` + Tier 1 客观 `Evidence` 与 `uncovered_gaps`，输出 P0–P3 分级问题 | **诚实边界**：有效消除对话锚定与自我辩护偏差，**但不夸大为完全模型独立**——同一模型家族仍可能存在同源盲区 | **仅需 1 家 Harness 即可运行** |
| **Tier 3：异源模型 / 异源 Harness 交叉复核**（可选高保真增强） | 调度与执行者不同模型家族或不同 Harness 交叉复核；代码层强制校验 `reviewer_harness_id != worker_harness_id`（或不同模型家族），严禁同源冒充 Tier 3 | 进一步降低同源模型盲区，仍以 Tier 1 客观证据为锚 | 本机具备 ≥2 个可用模型/Harness（可选） |

- **动态选档与按缺陷类别停止规则**：高证据质量 + 低风险任务过 Tier 1 即交付；中风险/开放域默认 Tier 1 + Tier 2；高风险/低客观可测性优先 Tier 1 + Tier 3（单 Harness 自动降级 Tier 1 + Tier 2 并在凭证置顶 `uncovered_gaps`）。Tier 2/3 复核中 **P0/P1 清零即放行**，P2/P3 记入 `Verifiable Receipt` 不触发返工循环。
- **Goal-Level 终态集成验收**：所有 `WorkUnit` 完成后强制回归顶层 `OutcomeContract` 逐条核对总目标；局部全绿但总目标有缺口时，预算内自动触发补救 `PlanRevision`，超预算转 `Human Inbox`。

---

## 5. 本地零信任安全网关：隔离边界、凭证不进沙箱与外部资源保护

Agateon **严格区分「工作区分离（Workspace Separation）」与「安全隔离边界（Security Isolation Boundary）」**，并进一步吸收行业教训，确立**“凭证永不进执行沙箱”**的零信任防线。

### 5.1 三层安全防线的精确职责边界

| 隔离层级 | 真正能防什么？ | 不能防什么？ | 谁负责执行？ |
| --- | --- | --- | --- |
| **第一层：工作区分离 + 并发写锁**（`Workspace` 互斥锁 + 原生 Worktree / `StagedWorkspace` / 只读输入+输出沙箱） | 防止多 Goal 并发踩踏同一目录、执行期误覆盖与脏文件污染；提供干净回写基准 | **防不住**带自由 Shell 的 Agent 主动越界访问原目录、读 `$HOME` 凭证或任意外联 | `Workspace` 锁由控制面持有；Git 优先驱动原生 Worktree，非 Git 由控制面提供 CoW 暂存或只读输出沙箱 |
| **第二层：OS / 容器安全沙箱 + 沙箱外 LLM Egress/Auth Proxy** | **执行期真正的安全防线**：内核层硬拦截原目录写、隐藏 `~/.ssh`/`~/.aws` 等敏感 `$HOME` 目录、默认 `--unshare-net` 断网；通过沙箱外极简本地 Proxy **仅放行白名单 LLM API 域名并在沙箱外注入认证头**，实现“联网 Harness 依然断网隔离且凭证不进沙箱” | 不理解业务语义（无法判断一次合法外部写调用是否超出用户预算或意图） | 优先驱动原生 OS Sandbox；缺乏原生强沙箱时由控制面套用 Linux `bwrap`/`unshare`、macOS Seatbelt 或容器包装器 + 沙箱外本地 Egress/Auth Proxy |
| **第三层：控制面策略与 `Pre-Action Gate`** | 在模型之外物理拦截经控制面托管的外部不可逆写操作；校验 `realpath` 防符号链接逃逸；剥离临时 Skill 后事务化受控回写并记录并发冲突检测 | 仅靠应用层策略无法约束脱离沙箱的任意原生 Shell 子进程 | **Agateon 控制面确定性执行** |

### 5.2 四类资源的组合防线与降级红线

1. **Git 代码仓库**：`Workspace` 写锁 + Worktree（沙箱内主仓 `.git` 只读/禁写）+ OS 沙箱与 Egress/Auth Proxy + 验收后受控合并/补丁。
2. **中小型非 Git 目录**：`Workspace` 写锁 + `StagedWorkspaceIsolator`（CoW 暂存副本）+ OS 沙箱与 Egress/Auth Proxy + 基准哈希并发冲突检测 + 剥离临时 Skill 后事务化受控回写（支持回滚）。
3. **超大型 / 不可拷贝非 Git 目录**：`Read-Only Input + Dedicated Output Sandbox` + OS 沙箱只读挂载 + `Plan Manifest` 校验后由控制面确定性落盘。
4. **外部资源与跨应用副作用**：默认断网/仅白名单 LLM 域名；外部写操作封装为结构化 `ActionProposal`，由控制面通过 `Pre-Action Gate` 物理拦截，经 `Human Inbox`（或带 `correlation_id` 的双向 Webhook 审批回调）确认后放行。
5. **无 OS 沙箱或无 Egress Proxy 降级红线（绝不假装隔离）**：运行时正反向 5 项探针如实回报 `fs_isolated` 与 `net_isolated`；任一缺失时严禁宣称防绕过隔离，高风险任务与含脚本第三方 Skill 硬阻断。

### 5.3 网络与凭证安全红线

- 默认仅监听 `127.0.0.1`；开启非回环监听时强制启用 Bearer Token / `HttpOnly` Session 鉴权；跨网段访问交由 Tailscale / Cloudflare Tunnel / Nginx 反代。
- 本地配置文件严格 `0600` 权限；外部审批回调令牌采用短时效 HMAC 签名与一次性消费。

---

## 6. 注意力保护机制、确定性干预闭环与零侵入基础设施

### 6.1 四类变更边界（锁死模型擅自加戏，不束缚人类主动迭代）

| 变更类别 | 含义与例子 | 控制面默认处置 |
| --- | --- | --- |
| **1. 上下文更新** | 上游产出为下游补充事实、路径、参数或新参考资料 | **全自主生效**，记入事件账本，零打扰 |
| **2. 计划调整** | 在既有 `OutcomeContract` 与权限边界内拆细、重排未开始步骤或定向修复 | **预算内全自主生效**，生成新 `PlanRevision` |
| **3. 模型目标扩张** | 执行中**模型**顺手发现“无关 bug / 值得加的新需求”，超出原 `OutcomeContract` | **严禁静默执行，也绝不弹窗打断！** 自动归档为 `Follow-up Proposal` 附于交付凭证，由人之后决定是否新开 Goal |
| **4. 权限 / 风险扩张或人类主动改向** | 突破隔离边界、Skill 越级权限、不可逆外部写、超预算，或人类主动发起 `steer_now` 修改目标 | 权限/风险扩张强制暂停转 `Human Inbox`；**人类主动 `steer_now` 允许在运行中原地升版 `OutcomeContract` 并作废未完成步骤**，无需被迫关单重开 |

### 6.2 确定性干预闭环、休眠续跑与「证据型交付凭证」

- **客观过程透视**：经 CmdStream IR 提炼可读执行轨迹（Breadcrumbs）与存活健康灯（`活跃中` / `长耗时正常` / `疑似卡死或重复空转预警`）；防偏航靠合理 `WorkUnit` 粒度、确定性超时/步数硬上限与 CmdStream 模式检测，不引入高误报的语义 Watchdog。
- **确定性全双工干预（绝不靠模型自觉回话）**：`followup`、`steer_now`、Kill Switch 与外部事件均带 `idempotency_key` 与全局单调 `events.seq` 游标，由控制面代码在单事务内落账并立即返回确定性回执（`APPLIED` / `QUEUED_NEXT_REVISION` / `NOOP_ALREADY_TERMINAL`）；外部不可信输入严禁沿用原会话特权或修改白名单/`OutcomeContract`。
- **崩溃与休眠韧性**：派发前先 WAL 落盘 `Attempt(PENDING)`（防重复外部副作用）；同时记录底层 Harness 原生 `harness_session_id`，区分进程硬崩溃（收敛 `UNKNOWN` 交核验/人工）与笔记本合盖/断网中断（支持安全恢复续跑）。
- **试运行与零破坏预览**：需要“先跑看结果、暂不改原目录”时，直接将 `auto_writeback` 设为 `false`，任务在隔离区跑完后输出完整 Diff 与 `Verifiable Receipt` 供一键决定是否回写，不额外扩张策略状态。
- **决策级 `Human Inbox` 与 `Verifiable Receipt`**：只展示支撑快速决策的核心客观证据——逐条对照 `OutcomeContract`（含来源标注与待确认假设高亮）、分级验证结论与运行态证据摘要、变更影响面与沙箱状态（`fs_isolated`/`net_isolated`）、可选 `usage`/`revision_count` 与一键签收/回滚入口。

### 6.3 零侵入存储、防误损审计账本与 Runner 边界

- **零侵入目录**：统一存放于 `~/.config/agateon/`、`~/.local/share/agateon/` 与 `~/.cache/agateon/`（支持 `AGATEON_HOME` 覆盖），对任何用户项目目录零隐藏文件污染。
- **SQLite WAL 单库收敛**：持久化 `Workspace` 写锁、核心实体、双收件箱（`Human Inbox` + `Agent/Runner Inbox`）与带全局单调 `seq` 及 SHA-256 哈希链的事件账本（诚实定位：本地防误损、防执行 Agent 静默篡改与原子预算账本，不等价于防本机 root 的硬件 TEE）。
- **Runner 抽象（本地优先、分布式就绪）**：默认内置 `local` Runner，协议层为未来跨机节点留口；DSH 坚持薄适配 + 能力自探测，主界面不绑死特定 Harness。

---

## 7. 产品接口与渐进式工作台（API-First · 单页焦点先行）

- **API-First 统一底座**：完备 REST JSON API（`/api/v1/*` + OpenAPI 3.1）+ SSE 实时事件流（支持 `Last-Event-ID` 基于 `events.seq` 断线续传）；全写操作支持 `Idempotency-Key` 幂等与结构化错误码。
- **双通道对等与双向外部回调**：人类使用一等 CLI（`agateon ... [--json]`）与极简响应式 Web 焦点面板；上层 Agent / IM 网关使用 REST/SSE、极薄 `agateon mcp`（5 工具）以及支持 **`correlation_id` 双向审批回调**的低噪 Webhook。
- **前端渐进策略（先验证闭环，不早造重前端）**：
  - **M3 交付极简单页焦点工作台（桌面 + 手机 PWA）**：顶部常驻意图框（支持 `Fast-Path` / `Contract-Path`），单页收拢 `🔴 等你决定（Human Inbox）` → `🟢 自主运转中（实时轨迹 + 存活灯 + 一键 followup/steer_now/急停）` → `✅ 已验证交付（Verifiable Receipt + Follow-up Proposals）`，并附精简环境探针状态条；
  - **M4 按 30 天高强度真实自用反馈按需扩展**：再决定是否补齐多项目泳道图或独立能力/记忆图形编辑页，避免在核心控制面定型前陷入重前端维护泥潭。
