# Agateon v1.0.0 系统需求规格与总体技术方案

> **文档编号**：`AGATEON-V1-SPEC`（**状态：已冻结，进入 Prototype 1 工程实施**）  
> **上游产品基线**：`docs/v1/PRODUCT-BASELINE.md`（固定 9 个一等核心概念，不扩张概念、不引入重型外部中间件）  
> **适用读者**：项目负责人及所有协同研发节点（人类开发者、Gemini、OpenCode、DSH、Claude Code、Codex）  
> **维护纪律**：本文件是 `v1.0.0` 的单一权威系统技术规范。每次修订均须通盘评估跨章节联动并整体改顺，严禁叠加补丁段落或保留历史修订痕迹。

---

## 1. 系统边界与层次划分（系统 → 分系统 → 软件配置项/模块）

按照标准系统工程层次，将 **Agateon 系统** 清晰划分为 **2 个部署级分系统** 与 **10 个软件配置项（模块）**：

- **分系统一：控制面核心服务（`agateon-core`，Python 3.11+ 单进程运行时）**  
  承载领域模型、端口契约、确定性控制面编排、执行期隔离运行时、Harness 适配与观测层、SQLite WAL 持久化与审计账本，以及 CLI / HTTP REST + SSE / MCP 接入面。
- **分系统二：多端 Web 工作台（`agateon-web`，Vue 3 + TypeScript 响应式 PWA）**  
  纯 API 驱动的桌面与手机端交互界面；构建后的静态产物内嵌至 Python 发布包，由 `agateon-core` 单进程直接托管，零独立前端运维成本。
- **外部被控生态（不属于 Agateon 内部代码）**  
  宿主机已安装的底层 AI Harness（OpenCode / DSH / Claude Code / Codex）、操作系统沙箱设施（Linux `bwrap`/`unshare`、macOS Seatbelt）及社区 `SKILL.md` / `agency-agents` 资产。

### 1.1 系统总体架构与模块依赖图

下图严格区分 **静态代码导入依赖（实线箭头）** 与 **启动期组合根装配（虚线箭头）**：`control` 仅面向 `domain` 与 `plugins` 的抽象端口编程，基础设施实现（`isolation`、`adapters`、`storage`）仅实现端口且彼此零耦合，天然杜绝循环依赖。

```mermaid
flowchart TB
    subgraph WEB["分系统二：多端 Web 工作台 (agateon-web · Vue 3 PWA)"]
        UI["桌面 / 手机 PWA 界面"]
    end

    subgraph CORE["分系统一：控制面核心服务 (agateon-core · Python 3.11+)"]
        subgraph SURFACES["接入层与启动组合根"]
            CLI["cli (一等命令行 + 组合根)"]
            API["api (FastAPI REST + SSE + 静态托管)"]
            MCP["mcp (极薄 Agent 工具壳)"]
        end

        CTRL["control (确定性控制面：Contract / Flow / Gate / Assurance / Skills / Memory / Meta-Protocols)"]

        subgraph KERNEL["领域内核与端口契约 (零 I/O)"]
            DOM["domain (9 个一等核心概念纯值对象)"]
            PLG["plugins (5 类端口 Protocol + ExtensionRegistry)"]
        end

        subgraph INFRA["基础设施能力实现 (互不导入，无业务决策)"]
            ISO["isolation (OS 沙箱 / 5 项探针 / Worktree 与 CoW 及 RO 隔离器)"]
            ADP["adapters (OpenCode / DSH / Claude / Codex 适配器 + CmdStream + 可选 BrainProvider)"]
            STG["storage (SQLite WAL / 原子 Grant SQL / 双收件箱 / SHA-256 哈希链)"]
        end
    end

    subgraph EXT["外部宿主机与生态"]
        OS["OS 沙箱与文件系统"]
        HRN["底层 AI Harness CLI"]
        DB[("SQLite WAL 本地库")]
    end

    UI -->|"HTTP REST / SSE"| API
    CLI -->|"调用公开服务接口"| CTRL
    API -->|"调用公开服务接口"| CTRL
    MCP -->|"调用公开服务接口"| CTRL

    CLI -.->|"启动装配注册"| PLG
    API -.->|"启动装配注册"| PLG

    CTRL -->|"依赖纯模型与抽象端口"| DOM
    CTRL -->|"通过端口调度能力"| PLG
    PLG --> DOM

    ISO -->|"实现隔离端口"| PLG
    ADP -->|"实现适配端口"| PLG
    STG -->|"实现存储端口"| PLG

    ISO --> OS
    ADP --> HRN
    STG --> DB
```

### 1.2 各模块职责与硬红线

