# Agateon v1.0.0 系统需求规格与总体技术方案

> **文档编号**：`AGATEON-V1-SPEC`  
> **上游产品基线**：`docs/v1/PRODUCT-BASELINE.md`（固定 9 个一等核心概念，不扩张概念、不引入重型外部中间件）  
> **适用读者**：项目负责人及所有协同研发节点（人类开发者、Gemini、OpenCode、DSH、Claude Code、Codex）  
> **维护纪律**：本文件是 `v1.0.0` 的单一权威系统技术规范。每次修订均须通盘评估跨章节联动并整体改顺，严禁叠加补丁段落或保留历史修订痕迹。

---

## 1. 系统边界与层次划分（系统 → 分系统 → 软件配置项/模块）

按照标准系统工程层次，将 **Agateon 系统** 清晰划分为 **2 个部署级分系统** 与 **10 个软件配置项（模块）**，边界分明、各司其职：

- **分系统一：控制面核心服务（`agateon-core`，Python 3.11+ 单进程运行时）**  
  承载领域模型、端口契约、确定性控制面编排、执行期隔离运行时、Harness 适配层、SQLite WAL 持久化与审计账本，以及 CLI / HTTP REST + SSE / MCP 接入面。
- **分系统二：多端 Web 工作台（`agateon-web`，Vue 3 + TypeScript 响应式 PWA）**  
  纯 API 驱动的桌面与手机端交互界面；构建后的静态产物内嵌至 Python 发布包，由 `agateon-core` 单进程直接托管，零独立前端运维成本。
- **外部被控生态（不属于 Agateon 内部代码）**  
  用户宿主机已安装的底层 AI Harness（OpenCode / DSH / Claude Code / Codex）、操作系统沙箱设施（Linux `bwrap`/`unshare`、macOS Seatbelt）及社区 `SKILL.md` 资产。

### 1.1 系统总体架构与模块依赖图

下面严格区分 **静态代码导入依赖（实线箭头）** 与 **启动期组合根装配（虚线箭头）**：`control` 仅面向 `domain` 与 `plugins` 的抽象端口编程，基础设施实现（`isolation`、`adapters`、`storage`）仅实现端口且彼此零耦合，天然杜绝循环依赖。

