# agate scripts 目录

agate 的所有自动化脚本。产品逻辑已全部 Python 化（TAG0010）：`check-*.py / agate-*.py` 是各检查脚本，`agate_common.py` 是公共函数库，`agate-summary.py / agate-changes.py` 是版本发现工具。仅 3 个 git hook 入口保留 `.sh` 薄壳（定位 AGATE_ROOT + python 探测 + exec 对应 `.py` 主程序 + 失败 fail-closed 阻断）。`agate/tests/scripts/` 下的 `count-tests.sh` 已改写为 pytest 收集计数（TAG0011）；`check-windows-smoke.sh` 已退役（TAG0011，Windows 冒烟由 `@pytest.mark.windows_smoke` 承接）。

> **版本管理机制（TAG0008 起）**：`~/.agate` 从单一软链升级为版本管理根目录。3 个 hook 薄壳自定位到**入口根**（`ENTRY_ROOT`）后，exec `resolve-entry.py`——固定解析入口，运行时读项目 `.agate-version`（或全局 current/latest/legacy 兜底）→ 解析出对应版本目录的 AGATE_ROOT → exec 该版本的 gate py。项目锁旧版、项目用新版互不干扰，切版本不用重装 hook。版本安装/卸载/环境探测用 `agate-install.py`，解析查询用 `agate-resolve.py`。新机一键进入版本管理布局用 `install.sh --versions`，更新用 `agate-install.py latest`（`latest` 是无参 install 的显式别名，幂等）。GitHub 直装得到的**元仓库整仓形态**版本目录（协议在 `agate/` 子目录）由 `_resolve_version_info` 的 `_protocol_root` 两形态探测（`vdir/scripts` 先、`vdir/agate/scripts` 后，顺序不可颠倒）适配。版本管理布局的根 `~/.agate/scripts/` 是随每次安装/升级刷新的**单源副本**（非软链）。安装 / 迁移 / 更新 / 回退的权威口径见 `agate/UPGRADING.md`「版本管理生命周期」节，本表只做框架 + 指针。

> **Windows 用户**：agate 的 gate 脚本已全部 Python 化，不再依赖 bash + GNU coreutils。仅 3 个 hook 薄壳需要 sh 执行（Git for Windows 自带）。脚本可直接 `python3 ~/.agate/scripts/xxx.py` 运行。详见 `agate/platform-notes.md`「Windows 原生」章节。

## 新增脚本登记面（权威清单）

> **什么时候看**：往 `agate/scripts/` 加任何脚本时。**先读本节，再动手**——
> ⚠️ **实测更正（2026-09-29）**：① 的机械判据 `uncovered_gate_scripts()` **只 glob `check-*.py`**
> （+ `pre-commit-gate.{sh,py}`）——**`agate-*.py` 不在门禁覆盖面内**。
> 本节初版写「加任何 `check-*.py` / `agate-*.py` 时」是**过度声称**（实测：新建一个 `agate-*.py`
> 不触发任何 CHECK9-coverage 告警）。`agate-*.py` 为工具/观测类，登记属**约定**（④⑤ 行）。
> 否则会踩 DEBT0046：既有测试反向覆盖会令新脚本红灯或告警，而"要同步哪些面"过去没有清单，
> 只能靠 P1/P2 同类扫描凭记忆回忆（TAG0036 M18 实测由绿转红）。

> **⚠️ 本节的选材原则（2026-09-29 DEBT0046 实测修正）**：下表把**机械门禁**与**团队约定**分开标注。
> DEBT0046 原文把两者混为一谈，点名了 7 处"登记面"，实测只有 **2 处**是真门禁；若照原文
> 逐条去"登记"，会对观测型脚本产生误配（把不该进锚点表的脚本硬塞进锚点表）。
> 实测方法：放一个**探针脚本**（形如 `check-<探针名>.py`，用完即删）实跑全量 pytest + consistency，看**实际**哪一处变红。
> ⚠️ 探针脚本名不要写进本节——`agate/scripts/README.md` 属 CHECK 10 扫描面，写一个不存在的
> 具体脚本名会被判 `CHECK10-scriptref` **ERROR**（实测踩过一次）。

| # | 面 | 类型 | 增删脚本时的动作 | 判据来源 |
|---|----|------|------------------|----------|
| ① | **CHECK 9 覆盖（`CHECK9-coverage`）**（**仅 `check-*.py`**） | **门禁**（WARNING，不阻断） | 二选一：承载 gate 判定逻辑 → 进 `SCRIPT_ALIGNMENT_ANCHORS` 锚点表；**纯观测/调度类** → 进 `GATE_SCRIPT_EXEMPT` 并写理由 | `check-protocol-consistency.py::uncovered_gate_scripts()`（**单一判据**） |
| ② | **SG.6**（`agate/tests/integration/test_protocol_alignment_review.py`） | **门禁**（pytest **会红**） | 与 ① **同一件事**：消费同一个 `uncovered_gate_scripts()`，不另设判据 | 同上（共用函数） |
| ③ | `CHECK 10 协议文档脚本名引用漂移` | **非登记面（方向相反）** | **新增脚本无需动它**——它只报"协议文档引用了**不存在**的脚本"。**改名 / 退役**脚本时才要看 | `check_script_name_refs()` |
| ④ | `agate/scripts/README.md` 脚本索引表（下文各表） | **约定**（有**特定**例外） | 建议补一行（用途 + 退出码语义）。⚠️ **不是完全无校验**：`agate/tests/unit/test_doc_sweep.py` 的 `test_bdd_49_4_*` 对**指定脚本**（TAG0037 的 `agate_package.py` / `agate-release.py`）**机械断言**索引行存在（删行即红）。除此之外的脚本（**实测**：24 个 `check-*.py` 中 7 个无索引行）确实无校验 | 特定脚本见 `test_doc_sweep.py`；其余人工评审 |
| ⑤ | `agate/tests/README.md` 映射表 | **约定**（有**特定**例外） | 建议补**「脚本 → 测试文件」映射行**。⚠️ **不要写用例数**——2026-10-02 起该列已**整体删除**（必然漂移：原 68 行实测 30 行漂移；且守护只覆盖 1/68，见 `docs/guides/doc-freshness-guide.md` §2.1/§3）。⚠️ 同样**不是完全无校验**：`test_mvwu_protocol_docs.py::test_bdd_69_tests_readme_row_maps_check_mvwu` 对 `test_check_mvwu.py` **机械断言**映射行存在，且**反向断言该行不含裸数字**（防写回去）。除此之外无校验 | 特定脚本见 `test_mvwu_protocol_docs.py`；其余人工评审 |
| ⑥ | 测试用例总数（`agate/tests/scripts/count-tests.sh`） | **自动** | **无需动作**——`pytest --collect-only` 自动纳入，且该脚本是**下界**语义（"目标：≥ 749"），只增不减故永不因新增脚本转红 | 自动收集 |
| ⑦ | `CHANGELOG.md` / `agate/CONTEXT.md` | **任务级约定** | 按任务需要写（CHANGELOG 由 `check-changelog.py` 校验 `[Unreleased]` 含 task_id，**不**校验"每个脚本一行"） | 任务流程 |

