# Agateon

**运行在各类 AI Harness 之上的开放域、目标驱动、可验证智能控制面。**

[English (README.md)](README.md) · [产品设计基线（已冻结）](docs/v1/PRODUCT-BASELINE.md) · [系统技术方案（已冻结）](docs/v1/SYSTEM-TECH-SPEC.md) · [架构与 Prototype 1 方案](docs/v1/ARCHITECTURE-AND-PROTO1.md) · [里程碑台账](docs/v1/ROADMAP.md)

> **v1.0.0 彻底断代重构**：当前 `main` 分支为全新设计的 `v1.0.0` 代码库（**M0–M1** 已合入主干；**M2** 已完成全量 L2 闭环与红队门禁，待本地 L3 真机实测收口）。旧版 `v0.90.0` 已完整永久保留在 [`release/v0.90`](https://github.com/randomgitsrc/agateon/tree/release/v0.90) 分支与 [`v0.90.0`](https://github.com/randomgitsrc/agateon/releases/tag/v0.90.0) 发布标签中。

---

## 为什么要做 Agateon？

AI 时代，算力与执行力越来越便宜，**人类稀缺而昂贵的注意力才是真正的瓶颈**。

主流底层 Harness（Claude Code、OpenAI Codex、OpenCode、DeepSeek Harness）本身已经是极强的执行引擎，也原生具备 Git worktree、子代理、`SKILL.md`/MCP 加载与基础沙箱。但人们依然不敢放心把复杂任务交出去、不得不频繁盯过程和看代码 Diff，根因在于缺少一层**可信、可验证的控制面**：

- 你敢不敢放心走开，确信 Agent 不会越权改坏原始目录，也不会擅自触发不可逆外部操作？
- 你敢不敢相信“子任务全绿”真的满足了你的总目标，而不是模型悄悄放宽了验收标准？
- 如果你只装了一个空白 Harness，或者明天想换一家模型/工具，你的工作流、技能与项目记忆还在吗？

**Agateon 站在已有 Harness 之上**，把“靠人盯着才放心”变成**“把目标交出去，凭客观证据快速核验交付结果”**。

---

## 核心价值与清晰边界

### 四项核心能力
1. **以总 Goal 达成为终点的可验证交付**：用不可变 `OutcomeContract` 锚定总目标（显式区分 `user_explicit` 用户明确要求、`model_derived` 模型推导与 `unconfirmed_assumption` 待确认假设），按「任务风险 × 证据质量 × 成本」执行分级验证（`Tier 1` 外部确定性证据 → `Tier 2` 单 Harness 隔离上下文复核 → 可选 `Tier 3` 异源交叉复核），交付带本地 SHA-256 哈希链的 **精炼可读 `Verifiable Receipt`（交付凭证）**。
2. **`Profile` 驱动任务流，为空白 Harness 按需装配 `Skill`**：彻底分离 **`Profile`**（给 Agateon 控制面用的 6 要素任务流与治理蓝图）与 **`Skill`**（给底层 Harness 用的 AAIF 开放标准 `SKILL.md` 执行装备）。即使用户只有空白 Harness，Agateon 也能按需调研、整改与风险扫描，并无污染按次注入执行，验收通过后再分级沉淀。
3. **执行期真隔离与 `Pre-Action Gate` 门禁**：绝不把目录分离（`git worktree` / CoW 暂存副本）等同于安全边界；组合“工作区分离 + 启动期正反向实测的 OS/容器沙箱 + 保护共享 `.git` 元数据 + 不可伪造原子预算的 `ActionGrant` 与前置物理门禁”，守住原始文件与外部资源底线。
4. **厂商中立的本地记忆与极低人工监督成本**：用户偏好、工作区知识与经验证的 `Profile`/`Skill` 全部沉淀在本地 SQLite WAL 中（写时 AUDN 冲突消解），不锁死任何一家 AI 厂商；默认自主运转，非阻塞目标扩张静默归档为 `Follow-up Proposal`，仅高风险或高歧义决策进入极简 `Human Inbox`。

### 明确边界（不做什么）
- **只装 1 家 Harness 即可完整使用**：Harness-First 原则，不强制配置额外裸 LLM API Key。
- **优先驱动 Harness 原生能力，不重复造轮子**：底层已具备的 worktree、沙箱、结构化 JSON 输出与 `SKILL.md` 加载直接驱动；只在 Harness 覆盖不到之处（非 Git 暂存回写、共享 `.git` 防护、外部副作用门禁）由控制面补齐。
- **明确不做**：不做 LLM API 代理/模型网关、不做底层 Coding Harness、不做重型代码 Diff IDE、不做 IM 聊天通道网关、不做企业组织架构 ERP。

---

## 架构与目录结构

Agateon v1.0.0 采用 **Python 3.11+ 六边形分层（Ports & Adapters）`src/` 布局**，吸收 Cordis 插件化思想的精华——在 `src/agateon/plugins/` 提供极轻量、基于标准 `Protocol` 与 `entry_points` 的扩展注册表（支撑 Harness、OS 沙箱、隔离器与 Tier 1 校验器的干净扩展），同时拒绝重型 IoC 容器与热重载复杂度：

```text
agateon/
├── AGENTS.md                         # 多 Harness 协同开发极简入口索引
├── .agents/                          # 分布式多 Agent 自主研发基座（v7.0）
│   ├── PROTOCOL.md                   # 租约锁/CAS、dev/auto-dev、L1/L2/L3 与三平台适配器
│   ├── PLAYBOOK.md                   # 精简核心工程手册与门禁命令
│   ├── lock.json                     # 全局固定路径分布式锁（v2）
│   └── scripts/init.sh               # 快速环境自举与基线健康冒烟脚本
├── docs/v1/
│   ├── PRODUCT-BASELINE.md           # 已冻结的产品设计基线
│   ├── SYSTEM-TECH-SPEC.md           # 已冻结的系统需求规格与总体技术方案
│   ├── ARCHITECTURE-AND-PROTO1.md    # 架构定型与 Prototype 1 工程方案
│   └── ROADMAP.md                    # M0–M4 轻量里程碑与已冻结决策台账
├── src/agateon/
│   ├── domain/                       # 纯净的 9 个一等领域模型（零 I/O 依赖）
│   ├── plugins/                      # 轻量扩展 Protocol 与注册表（支持 entry_points 发现）
│   ├── storage/                      # SQLite WAL、Schema 迁移与 SHA-256 哈希链账本
│   ├── isolation/                    # OS 沙箱封装、5 项正反向越权探针、工作区隔离器
│   ├── adapters/                     # 薄 Harness 适配器（OpenCode、DSH，后续 Claude/Codex）与 CmdStream
│   ├── control/                      # 确定性控制面（Profile、Planner、Contract、Gate、Assurance、Flow、Skills、Memory）
│   ├── cli/                          # 一等 CLI（`agateon ... --json`）
│   ├── api/                          # M3：FastAPI `/api/v1/*` + OpenAPI 3.1 + SSE
│   └── mcp/                          # M3：极薄 MCP 封装层
├── web/                              # M3：纯 API 驱动的桌面 + 手机 PWA 工作台
└── tests/
    ├── unit/                         # 快速确定性单元测试
    ├── security/                     # 真实 OS 沙箱正反向越权与 Pre-Action Gate 测试
    └── integration/                  # Git、非 Git 与真实 Harness 端到端垂直切片测试
```

**严格依赖倒置（由全仓 AST 守卫在 CI 强制校验）**：`control/` 仅依赖 `domain/` 与 `plugins/` 抽象端口；`storage/`、`isolation/`、`adapters/` 仅实现端口且三者互不导入；由 `cli/`（及 M3 `api/`）作为组合根完成装配。

---

## 当前进展与快速自检

采用小步快跑、每步可实跑验证的里程碑推进：
- **M0（已完成）**：全新断代目录结构、冻结基线文档、`.agents/` 分布式研发基座与 CI。
- **M1（已完成 · Prototype 1）**：Linux/WSL2 OS 沙箱（`bwrap` / `unshare`）与正反向 5 项越权探针 → `Pre-Action Gate` 门禁 → 真实 **OpenCode** 单 Harness 垂直切片（Git 与非 Git L3 实测通过）→ 证据缺口验证与离线 SHA-256 `Verifiable Receipt`。
- **M2（L2 已闭环，待 L3 真机验收）**：6 要素 `Profile` DAG 与写资源冲突调度、动态 `PlanRevision` 重排与四类变更边界、`SKILL.md` 静态扫描整改与四态生命周期、三层本地 AUDN 记忆库、**DSH** 薄适配器与 CmdStream IR、可选 `Tier 3` 异源交叉复核与单 Harness 降级边界、以及 `agateon profile/skill/memory/run-flow --json`。
- **M3–M4**：本地零信任 Egress/Auth Proxy + API-First 极简单页工作台与 MCP（M3）→ macOS/Claude/Codex 适配与 `v1.0.0` 发布（M4）。

```bash
# 运行快速基线健康检查（Python 3.11+、ruff、非真实 Harness pytest）
./.agents/scripts/init.sh

# 一等 CLI 命令（均支持 --json）
agateon probe --json
agateon profile list --db <db> --json
agateon skill list --db <db> --json
agateon memory list --db <db> --json
agateon run-flow --workspace <dir> --db <db> --receipt <receipt.json> --profile-file <profile.json> --json
agateon verify-receipt --receipt <receipt.json> --db <db> --json
```

## 开源许可

详见 [LICENSE](LICENSE)。