```mermaid
flowchart TB
    subgraph WEB["分系统二：多端 Web 工作台 (agateon-web · Vue 3 PWA)"]
        UI["Web / 手机 PWA 界面"]
    end

    subgraph CORE["分系统一：控制面核心服务 (agateon-core · Python 3.11+)"]
        subgraph SURFACES["接入层与启动组合根"]
            CLI["cli (一等命令行 + 组合根)"]
            API["api (FastAPI REST + SSE + 静态托管)"]
            MCP["mcp (极薄 Agent 工具壳)"]
        end

        CTRL["control (确定性控制面编排：Contract / Flow / Gate / Assurance / Skills / Memory)"]

        subgraph KERNEL["领域内核与端口契约 (零 I/O)"]
            DOM["domain (9 个一等核心概念纯值对象)"]
            PLG["plugins (5 类端口 Protocol + ExtensionRegistry)"]
        end

        subgraph INFRA["基础设施能力实现 (互不导入，无业务决策)"]
            ISO["isolation (OS 沙箱 / 5 项探针 / Worktree 与 CoW 隔离器)"]
            ADP["adapters (OpenCode / DSH / Claude / Codex 适配器 + CmdStream)"]
            STG["storage (SQLite WAL / 原子 Grant SQL / SHA-256 哈希链)"]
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
| `agateon-core` | `domain` (`src/agateon/domain/`) | 定义 9 个一等核心概念、条款来源枚举、四态裁决与 `Evidence` 四字段 | 零 I/O、零 SQLite、零 subprocess |
| `agateon-core` | `plugins` (`src/agateon/plugins/`) | 定义 5 类端口 Protocol 及支持 `entry_points` 发现的轻量 `ExtensionRegistry` | 不引入重型动态 IoC 容器或热重载虚拟机 |
| `agateon-core` | `control` (`src/agateon/control/`) | `OutcomeContract` 版本化、`Profile` 任务流调度、4 类变更边界、`Pre-Action Gate`、`Skill` 生命周期与装配、分级验证编排、三层 AUDN 记忆 | **严禁直接 import 具体基础设施实现**（只依赖 `domain` 与 `plugins` 端口） |
| `agateon-core` | `isolation` (`src/agateon/isolation/`) | OS 沙箱封装、正反向 5 项运行时越权探针、`GitWorktreeIsolator`（`.git` 保护）、`StagedWorkspaceIsolator`（CoW 与冲突检测）、`RO-Input+Output` | 严禁导入 `adapters` / `storage`；绝不把目录分离伪装成安全隔离 |
| `agateon-core` | `adapters` (`src/agateon/adapters/`) | Harness 能力自探测、CLI 参数编排与流解析、CmdStream 存活与逻辑空转检测 | 严禁导入 `isolation` / `storage`；`script_harness.py` 仅作自动化测试桩，不可替代真实验收 |
| `agateon-core` | `storage` (`src/agateon/storage/`) | SQLite WAL 初始化与幂等迁移、原子 `ActionGrant` 扣减 SQL、SHA-256 哈希链写入与离线验真 | 不承载业务状态机决策；严禁向用户项目目录写状态文件 |
| `agateon-core` | `cli` / `api` / `mcp` (`src/agateon/{cli,api,mcp}/`) | 启动期组合根装配 + 薄交付接口（CLI `--json`、FastAPI REST/SSE、极薄 MCP） | 不含业务状态机；零后端拼装 HTML |
| `agateon-web` | `web` (`web/`) | 桌面 + 手机端响应式 Vue 3 PWA 工作台 | 不做拖拽瀑布看板、不做重型代码 Diff IDE |

---

## 2. 系统需求规格与端到端使用剧本

### 2.1 功能需求总览

| 能力域 | 核心需求规格 |
| --- | --- |
| **意图消化与契约固化** | 接收用户自然语言目标，结合本地记忆与工作区知识整理为不可变 `OutcomeContract`；逐条标注 `user_explicit` / `model_derived` / `unconfirmed_assumption`；低/中风险明确意图默认自主开跑，仅高风险或高返工代价假设在启动前聚焦确认。 |
| **任务流与开放域自举** | 由 `Profile`（6 要素控制面蓝图）自动展开任务流 DAG 并按资源冲突自动并行/串行调度；遇到未知领域时调研前沿实践与社区 `SKILL.md` / `agency-agents`，经标准化整改与风险扫描后按次无污染装配给底层 Harness，验收通过后分级沉淀。 |
| **执行期隔离与门禁** | 按工作区形态选用 Worktree（`.git` 保护）、CoW 暂存副本或只读输入+独立输出沙箱；配合启动期 5 项正反向实测的 OS 沙箱；控制面托管的外部不可逆写动作强制经 `Pre-Action Gate` 与不可伪造原子 `ActionGrant` 物理拦截。 |
| **动态适应与注意力保护** | 上游新发现可在重排预算内动态更新下游输入与未开始步骤；严格执行 4 类变更边界（目标扩张静默归档为 `Follow-up Proposal` 不打断主线）；CmdStream 实时输出可读轨迹与存活/空转健康灯；支持运行中 `followup`、`steer_now` 与一键急停回滚。 |
| **效果导向分级验证** | `Tier 1` 外部确定性校验（产出 4 字段 `Evidence`）→ `Tier 2` 单 Harness 隔离上下文复核（聚焦 `uncovered_gaps` + 高风险条款/关键证据抽查）→ 可选 `Tier 3` 异源复核；单 Harness 完整可用；终态回归 `OutcomeContract` 核对并输出带 SHA-256 哈希链的 `Verifiable Receipt`。 |
| **厂商中立本地记忆** | 三层本地 SQLite 记忆（用户偏好/情景、工作区知识、已验证 Profile/Skill 索引），写入时执行 AUDN 冲突消解，跨 Harness 自动共享且用户完全透明可查、可改、可删。 |

### 2.2 非功能性规格（NFR）
- **低门槛接入**：单命令安装（`uv tool install agateon` / `pipx`）；零额外裸 LLM API Key；只订阅 1 家空白 Harness 即可完整使用核心功能。
- **零项目污染**：所有配置、数据库与临时沙箱存放在操作系统标准目录（`~/.config/agateon/`、`~/.local/share/agateon/`、`~/.cache/agateon/`，支持 `AGATEON_HOME` 重定向）；注入隔离区的 `.agents/skills/` 在回写原目录前 100% 剥离。
- **崩溃可恢复**：控制面异常退出重启后，从 SQLite WAL 恢复活跃 `Goal`、回收孤儿进程并安全清理未完成隔离区。
- **开放域诚实边界**：非代码领域执行与验证能力严格受宿主机实际软件/CLI/MCP/权限与客观可观测结果约束；缺少工具或可验证手段时如实报告缺口，绝不伪造完成。

### 2.3 核心执行与门禁端到端时序图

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
        Ctrl-->>User: Human Inbox (1 个带推荐选项的聚焦确认)
        User->>Ctrl: 确认条款 (生成授权版 Contract)
    end
    Ctrl->>Iso: 准备隔离工作区 (Worktree / CoW 暂存) + 核验 OS 沙箱探针
    Ctrl->>Adp: 按次无污染装配 Skill + 在沙箱内驱动 Harness 执行
    Adp-->>Ctrl: 实时输出 CmdStream 事件 (轨迹 + 存活/防空转检测)
    opt 触发控制面托管的外部不可逆写动作
        Adp->>Gate: 提交结构化 ActionProposal
        Gate-->>User: 物理拦截并送入 Human Inbox 审批卡片
        User->>Gate: 批准 (签发不可伪造 HMAC ActionGrant)
        Gate->>Stg: 原子扣减预算并写入哈希链
    end
    Ctrl->>Iso: 运行 Tier 1 确定性校验 (生成 4 字段 Evidence 与 uncovered_gaps)
    opt 存在 uncovered_gaps 或高风险条款抽查
        Ctrl->>Adp: 启动全新只读上下文执行 Tier 2 隔离复核
    end
    Ctrl->>Iso: 剥离临时 Skill + 冲突检测 + 沙箱外受控回写原工作区
    Ctrl->>Stg: 写入 Goal 终态裁决并导出 Verifiable Receipt
    Ctrl-->>User: 交付精炼可读 Verifiable Receipt + Follow-up Proposals
```