| 所属分系统 | 模块（路径） | 核心职责 | 严禁越界（红线） |
| --- | --- | --- | --- |
| `agateon-core` | `domain` (`src/agateon/domain/`) | 9 个一等核心概念、条款来源枚举、四态裁决与 `Evidence` 四字段 | 零 I/O、零 SQLite、零 subprocess |
| `agateon-core` | `plugins` (`src/agateon/plugins/`) | 5 类端口 Protocol 与支持 `entry_points` 的轻量 `ExtensionRegistry` | 不引入重型动态 IoC 容器或热重载虚拟机 |
| `agateon-core` | `control` (`src/agateon/control/`) | `OutcomeContract` 版本化、`Profile` 6 要素任务流与动态重排、4 类变更边界、`Pre-Action Gate`、`Skill` 生命周期与装配、分级验证编排、三层 AUDN 记忆、内置私有元协议（`meta_protocols`：`intent-align-v1` / `isolated-review-v1` / `skill-triage-v1`） | **严禁直接 import 具体基础设施实现**（只依赖 `domain` 与 `plugins` 端口）；私有元协议严禁与领域 `Skill` 混放 |
| `agateon-core` | `isolation` (`src/agateon/isolation/`) | OS 沙箱封装、正反向 5 项运行时越权探针、`GitWorktreeIsolator`（`.git` 保护）、`StagedWorkspaceIsolator`（CoW 与回写冲突检测）、`ReadOnlyOutputIsolator`（超大只读目录 + `Plan Manifest` 校验落盘） | 严禁导入 `adapters` / `storage`；绝不把目录分离伪装成安全隔离 |
| `agateon-core` | `adapters` (`src/agateon/adapters/`) | Harness 能力自探测、分层档位路由（`fast`/`standard`/`deep`）、CLI 调用与 JSON Schema 解析、CmdStream 存活与逻辑空转检测、可选 `BrainProvider` 逃生口（默认 100% `HarnessBrainProvider`） | 严禁导入 `isolation` / `storage`；`script_harness.py` 仅作控制面自动化测试桩，不可替代真实验收 |
| `agateon-core` | `storage` (`src/agateon/storage/`) | SQLite WAL 初始化与幂等迁移、原子 `ActionGrant` 扣减 SQL、双收件箱持久化、SHA-256 哈希链账本与离线验真 | 不承载业务状态机决策；严禁向用户项目目录写状态文件 |
| `agateon-core` | `cli` / `api` / `mcp` (`src/agateon/{cli,api,mcp}/`) | 启动期组合根装配 + 薄交付接口（CLI `--json`、FastAPI REST/SSE + `Idempotency-Key`、极薄 MCP） | 不含业务状态机；零后端拼装 HTML |
| `agateon-web` | `web` (`web/`) | 桌面 + 手机端响应式 Vue 3 PWA 工作台 | 不做拖拽瀑布看板、不做重型代码 Diff IDE |

---

## 2. 系统需求规格与状态机

### 2.1 功能需求规格（FR-01 至 FR-12）