**结论（可执行版）**：新增一个 `check-*.py` 的**最小必要动作** = 决定它属于 ①的哪一类，并在 ①/② 共用的
`uncovered_gate_scripts()` 判据下转绿。其余各项按任务规模酌情补，**不补不会被门禁拦下**。

**自证命令**（改完先跑，别等 P4）：

```bash
python3 agate/scripts/check-protocol-consistency.py          # ① 关注 CHECK9-coverage 新增告警
python3 -m pytest agate/tests/integration/test_protocol_alignment_review.py -q   # ② SG.6 must pass
```

> **历史教训（DEBT0046 实测）**：SG.6 旧版断言 `name in consistency_text` 是**子串**判定，
> 在 `check-protocol-consistency.py` 里写一行**注释**提及脚本名即可让它变绿，而 ① 仍告警
> ⇒ 两处判据对同一事实给出相反结论。现两处共用 `uncovered_gate_scripts()`，该矛盾已结构性消除。
> 修改本节或该判据时，务必同步更新 `agate/tests/unit/test_t43_check_registration_surface.py`。

## 脚本清单

### Bash 薄壳（.sh — 仅 3 个 git hook 入口）

> 薄壳只承担「定位入口根（`ENTRY_ROOT`，软链/复制模式 `.agate-root` 恢复）+ python 探测 + exec `resolve-entry.py` + 失败阻断」四件事，gate 判定逻辑全部在对应 `.py` 主程序单份维护。

| 脚本 | 用途 |
|------|------|
| `pre-commit-gate.sh` | pre-commit hook 入口薄壳，自定位入口根后 exec `resolve-entry.py pre-commit` |
| `commit-msg-self-gate.sh` | commit-msg hook 入口薄壳，exec `resolve-entry.py commit-msg` |
| `pre-push-gate.sh` | pre-push hook 入口薄壳，exec `resolve-entry.py pre-push`（含 `AGATE_ALIGNMENT_REVIEW_THRESHOLD` 锚点关键字）|

### Gate 检查（pre-commit hook 触发，.py 主程序）

