# Agateon v1.0.0 系统需求规格与总体技术方案（System Tech Spec · 定向校准版）

> **文档性质**：面向全项目组（人类创始人 + Gemini / OpenCode / DSH 等多 Harness 协同节点）的**全景工程定型文档**。  
> **上游基线**：严格以已冻结的 `docs/v1/PRODUCT-BASELINE.md` 为准（固定 9 个一等核心概念，零扩张、零重型中间件）。  
> **本轮定向校准**：修正 CSCI 六分系统依赖反转关系（明确组合根与端口依赖）、诚实划定 M1 安全边界与已知外联缺口、补齐 9 核心概念（含 `Artifact` 与 `Runner` 归属）与 SQLite 表的精确映射。

---

## 1. 系统总体架构、分系统（CSCI）划分与依赖方向

Agateon v1.0.0 采用**单进程六边形分层（Ports & Adapters）架构**，划分为 **6 个分系统（CSCI）**。依赖方向严格遵循**依赖倒置与单向无环**：`control/` 只依赖 `domain/` 与 `plugins/` 抽象端口，基础设施实现（`isolation/`、`adapters/`、`storage/`）只实现端口且互不导入，具体实现由 `cli/` 或 `api/` 启动时的极薄组合根（Composition Root）注入：

```text
  [ CSCI-6: 多端交互与组合根 ]   cli/   api/ (FastAPI+SSE)   mcp/   web/ (Vue3 PWA)
         │  (1. 业务调用：仅调用 CSCI-2 公开接口)
         │  (2. 启动装配：极薄 bootstrap 将 CSCI-3/4/5 具体实现注册到 CSCI-1 Registry)
         ▼
  [ CSCI-2: 确定性控制面编排 ]   control/ (contract, gate, assurance, flow, skills, memory)
         │  (仅依赖 CSCI-1 领域模型与端口 Protocol，不直接 import 具体基础设施实现)
         ▼
  [ CSCI-1: 领域内核与端口契约 ]  domain/ (9 概念纯值对象，零 I/O) + plugins/ (Port Protocols & Registry)
         ▲                         ▲                         ▲
         │ (实现端口)              │ (实现端口)              │ (实现端口)
  [CSCI-3: 执行隔离]        [CSCI-4: Harness适配]     [CSCI-5: 存储与审计]
   isolation/                adapters/                 storage/
   (sandbox, probe,          (opencode, dsh,           (SQLite WAL, DDL,
    workspace)                claude, codex,            atomic Grant SQL,
                              cmdstream)                SHA-256 ledger)
  ※ CSCI-3 / CSCI-4 / CSCI-5 三者互不导入，且绝不反向承载业务决策
```

| 分系统（CSCI） | 实际代码目录 | 核心职责 | 严禁越界（红线） |
| --- | --- | --- | --- |
| **CSCI-1 领域内核与端口契约** | `src/agateon/domain/`<br>`src/agateon/plugins/` | 定义 9 个一等核心概念、条款来源枚举、四态裁决、Evidence 四字段；定义 5 类端口 Protocol（`SandboxBackend`、`WorkspaceIsolator`、`HarnessAdapter`、`Verifier`、`StoragePort`）与支持 `entry_points` 的轻量 `ExtensionRegistry` | 零 I/O、零 SQLite、零 subprocess；不引入重型 IoC/热重载框架 |
| **CSCI-2 确定性控制面编排** | `src/agateon/control/` | 意图固化与 `OutcomeContract` 版本化、`Profile` 任务流调度、4 类变更边界、`Pre-Action Gate`、`Skill` 生命周期与无污染装配、分级验证编排、三层 AUDN 记忆 | **只依赖 CSCI-1 端口**，不直接导入 `opencode.py`、`bwrap` 或底层 SQLite 驱动 |
| **CSCI-3 执行期安全隔离** | `src/agateon/isolation/` | Linux/macOS OS 沙箱封装、正反向 5 项运行时越权探针、`GitWorktreeIsolator`（`.git` 保护）、`StagedWorkspaceIsolator`（CoW + 回写冲突检测）、`RO-Input+Output` | 仅实现 CSCI-1 隔离端口；严禁导入 `adapters/`、`storage/` 或承载业务审批决策 |
| **CSCI-4 Harness 适配与观测** | `src/agateon/adapters/` | 能力自探测（Capability Probing）、CLI 调用与结构化解析（OpenCode / DSH / Claude Code / Codex）、CmdStream IR 存活/逻辑空转检测 | 仅实现 CSCI-1 适配端口；严禁导入 `isolation/` 或 `storage/`；`script_harness.py` 仅作控制面自动化测试桩 |
| **CSCI-5 存储与不可篡改审计** | `src/agateon/storage/` | SQLite WAL 初始化与幂等迁移、原子 `ActionGrant` 预算扣减、SHA-256 哈希链账本、离线验真 | 仅实现 CSCI-1 存储端口；不含业务状态机决策；仅写 `AGATEON_HOME` / 标准数据目录 |
| **CSCI-6 多端交互与组合根** | `src/agateon/cli/`<br>`src/agateon/api/`<br>`src/agateon/mcp/`<br>`web/` | 极薄启动装配（将 CSCI-3/4/5 注册进 `ExtensionRegistry` 注入 CSCI-2）；提供 CLI（`--json`）、FastAPI `/api/v1/*` + SSE、极薄 MCP、Vue 3 PWA | 业务请求全部经由 CSCI-2 公开接口；零后端拼装 HTML；不做重型代码 Diff IDE |

