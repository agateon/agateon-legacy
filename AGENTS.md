# Agateon 开发指引

> 面向**修改 Agateon 协议/脚本的开发者**。协议使用者看 `agate/AGENTS.md`。
> 新会话/新开发者先读 `docs/guides/project-map.md`（整仓导航地图）。
> 本文件只收录"不读就不知道"的内容——项目特定规则、本机环境事实、历史教训。能从仓库自己读到的
> （目录结构、依赖、命令、CI 配置、协议正文）不重复，见各权威源（`agate/AGENTS.md`、
> `pyproject.toml`、`.github/workflows/`、`agate/tests/README.md`）。
> 不写死可从仓库自主发现的时变数字统计（用例数 / commit 数 / 条目数 / HEAD 日期）——需要时用命令或权威源指针替代。文档选材与保鲜完整原则见 `docs/guides/doc-freshness-guide.md`。

## 仓库四块

- `<仓库根>/`：开发资料（README / CHANGELOG / docs/ / archived/）+ 本文件。**开发 checkout**——改动走分支 + PR；**worktree 是隔离选择而非必需**（见下方「改动通道」）
- `agate/`：协议本体与 v0.9.0 控制面运行时内核（`agate/{core,profiles,runtime,adapters,assurance,interfaces}` 及 `agate/scripts/agate-rt.py`，详见 `docs/guides/v0.9.0-runtime-guide.md`）。改它触发 SELF-GATE（见下）。**运行时稳定版来自 `~/.agate/current/agate/`**（版本管理布局，与开发 checkout 解耦，见「本机稳定版布局」）
- `agate-workspace/`：任务数据（tasks/、roadmap/、debt/、reviews/ 等）。roadmap 回写 `done` 是 P8 gate 硬校验（RM-AG0043）
- `site/`：产品 Web 层（VitePress 站点源码：首页/博客）。属于产品对外内容，**在协议 gate 治理之外**——改它不触发 SELF-GATE，detect-docs-only 视其改动为 docs-only（跳过全量 pytest/shellcheck）。唯一硬校验 = `npm run build` 通过。品牌唯一权威源在 `docs/brand/`，`site/public/` 是构建快照（`npm run sync:brand` + `sync-covers.mjs` 生成，不入库；博客封面同步到 `public/covers/` 供列表页引用）。**接博客任务先读**：文档索引 `site/guides/README.md`，机械流程见 `site/guides/CONTRIBUTING.md`，质量标准见 `site/guides/BLOG-STANDARDS.md`（发布前必须过独立评审）

## 变更分诊：agateon 管什么、不管什么（先判边界，再谈怎么做）

> 目的：**不是都做，也不是都不做** —— 先判「这件事归不归 agateon 管」，再判怎么做。
> 本判据**不是新发明的**：它是 `agate-workspace/debt/tech-debt.md` 头部**三分法**（不修它验收声明变假
> → 登记；不修但未来变更更贵 / 更危险 → 登记；**都不影响 → 不登记**）的**升格与推广**；两处口径冲突以本节为准。

**agateon 的职责**（一句话）：让「agent 代劳的软件交付」**可信** —— 三条不变式：① **不可自证**（推进由
脚本判据判，不由 agent 自报）；② **不可冒充**（关键结论由**独立上下文**复核）；③ **可追溯**（状态 / 证据
进版本控制）。**唯一价值** = 服务真实交付（少返工、早暴露、人敢交付）⇒ **三条不变式之外的一切"协议自身
自洽"，都不是 agateon 的事。**

### 三问（按序问；任一"否" ⇒ 不做，且不入库、不登记、不排期）

1. **有真实使用面吗？** 判据 = **真实提交 / 真实项目里出现过**（能给出实例或复现路径）。
   **只能"构造得出来"**的输入（要人为凑，如同时写两种留痕、留痕不在行首）⇒ **不管**。
2. **它改变判定吗？** 只改**呈现**（措辞、自述、命名、枚举文案、分类名、索引行）而不改**判定结果** ⇒ **不管**。
   （判定 = 某次运行因此**红或绿**、某条断言因此**成立或不成立**。）
3. **该在本仓库解吗？** 只能在使用者侧解（本机环境、下游项目配置、第三方 CLI 版本）⇒ **不在本仓解**：
   如实说明 + 给指引。只有**协议本体 / 判据 / 契约 / 面向使用者的文档**的问题才在本仓解。