| 脚本 | 用途 | 退出码语义 |
|------|------|-----------|
| `pre-commit-gate.py` | hook 主程序：按顺序调度 9 项检查 + PROD_TOUCHED 检测 + dispatch-context hash 校验 + write_gate_result | 0=通过, 1=拦截, 2=WARNING |
| `commit-msg-self-gate.py` | commit-msg 主程序：self-gate 触发面检测；**并校验 `self-gate-review:` 的路径真实存在**（磁盘或 index，防「虚假留痕」——该缺陷曾连续两次发生）| 0=通过（含所有告警路径）, 1=用法错误 |
| `pre-push-gate.py` | pre-push 主程序：alignment 审查阈值判定 | 0=通过, 1=拦截 |
| `check-state-yaml.py` (P2.15) | `.state.yaml` 格式校验 | 0=通过, 1=格式错, 2=无文件 |
| `check-gate.py` (P1.1) | 各阶段脚本化 gate | 0=通过, 1=未通过, 2=需自判 |
| `check-changelog.py` (P1.6) | `[Unreleased]` 含 task_id | 0=通过, 1=未记录 |
| `check-changelog-quality.py` (RM-AG0117) | CHANGELOG 条目**质量**判据（**仅提示**）：`[Unreleased]` 命中「过程日志化」痕迹（≥3 处且 ≥2 类）即命中；最新**已发布**段命中只提示（历史快照不阻断）。挂载：pre-commit `2z2`（**循环外**，覆盖 hotfix 这类无 `.state.yaml` 的提交）+ CHECK 17。**两者均只 WARNING、不阻断**（2026-11-28 用户裁定：拦的是「呈现」不是「判定」，真缺陷拦截数 0；此前曾为阻断级，代价是 3 轮评审 + 12 个 BLOCKER，与收益不成比例）。判据单源，词表与阈值均在本脚本内 | 0=通过（含不适用）, 1=`[Unreleased]` 命中, 2=仅已发布段命中 或 `--warn-only`。⚠️ 脚本返回 1 **不等于**阻断：调用方（2z2 / CHECK 17）已降为 WARNING |
| `check-p6-evidence.py` (P1.7) | P6 证据目录非空 + md5 逐字节去重（阻断）+ 像素方差（WARNING）+ average hash 雷同降级待复核（有 `雷同截图复核`/manual-review 记录放行，无则阻断；帧序列/`-tN` 时序截图按同 BDD 组豁免）+ 渲染形态证据形式校验（帧序列/渲染输出对比/时序截图）+ GAP 降级链人工复核记录存在性 | 0=通过, 1=阻断, 2=WARNING |
| `check-p6-provenance.py` (P2.1/P2.10) | P6 客观行为审计（六道 + EXIT_CODE 一致性 + 协作规范）+ R1b vision YAML 审计的 GAP 放宽（vision=GAP → 改验人工复核记录，不要求 vision YAML）| 0=通过, 1=审计失败, 2=WARNING |
| `check-gate.py`（续） | gate_p1 新增 `_gate_p1_vision_capability`（frontend 任务必须声明 vision 三态条目）+ `_gate_p1_ui_shape`（形态/维度声明合法性）；gate_p2 新增 `_gate_p2_ui_design_section`（ui_affected:true → UI 设计节 + 形态声明 + 按形态 checklist + P1-P2 形态一致性规范化值比对）| |
| `check-gate.py`（再续） | gate_p2 新增 project_phase:bootstrap → P2-skeleton.md 存在性校验；gate_p4 新增 骨架/CODE-MAP 机制已采用时缺「新增文件核对表」WARNING；gate_p7 新增 CODE-MAP 两层 pairing 硬校验 | |
| `check-state-transition.py` (P2.3-P2.5) | 状态转移合法性 + 重试上限 | 0=通过, 1=非法转移 |
| `check-pruning.py` (P2.7-P2.9) | 裁剪条件 + override 校验；**非 legacy 任务**（TAG0050 批 F，RM-AG0087）：读 frontmatter `phases`/`pruned`，**恒检** `set(phases) ∪ set(pruned.phase) == 快照 phase_universe`（`[P1..P8]`，排除 P0/P6.5）且不相交，`pruned` 条目须含 `phase`/`reason`/`risk` | 0=通过, 1=不一致, 2=无 P1 |
| `check-routing.py` (2j.1/2.7.1) | ceremony 路由校验（TAG0019 D3，BDD-7/8/9/10）：声明 ceremony 与算分 tier 一致性（单向 fail-closed）+ thin 四要素 checklist（coupling_checklist 流式 / 跳过风险 / P5/P6 保留）+ 不声明回退 standard | 0=通过, 1=拦截（四要素缺一 / 声明薄于算分 / thin 且 git_ok:false），2=P1-requirements.md 缺失（任务目录破损，交人工）|
| `agate-risk-score.py` | 客观信号算分（TAG0019 D1，BDD-1..5）：四信号分级（文件类型 / 敏感路径 / 改动规模 / 影响面）+ risk_score + tier（thin/standard/full）+ 逐信号证据行；信号来自 `git diff --cached` 客观事实（`agate_common.run_git` 通道，不可伪造）；提供可 import 的 `score_task(task_dir) -> dict` + CLI 薄壳（`agate-risk-score.py TASK_DIR`，输出 risk_score/tier/四信号/domain-markers/git_ok 行）| 0=成功, 1=参数缺失（CLI）|
| `check-scope-resolved.py` (P2.11) | `[SCOPE+]` 标记追踪（形态取值自 `agate_markers`，不自带正则）；**非 legacy 任务**（TAG0050 批 E）：改读快照 `declaration_files` 聚合出的 `scope_plus`/`scope_resolved` 集合 | 0=通过, 1=未标记 |
| `check-retrospective.py` (P2.12) | 异常模式提醒（不阻塞）；另检测到 DEBT/roadmap 已登记本任务（机制缺口信号，TAG0015）→ 追加提醒；**非 legacy 任务**（TAG0050 批 E）：改读快照 `declaration_files` 聚合出的 `scope_plus` | 0=总是通过 |
| `check-judge-verdict.py` (P6.5) | P6.5 judge 判定机械核对；**非 legacy 任务**（TAG0050 批 D）：第 4–6 条改读结构化 `criteria`（`criteria_total`/`criteria_passed`/`verdict_evidence` 现算）| 0=通过, 1=不通过 |
| `agate_markers.py` | **正文标记形态单源库**（读取/判定侧）：取值自 `rules/markers.yaml`，提供 `pattern/find/is_declaration/render/describe`；被 `check-scope-resolved.py` / `check-retrospective.py` / `agate-mark.py` import | 0=成功, 1=用法错（`--list`/`--check FILE`/`<NAME> [params]`）|
| `agate_schema.py` | **JSON Schema 子集校验 + derive/render 单源库**（TAG0050 批 B，BDD-50）：提供 `validate`/`iter_errors`（type/enum/required/properties/additionalProperties/items/minItems/pattern）、`max_depth`、`derive`（count/sum/union/any）、`render` 与 `AGATE:RENDER` 块生成/提取；被 `check-yaml-schema.py` / `agate-frontmatter-check.py` / `agate-config.py` / `agate-md-field-set.py` / `check-gate.py` import（`agate/scripts/*.py` 中不存在第二个递归 schema 校验实现）| 库模块（`--derive EXPR JSON` / `<instance-json> <schema-json>` 供调试；0=校验通过, 1=有错误, 2=用法）|
| `agate-mark.py` | **正文标记生成器**（写入侧）：`--list` 列出全部标记 / `<NAME> [参数]` 生成合法写法 / `--check FILE` 校验文件内形态；带参缺参或未登记标记 → fail-closed | 0=成功, 1=用法/参数错误 |
| `agate-feedback.py` | 跨项目反馈提取（AG0021，opt-in，AGATE_FEEDBACK=on）| 手动触发，非 gate/非 pre-commit |
| `check-frontmatter.py` | 阶段文件 frontmatter 校验 | 0=通过, 1=校验失败 |
| `check-p6-format.py` | P6 验收结果格式 --check/--fix 归一化 | 0=通过, 1=格式错 |
| `check-tdd-red.py` | TDD 红灯检查（读 gate_commands.P3 + formatter 判定 A/B 类）| 0=红灯/B 类, 1=A 类, 2=绿灯, 3=无运行器 |
| `check-platform-assumptions.py` | 平台假设静态扫描器（**R1-R6**，扫描覆盖 .bats/.bash/.sh/.py）| 0=零命中, 1=有命中, 2=目标不存在 |
| `check-debt.py` | 技术债登记校验：默认 FILE 模式=DEBT 条目 schema 校验（fail-closed）；`--retreat-coverage`=回退覆盖比对（`git log retreat:` 提交 vs `source: retreat` 条目，缺失 WARNING）| FILE 模式 0=通过, 1=校验失败；回退模式：依赖加载失败 exit 2（需主 Agent 自判），无 retreat 提交等有意跳过 exit 0 |
| `check-mvwu.py` | MVWU 阶段 1 观测器（TAG0036）：读任务目录 `P2-design.md` 的 `dispatch_plan.batches` 与 `P4-evidence/<id>.log`，每批输出一行 `MVWU_RESULT: <VERDICT> batch=<id>`（verdict = PASS/FAIL/EXPECTED_RED/UNKNOWN）；`--observe`=输出 7 列观察表行。仅观测、不阻断（不挂 gate/hook/CI）| 0=任一 verdict（含 FAIL/UNKNOWN，不阻断）, 2=用法/目标错误 |
| （扩展点）`<git-common-dir>/hooks/pre-commit-local`、`pre-push-local` | **项目本地 hook 扩展点**（中立机制）：存在且**可执行** ⇒ `pre-commit-gate.py` / `pre-push-gate.py` 先跑它、**非 0 即中止提交/推送**（pre-push 侧本 hook 自身仍为提示型永不阻断）。协议**不内置**分支/流程策略——「禁直提 main」这类由**项目自己**写（有的项目允许直提 `main`）。缺省不写 = 行为逐字节不变。解析经 `git rev-parse --git-path hooks`（尊重 `core.hooksPath`）。|
| `check-obligations.py` | 义务三态归宿登记校验（TAG0042 批6）：读 `rules/obligations.yaml`，校验无「无归宿」项（三态 M 脚本执行 / C 命令生成 / R 强制评审完整）+ M 类占比 ≥ 基线（只增不减）+ 每条义务有可追溯来源锚点；R 义务的 `review_output`：**仅对「该阶段有合格评审产出」的（P1/P2/P4）判 ERROR**，无产出阶段的 R 由主 Agent / 阶段纪律强制、不告警（DEBT0062 收窄） | 0=通过, 1=不通过（无归宿项 / M 类占比低于基线 / P1·P2·P4 阶段的 R 缺 `review_output`）, 2=目标/YAML 错误 |
| `check-ledger-pollution.py` | 账本/状态文件**事后**污染兜底（DEBT0040③）：`git status --porcelain` 限定 `agate-workspace/` + `agate/tests/fixtures/`（三族已提交状态文件的两个落点），非空即报被污染路径。**须挂在 `pytest` job 内、全量测试之后**（独立 job 的干净 checkout 观测不到跑测副作用）| 0=干净, 1=发现污染, 2=无法判定（fail-closed，调用方按失败处理）|
| `agate-dispatch-cost.py` | 派发成本度量（RM-AG0074 前置）：统计任务目录的 `*dispatch-context*.md` 份数/字节、`-revN` 修订**整份重发**占比、AGATE_CARD 注入占比及其**纯重复**占比（同卡第 2..N 次）。阶段耗时**仅当 `.state.yaml` 的 `history` 覆盖任务全部阶段时**才给数值，否则报 `duration_available: false` 并说明原因（实测 TPV0099 history 仅 7 条、缺 P3-P7 ⇒ 不可算）——**拒绝把不可判定伪装成可判定**。仅观测、不阻断 | 0=成功, 2=用法错误/目标非目录 |

