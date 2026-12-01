# TAG0052：Agateon v0.9.0 M1 Runtime 垂直切片可执行任务书与技术契约

> **任务编号**：`TAG0052-runtime-vertical-slice`  
> **立项日期**：2026-12-01 · **核验基线**：`origin/main` @ `67b40481`（`v0.83.4`）  
> **目标里程碑**：`v0.9.0` 四联冲刺 **第 1/4 批（M1 垂直切片）**——后续由 `TAG0053`（M2 自主履约闭环）、`TAG0054`（M3 多 Harness/DSH + 本地 API/MCP/UI）、`TAG0055`（M4 历史只读导入与发版收口）连续承接至 `v0.9.0` 完整预期状态（内部规划，遵守 `RM-AG0108`，不对外预告发布日期）  
> **关联 Roadmap**：`RM-AG0114`（载体与驱动解耦）、`RM-AG0115`（阶段图数据化 / Profile 化）  
> **任务状态**：`P0`（已按 `agate-task-init.py` 建档并完成独立评审修订，可直接派发进入 `P1`–`P4` 实施）

---

## 一、任务定位与实施范围

本任务将已收敛的 Agateon v0.9.0 架构方向转化为**第一个可实施、可验证的 M1 Runtime 垂直切片**，在 `agate/` 内建立确定性 Python + SQLite 运行时内核，通过统一 CLI 跑通单任务全闭环：

```text
create → plan → dispatch → verify → resume → export-ledger
```

### 1.1 M1 必达目标（In-Scope）

1. 创建 `Task`，结构化持久化 `Intent` 与 `Outcome`（禁止退化为不可解析的自然语言块）。
2. 加载并绑定 1 个内置版本化 `ProfileSpec`（含固定候选列表 `primary` / `fallback`）。
3. 创建 1 个 `WorkUnit`，明确目标、授权路径范围、预期产物与确定性验证规约。
4. 生成并冻结 `Dispatch Contract`（记录 Schema 版本、Profile 版本与内容 SHA-256、策略版本、Context View 路径与 Hash）。
5. 生成 Agent 可读的 Markdown `Context View` 文件。
6. 通过 `ExecutionAdapter` 在独立 Git Worktree（或等效隔离目录）执行任务：M1 同时实现 `MockHarnessAdapter`（故障注入/恢复测试）与 `SubprocessCliAdapter`（至少验证一种真实无头 CLI 子进程）。
7. 收集执行结果与产物，由 Runtime 机械核对变更集范围（含脏工作区基线、删除/重命名/未跟踪/符号链接/忽略文件/大小写规范化）后方可执行集成导入。
8. 在独立进程运行确定性 `Verifier`，产出四态 `AssuranceRecord`（`PASS` / `FAIL` / `UNKNOWN` / `NEEDS_HUMAN_DECISION`），禁止 Worker 自报完成。
9. 支持强杀重启后的崩溃恢复、幂等对账与五类 `UNKNOWN` 差异化恢复策略。
10. 支持单候选 429/冷却、限流分层识别与基础设施错误自动回落（业务失败严禁触发换候选重派）。
11. 确定性导出只读哈希链 `gate-events.jsonl`，并直接通过既有 `agate/scripts/check-events.py` 校验。

### 1.2 显式 Non-Goals（M1 严禁偷渡）

以下能力明确排除在 `TAG0052` 之外，发现相关需求仅登记为独立条目，不得扩大当前任务范围：

- Web UI、HTTP API、MCP Server、云端 Portal；
- 多 `WorkUnit` DAG 调度、多 `Profile` 组合与冲突求解器；
- `dispatch-tiers.yaml` 完整动态解析（M2 接入）；
- DSH Adapter / `dsh acp` / DSH 原生 Cordis 插件（M2/M3 接入）；
- 广义独立 LLM 语义 Judge（M2 接入）；
- 完整长期记忆系统、分布式 Runtime / PostgreSQL / 消息队列；
- 重写既有 `P0–P8` 流程或修改既有 `agate/scripts/check-*.py`、`agate/rules/phases.yaml`、冻结的 `TAG0050` 契约快照（`level-1.yaml` / `level-2.yaml`）；
- 引入除 Python stdlib（含 `sqlite3`）与 `pyyaml` 以外的任何运行期第三方依赖。

### 1.3 与 `v0.83.x` 止血批的解耦纪律

以下四项历史实测缺陷**独立走 hotfix PR 处理，严禁混入 `TAG0052`**：

