# Agateon 运行时与协议本体

> 本目录是 **Agateon 控制面运行时与协议本体**（双模架构：Python + SQLite WAL 控制面运行时 + 经典 Markdown 协议兼容模式）。
> `~/.agate` 是**版本管理根目录**（`~/.agate/vX.Y.Z/` 版本目录 + `latest`/`current` 指针），本目录即某版本的协议本体（`~/.agate/current/agate`）。v0.73.0 起不再支持软链形态的 `~/.agate`，迁移指引见 `UPGRADING.md`「v0.73.0」节。
> 路径表述：协议文档内写 `{agate_root}/WORKFLOW.md` 等于 `本目录/WORKFLOW.md`（`{agate_root}` 经项目版本解析得到，见 `agate-resolve.py`）。

---

## 这是什么

仓库根的 `docs/` 目录存放 Agateon **项目的开发资料**——设计文档、评审记录、路线图，以及迁移前旧布局下的历史复盘（docs/reviews/，2026-08-19 前）。这些都是仓库维护者（author）写的，**使用者无需阅读**。新复盘归 `tasks/{Txxx}/retrospective.md`（模板见 `agate/assets/templates/retrospective-template.md`），同样是维护者产物，使用者无需阅读，但路径不在 `docs/` 下。

你看到 `agate/` 这一层，是**协议本体**——里面是一组编排协议文件，告诉 AI Agent 怎么用 Agateon 完成一个软件工程任务。**你（使用者）从这里开始**：

## 入口导航

按你的动作找对应文档：

| 你要做什么 | 看这里 |
|------|------|
| 第一次接入 Agateon 到我的项目（把 orchestrator 注册成可调用的 agent）| 一条命令：`python3 ~/.agate/scripts/agate-setup.py`；平台差异见 `SETUP.md` 步骤 2 |
| 使用有状态控制面运行时（CLI / HTTP API / MCP / Web UI） | `scripts/agate-rt.py`（见下方「v0.9.0 控制面运行时」节；完整指南见仓库 `docs/guides/v0.9.0-runtime-guide.md`）|
| 理解 P0-P8 阶段流程与裁剪规则 | `WORKFLOW.md`（主流程，主入口） |
| 查跨阶段规则（retry 上限 / 状态转移 / C8 评审映射）| `rules/`（phases.yaml / dispatch.yaml / roles.yaml 权威源 + schema/ + 既有 review-mapping.md / state-transitions.md md）|
| 理解 orchestrator-template.md 本身该怎么用 | `orchestrator-template.md`（对所有项目内容完全一致，符号链接，不拷贝——项目特定信息写 `assets/templates/project.md`）|
| 派发 subagent 的细节 | `dispatch-protocol.md` |
| 状态机/转移规则/重试上限 | `state-machine.md` |
| 角色体系（双层角色） | `role-system.md` |
| 用 git 持久化状态 | `git-integration.md` |
| /loop 自动编排 | `loop-orchestration.md` |
| 不同平台适配（Claude Code / OpenCode / Codex / DSH / Windows 原生）| `platform-notes.md`（能力差异权威源）；接入步骤见 `SETUP.md` 步骤 2 |
| 设计边界与信任模型 | `LIMITATIONS.md`（使用前建议先读） |
| 术语表 + 上下文 | `CONTEXT.md`（Ubiquitous Language） |
| 架构决策记录 | `adr.md`（A7 审查锚点） |
| 存量项目升级（破坏性变更）| `UPGRADING.md` |
| 改 Agateon 协议本体并跑测试（maintainer；**仅仓库开发者可用**，安装包不含 `tests/`）| `tests/README.md` |

## 控制面运行时（Control-Plane Runtime）

控制面运行时在完整兼容既有 `P0–P8` + `P6.5` Markdown 协议的前提下，于 `agate/` 内新增了轻量 Python + SQLite WAL 控制面运行时（仅依赖 Python 3.8+ 标准库与 `pyyaml`，运行时状态保存在项目根 `.agate-runtime/` 下）：