### 处置规则

- **判定"不做"的 ⇒ 直接删掉**：不登记、不留 `wont-fix` / "以后再看"条目 —— 留着的唯一后果是**后人把它
  捡起来重做一遍**（实证：DEBT0073 定下口径后，其**构造性边界残差**被登记成 DEBT0075，差点又走一轮实现 + 评审 —— 零用户价值）。
  仅**有明确触发条件**的等驱动项，允许以**一行**保留并写清触发条件。
- **判定"做"的**：能 hotfix 就 hotfix —— 走**哪条通道**以「改动通道」节的 **hotfix 三条件**为准（本节不重述条件，避免两份口径漂移）；不满足条件则立项走 P0–P8。
- **评审轮次从紧（但不偏离评审角色）**：**呈现类**问题（措辞、自述、命名、枚举文案、索引行、分类名）
  **不作为 MISALIGNED、不因它开启新一轮**；**真 MISALIGNED 一律修完再复审**（与 `protocol-alignment-review`
  的硬要求一致——本节不豁免它）。评审报出的 edge case 是**候选**，须先过上面三问才进队列。
- **新增判据 = 给所有使用者加成本**：先答「它会拦下几个**真**缺陷（举实例）」，答不出就不加。

## 改动通道：worktree 优先，hotfix 例外

> **先把三件常被混为一谈的事分开**（2026-09-29 更正）：
>
> | 轴 | 问题 | 由什么决定 |
> |---|---|---|
> | **A 立项** | 建不建任务目录 / 走不走 P0-P8 | 是 agate 任务 → 立项；一次性修复 → 不立项 |
> | **B 工作目录** | 开不开 worktree | **隔离需要**（并行 / main 需空闲 / 探针隔离）——**与 A、C 无关** |
> | **C 独立评审** | 要不要独立评审 | 碰 SELF-GATE 触发面 → 须独立评审；**留痕**由 `self-gate-review:` 提交信息机制检查（仅 WARNING、**不拦截**，强制力靠自觉）——**与 B 无关** |
>
> **例外（轻量档，2026-10-10）**：**纯措辞 / 错别字 / 注释**类改动（**无**判据语义、脚本行为、
> 契约数据、hook 正则的变化）按 `SELF-GATE.md` 的「**轻量档**」走——跑
> `check-protocol-consistency.py --strict-errors-only` + 全量 pytest，commit 写
> `self-gate-skip: <理由>`，**不派独立评审**。判据/脚本/契约类改动**仍须**独立评审。

> ⚠️ **本条曾把 B 与 C 混同**：原文写「任何 `agate/` 改动**必须走 worktree**（触发 SELF-GATE，需独立评审）」——但**独立评审与 worktree 无关**（留痕靠提交信息，且仅 WARNING 不拦截）。已更正。