### 公共库

| 脚本 | 用途 |
|------|------|
| `agate_common.py` | 公共函数库（替代 `gate-result.sh` + `agate-workspace-resolve.sh`）：`write_gate_result` / `read_state_phase` / `read_state_task_id` / `has_staged_phase_change` / `resolve_formatter` / `run_test_with_formatter` / `resolve_workspace` / `resolve_workspace_from_task_dir`（由 `task_dir` 解析工作区：向上找项目根后交 `resolve_workspace`，RM-AG0084 / DEBT0028 的**单源实现**） / `probe_python` / `run_git` / `read_vision_tri_state`（P1 vision 能力三态统一解析）/ `MAX_RETRY_MAP` 等。执行模式输出 `AGATE_WORKSPACE=` / `AGATE_TASKS_DIR=` 两行（workspace-resolve 契约）|

### `check-platform-assumptions.py` 的 R6 判据边界（RM-AG0105 / DEBT0058）

**R6**（`subprocess` 文本模式缺 `encoding=`）是**调用级**检查（非行级——文本模式与 `encoding=`
常**分行**书写，行级判定会大面积误报）。实现为**括号配平**取「从含 `subprocess.` 的行起、
至括号闭合」的整次调用文本，**不做 AST 解析**，已知局限：

| 局限 | 后果 |
|------|------|
| **同一行两个调用** | 取到的是「第一行起至配平」的合并文本 ⇒ 可能**漏报** |
| `encoding=` 出现在**字符串/注释**里 | 被当作已满足 ⇒ **假阴性** |
| 单次调用跨 **>40 行** | 窗口截断 ⇒ 可能**误报** |
| 属性行（如 `subprocess.PIPE`）触发配平 | 可能**误报** |
| **仅注释**提及 `subprocess.` | 会被当作调用起点 ⇒ 可能**误报** |

⇒ 判据是**启发式**（拦常见形态），不是完备证明；跨行/动态构造的调用仍需**人工核对**。

### CI 兜底

| 脚本 | 用途 | 退出码语义 |
|------|------|-----------|
| `agate-ci-verify.py` (TAG0042 批5；TAG0050 批 A2 改造) | **逐提交回放本地 hook**（`pre-commit-gate.py` + `commit-msg-self-gate.py`），防 `--no-verify` 绕过 hook（修复 F15）。`--base <sha>`（**必填**——PR 口径取 merge-base；**缺 `--base` 不再静默推断，即 FAIL**，见 TAG0050 评审 M-1 配套）/ `--push --base <sha>`（push 口径；`before` 全零时回退 `merge-base HEAD origin/<默认分支>`；**`before` 不可解析**（对象缺失，如 rebase / 强推后旧 head 不再挂任何 ref）时回退 `merge-base HEAD origin/<默认分支>` 并显式 NOTE——RM-AG0112）；`gate-backstop` 的 **PR 事件同时跑两条口径**（覆盖两条独立的范围/协议根解析路径）；只回放改动任务目录的提交，无则 `SKIP:` + 原因；协议版本：仓库含协议本体（agateon-like）或 `AGATE_ROOT` 提供协议 → **回放基准 `base`** 处（协议仓库中 `merge-base(base, HEAD)`）的 `agate/`（push-to-main 时 = `before`；`base` 不在协议仓库则回退当前 HEAD 协议并在 note 写明原因）；`.agate-version` 仅用于**单调不降**检查（降级判 FAIL），**不用于选协议根**（分支①「按 `.agate-version` 定位版本目录」未实现，见 P4-implementation-G1 的 DESIGN_GAP）；`AGATE_REPLAY=1` 回放模式；含账本最终状态检查 + legacy 新增 PROD_TOUCHED ERROR 单独统计。每个「跳过」面显式 `SKIP:` + 原因 | 0=通过/跳过, 1=判定失败 |

