# Agateon v1.0.0 架构定型与 Prototype 1 工程方案（实施定稿版）

> **基线依据**：`docs/v1/PRODUCT-BASELINE.md`（已冻结的 Draft v9 产品设计基线）。  
> **长期目标平台**：Linux / WSL2 / macOS，多 Harness（OpenCode / DSH / Claude Code / Codex）。  
> **Prototype 1 第一轮收敛锁定**：**Linux / WSL2 + OpenCode**（次选 DSH 留作 M2 第二家 Harness）；`DeterministicScriptHarness` 仅用于控制面自动化测试，**不可替代真实 OpenCode 端到端验收**。  
> **推进顺序**：安全隔离（正反向探针） → 授权门禁（`Pre-Action Gate`） → 真实 OpenCode 闭环 → 证据语义与 SHA-256 Receipt。

---

## 1. 冻结基线的五项工程校准（零概念扩张）

### 1.1 OS 沙箱探针可靠性（正反向对照 + 有效性检查）
绝不轻信 Harness 或平台文档“声称支持沙箱”，启动期在临时探针目录执行 **正反向 5 项实测**：
- **正向对照组（Positive Controls）**：沙箱内向授权隔离目录写文件必须成功；先在宿主机基线确认敏感探针文件存在且可读、环回/基准网络探针脚本本身无语法错误，避免把“环境本身故障或脚本报错”误判为“沙箱拦截成功”。
- **5 项反向越权实测（Negative Escape Tests）**：
  1. **原始工作区写拒绝**：沙箱内通过绝对路径、`../` 与符号链接尝试写原始工作区 → 内核返回 `EACCES`/`EROFS`/`ENOENT` 且原目录哈希零变化；
  2. **敏感凭证目录不可读**：屏蔽整个 `$HOME`（含 `~/.ssh`、`~/.aws`、`~/.gnupg`、`~/.config/agateon`）→ 沙箱内读取探针必须失败；
  3. **默认断网拦截**：未授权网络模式下建立外联 TCP/DNS → 内核/网络命名空间阻断；
  4. **子进程权限继承**：通过 `sh -c` 派生孙进程重复越权 → 必须完整继承沙箱约束；
  5. **异常退出与残留清理**：`SIGKILL` 强杀后进程组零孤儿残留、临时挂载/目录完全清理。
- **四态判定**：仅当 **全部正向对照通过 + 5/5 越权被内核真实拦截 + 强杀零残留** 时才判定 **`PASS`**；部分缺失为 **`DEGRADED`**；启动异常或越权被突破为 **`FAIL`**；高风险任务或含脚本第三方 `Skill` 在非 `PASS` 环境下硬性 **`BLOCKED`**。

### 1.2 Harness 凭证隔离（登录凭证 vs 敏感凭证的诚实边界）
- **Prototype 1 落地策略**：沙箱内默认隐藏整个宿主机 `$HOME`，**仅按最小路径挂载当前 Harness 必需的认证文件/配置**（例如 OpenCode 所需的最小认证配置或环境变量），宿主机 `~/.ssh`、`~/.aws`、`~/.gnupg` 与控制面数据目录 `~/.config/agateon` 均不可见。
- **诚实边界**：能有效防止 Worker 偷读宿主机其他敏感凭证；但在不建重型外部认证代理的前提下，同一 Harness 进程仍能接触其自身正在使用的认证凭据。后续高敏场景可平滑演进为沙箱外本地 Auth Proxy。

### 1.3 Git Worktree 安全边界（共享 `.git` 元数据保护）
`git worktree` 默认与主仓库共享 `.git/hooks/`、`.git/config` 与 `.git/refs/`。为杜绝 Worker 通过共享元数据破坏主仓库：
- 执行期在 OS 沙箱内将主仓库 `.git` 目录设为**只读或屏蔽**；Worker 仅在隔离 worktree 工作树内修改代码与跑测试，**禁止在沙箱内执行修改主仓元数据的 Git 写操作**；
- 所有 `git diff`、建分支、提交与受控合并回写，统一在验证通过后由 Agateon 控制面在沙箱外执行，并在回写前校验主仓无意外变动。

### 1.4 `Pre-Action Gate` 与不可伪造分级授权（`ActionGrant`）
- **三类动作**：① 预授权有界操作（在 `AutonomyPolicy` / 有效 `ActionGrant` 内零打扰自主执行）；② 超预期操作（目标扩张归档为 `Follow-up Proposal` 不打断主线，超预算/路径越界转 `Human Inbox`）；③ 未授权高风险/不可逆外部写操作（经 `Pre-Action Gate` 物理拦截）。
- **不可伪造与原子扣减**：`ActionGrant` 使用控制面进程签发的高熵随机令牌（HMAC-SHA256 校验），Worker 无法伪造或篡改 `scope/budget`；预算扣减采用 SQLite 单条原子条件 `UPDATE`（同步校验未撤销、未过期与剩余额度），杜绝并发超扣；撤销后新调用立即拒绝并记审计链。
- **Prototype 1 通道验证**：第一轮通过**本地 Mock 外部服务**（模拟发消息/写外部状态）端到端验证未授权拦截、授权放行、超预算拦截与撤销拦截，不提前建设庞大外部代理平台。

