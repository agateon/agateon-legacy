# Agateon 升级指引

> 面向**已有 Agateon 项目**（已用旧版 Agateon 跑过任务）升级到新版本。
> 新接入项目不用看这里，直接读 `SETUP.md`。
> 升级前先读：`CHANGELOG.md`（本版本的变更）+ 本文件（旧数据怎么处理）。

---

## 核心原则：不动则无感

Agateon 的校验器（`agate-state-yaml-check.py` 等）**只在 .state.yaml 被 git add 暂存时才触发**（pre-commit 机制），不是扫描所有任务目录。所以：

- **旧任务数据（已完成/归档）如果不动它，升级后零检测触发、零问题**
- 只有"**要继续推进的进行中任务**"和"**新任务**"需要符合新版本规范

**升级最小动作**：`python3 ~/.agate/scripts/agate-install.py latest` 装新版（幂等）+ 按需重跑 `install-hook.py`（见下文「hook 重装时机」），其余按需。

---

## 控制面运行时接入与迁移（双模无感演进）

控制面运行时（`agate/scripts/agate-rt.py` 及 `agate/{core,profiles,runtime,adapters,assurance,interfaces}`）与既有 Markdown 协议采用**双模隔离**设计：

- **零改写共存**：控制面状态独立存储在项目根 `.agate-runtime/`（已被 `gitignore-fragment.txt` 忽略），绝不修改既有 `agate-workspace/tasks/`、`phases.yaml` 或 git hooks。
- **历史只读导入**：运行 `python3 agate/scripts/agate-rt.py import-legacy --tasks-dir agate-workspace/tasks` 可将历史 Markdown 任务与 `gate-events.jsonl` 只读导入本地 SQLite，便于在 Web UI / CLI 中统一检索。
- **账本只读导出**：运行 `python3 agate/scripts/agate-rt.py export-ledger --task-id <ID> --output <DIR>` 可导出通过 `check-events.py` 校验的标准哈希链 `gate-events.jsonl`。
- **备份与零成本回退**：备份 `.agate-runtime/runtime.db`（或使用 `sqlite3 .agate-runtime/runtime.db ".backup backup.db"`）即可持久化控制面数据；若需退回纯 Markdown 模式，直接删除 `.agate-runtime/` 即可，无需数据迁移。

---

## 1. 通用升级步骤

```bash
# 1. 升级 Agateon 本体（~/.agate 是版本管理根目录，装最新版并切 latest/current 指针；幂等）
python3 ~/.agate/scripts/agate-install.py latest

# 2. 重装 hook（通常无需：hook 经固定解析入口跟随版本；仅薄壳变更 / Windows 复制模式才重跑，见「hook 重装时机」）
python3 ~/.agate/scripts/install-hook.py

# 3. 验证版本
python3 ~/.agate/scripts/agate-summary.py   # 应显示新版本号
```

**符号链接 vs 复制模式**：
- **符号链接**（Linux/macOS 标准）：协议本体升级后自动生效，无需额外操作
- **复制模式**（Windows 无符号链接权限）：协议本体与平台身份文件的**修改不会自动同步**到项目副本，需重跑对应安装/接入命令刷新（协议本体重跑 `install.sh`；平台身份重跑 `agate-setup.py`——见 SETUP.md 步骤 2）
- **orchestrator 注册**：软链方式自动跟随；复制方式需**重跑 `python3 ~/.agate/scripts/agate-setup.py`** 刷新（`cp` 是旧手工步骤，已被该命令取代）

---

## 版本号公告约束（RM-AG0108 / DEBT0051）

本文件（及 `CHANGELOG` / `README`）中**不得预告「未排期能力」的实施版本号**——例如「到截止版本
`vN` 改 exit 1」「`vN` 将硬切」。这类承诺一经写出即**无 owner**、到期无人兑现，等到该版本号被
其它任务占用才暴露（TAG0042 公告 `v0.80.0` 硬切、TAG0050 P8 撞上该版本号才暴露，见 RM-AG0102）。
**确需预告时**：必须**同一提交**登记 `RM`/`DEBT`（owner）并在 `roadmap` 可见，写明 owner 条目 id。

## 版本管理生命周期

> 本节是版本管理布局（`~/.agate/` = 版本管理根目录：`repo/` + `vX.Y.Z/` + `latest`/`current` 指针 + 根 `scripts/`）下
> **安装 / 迁移 / 更新 / 回退** 四个动作，以及 hook 重装时机、根 `~/.agate/scripts/` 维护语义的**单一权威口径**。
> UPGRADING 其余版本历史节、`README` 快速上手、`SETUP.md` 升级节遇到分歧一律以本节为准。

### 安装 / 迁移 / 更新 / 回退对照表

| 动作 | 命令 / 行为 |
|------|-------------|
| 安装（新机，在线）| `curl -sSL .../install.sh \| bash`（无参与 `install.sh --versions` 等价：建 `repo/` 主克隆 + 首个 `vX.Y.Z/`（**本体包形态**，见「版本目录结构契约」）+ `latest`/`current` 指针 + 根 `scripts/` 副本；`~/.agate` 已是软链则 fail-closed，提示下方迁移三步）|
| 安装（无 git / 内网）| 见「portable 安装」（Release 本体 tarball + `--adopt`）或离线 bundle（`agate-pack-offline.py` 打包 → `install-offline.py` 安装）|
| 迁移（旧软链 → 版本管理）| 三步（与 `agate-install.py` fail-closed 文案同源）：`mv ~/.agate ~/.agate.bak` → `mkdir -p ~/.agate` → `install.sh --versions` |
| 更新 | `python3 ~/.agate/scripts/agate-install.py latest`（**幂等**：重复执行不报错、不重复建版本目录、`latest`/`current` 指针幂等切换；是否需重跑 `install-hook.py` 见下方「hook 重装时机」）|
| 回退 | 见下方「回退（两种场景，不可混用）」 |

**唯一布局**：v0.73.0 起只有版本管理布局（旧单软链安装形态已移除，见 §3 `v0.73.0`）。更新入口统一为 `agate-install.py latest`，**幂等**（+ 按需重跑 hook）。

#### 回退（两种场景，不可混用）

> ⚠ **`agate-install.py vX.Y.Z` 只把版本目录装进版本根，不建/不改 `latest`/`current` 指针**（该命令的职责是"预装版本"，改变全局默认是 `latest` 的职责）。因此"装完旧版"本身**不构成回退**——必须再做下面之一，否则**若版本根本无指针，解析会失败**（`agate-resolve.py` 报 `无可用 AGATE_ROOT`）。

| 场景 | 你要谁用旧版 | 步骤 |
|------|-------------|------|
| **A. 单项目回退** | 只有某个项目 | ① `python3 ~/.agate/scripts/agate-install.py v<旧版本>`（预装）② 在该**项目根**写 `.agate-version`：`agate: v<旧版本>` ③ 验证：在该项目内跑 `python3 ~/.agate/scripts/agate-resolve.py`，确认 `AGATE_VERSION=v<旧版本>` |
| **B. 全局回退** | 所有未声明版本的项目 | ① 同上预装 ② 切换全局指针：`ln -sfn v<旧版本> ~/.agate/current`（Windows 复制模式则把文本指针内容改为 `v<旧版本>`）③ 验证：`python3 ~/.agate/scripts/agate-resolve.py` 应报 `AGATE_REASON=全局 current` 且版本正确 |

**两条都要做的验证**（回退失败的最常见原因是漏了第 ③ 步）：

```bash
python3 ~/.agate/scripts/agate-resolve.py     # 输出 AGATE_ROOT / AGATE_VERSION / AGATE_REASON
```

**回滚回退**：`python3 ~/.agate/scripts/agate-install.py latest`（把 `latest`/`current` 指回最新发布版，幂等）。

**卸载旧版**：`python3 ~/.agate/scripts/agate-install.py --uninstall v<旧版本>`（含项目引用保护扫描——若仍有项目 `.agate-version` 引用它会拒绝）。


### 版本目录结构契约

> 本小节是 `vX.Y.Z/` 版本目录**应有内容**的权威口径（在线安装 / 离线安装 / portable 安装三条路径产出同一结构）。
> 设计意图：版本目录只装"协议本体 + 少量登记根文件"，不再是整仓检出。

**(a) 版本根结构**（`AGATE_HOME` 指向这一层，必须是**实体目录**，不能是软链）：

```
~/.agate/
├── vX.Y.Z/                    # 一个已安装版本；顶层条目集合固定（见 (b)）
│   ├── agate/                 # 本体，目录名固定 agate/；协议根 = <版本目录>/agate
│   ├── CHANGELOG.md           # 登记根文件（agate-summary 会话启动探测 <root>/../CHANGELOG.md）
│   ├── LICENSE                # 登记根文件（MIT 要求所有副本带许可声明）
│   └── NOTICES.md             # 登记根文件（role-system.md 引用）
├── latest  → vX.Y.Z           # 指针（POSIX 软链 / Windows 文本指针）
├── current → latest           # 指针
├── scripts/                   # 根入口副本（agate-install 从版本协议根 scripts/ 同步）
└── repo/                      # 可选：仅在线安装存在（git 对象库，用于装任意历史 tag；离线 / portable 无）
```

**(b) `vX.Y.Z/` 顶层条目集合** = {`agate/`} ∪ {`CHANGELOG.md`、`LICENSE`、`NOTICES.md`} ∪ 已登记隐藏元数据（**当前为空**——没有任何隐藏条目获准）。**未登记的顶层条目 = 违约**（`verify_dir` 可机械判定）。README 系列、`pyproject.toml`、`SELF-GATE.md`、根 `AGENTS.md` / `CLAUDE.md`、`install.sh`、`.git*`、`HANDOFF-*.md`、`.github/`、`site/`、`docs/`、`archived/`、`agate-workspace/` 等**均不入包**。

**(c) 本体目录名固定为 `agate/`**（无配置项、无扩展点）。既有整仓形态的版本目录（v0.73.0 之前经 `git worktree` 检出，顶层含 `agate/` 与 `agate-workspace/`、`docs/` 等）仍由 `_protocol_root` 命中 `<版本目录>/agate`，**不迁移、不归一化**；新旧形态共存靠项目 `.agate-version` 钉版或 `current` 指向。

**(d) 边界清单单一来源**：`agate/scripts/agate_package.py`（`boundary_lines()`）。下面的块由它渲染，文档与来源不得各自维护（测试断言块内条目集合与来源逐行一致）：

```
include agate/
exclude agate/tests/
exclude **/__pycache__/
exclude *.pyc
exclude *.pyo
root-file CHANGELOG.md
root-file LICENSE
root-file NOTICES.md
```

**安装态与运行后态**：契约约束的是"安装器交付的内容"。运行版本目录内 `agate/scripts/*.py`（含 hook 正常运行）时 Python 运行时会写入 `__pycache__/*.pyc`，这**不属违约**——`verify_dir` 与全部"文件集合比较"都忽略 `__pycache__` 目录与 `*.pyc` / `*.pyo`，安装器自身不产生字节码。

**并发**：不支持对同一版本根并发安装同一版本（单用户工具，未实现文件锁）。

### portable 安装（Release tarball，无需 git）

适用：无 git、无法访问 GitHub 仓库、只想从 Release 拿一个包解压即用的机器。**依赖**：`python3`（≥ 3.8）与 `pyyaml`（`python3 -m pip install pyyaml`，内网可用离线 bundle 提供的 wheel）、`sha256sum`（macOS 用 `shasum -a 256`）与 `tar`。**无需 git**，但 `agate-changes.py` 等依赖 agate git 仓库的工具在该形态下不可用；安装 hook（`install-hook.py`）需要 bash。

下载指引：从 GitHub Release 页面下载**推荐资产** `agateon-vX.Y.Z.tar.gz`（本体）与 `SHA256SUMS` 放到同一目录；GitHub 自动生成的 **Source code** 压缩包是**整仓**快照，不是安装包，请勿用它安装。下面的命令**在下载目录中执行**（把 `vX.Y.Z` 换成实际版本）：

```bash
AGATE_HOME="${AGATE_HOME:-$HOME/.agate}"
while [ "${AGATE_HOME%/}" != "$AGATE_HOME" ]; do AGATE_HOME="${AGATE_HOME%/}"; done
[ ! -L "$AGATE_HOME" ] || { echo "AGATE_HOME 是软链，请先按迁移三步处理"; false; }
sha256sum -c SHA256SUMS --ignore-missing          # macOS：shasum -a 256 -c SHA256SUMS
mkdir -p "$AGATE_HOME" && mkdir "$AGATE_HOME/vX.Y.Z"   # 已存在则失败：先 --uninstall 该版本或换目录
tar -xzf agateon-vX.Y.Z.tar.gz -C "$AGATE_HOME/vX.Y.Z"
python3 -B "$AGATE_HOME/vX.Y.Z/agate/scripts/agate-install.py" --adopt vX.Y.Z
python3 -B "$AGATE_HOME/scripts/agate-install.py" --check --portable
```

- **`-B` 的原因**：避免从版本目录内运行脚本时留下 `__pycache__`（污染安装态，见上文契约）。前三行 shell 守卫在解压**之前**挡住软链基址（`--adopt` 内的软链守卫是第二道，晚于 `mkdir` / `tar`）。
- **`--adopt vX.Y.Z`**：纳管已就位的版本目录——校验其符合契约、写 `latest` / `current` 指针并同步根 `scripts/`，**不碰 git、不联网**。`--check --portable` 是 portable 口径的环境探测：必需项仅 `python3` + `pyyaml`，`git` / `bash` 缺失只提示。
- **完整性说明（如实）**：`SHA256SUMS` 与资产同处一个 Release，**只能发现下载损坏，不提供发布者身份认证**（发布者账号被攻破时无法防护）。需要更强保证请从 git tag 自行构建（`agate-release.py build`，产物可与资产逐成员比对）或经第二渠道核对哈希。离线 bundle（`agateon-vX.Y.Z-offline-<平台>.tar.gz`，含依赖 wheel，经 `install-offline.py` 安装）同此口径。

### 路径层次与解析优先级（易混淆点）

> 本节回答高频混淆：`~/.agate` / `current` / `AGATE_HOME` / `AGATE_ROOT` / `.agate-version` 各是什么、什么关系。

**① 三种性质不同的东西，勿混为一谈**：

| 名字 | 性质 | 说明 |
|------|------|------|
| `~/.agate` | **文件系统实体** | 版本管理根目录（**不是**协议根） |
| `current` / `latest` | **指针** | POSIX 软链；Windows 无符号链接权限时为文本指针文件（内容 = 目标版本目录名） |
| `AGATE_ROOT` / `AGATE_HOME` | **环境变量** | 解析链前两层，见下表 |
| `.agate-version` | **项目侧声明文件** | asdf 模式，cwd 向上查找 |
| `AGATE_VER_ROOT` | **不是环境变量** | 仅 `install.sh --versions` 内的**本地变量**（取值 `${AGATE_HOME:-$HOME/.agate}`）。命名刻意区别于 `AGATE_HOME`，避免把环境变量遮蔽为本地赋值 |

**② 目录层次（版本管理布局）**：

```
~/.agate/                    ← 版本管理根（AGATE_HOME 指向这一层）
├── vX.Y.Z/                  ← 已安装版本目录
│   └── agate/               ← 协议根（AGATE_ROOT 指向这一层；scripts/ assets/ 在此）
├── latest  → vX.Y.Z         ← 指针
├── current → latest         ← 指针（可多级跳）
├── repo/                    ← 可选：仅在线安装存在（从 origin clone 的 git 对象库，用于装任意历史 tag）
└── scripts/                 ← 入口副本（hook 安装目标；随安装刷新，见下一节）
```

> ⚠ **`~/.agate` ≠ 协议根**，多一层版本目录。新契约形态（本体包）与 v0.73.0 之前已装的整仓形态（`git worktree` 检出，含 `agate-workspace/`、`docs/` 等）下，协议根**都是** `<版本目录>/agate`；仅当 `<版本目录>/scripts/` 直接存在（「根即协议」部署）时才以 `<版本目录>/` 本身为协议根，该探测优先——两者均由 `_protocol_root` 探测序兼容，已装的旧形态无需迁移。

**③ 解析优先级（三层，自上而下，实测验证）**：

| # | 来源 | 指向的层次 | `AGATE_REASON` 字样 |
|---|------|-----------|-------------------|
| 1 | `AGATE_ROOT` env | **协议根**（直接指定，跳过版本解析） | `AGATE_ROOT 环境变量覆盖` |
| 2 | `AGATE_HOME` env | **版本根基址**（换"版本仓库在哪"） | 其后各层的字样（如 `全局 current`） |
| 3 | 项目 `.agate-version` | 版本号（在基址下找同名版本目录） | `引用 .agate-version` |
| 4 | `current` 指针链 | 版本目录 → 协议根 | `全局 current` |

**`AGATE_ROOT` 与 `AGATE_HOME` 的关键差别**（最易混）：

| | `AGATE_ROOT` | `AGATE_HOME` |
|---|---|---|
| 指向 | **协议根**（其下直接是 `scripts/`、`assets/`） | **版本根**（其下是 `vX.Y.Z/` 与指针） |
| 类比 | "用哪份协议" | "版本仓库在哪" |
| 典型值 | `~/.agate/v0.71.1/agate` | `~/.agate` |
| 误用后果 | 指向版本根 → 找不到 `scripts/` → fail-closed（调用方会报错） | — |

**项目钉版本**：项目根写 `.agate-version`（内容 `agate: vX.Y.Z`），cwd 向上查找（子目录自动继承）。⚠ **声明未安装的版本 / 格式非法 → stderr 警告 + 回退全局 `current`（exit 仍 0，不阻断）**——即"以为锁定了 vX.Y.Z，实际跑的是 current"。切换后须用 `agate-resolve.py` 确认实际解析（输出 `AGATE_ROOT` / `AGATE_VERSION` / `AGATE_REASON` 三行）。

**hook 的实际解析链**（真正生效处）：

```
git commit
  → .git/hooks/<hook>          （软链 → <版本管理根>/scripts/<hook>.sh）
  → resolve-entry.py           （固定入口，不随版本变）
  → resolve_hook_root()        （与 resolve_agate_root 同一解析链，走上面三层）
  → exec <解析到的协议根>/scripts/<gate>.py
```

### hook 重装时机（统一口径）

`install-hook.py` 安装的是**固定解析入口** `resolve-entry.py`（一段薄壳 `.sh` + 一个不随版本变的 Python 入口），
运行时按项目 `.agate-version` 解析版本再 exec 对应版本的 gate。因此：

- **切版本 / 升级通常无需重跑 `install-hook.py`** —— resolve-entry 固定入口机制下，改 `.agate-version`
  或跑 `agate-install.py latest` 都不改动 `.git/hooks/` 里的入口。
- **仅两种情况才重跑**：① hook 薄壳（`.sh`）本身有变更；② Windows 复制模式（hook 是复制品、不自动跟随，
  须重跑 `python3 ~/.agate/scripts/install-hook.py`）。

此口径统一收敛 v0.60-0.62 与 v0.66-0.68 历史节中「升级须重跑 `install-hook.py`」的旧表述——历史节叙事保留，实际以本节为准。

### 根 `~/.agate/scripts/` 维护语义（决策 B1：副本）

版本管理布局下 `~/.agate/scripts/` 是一份**副本**（不是软链），由 `agate-install.py`（含 `latest`）在每次
安装 / 升级时重建刷新，内容 = 从当前 `current` 版本协议根的 `scripts/` 目录**单源** `copytree` 出的一份副本
（该目录恒含 `agate-install.py` / `agate_common.py` / `resolve-entry.py` 等全套入口命令，保证在新机可直接调用）。

- **随 `agate-install.py` 重跑刷新**：升级期须重跑 `python3 ~/.agate/scripts/agate-install.py latest`，
  根入口副本才刷新到新版本工具；不重跑则根 `scripts/` 停留在上次安装的版本。
- **`repo/` 或某个 `vX.Y.Z/` 版本目录被删，不影响**已建立的 `~/.agate/scripts/` 副本可用性——
  副本是独立拷贝，不回链 `repo/` 或版本目录。
- **该副本不参与 hook 版本解析**：hook 经 resolve-entry 固定入口按项目 `.agate-version` 解析版本，
  切版本无需重跑 `agate-install.py`（也无需重跑 `install-hook.py`）。

---

## 2. 旧数据兼容策略

### 2.1 active-tasks.md（看板）

| 旧任务状态 | 处理 |
|-----------|------|
| 已完成/归档 | **不动**，保留旧编号（历史记录） |
| 进行中 | **改编号**为新格式（见 2.2），列结构本身不变 |

**列结构（进行中/待开始/已完成 + 各列头）在 v0.40.x 未变**——只有任务编号格式变了。

### 2.2 任务编号（⚠️ v0.40.0 破坏性变更）

- **旧格式**：`T001` / `T002`（`^T\d+$`）
- **新格式**：`TAG0001`（`^T[A-Z]{2}\d+$`，项目代号 2 个大写字母 + 数字）
- **硬切不兼容**：`T001` 在新校验器下会被拦（`agate-state-yaml-check.py`）

**迁移动作（仅进行中任务）**：
```bash
# 修改进行中任务的 .state.yaml 的 task_id
# T001 → TAG0001（选你项目的 2 字母代号 + 数字）
# 路径按你项目的实际任务目录（位于工作区 {AGATE_WORKSPACE}/tasks/ 下）
# Linux：sed -i 's/^task_id: T001$/task_id: TAG0001/' {AGATE_WORKSPACE}/tasks/T001-*/.state.yaml
# macOS（BSD sed 的 -i 需空后缀）：sed -i '' 's/^task_id: T001$/task_id: TAG0001/' {AGATE_WORKSPACE}/tasks/T001-*/.state.yaml
```