### 诊断

| 脚本 | 用途 | 退出码语义 |
|------|------|-----------|
| `agate-doctor.py` (TAG0042 批5) | 诊断项目接入状态（声明文件 / git hook / 版本解析 / 账本完整性）+ 对异常项给出可执行修复指引。**hook 维度判「git 会不会执行它」**（查 `git rev-parse --git-path hooks` 指向的目录 + POSIX 执行位 + 非断链），**版本维度与 gate 同源**（走 `resolve_hook_root`；解析链告警、以及「root 下缺 `pre-commit-gate.py`」都判异常——后者与 `resolve-entry.py` 的 fail-closed 同源）——两处判的都是**效力**而非仅存在性（缺失/断链仍会报，但不再把「文件在」当成「gate 生效」）。⚠️ `agate_common` 不可用时 hook 目录**直调 `git rev-parse --git-path hooks`**（该查询不需要 pyyaml），不放弃判断 | 0=诊断正常完成（退出码固定；报告问题 ≠ 自身失败）|

### 安装

| 脚本 | 用途 |
|------|------|
| `install-hook.py` | 在项目仓库内安装 pre-commit + commit-msg + pre-push hook（`ln -sf` 软链 / Windows 复制模式 + `.agate-root` 标记；接受 `AGATE_ROOT` 参数）——TAG0008 起安装**固定解析入口** resolve-entry，不再指向具体版本脚本 |

### 版本管理（TAG0008 新增）

| 脚本 | 用途 |
|------|------|
| `agate-install.py` | 安装/卸载 agate 版本 + 环境探测：无参 / `latest` = 装 latest 指针（最新发布版，幂等）；`vX.Y.Z` = 装指定版本（`repo/` 单克隆作对象库，由 `agate_package` 从 tag 构建**只含本体**的版本目录，不再是 git worktree / 整仓检出；幂等）；`--adopt vX.Y.Z` = 纳管已就位的版本目录（写 `latest`/`current` 指针 + 同步根 `scripts/`，不碰 git，portable 与离线安装的收尾步骤）；`--uninstall vX` = 移除版本目录 + 指针清理（含项目引用保护扫描；仅旧整仓形态且 `repo/` 存在时才 `git worktree remove`）；`--check` = 环境探测（python3/pyyaml/git/bash，分平台修复指引），`--check --portable` = opt-in，必需项仅 python3 + pyyaml，缺 git/bash 只提示；`~/.agate` 是软链时 fail-closed 并打印迁移三步 |
| `agate-setup.py` | **平台接入命令**（2026-09-21）：自动探测已装平台（Claude Code / OpenCode / DSH / Codex）→ 注册 orchestrator 身份（**默认全局**：`~/.claude/agents/` · `~/.config/opencode/agents/` · `~/.dsh/skills/` + DSH profile 的 `cordis.patch.yml` 声明块（`preset-agate`，2026-09-24 起；DSH ≥0.1.7-alpha.1 不再读取旧的 `.agent-presets/` 目录） · `~/.agents/skills/agate-protocol/`；`--scope project` 落项目内目录）→ 装 git hook。幂等；既有非本工具文件先备份；Windows 无符号链接权限时退化复制。参数：`--platform a,b` / `--scope all\|global\|project`（默认 all = 注册全局身份 + 装 hook；global = 只注册全局身份不装 hook；project = 注册到项目内目录 + 装 hook）/ `--dry-run`。替代 SETUP.md「步骤 2」的逐平台手工 `ln -sf`/`cp` 步骤 ；另有 `--list`（看已装）/ `--uninstall [--scope global\|project] [--all-projects] [--dry-run] [--purge]`（卸载：按事实验证归属、保留用户数据、还原用户原 hook）|
| `agate-resolve.py` | 版本解析 CLI：cwd 向上找 `.agate-version` → 映射版本目录 → 输出 AGATE_ROOT/AGATE_VERSION/AGATE_REASON（优先级 AGATE_ROOT → AGATE_HOME → 项目声明 → current 三层；无可用根时 fail-closed，基址为软链时附迁移指引；AGATE_HOME 指定版本根基址，DEBT0042）|
| `resolve-entry.py` | hook 固定解析入口：读项目 `.agate-version`（或 current / latest 指针）→ 得 AGATE_ROOT → exec 对应版本 gate py。切版本不用重装 hook |
| `agate-pack-offline.py` | 外网离线打包器：`vX.Y.Z [--platform linux-x86_64\|windows-x86_64] [--outdir DIR] [--repo DIR] [--ref REF] [--include-python] [--include-pillow]` → 平台标签 bundle + manifest.json（sha256 checksum + `files` 清单 + `source_ref`）。bundle 顶层 = `agate/`（本体，由 `agate_package` 从 git 对象构建）+ 登记根文件 + `wheels/` + `manifest.json`，不再有 `agate/agate/scripts` 双层嵌套；`--ref` 可取预发布 tag 内容；`--outdir` 已存在时拒绝覆盖（不清空、不删除既有内容）|
| `agate_package.py` | **本体打包边界与构建的单一来源**（TAG0037，库模块，stdlib-only，无 CLI）：显式常量定义包边界（`agate/**` + 登记根文件，默认拒绝）、`boundary_lines()`（渲染进 `UPGRADING.md` 契约小节）、git plumbing 列包集合 / `materialize` / `verify_dir` / `write_dir_tarball`（确定性 tar.gz）。在线安装（`agate-install.py`）、离线打包（`agate-pack-offline.py`）与 Release 构建（`agate-release.py`）三条路径共用；`agate_common.py` 的 AGATE_HOME 基址也取自它。复制 `agate-install.py` / `install-offline.py` 到别处时须连带复制本文件 |
| `agate-release.py` | Release 构建 CLI（TAG0037）：`boundary`（打印包边界规则）/ `pyyaml-pin` / `notes --tag T --out F`（从 `CHANGELOG.md` 提取发布说明）/ `is-prerelease T` / `gate [--task DIR] [--sha SHA] [--repo R]`（发布门：**消费 `release.preset`**——已知发布流（单源于 `rules/schema/project-config.schema.json` 的 enum）按既有检查集执行并在输出回显；未知 ⇒ 非 0；未声明 ⇒ 不阻断。另：CI success + consistency 0 ERROR + check-gate.py P8，TAG0051/DEBT0069）/ `build --tag T --repo R --outdir D --notes-out F [--expect-sha SHA] [--skip-offline]`（确定性构建 `agateon-<tag>.tar.gz` + 两平台 offline 包 + `SHA256SUMS`）。`.github/workflows/release.yml` 内零打包逻辑，全部调用本脚本，故本地可无 CI 复现产物（补救 tag 已推而 Release 缺失见根 `AGENTS.md` 版本发布清单）；`SHA256SUMS` 只防下载损坏、不认证发布者 |
| `agate-rt.py` | **v0.9.0 控制面 Runtime CLI 入口**（TAG0052–TAG0055）：`create`（支持组合 Profile `a+b` 与 `--claim`）/ `plan`（支持 `--depends-on` / `--tier` / `--role`）/ `dispatch` / `run` / `schedule`（多 WorkUnit 波次调度与动态 tier 路由）/ `attention`（Human Attention Queue 查看与裁决）/ `list-tasks` / `verify` / `resume` / `export-ledger` / `status` / `serve-http`（本地 HTTP API + Web UI）/ `serve-mcp`（JSON-RPC 2.0 MCP Server）/ `import-legacy`（只读导入历史任务），支持 `--semantic-review` 独立语义复核 |
| `install-offline.py` | 内网离线安装器：`<bundle_dir> [--dest-root DIR] [--skip-python] [--skip-pillow]`。软链基址守卫 → manifest 平台核对（不匹配拒绝）→ bundle 布局校验（旧格式双层嵌套 bundle 拒绝并要求用新版打包器重打、软链/特殊文件拒绝、磁盘文件与 manifest `files` 对账）→ checksum 校验（不匹配拒绝）→ 只把 manifest 已登记的本体包拷进带标记的临时工作目录 → `pip install --no-index --find-links wheels/` → 换位为 `vX.Y.Z/`（已存在则旧目录先入带标记备份容器，即替换语义）→ 同目录兄弟 `agate-install.py --adopt` 写指针；adopt 失败则还原版本目录与指针，成功才删本次创建的备份容器。启动时只清扫带有效标记的过期临时目录，绝不按名字模式删除其他内容；不再写 `.installed-version` / `.agate-root` |