1. `agate/scripts/check-changelog.py`（`RM-AG0120`）：中文全角右边界匹配缺陷；
2. `agate/scripts/agate-debt-check.py`：无 ` ```yaml ` 围栏债务节静默漏检；
3. `agate/scripts/check-judge-verdict.py`：`_verdict_hash()` 全文哈希导致格式微调虚增轮次；
4. `agate/assets/templates/dsh/agent.cordis.yml`：`tool-subagent` 缺少 `modelSelection: true`。

`TAG0052` 的设计、契约与测试规划可与止血批并行推进；止血批合并后，`TAG0052` rebase 到最新 `main` 固定开发基线。

---

## 二、独立评审意见逐项处置表

| # | 评审议题 / Open 问题 | 处置 | 落地条款与工程约束 |
|---|---|---|---|
| **R1** | Python 最低版本：保 `py38` 还是升 `py310`？ | **AGREE** | 保持 **Python 3.8 语法兼容**，不在本任务顺带升级全仓最低版本。明确区分 Ruff `target-version = "py38"`、项目运行兼容目标与 CI Python 3.10 矩阵——不得将 Python 3.10 CI 通过视为 Python 3.8 已运行验证。 |
| **R2** | Single-Writer 与 Worker 执行隔离粒度（`git status` 快照 vs Worktree） | **AGREE** | 拆分**状态权 / 执行权 / 集成权**三边界；M1 采用**独立 Git Worktree**（或等效隔离目录），弃用“仅凭派发前后 `git status` 快照”方案。明确声明 Worktree 是工作区隔离而非 OS 级安全沙箱，并在变更集核对中覆盖脏工作区、删除/重命名、未跟踪、符号链接、忽略文件及 Windows 大小写/路径规范化。 |
| **R3** | `v0.83.x` 止血批与 `TAG0052` 排期关系 | **AGREE** | 彻底解耦：四项止血缺陷独立 hotfix PR 合并，不混入 `TAG0052`；设计和测试准备并行推进，止血批合并后固定基线。 |
| **R4** | M1 Assurance 边界（确定性 Verifier vs 广义 LLM Judge） | **AGREE** | M1 仅实现确定性 Verifier（命令真实执行、退出码、产物存在、范围合规、Verifier 自身异常检测）与四态结论；广义 LLM 语义复核明确延至 M2。 |
| **R5** | 核心实体收敛（6 实体 vs 5 持久化实体 + 1 配置契约） | **REVISE** | 修正原任务书分类：`Task`、`WorkUnit`、`Dispatch`（合并单次执行记录）、`AssuranceRecord`（内含结构化 `Evidence`）、`Event` 为 **5 个持久化实体**；`ProfileSpec` 为**版本化配置契约**，不计入核心持久化实体。 |
| **R6** | Dispatch Contract 历史不可变与版本冻结 | **AGREE** | 新增强制字段：`contract_schema_version`、`profile_id`、`profile_version`、`profile_content_sha256`、`policy_version`、`context_view_path`、`context_view_sha256`；继承 `TAG0050` LF 归一 SHA-256 冻结规范，确保后续修改 Profile 不影响历史 Dispatch 语义。 |
| **R7** | Profile 与限流/冷却分层语义 | **AGREE** | M1 单 Profile 内声明固定候选列表（如 `primary` / `fallback`），区分**单模型 429/cooldown**、**Harness 整体不可用**、**账户/配额耗尽**三类信号；仅基础设施类失败允许按上限回落，业务验证 `FAIL` 绝不换候选。 |
| **R8** | `UNKNOWN` 恢复语义分流 | **AGREE** | 为五类 `UNKNOWN` 原因定义差异化恢复动作（对账/查询取消/回收重验/禁盲试转人工/只重跑 Verifier），严禁归入统一重试循环。 |
| **R9** | `TPV0107` 反向验收与真实 CLI 强制验证 | **AGREE** | 纳入 `TPV0107` 历史缺陷映射表；明确 `MockHarnessAdapter` 不能替代真实 CLI，M1 必须跑通至少 1 种真实无头 CLI 子进程受控任务。 |
| **R10** | BDD 覆盖扩展（补齐 BDD-8 至 BDD-11） | **AGREE** | 在原 BDD-1–7 基础上补齐 BDD-8（脏工作区隔离）、BDD-9（路径/符号链接/大小写边界）、BDD-10（失败恢复分流）、BDD-11（历史 Contract 完整重现），全部要求自动化可执行测试。 |
| **R11** | `draft-0.2` 仓库库存事实更正 | **AGREE** | 修正为实测基线：`agate-workspace/tasks/` 共 **44** 目录、`agate/tests/unit/` 共 **162** `test_*.py`、`gate-events.jsonl` 共 **473** 条事件（`dispatch_route=0`）。 |
| **R12** | 广义 LLM Judge、多 Profile 组合、DSH 插件 | **DEFER** | 明确推迟至 M2 / M3，严禁在 `TAG0052` 内提前实现。 |

---

## 三、M1 核心数据契约与 SQLite Schema

### 3.1 实体边界（5 持久化实体 + 1 配置契约）

| 名称 | 分类 | M1 职责与结构边界 |
|---|---|---|
| `Task` | 持久化实体 | 人类级履约单元；内嵌结构化 `intent_json`（`raw_input`, `constraints`, `non_goals`, `source_refs`）与 `outcome_json`（`criteria[]`, `non_goals`, `residual_risk`），不退化为纯自由文本 |
| `WorkUnit` | 持久化实体 | MVWU 可验证执行原子；定义 `objective`、`scope_json`（`included_paths`, `excluded_paths`）、`expected_outputs_json`、`verify_spec_json`、`recovery_policy_json` |
| `Dispatch` | 持久化实体 | 单次派发与执行记录合并体；包含冻结的 `contract_json`、版本/SHA-256 锚点、`context_view_path`/`context_view_sha256`、`idempotency_key`、`external_ref`、`worktree_path`、`failure_class`、`artifacts_json` |
| `AssuranceRecord` | 持久化实体 | 独立验证记录；包含四态 `verdict`、结构化 `evidence_json`（命令/退出码/产物/变更集审计结果/时间戳）及 `verifier_meta_json` |
| `Event` | 持久化实体 | 单调递增的权威运行事件日志，与实体写操作在同一事务中原子提交 |
| `ProfileSpec` | 版本化配置契约 | YAML 定义 + JSON Schema 校验 + LF 归一 SHA-256 冻结；不单独建业务状态表，派发时冻结进 `Dispatch` |

### 3.2 Dispatch Contract 冻结字段（继承 `TAG0050` 哈希规范）

每次 `Dispatch` 创建时，`contract_json` 必须冻结以下最小机器权威字段（序列化采用 `sort_keys=True, ensure_ascii=True`，LF 归一求 SHA-256，复用 `agate_common` 规范）：

```yaml
contract_schema_version: "1.0"
dispatch_id: "disp_..."
task_id: "TAG0052"
work_unit_id: "wu_..."
profile_id: "software-task"
profile_version: "0.9.0-m1"
profile_content_sha256: "<64-hex>"
policy_version: "1.0"
context_view_path: ".agate-runtime/views/disp_....md"
context_view_sha256: "<64-hex>"
candidate_id: "primary"
scope:
  included_paths: ["src/example.py"]
  excluded_paths: ["agate/rules/phases.yaml"]