- **统一薄 CLI 入口**：`scripts/agate-rt.py`
  - 任务与计划：`create`（支持 `--profile a+b` 组合 Profile 与 `--claim` 声称声明）、`plan`（支持 `--depends-on` / `--tier` / `--role`）、`list-tasks`、`status`
  - 调度与履约：`dispatch`、`run`、`schedule`（多 WorkUnit 依赖与无冲突并发波次调度 + `dispatch-tiers` 动态路由）、`verify`、`resume`（崩溃 5 路收敛恢复）
  - 人工介入与审计：`attention`（查看与裁决 Human Attention Queue：`APPROVE` / `REJECT` / `RETRY`）、`export-ledger`（只读导出通过 `check-events.py` 校验的 `gate-events.jsonl`）、`import-legacy`（只读导入历史 `agate-workspace/tasks/`）
  - 产品面服务：`serve-http`（本地 JSON HTTP API + 独立 Web UI `/ui` 与多任务切换栏）、`serve-mcp`（JSON-RPC 2.0 stdio MCP Server）
- **核心子包布局**：
  - `core/`：5 个核心持久化实体（`Task` / `WorkUnit` / `Dispatch` / `AssuranceRecord` / `Event`）、4 态裁决状态机与 `Claim`/范围变更分类器
  - `profiles/`：内置 Profile（`general-task` / `research-evidence` / `software-task`）与确定性多 Profile 组合器（按取严原则合并 `isolation_mode`、`assurance_rules`、`default_verify_commands` 与 `role_templates`，并在派发时自动注入 Context View 与验证门禁）
  - `runtime/`：`RuntimeStore`（SQLite WAL）、`RuntimeEngine`、`WorktreeManager`、`WorkUnitScheduler`、`DispatchTierRouter`、`HumanAttentionQueue`、`CooldownManager`、`exporter` / `importer`
  - `assurance/`：`DeterministicVerifier`（独立确定性校验）与 `IndependentSemanticReviewer`（独立语义复核）
  - `adapters/`：DSH / Claude Code / Codex / OpenCode / Subprocess CLI / Mock 适配器与命令流观测器
  - `interfaces/`：本地 HTTP API、MCP Server 与独立 Web UI

## 给 Agent 的快速指令

如果你是被主 Agent 派发的 subagent：

1. 读 `dispatch-protocol.md` 了解派发协议
2. 读 `assets/execution-roles/{你的角色}.md`（如 analyst/architect/implementer 等）
3. 按角色文件的指令执行
4. 退出时确保产出了正确的阶段文件（如 `P2-design.md`）

如果你是主 Agent（编排者）：

1. 从 `orchestrator-template.md`（按平台以符号链接 / preset / skill 形式接入，见 `SETUP.md` 步骤 2 或直接跑 `agate-setup.py`）进入
2. **按 mapping 表加载当前阶段卡片**（`phase-cards/P{N}-*.md`）——不必全读 8 个协议文件
3. 阶段卡片自包含（前置条件 / 派发 / 产出 / gate / 推进 / 常见错误 / 下游影响）
4. 跨阶段规则（retry / 转移 / 评审映射）在 `rules/` 下按需查阅
5. 卡片查不到的信息，回退到完整协议文件

角色文件清单：

```
assets/execution-roles/
├── analyst.md            # P1 需求分析
├── architect.md          # P2 设计
├── consistency-reviewer.md # P7 一致性交叉检查
├── implementer.md        # P4 实现/P8 发布
├── test-designer.md      # P3 测试设计
├── verifier.md           # P5/P6 验收
└── vision-analyst.md     # P6 UI/视觉验收

assets/review-roles/
├── review.md             # 通用评审
├── design-review.md      # 设计评审
├── plan-ceo-review.md    # 计划层（产品维度）评审
├── plan-eng-review.md    # 计划层（工程维度）评审
├── plan-design-review.md # 计划层（设计维度）评审
├── cso.md                # 首席安全官评审
├── qa.md                 # 质量保障评审
├── investigate.md        # 事后排查
├── protocol-alignment-review.md  # 协议-脚本对齐审查（self-gate）
├── requirements-review.md  # P1 需求基线评审
└── judge.md              # P6.5 验收独立裁判（所有任务强制，fresh context 重验全部 BDD）
```

## 升级 Agateon

```bash
# 进入你克隆 Agateon 的目录
cd <你克隆 Agateon 的目录> && git pull
```

**已有 Agateon 项目升级，先读 `UPGRADING.md`**——它讲清楚旧任务数据（active-tasks.md/.state.yaml/任务编号）如何处理，避免踩到破坏性变更。