**已完成的旧任务**：编号保留 `T001`，不进新格式（历史记录，不被扫描）。

### 2.2.1 项目代号（`AG`/`PV`）语义

- **来源**：项目接入 Agateon 时**自行约定** 2 个大写字母代号（对齐 Jira `[A-Z][A-Z]+` 风格），Agateon **不自动生成**。例如 `AG`=agate 改造、`PV`=peekview。
- **一致性**：**同一项目应用同一代号**（`active-tasks-template.md` 第 4 条规则："项目局部命名空间内按项目代号 + 动态编号递增"）。不同项目可用不同代号（`TAG0001`/`TPV0001` 各不同，正常）；**同一项目混用代号会破坏编号的"项目标识"意义**，看板/追溯会混乱。
- **校验边界**：`agate-state-yaml-check.py` **只校验格式**（`^T[A-Z]{2}\d+$`），**不校验代号一致性**——`TAG0001`/`TPV0001`/`TXX0001` 格式都合法。代号一致性靠**项目约定 + 看板规则**维持，无强制拦截。若你的项目需要强制，可自行加检查（当前 Agateon 未内置）。
- **升级时**：为进行中的旧任务选代号时，**用你项目的既有代号**（若有约定），或新定一个并在 active-tasks-template 里记录，保持全项目一致。

### 2.3 旧任务目录

- 任务目录位于工作区 `{AGATE_WORKSPACE}/tasks/` 下
- 旧目录 `docs/tasks/T001-xxx/` 保留不动 = 无检测触发（迁移工具会将其迁入工作区 `tasks/`，见 v0.41.0 变更节）
- 新任务用新目录 `{AGATE_WORKSPACE}/tasks/TAG0001-xxx/`

### 2.4 项目侧文件（project.md 等）

- `{AGATE_WORKSPACE}/agents/project.md`（项目特定信息，位于工作区）**不在 Agateon 协议内，不会自动升级**——若其内容引用了旧编号格式（`T001`）或旧看板结构，需手动同步
- 其他项目自有文件同理：升级后检查一次即可，Agateon 不负责这些

---

## 3. 已知破坏性变更（按版本）

> 升级到新版本前，检查你的项目是否触及以下变更点。
>
> **v0.73.0 起旧软链布局不再支持**：下列历史版本节中关于软链布局 / `git pull` 升级 / 软链兜底的表述仅作历史记录，不再是可执行指引；现行口径以「版本管理生命周期」节与 `### v0.73.0` 为准。

### v0.90.0 — 本地有状态控制面运行时与双模演进（**无破坏性变更**）

- **版本号说明**：历史仓库已存在早期 `v0.9.0`/`v0.9.1` tag（2026-07）且当前最新正式版为 `v0.83.4`；为保持 SemVer 单调递增且不覆写历史 tag，本次控制面运行时里程碑正式发布版本号为 **`v0.90.0`**。
- **双模无感兼容**：新增 `agate/{core,profiles,runtime,adapters,assurance,interfaces}` 与 `agate/scripts/agate-rt.py`，状态独立存储在 `.agate-runtime/`；既有 `agate-workspace/tasks/`、`P0–P8` 阶段卡片与 git hooks 零改动、零破坏。
- **可选动作**：如需试用控制面运行时，直接运行 `python3 ~/.agate/current/agate/scripts/agate-rt.py --help`；如需导入历史任务，运行 `import-legacy --tasks-dir agate-workspace/tasks`（只读，不修改历史文件）。

### v0.83.4 — DSH 0.2.x 适配（**需要动作：重跑接入**）

> 实现注记：本段为版本升级记录（DSH 平台支持变更史：修正 preset 模板对 DSH ≥0.2.2-rc.5 的
> 兼容性，以及三处会误导编排者的陈述）——记录已发生事实，平台名是记录对象本身，属历史叙事
> 元信息。

**⚠️ 需要动作：如果你在 DSH 上用 Agateon，升级后必须重跑一次接入命令**：

```bash
python3 ~/.agate/scripts/agate-setup.py
```

**原因（真故障，不是措辞问题）**：模板里 `@deepseek-ai/dsh-tool-subagent-control/list-agents`
这一行引用的是**已被移除的包子路径**。DSH 自 **0.2.2-rc.5** 起该子路径已从 `exports` 移除
（上游指南 `v0.2.1-rc.1/subagent-control-tools` 明文：「独立的 `/list-agents` 导出已移除」、
「移除针对已停用的 `tool-subagent-list-agents` 行的 patch」），`list_agents` 改由
`tool-subagent-control` **根入口**一并注册。实测 `require('@deepseek-ai/dsh-tool-subagent-control/list-agents')`
→ `ERR_PACKAGE_PATH_NOT_EXPORTED`。

后果：**旧接入产物会让 Agateon preset 挂载失败** ⇒ 选「Agateon 编排者」建会话会失败。
而该失败**不会出现在启动日志里**——它被降级为 preset registry 的 `broken` 状态（只有 CLI
启动失败路径才附着 `startupLogs`），所以用「启动日志干净」判断兼容性会漏掉它（本批第一版
就是这么漏的）。重跑接入后该行被删除，preset 恢复正常。

同批另修三处**陈述**（无动作要求，仅纠正误导）：
1. persona 不再称 `subagent`「默认后台」——DSH 0.2.1-alpha.1 起委派是 activation-only，
   结果由运行时通知送达，**不经 `job_output`**。
2. `tool-subagent-control` 显式声明 `interrupt: true`——DSH 0.2.2-rc.1 起官方各 preset 都
   设 `false`；Agateon 需要该能力停掉卡死的子 agent，故显式保留而非依赖插件默认值。
3. persona 补 `[NEED_CONFIRM]` → `ask_user_question` 的工具落点。

### v0.83.3 — 命令流空转检测与 DSH 退出码修复（**无破坏性变更**）

> 实现注记：本段为版本升级记录（DSH 平台支持变更史：该版本修复 DSH 会话的退出码解析、
> 空转检测窗口取端与判据归一化）——记录已发生事实，平台名是记录对象本身，属历史叙事
> 元信息（升级说明元信息判定；UPGRADING.md 全文均为面向存量项目的版本升级说明，见文件头）。

**无需任何升级动作。** 四处均为缺陷修复，只让原先**错误的判定/统计**变正确：

1. **空转检测不再可被时间戳绕过**：SPIN 判据按 `(命令, exit, 输出哈希)` 判重复，而轮询
   命令常带 `date`（看日志的自然习惯）⇒ 输出每次都不同 ⇒ 永不重复 ⇒ 判「正常推进」。
   现哈希前只抹掉「**整行就是一个时间**」的装饰行（含 zh_CN / C locale 裸 `date`、ISO、
   纯时钟、行首日志前缀）与 pid；**行内日期/时刻一律保留**（它们可能是被比较的数据）。
2. **`sleep` 轮询不再被标为「合法」**：`_looks_like_polling` 原把 `sleep` 与 `--watch`
   并列，导致抓到空转后又补一句「可能是合法轮询循环」。现只认原生等待原语。
3. **DSH 会话不再吞掉退出码**：`isError` 的权威位置在 `message` 层级（旧实现读
   `message.content[0]`），修复前全部记录 `exit=0`、真实失败被静默吞掉。
   **exit 解析以 `isError` 为准**，输出文本里的 `---exit:N---` 仅在成功侧兜底。
4. **空转检测窗口取最近 N 条**：DSH 适配器返回「最新在前」，而检测器取列表尾部 ⇒
   实际取到**会话最早**一截，判出的 SPIN 命中会话开头的空命令调用（假阳性）。

⚠️ **`output_hash` 语义变化（对使用者的唯一可见影响）**：它现在是对**归一化后**文本的
哈希，不再是原文字节哈希。唯一消费方是空转判据（相等比较），故功能无碍；但**不要**把
`CommandRecord.output_hash` 用于内容完整性校验。

**已知边界（有意保留）**：逐行纯日期列表（每行都是 `2026-11-11` 形态）会被归一化，
内容推进时可能同签名（漏抓）。放宽到行内会产生更严重的假阴性，故不改。

**已知未修（另批评估）**：`DSHAdapter.list_sessions(cwd)` 扫的是项目目录而非平台会话根，
对 DSH 恒返回空。单独修会立刻产出大量「活动冻结」假警报（已完成会话的最后活动必然超阈值），
须与「会话选择器 + 活性前提 + 三平台契约统一」同批，故不在本版本内。

### v0.83.2 — DSH 声明块检测与多帧解压修复（**无破坏性变更**）

> 实现注记：本段为版本升级记录（DSH 平台支持变更史：该版本修复 DSH 接入产物的检测判据与
> 会话文件的解压边界，DSH = deepseek-harness）——记录已发生事实，平台名是记录对象本身，
> 属历史叙事元信息（升级说明元信息判定；UPGRADING.md 全文均为面向存量项目的版本升级说明，
> 见文件头）；不删改历史事实。

**无需任何升级动作。** 两处均为纯缺陷修复，只让原先**错误的判定/统计**变正确：

1. **DSH 声明块过期检测不再误报**：`agate-setup.py --list` 与 `agate-summary.py` 原先对
   DSH profile 的 `preset-agate` 托管块报「与任何已装版本都不一致 / 漂移」，而该文件被 DSH
   重新序列化过（折行 + 塞入 DSH 自己的 `agent-preset-registry` 条目）⇒ **逐字比对恒假**。
   判据改为语义超集比对，两命令同源。
   ⚠️ **同时修掉一处会损坏接入的引导**：原告警建议「重跑接入刷新」，而旧的重写逻辑会
   **删掉 DSH 的注册条目**。现在重写会保留块内外来条目，告警文案也改为如实说明后果。
   如果你过去按旧告警重跑过 `agate-setup.py`，且发现 DSH 里 preset 不可选，**重跑一次即可修复**
   （本版重写会保留外来条目，不会再删）。
2. **DSH 会话多帧解压不再重复**：命令流统计（次数 / 时长 / 成本）在 DSH 平台上原先
   **整体翻倍**（现代 Node 一次解压全部帧，而旧代码按帧循环又解了一遍）。修复后数值减半，
   **这是修正而非退化**——若你保存过基于旧版统计的 DSH 成本数据，其绝对值偏高一倍。

### v0.83.1 — DSH preset 模板删死键 `backgroundMode`（**对当前 DSH 用户无行为变化**）

> 实现注记：本段为版本升级记录（DSH 平台支持变更史：该版本删除 preset 模板中一个已被上游移除的
> 配置键，DSH = deepseek-harness）——记录已发生事实，平台名是记录对象本身，属历史叙事元信息
> （升级说明元信息判定；UPGRADING.md 全文均为面向存量项目的版本升级说明，见文件头）；不删改历史事实。

来源：DSH `0.2.1-alpha.1` 迁移指南
（`docs/upgrade-guide/v0.2.1-alpha.1/subagent-activations/`）· 移除提交 `3d852a1cea`。

**改了什么**：`agate/assets/templates/dsh/agent.cordis.yml` 的 `tool-subagent` /
`tool-subagent-fork` 两行删掉 `backgroundMode: continuable`（自 v0.75.0 起一直带着）。

**为什么**：DSH `0.2.1-alpha.1` 移除了 `backgroundMode`、`enableRunInBackground` 与模型参数
`run_in_background`——委派改为 activation-only（每次委派返回 `{ kind: 'activation', subagentId }`，
后台语义由运行时统一保证），上游迁移指南明文要求删除该键。该键在 `tool-subagent` 的
schemastery schema 中已不存在，**但不会报错**：schemastery 非 strict（默认 `strict=false`）
⇒ 未知键被 merge 后静默忽略、preset 照常挂载。故它既无功能、也无告警，纯属配置漂移。

**兼容性（按 DSH 版本分支）**

| 你的 DSH 版本 | 影响 |
|---|---|
| **≥ 0.2.1-alpha.1** | **无行为变化**——该键本就被忽略；删除后 presets 行为完全相同 |
| **0.1.7-alpha.1 ～ 0.2.0-rc.2** | ⚠️ **行为变化**：该键在这批版本上**生效**（旧 schema 为 `z.union(['one-shot','continuable']).default('one-shot')`），作用是"省略 `run_in_background` 时默认走后台"。删除后退回默认 `one-shot` = **前台委派**（逐次阻塞等待结果） |

**为什么选择直接删（而非保留为兼容键）**：模板的职责是跟踪**当前** DSH；上游迁移指南明文要求
Remove；且保留死键在未来上游若转向 strict 校验时会从"静默"升级为**挂载失败**（那会直接阻断
新会话创建）。若你仍停留在 < 0.2.1-alpha.1 且需要默认后台委派，请勿升级 Agateon 到本版本，
或在升级后自行在 profile 的托管块内补回该键（注意：托管块由 `agate-setup.py` 管理，手改会被
下次接入覆盖）。

**回归守护**：新增反向契约 `DSH_PACKAGE_REMOVED_KEYS` 与对应用例——断言模板**不得**含上游已移除的
键（既有 required-key 契约方向相反，覆盖不到"已移除键不在"，这正是死键能潜伏两个多月的原因）。

### v0.83.0 — 留痕口径与发布门口径收口 + 治理规则（**无破坏性变更**）

来源：DEBT0073（自评审留痕接受集）· DEBT0074（发布门并发重跑）· `opencode` CLI v2 文档/测试适配 ·
`AGENTS.md` 新增「变更分诊」节。

**行为变化（均为纠正/收紧，不打断既有合法用法）**

- **BDD-22 判据的留痕接受集与 hook **同口径**（DEBT0073）**：判据改为**导入** hook 的正则
  （`agate/scripts/commit-msg-self-gate.py` 的 `_REVIEW_RE` / `_SKIP_RE`，`is` 同一对象 ⇒ 正则定义**单源**）
  ⇒ 接受「`self-gate-review:` <可兑现路径>」**或**「`self-gate-skip:` <理由非空>」。此前**只认前者**
  ⇒ 「轻量档 + 触发面」的提交在 CI 必然红（已实测踩过一轮）。`skip` 仍要求**理由非空**。
- **发布门不再把「并发重跑的进行中 run」误判为失败（DEBT0074）**：改为按检查名归组、**只看已完成结论**
  —— 该名**无任何**已完成结论（missing/queued/in_progress）或已有结论含非 success ⇒ 仍
  **fail-closed 非 0**（**不等待**）；已完成结论全 success ⇒ 通过。`SEC-01`/`SEC-02`/`SEC-07` 均未动。
- **`agate/SETUP.md` 的 `opencode` 验证步骤适配 CLI v2**：`opencode debug agent <name>` 在 v2 已移除
  （v2 的 `debug` 只剩 `agents`/`config`/`paths`）⇒ 文档给 **v1 命令 / v2 文件级校验**两条路；
  配套测试改为**版本健壮**（此前在任何 v2 机器上恒红）。其 `tools` 映射中的**派发开关**属 `opencode` 的
  **运行时默认**，**不是**模板声明字段（v2 下如需确认，建议实际派发一次 subagent）。
- **`AGENTS.md` 新增「变更分诊」节（治理/开发侧规则，**不改协议行为**）**：三问（有真实使用面吗 /
  它改变判定吗 / 该在本仓库解吗）+「不做 ⇒ 直接删、不留 `wont-fix`」+ 评审轮次从紧但**不豁免评审角色**。
  据此清理：roadmap 删除 4 条「无当前需求驱动」条目、注销 1 条虚构债务并收口 1 条失准状态。

**兼容性**：**无破坏性变更** —— 判据接受集**扩大**（`skip` 恢复可用）、发布门**减少假失败**；
legacy 任务退出码与输出行集合不受影响。

### v0.82.0 — 任务与发布解耦 + 债务清欠批（**含面向新任务的准入行为变化**）

来源：`RM-AG0103`（TAG0051「任务与发布解耦」）+ DEBT0065/0066（缺陷修复）+ DEBT0067/0068/0069/0070/0071/0072
（登记债清欠批）+ `RM-AG0074 ①` / `RM-AG0095 ①`（效率度量进 summary）。

> 本批把**交付边界**（任务终态 READY）与**对外发布边界**（Release）解耦。对 **legacy 任务**
> （账本无创建/迁入事件）**退出码与 ERROR 集合不变**；**既有任务与存量数据不受影响**。
>
> ⚠️ **破坏半径（面向新任务的准入行为变化）**：本批登记 `rules/task-data/level-2.yaml` 后，协议
> **当前契约等级由 1 抬升为 2**（`LEVELS.yaml` 的**最大已登记等级**）。而 `pre-commit-gate.py` 强制
> 「**新任务必须登记当前等级**」（`agate-task-init.py` 默认按当前等级建任务）⇒ **升级后，所有非
> legacy 新任务均须为等级 2**；`delivery.method` 枚举收紧随之对**所有项目的新任务**生效（`method`
> 由「任意非空」收为三值枚举，可能拦下原本合法的取值）。**这不是「无破坏性变更」**，而是**面向新
> 任务的准入行为变化**。

- **任务终态 = `READY`（P8 去 tag/version）**：任务 P8 收尾**不再要求** version 文件 bump、
  CHANGELOG 切版本节、`git tag` 已创建；READY 前置 = 交付物 + `CHANGELOG [Unreleased]` 含 task_id +
  `bump_type` 意图 + 交付收尾 + CI 全绿（含 push 口径）。既有的 tag/version/CHANGELOG 检查原为
  **WARNING 不阻断** ⇒ 移除后 legacy `(rc, ERROR 集合)` 不变。
- **Release = 独立流程 + 人工授权**：对外发布（tag → GitHub Release）改由 `.github/workflows/release.yml`
  承担（`push` 上的 `tags: v*` 触发，另有 `workflow_dispatch` 人工授权入口）。该流程分三步：
  ① **tag↔提交一致自检**（tag 名须等于 tag 所指提交 README badge 的版本，且该提交的 CHANGELOG 版本节
  正文非空）；② 跑**发布门** `agate-release.py gate`（fail-closed）校验**目标提交 CI success** 与
  `check-protocol-consistency.py` 0 ERROR；③ 构建资产并创建 Release。
  ⚠️ **roadmap 关联 RM `done` 的反查只在本地门**（`agate-release.py gate --task <TASK>`）生效——CI 侧
  backstop **不传 `--task`**，该项不参与（CI 内无「待发布任务目录」的稳定语义）。
- **`delivery.method` 取值域定死为有限枚举**：新增契约快照 `rules/task-data/level-2.yaml`
  （`extends: 1`，**不改**已冻结的 `level-1.yaml`），收紧为 `release-notes` / `tag-release` / `none`
  三值——`method` 非空但不在枚举内 ⇒ `check-gate.py P8` 判失败。**只对非 legacy 且等级 ≥ 2 的任务生效**
  （level-1 任务无 `method_enum` ⇒ no-op；legacy 走子串路径，行为不变）。该快照已登记进 `LEVELS.yaml`
  （LF 归一 sha256 冻结）。
- **写工具可写面扩大（DEBT0067/0068）**：`agate-md-field-set.py` 的可写面 = `GENERIC_HEADER_KEYS` ∪
  `phases.yaml` 的 `task_fields` ∪ `check-frontmatter.py` 的 `SCHEMAS[basename].migrated_keys`
  （**单源派生**，ADR-014）∪ 结构化机器字段；此前拒写的 P1 字段（`override`/`coupling_checklist`/
  `internal_only`/`internal_only_reason`/`跳过风险`/`design_trivial`/`follows_existing_pattern`）与
  `dispatch_plan`/`delivery`/`debt_check` 现均可写。`--list` 与错误信息里的能力标注**由实际守卫派生**。
  另：`agate-frontmatter-check.py` 的嵌套深度上限对 `dispatch_plan` **单键豁免**（其结构校验走 get + JSON）。
- **`append` 同族写入施加守卫（DEBT0072）**：`append`（及 `upsert` / `remove`）对「由脚本/角色产出」的
  系统字段（P6 `pass`/`fail`、P7 `blocker_count` 等）**不再可写**（此前可写入，与 `set` 侧声明矛盾）。
- **`release.preset` 成为真消费点（DEBT0069）**：`agate.config.yaml` 的 `release.preset` 此前无任何值
  消费方（既有引用只是默认值字典 / `init` 模板 / 迁移期提示文案）。现由发布门消费：① 声明**已知**发布流
  （当前已知 = `semver-changelog-tag`）⇒ 按该发布流的既有检查集执行（行为与引入前一致）并**回显**所用
  preset；② 声明**未知**发布流 ⇒ **fail-closed 非 0**；③ **未声明** ⇒ 回落默认（已知）、**不阻断**。
  ⚠️ **声明本身未删**：`project-config.schema.json` 仍接受该键（`additionalProperties: false`，删键会让
  已声明它的项目 `agate-config.py validate` 报「未知字段」——破坏性）；该 schema 对其取值本就**枚举约束**，
  故「未知值 fail-closed」与既有契约一致。
- **其它修复**：DEBT0065（默认分支解析单源收敛）、DEBT0066（`gate_p0` 声明校验按任务所属项目根）、
  DEBT0070（R6 差分自述口径 + `kind: gate_line_changed`）、DEBT0071（BDD-22 判据去 branch 相对 + 回归锁）、
  `RM-AG0074 ①` / `RM-AG0095 ①`（效率度量进 summary）。