> **默认**：改动走**分支 + PR**（下面的 hotfix 通道也是 PR，只是不立项）。**默认开 worktree 用于隔离**——但它是**隔离选择**，不是正确性要求（理由见下）。
>
> **worktree 的原始理由已失效（重要）**：该默认制定于 `~/.agate` **还是指向本仓的软链**的年代——那时改开发 checkout 的 `agate/` 会**立即改变判定你自己 commit 的 gate**（"用未验证的新 gate 判自己"）。**v0.73.0 版本布局后该耦合已结构性解除**：hook 是 `~/.agate/scripts/pre-commit-gate.sh`，解析链 `AGATE_ROOT env` > `AGATE_HOME` > `.agate-version` > `current`，**无 cwd 相对回退**（实测本仓 `AGATE_ROOT=~/.agate/v0.76.0/agate`）→ 在哪个目录开发，判定的都是已安装稳定版。
>
> ⚠️ **前提**：结论成立于 **`AGATE_ROOT` 未设置 且 版本链可解析**——`AGATE_ROOT` env（优先级最高）与「版本链失败→脚本路径上溯」两条**确实能把判定指向 checkout**。自检：`python3 ~/.agate/scripts/agate-resolve.py`，`AGATE_ROOT=` 须在 `~/.agate/` 下。
>
> ⇒ **worktree 现在是"隔离选择"，不是"正确性要求"。** 仍值得用的理由：**① 并行任务**（最强）**② main 需随时接 hotfix/合并他人 PR ③ 探针/临时产物隔离**（放弃时直接删目录）。单任务串行时**可直接在开发 checkout 的分支上做**。
>
> **hotfix 通道**：满足**全部**下列条件时，**不立项**（直接在开发 checkout 改 → 分支 → PR）：
>
> | # | 条件 | 判据 |
> |---|------|------|
> | 1 | **单一主题** | 改动服务**一个自洽的目标**（可跨多文件），且**无跨模块影响** |
> | 2 | **不是 agate 任务** | 无 P0-brief/.state.yaml/P1-P8 产物（一次性修复）。**注意：这与是否触发 SELF-GATE 无关**——若碰触发面，仍须在提交信息写 `self-gate-review:` |
> | 3 | **可快速验证** | 有明确判据（如单测 + 目标命令 exit code），不需多轮评审 |
>
> ⚠️ **条件 1 原为「≤2 个文件」——已于 2026-10-03 据实测更正**：**文件数与风险不成比例**。
> 实证：`#396` 只改 2 个文件（纯文档措辞，零风险）；`#395` 改 4 个（判据单源 + 测试，单一主题）；
> `#390` 改 **9 个**（清理无效机制，单一主题，但**删掉了一道回归守护**——风险明显高于前两者）。
> 用文件数当代理，会把「#390 这类真该走 hotfix 的单一主题」判成违规，同时放过「2 文件但高风险」的改动。
> **⇒ 判据改为「是否一个自洽主题 + 有无跨模块影响」，文件数不再作为条件。**
> 报告方式：若改动面较大（如 >5 文件），在 PR 描述里**一句话说明为何不立项**即可（留痕，不阻断）。
>
> **典型 hotfix**：配置 key 对齐上游 schema、文案修正、单文件 bug 修复、CI 配置微调、
> **同主题的判据/守护修正批**（如一次修掉同一评审列出的若干 minor）。
>
> **不适用 hotfix（必须立项为任务）**：
> - 需要阶段产出/看板登记/roadmap 回写的改动（= agate 任务）
> - 改动跨多个子系统或需探索性设计
>
> **⚠️「`agate/` 协议本体或脚本改动」不在上述面内（2026-10-09 更正）**：原第 3 条把它列入「必须立项」，与上文**条件 2**（「触发 SELF-GATE **与是否立项无关**」）及轴 C（独立评审由触发面决定、与立项无关）**直接矛盾**。**口径以条件 2 + 轴 C 为准**——协议本体/脚本改动触发的是**独立评审义务**（提交信息写 `self-gate-review:`），**不是**立项义务：**一次性修复**（单一主题、可快速验证）走 **hotfix + 独立评审**即可，只有**跨多子系统 / 需探索性设计 / 需阶段产出与看板登记**才立项。实践先例：`TAG0042-debt-batch` / `TAG0043-check-registration` / `TAG0044-debt-triage` / `TAG0050-hotfix-M1`（均批次标签直改、无同名任务目录）。**是否另开 worktree 仍按轴 B 判断**（并行/隔离需要时才开）。
>
> 同一口径的镜像见 `docs/guides/worktree-dogfooding-guide.md`「改动通道」节（已同步）。
>
> **hotfix 也走 PR**（不直接推 main——main 受保护），只是不立项、不建任务目录。

> **本仓守卫（把这条策略变成机制）**：协议提供**中立扩展点**——`pre-commit-gate.py` 见
> `<git-common-dir>/hooks/pre-commit-local` **可执行**就先跑它、非 0 即中止提交（协议**不内置**
> 任何分支策略：有的项目允许直提 `main`）。agateon 自己的策略放在受版本控制的
> **`.githooks/pre-commit-local`**（禁在 `main`/`master` 直提），软链到 hook 目录即可生效：
> ```bash
> ln -sf ../../.githooks/pre-commit-local "$(git rev-parse --git-path hooks)/pre-commit-local"
> ```

## 本机稳定版布局（`~/.agate`）

`~/.agate` 是**版本管理根目录**（非软链），与开发 checkout **解耦**：

