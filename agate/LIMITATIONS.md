# 设计边界与信任模型（Design Boundaries & Trust Model）

> 本文档说明 Agateon 的**确定性工程边界**——哪些保证由控制面机械执行，哪些责任仍归属使用者与宿主环境。
> 清晰的边界本身是工程可信度的一部分，帮助你把 Agateon 用在最合适的场景，而不是误当成万能沙箱。

## 一、控制面运行时机械保证什么

在控制面运行时（`agate-rt.py` / HTTP API / MCP / Web UI）下，以下能力由本地确定性代码强制执行，不依赖 LLM 自觉：

- **事务化状态与幂等**：所有 `Task`、`WorkUnit`、`Dispatch`、`AssuranceRecord` 与 `Event` 在 SQLite WAL 单事务落盘；先落 intent 再派发外部进程，中断后通过 5 路 `UNKNOWN` 收敛恢复，不重复触发副作用。
- **机械隔离与越权拦截**：`software-task`（及含该成分的组合 Profile）在独立 detached Git Worktree 中运行，验证前做机械变更集扫描，越界修改不会静默合回主工作区。
- **独立验证与候选隔离**：`DeterministicVerifier` 在 Worker 上下文之外用非 shell `argv` 执行验证命令并核验产物 SHA-256；启用 `IndependentSemanticReviewer` 时，代码层强制禁止同一 candidate 自审（`ReviewerIndependenceError`）。
- **人工介入兜底**：范围越界、工作区冲突、无证据支撑的 `Claim` 或 `NEEDS_HUMAN_DECISION` 统一收敛到 `HumanAttentionQueue`，由人显式裁决 `APPROVE` / `REJECT` / `RETRY`。

## 二、确定性设计边界（采用前应知晓）

### 1. 验证可信度的上限取决于验收契约与测试质量
控制面可以机械保证“验证命令确实在隔离环境里跑过、产出哈希一致、文件范围未越界”，但无法替你补齐缺失的业务断言。若 `VerifySpec` 过松或测试用例本身存在盲区，验证通过只代表“满足了已声明的标准”。
**工程实践**：高风险变更（数据迁移、权限、资金逻辑）应声明明确的 `VerifySpec` 与 `Claim`，必要时开启 `--semantic-review` 并在 Human Attention Queue 保留人工终审。

### 2. 独立语义复核的当前边界（内置核验器 + 可插拔 LLM 接口）
`IndependentSemanticReviewer` 已在代码层强制隔离 Worker 与 Reviewer 候选 ID（同 ID 抛 `ReviewerIndependenceError`），内置基于产物与 `.agate-claims.json` 的确定性证据/Claim 核验器，并预留可插拔 `backend_fn`（`SemanticBackendCallable`）接口；但 `agate-rt.py --semantic-review` 目前**尚未内置**自动调用外部 LLM API 或独立 Reviewer CLI 的默认后端。
**工程实践**：需要真正异源 LLM 语义复核时，通过 Python 侧注入 `backend_fn` 调用异源模型，或在 Human Attention Queue 结合跨模型候选人工终审。

### 3. 本地单机控制面，非多租户分布式沙箱
Agateon 采用本地 SQLite WAL + 本机子进程 / Git Worktree 隔离，刻意不做外部数据库、常驻守护进程或重型编排集群，换取零运维与单机可审计。它**不是**操作系统级强安全沙箱，也不内置多租户权限控制（RBAC）。
**工程实践**：若需运行完全不受信任的代码或命令，请在外部容器、VM 或受限环境中运行 Agateon。

### 4. 运行环境依赖边界
- **控制面运行时**：需要 Python 3.8+ 与 `pyyaml`（内置 SQLite 随 Python 标准库提供）。
- **Git 要求按 Profile 区分**：`software-task`（`isolation_mode: git_worktree`）及 git hooks 需要 Git 仓库；`general-task` 与 `research-evidence`（`isolation_mode: workspace`）可在**非 Git 目录**直接运行。
- **外部 Harness 可观测性**：`CmdStreamObserver` 依赖各平台会话/输出格式；对不输出结构化进度的第三方闭源 CLI，进程内部推理细节仍受宿主工具暴露能力限制。

### 5. 视觉 / UI 验收依赖宿主截图能力
Agateon 本身不内置浏览器引擎或截图驱动。涉及页面视觉与交互验收时，需由宿主 Agent 平台或测试脚本提供截图/渲染证据；无截图能力时退化为结构化测试 + 人工复核。

## 三、经典纯 Markdown 兼容模式（P0–P8）的额外边界

仅当你**不使用** `agate-rt.py` 控制面、而是沿用旧版纯 Markdown 阶段卡片（`WORKFLOW.md`）与 git hooks 时，适用以下固有边界：

- **编排 Agent 裁量权风险**：在纯文档模式下，阶段裁剪与自写阶段文档（P1/P2/P6/P7）的最终裁决权集中在编排 Agent；虽有 `check-gate.py`、`P6.5` 独立 Judge、`check-events.py` 哈希链与 `[PROD_TOUCHED]` 强信号兜底，但仍受限于“主 Agent 遇到困难时倾向于自行解决”的行为模式。
- **本地 hook 可被 `--no-verify` 绕过**：未开启远端 CI（`gate-backstop` / `agate-ci-verify.py`）时，`git commit --no-verify` 可跳过本地 pre-commit 检查；开启远端 CI 回放可兜底复核提交判定，但回放验证的是“判定过程可复算”，不能防范刻意伪造日志与账本的恶意行为。
