<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/logo-lockup-dark-bg.svg">
    <img alt="Agateon" width="320" src="docs/brand/logo-lockup.svg">
  </picture>
</p>

# Agateon
> 一套面向 AI Agent 的 Intent-to-Outcome 有状态控制面运行时，用构建系统验证编译器的方式验证自主执行结果。

[![version](https://img.shields.io/badge/version-v0.90.0-blue)](https://github.com/randomgitsrc/agateon)
[![license](https://img.shields.io/badge/license-MIT-green)](LICENSE)

[English](README.md) | [中文](README.zh-CN.md)

## Agateon 是什么？

Agateon 是一套**本地有状态 AI Agent 控制面运行时（Control-Plane Runtime）**（仅需 Python 3.8+ 标准库、`pyyaml` 与内置 SQLite WAL，无需外部数据库或常驻服务）。它不再指望 LLM Agent 在长对话里“自觉汇报完成”，而是把高层 **Intent（意图）** 拆解为有界、可验证的 **WorkUnit**，通过可插拔 Harness 适配器（DSH、Claude Code、Codex、OpenCode 或任意 CLI）在隔离环境中执行，并由**独立四态验证层**（`PASS` / `FAIL` / `UNKNOWN` / `NEEDS_HUMAN_DECISION`）把关交付。

不同类型任务的行为由**可组合的版本化 Profile**（`general-task`、`research-evidence`、`software-task`，或 `research-evidence+software-task` 组合）统一驱动，自动决定隔离模式（`git_worktree` 与 `workspace`）、Worker/Reviewer 角色模板、默认验证命令以及 Claim/语义复核门禁。所有能力通过同一引擎暴露给 **CLI（`agate-rt.py`）**、**本地 HTTP API**、**MCP Server** 与 **独立本地 Web UI**。

> agent gates on → Agateon

## 为什么用 Agateon？

LLM Agent 在多步任务中容易上下文污染、改越界文件、因限流卡死，最后只剩“看起来差不多”。Agateon 把状态控制与质量门禁从 Agent 提示词中抽离出来，交由确定性本地控制面执行：

- **Profile 驱动执行与验证规则。** 每个 Profile 声明隔离模式（代码任务强制 `git_worktree`，非代码任务走 `workspace` 无需 Git）、角色模板（自动注入 Dispatch Context View）、默认验证命令与严格度门禁（`require_claims_evidence`、`require_semantic_review`）；多 Profile 组合（`a+b`）遵循“取严不降级”原则。
- **事务化状态与崩溃收敛。** 所有 `Task`、`WorkUnit`、`Dispatch`、`AssuranceRecord` 与 `Event` 在本地 SQLite WAL（`.agate-runtime/runtime.db`）中单事务落盘；先落 intent 再派发外部进程，中断后通过 5 路 `UNKNOWN` 收敛机制恢复，不重复触发副作用。
- **机械隔离与独立验证。** 软件工程任务在独立 detached Git Worktree 中运行并做机械变更集越权审计；验证在 Worker 上下文之外通过非 shell `argv` 命令、产物 SHA-256 与可选的独立候选语义复核完成，防止“自写自审假绿”。
- **统一人工介入队列（Human Attention Queue）。** 越权修改、工作区冲突、无证据支撑的 Claim 或 `NEEDS_HUMAN_DECISION` 统一收敛到介入队列，可在 CLI / HTTP / MCP / Web UI 一键裁决（`APPROVE` / `REJECT` / `RETRY`）。

## 工作原理

```
Intent + Outcome + Claims
  │ 绑定单一或组合 Profile（general-task / research-evidence / software-task / a+b）
  ▼
Task ──▶ WorkUnits（ScopeSpec · depends_on · expected_outputs · VerifySpec · tier/role）
  │ 按依赖与文件域不重叠切分波次并发调度（WorkUnitScheduler + DispatchTierRouter）
  ▼
Dispatch（冻结契约 SHA-256 · 注入角色模板 · Git Worktree 或 workspace 隔离）
  │ 经可插拔 Harness 适配器执行（DSH / Claude Code / Codex / OpenCode / Subprocess CLI）
  ▼
独立验证层（DeterministicVerifier + 可选 IndependentSemanticReviewer）
  ├── PASS                 ──▶ 受控回写变更集 ──▶ 下一波次 / Task COMPLETED
  ├── FAIL                 ──▶ 记录失败并收敛（业务/验证失败绝不静默换模型重试）
  └── UNKNOWN / NEEDS_HUMAN_DECISION ──▶ Human Attention Queue（CLI / HTTP / MCP / Web UI）
```

完整架构、CLI 命令与迁移回滚手册见 [`docs/guides/v0.9.0-runtime-guide.md`](docs/guides/v0.9.0-runtime-guide.md)。

## 快速开始

1. **安装 Agateon**（进入 `~/.agate/vX.Y.Z/` 版本管理布局，含 `latest` / `current` 指针）：
   ```bash
   curl -sSL https://raw.githubusercontent.com/randomgitsrc/agateon/main/install.sh | bash
   ```
   版本管理命令（完整安装/迁移/回退口径见 [`agate/UPGRADING.md`](agate/UPGRADING.md)）：
   ```bash
   install.sh --versions                                  # 显式进入版本管理布局
   python3 ~/.agate/scripts/agate-install.py latest       # 更新到最新版（幂等）
   python3 ~/.agate/scripts/agate-install.py v0.90.0      # 钉指定版本
   python3 ~/.agate/scripts/agate-install.py --check      # 环境探测
   ```
2. **使用 v0.9.0 控制面运行时（`agate-rt.py`）跑通任务：**
   ```bash
   # 创建任务（支持单一或组合 Profile `a+b` 与显式 `--claim`）
   python3 agate/scripts/agate-rt.py create \
     --task-id T1 --title "交付特性 X" --intent "实现并验证特性 X" \
     --profile software-task --claim "核心单测全部通过"

   # 规划有界 WorkUnit（支持 --depends-on / --tier / --role / --verify-cmd）
   python3 agate/scripts/agate-rt.py plan \
     --task-id T1 --wu-id wu1 --objective "更新 src/app.py" \
     --include "src/" --expected-output "src/app.py" --verify-cmd "python3 -m pytest -q"

   # 按依赖与文件域无冲突自动分波次调度执行
   python3 agate/scripts/agate-rt.py schedule --task-id T1

   # 查看任务列表或处理人工介入队列
   python3 agate/scripts/agate-rt.py list-tasks
   python3 agate/scripts/agate-rt.py attention --task-id T1
   ```
3. **启动本地 Web UI / HTTP API 或 MCP Server：**
   ```bash
   python3 agate/scripts/agate-rt.py serve-http --port 8765   # JSON API + Web UI（http://127.0.0.1:8765/ui）
   python3 agate/scripts/agate-rt.py serve-mcp                # stdio JSON-RPC 2.0 MCP Server
   ```
4. **（可选）注册平台编排身份与 git hooks**（用于经典 Markdown 工作流）：
   ```bash
   python3 ~/.agate/scripts/agate-setup.py
   ```

## 支持的 Harness 与平台

| Harness / 平台 | 运行时适配器（`agate/adapters/`） | 经典 P0–P8 接入（`agate-setup.py`） |
|----------------|-----------------------------------|-------------------------------------|
| DSH            | `DshAdapter`（`dsh acp --headless` + Cordis 插件） | agent-preset 三件套 |
| Claude Code    | `ClaudeCodeAdapter`               | agent markdown 文件 |
| Codex          | `CodexCliAdapter`                 | skill 注册 |
| OpenCode       | `OpenCodeAdapter`                 | agent markdown 文件 |
| 自定义 CLI     | `SubprocessCliAdapter`            | — |

各平台能力差异（含原生 Windows / Git for Windows）见 [`agate/platform-notes.md`](agate/platform-notes.md) 与 [`agate/SETUP.md`](agate/SETUP.md)。

## 历史兼容模式（P0–P8 Markdown 协议）

Agateon v0.9.0 **100% 向下兼容** 既有 `P0–P8` + `P6.5` Markdown 协议（`agate-workspace/tasks/`、`agate/WORKFLOW.md` 阶段卡片与 `check-*.py` git hooks）：

- 运行时状态独立落在 `.agate-runtime/`，绝不改写历史 `agate-workspace/tasks/`。
- 可通过 `agate-rt.py import-legacy --tasks-dir agate-workspace/tasks` 只读导入历史任务与事件账本，在 Web UI / CLI 中统一查看。
- 可通过 `agate-rt.py export-ledger --task-id <ID> --output <DIR>` 导出通过 `agate/scripts/check-events.py` 校验的标准哈希链 `gate-events.jsonl`。
- 随时删除 `.agate-runtime/` 即可无损退回纯 Markdown 模式。

## 卸载

```bash
# 清掉平台接入物 + 所有装过 agateon 的项目（含 git hook），再删本体
python3 ~/.agate/scripts/agate-setup.py --uninstall --all-projects --purge
```

三条保证：

| 保证 | 说明 |
|------|------|
| **不误删你的东西** | 删任何文件前先**按事实验证归属**（软链是否指向本安装、内容是否等于权威模板）；证不出来就**保留并报告**，绝不猜着删 |
| **不动你的工作数据** | `agate-workspace/`（任务 / 复盘 / 技术债）、`.agate-runtime/`、`.agate-version`、`AGENTS.md` 等**只报告不删**——那是你的成果，不是安装物 |
| **不留坏状态** | 装 hook 时备份过你原有的 hook，卸载时**还原**；否则会留下指向已删脚本的断链或陈旧副本——**复制模式（含 Windows）下的陈旧 hook 仍可执行，会让 `git commit` 直接失败**（软链断链、或非可执行的副本，则被 git 静默忽略） |

分步用法：

```bash
python3 ~/.agate/scripts/agate-setup.py --list                    # 先看装了什么（含台账里的项目）
python3 ~/.agate/scripts/agate-setup.py --uninstall --dry-run     # 预览将删什么
python3 ~/.agate/scripts/agate-setup.py --uninstall --scope global  # 只清全局接入物（留项目侧）
python3 ~/.agate/scripts/agate-setup.py --uninstall --all-projects  # 清全局 + 台账里每个项目
python3 ~/.agate/scripts/agate-setup.py --uninstall --purge         # 再删本体（收尾）
```

若安装根不在默认位置（`AGATE_HOME` 覆盖过），把上面命令里的 `~/.agate` 换成实际安装根；`--list` 会打印真实路径。

## 文档

| 如果你要…… | 请读 |
|-----------------|------|
| 使用 v0.9.0 控制面运行时（Profile / CLI / HTTP API / MCP / Web UI / 迁移回滚） | [`docs/guides/v0.9.0-runtime-guide.md`](docs/guides/v0.9.0-runtime-guide.md) |
| 阅读安装包本体入口（面向 Agent 与终端用户） | [`agate/AGENTS.md`](agate/AGENTS.md) |
| 首次把 Agateon 集成进项目 | [`agate/SETUP.md`](agate/SETUP.md) |
| 理解经典 P0–P8 Markdown 工作流与裁剪规则 | [`agate/WORKFLOW.md`](agate/WORKFLOW.md) |
| 查阅规则与 Schema（`phases.yaml` / `dispatch.yaml` / `roles.yaml` / `dispatch-tiers.yaml`） | [`agate/rules/`](agate/rules/) |
| 适配到你的平台（DSH / Claude Code / Codex / OpenCode / Windows） | [`agate/platform-notes.md`](agate/platform-notes.md) |
| 查阅设计边界与信任模型 | [`agate/LIMITATIONS.md`](agate/LIMITATIONS.md) |
| 升级前检查破坏性变更 | [`agate/UPGRADING.md`](agate/UPGRADING.md) |
| 查阅术语表与架构决策记录 | [`agate/CONTEXT.md`](agate/CONTEXT.md) · [`agate/adr.md`](agate/adr.md) |
| 运行测试套件（维护者） | [`agate/tests/README.md`](agate/tests/README.md) |

## 设计边界

Agateon 定位为**本地优先（local-first）**控制面（SQLite WAL + Git Worktree / workspace 隔离），而非操作系统级安全沙箱或分布式多租户集群。它以机械方式保证事务状态、文件范围隔离、确定性验证执行与 Worker/Reviewer 候选分离；在此之上，验证深度取决于你声明的 `VerifySpec` / 测试质量与候选模型多样性。完整信任模型与环境要求见 [`agate/LIMITATIONS.md`](agate/LIMITATIONS.md)。

## 参与贡献

Agateon 本身就是用 Agateon 开发的。从 [`agate/AGENTS.md`](agate/AGENTS.md) 开始，用以下命令运行测试套件（加 `-n auto` 并行提速）：

```bash
python3 -m pytest agate/tests/
```

## 许可证

[MIT](LICENSE)