---

## 2. 需求规格与三个端到端使用剧本

### 2.1 非功能性硬规格（NFR）
- **安装与启动**：单命令安装（`uv tool install agateon` / `pipx`），零额外 LLM API Key 配置，只装 1 家空白 Harness 即可开箱使用。
- **零污染**：绝不向用户项目目录写入隐藏状态文件；临时注入的 `.agents/skills/` 在回写原目录前 100% 自动剥离。
- **安全性**：启动期 5 项正反向 OS 沙箱实测；默认监听 `127.0.0.1`；非回环监听强制鉴权；配置文件权限 `0600`。
- **可恢复性**：控制面异常重启后能从 SQLite WAL 恢复未完成 `Goal`、识别孤儿进程并安全清理隔离区。

### 2.2 端到端使用剧本（统一全组产品体感）

#### 剧本 A：软件工程任务（Git 仓库 + 单 Harness OpenCode）
1. **用户输入**：在 Omnibar 或 CLI 输入“给 `/work/app` 的登录接口加上限流保护，并补齐单测”（无需选 Profile）。
2. **意图固化与自动开跑**：控制面结合工作区知识生成 `OutcomeContract v1`（`user_explicit`: 登录接口限流 + 补单测；`model_derived`: 现有测试全绿 + `ruff` 通过；无高风险 `unconfirmed_assumption` → 零打扰直接启动）。
3. **隔离与执行**：匹配“软件功能迭代 Profile”展开任务流 → 创建 `GitWorktreeIsolator`（沙箱内主仓 `.git` 只读/禁写）→ 在 OS 沙箱内驱动 OpenCode 执行；途中发现无关旧模块报错，控制面按 4 类变更边界静默归档为 `Follow-up Proposal`，不弹窗打断。
4. **分级验证与交付**：Tier 1 跑单测与 lint 产出 4 字段 `Evidence`；针对 `uncovered_gaps` 或高风险条款，Tier 2 启动全新只读上下文 OpenCode 复核 → 全部通过后在沙箱外受控回写并生成精炼可读的 `Verifiable Receipt`。

#### 剧本 B：开放域非 Git 本地文件整理（CoW 暂存沙箱 + 回写冲突保护）
1. **用户输入**：“把 `/home/me/Documents/2026-invoices` 里的 120 份 PDF 发票按月份和报销类别重命名归档，并生成汇总 CSV。”
2. **能力自举与隔离执行**：缺失发票解析 Skill 时调研并整改 `pdf-invoice-extractor` `SKILL.md`（锁定哈希与权限），仅在 `StagedWorkspaceIsolator`（CoW 暂存副本）内无污染注入 `.agents/skills/`。
3. **冲突保护与回写**：原始目录全程受保护；若任务运行期间用户手动改了原目录文件，回写前基准哈希检测立即中止自动覆盖并转 `Human Inbox`；无冲突则剥离临时 Skill、受控回写并支持一键回滚。