expected_outputs: ["src/example.py"]
verify_spec:
  commands: ["python3 -m pytest tests/test_example.py"]
  timeout_seconds: 120
```

### 3.3 SQLite DDL Schema（WAL 模式，Single-Writer，单事务原子写）

数据库默认落盘 `<project_root>/.agate-runtime/runtime.db`（由 `.gitignore` 忽略）。

```sql
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;
PRAGMA busy_timeout = 5000;

CREATE TABLE schema_meta (
  version     INTEGER PRIMARY KEY,
  applied_at  TEXT NOT NULL
);

CREATE TABLE tasks (
  task_id        TEXT PRIMARY KEY,
  title          TEXT NOT NULL,
  intent_json    TEXT NOT NULL,
  outcome_json   TEXT NOT NULL,
  profile_id     TEXT NOT NULL,
  profile_version TEXT NOT NULL,
  profile_sha256 TEXT NOT NULL,
  status         TEXT NOT NULL CHECK (status IN (
    'DRAFT','READY','ACTIVE','WAITING','BLOCKED','COMPLETED','FAILED','CANCELLED','ARCHIVED'
  )),
  created_at     TEXT NOT NULL,
  updated_at     TEXT NOT NULL
);

CREATE TABLE work_units (
  wu_id                 TEXT PRIMARY KEY,
  task_id               TEXT NOT NULL REFERENCES tasks(task_id),
  objective             TEXT NOT NULL,
  profile_bindings_json TEXT NOT NULL DEFAULT '[]', -- M1 固定单元素数组 [profile_id]，为 M2 多 Profile 组合预留免迁移钩子
  scope_json            TEXT NOT NULL,
  expected_outputs_json TEXT NOT NULL,
  verify_spec_json      TEXT NOT NULL,
  recovery_policy_json  TEXT NOT NULL,
  status                TEXT NOT NULL CHECK (status IN (
    'PENDING','READY','DISPATCHED','RUNNING','VERIFYING','BLOCKED','SUCCEEDED','FAILED','CANCELLED'
  )),
  created_at            TEXT NOT NULL,
  updated_at            TEXT NOT NULL
);

