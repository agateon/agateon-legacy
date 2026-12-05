# Agateon v1.0.0 系统需求规格与总体技术方案

> **文档编号**：`AGATEON-V1-SPEC`（**状态：系统校准冻结版，M1 已交付、M2 进行中、M3/M4 已对齐最新架构边界**）  
> **上游产品基线**：`docs/v1/PRODUCT-BASELINE.md`（Draft v10；固定 9 个一等核心概念 + 一等工程容器 `Workspace`，不引入重型外部中间件）  
> **适用读者**：项目负责人及所有协同研发节点（人类开发者、Gemini、OpenCode、DSH、Claude Code、Codex）  
> **维护纪律**：本文件是 `v1.0.0` 的单一权威系统技术规范。每次修订均须通盘评估跨章节联动并整体改顺，严禁叠加补丁段落或保留历史修订痕迹。

---

## 1. 系统边界与层次划分（系统 → 分系统 → 软件配置项/模块）

按照标准系统工程层次，将 **Agateon 系统** 清晰划分为 **2 个部署级分系统** 与 **10 个软件配置项（模块）**：

- **分系统一：控制面核心服务（`agateon-core`，Python 3.11+ 单进程运行时）**  
  承载领域模型、端口契约、确定性控制面编排、执行期零信任隔离运行时（含 OS 沙箱与沙箱外轻量 LLM Egress/Auth Proxy）、Harness 适配与观测层、SQLite WAL 持久化与单调事件账本，以及 CLI / HTTP REST + SSE / MCP / 双向 Webhook 接入面。
- **分系统二：极简焦点 Web 工作台（`agateon-web`，Vue 3 + TypeScript 响应式 PWA）**  
  纯 API 驱动的桌面与手机端极简单页焦点工作台；构建后的静态产物内嵌至 Python 发布包，由 `agateon-core` 单进程直接托管，零独立前端运维成本。
- **外部被控生态（不属于 Agateon 内部代码）**  
  宿主机已安装的底层 AI Harness（OpenCode / DSH / Claude Code / Codex）、操作系统沙箱设施（Linux `bwrap`/`unshare`、macOS Seatbelt）及社区 `SKILL.md` / `agency-agents` 资产。

### 1.1 系统总体架构与模块依赖图

下图严格区分 **静态代码导入依赖（实线箭头）** 与 **启动期组合根装配（虚线箭头）**：`control` 仅面向 `domain` 与 `plugins` 的抽象端口编程，基础设施实现（`isolation`、`adapters`、`storage`）仅实现端口且彼此零耦合，天然杜绝循环依赖。