**兼容性**

- **legacy 任务不受影响**：R6 双向差分（39 个 legacy 任务）**退出码与输出行集合差异 2 条、未匹配 0 条**
  （差异均为已裁定项，见 `docs/design-notes/r6-allowlist.yaml`）。
- 旧任务数据（`active-tasks.md` / `.state.yaml` / 任务编号）**无需迁移**。
- 既有 `agate.config.yaml` 中的 `release.preset` 声明**仍然合法**（`validate` 不报「未知字段」）。

### v0.81.0 — `agate-*` 成为真命令 + 协议不再假设项目分支（**无破坏性变更**）

> 一批判据/安装器/文档修正的汇总；无破坏性变更，但有一条**升级后需知**（见 ⚠️）。

- ⚠️ **`agate-*` 现在是真命令（升级后需知）**：安装时会在 `<AGATE_HOME>/bin/` 为每个
  `agate-*.py` 生成包装（POSIX `sh` + Windows `.cmd`），解析 `AGATE_ROOT` env → 由包装自身位置推
  `<home>/current/agate`（**兼容 POSIX 软链与 Windows 文本指针两种 `current` 布局**），**幂等**、
  **版本无关**（随 `current` 指针走，升级无需重建）。此前文档用空格简写（`agate next`）指代脚本、
  照敲会 command not found；现简写与真实调用同形。**要拿到包装**：重跑安装器（`agate-install.py
  latest` 或 `install.sh`），再把 `<AGATE_HOME>/bin` 加入 PATH（一次性，见 `SETUP.md`）。
  ⚠️ 请把 `<AGATE_HOME>/bin` **直接**放进 PATH；经别处软链转发调用不支持（包装按自身位置推 home）。
- **协议不再假设项目默认分支**：`agate-changes.py` 原**写死** `origin/main` 算 tag 范围 ⇒ 默认分支
  是 `master`/`develop`/自定义的项目会算错。现经 `agate_common.default_branch()` **单源**解析
  （`origin/HEAD` → `origin/main` → `origin/master` → 兜底），`agate-ci-verify.py` 同源共用。
- **项目本地 hook 扩展点（中立机制，可选）**：`<git-common-dir>/hooks/pre-commit-local` /
  `pre-push-local` 存在且可执行 ⇒ 协议 hook 先跑它、**非 0 即中止提交/推送**。协议**不内置**任何
  分支/流程策略（**有的项目允许直接 commit/push 到 `main`**）——「禁直提 main」这类策略写在**项目
  自己**的 `-local` 里；不写 = 行为与从前逐字节一致。
- **`agate-run` 可执行任务级声明**：`--task <TASK_DIR>` 时命令**亦可**取自该任务 `P2-design.md` 的
  `gate_commands`（此前只认项目 `agate.config.yaml` 的 `verify.commands` ⇒ 协议流程无入口）；
  `P5-verification.md` 的执行入口推荐为 `agate-run --task`（白名单 + `runs/<k>.log` 证据 + 账本
  `cmd_run`，使「谁跑了什么」可审计）。
- **其他修正**：`install.sh` 重跑时更新已存在的 `repo/`（原来会装出旧整仓形态）；`check-gate.py P6`
  新增「P6-evidence 被 `.gitignore` 忽略」提示；`check-obligations.py` 对 **P1/P2/P4 阶段**的 R 义务
  缺 `review_output` 判 ERROR（可行动范围内的收紧，协议自有登记表用）；`check-debts` 关单判据改为
  `task_id` + `closed_at`（去掉与「已关闭」无因果的 `P[56]` 子串启发式）。

### v0.80.2 — 非 legacy 前向跨阶收口 + CI 输入显式化（**含一处 CLI 行为变更**）

> 修复 TAG0050 交付后由**外部实施评审**发现的缺陷（M-1）与两处配套项；并闭合 P8 发布事故根因。

- **前向跨阶不再可绕（M-1）**：非 legacy 任务前向跨阶（delta ≥ 2）的判据原先只写在
  `agate-state-set.py`（工具路径），**未进入 hook 与 CI 回放共用的 `check_transition`** ⇒ 手改
  `.state.yaml` 的 phase 可从 P0 直跳 P7、跳过 P1–P6.5（含 judge）而不被拦。**修**：规则收敛到
  `check_transition` 单源——被跨过的阶段须**已从 P1 `phases` 移除并在 `pruned` 中声明**，且**不得
  跨过不可跳过阶段**（P1/P2/P4/P5/P6）。**legacy 任务行为不变**（历史任务不受影响）。
- **`check-gate.py::_gate_p7_structured`**：非 legacy 任务缺 `P7-consistency.md` 时判 **FAIL**
  （原先读到空文本、计数全 0 直接放行，属假 PASS）。
- **账本 `task_created.resolver`**：不再写**本机绝对路径**（含用户名/目录结构）；改记
  `AGATE_HOME` 相对路径 / 版本目录 + basename。
- ⚠️ **`agate-ci-verify --base` 改为必填（CLI 行为变更）**：原先缺 `--base` 时**静默推断**
  `merge-base HEAD origin/<默认分支>`——push 到默认分支时该值 = HEAD 自己 ⇒ 用新协议回放历史提交
  致误报 FAIL。**若你直接调用 `agate-ci-verify`，现在必须显式给 `--base`**（本地彩排：
  `--base "$(git merge-base HEAD origin/<默认分支>)"`，见 `AGENTS.md`「改脚本的工作流」0b）。
- **`gate-backstop` 的 PR 事件同时跑两条口径**（`--base` 与 `--push --base`）——脚本里是两条独立的
  范围/协议根解析路径，只跑一条有路径特异性盲区；并**升为 required 检查**，使「PR 两条口径绿 ⇒
  合并后 main 亦绿」对同一组提交成立。

### v0.80.1 — `agate-ci-verify` 回放协议根修复（**无破坏性变更**）

> 修复 v0.80.0 的缺陷：`agate-ci-verify` 在**推送到默认分支**（merge 后 push）时选错回放协议根。

- **现象**：`_resolve_protocol` 用 `merge-base HEAD origin/<默认分支>` 选协议根；**push 到 main 时
  `merge-base` = HEAD 自己** ⇒ 用**刚合并的新协议**回放**历史提交** ⇒ 旧 `P{N}-dispatch-context-*.md`
  里注入的卡片 hash（按当时协议生成）与新版卡片不符 ⇒ `gate-backstop` 误报多个提交 FAIL。
  （PR 场景因分支尖的 `merge-base` 恰好指向旧协议而**掩盖**了该缺陷。）
- **修**：协议根改由**回放基准**推导 —— `merge-base(<base>, HEAD)` 处的 `agate/`（`<base>` 为
  PR 口径的 `merge-base(PR_BASE, HEAD)` 或 push 口径的 `before`）；解析失败时**显式 note 回退**
  到当前协议根（不静默）。PR / push-to-main / push-new-branch（全零 `before` → 回退
  `merge-base HEAD origin/<默认分支>`）/ 本地缺省四条路径各自验证正确。
- **使用者影响**：若你的项目用 `agate-ci-verify` 作 CI 兜底且**在 merge 后向默认分支 push**，
  v0.80.0 会把历史提交误判为 FAIL。升级到 v0.80.1 即修复；**无需改动你的项目**。

### v0.80.0 — TAG0050 任务数据契约：结构化判定、可信写入与任务版本（**无破坏性变更**）

> 判定依据从「正文正则 + 自报汇总 + 可改开关 + 作者自标的分类」改为「按**冻结契约快照**
> （`rules/task-data/level-N.yaml`）登记的结构化字段 + **机械核验**」。10 批（A0/A1/A2/A3/A4/
> B/C/D/E/F）交付；`[Unreleased]` 期以逐批「未发布」节累积，本节按版本归并。
> **legacy 任务退出码与 ERROR 集合不变**（R6 双向差分 0 差异）。
>
> **本版不含 TAG0042 预告的 config 声明硬切**：v0.79.0 曾预告「截止版本 v0.80.0：`agate.config.yaml`
> 缺失/非法自 v0.80.0 起 `exit 1`」，该硬切**未实施、未排期**（欠账见 `RM-AG0102`）。**协议不再
> 预告实施版本号**——落地时在其**实际所在版本的 UPGRADING 节**公告。迁移期行为不变。

**批 G1（A2 CI 逐提交回放 + A3 `agate-state-set` + A4 义务机械核验）**：

> TAG0050「任务数据契约」分批交付；本批（G1）含 A2（`agate-ci-verify` 改为逐提交回放）与
> A3（`agate-state-set` + 状态事实）。协议语义 / `.state.yaml` schema / 既有任务数据格式均未变。
> 版本号与 CHANGELOG 条目在 P8 统一落（见任务 `P4-implementation-G1.md`）。

**A2 — CI 接入（使用者项目）**：

- **`agate-ci-verify` 改为逐提交回放本地 hook**（`pre-commit-gate.py` + `commit-msg-self-gate.py`），
  捕获 `--no-verify` 绕过 hook 的提交；可信锚点移到 CI。原「重跑当前 phase gate」行为（恒 SKIP/假
  PASS，F15）已删除。
- **写 `.agate-version`**（项目根，内容 `agate: vX.Y.Z`）：回放**逐提交**读取它，且**单调不降**
  （PR 把它降级 → FAIL）。未写且仓库不含协议本体 → FAIL（提示写 `.agate-version`）。
  > ⚠️ 当前**未实现**「按逐提交 `.agate-version` 定位/安装对应版本目录」（分支①，依赖 CI 安装各
  > 版本）——`.agate-version` 只用于**单调不降**检查；协议根取「仓库含协议本体」或 `AGATE_ROOT`
  > 提供者所在仓库的 merge-base 处 `agate/`。见任务 `P4-implementation-G1.md` 的 DESIGN_GAP。
- **CI 检出必须 `fetch-depth: 0`**（回放用 `merge-base` / `rev-list`，浅检出会恒 SKIP）。
- **GitHub Actions 示例**（PR 与 push 两种口径）：

  ```yaml
  # .github/workflows/agate.yml
  name: agate
  on: [push, pull_request]
  jobs:
    gate-backstop:
      runs-on: ubuntu-latest
      steps:
        - uses: actions/checkout@v4
          with:
            fetch-depth: 0                      # ← 必须：回放依赖全历史
        - uses: actions/setup-python@v5
          with:
            python-version: '3.10'
        - run: pip install pyyaml
        - name: 安装协议本体（装到 ~/.agate/current）
          run: bash <(curl -sSL https://raw.githubusercontent.com/<owner>/agateon/main/install.sh) --versions
        - name: agate CI 回放
          env:
            AGATE_ROOT: ${{ github.workspace }}/.agate/current/agate  # 按实际安装路径调整
            PR_BASE: ${{ github.event.pull_request.base.sha }}
            BEFORE: ${{ github.event.before }}
          run: |
            args=""
            if [ "${{ github.event_name }}" = "pull_request" ]; then
              args="--base $PR_BASE"
            elif [ "${{ github.event_name }}" = "push" ]; then
              args="--push --base $BEFORE"          # before 全零时脚本自动回退 merge-base
            fi
            python3 "$AGATE_ROOT/scripts/agate-ci-verify.py" $args
  ```

- **GitLab CI 等价写法**：`GIT_DEPTH: 0`（对应 `fetch-depth: 0`）；PR 口径用
  `CI_MERGE_REQUEST_DIFF_BASE_SHA`，push 口径用 `CI_COMMIT_BEFORE_SHA`：

  ```yaml
  agate:
    variables:
      GIT_DEPTH: "0"
    script:
      - args=""; if [ -n "$CI_MERGE_REQUEST_DIFF_BASE_SHA" ]; then
          args="--base $CI_MERGE_REQUEST_DIFF_BASE_SHA";
        else
          args="--push --base $CI_COMMIT_BEFORE_SHA";
        fi
      - python3 "$AGATE_ROOT/scripts/agate-ci-verify.py" $args
  ```

- **squash 合并的仓库**：分支上的原始提交不进 main，故 **push 事件只做「账本前缀与事件规则」
  检查**（不逐提交回放）；逐提交回放由 **PR 事件**承担（在合并前对分支提交执行）。
- **本仓 CI**：`gate-backstop` job 已加 `fetch-depth: 0` 并按事件传 `--base`/`--push --base`。

**A3 — `agate-state-set`（phase/meta 的唯一写入口）**：

- 新增 `agate-state-set.py`：`phase <Pn|PAUSED|READY|DONE>` / `meta <k> <v>` /
  `cancel --reason <text>` / `--list`。以 HEAD 版本为基准做合法性判定（与提交期判定同源），
  原子替换 `.state.yaml` 并 `git add`；**不写事件**（进入 PAUSED/READY/DONE 的
  `state_transition` 由 pre-commit 统一写入并随本次提交入库）。
- `agate-next` 推进时**不再追加** `state_transition`，只打印建议命令
  `python3 <agate_root>/scripts/agate-state-set.py <dir> phase <Pn>`。
- **新任务一律用 `agate-task-init` 创建，phase 一律用 `agate-state-set` 写入**。

**批 G2（B 写入工具与契约单源 + C 生产接触）**：

> TAG0050「任务数据契约」分批交付；本批（G2）含 B（`agate_schema.py` 单源 + `agate-md-field-set`
> 7 操作 + `agate-config set/unset/explain` + 渲染块 + F10 缺 frontmatter ERROR）与
> C（`prod_touched` 必填/中止 + T4 单一安全门）。**协议语义、`.state.yaml` schema、既有
> 任务数据格式均未变**；下列新判据**只对非 legacy 任务**（账本首行 `task_created`/`task_adopted`）
> 生效，**存量任务（legacy）不受影响、无需迁移**。版本号与 CHANGELOG 条目在 P8 统一落。

**B — 写入工具与契约单源（非 legacy 任务）**：

- **F10：声明文件缺 frontmatter → ERROR**。非 legacy 任务的**声明文件**（快照
  `rules/task-data/level-1.yaml` 的 `declaration_files`）缺 `---` frontmatter 块即判 ERROR
  （不回退正文正则）；该检查在 **pre-commit hook 路径同样生效**（G2 闭合 GAP-2）。
- **渲染块防篡改**：`<!-- AGATE:RENDER key BEGIN -->…END -->` 块内容须与
  `agate-md-field-set.py render` 生成的内容逐字节相等（CRLF 规范化为 LF 后比较）；
  被手改 → ERROR 并给出 `FILE=<path> agate-md-field-set.py render` 修复命令。
- **`agate-md-field-set.py` 7 操作**：`set` / `append` / `upsert` / `remove` / `--list` /
  `explain` / `render`；**`agate-config.py` 新增** `set` / `unset` / `explain`。
- **单一 schema 校验实现**：`check-yaml-schema.py` / `agate-frontmatter-check.py` /
  `agate-config.py` 统一调用新库 `agate_schema.py`（安装破损时 `agate-frontmatter-check.py`
  保留一处 fail-safe 降级副本）。

**C — 生产接触安全门（非 legacy 任务）**：

- **`prod_touched` 必填**：各阶段**主产出**（快照 `primary_outputs`）的 frontmatter 必须声明
  `prod_touched: true|false`；**缺字段 → ERROR + 修复命令**（
  `FILE=<path> agate-md-field-set.py set prod_touched false`）。
- **`prod_touched: true` 且当前不在 PAUSED → 中止提交**；PAUSED 只扫描不阻断并写
  `prod_touched_in_paused` 事件。
- **T4 为唯一 PROD_TOUCHED 安全门**：正文扫描取自标记单源 `agate_markers.pattern("PROD_TOUCHED")`
  （`markers.yaml` 的 `lead_variant: default`）；粗体 / 引用块写法仍拦，否定写法
  `- [PROD_TOUCHED]: 无` 继续阻断并给专门指引。

**批 D 前置 hotfix（`agate-run` 基线比对，I-2）**：

> 修复 TAG0042 实施评审 I-2：`agate-run` 普通运行也会与 `.out` 证据比对，可能因**陈旧证据假失败**
> （返回 1 而非命令自身退出码）；且 `--baseline` 不一致时声称「diff 已客观报出」却**不真的打印 diff**。
> 协议语义 / `.state.yaml` schema / 既有任务数据格式均未变；版本号与 CHANGELOG 条目在 P8 统一落。

- **普通运行只返回命令自身退出码**：不带 `--baseline` 时**不再**与 `.out` 证据比对（也**不写**证据）。
- **基线比对只在 `--baseline` 时进行**：不一致 → 打印**逐行 unified diff**（`--- baseline` / `+++ current`）
  再返回非 0；证据不存在 → 首次落盘（语义不变）。

**批 D/E/F（结构化判定与成对声明）**：

> TAG0050「任务数据契约」分批交付；本批含 **D**（P6 `results` 判据 D1–D10、P6.5 `criteria`、
> `resolve_evidence_ref` + `agate-run --task` 任务内日志、证据入库）、**E**（P7 成对声明跨文件
> 聚合、ID 带路径前缀、`basis: followup:DEBT<n>` 双向回指、补登记 5 个绊线标记）、
> **F**（`reviewed_bdds`、P2 `ui_design`、骨架标题级判定、P8 `delivery` 结构化、`pruned` 闭合、T2 绊线）。
> **协议语义对 legacy 任务不变**（§8 承诺：退出码与 ERROR 集合不变）；新契约只对**非 legacy 任务**
> （账本有创建事件）生效。版本号与 CHANGELOG 条目在 P8 统一落。

- **非 legacy 任务**（`agate-task-init` 创建），要求项由契约快照决定（`requires.results: true`）：
  - **P6** 必须声明结构化 `results: [{bdd, verdict, evidence,…}]`（`pass`/`fail` 由 `results` 现算；
    **缺 `results` 即 ERROR**，不回退正文）；`results` 的 `bdd` 集合须**等于** P1 的 `#### BDD-N:`
    集合、不得重复、verdict 全 PASS；证据引用经 `resolve_evidence_ref` 解析（相对路径或 `run:<k>`，
    后者要求 `cmd_run` 事件带 `k`/`log`/`sha256` 且日志非空——**缺字段即 fail-closed**），
    被 `.gitignore` 忽略 → ERROR，**pre-commit 中还须已跟踪/已暂存**；PASS 条目日志尾行
    `EXIT_CODE` 非 0 → ERROR；不同证据文件内容相同 → WARNING（可共享引用）；evidence JSON 与
    `results` 结论不一致 → ERROR（判据 D1–D10 已全部落地，含 D5/D6/D7/D9；**D7 为双向一致 +
    证据 JSON 形态校验 + 多 JSON 合并语义**）。截图条目须带 `vision`；P1 视觉能力三态=`GAP`
    时改须 `manual_review`（D8；截图按路径目录段名结构化判定）。
  - **P6.5** 读结构化 `criteria: [{bdd, verdict, evidence}]`（`criteria_total`/`criteria_passed`/
    `verdict_evidence` 现算）。
  - **P7** 跨文件聚合声明（`design_gaps`/`code_map`/`findings`/`scope_plus`/`scope_resolved`/
    `need_confirm`/`suggest`）；声明聚合面 = 快照 `declaration_files`（glob：各阶段主产出 +
    `*-review.md` + `P4-implementation-*.md` + `P4-implementation/**/*.md`；**聚合面与 frontmatter
    强制面统一为同一 glob 语义**，`P4-implementation/**/*.md` 的直接子文件亦强制）；`design_gap_reviews`
    的 `verdict` 取 `accepted`/`rejected`/`followup`、`basis` 取 `in_bdd`/`out_of_scope`/`followup:DEBT<n>`
    （**越界 → ERROR**），`followup` 要求 DEBT 条目存在且其 `source_ref` 回指 `<task_id>:<DG id>`；
    `blocker_count`/`deviation_critical_count` 为**系统字段**（按 `findings` 现算）。
  - **P1** `reviewed_bdds` **必须声明且等于** P1 BDD 集合（缺省即 ERROR）；**P2** `ui_design`
    须按 `shape` 声明快照定义的**必填维度**（`shape_dimensions`），`status: na` 须带 `reason`；
    **P8** `delivery: {method, ref, reason}` 结构化；**`pruned`** 条目须含 `phase`/`reason`/`risk`，
    且 `set(phases) ∪ set(pruned.phase)` **恒等于**快照 `phase_universe`（`[P1..P8]`，排除 P0/P6.5）
    且不相交（恒检，非仅声明时）。
  - **非 legacy 跳过**：`check-p6-format.py`（含 2h 段）与 `agate-evidence-consistency.py`、以及
    `check-p6-provenance.py` 的**正文解析**（审计 1/3/4/5/6）——由 P6 结构化判据 D1–D10 取代。
- **任务内运行日志**：`agate-run --task <TASK_DIR> <命令>` 写 `<任务目录>/runs/<k>.log`
  （尾行 `EXIT_CODE: n`），`cmd_run` 事件记 `k`/`log`/`sha256`；该日志**须入库**（见
  `assets/templates/gitignore-fragment.txt` 的取反规则）。
- **legacy 任务**：以上结构化路径**不生效**，走原正文/子串判定（`delivery:` 子串、`- PASS BDD-N`
  计数等），退出码与 ERROR 集合不变。

### v0.79.0 — TAG0042 批 1：统一 phase 语义（**无破坏性变更**）

> **协议语义、`.state.yaml` schema、既有任务数据格式均未变**——老任务无需迁移。
> 本节记录 TAG0042「项目形态命令化 + 规则脚本化」**批 1** 的行为变更。