CREATE TABLE dispatches (
  dispatch_id             TEXT PRIMARY KEY,
  wu_id                   TEXT NOT NULL REFERENCES work_units(wu_id),
  idempotency_key         TEXT NOT NULL UNIQUE,
  attempt_no              INTEGER NOT NULL,
  adapter_name            TEXT NOT NULL,
  candidate_id            TEXT NOT NULL,
  contract_schema_version TEXT NOT NULL,
  profile_id              TEXT NOT NULL,
  profile_version         TEXT NOT NULL,
  profile_content_sha256  TEXT NOT NULL,
  policy_version          TEXT NOT NULL,
  contract_json           TEXT NOT NULL,
  context_view_path       TEXT NOT NULL,
  context_view_sha256     TEXT NOT NULL,
  worktree_path           TEXT,
  base_commit_sha         TEXT,
  external_ref            TEXT,
  status                  TEXT NOT NULL CHECK (status IN (
    'CREATED','SUBMITTED','RUNNING','SUCCEEDED','FAILED','CANCELLED','TIMED_OUT','UNKNOWN'
  )),
  failure_class           TEXT CHECK (failure_class IS NULL OR failure_class IN (
    'launch_fail','infra_error','rate_limited_candidate','harness_unavailable',
    'quota_exhausted','timeout','no_parseable_output','execution_error','scope_violation'
  )),
  unknown_reason          TEXT CHECK (unknown_reason IS NULL OR unknown_reason IN (
    'process_status_unverifiable','process_unresponsive','callback_lost_artifacts_present',
    'side_effect_unverifiable','verifier_crashed'
  )),
  artifacts_json          TEXT NOT NULL DEFAULT '[]',
  changeset_json          TEXT NOT NULL DEFAULT '{}',
  started_at              TEXT NOT NULL,
  finished_at             TEXT
);

CREATE TABLE assurance_records (
  assurance_id        TEXT PRIMARY KEY,
  wu_id               TEXT NOT NULL REFERENCES work_units(wu_id),
  dispatch_id         TEXT NOT NULL REFERENCES dispatches(dispatch_id),
  verdict             TEXT NOT NULL CHECK (verdict IN (
    'PASS','FAIL','UNKNOWN','NEEDS_HUMAN_DECISION'
  )),
  unknown_reason      TEXT,
  evidence_json       TEXT NOT NULL,
  verifier_meta_json  TEXT NOT NULL,
  created_at          TEXT NOT NULL
);

CREATE TABLE candidate_cooldowns (
  candidate_id   TEXT PRIMARY KEY,
  adapter_name   TEXT NOT NULL,
  reason         TEXT NOT NULL,
  until_ts       TEXT NOT NULL,
  updated_at     TEXT NOT NULL
);

CREATE TABLE events (
  seq          INTEGER PRIMARY KEY AUTOINCREMENT,
  task_id      TEXT NOT NULL,
  entity_type  TEXT NOT NULL,
  entity_id    TEXT NOT NULL,
  event_type   TEXT NOT NULL,
  payload_json TEXT NOT NULL,
  ts           TEXT NOT NULL
);