### 2.4 三个典型端到端使用剧本
1. **软件工程（Git 仓库 + 单 Harness OpenCode）**：用户输入“给 `/work/app` 登录接口加限流并补单测” → 固化 `OutcomeContract v1` 自动启动 → `GitWorktreeIsolator`（沙箱内主仓 `.git` 禁写）+ OS 沙箱驱动 OpenCode → 顺手发现的无关 bug 静默归档为 `Follow-up Proposal` → Tier 1 单测/lint + Tier 2 缺口复核通过 → 沙箱外受控回写并交付 `Verifiable Receipt`。
2. **开放域非 Git 本地文件整理（CoW 暂存 + 并发冲突保护）**：用户输入“整理 `/home/me/2026-invoices` 下 120 份 PDF 发票并输出汇总 CSV” → 缺失领域 Skill 时自动调研整改 `pdf-invoice-extractor` 并锁定哈希 → 在 CoW 暂存副本内无污染注入 `.agents/skills/` 执行（原目录零触碰）→ 回写前校验原目录基准哈希，若用户在运行期间手动修改了原文件则中止自动覆盖并转 `Human Inbox`，无冲突则剥离临时 Skill 后受控回写。
3. **含外部不可逆动作（`Pre-Action Gate` 物理拦截）**：用户输入“整理 3 家供应商报价对比表并发确认邮件给采购主管” → 检索、比价、报告与拟稿全自主完成 → 到达托管发信动作时被 `Pre-Action Gate` 物理拦截并推送极简卡片到手机 PWA → 用户点一次批准签发单次 `ActionGrant` → 原子扣减预算执行发送并交付凭证。

---

## 3. 安全隔离架构与 M1 诚实边界

### 3.1 OS 沙箱正反向运行时探针判定流

绝不以平台或 Harness 文档“声称支持沙箱”作为依据，启动期在临时探针目录实跑 **正向对照 + 5 项越权测试**：

```mermaid
flowchart LR
    START["Runner 启动 / 环境变更"] --> POS["正向对照测试<br/>(沙箱内写隔离目录成功 + 宿主机探针可读 + 脚本有效)"]
    POS -->|"任一失败"| FAIL["FAIL (探针环境异常，禁止假判通过)"]
    POS -->|"全部通过"| ESC["5 项反向越权实测<br/>1. 写原工作区被内核拒绝<br/>2. $HOME 敏感目录不可见<br/>3. 默认断网外联阻断<br/>4. 孙进程继承全部约束<br/>5. SIGKILL 强杀零残留"]
    ESC -->|"5/5 真实拦截"| PASS["PASS (强沙箱就绪)"]
    ESC -->|"部分维度缺失"| DEG["DEGRADED (降级模式：如实标注缺失维度)"]
    ESC -->|"越权被突破"| FAIL
    DEG -->|"高风险任务 / 含脚本第三方 Skill"| BLK["BLOCKED (硬性禁止自动执行)"]
```