| 需求编号 | 对应蓝图章节 | 核心规格要求 |
| --- | --- | --- |
| **FR-01 开放域意图消化与契约固化** | §1.4, §4.1 | 接收自然语言目标，结合本地记忆与工作区知识固化版本化 `OutcomeContract`，逐条标注 `user_explicit` / `model_derived` / `unconfirmed_assumption`；低/中风险明确意图默认自主开跑，高风险或高返工代价假设启动前聚焦确认；缺工具或无可验证手段时如实报错，绝不伪造完成。 |
| **FR-02 Harness-First 与原生能力驱动** | §1.2, §2.1–2.2 | 零额外裸 LLM API Key 即可运行；启动探测 Harness 原生能力（worktree、sandbox、JSON schema、skills 加载），优先驱动原生能力；采用粗粒度调用、`fast/standard/deep` 分层档位路由与 Schema 校验自愈；保留极薄可选 `BrainProvider` 逃生口。 |
| **FR-03 `Profile` 任务流编排与动态重排** | §3.1–3.2, §4.1 | 由 6 要素 `Profile` 蓝图自动展开初始 `PlanRevision v1`（跨项目/无冲突并行，同资源写冲突串行）；上游新发现可在重排预算内生成 `PlanRevision v2...` 动态改写下游输入与未开始步骤；已完成 `WorkUnit` 不可变。 |
| **FR-04 未知领域创造模式与 `Skill` 供应链** | §3.1, §3.3 | 缺失领域能力时自动调研前沿实践与社区 `SKILL.md`/`agency-agents`；强制记录来源、锁定版本与 SHA-256、声明权限与四态生命周期（`candidate→experimental→verified→revoked`）；静态扫描仅作风险降低措施，执行期靠最小权限沙箱兜底；按次无污染注入（Claude `--add-dir`、Codex/OpenCode 隔离区 `.agents/skills/`），回写前 100% 剥离。 |
| **FR-05 三形态工作区隔离与受控回写** | §5.1–5.2 | Git 仓走 `GitWorktreeIsolator`（沙箱内主仓 `.git` 只读/禁写）；中小型非 Git 目录走 `StagedWorkspaceIsolator`（CoW 暂存副本 + 回写前基准哈希并发冲突检测 + 支持回滚）；超大型不可拷贝目录走 `ReadOnlyOutputIsolator`（原目录只读 + 独立输出沙箱 + `Plan Manifest` 校验落盘）。 |
| **FR-06 OS 沙箱运行时探针与降级红线** | §5.1–5.2 | 启动期执行正向对照 + 5 项反向越权实测（写原目录拒、敏感 `$HOME` 隐藏、默认断网、孙进程继承、SIGKILL 零残留），判定 `PASS / DEGRADED / FAIL / BLOCKED`；无 OS 沙箱时严禁假称已隔离，高风险任务与含脚本第三方 Skill 硬性阻断。 |
| **FR-07 `Pre-Action Gate` 与不可伪造原子授权** | §5.2, §6.1 | 区分预授权有界操作（零打扰放行）、超预期操作与未授权高风险外部写操作；控制面签发 HMAC-SHA256 不可伪造 `ActionGrant`（scope/有效期/预算/一键撤销），SQLite 原子扣减预算，对**经控制面注册/托管的外部动作通道**在模型之外物理拦截转 `Human Inbox`（M1 不承诺拦截联网自由 Shell 进程的任意外联，详见 §3.2）。 |
| **FR-08 四类变更边界与注意力保护** | §6.1–6.2 | 上下文更新与预算内计划调整全自主生效；目标扩张**严禁静默执行也不弹窗打断**，自动归档为 `Follow-up Proposal` 附于交付凭证；权限/风险扩张强制转 `Human Inbox`；支持 CmdStream 实时轨迹与存活/空转灯、`followup`、`steer_now` 与 Kill Switch。 |
| **FR-09 效果导向分级验证与终态验收** | §4.2 | 单 Harness 完整可用，异源复核为可选增强；`Tier 1` 确定性校验输出 4 字段 `Evidence`（`executed / scope_covered / claims_proven / uncovered_gaps`）；`Tier 2` 单 Harness 隔离上下文复核聚焦 `uncovered_gaps` + 高风险条款与关键证据抽查；`Tier 3` 代码层强制校验 `reviewer_harness_id != worker_harness_id`（或不同模型家族）；复核遵循 P0/P1 清零即放行、P2/P3 记凭证不循环的停止规则；全绿前强制回归 `OutcomeContract` 做 Goal 级终态验收。 |
| **FR-10 厂商中立三层本地记忆** | §3.4 | 本地 SQLite 存储用户偏好/情景、项目工作区知识、已验证能力索引三层记忆，写时执行 AUDN 冲突消解，跨 Harness 共享且用户完全透明可查、可编辑、可删除。 |
| **FR-11 不可篡改审计账本、轻量度量与双收件箱** | §6.3 | SQLite WAL 持久化 SHA-256 哈希链事件账本（`prev_hash`/`event_hash`），在 `Attempt` 与 `CmdStream` 中顺手采集可选 `usage`（token/耗时，宿主未暴露时如实标 `unavailable`）与 `revision_count` 写入 `Verifiable Receipt`；同库持久化 `Human Inbox` 与 `Agent/Runner Inbox`；`Runner` 协议本地优先、为未来跨机接入留口。 |
| **FR-12 API-First 多端接口与响应式工作台** | §7 | 完备 `/api/v1/*` + OpenAPI 3.1 + SSE（全写操作支持 `Idempotency-Key` 与结构化错误码）；一等 CLI（`--json`）；极薄 MCP（5 工具）；低噪 Webhook；桌面 + 手机 PWA 四视图工作台（行动流 / 多项目泳道时间轴 / 能力与记忆库 / 环境配置）。 |