```
~/.agate/
├── repo/              # 从 origin clone 的独立仓库副本
├── vX.Y.Z/            # 各已安装版本目录（含 agate/ 与 agate-workspace/）
├── latest → vX.Y.Z    # 指针：最新已安装版
├── current → latest   # 指针：当前使用版
└── scripts/           # 单源副本（随安装/升级刷新，非软链）
```

**关键含义**（对开发者的影响）：

| 事实 | 说明 |
|------|------|
| **稳定版来源** = `~/.agate/current/` | **不是**开发 checkout——改开发 checkout 的 `agate/` **不影响** hook/工具链判定（该耦合已在 v0.73.0 解除；见「改动通道」——**这正是 worktree 不再是必需项的原因**） |
| hook 是**固定解析入口** | `.git/hooks/*` → `~/.agate/scripts/resolve-entry.py`，运行时按项目 `.agate-version` 解析版本再 exec——**切版本无需重装 hook** |
| 项目可**钉版本** | 项目根 `.agate-version` 写 `agate: vX.Y.Z`；不写则用 `current`。⚠️ 声明未安装版本 → **警告 + 回退全局**（exit 0），须用 `agate-resolve.py` 确认实际解析 |

**安装 / 迁移 / 更新 / 回退 / hook 重装时机 / 根 `scripts/` 维护语义** → 权威源 `agate/UPGRADING.md`「版本管理生命周期」节（单一权威口径），本文件不重复。

**历史**：本机 2026-09-18 起使用版本管理布局（稳定版与开发 checkout 解耦）；软链形态的 `~/.agate` 自 v0.73.0 起不再支持，迁移指引见 `agate/UPGRADING.md`「v0.73.0」节。

## 改脚本的工作流

0. **新增 CHECK 上线前先全量扫描存量**：新增 CHECK/规则前，先对既有协议文档与数据面做全量扫描，确认新规则不误伤存量条文（DEBT0025）
0a. **爆炸半径（改前/改后差分）必须在工作区副本上跑，不得对着真实仓库跑**——
    判据脚本有**写副作用**：`check-judge-verdict.py` 每次运行都会往 `<task>/gate-events.jsonl`
    **追加一条 `judge_verdict` 事件**（实测：跑一次 31 行 → 32 行）。全量差分 = 每个任务跑两遍
    ⇒ 往真实账本写入成批**不属于任何真实运行的**事件，且账本是 **append-only + `prev_hash` 链**，
    追加会改写后续哈希 ⇒ **审计链失真、轮次计数偏移**。
    **做法**：`cp -r agate-workspace/tasks /tmp/<副本>` + 脚本同样取副本，`AGATE_ROOT` 指向副本协议根；
    跑完核验真实仓库 `git status --porcelain` 为空。
    **先例**：2026-10-03 独立评审做全量差分时直接跑在克隆上，弄脏 16 个文件（其自述）；
    同日的作者侧 R6 因先建副本而未污染（事后 `git status` 实测为空）。
    **同理适用于任何「拿存量任务当输入」的批量实验**——先问一句「这个脚本会不会写数据」。
    **项目固定资产（RM-AG0109）**：本条的「在副本上差分 + 跑前跑后核验原仓干净」已有**可执行实现**——
    `docs/design-notes/r6-differential.sh` + `docs/design-notes/r6-allowlist.yaml`（TAG0050 复盘沉淀，
    自带**跑前/跑后「原仓库干净」自核验**）。做「改前/改后行为差分」时**直接用它们**，不要每次手写：
    ```bash
    bash docs/design-notes/r6-differential.sh --corpus <副本仓库路径> [--allow <允许差异清单>]
    ```
    （脚本**只认选项** `--before/--after/--corpus/--allow`；`--allow` 缺省即用同目录的
    `r6-allowlist.yaml`。⚠️ 该脚本位于 `docs/design-notes/`，**不在** `agate/scripts/` 的
    CHECK 9/CHECK 10 扫描面内 ⇒ 其接口正确性**无机械守护**，改动后请手动核对本节。）
0b. **推之前本地彩排 CI 回放**：`agate-ci-verify.py` 的 `--base` **必填**（不再从 `HEAD`/`origin` 推断——push 到默认分支时 `merge-base` = HEAD 自己 ⇒ 会用新协议回放历史提交致误报）。两条口径都要跑：
    ```bash
    python3 agate/scripts/agate-ci-verify.py --base "$(git merge-base HEAD origin/main)"   # PR 口径
    python3 agate/scripts/agate-ci-verify.py --push --base "$(git rev-parse origin/main)"  # push 口径
    ```