**信任边界（TAG0031 DEBT0003）**：`install-offline.py` 的 checksum 校验只防损坏（传输/存储过程中的意外错误，如位翻转、截断），**不防**恶意构造的整包替换——若 bundle 提供者本身不可信，攻击者可同时替换 bundle 内容与 manifest 里对应的 sha256 值，使二者重新匹配，checksum 校验会照常通过。因此该机制的前提是 bundle 提供者需可信（内网分发渠道可控），checksum 校验通过不等于来源可信，只代表"文件内容与随包 manifest 一致"。

### 版本发现（agent 快速掌握协议变化）

| 脚本 | 用途 |
|------|------|
| `agate-summary.py` | 输出当前项目解析到的 agate 版本 + 原因（`.agate-version` 声明或全局 current）+ 防护机制状态 + 启动建议；另检测根 `scripts/` 副本与**四个平台接入产物**的漂移（软链指向非权威 / 复制内容已旧）与「版本落后」（指向已装但非 current 的版本）；**并输出效率度量节**（阶段耗时优先取账本 `state_transition`；派发份数/上下文 KiB；token 明确标注不可得）|
| `agate-changes.py` | 显示与指定 tag 之间的变更（commits + 受影响文件 + 重要性分类）|

**典型场景**：agent 上次会话用 v0.4.0，现在 agate 升到 v0.5.0——跑 `python3 ~/.agate/scripts/agate-changes.py v0.4.0` 快速看变化，决定重读哪些必读文件。

### 阶段卡片 CLI（Phase Card 渐进披露）

| 脚本 | 用途 |
|------|------|
| `agate-next-card.py` | 输出当前阶段卡片全文（PHASE 取值 P0-P8）|

**用途**：Phase Card 防漂移机制的权威卡片源。主 Agent 调 `python3 ~/.agate/scripts/agate-next-card.py P{N}` 拿到对应阶段卡片全文，嵌入 `dispatch-context-{role}.md`。后续 step 3 hook 会用 sha256 校验嵌入的卡片是当前版本（防过期/防篡改）。

**退出码语义**：
- 0：成功，stdout 输出卡片全文
- 1：参数缺失或过多
- 2：phase 不在 P0-P8 范围

**字节稳定性保证**：`agate/tests/unit/test_agate_next_card.py` 的 9 个 sha256 测试断言 CLI 输出 body（去掉前 4 行固定头）的 sha256 等于 `cat ${PHASE}-*.md` 的 sha256。这是 step 3 hook 校验的前提。

### 工作区工具