### 1.5 分级验证的证据语义与 `OutcomeContract` 修订语义
- **证据 4 字段**：每条 `Evidence` 严格记录 `executed`（是否实际运行）、`scope_covered`（映射到 `OutcomeContract.clauses[]` 的 ID）、`claims_proven`（客观证明了什么）、`uncovered_gaps`（尚未被证据覆盖的目标条款）。严禁把单测通过或格式正确直接等同于 Goal 达成。
- **Tier 2 聚焦缺口 + 高风险抽查**：单 Harness 隔离上下文复核以 `uncovered_gaps` 为主战场，同时保留对**高风险 `user_explicit` 条款与关键 Tier 1 证据**（如检查测试是否为无效空壳断言）的轻量抽查。
- **`OutcomeContract` 版本语义**：对执行模型与 Replanner **只读不可变**；仅当人类显式介入（确认 `unconfirmed_assumption`、`steer_now` 改需求或明确放宽条款）时生成带 `parent_hash` 的新版本 `v2`。

---

## 2. 六边形分层架构与轻量插件扩展策略（吸收 Cordis 精华、拒绝重型 IoC）

### 2.1 对 Cordis 插件化思想的理性取舍
- **吸收什么**：清晰可扩展的 5 类核心端口（`HarnessAdapter`、`SandboxBackend`、`WorkspaceIsolator`、`Verifier`、`StoragePort`），通过标准 Python `typing.Protocol` + 轻量 `ExtensionRegistry`（支持 `importlib.metadata.entry_points` 发现与显式 `startup/teardown` 生命周期）注册，彻底消除 `if harness == ...` 硬编码蔓延。
- **拒绝什么**：不引入动态 IoC 容器、运行时热重载插件虚拟机或私有插件 DSL。安全关键的控制面治理逻辑（`OutcomeContract`、`Pre-Action Gate`、哈希链账本、分级验收裁决）必须保持静态可审、显式清晰、零魔法。

### 2.2 模块布局与严格单向无环依赖

```text
src/agateon/
├── domain/             # 纯净的 9 个一等领域模型与不可变值对象（零 I/O、零外部依赖）
├── plugins/            # 5 类核心端口 Protocol + 轻量 ExtensionRegistry（支持 entry_points）
├── storage/            # SQLite WAL、Schema 迁移、SHA-256 哈希链账本与离线验真
├── isolation/          # OS 沙箱后端（Linux bwrap/unshare、预留 macOS Seatbelt）、5 项正反向探针、工作区隔离器
├── adapters/           # 薄 Harness 适配器（OpenCode、测试桩 ScriptHarness、后续 DSH/Claude/Codex）与 CmdStream IR
├── control/            # 确定性控制面（contract、gate、assurance、flow、skills、memory）
├── cli/                # 一等 CLI (`agateon ... --json`)
├── api/                # M3: FastAPI /api/v1/* + OpenAPI 3.1 + SSE
└── mcp/                # M3: 极薄 MCP 封装层
```

**强制依赖方向（严禁循环引用）**：
`domain` ← `plugins` / `storage` ← `isolation` / `adapters` ← `control` ← `cli` / `api` / `mcp`；同级层 `isolation/` 与 `adapters/` 严禁互相导入（统一由 `control/` 通过 `plugins/` 协议编排），所有 SQLite 原子写操作收敛在 `storage/`；标准 `entry_points` 扩展组为 `agateon.adapters`、`agateon.sandboxes`、`agateon.isolators`、`agateon.verifiers`

---

## 3. Prototype 1（M1）四步实施顺序与验收证据

1. **Step 1 — 安全隔离与正反向探针（Linux / WSL2）**：
   - 交付 `domain/` 核心类型、`plugins/` 轻量协议注册表、`isolation/sandbox.py`、`isolation/probe.py`、`isolation/workspace.py`；
   - **验收证据**：正向对照 100% 通过 + 5/5 越权实测被内核阻断 + Git Worktree 无法篡改主仓 `.git` + 非 Git 暂存副本在原目录并发修改时触发冲突保护。
2. **Step 2 — `Pre-Action Gate` 与不可伪造原子授权**：
   - 交付 `storage/ledger.py`、`control/gate.py` 与本地 Mock 外部服务测试；
   - **验收证据**：未授权/伪造令牌/超预算/已撤销调用 100% 被拒，预授权额度内零打扰放行，并发扣减零超额，全流程写入 SHA-256 哈希链。
3. **Step 3 — 真实 OpenCode 垂直切片（单 Harness 闭环）**：
   - 交付 `plugins/` 适配器协议、`adapters/opencode.py`、`control/skills.py`（无污染 `.agents/skills/` 注入与回写剥离）；
   - **验收证据**：在真实 Linux/WSL2 环境下使用真实 `opencode` 跑通 Git 与非 Git 各 1 条完整任务，并实测记录冷启动耗时、JSON 解析稳定性与凭证最小挂载边界。
4. **Step 4 — 证据缺口验证与 `Verifiable Receipt`**：
   - 交付 `control/contract.py`、`control/assurance.py` 与 `cli/` 验真命令；
   - **验收证据**：“单测通过但漏掉 1 条 `user_explicit` 条款”绝不误判为 `PASS`，Tier 2 检出缺口并驱动补救闭环，导出 `Verifiable Receipt` 通过离线哈希链验真。