### 3.2 三层安全能力分工与 M1 实际保证边界

- **OS Sandbox（物理硬边界）**：内核/命名空间层锁死允许读写路径、隐藏整个宿主机 `$HOME`（`~/.ssh`、`~/.aws`、`~/.gnupg`、`~/.config/agateon`）、保护主仓共享 `.git` 元数据、约束子进程继承与网络命名空间。
- **Harness 最小凭证挂载**：仅向沙箱挂载当前 Harness 运行必需的认证文件/环境变量。
- **`Pre-Action Gate`（业务语义门禁）**：对控制面托管的外部写通道执行不可伪造 HMAC-SHA256 `ActionGrant` 校验、SQLite 单条原子条件 `UPDATE` 预算扣减与即时撤销。

**M1（Prototype 1）安全能力诚实边界表（绝不把未实现能力写成已具备）**：

| 安全维度 | M1 实际能够保证（实测验证） | M1 明确不能保证（已知安全缺口） | 后续补齐计划（非 M1 承诺） |
| --- | --- | --- | --- |
| **本地文件与主仓保护** | OS 沙箱硬拦截对原工作区、共享 `.git` 元数据与无关本地目录的写操作；非 Git 回写前检测并发修改冲突 | 宿主机无 OS 沙箱时仅能降级为 `DEGRADED`/`BLOCKED`，不提供内核级防绕过 | M4 补齐 macOS Seatbelt 与容器兜底 |
| **宿主机敏感凭证** | 彻底隐藏 `~/.ssh`、`~/.aws`、`~/.gnupg`、`~/.config/agateon` 等无关敏感路径 | **同进程自身认证文件可见**：OpenCode 进程仍能读取挂载给其自身的模型认证文件 | M2+ 高敏场景引入沙箱外本地 Auth Proxy |
| **外部副作用与出站网络** | ① 无网络需求的确定性校验器与脚本执行器运行在 `--unshare-net` 完全断网空间；② 经由控制面注册/托管的外部工具通道（M1 以本地 Mock 外部服务实测）100% 受 `Pre-Action Gate` 物理拦截 | **OpenCode 联网模式下的 Shell 任意外联缺口**：M1 尚未实现沙箱外仅放行 LLM API 域名的 Egress Proxy；当 OpenCode 需联网调用模型且拥有自由 Shell 时，Worker 理论上可通过 `curl`/脚本绕过 `Pre-Action Gate` 访问外部网络。M1 在探针报告中**如实标注 `net_isolated: false`**，仅用于低/中风险本地任务验证 | M2+ 引入沙箱外轻量 LLM 域名白名单 Egress Proxy，使 OpenCode 也能运行在断网命名空间内 |

---

## 4. 数据模型与九个核心概念精确映射

严格以 `docs/v1/PRODUCT-BASELINE.md` 的 **9 个一等核心概念**为准，不扩张核心业务概念，同时明确区分**必要的工程支撑对象**。

### 4.1 实体关系图（9 个核心概念 + 工程支撑表）