| 脚本 | 用途 |
|------|------|
| `agate-install.py` | 版本安装/迁移/回退（`agate-install.py vX.Y.Z` / `--adopt` / `--uninstall` / `--check`）：装本体（git plumbing 构建器）、写 `latest`/`current` 指针、`_sync_root_scripts`，并调 `ensure_cli_wrappers()` 在 `<AGATE_HOME>/bin/` 为每个 `agate-*.py` 生成 `agate-<x>` CLI 包装（POSIX `sh` + Windows `.cmd`；**由包装自身位置推 home** ⇒ 内容与安装路径无关、可搬迁、两条安装入口产出的树逐字节一致；**幂等**）|
| `agate-config.py` | 项目形态声明（`agate.config.yaml`）读写/校验：`init`（幂等，不覆盖）/ `validate`（schema 校验）/ `get <field>` / `set <field> <value>` / `unset <field>` / `explain <field>` / `list` / `show`；退出码 0=成功、非 0=失败；声明解析只经 `agate_common.read_project_config`（唯一读取函数）|
| `agate-run.py` | 执行层：在不可绕开路径上执行**声明**中的验证命令（`agate-run [--baseline] [--task <TASK_DIR>] <命令>`）——**两个命令源**：项目 `agate.config.yaml` 的 `verify.commands`，以及（给了 `--task` 时）该任务 `P2-design.md` 的 `gate_commands` 块（P5 的命令在此声明，RM-AG0102 采纳）；两处都无 ⇒ 拒绝执行。bash+pipefail 如实传播退出码（POSIX；非 POSIX 退化 + WARNING）；**普通运行只返回命令自身退出码**（不做基线比对）；`--baseline` 落 `.out` 证据并逐字节比对（**不一致 → 打印逐行 diff** 并返回非 0）；`--task` 写任务内日志 `runs/<k>.log`（头部 cmd/cwd/git_head/时间，尾行 `EXIT_CODE: n`，须入库）并在 `cmd_run` 事件记 `k`/`log`/`sha256`（供 `run:<k>` 引用核验）；证据须被 `.gitignore` 覆盖（`git check-ignore`）；执行后经 `agate_common.append_event` 追加 `cmd_run` 事件（账本目录由 `AGATE_TASK_DIR` env 指定）|
| `agate-migrate-workspace.py` | 旧布局（docs/tasks → agate-workspace/）迁移工具（git mv 目录级，幂等）|
| `agate-task-init.py` | 任务初始化入口（TAG0050 批 A1）：新建任务（`<TASK_ID> --slug --title [--priority] [--depends]`）创建目录 + `.state.yaml` + P0-brief 骨架，并在账本第 1 行写 `task_created`（记当前契约等级）；存量迁移 `--existing <dir>`（前置写入创建事件并重建哈希链）/ `--adopt <dir>`（写 `task_adopted`）/ `--upgrade <dir>`（写 `task_upgraded`，只升不降）| 0=成功, 1=用法/校验失败 |
| `agate-state-set.py` | 任务状态写入工具（TAG0050 批 A3）：`phase <Pn\|PAUSED\|READY\|DONE>`（以 **HEAD 版本**为 old_state，用 `check-state-transition.py::check_transition` 同源校验，回退时同写 `retries[...]`，原子替换 + `git add`，**不写事件**）/ `meta.priority low` / `cancel --reason "…"` / `--list`；`status` 是系统字段（现算），不提供 setter | 0=成功, 1=非法转换/用法失败 |
| `agate-extract-context.py` | 提取任务上下文（BDD 计数 / implementation_dir / P5 失败参考）。**两种 CLI 形式**（TAG0050 批 D，GAP-3）：① 两参 `<PHASE> <TASK_DIR>`（既有）；② **单参 `<TASK_DIR>`**——按 `.state.yaml` 的 `phase` 推断阶段（新增非破坏性形式）。非 legacy 任务的 P7/P8 计数经 `agate-md-field-get` **按字段现算**（不再正文 grep）|
| `agate-archive-stale-outputs.py` | 回退时归档旧阶段产出（`.archived/{ts}-{phase}` + breadcrumb）|
| `agate-capture-env-baseline.py` | P5 环境基线捕获（gate_commands 结果快照 + fail-list）|
| `agate-retreat-to.py` | 跨阶段回退（状态 + 产出归档 + retreat commit + retries 追加）|
| `agate-inject-card.py` | 注入阶段卡片到 dispatch-context 的 AGATE_CARD 占位符 |
| `agate-render-dispatch-prompt.py` | 按角色渲染 dispatch prompt（主块 + 阶段特定提示）|

### 检查逻辑单点工具（纯 Python）

> 各 gate 脚本依赖的纯 Python 单点工具。**复制单个脚本到项目时须连带复制其依赖的 `.py`（同目录，含 `agate_common.py`）。**