**升级方式**：`python3 ~/.agate/scripts/agate-install.py latest`（幂等）。

**⚠️ 会改变你项目的一处（编排惯例）**：

1. **`agate-next` 推进时不再预写下一阶段**：原行为是「gate 通过即把 `Pn+1` 写入
   `.state.yaml` 的 `phase` 并 `git add`」；批 1 起改为**不预写**——`agate-next` 只输出
   「下一阶段建议」并追加 `state_transition` 事件（账本可查），`phase` 一律由**本 commit
   的产出阶段**写入。
   ⇒ 编排侧须相应调整：**phase 推进随下一阶段的产出 commit 一起**（不再由 `agate-next`
   自动写入 phase + 单独 phase commit）。这也消除了历史上「预写 phase vs pre-commit 校验」
   冲突导致的 `--no-verify`（如 peekview T085 的 8 次）。
   （v0.44.0 的「阶段卡片 phase 语义（文档，无强制）」现由本批在不可绕开路径上落地：
   `agate-next` 亦**不预写**下一阶段，卡片表述与行为一致。）

**批 2（声明层，TAG0042）— 项目声明 `agate.config.yaml`（迁移期无破坏性变更）**：

- 新增项目根声明文件 `agate.config.yaml` 与 `agate-config` 命令（`init` / `validate` /
  `get` / `list` / `show`；退出码 0=成功 / 非 0=失败）。`agate-setup` / `install-hook`
  接入时自动生成初始声明（**幂等**，不覆盖既有声明）。
- **迁移期行为与引入前一致**：**没有** `agate.config.yaml` 的存量项目，`gate_p0` 仍返回
  通过码（**exit 2**），只输出显眼 WARNING，**不** `exit 1`——存量项目不会因此静默变红。
- **硬切未排期**：声明文件缺失 / 非法改为 **`exit 1`**（硬拦截）这一变更**尚未实施、未排期**
  （登记于 `RM-AG0102`，2026-10-09 由 TAG0050 P8 补记）。**本协议不预告实施版本号**——
  该变更落地时，将在**其实际所在版本的 UPGRADING 节**公告。届时请用
  `agate-config init` 生成声明并填写自身形态（语言 / 包管理器 / 验证命令 / 发版方式）。

**批 4（关卡层分级，TAG0042）— P8 交付收尾 + 发版逻辑迁移 `preset: semver-changelog-tag`（迁移期无破坏性变更）**：

- **关卡层分级**：`phases.yaml` 新增 `gate_layer`——按**提交类型**（纯代码 / 纯文档 / 发版）选择
  关卡集合 + 转换表（含 `paused_from`）。各 phase 的 `gate_pass_exit` / `next` / `retreat`
  **语义不变**（无回归）。
- **P8 语义改述为「交付收尾」**（原「发布准备」）：`P8-release.md` 须声明 `delivery` 字段，
  缺失 → `check-gate.py P8` **exit 1**（硬拦截）。升级后请在 `P8-release.md` 补一行
  `delivery:`（交付方式），否则 P8 gate 会拦。
- **发版逻辑迁移（一行声明即保持现状）**：协议内既有发版检查（version 文件 / CHANGELOG / tag）
  的等价物为项目声明 `release.preset: semver-changelog-tag`：
  ```yaml
  release:
    preset: semver-changelog-tag
  ```
  迁移期：**没有** `agate.config.yaml` 的存量项目，P8 gate **仍执行**既有发版检查
  （不静默失去保护），只输出指向该声明 / preset 迁移的显眼 WARNING。
- **硬切未排期**（与批 2 的声明文件硬切同一笔欠账，见 `RM-AG0102`）：请用 `agate-config init`
  生成声明并填写 `release.preset`；该硬切**落地时将在其实际所在版本的 UPGRADING 节公告**
  （**本协议不预告实施版本号**）。届时未声明的项目将失去协议内发版检查的等价保护
  （发版逻辑删除由后续批次执行，本批只提供等价物 + WARNING）。

**批 3（执行层，TAG0042）— 项目验证命令统一执行 `agate-run`（无破坏性变更）**：

- 新增 `agate-run` 命令：按项目声明 `verify.commands` 执行验证命令，产物落 `.out` 证据并追加
  `cmd_run` 事件到任务账本。属**增量能力**——既有手写验证命令仍可用。
- `pre-commit-gate` 暂存账本行为统一（2 处账本事件枚举改述）；`.state.yaml` schema 与既有任务
  数据格式均未变。

**批 5（CI 与诊断，TAG0042）— `agate-ci-verify` 替换 backstop + `agate-doctor`（无破坏性变更）**：

- 新增 `agate-ci-verify` 命令：实际重跑 gate 判定（替代退役的 `ci-gate-backstop.py`），
  **「跳过」与「通过」输出可区分**（无假绿；多个任务级 `.state.yaml` 时显式 SKIP 而非误判）。
- 新增 `agate-doctor` 命令：诊断项目接入 / 环境状态；**退出码固定**（诊断正常完成即成功，
  报告问题 ≠ 自身失败）。
- 本仓 CI 的 `gate-backstop` job 改调 `agate-ci-verify.py`（job 名保留）。**不影响你项目**
  （你项目不跑本仓 CI 流水线）。

**批 6（义务登记表，TAG0042）— 规则义务三态归宿登记（无破坏性变更）**：

- 新增 `agate/rules/obligations.yaml`：协议义务登记表，逐条标**三态归宿**（M=机械门禁 /
  C=命令 / R=强制独立评审），**无「无归宿」项**；`current ≥ baseline`（只增不减）。
- 新增 `check-obligations.py`（进一致性 CHECK 9 锚点表）。**不影响既有任务数据**。

### v0.78.3 — §6 改动的独立评审整改（**无破坏性变更**）

> **协议语义、`.state.yaml` schema、既有任务数据格式均未变**——老任务无需迁移。

**升级方式**：`python3 ~/.agate/scripts/agate-install.py latest`（幂等）。

**⚠️ 会改变你项目的一处**：

1. **P6 复用声明的结构性信号召回扩大**（I-1）：字段缺失时，「PASS 行引用 `P5-test-results/<file>.<ext>`」
   的识别从「仅括号内裸路径」扩到**原始行正则** ⇒ **反引号包裹**（`` `P5-test-results/unit.md` ``）
   与**裸引用**（`见 P5-test-results/unit.md`）现在也能被识别为**事实复用**。
   ⇒ 若你的老任务 P6 用这些写法引用了 P5 结果、且**未**写 `p5_evidence_reuse`，升级后 P8/P6
   校验会按「已声明复用」处理（并提示补结构化字段）；若同时**显式**写了 `false` ⇒ **自相矛盾 exit 1**。
   建议：在 `P6-acceptance.md` frontmatter 显式写 `p5_evidence_reuse: true|false`。

**其余为文档与 CI 内部修正**（I-2 / m-a / m-b）：权威文档（`AGENTS.md` / `git-integration.md` /
`adr.md` / `phase-cards/P8-release.md` / `scripts/README.md`）中「CHECK 7 = badge↔tag」的旧表述
已改为「badge ↔ CHANGELOG 最新已发布版本」；`release.yml` 的 tag 校验改用 `sed` 抽取并补实跑用例。
**不影响你项目**。

### v0.78.2 — TAG0042 批 0 外部评审整改 + 发布顺序耦合根治（**无破坏性变更**）

> **协议语义、`.state.yaml` schema、既有任务数据格式均未变**——老任务无需迁移。

**升级方式**：`python3 ~/.agate/scripts/agate-install.py latest`（幂等）。

**⚠️ 会改变你项目行为的四处**：

1. **转 `DONE` 现在也校验前序**（M-1）：转 DONE 时上一次已提交 phase 须为 `READY` 或 `P8`
   （P1 声明 `internal_only` 时允许 `P7`）。修的是 v0.78.1 的残留——X9 只管 READY，
   于是「直接写 DONE」可绕过且 `gate_p8` 照样跑不到。**存量任务不受影响**（已处于 DONE）；
   新收尾提交须按「P8 → READY → DONE」序。
2. **P6 复用声明新增结构性判定**（M-2）：字段缺失时，若 P6 的 **PASS 行引用了 `P5-test-results/…`**，
   视为**事实复用**（不看措辞）；若同时**显式**写了 `p5_evidence_reuse: false` ⇒ **自相矛盾，exit 1**。
   用例：在 `P6-acceptance.md` frontmatter 写 `p5_evidence_reuse: true|false`（现已可用
   `agate-md-field-set.py p5_evidence_reuse true` 写入——v0.78.1 时该 key 被判非法）。
3. **CHECK 7 改为不依赖 git tag**（§6）：README badge 对标 CHANGELOG 最新已发布版本。
   发布 PR 上**不再要求 tag 已存在**（先合 PR、后打 tag 可走通）；tag 指向何处由
   `release.yml` 在 tag push 时校验。**本仓 CI 行为变化，不影响你项目**。
4. **`consistency` 的 CHECK 7 报错文案**与 `gate-backstop` 的必过检查表述已据实际调整
   （文案修正，无行为变化）。

**已知未做**：`check-state-transition.py` 读 `task_id` / `internal_only` 仍取自**工作区**
（M-1 未动此点，归批 1/4 统一为暂存区）。

### v0.78.1 — TAG0042 批 0：9 个既有缺陷（**无破坏性变更**）

> **协议语义、`.state.yaml` schema、既有任务数据格式均未变**——老任务无需迁移。
> 本版修的是「**当前就在生效的错误**」，其中一道是失效的安全门。

**升级方式**：`python3 ~/.agate/scripts/agate-install.py latest`（幂等）。

**⚠️ 会改变你项目行为的四处**（其余五处是内部正确性修复，无需你做什么）：

1. **收尾阶段（`READY`/`DONE`）现在也扫 `[PROD_TOUCHED]`**（X1）。
   此前该阶段的提交**完全不扫**——即"准备发布"那个时点安全门失效。
   若你的收尾提交里新增了行首 `[PROD_TOUCHED]` 标记，**commit 会被拦**。
   （`PAUSED` 只扫不阻断，但会在任务账本留痕。）
   ⚠️ 扫描面仍限**任务目录内**的暂存 diff；"非任务目录文件也扫"属后续批次。
2. **转 `READY` 前必须已提交 `phase: P8`**（X9）。
   P8 卡已改为「以 `phase: P8` 提交产出，**再单独提交 READY**」。
   `check-state-transition.py` 会机械校验：转 READY 时上一次已提交 phase 必须是 `P8`；
   若 P1 声明了 `internal_only`（协议允许据此裁掉 P8），则允许 `P7`。
   **存量任务不受影响**（已处于 READY，不产生新提交）；
   但**新的收尾提交必须按新写法**——实测本仓历史上有 26 个任务是旧写法（跳过了 P8）。
3. **P6 复用声明改用结构化字段**（X4）：在 `P6-acceptance.md` frontmatter 写
   `p5_evidence_reuse: true|false`。
   - 写了 `true` ⇒ 声明复用；`false` ⇒ **不声明**（正文写关键词也不翻案）；
   - **字段缺失** ⇒ 按正文**粗体独立声明**兜底，并输出 WARNING 提示改用字段（迁移期）；
   - 原实现只认「引用 P5 证据」一种正序，**实测真声明一个都没命中**；
     而"把词表加宽"会误报（节标题 / 否定式 / 描述审计跑了）⇒ 故兜底**故意做窄**。
4. **`install-hook` 覆盖软链 hook 时现在会备份**（X8）：软链备份记录 `readlink` 目标
   （`.bak.<epoch>` 内容是路径而非副本）；**悬空软链**此前既不被备份又会被替换 ⇒
   现在也会留下备份。

**本仓 CI 的一处变化（只影响 agateon 自身，不影响你的项目）**：
`gate-backstop` 的 5 个 SKIP 面现在输出 `BACKSTOP-INACTIVE` / `REFACTOR-EXEMPT` 标识，
CI 据此打 GitHub 注解 + job summary（**exit 0 不变**）。

### v0.78.0 — 判据鲁棒性单源化（**无破坏性变更**）

> **协议语义、`.state.yaml` schema、既有任务数据格式均未变**——老任务无需迁移。
> 改动集中在「**证据引用提取规则**」「**无引用政策**」「**标记注册表与真实消费方对齐**」三条线上。

**升级方式**：`python3 ~/.agate/scripts/agate-install.py latest`（幂等）。

**行为变化（可能影响存量任务的 gate 结论，故列此节）**：

1. **证据引用提取规则按两仓 1,774 条真实 PASS 行的形态普查重写**（单源至
   `agate_common.extract_evidence_refs`）。要点：
   - 一行内**全部「纯路径组」**都是引用（原先只取末组）；
   - **不容空格**（实测两仓 1,739 个证据文件中含空格者 0）；
   - 扩展名须**以字母开头**（排除 `v2.0` / `EC.16` 这类版本号）；
   - 先剥反引号 code span；`(vision: …)` / `(manual-review: …)` 为元数据，非引用。
2. **「无引用政策」**（`rules/dispatch.yaml` 新增 `evidence_ref_required_since: "2026-10-03"`）：
   - **P1 `created` ≥ 截止日**的新任务，PASS 行提取不到引用 ⇒ **exit 1**；
   - **存量任务**（更早 / 缺 `created`）⇒ **WARNING 且 `exit 2`**（不阻断，但**可见**）。
3. **`check-p6-provenance` 对齐同一政策**（原先对存量也 exit 1）。
4. **标记注册表向真实消费方对齐**（ADR-014）：`NEED_CONFIRM` / `NO_NEED_CONFIRM`
   改用 `lead_variant: ledger_count`；`PROD_TOUCHED` / `PROD_NOT_TOUCHED`
   改 `params: none`——**生成器产物与生产环境安全门的形态一致**（此前生成器写出的
   `[PROD_TOUCHED: 描述]` 带冒号，安全门识别不了）。
5. **judge 结论行引用不存在的文件 ⇒ 拦**（此前静默通过并写通过事件进账本）。

**实测影响面**（两仓 106 个含 `P6-acceptance.md` 的任务，双向差分）：

| 脚本 | 相同 | 变红 | 变绿 |
|---|---|---|---|
| `check-p6-evidence` | 94 | 11 | 1 |
| `check-p6-provenance` | 103 | 2 | 1 |
| `check-judge-verdict` | 106 | 0 | 0 |

- 11 个「变红」形态一律为 **`1 → 2`**，即**存量任务由阻断改为 WARNING**（放宽）；
- 2 个 provenance 变红为**旧规则漏检的真违规**（括号里写源码文件名 / URL 当路径）。

**发布后的收尾（已修，见 `[Unreleased]`）**：两提取器（结论行 vs PASS 行）的分叉、
`mk_7b` 比对测试内写死副本的守护形态问题，已由后续提交修复（语料影响为 0）。

### v0.77.0 — 校验器健壮性 + 留痕可兑现 + 效率度量（**无破坏性变更**）

> 本节描述 v0.77.0 的改动。**协议语义、`.state.yaml` schema、既有任务数据格式均未变**——
> 老任务无需迁移。改动集中在「**校验器不再静默通过**」「**留痕必须可兑现**」「**声称必须可复核**」三条线上。

**升级方式**：`python3 ~/.agate/scripts/agate-install.py latest`（幂等）。

**本版要点（按影响面）**：

1. **校验器「跳过」与「通过」不再不可区分**：11 个 `check-*.py` 的 **16 处** CLI 级跳过站点现在输出
   `GATE SKIP: <脚本>: <原因>`，**退出码一律不变**（向后兼容）。
2. **`agate-next` 不再被「自称不阻塞」的警告卡住**：`check-p6-provenance.py` 的协作规范警告返回 exit 2，
   而 P6→P7 原先只认 exit 0 ⇒ 现按既有契约认 `0/2` 通过，**只有 exit 1（审计失败）才拦**；
   且暂停时**转达 provenance 的具体原因行**（原先只报「验收异常」）。
3. **新增脚本登记面权威清单**（`agate/scripts/README.md`）：新增 `check-*.py` 须登记的机械门禁
   （CHECK 9 覆盖 / SG.6）与团队约定**逐面标注**，并收敛为**单一判据** `uncovered_gate_scripts()`。
4. **账本/状态文件污染有了 CI 兜底**：`check-ledger-pollution.py` 挂在 `pytest` job 内、全量测试之后；
   **exit 2（无法判定）亦按失败处理**。
5. **留痕可兑现**：`self-gate-review:` 指向的报告须**真实存在**——commit-msg 阶段告警（本版新增时机），
   CI 侧由 `test_selfgate_trailer_integrity.py` 强制。**⚠️ 本机生效需先升级**（旧稳定版无此校验）。
6. **评审角色新增 A8「声称-命令绑定」**：本批新增/变更的数字或结论类声称须给出**产出它的命令**；
   无法给出命令的声称**应删除**（不写「不可复核」标注）。审查清单由 A1–A7 扩为 **A1–A8**。
7. **度量工具**：`agate/scripts/agate-dispatch-cost.py` 统计派发上下文份数/字节、`-revN` 重发占比、
   AGATE_CARD 注入及**纯重复**占比；**阶段耗时仅在账本覆盖完整时给出**（否则报不可算，不编造）。
8. **`docs/research/agateon-value-assessment-20260929.md`**：Agateon 机制的实证评估（含其自身边界与失效条件）。

**本版不改变**：P0-P8 阶段语义、`.state.yaml` 字段、任务目录结构、既有 gate 的退出码语义。
`phases:` / `ceremony:` / `internal_only` 等声明字段的**校验口径不变**。

### v0.76.0 — DSH preset 接入形态变更（**无破坏性变更**）

> 本节描述 v0.76.0 的改动。协议语义、`.state.yaml` schema、既有任务数据格式均未变。
> 实现注记：本节是**平台接入细节**的记述（非协议语义定义——协议语义层不感知各平台的身份注册机制）。

**升级方式**：`python3 ~/.agate/scripts/agate-install.py latest`（幂等），**DSH 用户需再重跑一次接入命令**：

```bash
python3 ~/.agate/scripts/agate-setup.py     # 把 DSH preset 写成 profile patch 里的声明块（幂等）
```

**变更**：

- **DSH preset 不再是目录式软链**：DSH ≥ **0.1.7-alpha.1**（上游 commit `d1e22a7e24`）起**不再读取** `$DSH_HOME/.agent-presets/<id>/`（上游 skill 原文："Nothing reads that directory any more."）。`agate-setup.py` 现在把 preset 声明写进**已存在的每个** `~/.dsh/profiles/*/cordis.patch.yml` 的**托管块**（定界符之间；幂等写入、卸载精确摘除，只动自己那一段）。
- **存量用户动作（仅 DSH）**：重跑一次 `python3 ~/.agate/scripts/agate-setup.py`；旧的 `~/.dsh/.agent-presets/agate/` 目录**可以直接删除**（`--uninstall` 亦会顺带清掉其中**指向本安装**的软链，用户自己的文件保留）。核对方式：`python3 ~/.agate/scripts/agate-setup.py --list` 应报告 profile patch 里的 `preset-agate` 声明块，而不是那个目录。
- **为什么修**：旧形态下工具长期报 ✅ 而 DSH 里根本没有该模式——实测最后一个用上 agate preset 的会话停在 2026-09-20 22:25，此后每个会话都落 `standard`。

**不受影响**：**Claude Code / OpenCode / Codex 用户不是破坏性变更**——本次只涉及 DSH 的接入载体，这三个平台的身份注册物与命令未变（软链 / 副本 / skill），无需任何动作。DSH 用户也无需迁移任务数据，只是旧接入物失效、需重跑那条命令刷新。

### 完整卸载

> 卸载功能自 **v0.75.0** 起已发布（不再是"尚未发布"）。步骤、三条安全约束与设计理由的**权威源** =
> `agate/AGENTS.md`「卸载」节；用户视角的简版 = `agate/SETUP.md`。本文件不重复（重复即漂移）。

```bash
python3 ~/.agate/scripts/agate-setup.py --list                      # 看装了什么（含台账项目）
python3 ~/.agate/scripts/agate-setup.py --uninstall --all-projects  # 清接入物（全局 + 每个装过的项目）
python3 ~/.agate/scripts/agate-setup.py --uninstall --purge         # 再删本体
```

> **不要直接 `rm -rf ~/.agate`**：那只删本体，平台接入物与项目侧 hook 会留下断链或陈旧副本
> （复制模式下的**可执行**陈旧 hook 让 `git commit` 失败；软链断链或非可执行副本则被 git 静默忽略）。

### v0.75.0 — 完整卸载（**无破坏性变更**）

**升级方式**：`python3 ~/.agate/scripts/agate-install.py latest`（幂等）。**零迁移动作**。

> 实现注记：本节平台名为平台接入细节的记述，非协议语义定义。

**新增**：

- **`agate-setup.py --uninstall`（完整卸载）**——此前只有"装"没有"卸"：`--list` 查看已装、
  `--dry-run` 预览、`--uninstall` 清接入物（`--scope global|project`）、`--all-projects`
  清台账里每个装过的项目、`--purge` 删本体。
  **三条安全约束**：① 删前**按事实验证归属**（证不出则保留并报告）；② 用户工作数据
  （`agate-workspace/` 等）**只报告不删**；③ 装 hook 时备份的用户原文件卸载时**还原**。
- **项目安装台账** `<安装根>/installed-projects.json`：`--scope project` 安装时登记，
  解决"全局装一次 + 多项目分散装 → 卸载不知项目在哪"的散落问题。台账**只作索引**。

**修复**：