下次 commit 自动用新版本协议。pre-commit/commit-msg/pre-push 三个 hook 经 `python3 ~/.agate/scripts/install-hook.py` 安装（`ln -sf` 软链 / Windows 复制模式）——或用 `agate-setup.py` 一次完成「平台身份注册 + 装 hook」——指向**固定解析入口** `resolve-entry.py`，运行时按项目 `.agate-version` 解析到对应版本目录——项目锁定旧版用旧版 gate、无声明用全局 current，切版本**无需重装 hook**。（Windows 无符号链接权限时以复制模式安装，升级后需重跑 `agate-setup.py` 刷新，见 `platform-notes.md`「Windows 原生」章节。）

版本管理形态（TAG0008 起）：
```bash
install.sh --versions                                 # 新机一键进入版本管理布局（建 repo/ + 首个版本 + 指针 + 根 scripts/ 副本）
python3 ~/.agate/scripts/agate-install.py latest       # 更新到最新发布版（幂等；无参等价于 latest）
python3 ~/.agate/scripts/agate-install.py vX.Y.Z       # 装指定版本目录（幂等）
python3 ~/.agate/scripts/agate-install.py --uninstall vX.Y.Z   # 卸载版本（含项目引用保护）
python3 ~/.agate/scripts/agate-resolve.py              # 查看当前项目解析到的版本 + 原因
python3 ~/.agate/scripts/agate-setup.py                # 接入平台：探测已装平台 → 注册 orchestrator 身份（默认全局）+ 装 hook（幂等）
```
> GitHub 直装得到的元仓库整仓形态版本目录（协议在 `agate/` 子目录）由 `_protocol_root` 两形态探测（`vdir/scripts` 先、`vdir/agate/scripts` 后）适配；根 `~/.agate/scripts/` 是随每次安装/升级刷新的单源副本（非软链）。完整的安装 / 迁移 / 更新 / 回退口径以 `UPGRADING.md`「版本管理生命周期」节为权威。

## 卸载

```bash
python3 ~/.agate/scripts/agate-setup.py --list                     # 先看装了什么（含台账项目）
python3 ~/.agate/scripts/agate-setup.py --uninstall --dry-run      # 预览
python3 ~/.agate/scripts/agate-setup.py --uninstall --all-projects # 清接入物（全局 + 每个装过的项目）
python3 ~/.agate/scripts/agate-setup.py --uninstall --purge        # 再删本体（收尾；含 repo/ 与各版本）

# 只卸某个版本目录 + 清理指针（保留其余版本）
python3 ~/.agate/scripts/agate-install.py --uninstall vX.Y.Z
```

**为什么要走 `--uninstall` 而不是直接 `rm -rf ~/.agate`**：本体之外还有两类产物——
平台接入物（各平台全局配置目录）+ **项目侧 git hook**。直接删本体它们会留下**断链或陈旧副本**；
其中**复制模式（含 Windows）下的陈旧 hook 仍可执行，会让 `git commit` 直接失败**
（软链断链、或非可执行的副本，则被 git 静默忽略——2026-09-21 实测）。`--uninstall` 按序清完再删本体。

**三条安全约束**：① 删前**按事实验证归属**（软链是否指向本安装 / 复制内容是否等于权威模板），
证不出就保留并报告；② `agate-workspace/`、`.agate-version`、`AGENTS.md` 等**用户数据只报告不删**；
③ 装 hook 时备份过的用户原 hook，卸载时**还原**。

**项目台账**：`--scope project` 安装（或直接跑 `install-hook.py`）会把项目登记到
`<安装根>/installed-projects.json`——`--all-projects` 据此定位散落各处的项目。
台账只作**索引**，不作删除依据（见约束①）。

## 更多

仓库根的 `README.md`（英文）与 `README.zh-CN.md`（中文镜像）是面向**新用户**的接入门面；本目录是面向**深入使用者和 Agent** 的协议本体入口。维护 Agateon 本体：`python3 -m pytest agate/tests/`（详见 `tests/README.md`；**仅仓库开发者可用**——安装包不含 `tests/` 与其文档，用户装到的 `~/.agate/current/agate` 下没有这份文件）。

有问题看 `LIMITATIONS.md`，别在文档没覆盖的地方反复猜。

**推荐伴侣**：superpowers（单 Agent 行为纪律层）——强化"Agent 自己怎么做对"，与 Agateon 的编排结构层（多 Agent 隔离+gate）正交互补。superpowers 不替代 Agateon，Agateon 不替代 superpowers，各管一层。