1. **先加失败测试确认红** → 改脚本转绿
2. `python3 agate/scripts/check-protocol-consistency.py` 必须 0 ERROR（`--strict` 连 WARNING 都阻断；`--strict-errors-only` 只按 ERROR 判失败，docs-only PR 用它）
3. `bash agate/tests/scripts/count-tests.sh` 确认用例数未漂移
4. 新 bug 先写 `regression/` 测试再修
5. 暂存区含 self-gate 触发文件时，commit message 须含 `self-gate-review:` 路径或 `self-gate-skip:` 理由（commit-msg hook 检查，WARNING 不拦截）；触发文件面见 `SELF-GATE.md`
6. **新增 / 改名 `agate/scripts/` 下文件时**：先读 `agate/scripts/README.md`「新增脚本登记面」节——该节逐面标注**机械门禁**与**团队约定**（真门禁只有 `CHECK9-coverage` 与 SG.6，两者共用同一判据 `uncovered_gate_scripts()`）。⚠️ `agate/scripts/README.md` 属 CHECK 10 扫描面：**别在该文件里写不存在的脚本名**，会判 ERROR（2026-09-29 实测踩过一次）

## Gate 脚本分层

- 所有 `git diff` 用 `--cached`，不用 `HEAD~1`——pre-commit hook 运行时 commit 还没创建
- `grep -c || echo 0` 后必须 `| tail -1`——grep 无匹配 exit 1，`|| echo 0` 产生双行
- `printf '%b' "$VAR"`，不用 `printf '%s'`（不解释 `\n`）也不用 `printf "$VAR"`（SC2059）
- Python 调用用 `os.environ`，不用 `open('$VAR')`——shell 注入风险
- 所有脚本 `set -euo pipefail`
- `agate_common.py` 是公共函数库（被 import，不直接执行）：`write_gate_result` / `read_state_phase` / `read_state_task_id` / `resolve_workspace` 等
- 3 个 hook 是 sh 薄壳（`pre-commit-gate.sh` / `commit-msg-self-gate.sh` / `pre-push-gate.sh`），只做 AGATE_ROOT 自定位 + python 探测 + exec py 主程序；python 探测支持 `AGATE_PYTHON` 显式覆盖（Windows Store python3 占位符规避，DEBT0014）

## 依赖

运行 Agateon 只需系统 `python3` + `pyyaml`；开发 Agateon 本体另需 `ruff`（CI 锁 `ruff==0.16.4`）。完整清单与版本锁定见 `pyproject.toml` + `.github/workflows/protocol-tests.yml`，不在此重复。

## 测试约定（平台无关是硬约束）

- 测试**不得硬编码单平台假设**：不裸 `PATH="/usr/bin:/bin"`、不裸 `python3`（探测 `python3|python`）、不假设 POSIX symlink 语义（Windows `ln -sf` 退化为复制）、不用 `/tmp`（用 pytest `tmp_path` fixture）
- 平台差异场景**按平台分支断言**（Linux 断软链，Windows 断"复制模式 + WARNING"）或用模拟环境覆盖
- Linux 全量覆盖；Windows CI 只跑 `-m windows_smoke` 冒烟（每文件第 1 个用例 + 平台敏感关键词用例）
- fixture 细节读 `agate/tests/conftest.py`；CI 无 `~/.agate`，conftest 用 `AGATE_ROOT` env 覆盖（本地可设）或从 tests/ 上溯反推

## dogfooding 工作流（Agateon 自身改造任务必读）

> **触发块**：任何 Agateon 自身改造任务（TAG0004+）**决定开 worktree 时**，必须先读（**单任务串行可不开**——见「改动通道」轴 B）：
> - 构建流程：`docs/guides/worktree-dogfooding-guide.md`（10 步标准流程）
> - 交接单模板：`agate/assets/templates/handoff-template.md`（复制到 worktree 根 `HANDOFF-{Txxx}.md` 填写）