- **复制模式装出的 hook 不可执行 → git 静默忽略 → gate 兜底无声失效**（v0.73.0 起存在）：
  `shutil.copyfile` 不携带权限位，且只对源脚本补执行位、未对目标补位 → Windows
  （无符号链接权限）与手工走复制模式时，`git commit` 报"钩子被忽略"且 **exit 0**。
  现复制后显式补执行位。
- `--scope project` 的**安装基准与卸载/台账不一致**（安装按进程 cwd、其余按 git 根）：
  在仓库子目录安装会让那些产物**永远清不掉**；现统一以 git 根为基准。
- 未安装提示聚合、`agate-debt-check.py` 校验加强等（见 `CHANGELOG.md`）。

**注意**：**不要用 `rm -rf ~/.agate` 卸载**——那只删本体，平台接入物与项目侧 hook 会留下
断链或陈旧副本（复制模式下的可执行陈旧 hook 会让 `git commit` 失败）。用上面的 `--uninstall`。

### v0.74.0 — 平台接入命令化 + 适配层去漂移（**无破坏性变更**）

> 实现注记：本节平台名为**平台接入细节**的记述（非协议语义定义）——协议语义层不感知具体平台的注册机制与工具名。

**升级方式**：`python3 ~/.agate/scripts/agate-install.py latest`（幂等）。**零迁移动作**——未改 `.state.yaml` schema、既有任务文件格式、`phases.yaml`、gate 分支或审计链。

**新增/变更要点**：

- **`agate-setup.py`（新命令）**：一条命令完成「平台身份注册（默认全局）+ 装 git hook」，取代 `SETUP.md`「步骤 2」原先的逐平台手工 `ln -sf` / `cp`。幂等、既有非本工具文件先备份、Windows 无符号链接权限时退化复制。
- **Codex 平台接入**：新增 `assets/templates/codex/SKILL.md`。**注意其特有硬约束**——Codex 会话上下文默认「未显式要求则不派发子 agent」，而本协议模型建立在主 Agent 派发之上，不写明则各阶段**静默不派发**；适配层已含该要求。
- **平台适配层去漂移**：适配载体只做「指向 + 平台差异」，不再复制协议内容（此前 DSH 的 persona 抄了「会话开始步骤」，模板改路径后副本未跟 → 实测失实）。
- **接入产物检测**（`agate-summary.py`）：覆盖四个平台的全局接入产物，给两级信号——指向**不在任何已装版本树内**（异物 / 临时副本 / 开发 checkout）→ 警告「漂移」；指向**已装但非机器 `current`** 的版本 → 信息级「版本落后」。**升级后若提示「版本落后」，重跑 `python3 ~/.agate/scripts/agate-setup.py` 即可跟上。**
- **`agate-debt-check.py` 校验加强**：`evidence` / `closure_criteria` 增加元素类型校验，并拒绝空/无已知键的 `evidence` 条目（存量条目已全量扫描，零误伤）。
- **修复**：上述接入产物检测在 v0.73.0 中的两处缺陷——① 经 `~/.agate/scripts/`（**SETUP.md 规定的调用方式**）调用时因权威根解析错误而**静默漏检**；② 从开发 checkout 调用时**误报漂移**。

### v0.73.0 — 安装与多版本模型统一（TAG0037：RM-AG0066；**BREAKING**）

> **BREAKING：v0.73.0 起删除旧单软链布局支持**（`~/.agate` 直接是指向仓库 `agate/` 子目录的软链）。
> **影响面**：仅仍在使用软链布局的存量用户（`readlink ~/.agate` 有输出即是）；已在版本管理布局（`~/.agate/` 是含 `vX.Y.Z/` 与 `latest`/`current` 的实体目录）的用户**无需任何动作**。已知存量仅 1 个，且已迁移。

1. **迁移三步（软链用户必做）**：软链基址下 `agate-install.py` / `agate-resolve.py` / `install-offline.py` / `install.sh` 一律 fail-closed 并打印同一段三步（文案同源）：
   `mv ~/.agate ~/.agate.bak` → `mkdir -p ~/.agate` → `install.sh --versions`（迁移完成后亦可 `python3 ~/.agate/scripts/agate-install.py latest`）。
   备份 `~/.agate.bak` 是旧软链本身，确认新布局可用后自行清理。软链若指向**完整版本根**（含 `vX.Y.Z/` 与 `current` 链），解析仍可用，仅安装类命令须先改为实体目录。
2. **解析链由五层改三层**：`AGATE_ROOT` > `AGATE_HOME` → 项目 `.agate-version` → `current` 指针链；删除"软链目标即协议根"的兜底层。`AGATE_REASON` 不再出现 `legacy 软链布局（无版本指针）`。
3. **`install.sh` 无参语义变更**：原无参 = 建软链单布局；现在**无参与 `--versions` 等价**，进入版本管理布局（其他参数 → 用法 + exit 2）。
4. **废弃环境变量**：`AGATE_REPO_DIR`、`AGATE_SYMLINK` 已废弃且被忽略（设置任一则 `install.sh` 向 stderr 打一行 WARNING，不再创建其指向的路径）；版本根用 `AGATE_HOME` 指定，主克隆上游用 `AGATE_REPO_URL`。
5. **版本目录改为"本体包"形态**：新装的 `vX.Y.Z/` 只含 `agate/` 与登记根文件（`CHANGELOG.md` / `LICENSE` / `NOTICES.md`），不再是整仓检出；契约与边界清单见「版本目录结构契约」。**已装的整仓形态版本目录继续可解析，不迁移、不归一化。**
6. **新增 Release + portable 安装**：Release 资产 = 本体 tarball `agateon-vX.Y.Z.tar.gz` + 各平台离线包 + `SHA256SUMS`；无 git 环境按「portable 安装」小节命令即可安装（`--adopt` / `--check --portable`）。`SHA256SUMS` 只防下载损坏、不认证发布者。
7. **升级说明（两步升级，仅文档）**：v0.72.x 用户**用旧安装器**（旧 `install.sh` / 旧根 `scripts/agate-install.py`）升级到 v0.73.0 时，装出的 v0.73.0 **自身仍是旧整仓形态**（旧安装器不认识本体包；该形态仍可解析、可用）。该次安装会把根 `scripts/` 同步为 v0.73.0 自带的新安装器，此后经根 `scripts/` 执行的安装（`agate-install.py latest` / `vX.Y.Z`）才只装本体、得到契约形态。既有整仓形态版本目录无需处理（见上条）。
   ⚠️ **2026-10-10 更新（RM-AG0069）**：`install.sh` 现在遇 `repo/` 已存在会先 `git pull --ff-only` 更新它（失败降级为 WARNING、不阻断、不改写本地历史）⇒ **重跑 `install.sh` 即可获得最新安装器**，不再必须手工两步。
8. **钉老版本的副作用**：`agate-install.py vX.Y.Z` 预装老版本会把根 `scripts/` 同步为**该老版本的安装器**，其后再执行 `latest` 可能重走旧安装路径。须先 `python3 ~/.agate/scripts/agate-install.py latest`（用新版本重新同步根 `scripts/`）或直接用 `repo/` 里最新版的安装器。
9. **仅仓库开发者可用的内容**：`agate/tests/` 不进本体包（包内对 `agate/tests/README.md` 的引用仅对 git 仓库开发者有效）。
10. **离线路径行为收紧（使用 `agate-pack-offline.py` / `install-offline.py` 的用户注意）**：
    - **旧格式 bundle 被拒绝**：v0.73.0 之前打出的 bundle（顶层含 `agate/agate/scripts` 双层嵌套）会被 `install-offline.py` 拒绝，报「bundle 为旧格式……请用新版 `agate-pack-offline.py` 重新打包」；须在外网机器用新版打包器重新打包，目标目录不会留下半装内容。新 bundle 顶层 = `agate/` + 登记根文件 + `wheels/` + `manifest.json`，manifest 新增 `files` 清单与 `source_ref`。
    - **同版本重装 = 替换**：`vX.Y.Z/` 已存在时，`install-offline.py` 改为替换该目录（旧目录先移入带标记的备份容器，新版就位且指针写入成功后才删除；中途失败则还原旧目录与 `latest`/`current` 指针）。在线路径 `agate-install.py vX.Y.Z` 仍是"已存在即跳过"。
    - **打包输出目录已存在则拒绝覆盖**：`agate-pack-offline.py` 不清空、不删除既有内容，须换新的 `--outdir` 或自行移走旧 bundle。
    - **版本目录不再写额外文件**：离线安装不再写 `.installed-version` 与 `.agate-root`；`--include-python` 打入 bundle 的嵌入式 python 组件不再落入 `vX.Y.Z/`（安装时仅打印一行说明）；`AGATE_HOOK_COPY_MODE` 不再影响离线安装写出的 `current` 指针（POSIX 下为软链）。
    - **废弃环境变量（`install.sh`）**：`AGATE_REPO_DIR` / `AGATE_SYMLINK` 见第 4 条，设置时仅 stderr 一行 WARNING 并被忽略。

### v0.72.0 — MVWU 阶段 1 观测（TAG0036：RM-AG0063 阶段 1）

> **本版本无破坏性变更，零迁移动作**——未改 `.state.yaml` schema / 既有任务文件格式 / `phases.yaml` / gate 分支
> （`check-gate.py` 零改动）/ 审计链（`gate-events.jsonl`、`check-p6-provenance.py`、`check-judge-verdict.py` 零改动）/
> 3 个 hook 薄壳（本任务改动清单无 `.sh` 改动），无需重跑 `install-hook.py`（软链布局 `git pull` 即生效；Windows 复制模式
> 重跑 SETUP.md 步骤 2 的 `cp`）。

1. **新增 `agate/scripts/check-mvwu.py` 观测脚本——不挂 gate / hook / CI，任一 verdict 均 exit 0**：读取任务目录
   `P2-design.md` 的 `dispatch_plan.batches` 与 `P4-evidence/<id>.log`，对每批做六项静态检查并输出四态 verdict
   （`PASS` / `FAIL` / `EXPECTED_RED` / `UNKNOWN`；**`UNKNOWN` 不等价于 `PASS`，不得作为放行依据**）。只读、不改 `.state.yaml`、
   不执行 `tests_filter`。`--observe` 模式输出可粘贴进观察表的 7 列行。**既有项目不需要任何动作**；如想采集观察行，可对含
   `dispatch_plan.batches` 的任务运行 `python3 {agate_root}/scripts/check-mvwu.py --observe <task_dir>`。
2. **`dispatch_plan.batches[]` 新增两个可选键 `tests_filter` / `output`——缺省行为完全不变**：`tests_filter`（该批测试过滤表达式）
   与 `output`（该批声明的产出文件集，供 `--observe` 比对 boundary）均为**可选**；不写则既有任务的 P2 gate 结果与本版本前逐字节一致
   （`check-gate.py` 的 `_gate_p2_dispatch_plan` 不拒绝未知键，本任务未改它）。新任务由 architect 在 P2 按
   `agate/assets/execution-roles/architect.md` 新增节与 P2 阶段卡写法说明选择性填写（示例中 `python -m pytest` 仅示意，解释器名以本项目
   `AGATE_PYTHON` / `probe_python` 探测为准）。
3. **新增 `P4-evidence/{batch}.log` 证据落点约定——仅成文，不新增 gate 校验**：P4 阶段卡新节与 `task-files.md` 登记该目录与逐行
   `key: value` 格式（`command` / `exit_code` / `git_head` / `timestamp` / `expected_red` / `duration_seconds`，可选 `failed_tests`），
   由主 Agent 在批 commit 前**机械转录**测试运行结果。该目录**不进** judge 白名单 / provenance 审计面 / 目录登记（`grep P4-evidence
   agate/rules/` 0 命中）；既有项目**不需要**创建该目录，无 `P4-evidence/` 时 `check-mvwu.py` 判该批 `UNKNOWN`（reason=evidence），不报错。
4. **⑤ 组方法学概念成文——纯文档新增 / 补充**：`CONTEXT.md` 新增 5 个术语；`role-system.md` 新增「审查锚点（Deep Modules）」节；P2 卡 /
   `architect.md` 新增批切分判据（Tracer Bullet / Vertical Slice）、Walking Skeleton 吸收/拒绝说明（与既有 `P2-skeleton.md` 机制**同词
   不同义**，不动机制）、架构适应度检查（Fitness Functions，由项目自选、协议本体不提供检查）；`adr.md` 头部新增复审触发条件；P2 / P7
   卡新增 `decisions/` 落点与过时标注核对说明。**均只成文、不宣称机制已生效**，不改动既有阶段卡片判定逻辑、gate 脚本、状态机。
5. **`agate-workspace/decisions/` 目录**：仅当项目产生**跨任务架构决策**时才由项目自行创建并落笔（P2 卡写明「P2 开始前读取既有决策 /
   P2 定稿后写入」；P7 卡新增第 6 项为**核对**，缺失记为待办、不 author 决策正文）。**既有项目无需预先创建**；本仓库该目录当前不存在（`ls
   agate-workspace/decisions` 实测无此目录）。
6. **升级动作**：`git pull` 即完成；无迁移动作。老项目：无需动作；新项目：照常 `SETUP.md`，无新增步骤。（CHECK 13：CHANGELOG 最新版 ↔
   UPGRADING §3 章节一致。）

### v0.71.1 — gate 健壮性批（TAG0035：DEBT0037/0038 修复 + RM-AG0062）

> **本版本无破坏性变更，零迁移动作**——未改 `.state.yaml` schema / 既有任务文件格式 /
> 3 个 hook 薄壳（本任务改动清单无 `.sh` 改动），无需重跑 `install-hook.py`（软链布局
> `git pull` 即生效；Windows 复制模式重跑 SETUP.md 步骤 2 的 `cp`）。

1. **未知阶段 fail-closed——对合规调用零影响**：`check-gate.py` 收到"未注册 gate 函数"的
   阶段名时退出码从 `2`（误与已知阶段"通过"码相同）改为 `1`（fail-closed）。标准 P0-P8 十个
   已知阶段的判定路径完全不变，只影响此前会被静默误判为"通过"的未知/拼写错误阶段名场景。
2. **三处非数字阶段名判据修复——对合规调用零影响**：`check-gate.py` 回退检测 /
   `check-state-transition.py` `phase_num()` / `pre-commit-gate.py` 一致性 WARNING 三处，此前
   遇到非数字阶段名会静默短路或映射为 `0`，现改为显式报错或 WARNING 提示。标准数字阶段名
   （P0-P8）的解析与判定结果逐字节不变（回归测试 BDD-7 已验证）。
3. **`_gate_p4` 完整度判据放宽（DEBT0037）——只放宽真实存在代码交付证据的场景**：判据从
   "当前暂存区快照"放宽为"本 phase 历史 commit 曾真实引入过代码 diff"，修复多提交 P4 阶段 /
   P5→P4 回退后修复 commit 被误拦截、需主 Agent 手动 `_advance` 的问题。纯文档且无代码历史的
   场景仍按原判据拦截（`return 1`），拦截力未削弱。
4. **judge 信息隔离黑/白名单 3 处假阳性修复（DEBT0038）——只消除误判，不放宽真实自述场景**：
   `check-judge-verdict.py` 修正协议阶段卡片路径引用误判入黑名单、角色定义文件路径误判为
   白名单外、`P6-evidence/` 目录裸文件名误报三处问题；`dispatch-protocol.md`/
   `agate/phase-cards/P6-acceptance.md` 同步补充说明。真实自述违规场景（无路径前缀直接引用
   任务自己的产出文件）仍正确拦截（回归红灯用例锁定）。
5. **升级动作**：`git pull` 即完成；无迁移动作。

### v0.71.0 — 派发路由（配置驱动跨 CLI/model 派发 + tmux 观测，TAG0034：RM-AG0060 epic）

> **本版本无破坏性变更，零迁移动作**——未改 `.state.yaml` schema / 既有任务文件格式 /
> 3 个 hook 薄壳（本任务改动清单无 `.sh` 改动），无需重跑 `install-hook.py`（软链布局
> `git pull` 即生效；Windows 复制模式重跑 SETUP.md 步骤 2 的 `cp`）。

1. **新增 `agate dispatch route` 子命令 + `agate_dispatch_route.py` helper + `dispatch_route`
   事件 + `agate/rules/dispatch-tiers.yaml` 档位词表 + 项目级
   `agate-workspace/dispatch-routing.yaml` ——不配置 = 逐字节现状**：派发路由是**机会式
   启用**能力。不新建 `agate-workspace/dispatch-routing.yaml`、`dispatch-tiers.yaml` 出厂
   全 `standard` 时，主 Agent 派发行为与本版本前完全一致（BDD-39/40 字节基线 + 无配置回归
   已验）。`agate-dispatch.py` 既有渲染路径（无 `route` 参数）逐字节不变。
2. **`check-events.py` 第 8 条 `dispatch_route` 理由码枚举审计——对既有账本零影响**：既有任务
   `gate-events.jsonl` 无 `dispatch_route` 行时该分支不进入，第 1-7 条审计不受影响。
3. **tmux 观测层默认关**：feature flag `AGATE_DISPATCH_TMUX` 出厂关闭；目标部署环境需按
   `docs/research/cross-platform-dispatch-mechanics.md` §10 在自己的 tmux 版本上复跑验证后
   方可开启。
4. **`dispatch-protocol.md`「派发编排机制」新增「### 0. 派发路由」子节 + ADR-013 +
   LIMITATIONS.md 局限 2 缓解链段 + `architect.md` / `SETUP.md` / `platform-notes.md`
   小节——纯文档新增 / 补充**：不改动既有阶段卡片、gate 脚本判定逻辑、状态机。
5. **升级动作**：`git pull` 即完成；无迁移动作。（CHECK 13：CHANGELOG 最新版 ↔ UPGRADING §3
   章节一致。）

### v0.70.0 — Codex 命令流适配器 + 平台接入（TAG0033：RM-AG0061 + DEBT0035）

> **本版本无破坏性变更，零迁移动作**——未改 `.state.yaml` schema / 既有任务文件格式 /
> 3 个 hook 薄壳（本任务改动清单无 `.sh` 改动），无需重跑 `install-hook.py`（软链布局
> `git pull` 即生效；Windows 复制模式重跑 SETUP.md 步骤 2 的 `cp`）。

1. **新增 `CodexAdapter`（`agate-cmdstream-adapters.py` 的 `ADAPTERS` 注册表键 `"codex"`）
   ——对已有任务零影响**：纯增量新增第四个命令流适配器（前三个既有适配器不动），把
   `~/.codex/sessions/**/rollout-*.jsonl` 解析为既有 `CommandRecord` IR。检测引擎 / 阈值
   （RM-AG0055 §3.4.3）/ `CommandRecord` IR / 既有三个平台适配器 class 体 **零改动**——
   未启用 Codex 的项目行为完全不变。
2. **F1 修复（DEBT0035，本版本关闭）——仅影响 Codex 会话解析**：`CodexAdapter` 的 pending
   判据从 `item.status != "completed"` 收紧为「无终态信号才算 pending」（`_codex_is_finished`
   helper）。修复对象是本任务内新增的 `CodexAdapter`，不触及任何既有平台适配器或检测引擎。
3. **`agate/platform-notes.md` Codex 章补完整 + `agate/SETUP.md` 新增「步骤 2-Codex」小节
   ——纯文档新增**：能力矩阵 / model 阵容 / `multi_agent` feature flag / 接入步骤；不改动
   既有平台章节，不约束下游任务的产出格式。
4. **升级动作**：`git pull` 即完成；无迁移动作。（CHECK 13：CHANGELOG 最新版 ↔ UPGRADING §3
   章节一致。）

### v0.69.0 — 版本管理生命周期可用性批（TAG0032：RM-AG0058 + DEBT0034）

> **本版本有一处行为变化（install 对 legacy 软链布局 fail-closed 拒绝），其余为纯增量。**
> 未改 `.state.yaml` schema / 既有任务文件格式 / 3 个 hook 薄壳（本任务改动清单无 hook `.sh`
> 改动），无需重跑 `install-hook.py`。

1. **install 对 legacy 软链布局 `~/.agate` fail-closed 拒绝（行为变化）——仅影响主动跑
   `agate-install.py` / `install.sh --versions` 的用户**：此前这两条入口会穿透 `~/.agate`
   软链，把 `repo/` · `vX.Y.Z/` 静默建进软链指向的源仓库 `agate/` 内；现检测到 `~/.agate`
   为软链即拒绝、打印迁移指引后 `exit 1`。
   **迁移动作（三步，仅当你要切到版本管理布局时才需要）**：
   ```bash
   mv ~/.agate ~/.agate.bak      # 1. 备份现有软链
   mkdir -p ~/.agate             # 2. 建真实目录
   install.sh --versions        # 3. 一键搭版本管理布局（repo/ + 首个 vX.Y.Z/ + latest/current 指针 + 根 scripts/ 副本）
   ```
   **legacy 单软链用户不跑 `agate-install`，行为完全不变**——沿用 `git pull` 升级 `~/.agate`
   软链指向的仓库即可（§1 通用升级步骤），本版本对该路径零迁移动作。
2. **`agate-install.py latest` 显式别名 + `install.sh --versions` 子命令——纯增量**：
   `latest` = 无参 install 的显式别名（幂等）；`--versions` 一键从零搭版本管理布局。
   既有无参 `agate-install.py` 调用行为不变。