```mermaid
erDiagram
    GOAL ||--|{ OUTCOME_CONTRACT : "has versioned"
    GOAL ||--|{ PLAN_REVISION : "evolves"
    GOAL ||--o{ ARTIFACT : "delivers"
    GOAL ||--o{ ACTION_GRANT : "authorizes"
    GOAL ||--o{ ACTION_PROPOSAL : "gates"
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

### 4.2 九个一等核心概念归属表

| # | 一等核心概念 | 生命周期与归属 | SQLite 持久化表（`storage/`） | 运行时 / 交付映射 |
| --- | --- | --- | --- | --- |
| 1 | **`Goal`** | 顶层聚合根；内含版本化 `OutcomeContract`（对模型不可变，仅人类显式介入升版）与 `AutonomyPolicy` | `goals`、`outcome_contracts` | `domain.Goal`、`domain.OutcomeContract` |
| 2 | **`Profile`** | 控制面 6 要素任务流与治理蓝图；实战验收后晋升沉淀 | `profiles` | `domain.Profile` |
| 3 | **`Skill`** | 给底层 Harness 用的 AAIF `SKILL.md` 执行装备；含来源、锁定版本/SHA-256、声明权限与四态生命周期（`candidate→experimental→verified→revoked`） | `skills` | `domain.SkillPackage`（按次注入 `.agents/skills/`，回写前剥离） |
| 4 | **`PlanRevision`** | 挂在 `Goal` 下的活任务流 DAG 版本（`v1, v2...`）；已完成节点不可变 | `plan_revisions` | `domain.PlanRevision` |
| 5 | **`WorkUnit`** | 有界执行单元，绑定局部目标、上游 `Artifact` 输入与权限范围 | `work_units` | `domain.WorkUnit` |
| 6 | **`Attempt`** | 某 `WorkUnit` 在特定 `Runner + Harness + Sandbox` 上的一次不可变执行尝试 | `attempts` | `domain.Attempt` |
| 7 | **`Artifact`** | 开放域通用交付物（代码补丁、报告、PPT、视频、3D 模型、重整清单、外部回执、交付凭证等）；实体存隔离区/输出目录，元数据与 SHA-256 入库 | `artifacts`（`artifact_id, goal_id, unit_id, attempt_id, kind, media_type, path_or_uri, sha256, metadata_json, created_at`） | `domain.Artifact` |
| 8 | **`AssuranceRecord`** | 分 `work_unit` 与 `goal` 级的四态裁决记录，内含 4 字段 `Evidence` 列表与 `uncovered_gaps` | `assurance_records` | `domain.AssuranceRecord`、`domain.Evidence` |
| 9 | **`MemoryEntry`** | 厂商中立三层本地可控记忆，写入时执行 AUDN 冲突消解 | `memory_entries` | `domain.MemoryEntry` |

### 4.3 工程支撑对象（非新增核心业务概念）
- **`Runner`**：运行期执行节点注册表；M1–M3 默认内置单机 `local` Runner（配置/内存对象，暂不建表，`attempts.runner_id` 引用它）；M4+ 跨机扩展时再按需落表。
- **`ActionGrant` & `ActionProposal`**：`Goal.AutonomyPolicy` 下支撑 `Pre-Action Gate` 的安全授权与审批提案支撑表（`action_grants`、`action_proposals`）。
- **`Event`**：追加式 SHA-256 哈希链审计表（`events`：`seq, event_id, goal_id, event_type, payload_json, prev_hash, event_hash, created_at`）。
- **`VerifiableReceipt` & `SandboxProbeReport`**：派生的交付凭证与运行时探针报告 JSON（导出的 `VerifiableReceipt` 可同时登记为一条 `kind="receipt"` 的 `Artifact`）。

---

## 5. 内外部接口控制规范（ICD）

### 5.1 外部接口面

| 接口面 | 协议与形态 | 核心端点 / 命令 | 落地里程碑 |
| --- | --- | --- | --- |
| **CLI** | `agateon <cmd> [--json]` | `probe`、`goal submit/status/steer/cancel`、`inbox list/approve/reject`、`receipt show/verify`、`serve` / `daemon` | M1（核心子集）→ M3（全集） |
| **HTTP REST + SSE** | FastAPI `/api/v1/*` + OpenAPI 3.1 + `Idempotency-Key` | `/goals`、`/goals/{id}/steer`、`/inbox`、`/inbox/{id}/decide`、`/events/stream`（SSE）、`/memory`、`/profiles`、`/skills`、`/system/probes` | M3 |
| **MCP / Webhook** | 极薄 MCP（5 工具）+ HMAC 签名低噪 Webhook | `submit_goal`、`get_goal_status`、`steer_goal`、`list_inbox`、`get_receipt`；仅推 `human_inbox_created` / `goal_completed` / `goal_blocked` | M3 |
| **Harness CLI** | 子进程 + JSON 流 + 退出码 | OpenCode（`opencode run --format json` + `.agents/skills/`）；后续 DSH / Claude Code / Codex | M1（OpenCode）→ M2（DSH）→ M4 |

### 5.2 内部端口 Protocol（`src/agateon/plugins/`）与 4 个关键 JSON 字段

通过 `ExtensionRegistry` 与标准 `entry_points`（`agateon.adapters`、`agateon.sandboxes`、`agateon.isolators`、`agateon.verifiers`）管理 5 个端口协议：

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
- **`VerifiableReceipt`**：`{"receipt_version": 1, "goal_id", "contract_version", "contract_hash", "verdict", "clause_results", "unconfirmed_assumptions", "diff_summary", "artifact_ids", "follow_up_proposals", "ledger_head_hash", "event_count"}`

---

## 6. 用户界面信息架构与部署运维设计

### 6.1 桌面 + 手机 PWA 工作台（M3 落地）
- **技术栈与托管**：**Vue 3 + Vite + TypeScript**；构建产物静态资源内嵌进 Python wheel 由 FastAPI 单进程直接托管。
- **核心布局**：顶部常驻统一意图框（Omnibar，文字/语音 + 可选日常标签 Chips）；桌面端左侧 4 导航，手机 PWA 底部 4-Tab：
  1. **行动流（Focus Stream）**：`🔴 等你决定（Human Inbox）` → `🟢 自主运转中（实时轨迹 + 存活健康灯 + 一键 followup/steer_now/急停）` → `✅ 已验证交付（精炼可读 Verifiable Receipt + Follow-up Proposals）`；
  2. **多项目任务流（Project Flows）**：按工作区聚合的**水平泳道时间轴**（阶段进度条、串并行依赖、`PlanRevision` 版本徽标与回写状态），替代低效拖拽看板；
  3. **能力与记忆库（Profiles, Skills & Memory）**：三标签透明查看、编辑与删改本地记忆、`Profile` 蓝图及带来源/哈希/权限/生命周期状态的 `Skill` 库；
  4. **环境与配置（Settings）**：Harness 能力矩阵、OS 沙箱 5 项探针实测报告、分级验证策略、鉴权 Token 与低噪 Webhook/推送配置。
- **四类标准化 `Human Inbox` 卡片**：高风险 `unconfirmed_assumption` 确认、`Pre-Action Gate` 外部写动作审批、非 Git 并发回写冲突、预算耗尽/熔断裁决——统一呈现“1 句话事实 + 影响面/证据 + 2–3 个清晰动作按钮”。

### 6.2 单机部署与运维设计
- **安装与启停**：`uv tool install agateon` / `pipx install agateon`；`agateon serve`（前台）与 `agateon daemon start|stop|status`（Linux/WSL2 提供 `systemd --user` 模板，macOS 提供 `launchd` plist 模板）。
- **标准目录与升级**：`~/.config/agateon/config.toml`（`0600` 权限）、`~/.local/share/agateon/agateon.db`（SQLite WAL）、`~/.cache/agateon/sandboxes/`（支持 `AGATEON_HOME` 重定向）；启动时执行幂等 Schema 迁移，跨版本升级前自动备份 `agateon.db.bak.<ts>`。
- **网络与鉴权**：默认绑定 `127.0.0.1`；启用 `--host 0.0.0.0` 时强制开启 Bearer Token / `HttpOnly` Session 鉴权；跨网段外网访问交由 Tailscale / Cloudflare Tunnel / Nginx 反代。

---

## 7. 关键技术验证矩阵（已确定决策 vs. Prototype 1 实测项）

| 类别 | 具体内容 | 落地与验证方式 |
| --- | --- | --- |
| **已确定（直接进入 M1 实施）** | ① 2 分系统 + 10 模块层次与严格依赖倒置（`control` 仅依赖 `domain`/`plugins` 端口，组合根装配基础设施）；② 9 核心概念（含 `artifacts` 表）与工程支撑对象（`Runner`/`ActionGrant`/`Event`）边界；③ 5 类端口 Protocol 与 4 个核心 JSON 契约；④ M1 安全边界诚实声明（文件/敏感 `$HOME`/`.git` 硬隔离 + 托管工具 `Pre-Action Gate` + 如实标注 OpenCode 联网外联缺口待 M2+ Egress Proxy 补齐）；⑤ Vue 3 PWA 单进程内嵌与标准目录部署规范 | 与 `docs/v1/PRODUCT-BASELINE.md` 及 `src/agateon/` 零矛盾，直接作为 M1 编码依据 |
| **仍需 Prototype 1 实测验证** | ① Linux/WSL2 下 `bwrap` vs `unshare` 跑 5 项正反向越权探针的实际内核行为与耗时；② 真实 **OpenCode** 屏蔽 `$HOME` 后最小必需挂载路径、冷启动耗时与 `--format json` 稳定性；③ 免费模型在 Tier 2 隔离上下文复核下的 JSON 遵循率与漏条款检出率；④ 非 Git CoW 性能与并发回写冲突实操体验 | 通过 `dev/auto-dev` 上 `G1` 的 `T001`–`T006` + `T999` 跑出真实运行证据拍板 |