- **工具选择（不是目录选择）**：gate/卡片一律用 `~/.agate`（稳定版，与 hook 判定同源）；`check-protocol-consistency.py` 用**本 checkout 自己的**（检查对象是本次改动）。**跑 gate 用稳定版 / 改代码在本 checkout** ——两句都是"调哪个脚本"，与你在哪个目录无关
- **worktree 非必需**（2026-09-29 更正）：v0.73.0 版本布局后稳定版来源 = `~/.agate/current/`，与任何 checkout 解耦（解析链 `AGATE_ROOT env` > `AGATE_HOME` > `.agate-version` > `current`，**无 cwd 相对回退**；实测 `AGATE_ROOT=~/.agate/vX.Y.Z/agate`）→ **改本 checkout 的 `agate/` 不影响 gate 判定**。worktree 的原始理由（避免"用未验证的新 gate 判自己"）**已结构性解除**；仍值得用的理由 = **并行任务 / 与 main 隔离 / 探针产物隔离**。单任务串行可直接在开发 checkout 的分支上做（SELF-GATE 改动仍须独立评审——那是 `self-gate-review:` 机制，与 worktree 无关）
- **gate 工具 ≠ 检查对象**：commit hook 用 `~/.agate`（稳定版）判定；但 `check-protocol-consistency.py` **必须用本 checkout 自己的**（`python3 agate/scripts/check-protocol-consistency.py`——检查对象是本次改动的协议文件；用 `~/.agate` 的会扫到稳定版目录 `~/.agate/current/`，而非你的改动）
- **编排/派发类工具一律用 `~/.agate/scripts/` 稳定版**：`agate-inject-card.py` / `agate-render-dispatch-prompt.py` / `agate-next-card.py` 等有 AGATE_ROOT 自解析逻辑，worktree 相对路径调用会读到 worktree 正在修改的协议卡片，把未发布的新机制注入任务（TAG0016 教训）
- `~/.agate` 脚本显示**稳定版上下文**（`agate-summary.py` 显示 `AGATE_ROOT=~/.agate/vX.Y.Z/agate` + 版本号，**不是**你的 worktree/开发 checkout 状态——后者用 `git log`/`git status` 看）

**工具纪律（本环境实战验证，T001/TAG0004 起）**：
- bash 一律加 `timeout`（外层 `timeout N cmd`，N 按预期耗时 30-90s），工具 timeout 参数同步设——无 timeout 的 bash 多次被 abort/挂起
- 单步串行不并行 bash（并行是 abort 高危）；卡住就换路不重试同一 bash，改用 read/grep/glob 工具（不走 bash 通道）
- 全量 pytest 分 unit/regression/integration 片跑、每片大 timeout、片内加 `-n auto` 并行（约 3.5x 提速；套件按隔离设计可安全并行）。**完整 CI 口径**（含 flaky 兜底的 `--reruns` 与所需插件）见 `agate/tests/README.md`——本机验证前先对齐，否则可能把已知 flaky 当新缺陷追；gate/consistency 单跑
- 输出控制在几十行内；**先看全输出再分析，不用 `tail`/`head` 截断**（count-tests 教训：数字被 tail 吞掉误判）。
  ⚠️ **同类错误已第二次发生**（2026-09-29）：查「既有实现/既有测试是否已覆盖」时用了
  `grep -rn "AGATE_PYTHON" agate/tests/ | head -6`，**`head -6` 把 `test_pre_commit_hook.py` 的命中截掉**，
  遂误判「此前只有文档断言测试」并据此写进债务关闭理由（被独立评审证伪）。
  ⇒ **纪律细化：凡用 grep/rg 的命中数做判断依据（尤其「有没有既有覆盖」这类否定性结论），
  必须先看 `-c` 计数或全量列表，再决定是否截断展示**；截断仅用于**展示**，不得用于**判断**。