3. **resolve 链新增「元仓库整仓形态」版本目录支持——对既有「根即协议」部署零回归**：
   `_protocol_root` 两形态探测（`vdir/scripts` 先 → `vdir`；`vdir/agate/scripts` 后 →
   `vdir/agate`；皆无 → `vdir` 原样 + 下游 fail-closed 兜底不变）。探测顺序不可颠倒。
   仅让 GitHub 直装的 agateon 整仓版本目录（协议在 `agate/` 子目录）可正确解析。
4. **版本管理布局新增根 `~/.agate/scripts/` 入口副本——纯增量**：单源 `copytree`（非软链），
   随每次安装 / 升级刷新；不参与 hook 版本解析。
5. **升级动作**：软链布局 `git pull` 即完成；切版本管理布局按上述三步。

### v0.68.0 — 验收盲区机制批（TAG0030：RM-AG0057 四类 + DEBT0024/25/26）

> **本版本无破坏性变更，零迁移动作**——未改 `.state.yaml` schema / 既有任务文件格式 /
> 3 个 hook 薄壳（本任务改动清单无 `.sh` 改动），无需重跑 `install-hook.py`（软链布局
> `git pull` 即生效；Windows 复制模式重跑 SETUP.md 步骤 2 的 `cp`）。

1. **测试副作用/环境还原 gate（RM-AG0057-①）——对已有任务零影响**：P3/P4 卡新增创建型测试清理
   钩子要求（创建即注册、无条件删除、接受 200/204/404——afterEach 清理队列模式）；P6 卡验收流程
   新增 post-test 环境残留检查步骤（快照比对或清理钩子验证二选一）；dispatch-context 模板约束节
   补环境清理/环境还原条目位。均为条文新增，约束下游新任务的测试写法，不改变既有测试/验收语义。
2. **P1 人工体验路径验收节（RM-AG0057-②）——对存量任务零影响**：P1 卡 + analyst 角色新增「人工
   体验路径验收」要求（凡用户可见页面且内容受 seed 影响，强制补「Given seed 数据 → 页面有内容」
   BDD）。约束的是下游 frontend 任务的 P1 产出，不改变既有 fixture 验收机制。
3. **plan-design-review 形态驱动化（RM-AG0057-③）——对已有评审产出零影响**：评审角色先读受评任务
   `ui_render_shape` 再加载维度组评分细则；0-10 评分与 status 门槛映射原文保留，无形态声明回落
   布局型默认。
4. **视觉契约断言收录 + TAG0027 复盘三连（RM-AG0057-④ + DEBT0024/25/26）——均为条文新增**：视觉
   契约可表达子集（五类 DOM 度量）收录 architect 视觉 checklist；verifier 证据形式指南补 DOM 度量
   量化证据句；tests/README 写明 gate 消费方夹具走真实 gate 语义；AGENTS.md 新增「新增 CHECK 上线前
   先全量扫描存量」第 0 步；dispatch-context 模板补「改动体量 >5 文件按体量评估拆小」默认指导。
5. **升级动作**：`git pull` 即完成；无迁移动作。

### v0.67.2 — DEBT 存量修复批（TAG0031：DEBT0002/3/4/7/16/17/18）

> **本版本无破坏性变更，零迁移动作**——未改 `.state.yaml` schema / 既有任务文件格式 /
> 3 个 hook 薄壳（本任务改动清单无 `.sh` 改动），无需重跑 `install-hook.py`（软链布局
> `git pull` 即生效；Windows 复制模式重跑 SETUP.md 步骤 2 的 `cp`）。

1. **离线包 hash 工具共享——对合规调用零影响**：`compute_sha256` 从 `agate-pack-offline.py`/
   `install-offline.py` 各自实现收敛到 `agate_common.py` 单点定义，两侧改 import 共享，函数
   签名/行为不变，仅定义位置迁移。
2. **离线安装引导逻辑增强——对合规调用零影响**：`install-offline.py` 新增 `_ensure_agate_common`
   引导函数处理 pyyaml 组件的离线 bootstrap 时序（先 checksum 校验、通过才 pip install），
   `verify_checksums` 的对外行为（checksum 不匹配即拒绝安装）不变。
3. **卸载引用扫描新增 WARNING 提示——纯增量，不改变卸载判定结果**：命中限流边界（深度>4 /
   mtime 超窗）时 stderr 多输出一行 WARNING，`_find_references` 是否允许卸载的判定逻辑本身
   不变。
4. **check-gate.py 三处健壮性修复——对合规产出零影响**：gate_p4 CODE-MAP 路径解析改用权威函数
   （标准场景结果不变）；「新增文件核对表」判定改整行匹配（真实标题存在时判定不变，只消除
   自指散文误判）；`agate_common` import 降级 stub 改 fail-closed（仅在 agate_common 不可导入
   的安装破损场景才触发新行为，正常安装不可达）。
5. **升级动作**：`git pull` 即完成；无迁移动作。

### v0.67.1 — gate 命令解析器与 TDD 红灯判定缺口修复（TAG0029：RM-AG0056 + DEBT0023/0027）

> **本版本无破坏性变更，零迁移动作**——未改 `.state.yaml` schema / 既有任务文件格式 /
> 3 个 hook 薄壳（本任务改动清单无 `.sh` 改动），无需重跑 `install-hook.py`（软链布局
> `git pull` 即生效；Windows 复制模式重跑 SETUP.md 步骤 2 的 `cp`）。

1. **gate 解析语义收紧——对合规任务零影响**：`P3_js` / `P3_html` 历史多栈形态退役
   （`gate_commands` 检测键收紧为精确键，DEBT0023）；真实任务 P2 从未声明 `P3_xxx` 检测键，
   存量测试已同步；未来多栈回归走协议修订登记收集后缀。值清洗 fail-closed 只影响"命令值同行
   带注释"写法（此前本就 `bash -c` 报 exit 2 失败），合规写法（独立行注释）行为不变。
2. **judge exit 2 改判——对真实红灯零影响**：此前 exit 2（命令串本身语法错误，`bash -c`
   未起运行器）落末尾误判红灯可推进（DEBT0027 假绿灯）；现改判 exit 1（A 类）。真实测试红灯
   （运行器正常退出）判定路径不变。
3. **R2 fixture 豁免——对代码面零影响**：豁免绑定目录声明（`agate/tests/fixtures/`
   路径前缀），仅 R2 数据面跳过；目录外裸 `python3` 调用仍命中 exit 1。
4. **升级动作**：`git pull` 即完成；无迁移动作。

### v0.67.0 — subagent 存活可观测性与受控自主再派发（TAG0028：RM-AG0055）

> **本版本无破坏性变更，零迁移动作**——未改 `.state.yaml` schema / 既有任务文件格式 /
> 3 个 hook 薄壳（本任务改动清单无 `.sh` 改动），无需重跑 `install-hook.py`（软链布局
> `git pull` 即生效；Windows 复制模式重跑 SETUP.md 步骤 2 的 `cp`）。

1. **新增命令流检测机制——对已有任务零影响**：三个新脚本（`agate-cmdstream-ir.py` /
   `agate-cmdstream-adapters.py` / `agate-cmdstream-detect.py`）为纯新增消费方；检测输出定位
   "证据 + 触发核查"（不自动判死），不改变既有存活机制（progress.md 语义进展职责不变）；
   `maintainability.yaml` 新增 `cmdstream_detection:` 节为可选配置，缺失/损坏兜底默认值，
   无强制、无升级动作。
2. **受控自主再派发——对已有 subagent 零影响**：子派发权限为"可被授予"而非默认开放，
   未授权 subagent 行为不变；judge 类角色不适用；dispatch-context 模板新增「不启用子派发
   能力」声明位为可选字段。
3. **升级动作**：`git pull` 即完成；无迁移动作。

### v0.66.0 — 编排语义统一落地（TAG0027：RM-AG0054）

> **本版本无破坏性变更，零迁移动作**——未改 `.state.yaml` schema / 既有任务文件格式 /
> 3 个 hook 薄壳（本任务改动清单无 `.sh` 改动），无需重跑 `install-hook.py`（软链布局 `git pull`
> 即生效；Windows 复制模式重跑 SETUP.md 步骤 2 的 `cp`）。

1. **新增推进侧 CLI 与转移表字段——对已有任务零影响**：`agate next` / `agate advance` /
   `agate dispatch` 为新增消费方，不改变既有手动推进/手工 dispatch-context 路径；存量任务
   dispatch-context（物理占位符注入）由审计 2 文件版逻辑继续覆盖；`phases.yaml` 新键
   （next/retreat/gate_pass_exit/gate_subphase）只被新 CLI/新检查消费，既有 check-gate /
   check-state-transition 返回语义不变（check-gate exit 2 = 多数 phase 正常通过码的口径以
   `phases.yaml gate_pass_exit` 声明为准）。
2. **编排心智标记约定（护栏 1）**：协议文档叙述段若提平台名（OpenCode / Claude Code / DSH /
   workflow / ralph / goal / task 词边界），须挂 `> 实现注记：` 标记或落入豁免结构
   （platform-notes.md / SETUP.md 整文件 + WORKFLOW.md「已知适用环境」表 +
   assets/templates/dsh/ 平台食谱目录）——新增/改写协议 md 文档时注意（CHECK 14/15 CI 硬校验）。
   此条只约束协议维护者，不约束协议使用者。

> 实现注记：上段平台名清单（OpenCode / Claude Code / DSH / workflow / ralph / goal / task）是
> 护栏 1 检查触发的词表说明（元信息，描述 CHECK 14/15 扫什么），非协议语义定义；本升级章节为
> 历史变更记录叙事。
3. **升级动作**：`git pull` 即完成；无迁移动作。

### v0.65.0 — 维护性反模式 gate（TAG0026：RM-AG0046）

> **本版本无破坏性变更，零迁移动作**。

**① 新增检测器与 P4 三重门槛——对已有任务的兼容性说明（TAG0026 要点）**：新增
`agate/scripts/check-maintainability.py`（god-file 跨越 + fuzzy-boundary 检测，diff 驱动）与
`check-gate.py` gate_p4 三重门槛（violations 非空时要求 known-violations.md 登记 + 数量对齐 +
P4 评审 approve 三者齐全才放行）。对已有任务**零影响**：既有任务无 `known-violations.md`
时，三重门槛仅在 violations 非空时触发；violations 为空 / 检测未部署 / git 通道不可用三场景
gate_p4 行为与旧版完全一致。新模板 `agate/assets/templates/known-violations-template.md`
仅 violations 非空的任务需要使用。

**② 可选配置**：`agate-workspace/maintainability.yaml` 为可选配置（god-file 阈值 + 正则集，
文件内注释注明"默认值仅供参考可配置"）——不创建则使用内置默认值，无强制、无升级动作。

**③ 升级动作**：`git pull` 即完成（软链布局自动生效）；复制模式（Windows）需重跑
SETUP.md 步骤 2 的 `cp`。本版本未改 3 个 hook 薄壳，无需重跑 `install-hook.py`。

**④ gate 行为收紧说明（合法数据无影响）**：gate_p4 新增的阻断仅针对"本次 diff 引入反模式
且未登记"场景——历史合规任务（无 staged 代码 violation）不受影响。

### v0.64.0 — Agateon 品牌改名 Phase 0-1（TAG0025：RM-AG0035 剩余工作②）+ 维护性变更批

> **本版本无破坏性变更，零迁移动作**。GitHub 主仓改名不影响已有 clone/CI（301 跳转兜底，
> 且本机 remote 已主动迁移不依赖跳转）；本地目录名/`~/.agate`/`AGATE_*`/`agate-*.py`/
> `agate_common` 等内部命名空间均未改动。

**① GitHub 主仓改名**：主仓已改名为 `randomgitsrc/agateon`。已 clone 的项目**无需任何
动作**——旧 URL 301 自动跳转（`git fetch`/`git pull`/`git clone` 均可继续用旧 URL，性能上会多
一次重定向）；若想直接指向新仓，可选执行 `git remote set-url origin
https://github.com/randomgitsrc/agateon.git`。新用户的一键安装脚本（`install.sh`）与
`agate-install.py` 默认仓库地址已同步指向新仓，无需额外配置。

**② CHECK 13：CHANGELOG↔UPGRADING 章节对应性检查（RM-AG0052）**：`check-protocol-consistency.py`
新增校验项，仅影响 dogfooding 本仓库协议自身开发流程（消费方项目一般不运行此脚本），不影响
下游项目。

**③ CI 修复（consistency job fetch tags / docs-only PR 合并）**：仅影响本仓库自身 CI 流水线，
不影响下游消费方项目。

**通用升级动作**：`git pull` 即完成（软链布局）；无需重跑 `install-hook.py`（无 hook 变更）。

### v0.63.0 — 工具链批（TAG0024：agate-md-field-set / roadmap-done 健壮性）

> **本版本无破坏性变更，零迁移动作**。新增 CLI 工具随 `git pull` 自动可用，无需任何重装步骤
> （本版本未改 3 个 hook 薄壳与任何字段格式）。

**① 新增工具（无安装步骤）**：`agate-md-field-set.py` / `agate-md-field-set-gate-commands.py`
（"写入即校验"的结构化字段写入，RM-AG0048 一期）——脚本即产品，软链布局 `git pull` 后自动可用；
复制模式（Windows）需重跑 SETUP.md 步骤 2 的 `cp`。

**② gate 行为收紧（合法数据无影响）**：
- `check-gate.py` `_check_roadmap_done()` 列数判据改为精确匹配 9 列（原 ≥8，DEBT0019）：
  合法 roadmap.md（9 列）判定结果不变；单元格含字面 `|` 等非法列数行从"错位取值"改为"整行跳过 + WARNING"。
- `gate_p8()` 的 roadmap 路径改以 `git rev-parse --show-toplevel` 仓库根锚定（DEBT0020）：
  非仓库根 CWD 调用不再静默失配（原静默跳过 → 现正常执行校验）。**升级动作**：无；但历史习惯
  在非仓库根 CWD 跑 gate 且 roadmap 未回写 done 的项目，此后会被真实校验拦到（本就是应拦行为）。

**③ 其余（无升级动作）**：RM-AG0049/50 协议文档自洽（纯文档口径统一）、check-pruning.py 测试隔离
修复（测试侧）、ADR-011 引导型 CLI 权限原则（决策记录）。

**通用升级动作**：`git pull` 即完成（软链布局）；通用步骤的 `install-hook.py` 重跑对本版本无必要
（无 hook 变更），跑了也无害。

### v0.62.0 — 机制校验补强批（TAG0023：RM-AG0042 retries 对应性 / RM-AG0043 roadmap 回写反查）

> **本版本含 gate 行为收紧**（无字段/格式变更，仅新增校验点）。升级前逐条对照，
> 未触及项零动作（"不动则无感"原则不变）。

**① 门槛失败事件 ↔ retries 对应性校验（RM-AG0042，影响：进行中任务）**

- `check-state-transition.py` 新增 `check_retries_correspondence()`，覆盖三类事件源：
  - **评审 rejected**（扫描评审角色 retry/rev dispatch-context 文件，C8 已知评审角色 token 精确枚举）
    → 检测到事件而 `.state.yaml` `retries[Pn]` 为空/缺失 → 高优 WARNING（不阻断，信号源置信度较低）；
  - **P5→P4 等单步回退**（`get_old_phase()` 的 git-show-HEAD 范式，`old_num > new_num` 且暂存版本
    `retries` 长度未增长）→ **exit 1 阻断**（结构化数值比较，误报率低）；
  - **子代理空返回重派**（"空返回"/"重派"关键词扫描）→ 高优 WARNING（不阻断）。
- 升级动作：进行中任务若曾发生门槛失败事件但 `retries` 为空，需补写对应条目再推进（P1/P2 卡已要求
  评审被拒即写 retries）；新任务无动作。

**② P8 roadmap 回写 done 反查（RM-AG0043，影响：P8 发布流程）**

- `check-gate.py` `gate_p8()` 新增 `_check_roadmap_done()`：按 `task_id` 精确匹配
  `{AGATE_WORKSPACE}/roadmap/roadmap.md`「关联任务」列，任一关联 RM 条目状态非 `done` → **exit 1 阻断**。
- 升级动作：P8 前确认关联 roadmap 条目已回写 `done`（任务无 roadmap 关联则不触发）；无迁移动作。

**③ 其余（无升级动作）**：RM-AG0044 环境敏感测试治理（测试侧，CI pytest 加 `--reruns 1` 兜底）、
RM-AG0045 声明写时自检（dispatch-prompt 返回前自检 + frontmatter 错误消息增强，非 gate 拦截变化）。

**通用升级动作**：`git pull` + 重跑 `python3 ~/.agate/scripts/install-hook.py`。

### v0.61.0 — 质量门禁收尾（TAG0022：RM-AG0037 ruff 合并强制 / RM-AG0038 权威源切换 / RM-AG0039 judge 强制化）

> **本版本含破坏性变更**（RM-AG0038 权威源切换 / RM-AG0039 judge 强制化，详细条目见下方
> ②③；RM-AG0037 为门禁配置步骤，无脚本行为变化）。升级前先逐条对照，判断你的项目是否触及；
> 未触及项零动作（"不动则无感"原则不变）。

**① CI ruff job 可被 PR required check 引用（RM-AG0037，维护者配置步骤）**

- **背景**：ruff 此前只是 CI 普通 job，对 PR 合并非硬性——TAG0019/20 曾分别带 23/12 处 ruff
  违规合并进 main（合并后实测共 35 处，靠事后 PR #183 补修）。v0.61.0 起 CI ruff job 的
  `pip install ruff` 改为锁版本 `ruff==0.16.4`（与本地开发环境 `~/.venvs/agate-dev/bin/ruff`
  对齐，BDD-2 对齐语义实体化），job name 保持稳定 `ruff`（可被 GitHub 分支保护按 check 名引用）。
- **配置步骤（维护者/仓库管理员在 GitHub 仓库设置执行——required check 勾选是配置，非实现侧动作）**：
  1. GitHub 仓库 → **Settings → Branches → 分支保护规则**（Branch protection rules）→ 选择受保护分支（如 `main`）；
  2. 在 "Require status checks to pass before merging" 中**勾选 ruff** check（对应 CI `ruff:` job）；
  3. 保存后，PR 合并前必须通过该 ruff check——`ruff check agate/`（`ruff==0.16.4`，项目根
     `pyproject.toml` 规则集）exit 0（零违规）方可合并。
- **升级动作**：无（纯 CI 配置 + 文档；已部署项目无迁移动作）。项目合并链路在 required check 勾选
  生效后由 CI 自动强制。

**② RM-AG0038 权威源切换（check-gate 规则读取闭环）**

- **影响面**：`check-gate.py`（P1/P2/P6/P7/P6.5 分支的协议规则类 md/grep 解析点清零）+ `agate_common.py`
  （新增共享读取器：count_markers / extract_bdd_titles / parse_ui_design_section / count_p6_pass_fail /
  count_p7_markers / count_design_gap / count_code_map_lines / parse_fail_list_block / count_kf_entries /
  extract_embedded_yaml_blocks 等）+ `agate-md-field-get.py`（新 op：status / agent / project_phase /
  code_map_new_files_count / code_map_reviewed_count / created）+ `check-structure-consistency.py`
  （S-3 双向收紧：S-3a YAML→卡片、S-3b 卡片→YAML 的 gate 命令一致性）+ `agate/rules/phases.yaml`
  （各阶段 gates[].check 增补实际命令串）。`.state.yaml` 读取与 git/CHANGELOG 输出解析（E/F 组）不在迁移面。
- **行为变化**：协议可判定规则声明**只从 `rules/*.yaml` 读取**，协议 md / phase-cards 中新增可判定规则
  （如 gate 命令行）不再被脚本消费——S-3 双向检查拦截 md 侧新增规则未入 YAML（ERROR）。任务产出文件
  （P1/P2/P6/P7 格式判定）读取走共享读取器，**判定口径与旧版逐字节等价**（well-formed 输入；畸形/带引号
  frontmatter 边界按 fail-closed/更正确方向处理，不产生假 PASS）。
- **升级动作**：`git pull` + 重跑 `install-hook.py` 即可；**无存量任务迁移动作**——旧格式任务产出
  （无新字段）靠共享读取器正文回退，语义不变（「不动则无感」原则保持）。
- **对账兜底行为**：迁移保留双轨（frontmatter 优先 + 正文回退），旧正文格式任务可照常跑 gate；
  本版本为判定口径等价迁移，无 v0.60.0 M1 型对账叠加。

**③ RM-AG0039 judge 强制化（机制后新任务 P1 机械校验）**

- **判据**：`agate/rules/dispatch.yaml` 新增 `judge_required_since: "2026-08-22"`（机制发布日，ISO）；
  `check-gate.py` gate_p1 读 `.state.yaml` judge 块 + P1 frontmatter `created`（`agate-md-field-get` created op，
  ISO 字典序比较）+ rules 截止日期。
- **判定语义**：机制后新任务（`created` ≥ `2026-08-22`）缺 judge 块或 `judge.enabled` 非 true →
  **P1 gate exit 1 阻断**（fail-closed，stderr 提示「机制后新任务须在 .state.yaml 写 judge.enabled: true」）；
  含 `judge.enabled: true` → 原语义放行；`judge.enabled` falsy 与缺失同走 created 判据（falsy + created ≥
  截止 → exit 1；falsy + pre-cutoff → 跳过）；judge 非 dict（如 `judge: true`）按缺失处理；历史任务
  （created < 截止 / created 缺失或非 ISO）无 judge 块 → **跳过不被拦**（fail-open，兼容存量）。