#### 剧本 C：含外部不可逆副作用的任务（`Pre-Action Gate` 物理门禁）
1. **用户输入**：“整理本周 3 个供应商报价对比表，并把最终确认邮件发给采购主管王明。”
2. **前半段自主 + 后半段物理拦截**：比价、报告与邮件拟稿在预授权范围内自主完成；到达经控制面托管的“发送外部邮件”工具时，Worker 仅能提交结构化 `ActionProposal`（收件人、主题、正文预览、不可逆标记），被 `Pre-Action Gate` 物理拦截转入 `Human Inbox`。
3. **一次拍板收口**：用户在手机 PWA 确认批准（生成单次有效 HMAC `ActionGrant`）→ 控制面原子扣减预算执行发送 → 写哈希链并交付 `Verifiable Receipt`。

---

## 3. 安全边界诚实界定（OS Sandbox × Harness 凭证 × Pre-Action Gate）

为杜绝“把尚未实现的能力当成已具备”的虚假安全感，明确界定三者协同关系与 **M1 实际安全边界**：

### 3.1 三层机制的分工与互不替代关系
1. **OS Sandbox**：在内核/命名空间层限制文件系统读写路径、屏蔽无关宿主机 `$HOME` 敏感凭证目录、限制子进程继承与网络命名空间。**它不理解业务语义，但提供不可被 Shell 绕过的物理硬边界。**
2. **Harness 最小凭证挂载**：沙箱内隐藏整个宿主机 `$HOME`（`~/.ssh`、`~/.aws`、`~/.gnupg`、`~/.config/agateon`），仅最小化挂载当前 Harness 运行必需的认证文件/环境变量。
3. **`Pre-Action Gate`**：在模型之外对控制面注册/托管的外部写通道执行不可伪造 HMAC `ActionGrant` 校验、SQLite 原子预算扣减与撤销拦截。

### 3.2 M1（Prototype 1）实际能够保证 vs. 明确不能保证（已知安全缺口）

| 维度 | M1 实际能够保证（实测验证） | M1 明确不能保证（已知缺口，绝不夸大） | 后续补齐方向（不计入 M1 承诺） |
| --- | --- | --- | --- |
| **本地文件与主仓保护** | OS 沙箱硬拦截对原工作区、共享 `.git` 元数据与无关本地目录的写操作；非 Git 回写前检测并发冲突 | 若宿主机缺失 OS 沙箱能力，则降级为 `DEGRADED/BLOCKED`，无法提供内核级防绕过保护 | 补齐 macOS Seatbelt 与 Podman/Docker 容器兜底 |
| **宿主机敏感凭证** | 屏蔽 `~/.ssh`、`~/.aws`、`~/.gnupg`、`~/.config/agateon` 等无关敏感目录，Worker 不可见 | **同进程自身模型凭证可见**：OpenCode 进程本身仍能读取挂载给它自己的模型认证文件 | 高敏场景演进为沙箱外本地 Auth Proxy（M2+） |
| **外部副作用与出站网络** | ① 无网络需求的确定性校验器与脚本执行器运行在 `--unshare-net` 完全断网空间；② 经由 Agateon 控制面注册/代理的外部工具通道（M1 以本地 Mock 服务实测）100% 受 `Pre-Action Gate` 物理拦截 | **OpenCode 联网模式下的 Shell 任意外联缺口**：M1 尚未实现“仅放行 LLM API 域名的沙箱外 Egress Proxy”；当 OpenCode 需联网调模型且拥有自由 Shell 工具时，Worker 理论上可通过 `curl`/脚本绕过 `Pre-Action Gate` 发起未授权外联。因此在 M1 中，OpenCode 执行态的探针报告**如实标注 `net_isolated: false`（网络维度 `DEGRADED`）**，仅用于低/中风险本地任务验证 | M2+ 引入沙箱外仅放行 LLM API 域名的轻量 Egress Proxy，使 OpenCode 进程也能运行在断网命名空间内，彻底堵住 Shell 绕过外联缺口 |

---

## 4. 九个核心概念、工程支撑对象与数据模型精确对齐

严格以 `docs/v1/PRODUCT-BASELINE.md` 的 **9 个一等核心概念**为准，不扩张概念，明确其与 SQLite 表、运行时对象、交付对象的 1 对 1 归属（补齐此前遗漏的 `artifacts` 表，明确 `Runner` 归属）：