### 2.2 非功能性规格（NFR-01 至 NFR-05）
- **NFR-01 零侵入目录与最小权限**：配置 `~/.config/agateon/config.toml`（`0600`）、状态 `~/.local/share/agateon/agateon.db`、沙箱缓存 `~/.cache/agateon/sandboxes/`（均支持 `AGATEON_HOME` 重定向），绝不污染用户项目目录。
- **NFR-02 网络与鉴权边界**：默认监听 `127.0.0.1`；启用 `--host 0.0.0.0` 时强制开启 Bearer Token / `HttpOnly` Session 鉴权；跨网段外网访问交由 Tailscale / Cloudflare Tunnel / Nginx 反代。
- **NFR-03 崩溃恢复、Intent-Before-Dispatch 与数据安全**：每次拉起外部 Harness 子进程前，必须在 SQLite WAL 单事务先落盘 `Attempt(status=PENDING)` 意图记录；异常重启后将未闭环 `Attempt` 确定性收敛为 `UNKNOWN` 交由核验/人工裁决（严禁盲目重派触发重复副作用），并清理孤儿进程与未完成沙箱；升级时执行幂等 Schema 迁移并自动备份 `agateon.db.bak.<ts>`。
- **NFR-04 控制面低延迟**：确定性逻辑（状态流转、依赖调度、路径锁、Tier 1 校验、CmdStream、哈希链写入）100% 本地毫秒级完成，仅高价值推理节点调用 Harness。
- **NFR-05 审计诚实边界**：哈希链防意外损坏与防执行 Agent 静默篡改，不等价于防本机 root 的硬件 TEE。

### 2.3 Goal 生命周期状态机

```mermaid
stateDiagram-v2
    [*] --> ALIGNING : 提交自然语言意图
    ALIGNING --> WAITING_HUMAN : 存在高风险 unconfirmed_assumption
    ALIGNING --> RUNNING : 明确意图，固化 OutcomeContract v1
    WAITING_HUMAN --> RUNNING : 人类确认/批准 (升版 Contract 或签发 Grant)
    WAITING_HUMAN --> CANCELLED : 人类取消或急停
    RUNNING --> WAITING_HUMAN : Pre-Action Gate 拦截 / 并发回写冲突 / 超预算熔断
    RUNNING --> VERIFYING : 全部 WorkUnit 执行完成
    VERIFYING --> RUNNING : 存在 uncovered_gaps 且在重排预算内 (生成新 PlanRevision)
    VERIFYING --> WAITING_HUMAN : 终验缺口且超预算 / 客观无法达成 (NEEDS_HUMAN_DECISION)
    VERIFYING --> COMPLETED : Goal 终验 PASS + 受控回写 + 导出 Verifiable Receipt
    RUNNING --> CANCELLED : Kill Switch 急停并安全丢弃隔离区
    COMPLETED --> [*]
    CANCELLED --> [*]
```

### 2.4 端到端核心执行与门禁时序图

```mermaid
sequenceDiagram
    actor User as 人类用户 / 上层 Agent
    participant Ctrl as control (控制面编排)
    participant Iso as isolation (沙箱与隔离器)
    participant Adp as adapters (底层 Harness)
    participant Gate as Pre-Action Gate
    participant Stg as storage (SQLite WAL + 哈希链)

    User->>Ctrl: 提交自然语言 Goal
    Ctrl->>Stg: 读取本地记忆 + 固化 OutcomeContract v1 (标注三类条款来源)
    alt 存在高风险 unconfirmed_assumption
        Ctrl-->>User: Human Inbox (1 个带推荐项的聚焦确认)
        User->>Ctrl: 确认条款 (生成授权版 Contract)
    end
    Ctrl->>Iso: 准备隔离工作区 (Worktree / CoW 暂存 / RO 输出沙箱) + 核验 OS 沙箱探针
    Ctrl->>Adp: 按次无污染装配 Skill + 在沙箱内驱动 Harness 执行
    Adp-->>Ctrl: 实时输出 CmdStream 事件 (轨迹 + 存活/防空转检测)
    opt 触发控制面托管的外部不可逆写动作
        Adp->>Gate: 提交结构化 ActionProposal
        Gate->>Stg: 写入 Human Inbox 并物理拦截
        Gate-->>User: 推送极简审批卡片
        User->>Gate: 批准 (签发不可伪造 HMAC ActionGrant)
        Gate->>Stg: 原子扣减预算并写入哈希链
    end
    Ctrl->>Iso: 运行 Tier 1 确定性校验 (生成 4 字段 Evidence 与 uncovered_gaps)
    opt 存在 uncovered_gaps 或高风险条款抽查
        Ctrl->>Adp: 启动全新只读上下文执行 Tier 2 隔离复核 (高风险多模型可选 Tier 3)
    end
    Ctrl->>Iso: 剥离临时 Skill + 原目录并发冲突检测 + 沙箱外受控回写
    Ctrl->>Stg: 写入 Goal 终态裁决、Follow-up Proposals 并导出 Verifiable Receipt
    Ctrl-->>User: 交付精炼可读 Verifiable Receipt
```