| 工具 | 用途 | 依赖 |
|------|------|------|
| `agate-json-get.py` | stdin JSON → get/len/index/set/count_prefix/list/escape 子命令 | 无 |
| `agate-md-field-get.py` | frontmatter 优先 + 正则回退的双读字段提取，覆盖 P1/P2/P6/P7 各阶段 op（risk_level/ui_affected/phases 等原有 3 个 + candidate_count/packages/domains/override/internal_only/internal_only_reason/design_trivial/follows_existing_pattern/pass/fail/blocker_count/deviation_count/deviation_critical_count/design_gap_count/design_gap_reviewed_count/need_confirm_resolved/suggest_resolved/scope_resolved/dispatch_plan 等新增 op，含 JSON 字段 dispatch_plan；全集以脚本内 docstring 为准） | pyyaml |
| `agate-state-get.py` | .state.yaml 读 phase/task_id/retries_over | pyyaml |
| `agate-retreat-state.py` | 回退 check_retreat/write_retreat | pyyaml |
| `agate-read-gate-commands.py` | 解析 gate_commands.P3 块 → JSON | 无 |
| `agate-read-p5-commands.py` | 解析 gate_commands.P5 块 → JSON | 无 |
| `agate-state-yaml-check.py` | .state.yaml 格式校验 | pyyaml |
| `agate-changelog-unreleased.py` | 提取 [Unreleased] 区域 | 无 |
| `agate-card-inject.py` | 注入卡片到 AGATE_CARD 占位符 | 无 |
| `agate-vision-blocker.py` | 读 vision_analysis.blocker_count | pyyaml |
| `agate-evidence-consistency.py` | evidence JSON 与 P6 一致性 | 无 |
| `agate-image-check.py` | 截图方差 / average hash | Pillow（可选）|
| `agate-gate-missing-cmds.py` | gate_commands 缺失命令检测 | 无 |
| `agate-gate-p5-count.py` | 统计 P5 命令数（主/辅双值）| 无 |
| `agate-debt-check.py` | DEBT 条目多块 schema 校验（` ```yaml ` fenced 块解析：必填/枚举/evidence 非空/closed 准入/id 唯一；`--covered-hashes`=回退覆盖哈希提取）| pyyaml |
| `agate-frontmatter-check.py` | 阶段文件 frontmatter 校验（必需字段/顺序）| pyyaml |

---

## 协议结构一致性检查（P3-1）

> 回应 `LIMITATIONS.md` 局限 3 的一条子项——「协议文档自身的**语义**一致性没有 in-flow gate」。
> 本脚本做**结构 / 关键词**兜底（不覆盖语义），让 agate 协议文档自身也享受到它一直在鼓吹的
> 「机器可判定的守护」。

## 它解决什么

agate 教别人「gate 必须机器可判定」，但自己的文档一致性此前全靠人肉维护——
评审 `agate-review-20260626-1.md` 挖出的低级错误（LICENSE 缺失、死引用、YAML 不可解析、
字段集不一致、清单计数对不上）就是实证。这个脚本把其中**可机器判定的结构一致性**自动化，
复发即拦。

**只做结构一致性，不碰语义一致性**——后者不可机器判定（协议自己也这么说），不在范围内。

## 8 类检查

| 检查 | 抓什么 | 对应评审条目 |
|------|--------|-------------|
| CHECK 1 | 所有 ```yaml 代码块可被解析（含占位符的会先 sanitize 再校验缩进） | P0-3 |
| CHECK 2 | 协议文件引用的 docs/assets/scripts 路径真实存在 | P0-4, P1-3 |
| CHECK 3 | 协议文件无硬编码行号引用 `xxx.md L123`（应用节标题） | P1-4 |
| CHECK 4 | `gate_commands` 键集合跨文件一致（以 architect.md 为权威） | P1-2 |
| CHECK 6 | README LICENSE 徽章指向的文件存在 + LICENSE 含 MIT + gstack 概念启发致谢保留于 NOTICES.md | P0-2 |
| CHECK 7 | README version badge 与 CHANGELOG 最新已发布版本一致（tag 无关，v0.78.2 起） | — |
| CHECK 8 | v0.6 关键词存在性（DESIGN_GAP / design_trivial / model_tier / --cached） | — |
| CHECK 9 | 协议-脚本结构对齐（锚点表：文档声明的规则 vs 脚本关键词存在性） | — |

> **CHECK 5（协议文件计数校验）已删除**：该校验基于"8 文件必读清单"假设——此清单已降级为 reference，计数不再有意义。检查项从 9 减到 8（CHECK 1-4, 6-9）。

## 用法

```bash
# 从仓库根运行（cwd 是协议仓库根 ~/<agate 仓库>）
python3 agate/scripts/check-protocol-consistency.py

# WARNING 也判失败（更严格）
python3 agate/scripts/check-protocol-consistency.py --strict

# 仅 ERROR 判失败，WARNING 不视为失败（与 --strict 互斥）
python3 agate/scripts/check-protocol-consistency.py --strict-errors-only

# 机器可读输出（CI 消费）
python3 agate/scripts/check-protocol-consistency.py --json
```

依赖：Python 3.8+ 和 `pyyaml`（`pip install pyyaml`）。

日常任务默认用 `--strict-errors-only`；`--strict` 留给专门做 WARNING 债务清理的任务主动选用。两者互斥，不可同时传入。

退出码（区分三种模式）：
- `0` = 无 ERROR（默认模式、`--strict-errors-only` 下 WARNING-only 场景，以及 `--strict` 下 0 ERROR + 0 WARNING）
- `1` = 有 ERROR（三种模式下均如此，`--strict-errors-only` 不改变 ERROR 语义）
- `2` = 仅 WARNING 且加了 `--strict`（默认模式和 `--strict-errors-only` 下不会返回此码）

## 分级设计（避免假阳性爆炸）

脚本区分两类文件，避免误报：

- **协议文件**（WORKFLOW.md / dispatch-protocol.md / assets/ 等运行时遵循的规范）
  → 严格检查，死链、行号引用一律 ERROR
- **叙事文件**（docs/plans/ docs/reviews/ 等历史评审与计划）
  → 它们经常**引述**别处的旧问题（含已修复的行号、提议中的未来文件），死链降级为 WARNING

YAML 检查还区分：
- **契约结构 YAML**（缩进错误 = 真问题）→ 缩进类错误保持 ERROR
- **说明性示例 YAML**（含 `@`/反引号等 YAML 保留字符的标量）→ 降级 WARNING，提示加引号即可

## CI

`.github/workflows/protocol-tests.yml` 已配置：每次 push / PR 自动运行，默认 ERROR 阻断、
WARNING 放行。想让 WARNING 也阻断，把 workflow 里的命令改成加 `--strict`。

## 已知 WARNING（当前仓库，均非缺陷）

跑当前（已修复的）仓库会有约 280 个 WARNING，都是预期内的、不需修，主要来源：
1. `analyst.md` 的 capability_requirements 示例含 `@vision-helper`（YAML 保留字符，加引号更规范，但作为示例无害）
2. 大量叙事文件引用了「提议中但尚未创建」或已迁移/归档的文件（如历史评审引述旧路径、计划文档引用当时存在的任务产出）
3. 工作区任务产物（`agate-workspace/tasks/`）作为叙事文件宽松处理，其历史阶段产出互相引用旧 `docs/tasks/` 路径降级为 WARNING

要消除 WARNING 1，给 analyst.md 那行加引号：`- "@vision-helper（若可调用，作为补充）"`。
其余为叙事性引述，属正常现象，不需要修——WARNING 数量随任务/评审历史增长，不代表缺陷。