### 4.1 九个一等核心概念映射表

| # | 一等核心概念 | 归属与生命周期 | SQLite 表（`storage/`） | 运行时 / 交付映射 |
| --- | --- | --- | --- | --- |
| 1 | **`Goal`** | 聚合根；内含版本化 `OutcomeContract`（仅人类显式介入可升版）与 `AutonomyPolicy` | `goals`<br>`outcome_contracts` | `domain.Goal`、`domain.OutcomeContract` |
| 2 | **`Profile`** | 控制面 6 要素任务流与治理蓝图；经实战验收晋升沉淀 | `profiles` | `domain.Profile` |
| 3 | **`Skill`** | 给底层 Harness 用的 AAIF `SKILL.md` 执行装备；含来源、锁定版本/SHA-256、声明权限与四态生命周期（`candidate→experimental→verified→revoked`） | `skills` | `domain.SkillPackage`；按次无污染注入 `.agents/skills/`，回写前自动剥离 |
| 4 | **`PlanRevision`** | 挂在 `Goal` 下的活任务流 DAG 版本（`v1, v2...`）；已完成节点不可变 | `plan_revisions` | `domain.PlanRevision` |
| 5 | **`WorkUnit`** | 有界执行单元，绑定局部目标、上游 `Artifact` 输入、`ScopeGrant` 与局部校验 | `work_units` | `domain.WorkUnit` |
| 6 | **`Attempt`** | 某 `WorkUnit` 在指定 `Runner + Harness + Sandbox` 上的一次不可变执行尝试 | `attempts` | `domain.Attempt`（记录 `runner_id`、沙箱探针状态、注入 Skill 哈希、CmdStream 摘要） |
| 7 | **`Artifact`** | 开放域通用交付物（代码补丁、报告、PPT、视频、3D 模型、文件重整清单、外部回执、交付凭证等）；由 `Attempt` 或 `Goal` 产出，文件实体存于隔离区/输出目录/缓存，元数据与 SHA-256 持久化入库 | **`artifacts`**（`artifact_id PK, goal_id FK, unit_id, attempt_id, kind, media_type, path_or_uri, sha256, metadata_json, created_at`） | `domain.Artifact`；作为下游 `WorkUnit` 输入或最终交付物引用 |
| 8 | **`AssuranceRecord`** | 分 `work_unit` 与 `goal` 级的四态裁决记录，内嵌结构化 4 字段 `Evidence` 列表与 `uncovered_gaps` | `assurance_records` | `domain.AssuranceRecord`、`domain.Evidence` |
| 9 | **`MemoryEntry`** | 厂商中立三层本地可控记忆（用户偏好/情景、工作区知识、能力索引），写时 AUDN 消解 | `memory_entries` | `domain.MemoryEntry` |

### 4.2 必要的工程支撑对象（非新增核心业务概念）

| 工程支撑对象 | 职责定位与生命周期 | 持久化方式 |
| --- | --- | --- |
| **`Runner`** | 运行期执行节点注册表（描述某台机器提供哪些工作区、本机软件与 Harness 访问）；M1–M3 默认内置单机 `local` Runner（配置/内存对象，暂不建独立表），`attempts.runner_id` 引用它；M4+ 跨机扩展时再按需落表 | 内存注册表 / 配置文件 |
| **`ActionGrant` & `ActionProposal`** | `Goal.AutonomyPolicy` 下支撑 `Pre-Action Gate` 的安全授权与待审批提案支撑表（含 HMAC 令牌与原子扣减字段） | `action_grants`、`action_proposals` |
| **`Event`** | 追加式 SHA-256 哈希链审计日志（`prev_hash` / `event_hash`） | `events` |
| **`VerifiableReceipt` & `SandboxProbeReport`** | 派生的交付凭证与运行时诊断报告 JSON；`VerifiableReceipt` 导出后可同时登记为一条 `kind="receipt"` 的 `Artifact` | 导出 JSON 文件 / 关联 `artifacts` |

---

## 5. 内外部接口契约（ICD）

### 5.1 外部接口