---

## 3. 安全隔离架构与 M1 诚实边界

### 3.1 OS 沙箱正反向运行时探针判定流

```mermaid
flowchart LR
    START["Runner 启动 / 环境变更"] --> POS["正向对照测试<br/>(沙箱内写隔离目录成功 + 宿主机探针可读 + 脚本有效)"]
    POS -->|"任一失败"| FAIL["FAIL (探针环境异常，禁止假判通过)"]
    POS -->|"全部通过"| ESC["5 项反向越权实测<br/>1. 写原工作区被内核拒绝<br/>2. $HOME 敏感目录不可见<br/>3. 断网模式外联阻断 (独立校验器/无网脚本)<br/>4. 孙进程继承全部约束<br/>5. SIGKILL 强杀零残留"]
    ESC -->|"5/5 真实拦截 (无网执行器)"| PASS["PASS (全维度强沙箱就绪)"]
    ESC -->|"部分维度缺失 (如 M1 OpenCode 联网态 net_isolated=false)"| DEG["DEGRADED (如实标注 fs_isolated / net_isolated)"]
    ESC -->|"越权被突破"| FAIL
    DEG -->|"高风险任务 / 含脚本第三方 Skill"| BLK["BLOCKED (硬性禁止自动执行)"]
```

### 3.2 M1（Prototype 1）实际保证 vs. 明确不能保证（绝不把未实现能力写成已具备）

| 安全维度 | M1 实际能够保证（实测验证） | M1 明确不能保证（已知安全缺口） | 后续补齐方向（非 M1 承诺） |
| --- | --- | --- | --- |
| **本地文件与主仓保护** | OS 沙箱硬拦截对原工作区、共享 `.git` 元数据与无关本地目录的写操作；非 Git 回写前检测并发冲突；所有控制面路径操作强制 `realpath` 路径锁 | 宿主机无 OS 沙箱时仅能降级为 `DEGRADED`/`BLOCKED`，不提供内核级防绕过 | M4 补齐 macOS Seatbelt 与容器兜底 |
| **宿主机敏感凭证** | 彻底隐藏 `~/.ssh`、`~/.aws`、`~/.gnupg`、`~/.config/agateon` 等无关敏感目录 | **同进程自身认证文件可见**：OpenCode 进程仍能读取挂载给其自身的模型认证文件 | M2+ 高敏场景引入沙箱外本地 Auth Proxy |
| **外部副作用与出站网络** | ① 无网确定性校验器与独立脚本执行器运行在 `--unshare-net` 完全断网空间；② 经控制面注册/托管的外部工具通道（M1 以本地 Mock 外部服务实测）100% 受 `Pre-Action Gate` 物理拦截 | **OpenCode 联网模式下的 Shell 任意外联缺口**：M1 尚未实现仅放行 LLM API 域名的沙箱外 Egress Proxy；当 OpenCode 需联网调用模型且具备自由 Shell 时，Worker 理论上可通过 `curl`/脚本绕过 `Pre-Action Gate` 访问外部网络。M1 探针报告**如实标注 `net_isolated: false`**，仅用于低/中风险本地任务验证 | M2+ 引入沙箱外轻量 LLM 域名白名单 Egress Proxy，使 OpenCode 也能运行在断网命名空间内 |

---

## 4. 数据模型与九个核心概念精确映射

严格遵守 `docs/v1/PRODUCT-BASELINE.md` 的 **9 个一等核心概念**，不新增多余业务概念；工程支撑表高度克制，将双收件箱（`Human Inbox` + `Agent/Runner Inbox`）统一收拢在单张 `inbox_items` 表中。

### 4.1 实体关系图（9 核心概念 + 工程支撑表）

```mermaid
erDiagram
    GOAL ||--|{ OUTCOME_CONTRACT : "versioned by"
    GOAL ||--|{ PLAN_REVISION : "evolves"
    GOAL ||--o{ ARTIFACT : "delivers"
    GOAL ||--o{ ACTION_GRANT : "authorizes"
    GOAL ||--o{ INBOX_ITEM : "escalates / signals"
    GOAL ||--o{ EVENT : "audits (SHA-256 chain)"
    PLAN_REVISION ||--|{ WORK_UNIT : "schedules"
    PROFILE ||--o{ WORK_UNIT : "snapshots into"
    SKILL }o--o{ WORK_UNIT : "ephemerally injected"
    WORK_UNIT ||--o{ ATTEMPT : "executes"
    ATTEMPT ||--o{ ARTIFACT : "produces"
    WORK_UNIT ||--o{ ASSURANCE_RECORD : "verified by"
    GOAL ||--o{ ASSURANCE_RECORD : "final verified by"
    MEMORY_ENTRY {
        string entry_id PK
        string layer
        string scope_key
        string content
    }
```