CREATE INDEX idx_events_task_seq ON events(task_id, seq);
CREATE INDEX idx_dispatches_wu ON dispatches(wu_id, attempt_no);
```

### 3.4 Single-Writer、事务与权限三边界

1. **状态权（State Authority）**：只有 `agate/runtime/store.py` 可写入 SQLite；任何状态变更必须在 `BEGIN IMMEDIATE` 单事务中同步插入 `events` 行。
2. **执行权（Execution Isolation）**：每次派发前，Runtime 基于当前 `HEAD` 创建独立 Git Worktree（位于 `.agate-runtime/worktrees/<dispatch_id>/`）或受控隔离目录；Worker 仅在隔离目录内执行，不直接触碰主工作区。**显式边界声明**：Git Worktree 仅提供工作区级文件隔离，**不是** OS 级安全沙箱（不能阻止恶意进程访问仓库外路径或网络）。
3. **集成权（Integration Gate）**：Worker 退出后，Runtime 对隔离目录执行机械变更集审计：
   - 对比 `base_commit_sha` 与隔离目录当前树，分别采集 `added`、`modified`、`deleted`、`renamed`、`untracked`、`symlinks`、`ignored_written`；
   - 在 Windows / 大小写不敏感文件系统上统一路径分隔符（POSIX 相对路径）并做规范化比对（防大小写绕过与 `..` 路径穿越）；
   - 若存在主工作区原有的未提交脏改动，因 Worker 运行在独立 Worktree，主工作区脏改动天然不会被误归因于 Worker（BDD-8）；
   - 若变更集越出 `scope.included_paths` 或命中 `scope.excluded_paths` 或引入非法符号链接指向仓库外，标记 `failure_class='scope_violation'` 并拒绝导入主工作区；
   - 仅当变更集检查通过且独立 Verifier 产出 `AssuranceRecord(verdict='PASS')` 时，才允许 Runtime 执行受控变更集导入（apply/copy）。
4. **领域操作唯一入口（为 M3 多产品面预留）**：所有任务创建、派发、验证、恢复与导出均通过 `agate/runtime/engine.py` 的 `RuntimeEngine` Python API 执行；`agate/scripts/agate-rt.py` 仅作薄 CLI 壳（参数解析 + JSON/文本输出）。后续 M3 的 HTTP API、MCP Server、独立本地 UI 与 DSH 插件直接复用同一 `RuntimeEngine`，禁止在接口层复制状态机逻辑。

---

## 四、Adapter 接口、能力契约与限流分层

### 4.1 `ExecutionAdapter` 抽象接口（`agate/adapters/base.py`）

每个 Adapter 必须显式声明 `AdapterCapabilities`（严禁假设所有 Harness 支持相同操作）：

```yaml
capabilities:
  supports_cancel: true
  supports_reconcile_by_ref: true
  supports_timeout: true
  supports_structured_exit: true
  supports_model_override: false
  isolation_mode: "worktree"