- commit 前检查 hook 会跑什么：pre-commit 按 .state.yaml phase 跑 check-gate，commit 时 phase 应与本次产出一致（P1 产出 → phase=P1 再 commit），否则 hook 拦截
- hook 在共享 git 目录：worktree 的 `.git/hooks` 为空，hook 实际在 `<主 checkout>/.git/hooks/`（pre-commit / commit-msg / pre-push 软链已装），改 hook 装那里。权威取值 `git rev-parse --git-path hooks`（`core.hooksPath` 覆盖时也认）——`install-hook.py` / `agate-setup.py` 据此安装与卸载，故 **worktree 内可直接跑接入/卸载命令，无需按 worktree 各装一次**；反之在 worktree 里 `--uninstall` 会清掉主 checkout 的 gate（仓库级动作，多任务并行别顺手卸）；若 `core.hooksPath` 指向多仓共用目录，`--uninstall` 还会**跨仓库**摘掉别的仓库的 gate（该情形会显式告警）
- CI 等待用 `gh pr checks <PR> --watch [--fail-fast]`，不手写 jq 轮询（2026-08-18 教训）
- **docs/site 改动走快路径、不被全量 CI 卡死的机理与准则**：见 `docs/guides/ci-docs-only-playbook.md`（2026-08-26：`on:[push,pull_request]` 双跑 + 建分支 push 的 `before` 全零致 fast-pass 失效，已修为 detect-docs-only 对全零 before 回退 diff 对 origin/main）
- git 脚本不在 bash PATH 时用绝对路径：`/home/kity/bin/git-to-pr` / `/home/kity/bin/git-to-main`（非交互 shell 不读 bashrc，2026-08-18 确认）

## 版本发布清单（教训浓缩）

> **发布不在任务状态机内**：任务止于 READY（**READY 前置 = 交付物 + CHANGELOG `[Unreleased]` 含 task_id + `bump_type` 意图 + 交付收尾 + CI 全绿（含 push 口径）；不含 version bump / tag**）。发布（打 tag → 建 Release）是**独立流程**，由**人工授权**触发（当前实现 = `.github/workflows/release.yml` 的 `workflow_dispatch`）；**不可逆外部动作（push / PR / merge / tag / Release / 改分支保护）须用户授权，不得由 agent 自动执行**。

1. pytest 全绿 + 0 consistency ERROR + 0 shellcheck error（用例数以 `count-tests.sh` 为准）
2. 更新 `README.md` version badge + `CHANGELOG.md` [Unreleased] → 新版本号
3. **更新 `agate/UPGRADING.md` 新增本版本章节**——无破坏性变更也写"（无破坏性变更）"（v0.62.0 教训：漏写章节）
3a. **公告约束（RM-AG0108 / DEBT0051）**：**不得预告「未排期能力」的实施版本号**——`UPGRADING`/`CHANGELOG`/`README` 里写「到截止版本 vN 改 exit 1」「vN 将硬切」这类承诺前，**必须**在同一提交登记 **RM 或 DEBT（给 owner）** 并在 `roadmap` 可见（否则公告发出即无主、到期无人兑现——TAG0042 公告 v0.80.0 硬切、TAG0050 P8 撞上该版本号才暴露，见 RM-AG0102）。**确需预告时**：写清 owner 条目 id，并接受「到期未兑现即欠账」。
4. **先合 release PR → 合并后 main CI 绿 → 再打 tag**（顺序不可颠倒；打 tag 前先过发布门）：release PR 走普通 merge（`--no-ff`，禁 squash，见下方同名条）；合并后确认 main CI 全绿、发布门（目标提交 CI success + tag↔提交一致 + `check-protocol-consistency.py` 的检查 7/13 均 0 ERROR + roadmap RM `done`）通过后，**由人工**执行 `git tag vN.N.0 && git push origin vN.N.0`——`git push` 不带 tag **默认不推送 tag**（v0.51.0 教训）；推送后 `git ls-remote --tags origin vN.N.0` 验证远端到达
5. CHECK 7（version badge vs **CHANGELOG 最新已发布版本**，v0.78.2 起**不再依赖 git tag**）自动通过；CI ruff job 绿（`ruff==0.16.4`，与本地 `~/.venvs/agate-dev/bin/ruff` 对齐，RM-AG0037 required check）
5a. **Release 校验（tag 与 Release 双轨，TAG0037）**：推送 `vN.N.0` 后 `.github/workflows/release.yml` 自动构建并创建 GitHub Release；`gh release view vN.N.0` 须存在，且资产至少含 3 个 tarball——本体 `agateon-vN.N.0.tar.gz` 与两平台 offline 包（`agateon-vN.N.0-offline-linux-x86_64.tar.gz`、`agateon-vN.N.0-offline-windows-x86_64.tar.gz`），另有 `SHA256SUMS`（仅防下载损坏，不认证发布者）。
   - **补救（tag 已推而 Release 缺失）**：release workflow 已支持 `workflow_dispatch`（人工授权入口），可人工重跑；若仍失败，本地用同一打包脚本重建：`python3 agate/scripts/agate-release.py build --tag vN.N.0 --repo . --outdir <dist> --notes-out <notes.md> --expect-sha <tag 提交 SHA>`，再 `gh release create vN.N.0 <dist>/* --verify-tag --title vN.N.0 --notes-file <notes.md>`。Release 已存在时重跑会失败，须先确认其属本次创建再 `gh release delete`。
   - **建议（非代码项）**：为 `v*` tag 启用 GitHub tag Ruleset / tag 保护，只允许维护者创建 tag（release workflow 以 tag push 为唯一触发器）。