```mermaid
flowchart TB
    subgraph WEB["分系统二：极简焦点 Web 工作台 (agateon-web · Vue 3 PWA)"]
        UI["桌面 / 手机单页焦点面板"]
    end

    subgraph CORE["分系统一：控制面核心服务 (agateon-core · Python 3.11+)"]
        subgraph SURFACES["接入层与启动组合根"]
            CLI["cli (一等命令行 + 组合根)"]
            API["api (FastAPI REST + SSE + 双向 Webhook + 静态托管)"]
            MCP["mcp (极薄 Agent 工具壳)"]
        end

        CTRL["control (确定性控制面：Workspace锁 / 双轨Flow / Contract / Gate / Assurance / Skills / Memory / Meta-Protocols)"]

        subgraph KERNEL["领域内核与端口契约 (零 I/O)"]
            DOM["domain (9 个一等核心概念纯值对象)"]
            PLG["plugins (5 类端口 Protocol + ExtensionRegistry)"]
        end

        subgraph INFRA["基础设施能力实现 (互不导入，无业务决策)"]
            ISO["isolation (OS 沙箱 / 5 项探针 / 沙箱外 Egress-Auth Proxy / Worktree 与 CoW 及 RO 隔离器)"]
            ADP["adapters (OpenCode / DSH / Claude / Codex 适配器 + CmdStream + 会话续跑 + 可选 BrainProvider)"]
            STG["storage (SQLite WAL / Workspace 锁 / 单调 seq 事件账本 / 原子 Grant SQL / 双收件箱)"]
        end
    end

    subgraph EXT["外部宿主机与生态"]
        OS["OS 沙箱与文件系统"]
        HRN["底层 AI Harness CLI"]
        DB[("SQLite WAL 本地库")]
    end

    UI -->|"HTTP REST / SSE (Last-Event-ID)"| API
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
| `agateon-core` | `control` (`src/agateon/control/`) | `Workspace` 写锁与 `Fast-Path`/`Contract-Path` 双轨、`OutcomeContract` 版本化、`Profile` 6 要素任务流与动态重排、4 类变更边界、`Pre-Action Gate`、`Skill` 生命周期与装配、分级验证编排、三层 AUDN 记忆、内置私有元协议 | **严禁直接 import 具体基础设施实现**（只依赖 `domain` 与 `plugins` 端口）；私有元协议严禁与领域 `Skill` 混放 |
| `agateon-core` | `isolation` (`src/agateon/isolation/`) | OS 沙箱封装、正反向 5 项运行时越权探针、沙箱外轻量 LLM Egress/Auth Proxy、`GitWorktreeIsolator`（`.git` 保护）、`StagedWorkspaceIsolator`（CoW 与回写冲突检测）、`ReadOnlyOutputIsolator` | 严禁导入 `adapters` / `storage`；绝不把目录分离伪装成安全隔离 |
| `agateon-core` | `adapters` (`src/agateon/adapters/`) | Harness 能力自探测、分层档位路由（`fast`/`standard`/`deep`）、CLI 调用与 JSON Schema 解析、CmdStream 存活与重复空转检测、原生 `session_id` 续跑、可选 `BrainProvider` 逃生口 | 严禁导入 `isolation` / `storage`；`script_harness.py` 仅作控制面自动化测试桩，不可替代真实验收 |
| `agateon-core` | `storage` (`src/agateon/storage/`) | SQLite WAL 初始化与幂等迁移、`workspaces` 写互斥锁、单调 `events.seq` 哈希链账本、原子 `ActionGrant` 扣减 SQL、双收件箱持久化与离线验真 | 不承载业务状态机决策；严禁向用户项目目录写状态文件 |
| `agateon-core` | `cli` / `api` / `mcp` (`src/agateon/{cli,api,mcp}/`) | 启动期组合根装配 + 薄交付接口（CLI `--json`、FastAPI REST/SSE + `Idempotency-Key` + 双向 Webhook 回调、极薄 MCP） | 不含业务状态机；零后端拼装 HTML |
| `agateon-web` | `web` (`web/`) | M3 极简单页焦点工作台（桌面 + 手机 PWA）；M4 按自用反馈渐进扩展 | 不做拖拽瀑布看板、不做重型代码 Diff IDE |

---

## 2. 系统需求规格与状态机

### 2.1 功能需求规格（FR-01 至 FR-12）

| 需求编号 | 对应蓝图章节 | 核心规格要求 |
| --- | --- | --- |
| **FR-01 开放域双轨入口与契约固化** | §1.2, §1.5, §4.1 | 绑定一等 `Workspace` 容器，支持 **`Fast-Path`**（低风险单步微调，控制面代码 0 次 LLM 调用确定性合成单条 `user_explicit` 隐式 `OutcomeContract v1` 与单节点 `PlanRevision v1`，直接进沙箱 + Tier 1 校验 + 按 `auto_writeback` 落盘或留待确认）与 **`Contract-Path`**（固化版本化 `OutcomeContract`，逐条标注 `user_explicit`/`model_derived`/`unconfirmed_assumption`，高风险假设启动前聚焦确认）；缺工具或无可验证手段时如实报错，绝不伪造完成。 |
| **FR-02 Harness-First 与原生能力驱动** | §1.3, §2.1–2.2 | 零额外裸 LLM API Key 即可运行；启动探测 Harness 原生能力（worktree、sandbox、JSON schema、skills 加载、会话续跑 `session_id`），优先驱动原生能力；采用粗粒度调用、`fast/standard/deep` 分层档位路由（防假旋钮）与 Schema 校验自愈；保留极薄可选 `BrainProvider` 逃生口。 |
| **FR-03 `Workspace` 并发写锁、`Profile` 编排与指针化上下文装配** | §3.1–3.2, §3.4 | `Workspace` 维护跨 Goal 写互斥锁（同目录写任务自动排队杜绝回写踩踏）；`Contract-Path` 下由 6 要素 `Profile` 展开 `PlanRevision` DAG 与预算内动态重排（已完成 `WorkUnit` 不可变）；多 `PlanRevision` 下游上下文遵循**摘要与路径指针 Inline、长内容保留隔离区只读路径按需读取**。 |
| **FR-04 未知领域创造模式与 `Skill` 供应链** | §3.1, §3.3 | 缺失领域能力时调研社区 `SKILL.md`/`agency-agents`；强制记录来源、锁定版本与 SHA-256、声明权限与四态生命周期（`candidate→experimental→verified→revoked`）；静态扫描仅作风险降低措施，执行期靠最小权限沙箱兜底；按次无污染注入，回写前 100% 剥离。 |
| **FR-05 三形态工作区隔离与受控回写** | §5.1–5.2 | Git 仓走 `GitWorktreeIsolator`（主仓 `.git` 只读/禁写）；中小型非 Git 目录走 `StagedWorkspaceIsolator`（CoW 暂存副本 + 基准哈希并发冲突检测 + 回滚）；超大型不可拷贝目录走 `ReadOnlyOutputIsolator`（原目录只读 + 输出沙箱 + `Plan Manifest` 校验落盘）；`auto_writeback: false` 时保留隔离区与 Diff 供零破坏试运行确认。 |
| **FR-06 OS 沙箱运行时探针与沙箱外 Egress/Auth Proxy** | §5.1–5.2 | 启动期执行正向对照 + 5 项反向越权实测，判定 `PASS / DEGRADED / FAIL / BLOCKED`；M3 起引入**沙箱外轻量本地 LLM 域名白名单 Egress/Auth Proxy**，在沙箱外注入模型认证头并仅放行白名单 API 域名，使联网 Harness 运行在 `--unshare-net` 断网空间内且凭证永不进执行沙箱；无强隔离时如实降级并硬阻断高风险/含脚本第三方 Skill。 |
| **FR-07 `Pre-Action Gate` 与不可伪造原子授权** | §5.2, §6.1 | 区分预授权有界操作、超预期操作与未授权高风险外部写操作；控制面签发 `ActionGrant`（scope/有效期/原子预算扣减/一键撤销），对经控制面托管的外部动作通道在模型之外物理拦截转 `Human Inbox` 或双向审批回调。 |
| **FR-08 四类变更边界与确定性干预闭环** | §6.1–6.2 | 上下文更新与预算内计划调整全自主生效；**模型**目标扩张严禁静默执行也不弹窗打断，归档为 `Follow-up Proposal`；权限/风险扩张转 `Human Inbox`；**人类主动 `steer_now`** 允许原地升版 `OutcomeContract` 并作废未完成步骤；`followup`/`steer_now`/急停与外部事件强制带 `idempotency_key` 与单调游标，由控制面代码确定性落账并立即返回回执（`APPLIED`/`QUEUED_NEXT_REVISION`/`NOOP_ALREADY_TERMINAL`），不引入语义 Watchdog。 |
| **FR-09 效果导向分级验证与终态验收** | §4.2 | 单 Harness 完整可用，异源复核为可选增强；`Tier 1` 确定性校验（含运行态证据采集）输出 4 字段 `Evidence`；`Tier 2` 单 Harness 隔离上下文复核聚焦 `uncovered_gaps` + 高风险条款；`Tier 3` 代码层强制校验 `reviewer_harness_id != worker_harness_id`（或不同模型家族）；遵循 P0/P1 清零即放行、P2/P3 记凭证不循环规则；全绿前强制回归 `OutcomeContract` 做 Goal 级终态验收。 |
| **FR-10 厂商中立三层本地记忆** | §3.4 | 本地 SQLite 存储用户偏好/情景、项目工作区知识、已验证能力索引三层记忆，写时执行 AUDN 冲突消解，跨 Harness 共享且用户透明可查、可编辑、可删除。 |
| **FR-11 单调事件账本、轻量度量与双收件箱** | §6.3 | SQLite WAL 持久化带严格递增 `seq` 与 SHA-256 哈希链的事件账本（支撑 SSE `Last-Event-ID` 断点续传与本地防误损）；采集可选 `usage` 与 `revision_count` 写入 `Verifiable Receipt`；同库持久化 `Human Inbox` 与 `Agent/Runner Inbox`；`Runner` 协议本地优先、为未来跨机接入留口。 |
| **FR-12 API-First 多端接口、双向 Webhook 与单页焦点工作台** | §7 | 完备 `/api/v1/*` + OpenAPI 3.1 + SSE（`Last-Event-ID` + `Idempotency-Key`）；一等 CLI（`--json`）；极薄 MCP（5 工具）；支持 **`correlation_id` 与短时效 HMAC 回调令牌**的双向审批 Webhook；M3 交付极简单页焦点工作台（桌面 + 手机 PWA），M4 按自用反馈扩展。 |

### 2.2 非功能性规格（NFR-01 至 NFR-06）
- **NFR-01 零侵入目录与最小权限**：配置 `~/.config/agateon/config.toml`（`0600`）、状态 `~/.local/share/agateon/agateon.db`、沙箱缓存 `~/.cache/agateon/sandboxes/`（支持 `AGATEON_HOME` 重定向），绝不污染用户项目目录。
- **NFR-02 网络与鉴权边界**：默认监听 `127.0.0.1`；启用 `--host 0.0.0.0` 时强制开启 Bearer Token / `HttpOnly` Session 鉴权；跨网段外网访问交由 Tailscale / Cloudflare Tunnel / Nginx 反代；外部不可信输入严禁沿用原会话特权或修改白名单/`OutcomeContract`。
- **NFR-03 崩溃恢复、Intent-Before-Dispatch 与休眠续跑**：每次拉起外部 Harness 子进程前，必须在 SQLite WAL 单事务先落盘 `Attempt(status=PENDING)` 意图记录并回写原生 `harness_session_id`；硬崩溃重启后将未闭环 `Attempt` 确定性收敛为 `UNKNOWN` 交由核验/人工裁决（严禁盲目重派触发重复副作用），对笔记本合盖/断网导致的 `SUSPENDED` 任务支持基于 `harness_session_id` 的安全续跑；升级时执行幂等 Schema 迁移并自动备份 `agateon.db.bak.<ts>`。
- **NFR-04 控制面低延迟**：确定性逻辑（状态流转、`Workspace` 锁、依赖调度、路径锁、Tier 1 校验、CmdStream、事件落库与干预回执）100% 本地毫秒级完成。
- **NFR-05 审计诚实边界**：SQLite 事件哈希链定位为本地防误损、防执行 Agent 静默篡改与原子预算账本，不等价于防本机 root 的硬件 TEE。
- **NFR-06 控制面调用税与冷启动上限**：为避免 CLI 子进程冷启动拖慢日常体验与烧毁订阅额度，`Fast-Path` 额外控制面 LLM 调用次数必须为 **0**；`Contract-Path` 合并意图对齐与初始规划，前置控制面 LLM 调用 **≤ 1 次**，单 `WorkUnit` 受确定性超时与最大工具步数硬上限约束。

### 2.3 Goal 生命周期状态机

```mermaid
stateDiagram-v2
    [*] --> RUNNING : Fast-Path 确定性合成隐式契约直入 (获取 Workspace 写锁)
    [*] --> ALIGNING : Contract-Path 提交自然语言意图 (暂不占写锁)
    ALIGNING --> WAITING_HUMAN : 存在高风险 unconfirmed_assumption
    ALIGNING --> RUNNING : 固化 OutcomeContract v1 (进入执行前获取 Workspace 写锁)
    ALIGNING --> CANCELLED : 人类取消
    WAITING_HUMAN --> RUNNING : 人类确认/批准 (升版 Contract 或签发 Grant，按需重获写锁)
    WAITING_HUMAN --> COMPLETED : 人类签收写回 (auto_writeback=false) 或接受当前交付 (释放写锁)
    WAITING_HUMAN --> CANCELLED : 人类取消或急停 (释放写锁)
    RUNNING --> RUNNING : 人类 steer_now / followup (单事务升版 Contract 或入队，返回确定性回执)
    RUNNING --> SUSPENDED : 宿主机休眠 / 网络瞬断 (保留 harness_session_id)
    SUSPENDED --> RUNNING : 恢复连线并基于 harness_session_id 安全续跑
    SUSPENDED --> WAITING_HUMAN : 无法安全续跑或收敛为 UNKNOWN (释放写锁)
    SUSPENDED --> CANCELLED : 人类取消 (释放写锁)
    RUNNING --> WAITING_HUMAN : Pre-Action Gate 拦截 / 超预算熔断 (挂起时释放写锁)
    RUNNING --> VERIFYING : 全部 WorkUnit 执行完成
    VERIFYING --> RUNNING : 存在 uncovered_gaps 且在重排预算内 (生成新 PlanRevision)
    VERIFYING --> WAITING_HUMAN : 终验缺口且超预算 / 客观无法达成 / 并发回写冲突 / auto_writeback=false 待签收 (释放写锁)
    VERIFYING --> COMPLETED : Goal 终验 PASS + 受控回写 + 导出 Verifiable Receipt (释放写锁)
    RUNNING --> CANCELLED : Kill Switch 急停并安全丢弃隔离区 (释放写锁)
    COMPLETED --> [*]
    CANCELLED --> [*]
```

### 2.4 端到端核心执行与门禁时序图

```mermaid
sequenceDiagram
    actor User as 人类用户 / 上层 Agent
    participant Ctrl as control (控制面编排)
    participant Iso as isolation (沙箱与 Egress Proxy)
    participant Adp as adapters (底层 Harness)
    participant Gate as Pre-Action Gate
    participant Stg as storage (SQLite WAL + seq 账本)

    User->>Ctrl: 提交 Goal (Fast-Path 或 Contract-Path)
    opt Contract-Path (对齐阶段暂不占 Workspace 写锁，避免阻塞其他快轨任务)
        Ctrl->>Stg: 读取本地记忆 + 固化 OutcomeContract v1 (前置调用 <= 1 次)
        alt 存在高风险 unconfirmed_assumption
            Ctrl-->>User: Human Inbox / 双向 Webhook (1 个带推荐项的聚焦确认)
            User->>Ctrl: 确认条款 (带 idempotency_key)
        end
    end
    Ctrl->>Stg: 获取 Workspace 写互斥锁 (冲突则排队) + 落盘初始状态
    Ctrl->>Iso: 准备隔离工作区 + 核验 OS 沙箱探针 + 启动沙箱外 Egress/Auth Proxy
    Ctrl->>Stg: WAL 事务先落盘 Attempt(PENDING)
    Ctrl->>Adp: 按次无污染装配 Skill + 指针化上下文 + 沙箱内驱动 Harness
    Adp-->>Ctrl: 实时输出 CmdStream 事件 + harness_session_id
    opt 运行中人类发起 steer_now / followup
        User->>Ctrl: 提交干预 (带 idempotency_key)
        Ctrl->>Stg: 单事务写 events(seq) + 升版 Contract/入队
        Ctrl-->>User: 立即返回确定性回执 (APPLIED / QUEUED / NOOP)
    end
    opt 触发控制面托管的外部不可逆写动作
        Adp->>Gate: 提交结构化 ActionProposal
        Gate->>Stg: 写入 Human Inbox 并物理拦截
        Gate-->>User: 推送极简审批卡片 (含 correlation_id)
        User->>Gate: 批准 (签发 ActionGrant)
        Gate->>Stg: 原子扣减预算并写入事件账本
    end
    Ctrl->>Iso: 运行 Tier 1 确定性校验 (生成 4 字段 Evidence 与 uncovered_gaps)
    opt 存在 uncovered_gaps 或高风险条款抽查
        Ctrl->>Adp: 启动全新只读上下文执行 Tier 2/3 隔离复核
    end
    Ctrl->>Iso: 剥离临时 Skill + 原目录并发冲突检测 + 受控回写 (或 auto_writeback=false 待签收)
    Ctrl->>Stg: 释放 Workspace 写锁 + 写入终态裁决与 Follow-up Proposals + 导出 Verifiable Receipt
    Ctrl-->>User: 交付精炼可读 Verifiable Receipt
```

---

## 3. 安全隔离架构与分阶段诚实边界

### 3.1 OS 沙箱正反向运行时探针判定流

```mermaid
flowchart LR
    START["Runner 启动 / 环境变更"] --> POS["正向对照测试<br/>(沙箱内写隔离目录成功 + 宿主机探针可读 + 脚本有效)"]
    POS -->|"任一失败"| FAIL["FAIL (探针环境异常，禁止假判通过)"]
    POS -->|"全部通过"| ESC["5 项反向越权实测<br/>1. 写原工作区被内核拒绝<br/>2. $HOME 敏感目录不可见<br/>3. 断网模式外联阻断 (含经由 Egress Proxy 仅放行白名单)<br/>4. 孙进程继承全部约束<br/>5. SIGKILL 强杀零残留"]
    ESC -->|"5/5 真实拦截"| PASS["PASS (全维度强沙箱就绪)"]
    ESC -->|"部分维度缺失 (如未启用 Egress Proxy 时 net_isolated=false)"| DEG["DEGRADED (如实标注 fs_isolated / net_isolated)"]
    ESC -->|"越权被突破"| FAIL
    DEG -->|"高风险任务 / 含脚本第三方 Skill"| BLK["BLOCKED (硬性禁止自动执行)"]
```

### 3.2 分阶段安全边界对照表（绝不把未实现能力写成已具备）

| 安全维度 | M1–M2 实际保证（已实测） | M1–M2 已知安全缺口 | M3 闭环升级（正式排期） |
| --- | --- | --- | --- |
| **本地文件与主仓保护** | OS 沙箱硬拦截原工作区、共享 `.git` 元数据与无关目录写操作；非 Git 回写并发冲突检测；控制面强制 `realpath` 路径锁 | 跨 Goal 并发写同一目录时依赖回写冲突事后兜底；无 OS 沙箱宿主机降级 `DEGRADED`/`BLOCKED` | M3 引入 `Workspace` 全局写互斥锁（事前排队防踩踏）；M4 补齐 macOS Seatbelt |
| **宿主机敏感凭证** | 彻底隐藏 `~/.ssh`、`~/.aws`、`~/.gnupg`、`~/.config/agateon` 等无关敏感目录 | 联网 Harness 进程内仍可读挂载给其自身的模型认证文件 | **M3 沙箱外 Auth Proxy**：通过受控 UDS/本地桥接在沙箱外注入模型认证头，对支持自定义 Endpoint/Proxy 的 Harness 实现执行沙箱内零凭证文件；对强绑定内置 OAuth 且不支持 Proxy 注入的客户端，探针如实回报降级而非宣称零凭证 |
| **外部副作用与出站网络** | ① 无网确定性校验器与独立脚本运行在 `--unshare-net`；② 控制面托管外部通道 100% 经 `Pre-Action Gate` 物理拦截 | 联网 Harness 具备自由 Shell 时理论上可 `curl` 外联，探针如实标注 `net_isolated: false` | **M3 沙箱外轻量 LLM 域名白名单 Egress Proxy**：在 `--unshare-net` 命名空间内经受控 Unix Domain Socket（UDS）或轻量命名空间桥接转发至宿主机 Proxy，仅放行白名单 LLM API 域名，彻底堵死任意外联 |

---

## 4. 数据模型与九个核心概念精确映射

严格遵守 `docs/v1/PRODUCT-BASELINE.md` 的 **9 个一等核心概念**，辅以轻量工程支撑表（`workspaces`、`action_grants`、`inbox_items`、`events`）承载并发写锁、单调游标与双收件箱。

### 4.1 实体关系图（`Workspace` 容器 + 9 核心概念 + 工程支撑表）

```mermaid
erDiagram
    WORKSPACE ||--o{ GOAL : "serializes writes via lock"
    GOAL ||--|{ OUTCOME_CONTRACT : "versioned by"
    GOAL ||--|{ PLAN_REVISION : "evolves"
    GOAL ||--o{ ARTIFACT : "delivers"
    GOAL ||--o{ ACTION_GRANT : "authorizes"
    GOAL ||--o{ INBOX_ITEM : "escalates / signals"
    GOAL ||--o{ EVENT : "audits (monotonic seq + SHA-256 chain)"
    PLAN_REVISION ||--|{ WORK_UNIT : "schedules"
    PROFILE ||--o{ WORK_UNIT : "snapshots into"
    SKILL }o--o{ WORK_UNIT : "ephemerally injected"
    WORK_UNIT ||--o{ ATTEMPT : "executes (with harness_session_id)"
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
| **工程容器** | **`Workspace`** | 持久化活项目容器（路径、Git/非 Git 类型、`active_write_goal_id` 跨 Goal 并发写互斥锁与默认路由偏好）；M3 落表 | `workspaces`（M3） |
| **核心概念 1** | **`Goal`** | 顶层任务聚合根；含 `execution_mode`（`fast_path` / `contract_path`）、`auto_writeback`、版本化 `OutcomeContract` 与 `follow_up_proposals_json` | `goals`、`outcome_contracts` |
| **核心概念 2** | **`Profile`** | 控制面 6 要素治理与验收剧本（区别于 DSH 运行时 `--profile`） | `profiles` |
| **核心概念 3** | **`Skill`** | 给底层 Harness 用的 AAIF `SKILL.md` 执行装备；含来源、锁定版本/SHA-256、声明权限与四态生命周期 | `skills` |
| **核心概念 4** | **`PlanRevision`** | 挂在 `Goal` 下的活任务流 DAG 版本（`v1, v2...`）；已完成节点不可变 | `plan_revisions` |
| **核心概念 5** | **`WorkUnit`** | 有界执行单元，绑定局部目标、上游 `Artifact` 指针与权限范围 | `work_units` |
| **核心概念 6** | **`Attempt`** | 某 `WorkUnit` 在特定 `Runner + Harness + Sandbox` 上的一次执行尝试（WAL 先落 `PENDING` 意图，记录 `harness_session_id` 支撑休眠续跑，硬崩溃未闭环收敛为 `UNKNOWN`） | `attempts` |
| **核心概念 7** | **`Artifact`** | 开放域通用交付物；实体存隔离区/输出目录，元数据、摘要与 SHA-256 入库 | `artifacts` |
| **核心概念 8** | **`AssuranceRecord`** | 分 `work_unit` 与 `goal` 级的四态裁决记录，内含 4 字段 `Evidence` 与 `uncovered_gaps` | `assurance_records` |
| **核心概念 9** | **`MemoryEntry`** | 厂商中立三层本地可控记忆，写时执行 AUDN 冲突消解 | `memory_entries` |
| **工程支撑** | **`Runner`** | 运行期执行节点注册表；M1–M3 为单机配置对象（`local`），M4+ 跨机时再落表 | 内存/配置（暂不建表） |
| **工程支撑** | **`ActionGrant`** | `Pre-Action Gate` 授权记录与原子预算扣减表 | `action_grants` |
| **工程支撑** | **`InboxItem`** | 统一双收件箱（`human` / `agent`），含 `idempotency_key` 与 `correlation_id` | `inbox_items` |
| **工程支撑** | **`Event`** | 追加式事件账本，含全局严格自增 `seq`（供 SSE `Last-Event-ID` 续传与干预定序）与本地防误损 SHA-256 哈希链 | `events` |

---

## 5. 内外部接口控制规范（ICD）

### 5.1 外部接口面

| 接口面 | 协议与形态 | 核心端点 / 命令 | 落地里程碑 |
| --- | --- | --- | --- |
| **CLI** | `agateon <cmd> [--json]` | `probe`、`run`（支持 `--fast` / `--no-writeback`）、`goal submit/status/steer/cancel`、`profile/skill/memory`、`inbox list/approve/reject`、`receipt show/verify`、`serve` / `daemon` | M1–M2（核心子集）→ M3（全集） |
| **HTTP REST + SSE** | FastAPI `/api/v1/*` + OpenAPI 3.1 + `Idempotency-Key` + SSE `Last-Event-ID`（基于 `events.seq`） | `/workspaces`、`/goals`、`/goals/{id}/steer`（返回 `APPLIED`/`QUEUED_NEXT_REVISION`/`NOOP_ALREADY_TERMINAL`）、`/inbox`、`/inbox/{id}/decide`、`/events/stream`（SSE）、`/memory`、`/profiles`、`/skills`、`/system/probes` | M3 |
| **MCP / 双向 Webhook** | 极薄 MCP（5 工具）+ HMAC 签名低噪 Webhook（带 `correlation_id` 与短时效一次性审批回调令牌） | `submit_goal`、`get_goal_status`、`steer_goal`、`list_inbox`、`get_receipt`；支持 `POST /api/v1/inbox/callback` 承接上游 IM/Agent 外部审批回传 | M3 |
| **Harness CLI** | 子进程 + JSON 流 + 退出码 + 原生 `session_id` | OpenCode（M1）→ DSH（M2）→ Claude Code / Codex（M4） | M1→M2→M4 |

### 5.2 内部端口 Protocol（`src/agateon/plugins/`）与 4 个关键 JSON 契约

通过 `ExtensionRegistry` 与标准 `entry_points`（`agateon.adapters`、`agateon.sandboxes`、`agateon.isolators`、`agateon.verifiers`）管理 5 类无 I/O 端口协议（下示为 M1 最小核心端口；M2/M3 在 `ControlPlaneStoragePort` 中扩展实体 CRUD、`workspaces` 写锁、`events.seq` 游标与 `idempotency_key`）：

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
- **`VerifiableReceipt`**：`{"receipt_version": 1, "goal_id", "workspace_id", "execution_mode", "contract_version", "contract_hash", "verdict", "clause_results", "unconfirmed_assumptions", "sandbox_status": {"status", "fs_isolated", "net_isolated"}, "diff_summary", "artifact_ids", "follow_up_proposals", "usage", "revision_count", "ledger_head_hash", "event_count"}`

---

## 6. 极简工作台信息架构与部署运维设计

### 6.1 渐进式桌面 + 手机 PWA 工作台（M3 极简单页先行）
- **技术栈与托管**：**Vue 3 + Vite + TypeScript**；静态产物内嵌 Python wheel 由 FastAPI 单进程托管。
- **M3 极简单页焦点布局**（先跑通 30 天高强度真实自用，M4 再按需扩展多视图）：
  - 顶部常驻统一意图框（支持选择 `Workspace` 与 `Fast-Path` / `Contract-Path`）+ 精简沙箱/代理健康状态条；
  - 单页三段焦点流：`🔴 等你决定（Human Inbox 四类标准化审批卡）` → `🟢 自主运转中（实时轨迹 + 存活灯 + 一键 followup/steer_now/急停）` → `✅ 已验证交付（精炼可读 Verifiable Receipt + Follow-up Proposals）`。
- **四类标准化 `Human Inbox` 卡片**：高风险 `unconfirmed_assumption` 确认、`Pre-Action Gate` 外部写动作审批、非 Git 并发回写冲突、预算耗尽/熔断裁决——统一呈现“1 句话事实 + 证据摘要 + 2–3 个清晰动作按钮”。

### 6.2 单机部署与运维设计
- **安装与启停**：`uv tool install agateon` / `pipx install agateon`；`agateon serve`（前台）与 `agateon daemon start|stop|status`（Linux/WSL2 提供 `systemd --user` 模板，macOS 提供 `launchd` plist 模板）。
- **目录与升级**：遵守 NFR-01、NFR-02 与 NFR-03（标准目录、`0600` 权限、幂等迁移与自动备份）。

---

## 7. 双向需求追溯矩阵与工程验证计划

下表确保 **`PRODUCT-BASELINE.md` 的每一项产品需求都有明确模块、数据与验证落点（零遗漏）**，同时 **本方案中每个模块与每张表都能反溯到产品需求（零多余设计）**：

| 需求编号 | 蓝图来源 | 负责模块 | 端口 / 持久化落点 | 里程碑 | 工程验收方式 |
| --- | --- | --- | --- | --- | --- |
| **FR-01** | 蓝图 §1.2, §1.5, §4.1 | `domain`, `control` | `goals`, `outcome_contracts` | M1→M3 | 三类条款来源与缺工具不伪造（M1）；`Fast-Path` 确定性隐式契约、0 调用税双轨与 `NFR-06` 门禁测试（M3） |
| **FR-02** | 蓝图 §1.3, §2.1–2.2 | `plugins`, `adapters` | `HarnessAdapter` + `BrainProvider` | M1→M4 | OpenCode 实测（M1）；DSH 与档位防假旋钮测试（M2）；`harness_session_id` 续跑（M3）；Claude/Codex（M4） |
| **FR-03** | 蓝图 §3.1–3.2, §3.4 | `control`, `storage` | `workspaces`, `profiles`, `plan_revisions`, `work_units` | M1→M3 | 6 要素 `Profile` DAG 与动态重排（M2）；`Workspace` 跨 Goal 写互斥锁与指针化上下文装配（M3） |
| **FR-04** | 蓝图 §3.1, §3.3 | `control`, `adapters` | `skills` + `prepare_skills()` | M1→M2 | 无污染 `.agents/skills/` 注入与回写剥离（M1）；风险扫描与四态生命周期（M2） |
| **FR-05** | 蓝图 §5.1–5.2 | `isolation` | `WorkspaceIsolator` (`git_worktree`/`staged_cow`/`ro_input_output`) | M1→M3 | `.git` 禁写 + 非 Git 并发冲突检测（M1）；超大目录 `ro_input_output` `Plan Manifest` 落盘与 `auto_writeback: false` 试运行确认（M3） |
| **FR-06** | 蓝图 §5.1–5.2 | `isolation` | `SandboxBackend.probe()` + Egress/Auth Proxy | M1→M4 | 正反向 5 项越权内核拦截（M1 Linux/WSL2）；**沙箱外 LLM Egress/Auth Proxy 真断网实测（M3）**；macOS Seatbelt（M4） |
| **FR-07** | 蓝图 §5.2, §6.1 | `control`, `storage` | `action_grants`, `inbox_items` | M1→M3 | 本地 Mock 外部通道实测：并发原子扣减、撤销即拒（M1）；双向审批回调放行（M3） |
| **FR-08** | 蓝图 §6.1–6.2 | `control`, `adapters` | `CmdStream` + `events.seq` + `inbox_items` | M1→M3 | 模型目标扩张不打断（M2）；`steer_now` 原地升版契约、`idempotency_key` 确定性回执与休眠续跑（M3） |
| **FR-09** | 蓝图 §4.2 | `control`, `plugins` | `Verifier` + `assurance_records` | M1→M2 | 漏 `user_explicit` 绝不误判 `PASS` + Tier 2（M1）；可选 Tier 3 异源校验与 P0/P1 停止规则（M2） |
| **FR-10** | 蓝图 §3.4 | `control`, `storage` | `memory_entries` | M2 | 三层记忆写时 AUDN 冲突消解与跨 Harness 共享检索（M2） |
| **FR-11** | 蓝图 §6.3 | `storage` | `events(seq)`, `artifacts`, `inbox_items`, `Runner` | M1→M3 | 哈希链离线验真与可选 `usage`/`revision_count`（M1–M2）；单调 `seq` 游标与 SSE `Last-Event-ID` 续传（M3） |
| **FR-12** | 蓝图 §5.3, §7 | `cli`, `api`, `mcp`, `web` | REST `/api/v1/*`, SSE, CLI `--json`, MCP, 双向 Webhook, 单页 PWA | M1→M4 | CLI 核心子集（M1–M2）；API/SSE/MCP/双向审批 Webhook/极简单页焦点工作台（M3）；按自用反馈渐进扩展（M4） |