| 接口面 | 协议与形态 | 核心端点 / 命令 | 落地里程碑 |
| --- | --- | --- | --- |
| **CLI** | `agateon <cmd> [--json]` | `probe`、`goal submit/status/steer/cancel`、`inbox list/approve/reject`、`receipt show/verify`、`serve` / `daemon` | M1（核心子集）→ M3（全集） |
| **HTTP REST + SSE** | FastAPI `/api/v1/*` + OpenAPI 3.1 + `Idempotency-Key` | `/goals`、`/goals/{id}/steer`、`/inbox`、`/inbox/{id}/decide`、`/events/stream`（SSE）、`/memory`、`/profiles`、`/skills`、`/system/probes` | M3 |
| **MCP / Webhook** | 极薄 MCP（5 工具）+ HMAC 签名低噪 Webhook | `submit_goal` / `get_goal_status` / `steer_goal` / `list_inbox` / `get_receipt`；仅推 `human_inbox_created` / `goal_completed` / `goal_blocked` | M3 |
| **Harness CLI** | 子进程 + JSON 流 + 退出码 | OpenCode（`opencode run --format json` + `.agents/skills/`）；后续 DSH / Claude Code / Codex | M1（OpenCode）→ M2（DSH）→ M4 |

### 5.2 内部端口 Protocol（`src/agateon/plugins/`）与 4 个关键 JSON 字段

`src/agateon/plugins/` 定义 5 个无 I/O 端口 Protocol 及 `ExtensionRegistry`（`entry_points`：`agateon.adapters`、`agateon.sandboxes`、`agateon.isolators`、`agateon.verifiers`）：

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

## 6. 用户界面与部署运维定型（M3 落地依据）

- **Web 桌面 + 手机 PWA**：**Vue 3 + Vite + TypeScript**，构建后静态资源内嵌进 Python wheel 由 FastAPI 单进程托管（零 Node 运行时运维）。顶部常驻统一意图框（Omnibar），四视图（行动流 Focus Stream / 按工作区聚合的水平泳道时间轴 Project Flows / 能力与记忆库 / 环境与配置），手机端底部 4-Tab，4 类标准化 `Human Inbox` 决策卡片，低噪 Webhook/Web Push 通知。
- **单机部署与运维**：`uv tool install agateon` / `pipx` 单包安装；`agateon serve` / `daemon`（`systemd --user` / `launchd`）；零侵入目录（`~/.config/agateon/` `0600`、`~/.local/share/agateon/agateon.db`、`AGATEON_HOME` 重定向）；启动时幂等迁移且升级前自动备份；默认 `127.0.0.1`，非回环强制 Token/`HttpOnly` Session，外网交 Tailscale / 反代。

---

## 7. 决策确定性盘点（已确定 vs. 仍需 Prototype 1 实测验证）

| 类别 | 具体项 | 说明 |
| --- | --- | --- |
| **已确定（不再反复讨论，直接进 M1 实施）** | ① 6 分系统（CSCI）依赖倒置方向与组合根装配；② 9 个一等概念（含 `artifacts` 表）与工程支撑对象（`Runner`/`ActionGrant`/`Event`）边界；③ 5 类内部端口 Protocol 与 4 个核心 JSON 字段；④ M1 安全边界的诚实声明（文件/敏感 `$HOME`/`.git` 硬隔离 + 托管工具 `Pre-Action Gate` + 明确标注 OpenCode 联网外联缺口待 M2+ Egress Proxy 补齐）；⑤ Vue 3 PWA 内嵌单进程部署与标准目录规范 | 与现有 `src/agateon/` 目录和 `PRODUCT-BASELINE.md` 零矛盾，可直接作为 M1 编码依据 |
| **仍需 Prototype 1 实测验证** | ① Linux/WSL2 真实环境下 `bwrap` vs `unshare` 封装对 5 项正反向越权探针的实跑表现与耗时；② 真实 **OpenCode** 在屏蔽 `$HOME` 后最小必需挂载的认证路径、冷启动耗时与 `--format json` 稳定性；③ 免费模型在 Tier 2 隔离上下文复核下的 JSON 遵循率与漏条款检出效果；④ 非 Git 暂存副本 CoW 性能与并发回写冲突的真实体验 | 通过 `G1` 的 `T001`–`T006` + `T999` 用真实运行证据拍板 |