- **升级动作**：进行中任务（created < 2026-08-22）零动作；**新任务 P1 初始化必须写 `judge.enabled: true`**
  （P1 卡产出规格已加 checklist，state-machine L442-443 模板语义已同步）；机制后存量任务若 P1 缺 judge 块
  且 created ≥ 截止，需补写 judge 块再推进。
- **不动面**：P6.5 消费链（pre-commit-gate 2i.1 / ci-gate-backstop / gate_p65 早退语义）逐字节不变。

**通用升级动作**：`git pull` + 重跑 `python3 ~/.agate/scripts/install-hook.py`（Linux/macOS
符号链接模式自动跟随；Windows 复制模式必须重跑——②③ 补齐后若含 hook/脚本行为变更，以补齐条目为准）。

### v0.60.0 — 协议结构化层（TAG0021/RM-AG0022，M0-M2：破坏性变更）

> **本版本含破坏性变更**（M2 切权威源 + 一致性 gate 提升阻断）。升级前先逐条对照，
> 判断你的项目是否触及；未触及项零动作（"不动则无感"原则不变）。

**① 三脚本从"grep 解析任务 md"切换为"读 YAML 权威源为主 + 对账兜底"（影响：所有进行中任务 + 运行 gate 的 CI/批处理）**

| 脚本 | 升级前（v0.59.x） | 升级后（v0.60.0） |
|------|-------------------|-------------------|
| `agate-read-gate-commands.py` | 内联正则解析 P2-design.md 的 `gate_commands:` 块 | 块解析迁至 `agate_common.parse_gate_commands_block`（公共库单点）；gate_commands 合法 key 判定读 `rules/dispatch.yaml`（`gate_commands_syntax`）+ `rules/phases.yaml`（阶段集） |
| `check-pruning.py` | risk_level/phases 经 agate-md-field-get 双读 | 同前（frontmatter 结构化优先本就成立）；协议规则读 rules/*.yaml，正文 grep 降级为对账兜底 |
| `check-gate.py`（P2 分支） | 内联四字段正则 + 内联 gate_commands 块正则 | 四字段计数/块解析迁至 `agate_common` 共享助手（`count_p2_declared_fields`/`parse_gate_commands_block`）；gate 判定读 rules/*.yaml |

- **迁移后判定语义不变**：退出码 0/1/2 语义、P2 四字段门槛、P3 命令输出 JSON 结构均与
  v0.59.x 一致；差异只在解析实现位置（消费脚本 → 公共库）与协议规则来源（md 内嵌 → rules/*.yaml）。
- **对账兜底**：M1 双跑对账（`RECONCILE WARNING`/`RECONCILE SUMMARY`，stderr，`AGATE_RECONCILE`
  可关）保留——旧格式 md 正文字段（frontmatter 之外）仍被读取用于对账比对，旧任务继续可跑。
- 升级动作：**进行中任务**的 P2-design.md / P1-requirements.md 若用旧正文格式声明四字段 /
  risk_level / phases / gate_commands，建议迁移到 frontmatter（机器字段）；不迁移也可跑
  （对账兜底不阻断），但会持续输出 RECONCILE 差异告警。

**② 一致性 gate 提升阻断（影响：commit 流程 + CI）**

- `check-structure-consistency.py`（S-1~S-6 双向一致性，ERROR 即 exit 1）从"仅 P5 gate + 手动"
  提升为 **pre-commit 独立 step + CI consistency job 追加步骤**（P2-design §3.3 触发点时间线 M2 起）。
- **漂移即阻断**：若 `rules/{phases,dispatch,roles}.yaml` 与协议 md（WORKFLOW 阶段总览表 /
  phase-cards / scripts 登记）出现不一致（如改 WORKFLOW 表忘改 phases.yaml），pre-commit 与 CI
  均会 exit 1 阻断。
- 升级动作：无（协议自带 rules/*.yaml 与 md 已一致；若你的项目对 `AGATE_ROOT` 做了自定义覆盖，
  确保覆盖的协议根含 `rules/` 目录，否则 pre-commit 结构检查 FATAL 阻断——见 ① 注释）。

**③ 新增协议规则数据层 `rules/*.yaml` + schema（纯增量）**

- 新增 `agate/rules/{phases,dispatch,roles}.yaml` + `agate/rules/schema/*.json` +
  `check-yaml-schema.py` / `check-structure-consistency.py`——全部纯新增文件，不改变既有
  协议文件语义；既有 `agate/rules/*.md`（review-mapping.md / state-transitions.md）保留不动
  （S-2 对账面仅 WORKFLOW 总览表）。
- 升级动作：无。

**通用升级动作**：`git pull` + 重跑 `python3 ~/.agate/scripts/install-hook.py`（Linux/macOS
符号链接模式自动跟随，不放心可重跑确认；Windows 复制模式必须重跑——新 pre-commit 含结构一致性
step，复制模式不重跑则旧 hook 不生效）。

### v0.59.0 — 独立 Judge 机制（无破坏性变更）

**本版本无破坏性变更，无需迁移动作。**

- 新增 P6.5 独立 Judge 复核（P6 验收后、P7 之前，所有任务强制）：新角色 `assets/review-roles/judge.md`
  以 fresh context 逐条重验所有 BDD（含已 PASS 项），只信 `P6-evidence/` 证据与 git log。
- 新增检查脚本 `check-judge-verdict.py` + `check-events.py`；`check-gate.py` 增加 `P6.5` 分支——
  **只对启用了 judge 机制的任务生效**（`.state.yaml` 含 `judge.enabled: true`）；历史任务/存量任务
  无该字段 → P6.5 全链自动跳过（含 gate、pre-commit 注入、CI backstop 三处守卫一致）。
- 新增 append-only 事件账本 `{AGATE_WORKSPACE}/tasks/{Txxx}/gate-events.jsonl`（`append_event`
  单点写入，随任务目录落库）——仅新增文件，不改变既有 `.state.yaml` / 产出文件语义。

### v0.58.0 — TAG0019 风险分路由（无破坏性变更）

**本版本无破坏性变更，无需迁移动作。**

- 新增 `ceremony:` 声明字段（P1 frontmatter 可选，thin / standard / full）：缺省 standard（fail-closed——不声明或声明要素不满足一律按 standard 处理，不做薄化）；声明 thin 须四要素 checklist（coupling_checklist 流式 + 跳过风险 + P5/P6 保留）；`ceremony: full` 任务 phases 必须含 P7（P7 不可裁）。
- 新增 `check-routing.py` gate 挂载（pre-commit 2.7.1）：ceremony 路由校验——声明与算分 tier 一致性（单向 fail-closed）+ thin 四要素 checklist，不声明回退 standard。
- 新增 `agate-risk-score.py` 新工具：客观信号算分（文件类型 / 敏感路径 / 改动规模 / 影响面），输出 risk_score / tier（thin/standard/full）+ 逐信号证据行；提供可 import 的 `score_task(task_dir)` 与 CLI 薄壳。
- 已有项目升级：`git pull` + 重跑 `python3 ~/.agate/scripts/install-hook.py`（Linux/macOS 符号链接模式自动跟随，不放心可重跑确认；Windows 复制模式必须重跑）。

### v0.57.0 — DSH 平台支持（无破坏性变更）

> 实现注记：本段为版本升级记录（平台支持变更史：该版本新增对 DSH/deepseek-harness 平台的原生
> 支持，RM-AG0030）——记录已发生事实，平台名是记录对象本身，属历史叙事元信息（升级说明元信息
> 判定；UPGRADING.md 全文均为面向存量项目的版本升级说明，见文件头）；不删改历史事实。

**本版本无破坏性变更，无需迁移动作。**

- agate 新增对 DSH（deepseek-harness）平台的原生支持（RM-AG0030）：`assets/templates/dsh/`
  三文件（agent.cordis.yml / preset.yml / SKILL.md）+ `SETUP.md`「步骤 2-DSH」+ `platform-notes.md`
  DSH 条目 + `tests/unit/test_dsh_preset.py` 回归测试——全部为新增文件/新增章节，未改动任何既有
  协议机制运行时行为。
- **DSH 平台接入（新接入用户）见 `SETUP.md`「步骤 2-DSH」**：符号链接注册 orchestrator
  agent-preset 与 agate-protocol skill 后，在 DSH 会话选择器选「agate 编排者」即可按 P0-P8
  全流程使用。
- 已有项目升级：`git pull` + 重跑 `python3 ~/.agate/scripts/install-hook.py`（Linux/macOS 符号
  链接模式自动跟随，不放心可重跑确认；Windows 复制模式必须重跑）。

### v0.52.0 — 协议机制增强批（无破坏性变更）

**本版本无破坏性变更，无需迁移动作。**

- 新增 `{key}_timeout_seconds` **可选**声明性字段（`gate_commands` 块内，如 `P5_timeout_seconds`）——缺字段时行为等同现状（`check-gate.py` 未新增校验，无运行时消费方），既有任务不受影响。
- `dispatch-protocol.md` verification_env 节新增「失败处理协议」+「环境准备职责边界」子节（权威定义，P5/P6 卡片与 verifier.md 引用不重复展开）；「派发编排机制」并行规则新增第 4 条"资源密集型默认串行"；「派发 prompt 模板」新增"命令超时兜底"运行时纪律段落（与 `dispatch-prompt.md` 同步）——均为新增文档规则/运行时纪律，不改变任何既有 gate 脚本 exit code 语义。
- P0/P1/P2 三张阶段卡新增"同类扫描/影响面梳理"强制节 + P0-brief 时效性自检项（`[P0_STALE:]` 标记）——新增的是人工评审流程要求（requirements-review 打回判据），不对应脚本硬拦截，老任务不受影响。
- 已有项目升级：`git pull` + 重跑 `python3 ~/.agate/scripts/install-hook.py`（Linux/macOS 符号链接模式自动跟随，不放心可重跑确认；Windows 复制模式必须重跑）。

### v0.51.0 — agate UI/UX 验收质量机制（影响：frontend/UI 任务 + P6 截图证据路径）

> 版本号已由 P8 确认（v0.51.0）。TAG0006 为 agate 补充 UI/UX 验收质量机制：P1 vision 能力三态硬声明、P2 UI 设计节检查、P6 双证据三态分档 + 射线形态适配、avg-hash 雷同判定升级。**本版本破坏性变更 / 行为变化逐条列出**（供升级前三问"我的项目是否触及"）。

**① `avg-hash` 雷同截图判定从 WARNING 升级为「降级待复核」（影响：所有任务的 P6 截图证据路径）**：

| 升级前 | 升级后 |
|--------|--------|
| P6 验收中两条不同操作类 BDD 截图视觉高度相似（avg-hash 相同）→ 仅非阻断 WARNING（exit 2） | avg-hash 重复 → 判定为「降级待复核」——P6-acceptance.md 含人工复核记录（`雷同截图复核` / `manual-review: <file>` 引用且文件存在）→ 放行；无记录 → exit 1 阻断 |

- **md5 逐字节重复硬阻断语义不变**（原本就是 exit 1）。
- **行为差异类 BDD 视觉相同的场景**（如两个查询命中同一空状态）：优先改用非截图证据（断言日志/response.json），或用带时间戳/高亮差异的截图，确保逐字节不同；若必须用截图且视觉相近 → 走人工复核记录放行。
- **帧序列 `frames/` 与时序截图 `-tN` 系列**：同 BDD 组（bdd-id 前缀）内的相邻帧/相邻时刻**豁免**雷同判定（动画/时序正常特性），跨 BDD 组雷同仍按上表处理。
- 升级动作：既有任务如有 P6 截图证据即将面对该判定——按需补复核记录或改用非截图证据。

**② 新检查为"零动作则无感"门槛（不触发既有任务）**：P1 vision 三态、P1 渲染形态/维度声明、P2 UI 设计节检查——只在任务**新声明 `domains: frontend` / `ui_affected: true` / 形态字段**时才触发；既有任务（无这些声明）走默认（布局型 + available 语义），不新增硬校验、不红基线。**若未来某 frontend 任务 P1 漏声明 vision 条目 → 下次过 P1 gate 会 exit 1（这正是机制目标：强制声明）**。

**③ 渲染形态适配为可选（向后兼容）**：`ui_render_shape` / `ui_ux_dimensions` 为 P1 frontmatter **可选字段**（presence 语义），缺失 = 布局型默认。开启了渲染组件/时序特效形态的任务，P6 证据形式须按形态匹配（帧序列/渲染输出对比/时序截图），纯文本证据拦截。

---

### v0.47.0 — 测试框架 bats → pytest 迁移（影响：跑 agate 测试的开发者 / CI 维护者）

> 实现注记：本段为版本升级记录（测试框架/CI matrix 变更史）——workflow、CI 平台 job 名
> （ubuntu/windows-latest 等）是记录对象本身，属历史叙事元信息（升级说明元信息判定），非协议
> 语义定义；不删改历史事实。

> 版本号已由 P8 确认（v0.47.0）。agate 测试套件从 Bats 全面迁移到 pytest（TAG0011）：`agate/tests/` 下 60 个 `.bats` 文件 / 749 @test 迁移为 `test_*.py` pytest 用例，`agate/tests/helpers/` 三文件（load.bash / fixtures.bash / git-helper.bash）退役，由 `agate/tests/conftest.py` fixture 体系承接。

**① 测试命令变化（跑 agate 测试的开发者必须改命令）**：

| 迁移前（bats） | 迁移后（pytest） |
|----------------|------------------|
| `bats agate/tests/sanity.bats agate/tests/unit/ agate/tests/regression/ agate/tests/integration/` | `python3 -m pytest agate/tests/` |
| `bats agate/tests/unit/check-pruning.bats` | `python3 -m pytest agate/tests/unit/test_check_pruning.py` |
| `bats -c` 收集计数 | `python3 -m pytest --collect-only -q`（`count-tests.sh` 已改写为 pytest 收集计数） |

- 依赖从「Bats + shellcheck + python3-yaml」改为「**pytest + pyyaml**」；shellcheck 仍用于 3 个 hook 薄壳静态检查（CI `shellcheck` job 保留）
- **Windows 冒烟机制变化**：`check-windows-smoke.sh` 退役，Windows CI 冒烟由 `@pytest.mark.windows_smoke` marker 承接（`python3 -m pytest agate/tests/ -m windows_smoke`）——平台敏感用例的打标清单即代表集，语义与退役脚本的「每文件第 1 个用例 + 平台关键词用例」一致
- **目录变化**：`agate/tests/helpers/` 三文件退役；`agate/tests/` 下 60 个 `.bats` 已全部删除（0 残留），不再有 `.bats`，测试用例均为 `test_*.py` pytest 用例（`conftest.py` fixture、`agate/tests/scripts/count-tests.sh` 等支持文件保留）

**② CI matrix（项目维护者）**：`.github/workflows/protocol-tests.yml` 的 `bats` job 改为 `pytest` job（ubuntu/windows 双 matrix 保留：Linux 全量 + Windows `-m windows_smoke` 冒烟）。若你 fork/自建 CI 参考了 agate 的 workflow，注意此点——分支保护 required checks 需更新为实际 job 名（`pytest` / `pytest (ubuntu-latest)` / `pytest (windows-latest)` 等，含平台后缀）。

**③ ruff 覆盖范围（项目维护者）**：`ruff check agate/scripts/` 扩展为 `ruff check agate/`（含 tests，BDD-3）——测试代码也纳入 ruff 静态检查。

### v0.46.0 — 产品逻辑 Python 化（影响：所有已部署项目 + 直接调用脚本的用户）

> 版本号已由 P8 确认（v0.46.0）。这是 agate 自建以来最大的一次脚本层破坏性变更：`agate/scripts/` 下全部 30 个 `.sh` 脚本的 bash 逻辑迁移为 Python（`.py`），仅 3 个 git hook 入口保留 `.sh` 薄壳。

**① 脚本改名/删档清单（直接调用脚本的用户必须改命令）**：

| 迁移前（.sh） | 迁移后（.py） | 说明 |
|---------------|--------------|------|
| `check-changelog.sh` | `check-changelog.py` | 同名换后缀 |
| `check-frontmatter.sh` | `check-frontmatter.py` | 同名换后缀 |
| `check-state-yaml.sh` | `check-state-yaml.py` | 同名换后缀 |
| `check-p6-format.sh` | `check-p6-format.py` | 同名换后缀 |
| `check-scope-resolved.sh` | `check-scope-resolved.py` | 同名换后缀 |
| `agate-archive-stale-outputs.sh` | `agate-archive-stale-outputs.py` | 同名换后缀 |
| `agate-extract-context.sh` | `agate-extract-context.py` | 同名换后缀 |
| `agate-next-card.sh` | `agate-next-card.py` | 同名换后缀 |
| `agate-render-dispatch-prompt.sh` | `agate-render-dispatch-prompt.py` | 同名换后缀 |
| `agate-summary.sh` | `agate-summary.py` | 同名换后缀 |
| `agate-changes.sh` | `agate-changes.py` | 同名换后缀 |
| `agate-migrate-workspace.sh` | `agate-migrate-workspace.py` | 同名换后缀 |
| `check-platform-assumptions.sh` | `check-platform-assumptions.py` | 同名换后缀 |
| `check-state-transition.sh` | `check-state-transition.py` | 同名换后缀 |
| `check-retrospective.sh` | `check-retrospective.py` | 同名换后缀 |
| `check-pruning.sh` | `check-pruning.py` | 同名换后缀 |
| `check-debt.sh` | `check-debt.py` | 同名换后缀 |
| `check-tdd-red.sh` | `check-tdd-red.py` | 同名换后缀 |
| `check-gate.sh` | `check-gate.py` | 同名换后缀 |
| `check-p6-evidence.sh` | `check-p6-evidence.py` | 同名换后缀 |
| `check-p6-provenance.sh` | `check-p6-provenance.py` | 同名换后缀 |
| `agate-capture-env-baseline.sh` | `agate-capture-env-baseline.py` | 同名换后缀 |
| `agate-retreat-to.sh` | `agate-retreat-to.py` | 同名换后缀 |
| `agate-inject-card.sh` | `agate-inject-card.py` | 同名换后缀 |
| `install-hook.sh` | `install-hook.py` | 同名换后缀 |
| `pre-commit-gate.sh` | **保留 `.sh` 薄壳** + 新增 `pre-commit-gate.py` | hook 入口薄壳化：只做定位 AGATE_ROOT + python 探测 + exec py 主程序 |
| `commit-msg-self-gate.sh` | **保留 `.sh` 薄壳** + 新增 `commit-msg-self-gate.py` | 同上 |
| `pre-push-gate.sh` | **保留 `.sh` 薄壳** + 新增 `pre-push-gate.py` | 同上 |
| `gate-result.sh` | **删档** → 并入 `agate_common.py` | 函数库合并为公共模块 |
| `agate-workspace-resolve.sh` | **删档** → 并入 `agate_common.py` | 工作区解析合并为公共模块 |

- **调用命令变化**：`bash ~/.agate/scripts/xxx.sh` → `python3 ~/.agate/scripts/xxx.py`（hook 薄壳仍由 git 经 sh 执行，无需手动调）
- **新增 `agate_common.py`**：承载原 gate-result.sh + agate-workspace-resolve.sh 的函数库（`write_gate_result` / `read_state_phase` / `resolve_workspace` / `probe_python` / `run_git` / `MAX_RETRY_MAP` 等），执行模式输出 `AGATE_WORKSPACE=` / `AGATE_TASKS_DIR=` 两行（workspace-resolve 契约不变）
- 3 个 hook 薄壳是**仅存的 `.sh`**；`agate/tests/scripts/count-tests.sh` 已改写为 pytest 收集计数、`check-windows-smoke.sh` 已退役（TAG0011，Windows 冒烟由 pytest marker 承接）

**② install-hook 迁移命令**：

```bash
# 旧：bash ~/.agate/scripts/install-hook.sh
python3 ~/.agate/scripts/install-hook.py
```

- **符号链接模式（Linux/macOS 标准）**：hook 为 `ln -sf` 软链 → 升级 agate 后**自动跟随新代码，无需重装**。不放心可重跑一次上面的命令确认。
- **复制模式（Windows 无符号链接权限）**：hook 是复制品，不自动跟随 → **必须重跑** `python3 ~/.agate/scripts/install-hook.py`（会以复制模式重装 + 写 `.agate-root` 标记）。
- 手动复制的 hook（早期版本 `cp` 方式）：同样重跑上面的命令。

**③ shellcheck → ruff（开发者）**：

- `shellcheck` 扫描面收敛到 3 个 hook 薄壳（`shellcheck -S warning agate/scripts/*.sh` 只覆盖它们）
- Python 脚本改用 **ruff** 静态检查：`ruff check agate/scripts/`（规则集在仓库根 `pyproject.toml`，TAG0010 交付）——CI `ruff` job 独立运行
- `bash agate/tests/scripts/count-tests.sh` 仍可用——已改写为 pytest 收集计数（TAG0011）

**④ python3 + pyyaml 强制依赖（影响：所有已部署项目）**：

- 全部 gate 逻辑现为 Python，**pyyaml 从「可选」变为「强制」**（agate_common.py 及所有状态读取工具 import yaml，缺失时 fail-closed exit 1）
- 安装：`pip install pyyaml`（Python 3.8+）
- **hook 薄壳 fail-closed 语义**：薄壳探测不到 python3/python 或对应 `.py` 缺失时，输出 `GATE ERROR` 并 **exit 1 阻断 commit**（不静默放行、无 sh 兜底逻辑）——Windows 无 python 环境的机器 commit 会被阻断，需先装 python3 + pyyaml
- Pillow 仍为可选（仅 check-p6-evidence.py 的像素方差/ahash）

**⑤ 无 bash 环境（纯 cmd/PowerShell）成为可行选项**：gate 脚本已全部 Python 化，`python3` 可直接运行（P0-P8 全程可执行）；唯一受限是 git hook 入口薄壳仍需 sh（Git for Windows）。详见 `platform-notes.md`「Windows 原生」。

### v0.50.0 — agate 版本管理机制（~/.agate 目录化 + .agate-version + hook 解析入口迁移，影响：所有已部署项目）

> 版本号已由 P8 确认（v0.50.0）。TAG0008 交付 agate 版本管理机制 v1：`~/.agate` 从**单一软链**升级为**版本管理根目录**（`repo/` + `vX.Y.Z/` 版本目录 + `latest`/`current` 纯指针），新增 `agate-install` / `agate-resolve` / `agate-pack-offline` / `install-offline` 4 个工具，hook 从"指向具体版本脚本"改为"经固定解析入口 resolve-entry 按项目 `.agate-version` 解析版本"。

**① `~/.agate` 布局变化（安装层，影响：管理 agate 本体的人）**：

| 迁移前（≤ v0.49.0） | 迁移后（v0.50.0+） |
|---------------------|---------------------|
| `~/.agate` = 软链 → 仓库的 `agate/` 子目录 | `~/.agate/` = 版本管理根目录：`repo/`（唯一主仓库）+ `vX.Y.Z/`（worktree 检出 tag）+ `latest`/`current` 纯指针 + `scripts/（版本管理工具）` |
| 升级 = `git pull` + hook 自动跟随 | 升级 = `python3 ~/.agate/scripts/agate-install.py`（装最新版，指针切到新版本目录） |
| 卸载 = `rm ~/.agate` + 删仓库 | 卸载 = `python3 ~/.agate/scripts/agate-install.py --uninstall vX.Y.Z`（含引用保护：仍有项目锁定该版本时拒绝卸载） |

> **本表为版本历史叙事，不再单独维护**：上表「根含 `scripts/`」一行的副本维护语义（决策 B1：随 `agate-install.py latest`
> 重跑刷新、`repo/` 被删不影响可用性）、「升级 = `agate-install.py`」一行的幂等 `agate-install latest` 更新口径，
> 均以本文件「版本管理生命周期」节为准。

- **（v0.73.0 已改写）旧软链布局支持已移除（BREAKING）**：本版本当时承诺的「`~/.agate` 仍是软链时 resolve 直接把软链目标解析为 AGATE_ROOT、无迁移动作即可继续用」**自 v0.73.0 起不再成立**——解析链只剩三层，软链基址且无 `current` 指针时解析 fail-closed 并给出迁移提示。影响面与迁移三步见本文件 §3 的 `### v0.73.0`。
- **`install.sh`（v0.73.0 已改写）**：不再保留软链场景；无参与 `--versions` 等价，一律进入版本管理布局，见 `### v0.73.0`。

**② `.agate-version` 项目级版本锁定（新机制，可选）**：

- 项目根放 `.agate-version`，内容 `agate: v0.43.0`（v1 只支持精确版本，asdf 模式 cwd 向上找）。
- 声明版本后该项目 commit 用**该版本**的 gate 逻辑判定；改声明即生效，**不用重装 hook**。
- 声明版本未安装 / 格式非法（含空文件）→ stderr 警告 + 回退 current（**绝不静默禁用 gate**）。
- 不声明 = 用全局 `current`（默认 → latest = 最新发布版），与旧行为等价。

**③ hook 解析入口迁移（机制内部，用户无需重装 hook）**：

- `install-hook.py` 现在安装**固定解析入口** `resolve-entry.py`（不随版本变）到 `.git/hooks/`，运行时读项目 `.agate-version` → exec 对应版本 gate py。
- **符号链接模式（Linux/macOS 标准）**：升级后 hook 自动跟随新解析入口，无需重装。
- **复制模式（Windows 无符号链接权限）**：hook 是复制品，不自动跟随 → **必须重跑** `python3 ~/.agate/scripts/install-hook.py`（复制模式 + `.agate-root` 标记保留）。
- AGATE_ROOT env 显式覆盖仍是最高优先级（既有契约未破坏）。
- **基址 env 覆盖（DEBT0042 起）**：版本根所在目录（默认 `~/.agate`）可经 **`AGATE_HOME`** 覆盖——只换"版本根在哪"，**不改层序**。完整优先级：`AGATE_ROOT`（直接指定协议根）> `AGATE_HOME`（版本根基址）> 项目声明 > `current` 链 > legacy 软链兜底。
  - **覆盖面（如实）**：`AGATE_HOME` 被 `agate_common`（解析链）与 `agate-install.py`（安装目标）读取，两者**同源**——否则"装到哪"与"解析到哪"会分叉。
  - **不影响**：`install-hook.py`（其参数是**协议根**而非版本根基址——优先级 `argv[1] > AGATE_ROOT > ~/.agate`，语义不同故不接该变量）；`agate-pack-offline.py` / `install-offline.py`（有 `--repo` / `--dest-root` 逃生舱）；`install.sh`（`--versions` 首装，硬编码 `$HOME/.agate`）。
  - **⚠ 语义差别**：`AGATE_HOME` 指向**版本根**（其下是 `vX.Y.Z/` 与指针）；`AGATE_ROOT` 指向**协议根**（其下直接是 `scripts/`、`assets/`）。版本管理布局下协议根是 `$AGATE_HOME/<版本目录>/agate`（或整仓形态的 `<版本目录>/`）。
  - **⚠ 风险**：设定 `AGATE_HOME` 后，hook 会**执行该基址下 `current` 指向版本的 gate**（解析链的一部分，非旁路）。只在确知后果时对长期环境设它。
  - **主要用途**：测试隔离（不必重定向 `HOME`，从而不影响 `~/.local` 下第三方包可见性）。

**④ 新工具（可选使用）**：

- `agate-install.py`：安装/卸载/环境探测（`--check` 输出 python3/pyyaml/git/bash 探测结果，exit code 可判 + 分平台修复指引）。
- `agate-resolve.py`：解析项目实际使用的版本（输出 AGATE_ROOT/AGATE_VERSION/AGATE_REASON）。
- `agate-pack-offline.py` + `install-offline.py`：外网打包 → 内网离线安装闭环（平台核对 + checksum 校验 + 版本目录 + hook 指向）。**信任边界（TAG0031 DEBT0003）**：checksum 校验只防损坏（传输/存储过程中的位翻转、截断等意外错误），**不防**恶意构造的整包替换——攻击者若能替换整个 bundle（同时重算并写入匹配的 manifest sha256），checksum 校验会照常通过。因此 bundle 提供者需可信（内网分发渠道本身要可控），checksum 通过不代表来源可信，只代表"文件内容与 manifest 一致"。

**⑤ agate-summary 语义变化（显示层，提示文案变更）**：`agate-summary.py` 不再显示仓库自身 tag，改为显示**当前项目解析到的版本 + 原因**（`.agate-version` 或全局 current）——排障时直接可见"项目用哪个版本、为什么"。

**迁移动作小结**：
- 存量软链用户：（v0.73.0 已改写）旧软链布局已不再支持，须按 `### v0.73.0` 的迁移三步迁到版本管理布局。
- 想用版本隔离：跑 `python3 ~/.agate/scripts/agate-install.py` 装最新版 → 项目加 `.agate-version` → 重跑 `install-hook.py`（Windows 复制模式必须重跑）。
- 已验证：31 条 BDD 全 PASS（含 BDD-30 存量软链不受破坏红线）。

### v0.49.0 — 派发编排机制（无破坏性变更）

> 实现注记：本段为版本升级记录（派发编排机制变更史）——`task-files.md` 为协议文件名（既有
> 文档引用），出现的 task 词是文件/机制引用而非平台工具指代，属历史叙事元信息（升级说明元信息
> 判定），非协议语义定义。

**本版本无破坏性变更，无需迁移动作。**

- 新增 `dispatch_plan:` **可选**机器字段（P2-design.md frontmatter 单行 flow YAML，mode/batches/parallel_limit）——缺字段 / 坏 YAML 时 P2 gate 跳过校验，既有任务行为与改造前完全一致（向后兼容）。
- `dispatch-protocol.md`「任务粒度指引」节升级为「派发编排机制」权威节（五维工作量评估 + 五模式编排 + 模式 4 流程 + 并行规则 + 全阶段适用表）；既有引用点（L118/L132/L211 + task-files.md）措辞同步更新，锚点位置不变，一致性 CHECK 3 零漂移。
- 已有项目升级：`git pull` + 重跑 `python3 ~/.agate/scripts/install-hook.py`（Linux/macOS 符号链接模式自动跟随，不放心可重跑确认；Windows 复制模式必须重跑）。

### v0.48.0 — 脚本一致性 gate（无破坏性变更）

**本版本无破坏性变更，无需迁移动作。**

- 新增 CHECK 10「协议文档脚本名引用漂移」一致性检查（增量，当前 0 漂移），self-gate 触发面补 README/AGENTS（内部行为），check-retrospective 追加登记提醒行（纯提醒）——用户可见协议语义不变。
- 已有项目升级：`git pull` + 重跑 `python3 ~/.agate/scripts/install-hook.py`（Linux/macOS 符号链接模式自动跟随，不放心可重跑确认；Windows 复制模式必须重跑）。

### v0.45.0 — backend 域 P2 评审触发 + 平台假设扫描器（影响：所有已部署项目）

**① backend 域任务 P2 现强制派发方案评审（plan-eng-review）**（RM-AG0010）：
- C8 映射表 backend 行新增 `plan-eng-review（P2 方案评审）`（保留 `review（P4 后）`）。**所有 backend 域任务（含 low/medium）P2 阶段现在必须派发一个 plan-eng-review 评审 subagent 产 P2-review.md**，否则 check-gate.py P2 会 exit 1 拦截。
- 这是「P2 gate 无条件要求 P2-review.md」契约矛盾的对齐——之前 backend low/medium 任务按 C8 不派评审被 gate 拦截、主 Agent 被迫自造评审（TPV0090），现在契约一致了。
- 同任务命中多个触发行且同一评审角色时去重只派一次（backend+high 均命中 plan-eng-review → 只派 1 个）。

**② 新增平台假设静态扫描器（测试基建，影响：测试套件维护者）**：
- 新增 `agate/scripts/check-platform-assumptions.py` 扫描 `agate/tests/` 全树 Unix 假设（硬编码 PATH / 裸 python3 / `[[ -L ]]` / /tmp / bc 等），CI `platform-scan` job 阻断。
- **测试平台无关原则是硬要求**：写新测试不得硬编码单平台假设（AGENTS.md「测试约定」）；被扫描器检出的假设会导致 CI 失败。

**③ bats job 增 windows-latest matrix（CI 维护者，TAG0011 后为 pytest job）**：bats job 改 matrix 后 job 名带平台后缀（如 `bats (windows-latest)`，TAG0011 起 pytest job 同名规则 `pytest (windows-latest)`），分支保护 required checks 需更新。

**④ P5 gate_commands 计数语义**：check-gate.py P5 WARNING 文案改「X 个主命令 + Y 个辅助命令」——不影响判定逻辑，仅文案区分主/辅。

### v0.44.0 — 脚本健壮性 + Windows 环境适配（影响：所有已部署项目）

> 实现注记：本段为版本升级记录（Windows 环境适配/CI matrix 变更史）——Windows、CI 平台 job 名
> （windows-latest 等）是记录对象本身，属历史叙事元信息（升级说明元信息判定），非协议语义定义；
> 不删改历史事实。

**① Windows 用户**：agate 现在支持 Git for Windows/MSYS2 下运行 gate 脚本（Windows 原生兼容）。
- 依赖：Git for Windows（自带 bash/coreutils），python3 + pyyaml，Git Bash 作为执行 shell。
- 见 `SETUP.md`「Windows 原生」章节（AGATE_ROOT 用 Unix 风格路径 `/c/...`、`PYTHONUTF8=1`、`core.autocrlf` 与 CRLF）。
- 若你的 hook 是复制模式安装（无符号链接权限），升级后**重跑 install-hook.py** 更新 hook。

**② 非 Windows 用户**：本版本为修复型，Linux 行为不变（676→714 bats 全绿回归，bats 时代基线）。无需迁移动作。

**③ CI matrix（项目维护者）**：`.github/workflows/protocol-tests.yml` 新增 `windows-latest` 平台矩阵（bats/shellcheck/consistency/gate-backstop；TAG0011 起 bats job 改 pytest job）。分支保护 required checks 需更新为实际 job 名（含平台后缀，如 `shellcheck (ubuntu-latest)`）——若你 fork/自建 CI 参考了 agate 的 workflow，注意此点。

**④ 路径含空格/特殊字符的项目**：`pre-commit-gate.sh` 内部数组化（S1 修复）——路径含空格/`[`/`]`/`*` 时 gate 不再静默绕过。行为更严格但更正确。

**⑤ 中文证据文件名（P6 任务）**：check-p6-evidence.py 证据引用正则加宽，中文文件名正确匹配。之前因中文证据名被误拦的项目现在可正常通过。

**⑥ 阶段卡片 phase 语义（文档，无强制）**：P1/P2/P3/P4/P6/P7/P8 卡片补注"commit 时 phase = 本 commit 产出阶段"。仅文档说明，gate 判定逻辑零改动，遵循既有习惯即可。

### v0.43.0 — 技术债登记闭环 + 工作区子目录 8→9（影响：进行中任务 + 已部署项目）

**① 工作区子目录集 8→9（新增 `debt/`，可选启用）**：
- 工作区目录集从 8 个扩为 9 个（roadmap/tasks/agents/archived/reviews/decisions/plans/logs/**debt**），`debt/` 为技术债登记目录。
- 存量项目**无需迁移动作**：技术债登记是新增可选机制，不建 `debt/` 时行为不变（校验器/回退比对/P8 留痕在无 tech-debt.md 时 no-op）。要启用技术债登记，运行 `mkdir -p {AGATE_WORKSPACE}/debt`。
- 归类修正：tech-debt 不再归入 `agents/`（该目录只放 agent 输入知识 project.md/memory）；`{AGATE_WORKSPACE}/agents/` 若已有 tech-debt.md，可手动移到 `{AGATE_WORKSPACE}/debt/tech-debt.md`。

**② tech-debt.md 路径**：技术债登记文件位于 `{AGATE_WORKSPACE}/debt/tech-debt.md`（模板 `assets/templates/tech-debt-template.md`），不再指向 agents/。

**③ P8-release.md 新增 `debt_check` 必填字段**：发布准备阶段确认债务清单并留痕（`none` = 本次无关注项 / `reviewed` = 已核对）。check-gate.py P8 分支对缺失该字段的 P8-release.md 硬拦截（exit 1）；字段存在则内容任意放行（不阻断发布）。

**④ 回退落地后必须建 DEBT 条目**：任何正式回退（`retreat:` 提交）完成后必须建立 `source: retreat` 的 DEBT 条目（`evidence` 引用 retreat 提交哈希）。`check-debt.py --retreat-coverage` 会把未登记的 retreat 提交比对出来并报 WARNING（只读提醒，不挂 gate）。

### v0.41.0 — 工作区架构（docs/tasks → agate-workspace/）（影响：所有已部署项目 + 进行中任务）

**背景**：agate 的全部编排状态（任务/看板/归档/评审/决策/计划/日志/roadmap/agent 知识）从项目 `docs/tasks/`、`docs/agents/`、`docs/archived/` 迁移到**工作区**（默认项目根 `agate-workspace/`，可用 `.agate.env` 配置位置）。orchestrator 从工作区读取 project.md 与 active-tasks，不再读 `docs/` 下旧路径。

**① 迁移工具（推荐）**：在项目根运行

```bash
python3 {agate_root}/scripts/agate-migrate-workspace.py
```

**迁移前先处理暂存区**：迁移工具会自动 commit 目录 rename（保留 git 历史），commit 用 pathspec 限定只提交迁移目录，不会带上迁移前已暂存的无关改动——但为避免状态混乱，建议先 `git commit` 或 `git unstage`（`git reset`）掉无关的已暂存改动，让暂存区只含迁移内容。

工具自动完成：
- `docs/tasks/`（含 active-tasks.md + 全部任务目录 + 被 gitignore 的 `.state.yaml`）→ 工作区 `tasks/`（git mv 目录级，保留 git 历史）
- `docs/archived/` → 工作区 `archived/`
- 空源 no-op（项目从无 docs/tasks 时正常退出）
- 幂等：重复运行无新增动作

迁移后验证：`ls {AGATE_WORKSPACE}/tasks/` 应包含 active-tasks.md 与任务目录；`python3 {agate_root}/scripts/agate-summary.py` 正常。

**② 手工迁移（不用工具时）**：`git mv docs/tasks {AGATE_WORKSPACE}/tasks`、`git mv docs/archived {AGATE_WORKSPACE}/archived`；`.state.yaml` 若被 gitignore 需 `git add -f` 后随目录移动。

**③ 项目侧文件位置变化**：
- `docs/agents/project.md` → `{AGATE_WORKSPACE}/agents/project.md`（模板 `assets/templates/project.md`）
- `docs/tasks/active-tasks.md` → `{AGATE_WORKSPACE}/tasks/active-tasks.md`（非本仓：使用者项目旧路径）
- 项目 README 等产品文档**留在**项目 `docs/` 不动（内容边界判据：编排状态进工作区，产品文档留项目 docs/，见 WORKFLOW.md「内容边界判据」）

**④ 未迁移时的行为**：orchestrator 启动检测到旧布局（`docs/tasks/active-tasks.md` 存在而工作区 tasks 无 active-tasks，非本仓：使用者项目旧路径）→ 输出迁移指引并停止自动推进，不静默使用旧路径。

**⑤ 外部工作区**：`.agate.env` 指向项目外路径时，git mv 无法跨仓库（fallback 普通 `mv` + WARNING「git 历史无法在新路径追溯」）。

### v0.40.0 — 任务编号硬切 + orchestrator 符号链接接入（影响：进行中任务 + 已部署项目）

**① 任务编号硬切**：
- `task_id` 从 `T\d+` 硬切为 `T[A-Z]{2}\d+`（如 `TAG0001`），**不兼容旧格式**
- 影响：进行中任务的 `.state.yaml` 必须改编号；已完成任务不受影响
- 迁移见上文 2.2

**② orchestrator 从拷贝改为符号链接接入**（对已部署项目影响最大）：
- 旧方式：把 `orchestrator-template.md` 拷贝到项目并手改字段
- 新方式：**删除旧拷贝文件 `docs/agents/orchestrator.md`（若存在）**，按 `SETUP.md` 重新建立符号链接（`.claude/agents/orchestrator.md` / `.opencode/agents/orchestrator.md` 直接指向 `~/.agate/orchestrator-template.md`）
- 原来内联在 orchestrator.md 里的项目特定约束，迁移到新建的 `docs/agents/project.md`（模板见 `assets/templates/project.md`）
- 影响：不迁移则 orchestrator 仍是旧拷贝，不跟随新版本

### v0.31.0 — P2 必填 candidate_count 字段（影响：P2 设计阶段）
- `P2-design.md` 必须显式声明 `candidate_count: N`（替代正则数标题）
- 影响：新任务的 P2 产出需含该字段；旧任务若重新走到 P2 需补

### v0.17.0 — 标记格式收紧（影响：产出文件标记写法）
- `[PROD_TOUCHED]`/`[NEED_CONFIRM]` 必须行首声明，句中引用会被拦截
- `无 [PROD_TOUCHED]` 等否定写法不再接受，须用 `[PROD_NOT_TOUCHED]`
- 影响：写 dispatch-context/产出文件时标记要行首

### v0.29.x 及更早
- 如需了解，查 `CHANGELOG.md` 对应版本

---

## 4. 升级后验证

```bash
# 1. 版本
python3 ~/.agate/scripts/agate-summary.py

# 2. 协议一致性（0 ERROR）
python3 ~/.agate/scripts/check-protocol-consistency.py

# 3. 进行中任务的 .state.yaml 能通过校验
cd <项目目录>
git add {AGATE_WORKSPACE}/tasks/{进行中任务}/.state.yaml
# 触发 pre-commit → 应无"task_id 格式错误"
git reset   # 取消暂存
```

---

## 5. 常见问题

**Q: 旧任务目录会导致升级后报错吗？**
A: 不会——只要不暂存它的 `.state.yaml`。consistency 不查 .state.yaml 格式，pre-commit 只在暂存时校验。旧任务目录会由迁移工具迁入工作区，未迁移时 orchestrator 会输出迁移指引。

**Q: 必须把旧任务编号都改成 TAG0001 吗？**
A: 只有"继续进行中的"必须改。已完成/归档的保留旧编号即可。

**Q: 复制模式（Windows）升级后 orchestrator 提示词是旧的？**
A: 是——复制模式不自动同步，需**重跑 `python3 ~/.agate/scripts/agate-setup.py`** 刷新。软链模式无此问题。**该情形会被自动检出**：`agate-summary.py` 对已接入平台的产物做检测（覆盖 `agate-setup.py` 支持的全部平台）。按严重度给两级信号——副本内容仍等于**某个已安装版本**（升级后旧版未卸载时的常态）→ 信息级「版本落后」；内容与**任何**已安装版本都不一致（副本被改坏 / 来自异物）→ 警告「已过期」。两者都附上述修复命令。