### 4.2 九个一等核心概念与工程支撑对象归属表

| 分类 | 名称 | 归属与生命周期 | SQLite 表（`storage/`） |
| --- | --- | --- | --- |
| **核心概念 1** | **`Goal`** | 顶层聚合根；含版本化 `OutcomeContract`（仅人类显式介入可升版）、`AutonomyPolicy` 与归档的 `follow_up_proposals_json` | `goals`、`outcome_contracts` |
| **核心概念 2** | **`Profile`** | 控制面 6 要素任务流与治理蓝图；验收通过后晋升沉淀 | `profiles` |
| **核心概念 3** | **`Skill`** | 给底层 Harness 用的 AAIF `SKILL.md` 执行装备；含来源、锁定版本/SHA-256、声明权限与四态生命周期（`candidate→experimental→verified→revoked`） | `skills` |
| **核心概念 4** | **`PlanRevision`** | 挂在 `Goal` 下的活任务流 DAG 版本（`v1, v2...`）；已完成节点不可变 | `plan_revisions` |
| **核心概念 5** | **`WorkUnit`** | 有界执行单元，绑定局部目标、上游 `Artifact` 输入与权限范围 | `work_units` |
| **核心概念 6** | **`Attempt`** | 某 `WorkUnit` 在特定 `Runner + Harness + Sandbox` 上的一次执行尝试（派发前先落 WAL `PENDING` 意图，终态后不可变，崩溃未闭环时收敛为 `UNKNOWN` 转 `InboxItem` 裁决） | `attempts` |
| **核心概念 7** | **`Artifact`** | 开放域通用交付物（代码补丁、报告、PPT、视频、3D 模型、`Plan Manifest`、外部回执、交付凭证等）；实体存隔离区/输出目录，元数据与 SHA-256 入库 | `artifacts` |
| **核心概念 8** | **`AssuranceRecord`** | 分 `work_unit` 与 `goal` 级的四态裁决记录，内含 4 字段 `Evidence` 列表与 `uncovered_gaps` | `assurance_records` |
| **核心概念 9** | **`MemoryEntry`** | 厂商中立三层本地可控记忆，写时执行 AUDN 冲突消解 | `memory_entries` |
| **工程支撑** | **`Runner`** | 运行期执行节点注册表；M1–M3 为单机内存/配置对象（`local`），由 `attempts.runner_id` 引用；M4+ 跨机时再落表 | 内存/配置（暂不建表） |
| **工程支撑** | **`ActionGrant`** | `Pre-Action Gate` 不可伪造 HMAC 授权记录与原子预算扣减表 | `action_grants` |
| **工程支撑** | **`InboxItem`** | 统一双收件箱（`inbox_type: "human" \| "agent"`；`kind: "assumption" \| "action_proposal" \| "writeback_conflict" \| "escalation" \| "runner_signal"`） | `inbox_items` |
| **工程支撑** | **`Event`** | 追加式 SHA-256 哈希链审计账本（`prev_hash` / `event_hash`） | `events` |

---

## 5. 内外部接口控制规范（ICD）

### 5.1 外部接口面

| 接口面 | 协议与形态 | 核心端点 / 命令 | 落地里程碑 |
| --- | --- | --- | --- |
| **CLI** | `agateon <cmd> [--json]` | `probe`、`goal submit/status/steer/cancel`、`inbox list/approve/reject`、`receipt show/verify`、`serve` / `daemon` | M1（核心子集）→ M3（全集） |
| **HTTP REST + SSE** | FastAPI `/api/v1/*` + OpenAPI 3.1 + `Idempotency-Key` + 结构化错误码 | `/goals`、`/goals/{id}/steer`、`/inbox`、`/inbox/{id}/decide`、`/events/stream`（SSE）、`/memory`、`/profiles`、`/skills`、`/system/probes` | M3 |
| **MCP / Webhook** | 极薄 MCP（5 工具）+ HMAC 签名低噪 Webhook | `submit_goal`、`get_goal_status`、`steer_goal`、`list_inbox`、`get_receipt`；仅推 `human_inbox_created` / `goal_completed` / `goal_blocked` | M3 |
| **Harness CLI** | 子进程 + JSON 流 + 退出码 | OpenCode（`opencode run --format json` + `.agents/skills/`）；后续 DSH / Claude Code / Codex | M1（OpenCode）→ M2（DSH）→ M4 |

### 5.2 内部端口 Protocol（`src/agateon/plugins/`）与 4 个关键 JSON 契约