```

核心方法契约：
- `discover_capabilities() -> AdapterCapabilities`
- `launch(contract, context_view_path, workdir) -> LaunchHandle(external_ref, started_at)`
- `poll(external_ref) -> PollStatus(state, exit_code, error_signal)`
- `collect(external_ref, workdir) -> ExecutionOutcome(exit_code, stdout_path, stderr_path, artifacts, failure_class)`
- `cancel(external_ref) -> CancelResult(cancelled, detail)`

### 4.2 M1 双 Adapter 实现与验证纪律

1. **`MockHarnessAdapter`**：确定性故障注入专用（支持模拟成功、进程强杀、`rate_limited_candidate`、`harness_unavailable`、`quota_exhausted`、超时、回调丢失但产物已落盘、越界写文件、自报成功但缺产物）。
2. **`SubprocessCliAdapter`**：真实无头 CLI 子进程执行器（通过 `subprocess.Popen` 在独立进程组启动，支持跨平台超时终止、`cwd=worktree_path`、stdout/stderr 落盘与退出码采集；M1 必须至少验证一种真实无头 CLI 命令或外部编码 CLI 的受控端到端任务，绝不用 Mock 替代真实子进程验证）。

### 4.3 限流、冷却与回落分层规则（单 Profile 固定候选列表）

Profile YAML 内可声明固定候选链（例如 `candidates: [primary, fallback]`）与 `max_attempts`、`cooldown_seconds`：

| 失败类别（`failure_class`） | 是否记录冷却 | 是否允许切换下一候选 | 处理动作 |
|---|---|---|---|
| `rate_limited_candidate` | 是（仅冷却该候选） | **是**（若未超 `max_attempts` 且存在未冷却候选） | 写 `candidate_cooldowns` + 记 `dispatch_route` 事件 → 新 `dispatch_id` 切下一候选 |
| `launch_fail` / `infra_error` / `no_parseable_output` | 可选短冷却 | **是**（若未超 `max_attempts`） | 记 `dispatch_route` 事件 → 切下一候选 |
| `harness_unavailable` | 是（冷却该 Adapter 全候选） | 仅可切**不同 Adapter** 的候选；无其他 Adapter 则停止 | 标记 `WorkUnit(BLOCKED)`，不空转同 Harness |
| `quota_exhausted` | 是（账户级） | **否**（换同账户模型无意义） | 标记 `WorkUnit(BLOCKED)`，待人工介入或配额恢复 |
| `execution_error` / `scope_violation` / `Assurance(FAIL)` | 否 | **严禁切换候选** | 业务/范围失败不得靠换模型“碰运气”骗绿；按策略停在 `FAILED`/`BLOCKED` |

---

## 五、状态机转移与 UNKNOWN 分类恢复策略

### 5.1 合法状态转移白名单（`agate/core/states.py`）

- **Task**：`DRAFT → READY → ACTIVE → {WAITING, BLOCKED, COMPLETED, FAILED, CANCELLED}`；`WAITING/BLOCKED → ACTIVE | CANCELLED`；`COMPLETED/FAILED/CANCELLED → ARCHIVED`。
- **WorkUnit**：`PENDING → READY → DISPATCHED → RUNNING → VERIFYING → {SUCCEEDED, FAILED, BLOCKED}`；`DISPATCHED/RUNNING/VERIFYING/BLOCKED → CANCELLED`；`BLOCKED/FAILED → READY`（仅经合法恢复动作触发）。
- **Dispatch**：`CREATED → SUBMITTED → RUNNING → {SUCCEEDED, FAILED, TIMED_OUT, CANCELLED, UNKNOWN}`；`CREATED → {FAILED, UNKNOWN}`（launch 前后崩溃）；`UNKNOWN → {SUCCEEDED, FAILED, CANCELLED}`（仅经 `reconcile` 查证后收敛）。

### 5.2 五类 UNKNOWN 原因与差异化恢复策略

Runtime 严格区分 **Worker 执行失败 / Harness 基础设施失败 / Verifier 失败 / 外部状态未知 / 用户授权等待**，绝不混入同一重试逻辑：

| `unknown_reason` | 触发场景 | `resume` / `reconcile` 确定性恢复动作 |
|---|---|---|
| `process_status_unverifiable` | 崩溃发生在 `CREATED/SUBMITTED/RUNNING`，重启后状态未闭合 | 优先通过 `adapter.poll(external_ref)` 对账；确认已退出则转 `collect` + `verify`；仍不可验证则保持 `UNKNOWN` |
| `process_unresponsive` | 进程存活但超过心跳/超时阈值 | 查询存活状态 → 若支持 `cancel` 则请求受控取消并标 `TIMED_OUT`；不支持取消则保持 `UNKNOWN` 并上报人工 |
| `callback_lost_artifacts_present` | 外部进程已完成且产物已落盘于 Worktree，但 Runtime 崩溃丢失回调 | **不重跑 Worker**；直接回收隔离目录产物与变更集，送入独立 Verifier 重跑验证 |
| `side_effect_unverifiable` | 在 `CREATED`→`SUBMITTED` 窗口崩溃且无 `external_ref`，无法证实外部是否已执行 | **禁止盲目重试**（防重复副作用）；落盘 `Dispatch(UNKNOWN)` + `Assurance(UNKNOWN)`，转 `NEEDS_HUMAN_DECISION` 队列 |
| `verifier_crashed` | Worker 已正常产出，但独立 Verifier 自身异常/超时/环境缺失 | **严禁重跑 Worker**；保留原 `Dispatch` 与 Worktree 产物，仅重新执行 Verifier（受 `max_verify_retries` 约束） |

---

## 六、TPV0107 反向验收与 BDD-1 至 BDD-11 可执行测试设计

### 6.1 TPV0107 历史故障映射

| TPV0107 实测问题 | v0.9.0 架构机制 | 验收阶段与对应 BDD |
|---|---|---|
| 主 Agent 越权直接写源码（151 次 `bash` + 23 次 `write`/`edit`） | Single-Writer + Worktree 隔离 + 变更集范围检查 | **M1**：BDD-4、BDD-8、BDD-9 |
| 5 次 429 限流导致 Subagent 挂死成 error turn | 候选冷却表 + 分层限流识别 + 自动回落 + 崩溃恢复 | **M1**：BDD-3、BDD-5、BDD-10 |
| `dispatch-tiers` 动态路由 0 次激活 | 路由链路落库 + `dispatch_route` 事件导出可观测 | **M1** 最小回落（BDD-5、BDD-6）；**M2** 完整动态路由 |
| P7 与复盘 4 轮文书内耗（5.38h） | Outcome 导向 Assurance + 人类注意力管理 | **M2** |

### 6.2 BDD-1 至 BDD-11 可执行测试矩阵

所有 BDD 均须在 `agate/tests/unit/` 或 `agate/tests/integration/` 落地为自动化 `pytest` 用例；跨平台路径/文件锁/进程信号用例必须标注 `@pytest.mark.windows_smoke`，使用 `tmp_path`（禁硬编码 `/tmp`）。

| BDD | 测试类型 | 核心场景与机械断言 |
|---|---|---|
| **BDD-1** | `integration` (`windows_smoke`) | **端到端垂直切片（含真实 CLI 子进程）**：`agate-rt.py create → run` 经 `SubprocessCliAdapter` 完成一个受控文件修改任务；验证 SQLite 内 `Task(COMPLETED)`、`WorkUnit(SUCCEEDED)`、`Dispatch(SUCCEEDED)`、`Assurance(PASS)`，Context View 落盘，主工作区导入正确变更，`events` 序列单调完整 |
| **BDD-2** | `unit` | **单事务原子性**：故障注入在更新 `tasks`/`dispatches` 后、`commit` 前抛异常；断言回滚后实体状态与 `events` 行数 0 漂移、0 孤立事件 |
| **BDD-3** | `integration` (`windows_smoke`) | **强杀重启与幂等防重**：在 `CREATED` 与 `RUNNING` 窗口模拟崩溃后执行 `resume`；重复提交相同 `idempotency_key` 命中去重且外部调用计数仍为 `1`；无 `external_ref` 无法证实副作用时精确落盘 `Dispatch(UNKNOWN, side_effect_unverifiable)` + `Assurance(UNKNOWN)`，不盲目重发 |
| **BDD-4** | `integration` | **独立 Verifier 防假绿**：① Worker 退出码 0 且 stdout 声称成功，但预期文件缺失或验证命令返回非 0 → `Assurance(FAIL)`；② 验证命令无法执行/超时 → `Assurance(UNKNOWN)`（禁判 `PASS`）；③ Worker 改动 `excluded_paths` → `scope_violation` + `FAIL`，主工作区零污染 |
| **BDD-5** | `unit` + `integration` | **限流分层、冷却与禁止业务回落**：① `primary` 报 `rate_limited_candidate` → 写冷却表、记 `dispatch_route`、切 `fallback` 成功；② `quota_exhausted` → 不切同账户候选，停在 `BLOCKED`；③ `primary` 完整执行但 `Assurance(FAIL)` → **不切候选**，attempt 计数不触发回落 |
| **BDD-6** | `integration` (`windows_smoke`) | **只读哈希链导出兼容**：`export-ledger` 导出 `gate-events.jsonl`，直接调用既有 `agate/scripts/check-events.py` 返回 `exit 0`；导出前后 SQLite 数据库 SHA-256 / 记录行数不变 |
| **BDD-7** | `integration` | **零破坏与打包回归**：`check-protocol-consistency.py --strict-errors-only` 0 ERROR，`ruff check agate/` 0 ERROR，`agate_package.py` 清单包含 `agate/{core,runtime,profiles,adapters,assurance}` 且排除 `tests/`，既有 `pytest` 零退化 |
| **BDD-8** | `integration` (`windows_smoke`) | **脏工作区隔离**：主仓库存在已跟踪未暂存修改 + 未跟踪临时文件时运行 `agate-rt.py run`；验证 Worker 在独立 Worktree 执行，主工作区原有脏改动不被归因于 Worker，且合法变更导入不破坏原有未冲突脏改动（冲突时安全中止并报 `BLOCKED`） |
| **BDD-9** | `integration` (`windows_smoke`) | **路径与文件系统边界**：覆盖文件删除、重命名、新增未跟踪文件、指向仓库内/外的符号链接（Windows 下按平台分支测降级）、`.gitignore` 忽略文件写入、以及大小写路径规范化；越界变更全部被拦，合法变更精确还原 |
| **BDD-10** | `unit` + `integration` | **五类恢复分流**：分别构造 ① Worker 执行失败、② Verifier 自身崩溃（`verifier_crashed`）、③ 回调丢失但产物已落盘（`callback_lost_artifacts_present`）、④ 进程无响应（`process_unresponsive`）；断言 ②③ **绝不重跑 Worker**（Worker 调用计数 = 1），仅执行对应恢复路径 |
| **BDD-11** | `unit` + `integration` | **历史 Contract 完整重现**：完成一次 Dispatch 后修改本地 `software-task.yaml` Profile 内容；读取历史 Dispatch 验证仍可完整还原当时的 `profile_version`、`profile_content_sha256`、`contract_json` 与 `context_view_sha256`，且校验 Context View 文件哈希未篡改 |

---

## 七、现有 Agateon 资产映射（基于 WP0 实测）

| 现有资产（WP0 实测锚点） | 处置策略 | 在 `TAG0052` 中的具体落点 |
|---|---|---|
| `agate/scripts/agate_common.py`（哈希链 `append_event` / LF 归一 SHA-256） | **复用** | `exporter.py` 与 Contract 冻结哈希直接复用相同算法，保证 `check-events.py` 原生通过 |
| `agate/scripts/check-events.py` | **复用** | 作为 BDD-6 的权威外部验收工具 |
| `agate/scripts/agate-run.py` | **参考 / 复用语义** | `assurance/verifier.py` 沿用其命令退出码透传与超时处理语义 |
| `agate/scripts/agate_package.py`（`PKG_DIR="agate"`, 排除 `tests/`） | **复用** | 新子包直接放 `agate/` 内，自动随版本包与离线包分发，不造第二套安装器 |
| `TAG0050` 契约快照与版本冻结（`rules/task-data/LEVELS.yaml`） | **继承模式，不改旧快照** | 借鉴其 SHA-256 冻结与黄金夹具理念用于 `Dispatch Contract`；`level-1/2.yaml` 零改动 |
| `TAG0036` MVWU 试点 | **升级为第一等实体** | `WorkUnit` 正式吸收 MVWU 的边界 + 本地验证 + 证据映射契约 |
| `TAG0051` 任务与发布解耦 | **继承** | `Task(COMPLETED)` 不触发任何发布或 tag 动作 |
| `agate/rules/dispatch-tiers.yaml` & `agate_dispatch_route.py` | **暂缓至 M2** | M1 仅落地单 Profile 固定候选列表与冷却表；M2 再对接全量 tier 动态解析 |
| `agate/scripts/agate-cmdstream-*.py` | **暂缓至 M2** | 定位为观测侧 Adapter，M2 与执行控制 Adapter 整合 |
| `agate/rules/phases.yaml` & 既有 `P0–P8` 26 个 `check-*.py` | **冻结保护（零修改）** | 完整保留为 Legacy Software Engineering Profile；44 个历史任务目录与 473 条账本事件零改动 |

---

## 八、实施拆分与工程依赖顺序

按接口稳定度分 9 个小步实施单元（前 3 步严格串行锁定契约，之后允许按模块小步并行）：

| 步序 | 实施单元 | 核心产出目录 / 文件 | 依赖前置 | 对应验收 BDD |
|---|---|---|---|---|
| **Step 0** | 旧版 `v0.83.x` 止血批（**独立 PR**） | `check-changelog.py`、`agate-debt-check.py`、`check-judge-verdict.py`、`dsh/agent.cordis.yml` | 无（独立于 TAG0052） | 既有回归 + 新单测 |
| **Step 1** | Core 数据契约、状态表与 Profile 加载 | `agate/core/{models,states}.py`、`agate/profiles/{loader.py,builtin/software-task.yaml}` | Step 0 可并行 | BDD-11（契约冻结单测） |
| **Step 2** | SQLite Store、事务原子性与冷却表 | `agate/runtime/{store,cooldown}.py` | Step 1 | BDD-2 |
| **Step 3** | 生命周期引擎、幂等键与五类 `UNKNOWN` 对账 | `agate/runtime/engine.py` | Step 2 | BDD-3、BDD-5、BDD-10 |
| **Step 4** | Adapter 契约与 `MockHarnessAdapter` 故障注入套件 | `agate/adapters/{base.py}` + 测试内 `MockHarnessAdapter` | Step 1、Step 3 | BDD-3、BDD-5、BDD-10 |
| **Step 5** | `SubprocessCliAdapter` 与真实无头 CLI 验证 | `agate/adapters/subprocess_cli.py` | Step 4 | BDD-1（真实子进程） |
| **Step 6** | Worktree 隔离管理、变更集边界检查与受控导入 | `agate/runtime/worktree.py`（或并入 `engine.py` 子模块） | Step 3 | BDD-8、BDD-9 |
| **Step 7** | 独立确定性 Verifier 与四态 `AssuranceRecord` | `agate/assurance/verifier.py` | Step 2、Step 6 | BDD-4、BDD-10 |
| **Step 8** | 薄 CLI 入口、只读哈希链导出与全量跨平台回归 | `agate/scripts/agate-rt.py`、`agate/runtime/exporter.py`、`pyproject.toml`、`agate/scripts/README.md`、`gitignore-fragment.txt` | Step 1–7 | BDD-1、BDD-6、BDD-7（Linux + Windows smoke） |

---

## 九、剩余风险与下一步决策建议

1. **当前阶段边界**：`TAG0052` 已在分支 `task/TAG0052-runtime-vertical-slice` 完成 `P0` 立项与完整任务书落盘（`.state.yaml` 保持 `phase: P0`），尚未开始编写业务代码。
2. **建议下一步顺序**：
   - 先用独立分支合入 **Step 0（`v0.83.x` 止血批 4 项修复）**；
   - 将 `task/TAG0052-runtime-vertical-slice` rebase 到止血批后的 `main`，随后按 Agateon 标准流程推进 `P1`（把第六节 BDD-1–11 固化为 `P1-requirements.md`）→ `P2` → `P3` 红灯 → `P4` 分批实施。
