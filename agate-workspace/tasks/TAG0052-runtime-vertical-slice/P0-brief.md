# P0-brief — Agateon v0.9.0 M1 Runtime 垂直切片（TAG0052）

> 主 Agent 亲自填写（P0 产出）。  
> **立项日期**：2026-12-01 · **开发基线**：`origin/main` @ `67b40481`（`v0.83.4`）  
> **里程碑定位**：`v0.9.0` 完整预期状态四联冲刺 **第 1/4 批（M1 垂直切片）**；后续由 `TAG0053`（M2 自主闭环）、`TAG0054`（M3 多 Harness + 本地 API/MCP/UI）、`TAG0055`（M4 历史只读导入与发版收口）连续承接至 `v0.9.0`。
> **完整可执行任务书与技术契约**：`docs/design-notes/design-tag0052-runtime-vertical-slice.md`

```yaml
task: "Agateon v0.9.0 M1 Runtime 垂直切片：在 agate/ 内建立确定性 Python + SQLite 运行时闭环（create → plan → dispatch → verify → resume → export-ledger），落地 Single-Writer 原子事务、Worktree 执行隔离、确定性四态 Verifier、崩溃幂等恢复与只读哈希链导出"
goal: >-
  将已收敛的 Agateon v0.9.0 架构方向转化为可实施、可验证的最小垂直切片，跑通单任务、单 Profile、单 WorkUnit 的完整闭环：
  ① 状态权、执行权、集成权物理分离（SQLite WAL 单事务写入状态与事件 + 独立 Git Worktree 执行隔离 + Runtime 变更集核对后导入）；
  ② 冻结 Dispatch Contract（Schema 版本、Profile 版本与内容 SHA-256、Context View 路径与 Hash），确保历史派发可精确重现；
  ③ 接入 MockHarnessAdapter 与至少一种真实无头 CLI 子进程（SubprocessCliAdapter），覆盖候选冷却、限流分层识别、基础设施错误回落与业务失败禁回落；
  ④ 独立确定性 Verifier 产出四态 Assurance（PASS/FAIL/UNKNOWN/NEEDS_HUMAN_DECISION），并提供五类 UNKNOWN 差异化恢复策略与崩溃幂等对账；
  ⑤ 导出通过既有 check-events.py 校验的只读哈希链快照，且零破坏既有 P0-P8 流程与 TAG0050 冻结契约。
known_risks:
  - "Python 3.8 语法兼容风险：pyproject.toml 锁定 target-version=py38 而 CI 运行在 Python 3.10，不得把 Python 3.10 CI 通过视为 Python 3.8 运行验证；所有新代码须严守 Python 3.8 语法与标准库边界（禁 match、PEP 604 联合类型、str.removeprefix 等）"
  - "Worktree 隔离边界误判：Git Worktree 是工作区隔离机制，不是 OS 级安全沙箱；变更集核对必须显式处理脏工作区基线、tracked/untracked、删除/重命名、符号链接、忽略文件及 Windows 大小写/路径规范化，并明确仓库外部写入的不可控边界"
  - "与 v0.83.x 止血批混淆风险：check-changelog.py 中文右边界（RM-AG0120）、agate-debt-check.py 无围栏债务漏检、check-judge-verdict.py 全文 hash 虚增轮次、dsh/agent.cordis.yml 缺 modelSelection:true 四项必须独立 PR 处理，严禁混入 TAG0052"
  - "范围膨胀偷渡风险：禁止在 M1 引入 Web UI / HTTP API / MCP Server / 云端 Portal / 多 WorkUnit DAG / 多 Profile 冲突求解 / DSH Cordis 插件 / 广义 LLM Judge / 分布式 Runtime"
  - "Mock 替代真实 CLI 风险：MockHarnessAdapter 仅用于确定性故障注入与恢复测试，M1 必须至少通过 SubprocessCliAdapter 完成一个真实无头 CLI 子进程的受控任务验证"
  - "双权威源漂移风险：SQLite 为唯一运行期权威源，导出的 gate-events.jsonl 仅作只读审计快照，严禁反向同步覆盖 SQLite"
  - "打包与一致性检查回归风险：新增 agate/{core,runtime,profiles,adapters,assurance}/ 会被 agate_package.py 自动打包并进入 ruff check agate/，新增薄 CLI 入口需同步登记 agate/scripts/README.md 并通过 CHECK 9/10"
  - "跨平台风险（Windows）：SQLite WAL 文件锁、子进程取消信号、符号链接降级与路径大小写差异须在 unit/integration 中显式覆盖 @pytest.mark.windows_smoke"
env_constraints:
  debug_env: "无长驻服务。本仓验证面 = agate.config.yaml::verify.commands 四条：check-protocol-consistency.py / pytest agate/tests/ / count-tests.sh / ruff check agate/；另需遵守 AGENTS.md 工作流 0b 本地彩排 agate-ci-verify.py PR 与 push 双口径"
  publish_env: "GitHub Actions（protocol-tests.yml：Linux 全量 pytest + Windows windows_smoke + ruff==0.16.4 + consistency + gate-backstop）；TAG0052 止于 READY，不落 tag、不发 Release（继承 TAG0051）"
  runtime_deps: "零新增第三方运行期依赖——仅 Python stdlib（含 sqlite3）+ pyyaml"
executor_env:
  platform: "sandbox-linux"
  has_task_tool: true
  has_local_runtime: true
  network: "available"
```

## 立项说明与资产关联

- **关联 Roadmap 条目**：`RM-AG0114`（载体与驱动解耦）+ `RM-AG0115`（阶段图数据化 / Profile 化）。
- **反向验收来源**：`TPV0107` 实证缺陷（主 Agent 越权写码、429 限流挂死、动态路由未激活）+ `TPV0104` / `TPV0105` / `TAG0050` / `TAG0051` 既有资产。
- **与 `v0.83.x` 止血批解耦**：止血批四项缺陷通过独立 hotfix PR 合并；本任务在设计/契约阶段可并行推进，止血批合入后 rebase 固定开发基线。
- **当前阶段声明**：本任务处于 `P0`（正式立项完成，完整可执行任务书已落盘于 `docs/design-notes/design-tag0052-runtime-vertical-slice.md`，待审阅确认后推进 `P1` 需求基线与 `P2` 详细设计，不跳阶段直接写业务代码）。