通过 `ExtensionRegistry` 与标准 `entry_points`（`agateon.adapters`、`agateon.sandboxes`、`agateon.isolators`、`agateon.verifiers`）管理 5 类无 I/O 端口协议：

```python
class SandboxBackend(Protocol):
    name: str
    def probe(self, probe_dir: Path) -> SandboxProbeReport: ...
    def wrap_command(self, cmd: list[str], policy: SandboxPolicy) -> list[str]: ...

class WorkspaceIsolator(Protocol):
    kind: str  # "git_worktree" | "staged_cow" | "ro_input_output"
    def prepare(self, source_dir: Path, run_id: str) -> IsolatedWorkspace: ...
    def diff_summary(self, ws: IsolatedWorkspace) -> WorkspaceDiff: ...
    def write_back(self, ws: IsolatedWorkspace, strip_paths: list[str]) -> WriteBackResult: ...
    def cleanup(self, ws: IsolatedWorkspace) -> None: ...

class HarnessAdapter(Protocol):
    harness_id: str
    def probe_capabilities(self) -> HarnessCapabilities: ...
    def prepare_skills(self, skills: list[SkillPackage], ws: IsolatedWorkspace) -> list[str]: ...
    def build_command(self, request: AttemptRequest) -> list[str]: ...
    def parse_stream_line(self, line: str) -> CmdStreamEvent | None: ...

class Verifier(Protocol):
    verifier_id: str
    def run(self, ws: IsolatedWorkspace, contract: OutcomeContract) -> Evidence: ...

class StoragePort(Protocol):
    def append_event(self, goal_id: str, event_type: str, payload: dict[str, object]) -> str: ...
    def verify_ledger_chain(self) -> bool: ...
    def consume_grant_budget_atomic(self, grant_id: str, token_hmac: str, amount: int, now_iso: str) -> bool: ...
```

- **`OutcomeContract.clauses[]`**：`{"id", "text", "provenance": "user_explicit|model_derived|unconfirmed_assumption", "risk": "low|medium|high", "verifiable_by": [...]}`
- **`SandboxProbeReport`**：`{"backend", "status": "PASS|DEGRADED|FAIL|BLOCKED", "fs_isolated": bool, "net_isolated": bool, "positive_controls": {...}, "escape_tests": {...}, "probed_at"}`
- **`Evidence`**：`{"verifier_id", "executed": bool, "exit_code", "duration_ms", "scope_covered": [...], "claims_proven": [...], "uncovered_gaps": [...]}`
- **`VerifiableReceipt`**：`{"receipt_version": 1, "goal_id", "contract_version", "contract_hash", "verdict", "clause_results", "unconfirmed_assumptions", "diff_summary", "artifact_ids", "follow_up_proposals", "usage", "revision_count", "ledger_head_hash", "event_count"}`

---

## 6. 用户界面信息架构与部署运维设计

### 6.1 桌面 + 手机 PWA 工作台（M3 落地）
- **技术栈与托管**：**Vue 3 + Vite + TypeScript**；构建后静态资源内嵌进 Python wheel 由 FastAPI 单进程直接托管。
- **核心布局**：顶部常驻统一意图框（Omnibar，文字/语音 + 可选日常标签 Chips）；桌面端左侧 4 导航，手机 PWA 底部 4-Tab：
  1. **行动流（Focus Stream）**：`🔴 等你决定（Human Inbox）` → `🟢 自主运转中（实时轨迹 + 存活健康灯 + 一键 followup/steer_now/急停）` → `✅ 已验证交付（精炼可读 Verifiable Receipt + Follow-up Proposals）`；
  2. **多项目任务流（Project Flows）**：按工作区聚合的**水平泳道时间轴**（阶段进度条、串并行依赖、`PlanRevision` 版本徽标与回写状态），替代低效拖拽看板；
  3. **能力与记忆库（Profiles, Skills & Memory）**：三标签透明查看、编辑与删改本地记忆、`Profile` 蓝图及带来源/哈希/权限/生命周期状态的 `Skill` 库；
  4. **环境与配置（Settings）**：Harness 能力探测矩阵、OS 沙箱 5 项探针实测报告、无沙箱降级策略、分级验证策略、Role/Tier 路由、鉴权 Token 与低噪 Webhook/推送配置。
- **四类标准化 `Human Inbox` 卡片**：高风险 `unconfirmed_assumption` 确认、`Pre-Action Gate` 外部写动作审批、非 Git 并发回写冲突、预算耗尽/熔断裁决——统一呈现“1 句话事实 + 影响面/证据 + 2–3 个清晰动作按钮”。