6. **release PR 合并后最终验证（G-5）**：`git fetch origin && git describe --tags --abbrev=0 origin/main` == vN.N.0；`git merge-base --is-ancestor vN.N.0 origin/main` 返回 0；合并后 push 的 CI 全绿；`gh release view vN.N.0` 显示 Release 存在且含上述资产
   - ⚠️ **`--abbrev=0` 不可省**（2026-10-02 实测更正）：不带它时 `git describe` 会返回 `vN.N.0-<n>-g<sha>`（tag 之后每多一个 commit 就变一次），**该判据恒不成立**——v0.77.0 实测得到 `v0.77.0-3-gd666d4b`。
     - **失准范围（据实，勿扩大）**：**活等式判据面**上仅本条如此（本文件下方「release PR 必须普通 merge」条仍用 `--abbrev=0`）；⚠️ **v0.78.2 起 `check-protocol-consistency.py` CHECK 7 已改为 tag 无关、不再用 `git describe`**，故不再属本条失准面。但**历史任务记录里有多处同款副本**（`agate-workspace/tasks/{TAG0020,0027,0028,0029,0030}*/P8-release.md` 等 + `archived/docs-2026-08/HANDOFF-DOGFOODING-3TASKS.md`），它们是 frozen 快照、**本次不回改**，但**会被后来者照抄**——接手 G-5 时请以本条为准。另有 `docs/guides/worktree-dogfooding-guide.md` 两处用它**看输出**（非等式判据），可辩护。

**版本引用文件清单（Agateon 仓库特有，通用 P8 卡不覆盖）**：README badge / CHANGELOG / UPGRADING 章节 / 稳定版引用（文档优先写"稳定版"不写死版本号）。

**CI 一致性失败诊断（E-3，v0.51.0 教训）**：本地绿 CI 红 → 先拉 CI job 完整日志（`gh api repos/{owner}/{repo}/actions/jobs/{id}/logs`）看真实 FAIL 的 `CHECK N` 归属，**禁止臆测根因**；（v0.78.2 起 CHECK 7 为 badge↔CHANGELOG，不再查 tag——tag 指向问题改由 `release.yml` 的「Verify tag points to matching commit」步拦）。

**release PR 必须普通 merge（`--no-ff`），禁止 squash**：发布顺序统一为「**先合 release PR → 合并后 main CI 绿 → 后打 tag → Release**」——tag 打在 main 的合并提交上，**G-5 验证**用 `git describe --tags --abbrev=0 origin/main`（须 == vN.N.0）+ `git merge-base --is-ancestor vN.N.0 origin/main` 返回 0；squash 会改写发布提交的 SHA（v0.31.0 事故：tag 与 main 分叉、describe 回退旧版），故禁止。（v0.78.2 起 CHECK 7 不再依赖 tag，该规则由 G-5 单独支撑。）若确实用了 squash：`git tag -f vN.N.0 <main-commit> && git push origin vN.N.0 --force`。

**发布失败处置**（发布后/发布中发现问题的统一口径）：**先评估「回退 tag/Release 重打」**——撤回远端 tag（`git push origin :refs/tags/vN.N.0`）、删除 GitHub Release（`gh release delete vN.N.0`），修正后按上清单重新打 tag（`git tag -f`）/重建 Release；**仅当该 tag/Release 已被外部消费**（已有人基于它构建、下载或引用）**才改用出补丁版本**（不回退已发布版本，避免破坏消费者）。**不可逆外部动作（撤/重打 tag、删/建 Release、push）须用户授权后人工执行**，不得由 agent 自动触发。