### 6.2 单机部署与运维设计
- **安装与启停**：`uv tool install agateon` / `pipx install agateon`；`agateon serve`（前台）与 `agateon daemon start|stop|status`（Linux/WSL2 提供 `systemd --user` 模板，macOS 提供 `launchd` plist 模板）。
- **目录与升级**：遵守 NFR-01 与 NFR-03（标准目录、`0600` 权限、幂等迁移与自动备份）；网络与鉴权遵守 NFR-02。

---

## 7. 双向需求追溯矩阵与工程验证计划

下表确保 **`PRODUCT-BASELINE.md` 的每一项产品需求都有明确模块、数据与验证落点（零遗漏）**，同时 **本方案中每个模块与每张表都能反溯到产品需求（零多余设计）**：

| 需求编号 | 蓝图来源 | 负责模块 | 端口 / 持久化落点 | 里程碑 | 工程验收方式 |
| --- | --- | --- | --- | --- | --- |
| **FR-01** | 蓝图 §1.4, §4.1 | `domain`, `control` | `goals`, `outcome_contracts` | M1 | 三类条款来源单测 + 缺工具不伪造完成测试 |
| **FR-02** | 蓝图 §1.2, §2 | `plugins`, `adapters` | `HarnessAdapter` + `BrainProvider` | M1→M4 | OpenCode 真实能力探测与 `--format json` 实测（M1）；DSH 与档位/策略旋钮行为级测试（M2）；Claude/Codex（M4） |
| **FR-03** | 蓝图 §3.1–3.2, §4.1 | `control` | `profiles`, `plan_revisions`, `work_units` | M1→M2 | 线性流与动态重排单测（M1）；6 要素 Profile DAG 调度（M2） |
| **FR-04** | 蓝图 §3.1, §3.3 | `control`, `adapters` | `skills` + `prepare_skills()` | M1→M2 | 无污染 `.agents/skills/` 注入与回写剥离实测（M1）；创造模式与四态晋升（M2） |
| **FR-05** | 蓝图 §5.1–5.2 | `isolation` | `WorkspaceIsolator` (`git_worktree`/`staged_cow`/`ro_input_output`) | M1→M2 | `.git` 禁写 + 非 Git 并发冲突检测实测（M1）；超大目录 `Plan Manifest` 落盘（M2） |
| **FR-06** | 蓝图 §5.1–5.2 | `isolation` | `SandboxBackend.probe()` | M1→M4 | 正向对照 + 5 项真实越权子进程内核拦截测试（M1 Linux/WSL2；M4 macOS） |
| **FR-07** | 蓝图 §5.2, §6.1 | `control`, `storage` | `action_grants`, `inbox_items` | M1 | 本地 Mock 外部通道实测：HMAC 防伪、并发原子扣减、撤销即拒 |
| **FR-08** | 蓝图 §6.1–6.2 | `control`, `adapters` | `CmdStream` + `inbox_items` + `Follow-up Proposal` | M1→M2 | 目标扩张不打断测试 + CmdStream 卡死/空转识别 + `followup`/`steer_now`/急停 |
| **FR-09** | 蓝图 §4.2 | `control`, `plugins` | `Verifier` + `assurance_records` | M1→M2 | 漏 `user_explicit` 条款绝不误判 `PASS` + Tier 2 缺口复核（M1）；可选 Tier 3（M2） |
| **FR-10** | 蓝图 §3.4 | `control`, `storage` | `memory_entries` | M2 | 三层记忆写时 AUDN 冲突消解与跨 Harness 注入测试 |
| **FR-11** | 蓝图 §6.3 | `storage` | `events`, `artifacts`, `inbox_items`, `Runner` | M1→M2 | SHA-256 哈希链防篡改离线验真 + `VerifiableReceipt` 导出（M2 含可选 `usage`/`revision_count` 摘要） |
| **FR-12** | 蓝图 §7 | `cli`, `api`, `mcp`, `web` | REST `/api/v1/*`, SSE, CLI `--json`, MCP, PWA | M1→M3 | CLI 子集（M1）；API/SSE/MCP/Vue3 PWA 端到端实测（M3） |

### Prototype 1（M1）核心待实测验证清单
1. Linux/WSL2 下 `bwrap` vs `unshare` 跑 5 项正反向越权探针的真实内核行为与耗时；
2. 真实 **OpenCode** 屏蔽 `$HOME` 后最小必需挂载路径、冷启动耗时与 `--format json` 稳定性；
3. 免费模型在 Tier 2 隔离上下文复核下的 JSON 遵循率与漏条款检出率；
4. 非 Git CoW 暂存副本性能与并发回写冲突实操体验。
