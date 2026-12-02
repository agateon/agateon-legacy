# agate 项目 roadmap 看板

> 规划层（想做什么/做了没），执行层见 `tasks/active-tasks.md`。roadmap 条目拆出的任务行记录 `roadmap: <条目id>` 关联。

---

## 范围（**triage 依据**：决定「立项 / hotfix / 清理 / 不做」）

**做什么**（均有实测证据）：
1. **机械判据**——把「结构类错误」做成 gate/脚本（本仓扫描器实测抓到 ≥3 例真实结构错误）。
2. **独立评审**——新鲜上下文抓「判断类错误」（2026-10-09/10 一批 PR 的独立评审抓出**多处作者自身错误**：错误机制、自相矛盾的文档、
   落在注入围栏外的无效落点、假绿灯测试——逐条见 `docs/reviews/agate-alignment-review-2026-10-*.md`）。
3. **可审计编排**——状态机 / 事件账本 / 看板 / roadmap 作为「谁何时判了什么」的留痕载体。

> 通则（边界判定：什么归 agateon 管、什么不进本仓）见 `AGENTS.md`「变更分诊」节；本节只列**本项目当前**的具体取舍。

**不做什么**（实测证明零收益，见到即清理）：
1. **无消费方的声明层**——「声明 + gate 校验但**无任何读取点**」= 零行为变化（RM-AG0071 逐条实测
   出多个这样的旋钮；其具体条数与归属见该条〔2026-09-29 更正〕，本处不复述数字）。
2. **为小改动强加的仪式**——单一主题 + 可快速验证的改动：**不立项**（`AGENTS.md` hotfix 通道）；
   **纯措辞/错别字/注释**类改动走 `SELF-GATE.md` 的**轻量档**（不派独立评审，只跑 consistency +
   全量 pytest）。⚠️ 碰判据/脚本/契约的改动**仍须**独立评审（`AGENTS.md` 轴 C：评审义务由
   SELF-GATE 触发面决定，与是否立项无关）。
3. **无法自证的「交付」**——声明不算落地；`done` / `closed` 须行为可观测 + 有回归锁（RM-AG0096）。
4. **无度量的机制改动**——「无度量即盲改」（RM-AG0093 的前置 = RM-AG0095）。

**重型清单**（不在 hotfix 通道内，须立项走 P0-P8）：协议内核语义变更（阶段图/契约/发布流程）、
跨多子系统的机制改造、需要真实多批试点数据的判据。

## 条目列表

| id | 标题 | 状态 | 来源 | 关联任务 | 创建 | 更新 |
|----|------|------|------|----------|------|------|
| RM-AG0004 | P6 视觉验收能力边界：无多模态模型时强制双证据 + 雷同截图降级待复核 | done | TQC0001 复盘 Q7（2026-08-13）| TAG0006 | 2026-08-13 | 2026-08-18 |
| RM-AG0005 | 冒烟验证脚本内置 finally-kill + 进程清理主 Agent 复核 | cancelled | TQC0001 复盘 Q8（2026-08-13）| — | 2026-08-13 | 2026-08-13 |
| RM-AG0006 | GUI 自动化框架评估（WinAppDriver/AutoIt）补真实 GUI 交互路径 | done | TQC0001 复盘 Q9（2026-08-13）| TAG0006 | 2026-08-13 | 2026-08-18 |
| RM-AG0007 | UI/UX 质量机制缺失：P1/P2 缺 UX 需求与设计评审、P6 缺视觉质量验收 | done | qtcalc 对比分析 §6（2026-08-13）| TAG0006 | 2026-08-13 | 2026-08-18 |
| RM-AG0008 | 0→1 项目目录结构脚手架：agate 立项时应按最佳实践设计合理目录结构，避免东放一点西放一点 | done | 用户需求（2026-08-13）| TAG0007 | 2026-08-13 | 2026-08-20 |
| RM-AG0009 | code-map + 架构演进纪律：新增文件/代码要从架构设计与设计模式层面考虑，避免胶水式层层堆叠 | done | 用户需求（2026-08-13）| TAG0007 | 2026-08-13 | 2026-08-20 |
| RM-AG0013 | 阶段卡缺"同类扫描/影响面梳理"机制层要求：P0-P8 卡无举一反三提示，仅 task P0-brief 局部 | done | 阶段提示词核查（2026-08-13）| TAG0012 | 2026-08-13 | 2026-08-18 |
| RM-AG0014 | 跨平台/外部环境验证的机制边界：supplementable vs verification_env 误用 + verification_env 缺失败处理流程 | done | TAG0005/0009 复盘核实（2026-08-14）| TAG0012 | 2026-08-13 | 2026-08-18 |
| RM-AG0019 | P0-brief 时效性验证缺失：立项后搁置再启动时，P0-brief 前提（技术路线/依赖/风险）可能已与最新状态漂移（TAG0008 .sh→py 实证），无检测/更新环节 | done | 用户提问（2026-08-15）| TAG0012 | 2026-08-15 | 2026-08-18 |
| RM-AG0020 | 复盘机制统一：模板缺正文结构（只有核对清单）、内容无价值标准、标的矛盾（异常触发 vs 所有任务）、路径矛盾（应放 tasks/{Txxx}/ 作 task 产物 vs 实际 docs/reviews/ vs check-retrospective 提示 docs/releases/，三处不一致）；分层归因 + 执行错误/机制缺口二分 + 措施可落地缺失 | done | TAG0013/0014 复盘讨论（2026-08-16）| TAG0015 | 2026-08-16 | 2026-08-19 |
| RM-AG0021 | agate 跨项目反馈机制：复盘中的 agate 机制/执行问题回馈到 agate 项目组（结构化 agate 反馈节 + 匿名化 + 开关，只回传 agate 归因内容不涉项目敏感信息）| done | TAG0014 复盘讨论（2026-08-16）| TAG0015 | 2026-08-16 | 2026-08-19 |
| RM-AG0022 | 协议规则结构化层（层 1）：把 agent 消费的协议规则从自由文本抽成结构化定义（phases.yaml/dispatch.yaml/roles.yaml + JSON Schema + S-1~S-6 双向一致性 gate），解决"agent 读 8000+ 行 md 理解规则"的摩擦 + gate 脚本从 grep markdown 迁移读 YAML（DEBT0010 实证）；M0-M3 渐进迁移（纯增量→双跑对账→切换权威源→卡片渲染化）；RM-AG0031 写时校验依赖本条目；设计文档已就绪（docs/design-notes/design-structured-layer.md）| done | TAG0014 复盘讨论（2026-08-16）+ 设计文档（2026-08-21）| TAG0021 | 2026-08-16 | 2026-08-22 |
| RM-AG0023 | subagent 运行时管控（TPV0093 跨项目反馈回流）：命令超时兜底（timeout_seconds 字段 + dispatch-prompt 标准节 + 资源密集默认串行 + progress 心跳扩展）+ 环境准备职责边界（谁启动 debug/多 subagent 冲突）+ timeout 合理阈值与执行留痕 | done | TPV0093 复盘（2026-08-16）+ 用户补充（2026-08-17）| TAG0012 | 2026-08-17 | 2026-08-18 |
| RM-AG0025 | 协议文档职责边界与去重：WORKFLOW/dispatch-protocol/state-machine/platform-notes 等交叉重复（平台适配三份/阶段门槛两份/派发 prompt 双源/Pre-commit 清单两份），无内容归属约定——渐进叠加导致，需职责唯一化 + 去重 | done | WORKFLOW.md 审查（2026-08-17）| TAG0016 | 2026-08-17 | 2026-08-19 |
| RM-AG0026 | 测试重跑审计与跨阶段证据引用：P5 首跑/P5 重试/P6 refactor regression/P8 重跑 P5 最坏 4-5 遍全量（823 用例单次 106-115s）；P6 regression.log 独立证据是 gate 硬校验（regression_pass），复用需协议支持"跨阶段证据引用 + 无改动校验"——机制改进非纯优化 | done | 外部 agent 分析（2026-08-17）| TAG0016 | 2026-08-17 | 2026-08-19 |
| RM-AG0027 | 协议工具链修复批（TAG0016 复盘发现，DEBT0010/0011/0012/0014）：gate_commands 键解析脚本未排除 _timeout_seconds 后缀（4 脚本，P2/P3/P5 误判）+ SELF-GATE 审查文件纯日期命名跨任务同日覆盖历史记录 + check-protocol-consistency --strict 与 && 链路短路 + Windows Store python3 占位符命中 hook 探测循环（DEBT0014，跨项目反馈汇入）| done | TAG0016 复盘（2026-08-19）+ 用户跨项目反馈（2026-08-19）| TAG0017 | 2026-08-19 | 2026-08-20 |
| RM-AG0028 | env_constraints 声明性字段无执行/gate 绑定：deploy 类动作（UI 任务 windeployqt 构建 dist）只注入 subagent 上下文、不触发任何 gate 检查（agate-extract-context.py L107-109 只注入，check-gate.py grep deploy 零命中；TQC0001 实证 dist 从未主动产出直到用户提醒）| done | TQC0001 跨项目反馈（2026-08-19）| TAG0017 | 2026-08-19 | 2026-08-20 |
| RM-AG0030 | agate 原生支持 DSH 平台（deepseek-harness）：DSH 无 .claude/agents 等价物，身份注册用 agent-preset——提供 assets/templates/dsh/ preset+skill 模板（身份薄、协议厚，persona 指向 orchestrator-template.md）+ SETUP.md「步骤 2-DSH」符号链接接入 + platform-notes.md DSH 条目 + preset 必填配置回归测试；实机验证 preset 挂载与会话人格（2026-08-21，修复 tool-fs-search 缺 sampleOverCapGlobResults）| done | DSH 集成研究（2026-08-20）| TAG0018 | 2026-08-21 | 2026-08-21 |
| RM-AG0031 | 风险分路由（ceremony routing）：agate 成本高/速度慢，根因之一是复杂度判定依赖 agent 自报（self-authorization 陷阱，TAG0018 实证：analyst 声明 low 后 P5 仍抓真实违规；4 场 LLM 评审净收益≈0 而机械 gate 全胜）——改为客观信号脚本算分（agate-risk-score.py：文件类型/敏感路径/改动规模对齐 pruning 源码数≤5/域映射/影响面，analyst 只解释不决定）+ fail-closed 默认（thin 档=申请+checklist，不声明=standard）+ requirements-review 增"审声明"职责 + thin 档跳过 LLM 评审（M3 以实证数据验收）；配套 subagent 返回前自检 gate + 写时 schema 校验（联动 RM-AG0022）| done | 用户反馈（2026-08-21 成本/速度讨论，含设计提案）| TAG0019 | 2026-08-21 | 2026-08-22 |
| RM-AG0032 | 独立 Judge 机制（P6.5 验收独立裁判）：TAG0018 实证 4 场 LLM 评审≈0 净收益而机械 gate 全胜——评审失手根因是"评审者与作者同信任链/同上下文"，修复=新增 review 角色 judge（fresh context 只给标准 P1 BDD+P2 验收设计、信息隔离白名单禁传实现者自述）+ 三层防造假（①信息隔离 ②证据交叉核对：BDD 计数对照/md5 去重/git 留痕 ③append-only 事件账本 gate-events.jsonl 行间哈希链防改写）+ 三档预算（轮次≤2/token 100k/时间 30min，超限诚实降级 partial 不静默放行）+ 挂靠现有机制（status 门槛映射/专家组评审/dispatch-prompt 模板，零新架构）；设计文档：docs/design-notes/design-independent-judge.md（含完整文件改动清单：review-roles/judge.md 角色、check-judge-verdict.py、check-events.py、state-machine P6.5 转移行、phase-cards/P6 补节）；v0.59.0 已发布、PR #184 已合并，历史记录缺口补记 done（TAG0023 复盘发现，RM-AG0043 修复项②）| done | 竞品研究（oh-my-agent 独立 judge）+ TAG0018 实证（2026-08-21）| TAG0020 | 2026-08-21 | 2026-08-24 |
| RM-AG0035 | 品牌改名执行（Agateon，2026-08-23 决策已定）：agate 名称与 4+ 活跃项目撞车（GitHub in:name 1223）——**用户拍板改名 Agateon**（"agent gates on"闸门开启/验证激活；2026-08-23 四源核验：npm/PyPI 空闲、**agateon.com 已注册（2026-08-25）**、.dev/.io 未注册[.io 因 TLD 存续风险未采用]、GitHub 0 真实撞名；保留 agate 前缀迁移成本最低；候选对比与淘汰记录于 docs/design-notes/rename-recommendation.md[gatewise 因域名被占淘汰/agaton 造词感/turngate 有 4 撞名]）。**执行设计评审通过**：docs/design-notes/design-rename-execution.md（2026-08-25 三轮独立评审收敛，三层解耦——品牌名 agateon/主仓 agateon/目录 agate 永久保留 + 分层迁移 + 基础设施层 AGATE_*/~/.agate/agate-*.py 兼容策略 + brand-check（一致性 gate 不校验品牌）；门户暂定独立仓 agateon-portal，否决 monorepo）。**剩余工作（转执行型）**：①商标正式申请（**调研已完成**：docs/design-notes/agateon-trademark-research.md，2026-08-25；建议美→中→欧 9+42 类、约 ¥1 万内，申请前人工复核 EAGATON/AGATON/AGON 商品项目）②仓库改名（agate→agateon，原 URL 301 + install.sh/README×2/agate-install.py/agate-changes.py 硬编码 URL 同批更新）③`agate-*.py` 脚本前缀 + `~/.agate`/`AGATE_*` 环境变量兼容别名策略 ④品牌 prose 迁移（in-scope 文件 + backtick token 判定规则）+ brand-check ⑤v1.0 迁移窗口 ⑥GitHub org 占名防抢注（**已占 2026-08-25**：github.com/agateon 空 org 仅占名，迁 org 随门户立项再议）；验收锚=仓库/文档/脚本品牌统一 agateon + AGATE_* 兼容别名生效、旧 URL 301 跳转正常。**部分完成（TAG0025，2026-08-26）**：②已完成——GitHub 主仓已改名为 `randomgitsrc/agateon`改名执行 + 7 处硬编码 URL 同批更新（install.sh/README×2/agate-install.py/agate-changes.py）+本机 remote 迁移，4 条验收锚（301/ls-remote/残留扫描/GitHub 搜索）实测通过；品牌声明（README首屏 "Agateon (formerly agate)"）已随批同步上线。①③④⑤⑥**仍未完成**（①商标申请人工复核未做/③CLI 别名/④prose 统一+brand-check/⑤后续窗口重评估/⑥org 迁移待门户立项），状态维持 `backlog`不标 `done`（TAG0025 未关联进「关联任务」列，避免触发 RM-AG0043 单任务闭环校验——本条目需后续任务补齐剩余 5 项才应整条标 done）。 **【2026-09-19 技术侧收窄——依 `design-rename-execution.md` §8 已收敛决策】**：原列 5 项中 **③（`agate-*.py`/`~/.agate`/`AGATE_*` 别名）与 ④（prose 迁移+brand-check）已由设计结案为「永久保留/当前保留」，不再作为待办**（§8.1「`agate/` 目录名永久保留，不议 `core/`」；§1「内部层多数永不改名，不参与搜索、无品牌粘性，改名成本收益不划算」）；**⑥（org 占名）已完成**（2026-08-25）；**⑤（v1.0 迁移窗口）为「首个真实用户出现前重评估」的触发式事项**，当前无真实用户 → 非待做。**仅剩 ①（商标正式申请）为真待办**，属**业务事项**（非技术任务）。 | done | 用户决策（2026-08-23 拍板 Agateon） | — | 2026-08-21 | 2026-08-26 2026-10-12 **【收口，附理由】**：① **仓库/文档/脚本品牌统一已交付**（TAG0025，2026-08-26：主仓改名 `randomgitsrc/agateon` + 7 处硬编码 URL 同批更新）⇒ 本 RM 的**协议侧可交付部分已完成**，状态改 `done`。② **残余「商标正式申请」移出本 roadmap**：属**法务事务**，与「让 agent 代劳的交付可信」无关 （`AGENTS.md`「变更分诊」三问 Q1 不过）⇒ 不在本仓跟踪。③ **撤销「v1.0 迁移窗口」提法**：按 `AGENTS.md` 发布清单 **3a（不得预告未排期能力的实施版本号）**，该措辞属无主承诺 ⇒ 删除；迁移窗口如确需，届时在对应版本的 UPGRADING 节公告。④ `agate-*.py` 前缀 / `AGATE_*` 环境变量**兼容策略**是**既定决策**（记录于 `docs/design-notes/design-rename-execution.md`：目录 `agate` 永久保留+ 基础设施层 `AGATE_*` 兼容），非待办 ⇒ 不另跟踪。|
| RM-AG0037 | ruff 检查合并强制（防第四次复发）：TAG0019(23 处)+TAG0020(12 处) 带 ruff 违规合并进 main，靠事后 PR #183 补修（35 处全清）；TAG0021 靠内部 P5 自抓 70 处回修——CI 已有 ruff job（protocol-tests.yml:106）但对 PR 合并非硬性。修复：①ruff job 设为 PR required check（分支保护）②可选：pre-merge 前强制 ruff 0 error gate；验收锚=新任务合并时 ruff 零违规无需事后补修 | done | TAG0019-21 全面分析（2026-08-22，合并后 main 实测 35 处错误）| TAG0022 | 2026-08-22 | 2026-08-22 |
| RM-AG0038 | 结构化层 M2 迁移闭环（RM-AG0022 剩余工作）：check-gate.py（主 Agent 每阶段总闸）实测仍 22 处 markdown/grep 解析、0 处 YAML；53 脚本大量 grep 残留——"权威源"目前是并行双源（YAML+md），未真正切换，双份维护漂移风险仍在（S-1~S-6 只防漂移不消灭 grep）。修复：check-gate.py 等核心脚本迁移到 rules/*.yaml（对齐已迁移的 gate_commands 族经 agate-md-field-get 模式）+ 迁移后 S-1~S-6 收紧为"YAML 权威、md 禁止承载可判定规则"；验收锚=check-gate.py 零 md 解析 + 全量测试绿 | done | TAG0019-21 全面分析（2026-08-22，实测）| TAG0022 | 2026-08-22 | 2026-08-22 |
| RM-AG0039 | judge 启用强制化（TAG0020 设计意图未完全实现）：P6 卡宣称"P6.5 judge 复核强制所有任务"，但 judge.enabled 由 P1 主 Agent 自写（state-machine.md:443），未启用则全链跳过（TAG0019/20 无 judge 块）——"与 P6 同不可裁"是软强制，残留半 self-authorization。修复：新任务机械强制——P1 gate 校验新任务必须 judge.enabled: true（缺失阻断或高优先 WARNING 升级），历史任务（机制前）维持跳过；验收锚=新任务 P1 不写 judge 即被拦 | done | TAG0019-21 全面分析（2026-08-22）| TAG0022 | 2026-08-22 | 2026-08-22 |
| RM-AG0040 | TAG0019 M3 实证收尾（RM-AG0031 只完成一半）：ceremony: thin 档从未实战——全仓无任何任务跑过 thin，成本下降目标（评审轮数 vs 真实发现数对比，TAG0018 基线）无实证数据；thin 档"跳过评审"是协议/提示词级行为，check-routing 只校验声明格式不校验执行。修复：下一个 low 风险任务真跑 thin 档并产出对比实证；收益不达预期则回滚 standard；验收锚=实证报告（thin 任务评审轮数/发现数 vs standard 基线）| done | TAG0019-21 全面分析（2026-08-22，全仓无 ceremony: thin 实战）| TAG0022 | 2026-08-22 | 2026-08-22 |
| RM-AG0041 | 环境假象测试根治（test_bdd_7/25）：测试依赖 basetemp 位置（git 仓库内/共享污染），TAG0020/21 各复现 2 次，仅登记 known-failures 未根治——反复出现有掩盖真实回归风险。修复：两测试改为探测 git 上下文/强制仓库外 basetemp（或按平台分支断言），使任意环境全绿；验收锚=任意 basetemp 位置下全量 pytest 0 失败 | done | TAG0019-21 全面分析（2026-08-22，known-failures.md + 多次复现）| TAG0022 | 2026-08-22 | 2026-08-22 |
| RM-AG0042 | 门槛失败事件强制记录 retries（重试上限防绕过）：复盘审计实证——TAG0019/20/21/22 四任务 .state.yaml retries 全为 {}，而 requirements-review 3 轮、plan-eng-review 1 轮 rejected、P5→P4 回退 3 次（TAG0019/21/22）、子代理空返回重派均真实发生且未记录。现状：check-state-transition.py 有重试上限机制（retries_over → PAUSED，L146-154）但**无任何检查强制'门槛失败事件必须记录进 retries'**——记录自选，不记录则 MAX_RETRY→PAUSED 被静默绕过，重试上限机制空转。修复：①gate 校验 retries 与门槛失败事件（评审 rejected/P5→P4 回退/子代理空返回）对应性——失败事件存在而 retries 为空 → 阻断或高优 WARNING ②P1/P2 卡明确评审被拒须写 retries；验收锚=新任务评审 rejected 后 retries 必有对应条目（对应性校验拦截空记录）| done | 复盘独立评审（2026-08-23，agate-workspace/reviews/retrospective-tag0019-21.md 问题 10/措施 9，四任务 .state.yaml 逐一核实）| TAG0023 | 2026-08-23 | 2026-08-25 |
| RM-AG0045 | 声明写时校验（formatter/schema 级，RM-0031 配套 + RM-0022 联动）：P1/P2 声明（ceremony/coupling_checklist/跳过风险/phases 等）写文件时即由 schema 校验，消灭 commit 时格式折返——TAG0019 实证：coupling_checklist 流式/半角冒号/源码数 6>5 均在 commit 才暴露，每轮折返一次 subagent 往返。修复=①声明 schema 校验接入写路径（生成器/编辑器/formatter 层）②错误信息给具体行+修复提示；验收锚=声明格式错误写入时即报、commit 折返归零 | done | TAG0019-21 复盘+风险分路由设计（2026-08-23，RM-0031 配套项）| TAG0023 | 2026-08-23 | 2026-08-25 |
| RM-AG0044 | 环境敏感测试集中治理（第三例 test_bdd_14）：2026-08-23 实证——docs-only PR #188 同 commit 双 CI run 一过一挂（push 事件过 / pull_request 事件 pytest ubuntu 挂：test_bdd_14_retreat_entry_present_no_warning，GATE DEBT WARNING 断言失败），重跑即过；本地 3/3 过。与 RM-0041（test_bdd_7/25 basetemp）同类不同根因（check-debt --retreat-coverage 的 git 环境敏感性：short SHA/runner 差异）。修复：①排查 check-debt.py --retreat-coverage 的 git 环境敏感点（short SHA 比较确定性）②建立环境敏感测试判定标准+集中清单+CI flaky 自动重跑机制；验收锚=test_bdd_14 连续 5 次 CI 稳定 + 环境敏感测试有集中治理清单 | done | 复盘后 CI 实证（2026-08-23，PR #188 双 run 对比 + 重跑）| TAG0023 | 2026-08-23 | 2026-08-25 |
| RM-AG0043 | P8 roadmap 回写 done 校验（记录闭环防复发）：复盘审计实证——RM-AG0032（独立 Judge）v0.59.0 已发布、PR #184 已合并，但 roadmap 至今无 done 行（现为 backlog/scheduled 残留），P8 gate（check-gate.py）**无任何 roadmap 回写 done 校验**。修复：①P8 gate 增加 roadmap 校验——关联 RM 条目状态必须为 done（按 task_id 反查）②补记 RM-AG0032 → done（历史数据修正）；验收锚=新任务 P8 后 roadmap RM 自动 done，无漏记 | done | 复盘独立评审（2026-08-23，agate-workspace/reviews/retrospective-tag0019-21.md 事实基线记录缺口 + roadmap 实测）| TAG0023 | 2026-08-23 | 2026-08-25 |
| RM-AG0046 | 维护性反模式 gate（P4/P6 代码质量复杂度机械校验）：设计文档已就绪（docs/design-notes/design-maintainability-gate.md，2026-08-25，源自 Cursor thermo-nuclear review 的 gate 化分析）——协议层定义反模式语义（God File 跨越 / Conditional Tangling / DRY 违反 / Fuzzy Boundary / Thin Abstraction / Sequential Coupling）+ 判定标准（diff 驱动、跨越≠超过、判定权在 gate），检测器由各项目按 gate_commands 自行实现（不绑定技术栈）；客观信号算分 + LLM 只解释不决定（联动 RM-AG0031 风险分路由模式）；反模式语义可进 rules/*.yaml（联动 RM-AG0022 结构化层）；验收锚=新增/修改代码出现可判定反模式时 P4/P6 gate 阻断或高优 WARNING | done | 用户提供 Cursor skill 分析（2026-08-25）；落地计划 v3：docs/design-notes/rm-ag0046-maintainability-gate-plan.md（2026-08-30 独立评审定稿，P4 挂载三重门槛）| TAG0026 | 2026-08-25 | 2026-08-30 |
| RM-AG0048 | agate-md-field-set 结构化字段写入工具（补 get 工具缺失的 set 面）：设计文档已就绪（docs/design-notes/design-md-field-set.md，2026-08-25，自审 2 轮通过，独立评审待环境恢复；**仅为参考输入，不作为 task 交付物**，执行中发现设计弊端按实际情况调整）——给 subagent 提供"写入即校验"的 CLI（key 从 schema 白名单限定、value 写入时校验、格式由工具生成），消灭手写 frontmatter 摩擦（P1-gate-diagnosis 实证）；核心设计=同源铁律（与 gate 共用 phases.yaml task_fields + 校验值域 + resolve-entry 版本链）+ 自描述（--list/--help/错误给合法值，判据"零协议知识 subagent 照提示填对"）+ 权限引导（角色/阶段/文件三维，明确非安全边界，防造假靠 gate 链）；两阶段落地（**一期**=完整写字段工具：标量+简单 list+gate_commands 正文块+证据字段拒绝端+跨文件提示，2026-08-25 拍板 Q1/Q2/D1；**二期**=证据字段自动写入/账本留痕/跨文件预检，需单独设计）；验收锚=design note §10 十一条 | done | 用户架构建议（2026-08-25 set/get 结构化填写讨论）| TAG0024 | 2026-08-25 | 2026-08-25 |
| RM-AG0049 | P4-review.md 产出声明对齐（协议文档自洽 NIT）：phases.yaml 的 P4 阶段 outputs 未列出 P4-review.md，但 check-gate.py gate_p4 实际要求其存在（P1/P2 的 review 文件在 outputs 有声明，P4 缺失造成"产出声明与 gate 要求"不对称）；修复=phases.yaml P4 outputs 补 `{file: P4-review.md, required: true, status_field: status}`，并核对 check-structure-consistency 是否需同步 | done | 2026-08-25 文件名约定审查（独立评审发现）| TAG0024 | 2026-08-25 | 2026-08-25 |
| RM-AG0050 | P6.5 定位表述统一（协议文档自洽 NIT）：phases.yaml 将 P6.5 列为独立阶段条目，state-machine.md 明确其为"挂载于 P6→P7 转移的强门槛子阶段，不是独立 phase 值"——两处对 P6.5 定位叙述不一致，易误导读者；修复=统一为"强门槛子阶段"口径（state-machine 为准），核对 check-gate/check-judge-verdict 消费端不受影响 | done | 2026-08-25 文件名约定审查（独立评审发现）| TAG0024 | 2026-08-25 | 2026-08-25 |
| RM-AG0051 | CHECK 7 版本漂移防线失效：protocol-tests.yml consistency job 浅克隆无 tag，`git describe --tags` 恒失败走 WARNING——版本漂移在 CI 零机械防线（v0.51.0 教训场景不再 FAIL，防线静默退化）+ 本地"未推送 tag 算最新 tag"假绿 | done | 一致性机制盘点（2026-08-25）| — | 2026-08-25 | 2026-08-25 |
| RM-AG0052 | CHANGELOG 破坏性变更 ↔ UPGRADING 章节对应性无自动检查：CHANGELOG 标"破坏性变更见 UPGRADING vN ②"但无 gate 校验章节存在性——v0.62.0 漏写 UPGRADING 章节实测溜过（发布清单第 3 步纯人工兜底）| done | 一致性机制盘点（2026-08-25）| — | 2026-08-25 | 2026-08-25 |
| RM-AG0053 | 双归零方法论引入失败处理闭环（PeekView 提案）：known-failures 补「复现证据 / 举一反三」列 + 归零检查单（方案 B：参考工具非强制 gate），统一 known-failures / DEBT / 复盘关闭标准；初评核验——复现证据=真缺口（直击 self-authored 防伪，LIMITATIONS 局限 3）、举一反三=缺追溯侧（预防侧 P0 已有同类/影响面预判）、管理归零=复盘归因分层已有（非空白）、「责任明确」改写为「归属明确」（反追责哲学）；方案 C（强制 gate）待 B 实践数据；提案全文见 `archived/design-notes-2026-09/return-to-zero-proposal.md` | done | PeekView 双归零提案（2026-08-28，https://peek.gsis.top/agate-return-to-zero-proposal/raw；本地副本 archived/design-notes-2026-09/return-to-zero-proposal.md）| hotfix-known-failures-template | 2026-08-28 | 2026-08-28 2026-10-10 **【已落地，triage】**：`known-failures-template.md` 新增**「复现证据」+「举一反三」两列**（前者=可重跑命令+关键输出，直击 self-authored 防伪；后者=同类扫描结论）与**「归零检查单」**（技术归零 4 项 + 管理归零 2 项 + 未闭合项登记，**参考工具非强制 gate**——方案 B）。「统一关闭标准」经核**三处均已有显式判据**：DEBT=`task_id`+`closed_at`（#426）/ 复盘=其模板 / known-failures=本检查单 ⇒ 不再另写跨登记簿说明（无人消费）。|
| RM-AG0054 | 编排语义统一落地（推进侧状态机 CLI）：推进决策从 orchestrator 临场判断改为查表推进——`agate next`/`agate advance` 推进侧 CLI（复用 check-state-transition.py + check-gate.py exit 三态 + phases.yaml 扩展 next/retreat 字段纳入 S-1/S-2 + agate-retreat-to.py 对接）；CLI 为 /loop 档位 C 可观测层（档位 C 推进强制走 agate next）；编排心智统一文档化（dispatch 五模式锚点 + 实现注记标记）；设计文档 v3b 三轮独立评审闭环（2026-09-02）：`docs/design-notes/design-orchestration-semantics.md` | done | 编排语义讨论 + 设计笔记三轮评审（2026-09-01/09-02）| TAG0027 | 2026-09-02 | 2026-09-03 |

| RM-AG0055 | subagent 存活可观测性与受控自主再派发：命令流日志机制（从平台会话记录外部获取活动信号——Claude Code JSONL / OpenCode SQLite / DSH JSONL.zstd，model 思考/输出/执行 tool 三类事件）机械检测两类卡死（调用冻结 = 未结束 call 超期 vs expected×2 复用 RM-AG0023 timeout_seconds + 兜底；活动冻结 = 无未结束 call 且无任何活动超期）+ 逻辑空转（同命令同结果签名重复）+ 截断排除；解析架构按适配器模式（统一 CommandRecord IR + 每平台一个适配器 + 检测引擎平台无关，新增平台只写适配器）；心跳文件生命周期定义；受控自主再派发（执行角色子派发权限下放，judge 类例外）；检测定位'证据+触发核查、不自动判死'；设计文档 v5（4 轮独立评审 + 三平台数据源实机验证闭环 2026-09-03）：`docs/design-notes/260903-design-subagent-liveness-and-self-dispatch/` | done | 用户实测观察（长尾 subagent 卡死 vs 正常无法区分，2026-09-01）+ 设计评审与实机验证闭环（2026-09-02/03）| TAG0028 | 2026-09-03 | 2026-09-03 |
| RM-AG0056 | 平台假设扫描器区分代码面与 fixture 数据面 + 阶段自查常驻（TAG0028 复盘机制缺口）：R2 规则（`(^&#124;[\s=(\'\"])python3([\s]&#124;$)`）静态扫描无法区分"测试代码里的命令调用"（应禁止裸 python3）与"fixture 模拟平台日志的数据面内容"（command 字段模拟真实日志本应含 `python3 -m pytest`）——cmdstream fixture 17 处裸 python3 被命中破坏 TAG0011 bdd-8「tests 树 0 命中」，P5 全量 pytest 红灯回 P4 fix3 才闭环；且扫描器不在 P3/P4 gate_commands 常驻面，回归到 P5 全量才暴露 | done | TAG0028 复盘（2026-09-03，retrospective.md §三 机制缺口 2） | TAG0029 | 2026-09-03 | 2026-09-04 |

| RM-AG0057 | 验收盲区机制补强批（TPV0095 跨项目复盘，peekview v0.22.0 交付后暴露 4 类问题查证）：①**测试副作用/环境还原 gate**——BDD 只有正向路径，创建型 E2E（建团队/条目）跑完不清理累积污染共享环境，P6 验收全 PASS 时环境尚干净、残留验收后才暴露（agate 卡 P3 只有测试前失败基线 capture-env-baseline，无测试后残留检查/清理钩子要求；peekview DEBT0008 实证）；②**P1 人工体验路径验收节**——排除 seed/数据改动时 BDD 全用 fixture 验收，"用户按文档 seed 后页面应有内容"成隐性无人验路径（peekview DEBT0009 实证：make debug-seed 后 Teams tab 空）；③**plan-design-review 形态驱动化 + 布局方案 ≥2 候选必审**——现状查证：形态适配机制（ui_render_shape：layout/render_component/temporal_effects 开放集合 → 维度选择 ui_ux_dimensions → 按形态 checklist → 可量化判据禁主观词）已在 P1 analyst/P2 architect/gate（_gate_p1_ui_shape）全链落地，但**评审角色文件 plan-design-review.md 未接到此形态体系**——它是固定 7 维评分（布局一致性/颜色/字体/组件各打分）+ 一行条件启用（渲染时序维度仅声明型启用），无"按受评任务声明的形态加载对应维度组"机制，评审者只读角色文件会拿布局维度评 Canvas 渲染任务或漏评；P2 候选≥2 现为架构级（candidate_count）不下沉 UI 布局层，"行 vs 卡"布局决策无候选权衡必审（TPV0095 实测 N 卡片堆叠过全部 44 BDD）。修复 = plan-design-review.md 改形态驱动评分（先读受评 ui_render_shape 再加载对应维度组评分细则）+ 每个启用维度要求布局方案 ≥2 候选 + 权衡（架构级 candidate_count 下沉 UI 布局层）+ 渲染组件型任务的评审 checklist 对接 architect 渲染正确性 checklist；④**视觉契约断言收录**——"dropdown ≥ trigger"类可量化协调性无 BDD 表达机制（vision-analyst 现为被动截图翻译，P6 无 DOM 度量断言要求），建议收录为可表达子集（E2E DOM 度量断言：宽度/高度/对齐/重叠/溢出可量化断言）+ P2 视觉 checklist/P6 指南提及，作为视觉质量的可表达子集 | done | TPV0095 复盘（2026-09-03，peekview team-visibility 交付后暴露层；RM-AG0021 跨项目反馈机制汇入）| TAG0030 | 2026-09-03 | 2026-09-04 |

| RM-AG0058 | 版本管理生命周期可用性 epic（2026-09-07 扩写整合：TAG0008 解析内核完整，生命周期外壳断裂）：① 入口断链——软链布局下按官方指引跑 agate-install 穿透软链，把 repo/ 与 vX.Y.Z worktree 静默建进源仓库 agate/ 内（2026-09-07 隔离 HOME 实测确认）；先删软链再装则 ~/.agate/scripts 不存在（install 不建根 scripts，工具在 repo/agate/scripts）→ README 入口命令 No such file——两条进入路径均死路；② 元仓库 gap——装出的版本目录 = agateon 整仓（协议在 agate/ 子目录），resolve 返回 vdir 而 gate 在 vdir/agate/scripts → 钉版本 commit 阻断（TAG0008 测试用根即协议模拟 repo，从未覆盖元仓库形态）；③ 无 update 入口——legacy 升级无指引、版本布局升级依赖断链入口。修复方向：install 软链检测 fail-closed + 迁移指引 + 装后建根 scripts；resolve 命中版本目录探测 vdir/agate 或 install 提升 agate/ 为版本根（P2 决策）；统一 update 指引。验收锚 = 隔离 HOME 全新安装 → 项目钉 .agate-version → hook gate 实跑可用（真实元仓库形态端到端） | done | 2026-09-03 实机验证（官方指引部署 v0.66.0+v0.67.0 失败复盘）+ 2026-09-07 生命周期分析 | TAG0032 | 2026-09-03 | 2026-09-07 |
| RM-AG0059 | 任务管理命令化（task management 全生命周期结构化/自动化/命令化——2026-09-03 立项侧纯手工实证：同天手工立项 TAG0029/30/31 踩 3 次表格 &#124; 坑）：现状断层——执行侧已 CLI 化（agate next/advance/dispatch/retreat，TAG0027/28 交付）但**管理侧零工具**（想法→roadmap→立项全手工）；.state.yaml 声称权威源但看板 8 列中 5 列（任务名称/优先级/依赖/创建/更新日期）不在其内，'可从 .state.yaml 重建 active-tasks'是假承诺（重建丢信息）→ 表格必须手编，越积越大（roadmap 56 条 46 条 done 历史）+ 格式摩擦不断（DEBT0019/BB-20：gate 按 &#124; 分列列数精确 9，RM 描述长文本塞格内天然冲突）。方向：① .state.yaml schema 扩元数据字段（title/priority/depends/created/updated/status 值域含 cancelled）成真权威源；② agate-idea（想法→提案）→ agate-rm（提案→RM 条目，YAML 存避免 &#124; 坑）→ agate-init（RM→task 立项：编号+P0-brief 骨架+.state.yaml 初始化+看板渲染+worktree 搭建）→ agate-board（从 .state.yaml 渲染 active-tasks/roadmap 表，消灭手编）；③ 历史/活跃分离（done 46 条移 archived，gate 按 task_id 查不受影响）；验收锚=立项 TAG00xx 全命令化（从 backlog 选 RM 一条命令生成 P0-brief+.state.yaml+看板登记+worktree），看板可再生（删 active-tasks 一条命令重建信息不丢） | backlog | 任务管理现状诊断（2026-09-03，roadmap/active-tasks 单文件增长+格式摩擦+立项手工复盘） | — | 2026-09-03 | 2026-09-03 |
| RM-AG0060 | 派发路由（配置驱动的跨 CLI/model 派发 + tmux 观测）epic——设计三件套：`docs/design-notes/design-dispatch-routing.md`（终版设计）、`docs/research/cross-platform-dispatch-mechanics.md`（三平台 CLI 调用/model 指定/子代理派发/返回识别/续接 客观机制调查，含 A1-A19 实测记录 + §10 落地前复核清单 + §11 未尽项状态）、`docs/reviews/review-dispatch-routing-external-20260908.md` 与 `-round2-` 两轮外部独立评审（FAIL→PASS，核心是"证据强度传递失真"已修）。动机=给角色隔离补模型维度、部分缓解 `LIMITATIONS.md` 局限 2（同源模型系统性盲区，现状 ADR-006 无解），顺带成本/档位/专业度匹配；不解决局限 3。两机制：① 新增项目级 `agate-workspace/dispatch-routing.yaml`（`routes:` + `tier_bindings:`，非协议本体、不受 SELF-GATE）+ 协议本体档位词表 `agate/rules/dispatch-tiers.yaml`（bulk/standard/deep 语义画像 + 出厂默认，改它走 SELF-GATE），按 `(phase,role)` 查表（tier + effort 两正交轴，或 candidates 直接值二选一）→ try-and-fall（无 probe：第一个动作即把真实 dispatch-context 派给首选候选→只在 launch_fail/infra_error/no_parseable_output 三类基础设施信号时逐级回落，收到任何 gate 能评产出即停）→ 全落空回落默认派发（终点恒为同平台同 model、不可配、等价未启用），cli 可为 native（同平台换 model：Claude Code Task 传 model、Codex spawn_agent 传 model+reasoning_effort、OpenCode 走命名 subagent 配置 agents.name.model——三平台"按次生效"均端到端实测）或另一个 CLI（起子进程，各有 -m + 权限绕过 flag，三平台均实测跑通 + Codex 沙箱对照）；新增 dispatch_route 事件与 gate_run 等同构、无差别留痕（呼应局限 3 "fallback 链太顺滑成回避出口"）；决策机械化落 CLI（优先扩 agate-dispatch.py，承接 RM-AG0054 查表推进方向，命令为新增非既有），子进程形式可端到端自动化。② CLI 子进程形式的 tmux 观测层（wrapper 自带退出倒计时改善 attach 端体验；WSL2+tmux3.4 全链路含真人 attach 实测，目标环境需复跑）。存活/卡死检测直接复用 RM-AG0055 命令流机制（Claude Code/OpenCode 适配器现成，缺一个 CodexAdapter 约一个文件）+ 子进程形式另有 wait(pid)/kill-0 更强信号；不自造超时（固定紧超时误杀长任务=违规处理）。架构沿用 RM-AG0046 模式层/检测器层分离。epic（Codex 接入已拆到 RM-AG0061 单独立）。剩下三块：a 配置路由核心 + native(Claude Code/OpenCode) / b 跨 CLI 子进程(spawn + --json 解析 + D2) / c tmux 观测层(可后置/可选、不通过可整体移除不影响 a/b)。**Codex 拆走后 a/b/c 重新评级掉到 medium 附近，可一个 task 内分 P4a/P4b/P4c 串行子批交付**（参照 RM-AG0058/0057 epic + 一个 task），也可再拆多个 TAG——P2 立项定。软点：b 的 `cli: codex` 子进程部分依赖 RM-AG0061（存活检测靠 CodexAdapter），可先发 claude-code/opencode 子进程；c 的 tmux 目标环境验证若任务环境与目标不同则停在"定稿 + 待落地验证"不阻塞 P8。建议排期 RM-AG0061 与 a 并行 → b → c。立项前待办见 design-note §7：确切 schema（tier + effort 两轴 / (phase,role) key）、dispatch_route 事件 + check-events 衔接、决策 CLI 落点、与五模式·自主再派发·单 Agent 模式(has_task_tool:false)的交互、OpenCode 旧 bug② + Codex spawn_agent 完整 schema 补直接实测、Codex API-key 账号 model 阵容自查、tmux 目标环境复跑。与 RM-AG0059（任务管理命令化，backlog）有 CLI 家族(agate-dispatch/推进侧 CLI)重叠，排期注意 | done | 用户需求（2026-09-08 会话：跨 CLI+model 派发 + tmux 观测）+ 跨 CLI 派发路由 v1→v5 与 角色-模型映射 v1→v2 两讨论线合并 + 两轮外部独立评审（FAIL→PASS）| TAG0034 | 2026-09-08 | 2026-09-10 |
| RM-AG0061 | Codex 命令流适配器 + 平台接入（RM-AG0055 §3.4.4 预留的"未来接 Codex/Cursor 只写一个适配器、检测引擎零改动"扩展点的落地 + RM-AG0060 派发路由 epic 的 b 块前置）。设计沿用 RM-AG0055 §3.4.4 适配器契约（`probe`/`list_sessions`/`read_commands` → `CommandRecord` IR），无需独立 design-note；机制事实见 `docs/research/cross-platform-dispatch-mechanics.md`（§1.2/§2/§3/§4.2/§5/§6/§7/§8/§9 + 附录 A4-A8/A12/A17-A19 的 Codex 实测记录）。交付：① `CodexAdapter` 加入 `agate/scripts/agate-cmdstream-adapters.py` 注册表——把 Codex 会话记录（`~/.codex/sessions/` 下 rollout JSONL + `spawn_agent` 子会话）解析为 `CommandRecord` IR；已知坑（2026-09-08 调查）——Codex 无数字 exit code（同 Claude Code/DSH 靠 `is_error`/文本前缀）、`spawn_agent` 子会话疑似 delegationDepth 式独立文件、`codex exec --json` 事件流（thread.started/item.completed/turn.started/turn.completed/turn.failed）可作实时源；检测引擎/阈值/其它适配器零改动。② `agate/platform-notes.md` Codex 章从"待补充"补完整——能力矩阵：非交互 `codex exec`、`-m/--model` 与 `-c model_reasoning_effort` 推理档、权限绕过 `--dangerously-bypass-approvals-and-sandbox` 与中间档 `-s`/`--approve-for-me`（`--full-auto`/`-a` 已弃）、`spawn_agent` 原生子派发按次可传 model+reasoning_effort、`--json` 结构化输出、`resume`；退出码不可靠须解析 `--json`；model 阵容随账号类型变（ChatGPT 账号 `codex exec -m` 只默认 model、`spawn_agent` 的 model 枚举 4 个；API-key 账号未核实）；`multi_agent` feature flag 撑 `spawn_agent`、命名有变更史。③ `agate/SETUP.md` Codex 小节：`npm i -g @openai/codex` + `codex login` + 自动化环境 flag。④ Codex fixture 单测（真实 session 片段解析）+ 真机验证清单（比照 RM-AG0055 三平台数据源验证严格度：`spawn_agent` 完整 schema 直接实测、API-key 账号 model 阵容、`spawn_agent` 嵌套深度、`~/.codex/sessions/` 格式确认）。触发 SELF-GATE（动 `agate/` 下脚本 + platform-notes + SETUP）。验收锚 = Codex 上派一个真实子代理 + `agate-cmdstream-detect.py` 能对 Codex 会话正确判"活着/卡住/空转"三态 | done | RM-AG0055 §3.4.4 预留扩展点 + RM-AG0060 b 块前置 + 2026-09-08 会话对 Codex CLI 的机制调查（已装 codex-cli 0.153.4、ChatGPT 登录、`codex exec`/`spawn_agent`/`--json` 端到端跑通）| TAG0033 | 2026-09-08 | 2026-09-09 |
| RM-AG0062 | gate 健壮性批（原「复盘机制补强批」；DEBT0037/0038/0040/0041 归并——TAG0030/0033/0034 复盘登记，2026-09-10 会话逐条评估：均需 SELF-GATE + 设计决策、非 chore，同簇 gate/check-script/test-infra 健壮性）。① DEBT0037（medium，protocol）check-gate.py _gate_p4 完整度判据「暂存区含非 md/yaml 代码文件」在「一个 phase 跨多个 commit」与「P5→P4 回退后修复 commit」两场景 exit 1，agate-next.py 据此拒绝推进→主 Agent 手动 _advance（TAG0033 P4→P5 两次实证）。方向：判据放宽为「本 phase 任一 commit 引入过代码 diff」（git log 扫 phase 起点..HEAD 非 md/yaml），或显式识别「回退后再推进」（.state.yaml retries[P4] 非空 + 已有 wf-P4 commit）；同类核查其它 phase 完整度判据是否共用「看暂存区」假设。② DEBT0038（medium，protocol）check-judge-verdict.py 信息隔离黑/白名单扫描 3 处假阳性：黑名单 p6-acceptance.md 子串命中 agate/phase-cards/P6-acceptance.md（阶段规格卡片非 verifier 自述）缺路径豁免；白名单不含角色定义文件路径（与「每个 dispatch-context 列角色文件」通用惯例冲突，P6.5 是唯一例外但派发模板/P6 卡未写明）；P6-evidence/ 目录白名单不认目录下裸文件名。落点 check-judge-verdict.py _check_blacklist/_check_whitelist + dispatch-protocol.md「Judge 信息隔离」节 + P6 卡。③ DEBT0040（medium，protocol）append-only 事件账本 gate-events.jsonl 写入测试无 tmp 隔离强制——单测真实调用 agate_common.append_event 写进仓库内 committed 账本（TAG0034 P6.5 judge 跑全量 pytest 污染 TAG0030/0032/0033 账本，git checkout 复原）；check-events.py 不校验「跑测前后账本零新增」。方向：test-designer.md/implementer.md 补硬规则（append_event 目标必须 tmp_path）+ CI 加 git diff --exit-code agate-workspace/tasks/*/gate-events.jsonl 兜底步 + 可选 append_event 检测 git 跟踪目标时 warn。④ DEBT0041（medium，protocol）agate-md-field-set 支持字段集与 check-p6-provenance.py 必备 frontmatter 字段集不同源——P3-test-cases.md 的 agent 字段落在缝里，P6→P7 被 exit 2 挡住。方向：定权威源 + 共享常量或一方读另一方。参照 TAG0023（RM-AG0042-45 机制校验补强批）/ TAG0031（DEBT 存量修复批）先例——一个 task 内分子批交付，P2 立项定拆法。**⚠ 范围收窄（2026-09-16 独立评审 + P0 立项确认）：TAG0035 实际只交付 ①DEBT0037 ②DEBT0038（子批A未知阶段fail-closed + 子批B三处数字序号假设一并归入①②的健壮性同簇范围）；③DEBT0040（CI workflow改动需用户许可）④DEBT0041（与TAG0036 tests_filter同字段族）已移出本批，仍在 tech-debt.md 保持 open，需另行立项或并入他批，不因本条 done 而视为已解决。** | done | TAG0030/0033/0034 复盘登记的 DEBT0037·0038·0040·0041（2026-09-10 会话评估归并 + **RM-AG0064 2026-09-16 并入**） | TAG0035 | 2026-09-10 | 2026-09-16 |
| RM-AG0063 | **MVWU（最小可验证工作单元）协议落地**：把既有 batch 实践升格为协议原语（四不变量 Boundary/Verification/Provenance/Composability + 最小契约 `batches[].tests_filter` + `P4-evidence/{batch}.log` + 字段预算 ≤5）——设计定稿见 `docs/design-notes/design-mvwu-protocol.md`；阶段 1 零协议内核改动（旁路声明 + 证据 + 不阻断 check）。**⚠ 范围收窄（2026-09-19，TAG0036 P8）：本条 `done` 仅指设计文档【阶段 1】交付（工具 + 采集能力 + 文档成文；Q1/Q3 样本待真实多批任务出现，未答）；阶段 2（批级 gate，触内核）与阶段 3（`E_pipeline` 弹性度量）未开工——前置为「Q1∧Q2 ≥90% 试点数据 + 提交粒度用户裁决」，均未满足，不因本条 done 而视为已解决。** | done | 编排模型演进分析（`docs/design-notes/design-orchestration-evolution-analysis.md` v6.2）+ 三轮外部评审；2026-09-16 用户确认入 roadmap | TAG0036 | 2026-09-16 | 2026-09-19 |
| RM-AG0064 | **【已并入 RM-AG0062】** gate 对未知阶段 fail-open：`check-gate.py` 的 `handlers.get(phase)` 返回 `None` 时 `exit 2`，而 exit 2 是 P0/P1/P2/P3/P5/P6/P8 的**通过码**——新增阶段若忘记注册 gate 函数会**静默通过**而非报错；应改为 fail-closed（未知阶段 → exit 1）并补回归测试 | cancelled | 编排模型演进分析 §5.3（2026-09-16 实测发现，与 DAG/MVWU 议题无关的独立缺陷） | — | 2026-09-16 | 2026-09-16 |
| RM-AG0065 | **数据契约一致性批**（DEBT0041——DEBT0040 已于 2026-09-29 closed；TAG0035 独立评审判定与「gate 判据健壮性」不同簇，遂移出）：① 事件账本 `gate-events.jsonl` 写入测试无 `tmp_path` 隔离强制（单测真实写仓库内 committed 账本，TAG0034 P6.5 judge 跑全量 pytest 污染历史账本）② `agate-md-field-set` 支持字段集与 `check-p6-provenance.py` 必备 frontmatter 字段集**不同源**（`P3-test-cases.md` 的 `agent` 字段落在缝里，P6→P7 被 exit 2 挡住） | done | TAG0035 独立评审（2026-09-16 移出项，复盘措施 3 闭环） | — | 2026-09-16 | 2026-09-16 **【2026-09-29 更正本条所含 DEBT0041 的现状】**：① 原称「P6→P7 被 exit 2 挡住」**已不成立**（`agate-next.py:258` `_P6_PROVENANCE_PASS=(0,2)` 现会推进，DEBT0045 批 PR #375 修复）；② 机制归属应为 `agate-md-field-set.py:309` 的 `writable = _writable_keys(...) - {"agent"}`——**对任何 basename 都刻意拒写 agent**（防伪造身份），非「字段集不同源」；③ **残留真实摩擦**：releaser 仍需手写 P3 的 agent frontmatter（closure_criteria 第 2 条未满足）。**DEBT0041 归本条承载**，故 2026-09-29 未另开 RM（避免三处登记同一条）。 2026-10-10 **【关单，triage】**：②（DEBT0041）**已关单**（2026-10-10：实测 P3 `agent` 可由 `agate-md-field-set` 写入 rc=0 + 新增回归用例）；① 台账隔离**纪律已文档化**（`test_events_ledger.py:16`「绝不写仓库内已提交账本」）且**全仓未检出**任何写真实仓库账本的测试 ⇒ 不为不存在的风险造无人消费的守护。|
| RM-AG0066 | **安装与多版本模型统一**（Release 发布 + 本体安装包 + 三路径结构统一 + 离线解析失效修复）：① 引入 GitHub Release（tag push 自动建，notes 取 CHANGELOG 段）+ 本体 tarball asset（**portable**，解压即用，无需 git）② 统一在线/离线/legacy 三条安装路径的**目录结构契约** ③ 修 **P0 离线安装解析失效**（pack 用 worktree 检出整仓 → `bundle/agate/agate/` 多一层嵌套 → `_protocol_root` 探测不到 scripts）④ ~~本体目录名可扩展~~（2026-09-19 删除——与 `design-rename-execution.md` §8.1「`agate/` 永久保留，不议 `core/`」冲突）⑤ 在线安装**只装本体**（现状 43M vs 本体 4.1M，冗余 91%）；**保留**「装任意历史 tag」能力（即 `repo/` 保留） | done | 用户 2026-09-19 提出（安装机制审计后续） | TAG0037 | 2026-09-19 | 2026-09-20 |
| RM-AG0067 | **MVWU 阶段 2：批级 gate**（RM-AG0063 阶段 1 的后续，**触协议内核**）：在 P4 批粒度上把 `check-mvwu.py` 的 verdict 接入 gate（设计依据 `docs/design-notes/design-mvwu-protocol.md` §7 阶段 2）。**前置（均未满足）**：① Q1（`tests_filter` 在多数批上稳定可执行）≥90% 的真实多批任务试点数据——TAG0036 只交付采集能力（`check-mvwu.py --observe`），Q1/Q3 未答；② **提交粒度决策由用户裁决**（合并 commit 保原子性 vs 逐批 commit 换 I1 可归属；实测 Q2 = 13%，原「≥90%」门槛已被证伪）；③ 触 `check-gate.py`，须走 SELF-GATE 与 TAG0035 fail-open 加固的同一约束。**不主动造样本、不回填历史任务** | backlog | TAG0036 P8（RM-AG0063 done 时另立承接项，防阶段 2 从规划层消失；2026-09-19 用户确认登记） | — | 2026-09-19 | 2026-09-19 |
| RM-AG0068 | **check 脚本与流程衔接健壮性批**（TAG0036 复盘登记的 DEBT0045 + DEBT0046，均问题明确、均触 SELF-GATE）：① **DEBT0045**（medium）`check-p6-provenance.py` 对『缺 agent 字段（协作规范，**不阻塞**）』返回 **exit 2**，而 `agate-next.py` 仅认 exit 0 推进 P6→P7 → **P6→P7 被一条自称"不阻塞"的警告卡住**，且 `agate-next` 只输出"验收异常"不指出真因；暂停落盘的占位 `P6-exit2-resolution.md` 易被批量 `git add` 带进提交（TAG0036 实测）② **DEBT0046**（medium）新增 `agate/scripts/check-*.py` **无登记面清单**（SG.6 断言 basename 须现于 consistency 文本 / CHECK 9 锚点或豁免 / CHECK 10 引用 / scripts README / tests 计数 / CHANGELOG / CONTEXT）→ 凡新增 check 脚本的任务必踩（TAG0036 M18 实测由绿转红），且 P1 同类扫描**凭推理判"不处理"**（P2 评审实测才发现） | done | TAG0036 复盘（DEBT0045/0046，2026-09-19） | — | 2026-09-19 **【2026-09-29 部分落地】**：① **DEBT0045 已修**（TAG0042-debt-batch，直改未走 P0-P8）——`agate-next.py::_p6_pass` 由 `rc == 0` 改为 `rc in (0, 2)`（按 `check-p6-provenance.py` README 既有契约 0=通过/1=审计失败/2=WARNING）；穷尽实测 5 种输入确认三类真失败**仍为 exit 1**（未放宽拦截）；同步 4 处仍写「provenance exit 0」的协议文档 + 加文档一致性守护。**该条债务已 closed**。② **DEBT0046 当时未做**（该批未触及「新增 check 脚本无登记面清单」）⇒ **该批结束时本条 RM 保持 backlog 不标 done**（避免用一半的完成度关闭整条）；**2026-09-29 TAG0043 批已补齐 DEBT0046**，故本条 RM **现已 done**。 **【2026-09-29 零散债务续做清单 → 已由逐条实测复核取代】**（旧分档清单曾把 DEBT0049 列为「需小设计」、把 DEBT0032 列为「收尾即可」，实测证明两条判断都不准：DEBT0049 的 criteria 是**触发条件而非可交付物**（已按观察项归档 closed），DEBT0032 两条 criteria **均已满足**（已 closed）。**故该分档清单已作废**，不保留以避免两处权威）：剩余 open 债务的**逐条实测结论**见同表 **RM-AG0082–RM-AG0092**（每条含实测复现的命令级证据与锚定判据）；**旧分档里「按标题猜」的做法已明确禁止**——本批实测发现标题与实体多有不符（如 DEBT0014 标题像「协议层未防护」而实现早已修好、DEBT0032 标题含「误判假暂停」而修复在另一条债里）。 | 2026-09-29 |
| RM-AG0069 | **`install.sh` 重跑时更新已存在的 `repo/`**（升级自举缺口，RM-AG0066/TAG0037 P2 §13 backlog 建议）：`install.sh` 遇 `repo/` 已存在时不更新，≤v0.72 用户用旧安装器升级到 v0.73.0 会装出旧整仓形态（仅文档说明"两步升级"，见 `agate/UPGRADING.md` `### v0.73.0` 第 7 条）。拟做：`repo/` 已存在时先 `git pull --ff-only`（失败降级为 WARNING、不阻断、不改写本地历史），使重跑 `install.sh` 即可获得最新安装器；相关联 backlog：`_sync_root_scripts` 条件同步（钉老版本时不回退根 `scripts/`，eng m-5）。**触 SELF-GATE（`install.sh`）**；P2 主 Agent 裁定本任务不做（超出 P0 范围锁定） | done | TAG0037 P8（P2 [SCOPE+] 裁定 / P2 §13 backlog 建议，2026-09-20） | hotfix-install-repo-update | 2026-09-20 |2026-10-10 **【已修】**：`install.sh` 的 `repo/` 已存在分支新增 `git pull --ff-only`（失败降级 WARNING、不阻断、不改写本地历史）⇒ 重跑 install.sh 即取最新安装器；回归用例 `test_install_sh.py::test_rm_ag0069_rerun_updates_existing_repo`（更新生效 + ff 失败仍 rc=0）；`UPGRADING` v0.73.0 第 7 条同步更新。⚠️ 关联 backlog「`_sync_root_scripts` 条件同步」**不属本条**，仍待办 |
| RM-AG0070 | **`agate-install.py latest` 从 Release asset 取包**（RM-AG0066 拟议模型第 2 项，TAG0037 P1 已声明不属本任务）：v0.73.0 起 Release 已含本体 tarball + 离线包 + `SHA256SUMS`，但在线升级仍是 `repo/` 克隆 + `agate_package` 从 tag 构建；本条让 `latest` 改为下载 Release 本体 asset 并核对 `SHA256SUMS`（`SHA256SUMS` 只防损坏、不认证发布者），**保留** `repo/` 以支持"装任意历史 tag"（用户 2026-09-19 已定取舍 #2）。需先定：无网络/Release 缺失时回退到 `repo/` 路径的语义、与 `--adopt` 的关系 | backlog | TAG0037 P8（RM-AG0066 拟议模型第 2 项，2026-09-20） | — | 2026-09-20 | 2026-09-20 |
| RM-AG0071 | ⚠️ **本条诊断已被大幅更正——请先读末尾〔2026-09-29 重大复核更正〕再读开头**；**协议「声明层与控制层」脱节（效率根因 1：比例阀全链失效）**：TPV0099 实证——**24 行产品代码**走了满 8 阶段、**26 次派发**、**18h36m 墙钟**、**3.5M 输出 token**、**19.4 agent-hours（44 个会话）**。**本次逐条实测的核心发现（比初稿「thin 一处失效」更根本）**：协议有 6 个比例/裁剪旋钮，**除 1 个外全部是「声明 + gate 校验 但无任何消费」**——校验通过后行为零变化。逐个实测（「消费方」= 会使行为改变的读取点）：① `ceremony: thin`：4 处散文（`WORKFLOW.md:242` / `state-machine.md:407-408` / `CONTEXT.md:29` / `UPGRADING.md:811`）声称「薄化 P2/P4 的 LLM 评审」，但 **9 张阶段卡 + C8 映射表 + 全部 gate/推进脚本零消费**（实测 count=0）；编排者实际读的 P2/P4 卡**从不提 thin**。② `{key}_timeout_seconds`：`UPGRADING.md:838` 自陈「**无运行时消费方**」，实测运行时消费方 count=0。TPV0099 老实声明了 10 个（含 `P5_e2e_timeout_seconds: 900`），零效果。③ `phases:` 裁剪：gate 侧 `check-pruning.py` 校验声明合法性（P3 需 low / P7 需 ≤5 源文件 + coupling_checklist / P8 需 internal_only），但**推进侧 `agate-next.py` 从不读任务的 `phases` 声明**（对 `P1-requirements` 的引用 count=0）——它只读 `phases.yaml` 每阶段的固定 `next` 链，gate 也不按声明早退。④ `internal_only`（P8 裁剪的法定条件）：`check-gate.py` 消费 count=0。**实测反证**：peekview `T053` 声明 `internal_only: true` + `internal_only_reason`（校验通过、`phases` 不含 P8）→ **仍产出 `P8-release.md`**。⑤ `design_trivial` / `follows_existing_pattern`：**唯一真接线者**——`check-gate.py:865` 把 gate_p2 的 `candidate_count` 下限 2→1；但它只放宽「写几个候选方案」，**不减任何评审或阶段**。⑥ `risk_level`：经 C8 评审映射消费（agent 层，非脚本）——**只有升级行（high/full），无降级行**。**结论**：比例只能升不能降。〔**2026-09-29 复核 —— 必须与下文并读**：原结论「**全链失效**」**夸大**。实测 peekview 60 个声明了 `phases:` 的任务中，**48 次「声明跳过」只有 3 次被违反（P2/P3/P6 各 0，P7 1/21，P8 2/9）** ⇒ **约定实际被遵守约 94%**，机制是 P1 卡**文档化**了裁剪、编排 agent 读卡后按声明跳过——**靠约定生效，不靠脚本**。⚠️ **该测量的已知混淆**：peekview 的 `P1-requirements.md` git 历史被一次性迁移压平（每文件仅 1 个提交），**无法排除 `phases:` 为事后倒填** ⇒ 94% 是**指示性**而非已证。故准确说法是：**脚本不强制、约定在遵守、缺口只在边缘**（实测缺口：声明不含 P8 却产出 `P8-release.md` 2 例 / 声明不含 P7 却产出 1 例）。〕**方向（已按实测重写）**：① **把声明层接到控制层**——对 5 个惰性旋钮逐个裁决「**接线 or 删除**」（保留无消费字段 = 假承诺）② C8 映射表补**降级行**（与 thin / 裁剪真正联动）③ 风险算分 `score_task()` 改任务属性（现唯一数据源 `git diff --cached` → **tier 取决于何时提问而非任务属性**；同一 TPV0099 现在跑得 `tier: thin`，P1 时不可复现）④ 定义「何时全套面板才正当」。**与既有 done 条目的关系（防误读为重复）**：本条**不重复** RM-AG0031/0040，而是指出其结论**未落地**——RM-AG0031 声称「thin 档跳过 LLM 评审」并标 `done`，实测该行为**在机制层不存在**；RM-AG0040（M3 实证收尾）标 `done` 但自陈「实证依赖外部薄任务出现、本 task 内无法自证」，交付的是**计划**。两条的 `done` 在本项上**不可作为「已实现」的依据**。验收锚=5 个惰性旋钮**逐个有明确裁决**（接线：有可观测行为变化；删除：字段与校验一并移除、无残留声称）+ `ceremony: thin` 或 `phases` 裁剪实测**减少派发数/阶段数**（可数）+ C8 存在降级行且被消费 + `score_task()` 对同一任务在 P1 与 P8 **返回同值**（含回归用例）+ 协议中不再存在「无消费的声明字段」（可机械扫描）。**（效率 epic 根因 1；须与 RM-AG0074 同做——无度量即盲改；本条为 RM-AG0079 的前置）** **【2026-09-29 重大复核更正 —— 本条原诊断有两处失真，务必并读】****更正 A：`phases:` 的一致性检查早已存在，而且是阻断性的。** `check-pruning.py` 的 **P2.9** 段（「实际实现：对比 P1 phases 声明与文件系统中的产出文件」）**已经在做**本条要求的「声明层接控制层」——它 glob `P{phase}-*.md`，发现产出未声明阶段即报「裁剪声明与执行不一致（…），但 P1 无 `override:` 字段」并 **exit 1**，且**已有测试**（`test_p2_9a*`）。我原写「gate 也不按声明早退」属**范围混淆**：gate **确实不早退**（不按声明跳过阶段），但它**确实检测不一致并阻断**——这是两件事。**更正 B：本条的「实测反证（T053）」用错了例子。** 实测 `T053` 含 `override: P8 pruned (internal_only, …)` —— 那正是**设计好的逃生口**，不是机制失效。真正**无 override** 的 `T021`/`T032` **确被 exit 1 拦住**（实测输出：`裁剪声明与执行不一致（P8:P8-progress.md P8:P8-release.md ）`、`裁剪声明与执行不一致（P7:P7-consistency.md ）`）。**更正 C：「除 1 个外全部无消费」不成立**——6 个旋钮里**至少 3 个有真实 gate 消费方**：`phases:`（check-pruning P2.9，阻断）、`internal_only`（`check-pruning.py` 5 处，裁剪 P8 的法定条件）、`ceremony`（`check-routing.py` 校验 thin 四要素 + fail-closed）。原写的「`check-gate.py` 消费 count=0」技术上为真但**误导**（暗示全仓无消费）。**⇒ 收敛后仍然成立的真实缺口（本条剩余范围）**：① **`ceremony: thin` 被校验但不再减任何东西**（C8 映射表无 thin 行——我实测确认；9 张阶段卡零消费）⇒ **「薄化」是空承诺**；② `{key}_timeout_seconds` 无运行时消费方（`UPGRADING.md:838` 自陈）；③ `design_trivial` / `follows_existing_pattern` 仅放宽 `candidate_count` 下限 2→1，不减评审/阶段；④ `risk_level` 只有升级行、无降级行；⑤ `score_task()` 数据源 `git diff --cached` ⇒ tier 取决于**何时提问**而非任务属性。**方法教训（本批实证）**：我**差一步就新增一个与 P2.9 重复的检查**（已写好 4 条测试），且我写的断言是 `exit 0 不阻断` —— 那会**破坏现有的正确阻断行为**。**先核实「是否已有实现」再动手**；本条自身的「反证」也因未核 `override` 而失真。另：本轮核实中我**又一次**用 `head -6` 截断输出，把 P2.9 那一行藏掉了（同一错误第三次），改用完整输出后立刻看到。 **——2026-09-29 复核后的范围收敛（重要）**：既然约定已生效 ~94%、真实缺口只在边缘，则**不应**为此把 5 个旋钮接进 `agate-next.py`（那是**改动状态机**，本仓最高风险面，收益仅约 2.5% 的阶段决策）。收敛为三件低风险事：① **gate 侧强制，不碰推进逻辑**——`phases:` 声明与实际产物的偏差（如声明不含 P8 却有 `P8-release.md`、`internal_only: true` 却产出 P8）在 `check-gate.py` 侧检出并告警/阻断；② **删假承诺**——`{key}_timeout_seconds` 等**运行时确无消费方**的字段，**接线或删除，不留**（保留无消费字段比没有该字段更糟）；③ **`score_task()` 确定性**——同一任务在 P1 与 P8 返回同值（现数据源 `git diff --cached` ⇒ tier 取决于**何时提问**，P1 时不可复现）。**C8 降级行须想清薄什么**：薄**评审**是错的（本仓独立评审每次均发现真错误），该薄的是**阶段/产物**。触 SELF-GATE| scheduled | TPV0099 复盘 + 会话日志量化 + 6 旋钮逐条实测（2026-09-29） | TAG0038 | 2026-09-29 | 2026-09-29 |
| RM-AG0072 | **评审面板重放与产物体量（效率根因 2）**：① **面板重放**——任一修订使该产出**全部 approved 立即失效** → 整面板重派（TPV0099 P2 = 4 角色 × 2 轮 = **8 份派发上下文 / 305 kB (298 KiB)**〔复核更正：原文 320KB，实测 8 份合计 305,155 B〕，仅为一轮定点修订），并产生**逆向激励**：主 Agent 在 orchestrator-log 明确记录为省一轮评审而**故意不修两处已知措辞缺陷**（"为两处措辞级非阻塞项付这个代价不成比例"）——机制在奖励"带已知缺陷发货"，正是它自己批判的债务制造模式。方向：定点修订只重审受影响面（增量评审 + 变更范围证据），非整面板重放。② **产物体量无上限**——24 行代码 → 19 BDD + 735 行 / 82KB 设计 + 29KB 评审，评审者须读完 82KB 才能产出评审；token 成本由产物体量驱动而体量无任何约束（无"最小充分产物"原则、无大小上限）。与 RM-AG0071 同属效率 epic；验收锚=一次定点修订触发的**重审评审数 < 面板规模**（可数）+ 协议存在可判定的「最小充分产物」判据或体积指引，且被 P2/P4 卡与评审角色引用。**（效率 epic 根因 2）——2026-09-29 复核：本条与 RM-AG0073 的修订项是同一件事的两面，且实测证明它是效率 epic 的最大杠杆**：TPV0099 全部 26 份上下文中 **10 份（42% 字节）是 `-revN` 重发**；而任一修订触发整面板重派 ⇒ **重发 = 多跑完整评审生成**（generation 占时间 67%，上下文只影响 TTFT 22%）。**故建议本条与 RM-AG0073 的修订项合并为同一批交付**（同一条机制：定点修订只重审受影响面 + 只给增量）。 | scheduled | TPV0099 复盘 + 派发上下文实测（2026-09-29） | TAG0040 | 2026-09-29 | 2026-09-29 |
| RM-AG0073 | **派发上下文供给治理（效率根因 3：不多不少）**：TPV0099 实测 26 份派发上下文 / 678KB（字符计）——① **AGATE_CARD 块被逐文件重复注入**——【**2026-09-29 复核更正**：原文写「60%（251KB）」，实测 **36%（245KB）**；其中**同卡片重复注入（第 2..N 次）182KB = 27%** 属纯浪费。单文件 **0–14.4KB、平均 9.4KB**（原文「4-15KB」）。另有 **42%（287KB）是 `-revN` 修订整份重发**——原文未计此项，而它比卡片重复更贵（见下）】，而注入是机械的 `agate-inject-card.py`，无按需裁剪；② **纪律双重承载**——`assets/templates/dispatch-prompt.md`（18.6KB）已有「环境隔离」「命令超时兜底」「任务粒度兜底」等通用节，而 26 份 per-task 上下文里仍有重申〔**2026-09-29 二次更正（第一次更正本身也错）**：原文 16/15/13 **未排除卡片块**（卡片内含纪律文本，会污染计数）；我第一次更正写「环境隔离/纪律 13/26」**又复现不出**——最可能是我把 flaky 的 13 误抄给了上一项。**逐模式实测（已排除卡片块）**：`环境隔离` **10/26**、`纪律` **17/26**、`环境.*?纪律`（邻近词组）**17/26**、`探针&#124;落位` **15/26**、`flaky` **13/26**。**⚠️ 该指标本身脆弱**：同一语义换个正则就变 10/13/15/16/17/21 ⇒ **不应引用单一数字**，只能作为「存在重复」的定性证据〕 → 同一约束两处维护、逐轮重复；③ **修订轮全量复述**——rev1 与初稿字符级重合仅 **6-12%**（即每轮几乎整篇重写，P2 architect rev1 自撰部分反而从 8.7KB 涨到 12.1KB），而实际新增信息量远小于篇幅。方向：卡片改为**按需引用 + 决策相关摘录**（子代理本有文件读权限）、纪律单一来源不在 per-task 上下文复述、修订轮只给增量规格。验收锚=单位派发的自撰上下文体积与"该轮实际决策所需"之比、以及"同一约束在几处维护"。**与既有 `done` 条目的边界**：RM-AG0016（subagent 派发编排机制）交付的是**派发数量与拆分**侧的规则（工作量评估 + 五模式 + 并行上限 3），本条治理的是**单份上下文的信息供给**（要什么/不要什么/怎么复用），两者互补不重叠；验收锚=卡片注入占派发上下文字节比 **≤20%**（TPV0099 基线 **36%**，纯重复部分 **27%**；可脚本量测——脚本见 RM-AG0074 的度量工具，勿再手抄数字）+ 同一通用约束**只在 1 处维护**（全文检索计数）+ 修订轮派发上下文只承载**增量规格**（不整篇复述）。**（效率 epic 根因 3）——2026-09-29 复核后的轻重判断**：本条真正的杠杆是 **`-revN` 修订整份重发（42% 字节 / 10 份派发）**，而非卡片重复（27% 且是 input 侧）。理由：时间构成是 **generation 67%**、上下文只影响 TTFT 22% ⇒ **重发一次 = 多跑一次完整评审生成**（被乘上去的 generation），而卡片重复只多几 KB input。故优先级应高于卡片瘦身：**修订发增量（只给前次结论 + 变更产物 + 未变部分的指针）优先于卡片按需引用**。 | scheduled | TPV0099 派发上下文实测（2026-09-29） | TAG0040 | 2026-09-29 | 2026-09-29 |
| RM-AG0074 | **效率与收益可观测性（无度量则无法发现退化）**：TPV0099 的 18h36m / 3.5M token **在所有机器可读表面上不可见**——`.state.yaml` 的 `history` 只有 `ts` 无 duration；无任何脚本统计阶段耗时（`agate-summary.py` 不报时间）；无 token / 步数 / 派发数账本；`{key}_timeout_seconds` 声明了 10 个但 `UPGRADING.md:838` 自陈"**无运行时消费方**"。三项补齐：① **耗时与规模核算**——阶段 entry→exit duration + token + 派发数写入账本并进 summary（让"这次比上次慢多少"无需人工解压会话日志）；② **M3 收益指标落地**——P1 卡已定义「评审轮数 / 真实发现数 / TAG0018 基线 / 不达标回滚 standard」但标注"机制文档**供提取**"而**无提取方**，故"要不要薄化 / 回滚"的决策永不可执行（联动 RM-AG0071）；③ **judge 预算实测**——`check-judge-verdict.py` 只在账本已有 `budget_exhausted` 事件时交叉校验，**从不测量**实际 token / 时间，TPV0099 judge 写"未触发上限"而**无任何数字**（属"验证声明需要被验证"同族）；验收锚=`agate-summary.py` 输出**阶段耗时 + 派发数 + token**（对既有任务可回溯）+ M3 四要素有落盘字段**与提取方**（不再是「供提取」的孤儿条款）+ judge verdict 的预算字段含**实测数字**而非自述。**（效率 epic；与 RM-AG0071 互为前提）** **【2026-09-29 部分落地 + ① 前提实测不成立】**：派发成本度量已交付——`agate/scripts/agate-dispatch-cost.py`（+11 条测试）现可复核「份数 / 总字节 / `-revN` 整份重发占比 / AGATE_CARD 占比 / 卡片纯重复占比」，对 TPV0099 精确复现基线（26 份 / 678 KiB / rev 42% / 卡片 36% / 纯重复 27%）。**但 ① 的耗时部分前提不成立**：实测 TPV0099 的 `.state.yaml::history` **只有 7 条、缺 P3/P4/P5/P6/P7**（且部分 ts 为整点值、疑人工填写）⇒ **阶段耗时不可靠可算**。故工具按「拒绝编造」原则报 `duration_available: false` + 原因，而非用残缺时间戳算假数。**量化（两仓 79 个有派发上下文的任务实测）**：账本完整到**可算耗时**的仅 **9 个（11%）**，**70 个（89%）因 `history` 的 completed 条目未覆盖任务出现阶段而不可算** ⇒ ① 的耗时一面**数据基础普遍缺失**。（自查发现并修掉本工具一个 bug：P0 在账本里是 `created` 而非 `completed`，覆盖判据若只认 `completed`，则耗时**永远**不可算——那会把结论夸大成「从不工作」；修后实测 9/79。）**⇒ ① 的耗时一面需要先让账本**（`write_state_yaml` / 阶段转移）**真正记录每个阶段的 entry/exit**，这属本条的实质工作，未做。② M3 指标提取方、③ judge 预算实测仍待做。 | scheduled | TPV0099 复盘（2026-09-29） | TAG0038 | 2026-09-29 | 2026-09-29 2026-10-11 **【① 的 summary 面已落地，前提更正】**：RM 原注「① 耗时一面**须先让账本记全阶段 entry/exit**，未做」**已由 TAG0050 A3 落地**（hook `2h.1c` 每次 phase 变更写 `state_transition`，含 PAUSED/READY/DONE；本仓实测 **22/43** 个任务有该事件）⇒ 本条剩的是「**读它**」。本轮：`agate-dispatch-cost.py::measure_duration` **优先账本**（防改写 + 随 git 版本化；账本不足才回退 `.state.yaml::history`，不编造）；`agate-summary.py` 新增**效率度量节**（可算耗时 18/43；按耗时列前 N 的「任务/耗时/派发份数/上下文 KiB」）。**token / 步数明确标注不可得**（harness 不报，不猜）。**② M3 指标提取方、③ judge 预算实测仍待做**。|
| RM-AG0075 | **受限 harness 下的临时产物与长驻服务生命周期设计**：DSH 等 harness 默认 workspace-write——**工作区外（含 `/tmp`）不可写**，agent 只能在会话工作区内落临时产物。agateon 现状只有零散平台提示（`assets/templates/dsh/SKILL.md` 平台注意 1「协议本体只读、Errno 30」、2「`/tmp` 只读，pytest 用 `--basetemp`」），**没有协议级的临时产物约定**——目录名、VCS 忽略、测试收集面排除、清理时点全无，导致每个项目各自发明且反复踩坑：TPV0099 的 `.agate-tmp/` 涨到 76MB 且含 **10 个明文 token/cookie** 而**未被 `.gitignore` 覆盖**（`make bump-version` 的 `git add -A` 会 stage 158 条、凭证入 git 历史不可逆，见 RM-AG0077）；并行评审写入 `frontend-v3/.agate-tsprobe/*.spec.ts` 被 vitest 默认收集面扫入、把基线从 110 抬到 115 并**静默推翻**另一评审刚作出的"不影响基线"结论；architect 在 `src/` 留 `__typeprobe_zenkey.ts`。方向：定义 canonical 临时工作目录（工作区内、强制被忽略、排除出测试收集面、P8/READY 有清理点与清单）+ 探针文件名不得命中测试收集模式 + 交付 `.gitignore` 模板预置。**另**：长驻后台服务的**跨调用生命周期**同属此类——DSH 下服务存活跟随"起它的那条调用"，TPV0099 因此 4-5 次掉线（托底 job 7200→14400→28800→43200s 逐次加长仍被跨越），TPV0098 P0 亦将此列为关键约束；agateon 无设计，靠项目各自摸索。**与既有 `done` 条目的边界（防误读为重复）**：RM-AG0023 第 5 项「环境准备职责边界（谁负责启动/维护/关停 debug 环境）」已并入 RM-AG0014（均 `done`）——那两条解决的是"**谁负责声明/准备**"（协议层职责归属）与 `verification_env` 的**字段定义**；本条要解决的是"**harness 让进程活不过发起它的那次调用**"这一**平台生命周期事实**及其应对（托底 job、跨调用姿势、清理时点），是**不同的层**，RM-AG0014/0023 的机制无法覆盖。触 SELF-GATE（平台文档 + 模板）；验收锚=协议定义 canonical 临时目录（**名称 + 强制忽略 + 排除出测试收集面 + 清理时点**四者可机械校验）+ 交付 `.gitignore` 模板预置 + 长驻服务跨调用姿势在平台文档中**有成文做法且被判据引用**。**（平台卫生；与 RM-AG0023/RM-AG0014 是不同层，见正文边界）** **[2026-09-29 落地，直改未走 P0-P8 流程]**：① **canonical 临时产物目录 = `<项目根>/.agate-tmp/`**（四项约定；**②③ 由 `check-gate.py P8` 机械校验，① 是常量，④ 由 P8 卡收尾检查单承载**：名称固定 / `git check-ignore -q` 强制忽略 / 文件**不得**匹配测试收集模式 / 清理时点=P8-READY）；权威节 = `platform-notes.md`「受限 harness 通用约束」（**面向所有受限 harness，不止 DSH**）。② **交付忽略片段模板** `assets/templates/gitignore-fragment.txt`；③ **`check-gate.py P8` 新增 WARNING**（目录存在却未被忽略——直指「`git add -A` 把明文凭证提交、入历史不可逆」这一实测风险），remedy 指向真实存在的模板（有自洽性测试防悬空指针）；④ **与 P4 卡「基础设施隔离」的关系已澄清为两层不冲突**：批内产出/证据 → `tasks/{Txxx}/P4-implementation/{pkg}/`，探针/scratch → `.agate-tmp/`。⑤ **长驻服务**：在 platform-notes 成文「存活跟随发起调用」事实（DSH 回收整个进程树，`&`/`nohup`/`setsid` 均不保活）+ **反模式「加长 `sleep` 托底」**（实测逐次加长 7200→43200s 仍被跨越 4 次）+ **四步可移植做法**（单一责任方 / 每次使用前探活 / 掉线即重启 / job kill 即清理）；P5 卡「环境准备职责边界」已加指针使平台事实**被判据引用**。| done | TPV0099 复盘 + TPV0098 P0-brief + 用户澄清（2026-09-29） | TAG0041 | 2026-09-29 **⑥ 评审后更正（务必与上文并读）**：① P8 检查**原按调用方 CWD 定位仓库** → 评审端到端复现出**假阳性 + 跨仓库漏检**（CWD 在别的仓库时，本任务仓库的真实凭证风险被静默放过），且违反**同一函数内 80 行前**的 DEBT0020「仓库根锚定」→ 已改 `cwd=task_dir` + 绝对路径 `check-ignore`；② 「`/tmp` 只读」**论据错误**——实为**可写但 per-call tmpfs（跨调用不可见）**，已补 DSH 源码机制出处（`roots.ts::writableRoots()` / `profiles.ts` 的 `--tmpfs /tmp`）+ 本机跨调用实测（结论不变、论据更正）；③ 约定 ④ 的承载方（P8 **收尾检查单**）与 RM-AG0077⑤ 承诺的「提交前暂存面审查」原先**均未落地**（声称有、实际无）→ 已在 P8 卡补齐；④ `AGATE_TMP_DIR=''` 会退化为扫描整个仓库 → 已用 `or` 兜底。 | 2026-09-29 |
| RM-AG0076 | **DSH agent-team 与 agateon 机制的定位冲突（用户裁定：不用 agent-team，用 agateon 自身机制）**：DSH 的 agent-team 组合包提供一等公民 `spawn_teammate` / `send_message` / `list_agents` / `wait_agent` 以及 `team_task_create` 等四个 team 任务板工具（teammate = 可续跑的具名子代理 + **共享任务板 + CAS 版本**），与 agateon 的概念模型不对付——agateon 的权威源是 `.state.yaml` + 阶段卡 + gate / 事件账本（**文件即真相、门槛即判定**），编排者按卡派发一次性角色子代理；agent-team 引入**第二个任务板**与**自主续跑的队友**，与"单一作者、阶段受门禁约束、证据落盘可审计"直接竞争。agateon 现状对该组合包**零覆盖**（`grep -rni 'agent-team' agate/` 空），而本机 profile 已挂该 bundle，实测编排会话里 `subagent` / `subagent_fork` 与 team 工具**同时可见**（bundle 的 `tool-subagent disabled: true` 未生效）。方向：① `platform-notes.md` DSH 章 + `assets/templates/dsh/SKILL.md` 显式写明 agateon 会话**不使用 agent-team** 及理由（避免编排者选错工具面）② 给出接入时**收敛工具面**的做法（使 agateon preset 会话只暴露 subagent / workflow 面）③ 排查 bundle 与 preset 的 disable 冲突是否可解。触 SELF-GATE（平台文档）；验收锚=`platform-notes.md` DSH 章与 `assets/templates/dsh/SKILL.md` **均显式声明不使用 agent-team 及理由** + agateon 会话工具面**收敛结果可复现**（bundle `disabled` 与 preset 的冲突有结论）。**（平台定位）** **[2026-09-29 落地，直改；⚠️ 本条原论证有误，已更正]**：**原写**「本机 profile 已挂该 bundle、实测 `subagent` 与 team 工具**同时可见**、bundle 的 `disabled` 未生效」——**该前提经核实为假**：① 本机 profile（`~/.dsh/profiles/web/package.json`）的 `dsh.profile.bundles` = `@deepseek-ai/dsh-base` + `@deepseek-ai/dsh-web-app`，**未含** agent-team；② 上游 README 原文写明该包「随 dsh 安装提供，**默认关闭**」，且**启用后普通 subagent 委派会被禁用** ⇒ 它是**替换式而非叠加式**，「两套工具同时可见」在设计中**不会发生**。**更正后的落地**：`platform-notes.md` DSH 章 + `assets/templates/dsh/SKILL.md` 平台注意第 7 条**显式声明 agateon 会话不要启用该组合包**，理由用**逐行可核**的硬证据：组合包声明禁用的四个 id（`tool-subagent` / `-control` / `-fork` / `-list-agents`）**与 `agent.cordis.yml` 派发组授权的四行完全相同**（`diff` 实测一致）⇒ 启用后 preset 工具映射**整体失效**；另加概念冲突（第二个协调基质 vs `.state.yaml` 单一权威）+ agateon 已有等价能力（`workflow`/`ralph`/`goal`）+ **自查判据**（看 `dsh.profile.bundles`）。**评审更正（2026-09-29）**：① 「启用后 preset 工具映射**整体失效**」**与上游 README「已知限制」原文冲突**（原文：*「Web 预设仍可在预设作用域挂载 continuable Subagent 控件；**顶层组合包不会替换这些注册**」*）⇒ 实际后果是「**两套委派面并存**」；本仓**两次写错**（先「同时可见」、后「整体失效」）均已留痕，并要求文档显式承载上游原文（有测试守护）。② 「**无机制可写」的结论被推翻**——`agate-setup.py` 完全未读 `dsh.profile.bundles`，已落成**可执行检测**（接入时读该字段，命中即打**不阻断**的冲突告警）。③ 原「不实现工具面收敛」**保留**（bundle 默认关闭、启用即替换，无叠加态需收敛）——但保护从「纯声明」升级为「声明 + 检测」。（bundle 默认关闭，且启用即替换，不存在需要收敛的叠加态），故本条交付为**定位声明 + 可核查证**，不做无消费方的机制。| done | 用户裁定 + 会话实测（2026-09-29） | TAG0041 | 2026-09-29 | 2026-09-29 |
| RM-AG0077 | **校验器真空通过与三处已复现缺陷批**：① **系统性真空通过**——`agate/scripts/` 23 个 `check-*.py` 中 **13 个**含"空条件 → exit/return 0"跳过分支（**AST 精确实测**：`if not X` / `len(X) == 0` 且该分支**首动作**即退出 0），其中 **11 个在该分支不输出任何原因**（check-changelog / check-debt / check-frontmatter / check-gate / check-maintainability / check-mvwu / check-p6-provenance / check-pruning / check-routing / check-scope-resolved / check-state-transition）。**⚠️ 本数字系更正后值**：登记初稿曾写"20 个 / 8 个不输出"，那是用宽松 `grep`（只要求同文件内并存"否定条件"与"exit 0"，不要求同一分支）得出的**高估**；改 AST 后为 **13 / 11**，并抽验 `check-state-transition.py:240-241`、`check-debt.py:76-77` 确认命中为真（二者确为空条件静默 exit 0）→ **"跳过"与"通过"在退出码上不可区分**，exit 0 承载两种互斥语义；TPV0099 实证被误读一次（主 Agent 把 `check-scope-resolved.py` 的 exit 0 引为"SCOPE+ 已闭环"证据，被 P7 reviewer 用四状态矩阵推翻）。② **peekview DEBT0015** `check-scope-resolved.py`：`SCOPE_PLUS_RE` 只匹配行首 `[SCOPE+]`，粗体 `**[SCOPE+]**`（常见写法）与引用 `> [SCOPE+]` **均不命中** → `scope_found` 空 → `sys.exit(0)` 早退（HEAD 实测复现）；且 `check-gate.py` **根本不调用它**（`grep -c` = 0），真实调用方 `pre-commit-gate.py:439` 还带 `if gate_exit != 1` 前置 → **P7 gate 通过 ≠ SCOPE+ 被校验过**。③ **peekview DEBT0016** `check-p6-provenance.py` 剥离 frontmatter 用 `---` 逐对配对，**奇数个 `---` 时末个吞掉其后至 EOF**（HEAD 实测：14 行输入 → 3 行输出）→ 同一违规放被吞区间 exit 0（漏检）、放存活区间 exit 1（检出），**判定位置依赖、非确定性**。④ **peekview DEBT0014** 内置 `assets/formatters/vitest.sh` 用 `OUTPUT` **环境变量**传全量测试输出，超 `MAX_ARG_STRLEN` → HEAD 实测 1.5MB 触发 `[Errno 7] Argument list too long`、formatter exit 126 → 回退 raw_output 命中 `check-tdd-red.py` 的 A 类分支 → **误判假红灯**，且 `ci-gate-backstop.py:183` 对 `tdd_exit == 1` 判 **FAIL**（本仓任何前端任务 CI 都会误判）。改法均已被证据锁定（早退分支输出显式跳过原因 + 正则放宽 + 纳入 gate P7；只剥离顶部第一对 `---` 并在未闭合时告警；formatter 改经临时文件传输出）。⑤ **bump-version 暂存面防护需拆两半归属**——`make bump-version` 是**项目自有** target（agateon 无 Makefile、无该模板），其 `git add -A` 属项目侧；**agateon 侧**应做的是 P8 卡补"提交前暂存面审查"要求 + 交付 `.gitignore` 模板预置常见 agent 临时目录（`find agate -name '.gitignore*'` 现为空）。⑥ **同一族缺陷也在 gate 自身**——`check-gate.py::_check_roadmap_done`（RM-AG0043）对列数 ≠ 9 的行**整行 continue 跳过**（BDD-20 设计如此），而"无匹配行 → 返回 None → 不误拦"（BDD-6）→ **某任务的 RM 行只要含字面竖线字符（表格分隔符）就会对 done 反查隐形**，P8 静默通过；实测既有表格中 **RM-AG0056（11 列）、RM-AG0059（12 列）已处于该隐形状态**，且反斜杠转义对 `split` **无效**（转义只对人读有意义）；验收锚=23 个 `check-*.py` 的跳过分支**均输出显式跳过原因**（「跳过」与「通过」在输出上可区分）+ `SCOPE_PLUS_RE` 覆盖粗体/引用形态或早退有提示 + `check-scope-resolved` 纳入 gate P7（或有明确调用关系说明）+ provenance 只剥离顶部第一对 `---` 且未闭合时告警 + vitest formatter 经临时文件传输出（**≥1.5MB 输入实测 exit 0**）+ `_check_roadmap_done` 对列数异常行**告警而非静默跳过**。**（正确性，非提速）** **[2026-09-29 落地，直改未走 P0-P8 流程]**：① 子批 D 完成——**6 个 formatter 全部**是「env 传输出」形态（不止被报告的 vitest.sh）：5 个改「临时文件 + `python3 - "$TMP"`」、`generic-exit-only.sh`（不读输出）改为丢弃无用 export；**CLI 契约不变**（野外存在任务级 formatter，改契约会打断它们）。② **连带发现并修复 2 个下游缺陷**（修好 E2BIG 后输出才第一次真正到达 python，才暴露出来）：(a) **5 处 `.*(?:X).*` 正则二次方退化**——实测 32KB 单行 2.1s、2× 尺寸 4× 耗时，1.8MB 外推约 1.8 小时；改逐行扫描（与 MULTILINE「整行匹配」语义等价），实测 1.6MB 单行 5250s→0.031s。(b) `run_test_with_formatter` **调 formatter 未设 timeout** → 挂起即 gate 永久卡死；加有界超时（`AGATE_FORMATTER_TIMEOUT` 可覆盖，默认 120s），超时走**既有** `_fallback_json` 路径。③ 子批 A 完成——**16 处 / 11 个脚本**的 CLI 级静默跳过加 `GATE SKIP: <脚本>: <原因>`，exit code 不变。**⚠️ 覆盖面系两轮才补齐**：首轮只改 6 个脚本 10 处，独立评审指出与自设验收锚「跳过分支**均**输出显式原因」冲突 ⇒ 改用**统一探测**（空任务目录 = 所有校验对象缺席）重扫全部 `check-*.py`，又发现 6 处逃逸站点（`check-frontmatter` / `check-p6-evidence` / **`check-p6-provenance`（位于 P6→P7 推进路径上，无 P6 文件时 exit 0 零输出）** / `check-pruning` / `check-routing`（P1 缺失分支，与已改的 ceremony 分支是两处）/ `check-state-yaml`）→ 已补齐。**另 3 处静默为有意例外**（非漏改，已在测试文件末尾注明理由）：`check-debt`（BDD-10 明文契约）、`check-platform-assumptions`（对存在的空目录扫描 0 文件属正确通过，目标不存在时有 FATAL 输出）、`check-retrospective`（advisory 型，只产出建议、非门槛）。**一处例外**：`check-debt.py` FILE 模式保持静默（BDD-10 明文契约「无文件 → exit 0 无输出」）——已在测试中**显式记录为例外**（而非因测试红了改测试）。④ 子批 C 完成——只剥离顶部第一对 `---`（无闭合对则不剥离并告警）。**爆炸半径实测**：706 个存量 dispatch-context 中 11 个含奇数 `---`，修复后**新增命中 0**。⑤ 子批 E 完成——`_check_roadmap_done` 对列数异常行**告警而非静默**，且只报行号、**不回显错位 cell**（守住 BDD-20「错位行不产生取值」）。⑥ 子批 F（RM-AG0080）完成——`known_risks` 改用 `_grep_after`（与 `env_constraints` 同口径）+ 取不到时告警。⑦ **子批 B 不改（结论保留，但论证经评审更正）**：原论证基于**最宽变体**（行内任意位置命中 `[SCOPE+]`）——命中 27 个任务、抽样 3/3 全是误报（散文提及 / 明确否定 / 测试日志），据此判「净价值为负」。**独立评审指出该论证不覆盖窄变体**，实测确认：**窄变体（行首 + 可选 `**`/`>` 包裹）delta 仅 1**，且那唯一新增命中 `TAG0021-structured-layer` 是**真实 SCOPE+ 引用**（P4 评审中讨论 `[SCOPE+]` 处置合规性）。**真正的阻碍在另一侧**：该任务的标记写作 `` `[SCOPE_RESOLVED: ...]` ``（**反引号包裹**，行首非 `[`），而 `SCOPE_RESOLVED_RE`（`^\s*-?\s*\[SCOPE_RESOLVED`）**同样匹配不上** ⇒ **单侧放宽 `SCOPE_PLUS_RE` 会造成 TAG0021 假红**（有 SCOPE+ 却查不到对应标记）。⇒ 正确修法是**双侧协同**（`SCOPE_PLUS_RE` 与 `SCOPE_RESOLVED_RE` 同时覆盖常见包裹形态）**或**改为读取 frontmatter 的 `scope_resolved` 机读字段（P1 卡已有该字段）；**两方案都需设计决策 + 全量存量对账**（放宽后可能改变既有任务 P7 判定），故本批**登记遗留、不改**——保留现行行首判据。其「漏检」面已由子批 A 的显式跳过声明部分覆盖。**[2026-10-01 hotfix 落地，直改；本条 ⑦ 的「登记遗留、不改」已被其后继完成]**：`check-scope-resolved.py` 的 `SCOPE_PLUS_RE` 放宽为认「列表符 / 引用块 / 粗体」包裹形态（`^\s*(?:[-*+]\s*)?(?:>\s*)?(?:\*\*&#124;__)?\[SCOPE\+\]`），`SCOPE_RESOLVED_RE` **双侧同步**放宽并另加反引号——实测载荷点是**反引号**（TAG0021 的 `P1-requirements.md:231` 首字节为 `` ` ``），单侧放宽会造成该任务假红。同类面 `check-retrospective.py` 的 `SCOPE_PLUS_RE` 同步（两处判据相反即缺陷，由 `test_sc_14` 以 14 个探针输入做行为等价守护）。**存量对账**：41 任务 通过 8→9 / 跳过 33→32 / **失败 0→0**（`TAG0021` 由「跳过」变为真正校验通过，即该检查第一次覆盖它）。**刻意保留的未覆盖面（如实登记，非遗漏）**：① 标题形态 `## N. [SCOPE+] …` **不覆盖**——纳入会新增 **4** 个任务转红（`TAG0012`/`TAG0014`/`TAG0023`/`TAG0025`，行首 + 可选 `N.` 编号口径），且标题多为「容器」（正文是否定），区分「容器标题 vs 声明标题」是判断类问题；代价 = `TAG0004` 的真声明仍未被覆盖（`TAG0008` **不是**真声明——其标题下正文为「无」，属容器标题；此处已更正初版的错误名单）。② 行首反引号 `` - `[SCOPE+]` `` **不覆盖**——纳入会新增 5 个任务转红，其中仅 `TAG0004` 为真声明、其余为引述/否定（信噪比 1:4）。**同批更正**：本条 ② 曾写「`pre-commit-gate.py:439` 的 `if gate_exit != 1` 是漏洞」——经复核**不成立**，该前置是**合法短路**（`gate_exit == 1` 时 `:554-557` 最终 `sys.exit(1)`，commit 必被阻断）；真实缺口仅是「未接进 `check-gate.py`」，是否接入需独立设计决策。设计记录与独立评审见 `docs/design-notes/design-scope-plus-declaration-form.md` + `docs/reviews/agate-alignment-review-2026-10-01-scope-plus-form.md`。⑧ 逐字节护栏 `test_tag0034_zero_change.py::test_bdd_39` **同 commit 刷新基线**，沿用 TAG0035 先例（`6d765a1` 同 commit 改 `check-gate.py` + 刷新基线文件）。| done | TPV0099 逐条 HEAD 复现（2026-09-29） | TAG0039 | 2026-09-29 | 2026-09-29 |
| RM-AG0078 | **protocol 类债务上游回流通道机械化 + 跨登记簿编号来源标注**：TPV0099 在**项目**登记簿留下 4 条 `category: protocol` 债务（peekview DEBT0014/0015/0016/0017），**一条都没到过能修它们的那一层**——agateon 自身登记簿实测：`check-scope-resolved` **0 命中**、`MAX_ARG_STRLEN` / `vitest.sh` **0 命中**、`check-p6-provenance` 9 处命中但**无一处**是奇数 `---` 吞尾那个 bug。回流通路 `agate-feedback.py` 是**草稿生成器**（其 docstring 明写"**不存在任何自动触发该脚本的钩子 / CI / 定时任务**…只产出待人工提交的内容"），实跑可产出结构化 JSON + Markdown 但**无投递**；且 `category: protocol` 在模板里只是**一个枚举值**，无任何"该上报到哪"的约定。另：**跨登记簿编号撞车无对账**——peekview 与 agateon 的 DEBT0013-DEBT0017 **完全不相交**（并置阅读时同一编号指不同事物），TPV0099 复盘自己提过"两处各加一行来源标注"但未做。方向：① 把"项目登记簿中的 protocol 类条目"在 `agate-summary.py` / `--list` 报出（至少让滞留可见）② `category: protocol` 条目带**上游登记簿指引**或稳定锚（如脚本路径 + 行号指纹）③ 跨登记簿编号强制来源标注；验收锚=项目登记簿中 `category: protocol` 条目在 `agate-summary.py` 或 `--list` **可见** + protocol 条目带**上游锚**（脚本路径 + 行号指纹）+ 跨登记簿同号条目的**来源标注可机械检查**。**（流程）** | scheduled | TPV0099 复盘 + agateon 登记簿实测（2026-09-29） | TAG0038 | 2026-09-29 | 2026-09-29 |
| RM-AG0080 | **P0-brief 四字段的书写格式与消费方不一致 → P0→P1 上下文注入长期为空**：`agate-extract-context.py:104-110` 按**行首 YAML 键**读取（`^task:` / `^known_risks:` / `^env_constraints:`），而实际先例（`TAG0037`）用 markdown 标题书写（`## task` / `### known_risks`）→ 实测 `agate-extract-context.py P1 agate-workspace/tasks/TAG0037-install-package-model` **只输出「### P0-brief 关键字段」空标题、零字段**。**同类第二面**：`_grep` 对 `known_risks:` 只回带键行本身（不回带其后列表），故即便格式正确，该字段仍是空的——应改用 `_grep_after`（`env_constraints` 已正确使用）。**与 RM-AG0077 同族**（声明/约定与消费方脱节），故并入 TAG0039。已实证可修：本次 TAG0038-0041 的 P0-brief 按卡内 YAML 块书写，实测注入能取到 `task` 与 `env_constraints`（后者含 debug_env 等）。验收锚=`agate-extract-context.py P1 <任一任务>` 能取到**非空**的 `task` / `known_risks` / `env_constraints` 三字段（`known_risks` 须回带列表而非仅键行）+ 该格式要求在 P0 卡或模板中写明（当前卡只给 YAML 块形态、未说明与标题形态的关系）。 **[2026-09-29 落地]** 同批：`_grep_after` 取回跨行列表 + 无行首键时告警（历史先例 TAG0037 注入长期为空且零提示）。| done | TPV0099 复盘核实 + 立项写作实测（2026-09-29） | TAG0039 | 2026-09-29 | 2026-09-29 |
| RM-AG0079 | **协议缺「轻量改动通道」（⚠️ 优先级已按实测下调；应在 RM-AG0071 之后做）**：**agateon 仓库自己有一条 hotfix 通道**（`AGENTS.md:17-40`：改动面 单一主题 + 不产生阶段产出 + 可快速验证（**2026-10-03 更正**：文件数不再作为条件；**2026-10-09 更正**：触发 SELF-GATE 只带来独立评审义务、不构成立项义务）→ **不开 worktree、不建任务目录**，仅仍走 PR），但**协议本体零等价物**——在 `agate/`（含 phase-cards、rules、state-machine）检索「hotfix / 轻量改动 / 快速通道 / 一次性修复」**全部零命中**。后果不对称：**维护 agateon 的人**改 2 行文案可走轻量通道，**使用 agateon 的项目**改 2 行文案**必须走满 P1-P6**（P2/P4/P5/P6 在 `check-pruning.py` 中是**硬不可裁**）。**⚠️ 本条初稿称「建议最高优先、比 RM-AG0071 更根本」，经实测已下调**：① **可服务人群很小**——对 peekview **72 个有产品改动的任务**实测分布：**≤3 行仅 1/72（1.4%）**、≤20 行 2/72（2.8%）、≤100 行 8/72（11.1%）、>400 行 **54/72（59.3%）**。② **TPV0099 自己不合格**——它 8 文件 / 1354 行 / 3 新增文件，且**新增了公开 URL 契约 + 新用户可见行为 + 3 个 P0 用户锁定决策**，**本就该走需求与设计**；把它当作「该被旁路」的例子是**初稿的误读**。③ **可能与前置重复**——一旦 RM-AG0071 把 `phases:` 裁剪真正接线，「小任务裁到 P1+P4+P5+P6」即可达同类效果，**未必需要第二条通道**；故**先修接线，再判断是否仍需新通道**。**判据维度也须更正**：**不能用行数**（TPV0099 只有 24 行产品代码却新增了接口）——应为「**无新增行为 / 无新增接口契约 + 可指认现有回归覆盖**」，且 **fail-closed 回退全流程**。**已有可行性先例**：① agateon 自身 hotfix 通道（4 条判据 + 典型/不适用清单 + 仍受 PR 约束）是现成样板；② 协议**已有尺寸判据先例**——`WORKFLOW.md:249-250` 的 P3 可跳过情形②「极小改动（≤3 行）且 P1 能明确指出哪条现有回归测试已覆盖」，即「按规模降级」**已被接受**，只是**未从 P3 推广**，且 P1/P2 卡反而写死「不可裁剪」。验收锚=判据成立的改动**不产生 P1-P6 全链产物**（端到端实测一条）+ 判据不成立时 **fail-closed 回全流程**（有回归用例）+ 与 `ceremony: thin` / `phases:` 裁剪的关系在协议中**显式定义**（三者不混淆）+ 判据**不含纯行数**（须含新增行为/接口维度）。触 SELF-GATE（协议本体 + 状态机） | backlog | TPV0099 复盘 + 查漏 + 72 任务实测（2026-09-29） | — | 2026-09-29 | 2026-09-29 |
| RM-AG0081 | **评审角色无写保护 + 受限 harness 下 scratch 目录不可跨调用 → 评审者一次误操作丢弃了被评审的改动集（2026-09-29 实证）**：SELF-GATE 的评审 subagent 在验证 DEBT0040 ③ 时，其首次 scratch 操作假定了 `/tmp/<dir>` 跨 bash 调用保留——本机 `/tmp` 实为**逐调用 tmpfs**（`bwrapProfileArgs --tmpfs /tmp`），目录落空后它改在**仓库内**执行 `git checkout -- .`，**丢弃了尚未提交的改动集**并产生一个游离提交（message `ign`，随后被 reset，未上分支）。主 Agent 核验：HEAD 未偏离、游离提交不在任何分支，但**恢复不完整**——事故发生在其 diff 捕获**之后**的 3 处文档改动被一并丢弃，已重做。**两个独立缺口**：① **评审角色无「只读」约束**——`assets/review-roles/*.md` 未禁止破坏性 git 命令（`checkout --` / `reset --hard` / `clean`），而评审天然要跑验证、易生 scratch；② **受限 harness 的 scratch 语义未写进评审角色**——`platform-notes.md` 已记录「`/tmp` 为逐调用 tmpfs」（RM-AG0075），但**只写给执行角色**，评审角色未继承该约定，故踩了同一个坑。方向：① 在通用评审角色（`review.md` 及 SELF-GATE 专用的 `protocol-alignment-review.md`）加硬规则：**评审期间禁止任何写仓/破坏性 git 命令**，需要 scratch 时用 `git worktree`（仓外目录）或把「建目录→操作→清理」放进**同一次** bash 调用；② 把「受限 harness scratch 语义」从执行角色**提升为全角色公共约束**；③ 若有「被评审产物的冻结机制」（artifact freeze / 独立评审 worktree）可根治「评审读到不断变化的树」这一**长期未解**的流程缺口（见多份既往评审的同类声明）。验收锚=评审角色文件含**只读/禁破坏性命令**条文 + 含 scratch 目录正确用法（跨调用不保留的显式告诫）+ 有一条机械判据断言该条文存在（防未来编辑丢失）+ 与 `platform-notes.md` 的 scratch 约束**互相指针、不各写一份**。触 SELF-GATE（`agate/assets/review-roles/*.md` + `agate/*.md`） | done | SELF-GATE 评审事故（DEBT0040 ③ 批，2026-09-29）+ 主 Agent 核验 | — | 2026-09-29 | 2026-09-29 **【2026-09-29 落地，TAG0045 直改】**：① 共享派发模板 `assets/templates/dispatch-prompt.md`「Review 角色特别指令」节新增**只读纪律**（点名禁 `git checkout -- .`/`restore`/`reset`/`stash`/`clean`/`add`/`commit`；scratch 须仓外 `git worktree` 或**同一次 bash 调用**内建/用/清；失败须如实上报，不得"修好"仓库）；② 出事故的 `assets/review-roles/protocol-alignment-review.md` 同步加同款条文并讲清「被评审改动集可能尚未提交」；③ `platform-notes.md`「受限 harness 通用约束」新增**约定 5「跨调用不保留 ⇒ 建/用/清必须同一次调用」**（含事故实例与三个正确做法），并在节首声明**适用全部角色含评审**（初版只写执行角色的缺口已补）。**机械守护**：`test_protocol_alignment_review.py::test_sg_9a/9b/9c`（3 条，断言条文**内容**而非"有只读二字"）；**负向控制**：移除 3 处条文 → 3 条全红，还原即绿。相关：`AGENTS.md` 工具纪律细化「grep/rg 截断不得用于**判断**」（同批另一复犯教训）。 |
| RM-AG0082 | **`agate-feedback.py` 匿名化正则过宽**（DEBT0008）：`ABS_PATH_RE` 的正则用 `(?:[A-Za-z]:&#92;&#124;/)` 匹配盘符或斜杠开头的 token ⇒ 把**中文散文里的斜杠分隔词**当绝对路径脱敏——实测 `/执行层面`、`/P2`、`/或` 均命中。修法：加边界约束（要求路径结构特征）或改更严格检测；锚=中文分隔符不再误判 + 真实绝对路径判据不退化（既有 BDD-18 全绿）+ 新增回归用例 | done | DEBT 逐条实测复核（2026-09-29） | hotfix-batchB-H2 | 2026-09-29 | 2026-10-09 **【批 B/H2 已修】**：PR #422（merge `1aca419b`）——SELF-GATE 多轮独立评审；新增回归用例（含外部工作区场景）；全量 pytest 2895+ passed + consistency 0 ERROR |
| RM-AG0083 | **`env_constraints` 的 UI/dist 类约束无执行落点**（DEBT0015③）：实测 `check-gate.py` 对 `env_constraints` **零引用**，仅靠 P4 卡片一句提醒（`P4-implementation.md:57`）⇒ TQC0001 那类「声明了 deploy 却从未执行、用户双击 exe 报缺 DLL」仍会复发。①②④ 已满足（语义边界已文档化于 `P2-design.md:207`（2026-10-09 更正行号；边界节已移至 :207-211） + `architect.md:159`）；锚=UI 任务 P4 后 dist 类产物有机械校验或明确执行点 + 一次真实 UI 任务实证「不靠人工提醒」 | backlog | DEBT 逐条实测复核（2026-09-29） | — | 2026-09-29 | 2026-09-29 |
| RM-AG0084 | **两处设备路径推导绕过 `resolve_workspace()`**（DEBT0028）：`check-retrospective.py:74`、`agate-render-dispatch-prompt.py:191` 仍用 `dirname(dirname(task_dir))` **硬编码标准两级嵌套**，而 `agate_common.resolve_workspace()` 支持 `.agate.env` 的 `AGATE_WORKSPACE=` 与 `AGATE_TASKS_DIR` 覆盖 ⇒ 项目自定义工作区布局时**读错 debt/roadmap**。锚=两处改调 `resolve_workspace`（不再本地推导）+ 非标准嵌套回归用例 | done | DEBT 逐条实测复核（2026-09-29） | hotfix-batchB-H2 | 2026-09-29 | 2026-10-09 **【批 B/H2 已修】**：PR #422（merge `1aca419b`）——SELF-GATE 多轮独立评审；新增回归用例（含外部工作区场景）；全量 pytest 2895+ passed + consistency 0 ERROR |
| RM-AG0085 | **gate_p2 骨架声明判定是子串匹配（阻断性）**（DEBT0029）：`check-gate.py:940` 用 `"## 骨架声明" not in text` ⇒ 散文里提及该字样即被当作「标题已存在」，**且此处触发 return 1 阻断**（风险高于同源的 DEBT0017）。锚=改整行/标题级正则 + 「散文提及但非标题行」不被误判的回归用例 | done | DEBT 逐条实测复核（2026-09-29） | TAG0050 | 2026-09-29 | 2026-10-09 **【实测复核确认已修】**：由 TAG0050 批 G3（`3b0bd755`）改为标题级正则 `^#{1,6}\s*骨架声明\s*$` + 回归用例 `test_bdd_69_skeleton_prose_not_treated_as_heading`（2026-10-09 实测：`check-gate.py:1112-1114` 已是标题级，BDD-69 实跑 passed）；**原为回写滞后，非缺陷仍在** |
| RM-AG0087 | **P1 frontmatter `phases` 与正文裁剪声明无机械一致性校验**（DEBT0031）：实测 `check-gate.py` 无相关检查 ⇒ 声明与实际裁剪可**静默不一致**。锚=check-gate P1 加机械一致性校验（先加失败测试确认红）+ 新测试覆盖 | done | DEBT 逐条实测复核（2026-09-29） | hotfix-batchA2-0113 | 2026-09-29 | 2026-10-09 **【已满足，批 A2 复核】**：机械校验**已存在**且是**硬检**——`check-pruning.py` 的「非 legacy 恒检」：`set(phases) ∪ set(pruned.phase) == 快照 phase_universe` 且不相交，不一致 ⇒ ERROR/exit 1（代码注释/`scripts/README.md`/BDD-70 三处一致归属本条）。⚠️ **锚点更正**：本条原锚 `check-gate`，实际落地在 **check-pruning**（同一 P1 gate 路径）。⚠️ **本轮自我更正**：初稿曾把实现说成 `_reconcile_p1_fields` 的 WARNING 对账——**错**（该对账抓不到本条的原始缺陷「phases 漏写 P2」，实测 0 mismatches；硬检抓得到 rc=1）。⚠️ **BDD-70 原为假绿灯**（跑 `check-gate.py`、只断 rc≠0，真实 rc=1 来自 judge.enabled 缺失）⇒ 已改为**直接跑 `check-pruning.py`** + 断言具体缺陷消息（「阶段全集」+ 缺失项）。DEBT0031 同步关单。⚠️ **标题里的「（DEBT0031）」**系登记时把两者当作同一缺陷；2026-10-09 复核确认**机制不同**（本条=硬检 ERROR；DEBT0031=对账 WARNING），故标题保留为历史指针、实质结论以本条注为准 |
| RM-AG0088 | **`check-debt.py` 未挂任何 gate/CI，且 closed 证据判定是子串启发式**（DEBT0033）：实测 `check-gate.py` / `pre-commit-gate.py` / `.github/workflows/` / `rules/*.yaml` 对 check-debt **全 0 命中** ⇒ 债务 schema 与 closed 准入只能手工跑；且 `agate-debt-check.py:147` 用 `re.search(r"P[56]", ev)` 子串判定 ⇒ 正文出现 `P5`/`P6` 即可过关（非显式字段校验）。锚=挂 P8 或 CI + 改显式字段校验 + 新测试 | done | DEBT 逐条实测复核（2026-09-29） | hotfix-batchB-H5 | 2026-09-29 | 2026-10-09 **【批 B/H5 已修】**：`check-debt.py` 挂入 `pre-commit-gate.py`（暂存 `tech-debt.md` 时校验，exit 1 阻断）；closed 判据由「evidence 含 `P[56]` 子串」改为「含 task_id + `closed_at`」（迁移 2 条存量条目）；回归用例 + 全量 pytest/consistency 0 ERROR |
| RM-AG0090 | **`_gate_p2_dispatch_plan` 解析失败静默放行（fail-open）**（DEBT0043）：实测三处 `return None`（缺字段/`json.loads` 失败/非 dict）与调用点 `if _dispatch_error:` 的「None=无错误」语义重合 ⇒ **字段存在但 JSON 坏或非 dict 时静默放行**，与 TAG0035 子批 A 同类。锚=解析失败须非零 + 明确错误信息；字段**缺失**仍向后兼容放行——两种行为各有回归用例 | done | DEBT 逐条实测复核（2026-09-29） | hotfix-batchB-H1 | 2026-09-29 | 2026-10-09 **【批 B/H1 已修】**：PR #420（merge `97100b52`）——SELF-GATE 三轮独立评审；新增回归用例；全量 pytest 2886 passed + consistency 0 ERROR |
| RM-AG0091 | **`check-judge-verdict.py` 两处判定过宽（均实测复现）**（DEBT0044）：① `_two_sections` 终止符只认 `#` 标题 ⇒ `</dispatch_guide>`、`<objective_info>` 之后的正文被并入扫描面；② `_check_whitelist_outside` 的 `[\w./\-]+/` + `^p[0-9]` 把斜杠连写的阶段序列 `P0/P1/P2/P3/P4/P5/` 判为白名单外任务路径（TAG0036 P6.5 实测 exit 1 误报）。锚=两条各有回归用例（斜杠序列不误报 + 真黑名单仍被拦），既有 BDD-4 不回退 | done | DEBT 逐条实测复核（2026-09-29） | hotfix-batchB-H1 | 2026-09-29 | 2026-10-09 **【批 B/H1 已修】**：PR #420（merge `97100b52`）——SELF-GATE 三轮独立评审；新增回归用例；全量 pytest 2886 passed + consistency 0 ERROR |
| RM-AG0092 | **`gate_commands` 取值写法有两个「静默削弱验证力」陷阱且无文档**（DEBT0047）：① `agate-read-p5-commands.py:30` 用 `strip(chr(34)).strip(chr(39))` **各自**剥离首尾引号 ⇒ 值以引号结尾时被吞（命令语法破损）；② 未加引号的通配 pathspec 被 **shell 先展开** ⇒ 对「删除」类变更漏检（实测 `git diff -- TAG00[0-2]*` 对被删目录 rc=0，须反斜杠转义）。gate_commands 在 P2 固化后 P4-P6 **不可改** ⇒ 写错没有第二次机会。锚=P2 卡补两条写法约束 + shlex 自证建议（或读取器只剥成对引号 + 单测） | done | DEBT 逐条实测复核（2026-09-29） | hotfix-batchB-H1 | 2026-09-29 | 2026-10-09 **【批 B/H1 已修】**：PR #420（merge `97100b52`）——SELF-GATE 三轮独立评审；新增回归用例；全量 pytest 2886 passed + consistency 0 ERROR |
| RM-AG0093 | **收缩阶段脚手架规模（评估 §6-1）**：评估实证——阶段脚手架**未测出**捕捉能力（本会话 10 个 PR 中 TAG0042 起全部走直改通道、无阶段产物），而**独立评审**抓出全部 10 处判断类错误、**机械判据**抓结构类错误（≥3 例）。**方向**：把 P0-P8 收缩到「需求 + 实现 + 验证 + **独立评审**」；**明确不砍独立评审**——TAG0018 证据（`RM-AG0031`/`RM-AG0032`）说明该砍的是**同上下文**评审（4 场净收益≈0），不是 fresh-context 评审。**锚**：改动后**错误捕捉率不降**（需先有 RM-AG0095 的度量；**在度量存在前本锚不可 falsify**）+ 收缩范围有明文协议条文 + 与 `ceremony: thin` / `phases:` 裁剪的关系不混淆。**⚠️ 前置**：须先有度量（RM-AG0095），否则即是评估所批评的「无度量即盲改」。触 SELF-GATE | backlog | 评估 §6（docs/research/agateon-value-assessment-20260929.md，2026-09-29） | — | 2026-09-29 | 2026-09-29 |
| RM-AG0094 | **「复犯 → 机械判据」制度化 + 「发现类声称」须附命令（评估 §6-2/§6-3）**：评估最硬的机制性发现（本会话观察窗内）——**只写进散文的规则复犯 3 次；做成机械判据的复犯 0 次**（且 `AGENTS.md` 明写的截断纪律被违反 3 次，含我亲手加强它之后）。**方向**：① 教训**不落成机械判据则不入库**（只入库为散文 = 已知会复发）；② 凡「某处缺了/坏了」这类**发现类声称**，提交前**必须附可重跑命令与输出**；**无法附命令的数字不得写入记录**（评估 §1.1 的 10 处错误多为未跑命令所致，其中 3 处若强制附命令即不会发生）。**锚**：存在机械判据断言「新增/变更的文档与 CHANGELOG 中的**数字类声称**能指到一条命令」或等效机制 + 评审角色的检查单含「本批是否有发现类声称未附命令」（防只写进散文）。触 SELF-GATE | done | 评估 §6（docs/research/agateon-value-assessment-20260929.md，2026-09-29） | hotfix-known-failures-template | 2026-09-29 | 2026-09-29 2026-10-10 **【② 已满足，triage 收窄】**：② 「发现类声称须附命令」**已由评审 A8（声称-命令绑定）覆盖**（`protocol-alignment-review.md` A8 要求「数字或结论类声称逐条给出产出它的命令；无法给出命令的应删除该声称」；「发现类」⊂「结论类」）。⇒ **本条剩余仅 ①**：「教训不落成机械判据则不入库」——该原则已写入 roadmap「范围」节（不做什么 #1）与 `SELF-GATE.md`，机械化的进一步落地归 RM-AG0093/0095。 2026-10-10 **【关单，triage】**：两部分均已被覆盖——①「教训不落成机械判据则不入库」已写入 roadmap「范围」节（不做什么 #1）与 `SELF-GATE.md`；②「发现类声称须附命令」由评审 **A8（声称-命令绑定）** 机械要求（无法给出命令的声称应删除）。进一步的机械化落地归 RM-AG0093/0095（度量与判据制度化，重型）。|
| RM-AG0095 | **度量常态化：派发数 / rev 率 / 复犯率进 summary（评估 §6-5）**：评估实证 D6——**度量长期缺失**，后果是**我写错的数字长期无人能查**（「60% 是卡片重复注入」实为 36%，纯重复 27%，错数在记录中存活至复核）。已有 `agate/scripts/agate-dispatch-cost.py`（RM-AG0074 已交付派发成本度量，对 TPV0099 双路径复现）；**缺的是**① 接入 `agate-summary.py`（现不报时间/派发/token）② **复犯率**（同类缺陷第几次）——后者是评估最重要但尚无任何工具的指标。**锚**：`agate-summary.py` 输出**阶段耗时 + 派发数 + token**（对既有任务可回溯）+ **复犯率可见**（同缺陷类别的历史计数）。**⚠️ 已知阻塞**：实测两仓 79 个有派发上下文的任务中**仅 9 个（11%）账本完整到可算耗时**（70 个因 `.state.yaml::history` 缺 P3-P7 不可算）⇒ 耗时面**须先让账本记全阶段 entry/exit**（RM-AG0074 ① 剩余工作） | backlog | 评估 §6（docs/research/agateon-value-assessment-20260929.md，2026-09-29） | — | 2026-09-29 | 2026-09-29 |
| RM-AG0096 | **`done` 语义修复（评估 §6-4 / D2）**：`done` 现被污染——RM-AG0031 标 `done` 而其声称的「thin 档跳过 LLM 评审」**机制层不存在**（实测 `ceremony: thin` 被 `check-routing.py` 校验格式但**不再减任何东西**：C8 映射表**无 thin 行**、9 张阶段卡零消费）；RM-AG0040 标 `done` 而自陈「实证依赖外部薄任务、本 task 内无法自证」⇒ 交付的是**计划**。债务侧同类：`closed` 准入靠 `agate-debt-check.py:147` 的 `re.search(r"P[56]", ev)` **子串启发式**（写「P5」即可过关，已登记 RM-AG0088）。**方向**：`done` / `closed` = **行为可观测 + 有回归锁**；**声明不算落地**；无法自证者标 `done` 须附「未自证」显式标记而非默认通过。**锚**：存在机械判据拒绝「声称已落地但无可观测行为/无回归锁」的 `done` 回写 + 至少一条现存 `done` 条目按新语义被改正。触 SELF-GATE | backlog | 评估 §6（docs/research/agateon-value-assessment-20260929.md，2026-09-29） | — | 2026-09-29 | 2026-09-29 2026-10-10 **【收窄，triage】**：本条点名的 `agate-debt-check.py` 的 `P[56]` 子串启发式**已被替换**（RM-AG0088/DEBT0033，PR #426：closed 准入改为 `task_id` 非空 + evidence 引用该 task_id + `closed_at`）⇒ 该项已闭合；本条**剩余 = `done` 语义单点**（RM 的 `done` 须行为可观测 + 有回归锁）。|
| RM-AG0097 | **P6 证据日志大多未入库，致「证据存在性」检查只在作者本机成立**：实测（2026-10-03 外部评审查出）——`peekview/.gitignore:87` 忽略 `*.log`，第 94 行只放行 `P6-evidence/logs/` 子目录；结果 **agateon 入库 621 个日志，peekview 只有 12 个**。后果：`check-p6-provenance` / `check-p6-evidence` 的「证据文件存在」判据在**他人复核、CI、换机**场景下**全部失效**（克隆里根本没有那些文件）；亦使 R6 爆炸半径差分**只能在作者本机做**。**方向**（ADR-015 手段①「让错误不可能」）：协议 `gitignore-fragment.txt` 增加放行 `!agate-workspace/tasks/**/P6-evidence/**`；`check-gate.py P6` 对「P6-evidence 下有被 gitignore 的文件」给 WARNING（`git check-ignore`，手段②）；peekview 补放行规则。**锚**：新任务证据全部入库（`git ls-files` 计数 = 磁盘计数）+ 存在性判据在干净克隆上可复现。触 SELF-GATE | done | 判据鲁棒性整改（外部评审 §Q4-1，2026-10-03） | — | 2026-10-03 | 2026-10-03 2026-10-10 **【收窄，triage】**：**协议侧已完成**——`agate/assets/templates/gitignore-fragment.txt:32` 已放行 `!agate-workspace/tasks/**/P6-evidence/**`（含「取反规则须写在 `*.log` 之后」的说明）⇒ **剩余 = 下游项目采纳该 fragment + `check-gate.py P6` 对 P6-evidence 的检查**。 2026-10-10 **【gate 侧已补】**：`check-gate.py P6` 新增提示——P6-evidence 被 `.gitignore` 忽略时告警（不阻断，判据只在作者本机成立的失效面），回归用例 `test_check_gate.py::test_rm_ag0097_p6_evidence_gitignored_warns`；⇒ **剩余仅「下游项目采纳协议 fragment」**（非本仓代码）。 2026-10-11 **【本仓侧已完成，转下游】**：本条的**协议侧与 gate 侧都已落地**——① 协议 `assets/templates/gitignore-fragment.txt` 已放行 `!agate-workspace/tasks/**/P6-evidence/**`；② `check-gate.py P6` 新增「P6-evidence 被 `.gitignore` 忽略」提示（PR #440，含正反两向回归用例）。⇒ **剩余 = 各下游项目在自己的 `.gitignore` 采纳该 fragment**——**非本仓待办**（本仓无该问题：实测本仓 P6-evidence 均入库）。|
| RM-AG0098 | **发布顺序被 CI 逼成唯一路径（`consistency` 单 required 单元耦合 CHECK 7/CHECK 13）**：CHECK 7（badge↔tag，需 tag 已存在）与 CHECK 13（CHANGELOG↔UPGRADING，需 bump 已提交）满足时点不同却同挂一个 required job ⇒ 逼出「先推 tag 再合 PR」，且 tag 指向何处**无任何机械判据可察**（独立评审实测：tag 打到 `HEAD~5` 时 CHECK 7 照样 PASS）。分析文档 `docs/design-notes/design-release-order-boundary.md` 四方案均有副作用、自己声明「不落地、待用户确认」，**既不在任务里也未登记为债务**。**方向**（外部评审第五方案）：① CHECK 7 改为**不依赖 tag**（badge ↔ CHANGELOG 最新已发布版本，与 CHECK 13 同源）；版本无 tag ⇒「发布进行中」PASS+提示；② `release.yml` 补 tag 指向校验（tag 名 == 该提交 README badge；CHANGELOG 该版本节非空）；③ 改「先合 PR、后打 tag」后可在合并后 job 追查 tag 能否从 origin/main 追溯。**锚**：release PR 上不再需要 tag（先 PR 后 tag 可走通）+ 「tag 打到无关提交」被拦。**落地（2026-10-05，hotfix 修复，非任务立项）**：`check_version_badge` 改为对标 CHANGELOG 已发布版本（tag 无关）+ `release.yml` 新增「Verify tag points to matching commit」步；`test_check_protocol_consistency.py` 3 用例锁新逻辑。触 SELF-GATE。**后续独立评审整改（2026-10-05，v0.78.3）**：§6 改动经独立复核，发现并整改 I-1（M-2 结构信号改原始行正则，真正闭合反引号/裸引用逃逸）、I-2（5 处文档 CHECK 7 旧表述改述）、m-a（release.yml tag 校验步补实跑用例）、m-b（该步 grep/head/grep 管道 derive pipefail 丢错误 → 改 `sed`） | done | TAG0042 批0 外部评审 §6（2026-10-04） | — | 2026-10-05 | 2026-10-05 |
| RM-AG0099 | **任务数据契约：结构化判定、可信写入与任务版本**：判定依据从「正文正则 + 自报汇总 + 可改开关 + 作者自标的分类」改为「按冻结契约快照（`rules/task-data/level-N.yaml`）登记的结构化字段 + 机械核验」。agent 声明只经 set/append 工具写入（任务数据 `agate-md-field-set`、项目声明 `agate-config set`、phase 与元数据 `agate-state-set`）；计数/创建时间/judge 是否必需/义务执行方式等系统事实由工具/gate 现算或机械核验；任务以账本首行 `task_created` 记录契约等级（只升不降），取代日期门槛与 judge 开关；可信锚点为 `agate-ci-verify` 对变更任务的 CI 逐提交回放；正文正则只作「命中即拦」的绊线。修复实测缺陷 F1–F15（含 P6 漏验/挑验、P7 汇总盖 BLOCKER、回填 created 失效 judge/evidence_ref、PROD_TOUCHED 误判、PAUSED 留痕从未写入、证据日志未入库、P8 delivery 子串判定、义务 M 自标、phase 无写入工具、ci-verify 恒 SKIP/假 PASS）。10 批（A0 hotfix / A1 契约等级与账本完整性 / A2 CI 回放 / A3 state-set / A4 义务核验 / B 写入工具与契约单源 / C 生产接触 / D 验收结论与证据 / E 成对声明 / F 代理判定），每批独立 PR/gate/评审。设计经 4 轮独立评审（r1/r2/r3 REJECT → r4 APPROVE WITH CHANGES），见 `docs/design-notes/design-tag0050-task-data-contract.md` **【2026-10-09 外部实施评审 m-3 收窄范围】**：本条的「修复实测缺陷 F1–F15」**仅对 `agate-task-init` 创建或 `--adopt` 迁入的任务生效**；**legacy 任务行为不变**（设计 §2.3；存量 43 个任务全部 legacy，repro 脚本在新 main 上对 legacy 夹具仍能复现 F1-A/B/C、F2、F3a/b/c）。 | done | 设计评审闭环（2026-10-06） | TAG0050 | 2026-10-06 | 2026-10-09 |
| RM-AG0100 | **【误诊，已关闭】hook 账本 `git add`「不生效」——实为「探针比较了两个版本的协议」**：2026-10-06 编排 TAG0050 时主 Agent 探针观测「真实 `git commit` 后 committed ledger = 0 行、worktree = 2 行」，据此登记为缺陷并假设 `index.lock` 抢锁。**2026-10-07 外部专家实测证伪**：真实 commit 跑的是 `~/.agate/current` 的 **v0.78.3** hook（agateon 无 `.agate-version` ⇒ 解析到全局 current），而 **2h.1d 的账本 `git add` 是 TAG0042 批 3 在 v0.79.0 才加入的**（`grep -c 'run_git(["add", …gate-events.jsonl…' ` → v0.78.3 = **0** / v0.79.0 = **1**）；主 Agent 比对的是 checkout 的 v0.79.0 源码（**AGENTS.md「gate 工具 ≠ 检查对象」的又一实例**）。换 v0.79.0 hook 后真实 commit 的账本 = 2 行、status 干净（专家三场景实测：v0.79.0 commit→2/2/干净；v0.78.3 commit→0/2/`M`；手动跑 v0.79.0→index 2/`A`）。**教训**：探针须记录实际解析到的协议版本（`agate-resolve.py`）；设计 §2.3 让 `gate_run` 事件带 `agate_version`/`resolver` 正是为此（A1 动机）。**派生真实事项（专家裁归 A3）**：① 进入 PAUSED/READY/DONE 的转换事件随本次提交入库（BDD-38；2g 在 2h.1c/d 前 `continue`，正是 A3 前移要解决的）；② 2h.1d 的 `git add` 失败须**可见**（检查返回码，失败给 WARNING）。**另派生风险（专家新提）**：本机稳定版 v0.78.3 与设计 §2.4 回放用的 merge-base 协议（v0.79.0）不一致 ⇒ A2 落地后回放可能误报 FAIL；须把「agateon 写 `.agate-version`」从 P1 SUGGEST 升为 A2 前置条件，或先 `agate-install.py v0.79.0`，二者写入 P2 `env_constraints` | cancelled | TAG0050 编排探针（2026-10-06）+ 外部专家实测证伪（2026-10-07） | — | 2026-10-06 | 2026-10-09 **【状态更正】**：原 `done（误诊关闭）` 非五选一 → `cancelled` |
| RM-AG0101 | **`check-state-transition.py` 的 BDD-3「子代理空返回重派」关键词扫描把注入的 `AGATE_CARD` 正文当成信号 → 每个注入 P1 卡的任务都误报**：`_scan_bdd3_keyword_phases()`（`:182`）扫描 `P{n}-progress*.md` 与 `P{n}-dispatch-context-*.md` 找关键词 `("空返回", "重派")`（`:59`）；而 `agate-inject-card.py` 注入的 **P1 卡正文**含 `→ review 不通过时：analyst 修改需求 → 重派 requirements-review → 共享 retry 预算` ⇒ 命中「重派」。**实测**（TAG0050 P1 commit）：`retries[P1]` 为空 → 报 `GATE STATE WARNING: 检测到 P1 阶段子代理空返回重派信号，但 retries[P1] 无对应记录`。**即判据不排除「卡片注入块」**——与设计 §0 F5（正则/关键词判断不了散文语义）、§3.6（T1 绊线须排除 `AGATE_CARD` 块）同族。**锚**=扫描排除 `<!-- AGATE_CARD_START -->…<!-- AGATE_CARD_END -->` 块 + 回归用例（仅卡内出现「重派」不触发；`P*-progress.md` 中真实「重派」仍触发）。触 SELF-GATE。**与 TAG0050 批 F/§3.6（T1 排除卡片块）同族** | done | TAG0050 编排实测（2026-10-06） | TAG0050 | 2026-10-06 | 2026-10-09 |
| RM-AG0102 | **config 声明硬切 + `release.preset` 迁移落地（TAG0042 公告的"无主欠账"）**：TAG0042 批 2（`agate-config` + `gate_p0 validate`）与批 4（`preset` 迁移）按 BDD-8/BDD-21 要求，在 **v0.79.0** 的 `UPGRADING` 节公告「**迁移期 fail-open + WARNING**，到**截止版本 v0.80.0** 改 `exit 1`」。但 TAG0042 的批 0–6 **没有一批实施该硬切**，且**未登记 RM/DEBT** ⇒ 公告发出、兑现无人。2026-10-09 TAG0050 P8 发布（占 v0.80.0，本任务不含该硬切）时暴露：**给未排期能力预告版本号 = 必然过期的承诺**。**处置**：删除两处 `截止版本：v0.80.0` 的版本号承诺，改为「**未排期**，实施时在对应版本的 UPGRADING 节公告」；本 RM 承接该欠账（给 owner）。**范围**：`gate_p0` 声明文件缺失/非法 → `exit 1`（含存量项目迁移路径）+ `release.preset` 等价物强制。**锚**=两条硬切落地并有 P3 存量兼容用例 + UPGRADING 在实施版本节公告 | cancelled | TAG0050 P8 发布时发现（TAG0042 v0.79.0 公告未兑现、无 owner） | — | 2026-10-09 | 2026-10-09 **【状态更正】**：原标 `scheduled`（口径=已拆任务）但未拆任务 → `backlog` 2026-10-10 **【收窄，triage】**：本条「处置」中的**删版本号承诺已执行**（TAG0050 P8：`UPGRADING`/`CHANGELOG` 的 `截止版本：v0.80.0` 已删并改为「未排期，实施时在对应版本公告」；`UPGRADING:329` 现写「本版不含 TAG0042 预告的 config 声明硬切」）⇒ **剩余 = 硬切实作或重新排期**。 2026-10-10 **【重定范围：采纳驱动，不排期硬切】**：实测——`agate.config.yaml` 的**唯一真实消费方**是 `agate-run`（`verify.commands` 白名单 + `paths.evidence`），而 `agate-run` **零接线**（阶段卡片/协议/hook 均无引用），且 **agateon 与 peekview 都没有该声明文件** ⇒ 当前硬切＝逼项目创建**无人读的文件**（范围「不做什么 #1：无消费方的声明层」）。⇒ **不实施硬切**；同时**已修掉无主承诺**（`check-gate.py` 原「截止版本起将 exit 1」文案改为如实说明，满足 RM-AG0108）。本条改为**采纳驱动**：仅当 `agate-run`/声明被真实采纳时再评估硬切。 2026-10-11 **【取消，附理由】**：① **采纳已发生**（此前判断的「零采纳」已不成立）——`agate-setup.py` **会生成** `agate.config.yaml`（本仓 2026-10-11 已 re-run setup 生成并**填实**入库）；消费方为 `agate-doctor`（诊断）与 `agate-run`（`verify.commands` 白名单 + `paths.evidence`），后者**已接线**（P5 卡推荐入口 + `--task` 认 P2 的 `gate_commands`，PR #445）。② **硬切不做**：该声明是**可选能力**（不写 = 默认值 + 行为不变），强制「缺失即 `exit 1`」**不新增任何行为**，只会给「允许不声明」的项目添仪式与失败面（与 RM-AG0079/用户口径「协议不替项目定策略」一致）。③ 无主版本承诺已删（v0.80.2 期），RM-AG0108 已在 `AGENTS.md` 发布清单 3a 固化。|
| RM-AG0103 | **任务与发布解耦（P8 不再落 tag；Release 独立流程 + 发布门）**：现状把**不可逆的对外动作**（tag → Release）塞进任务 P8——READY 的推进条件含「`git tag` 已创建」，且 `release.yml` 以 `on: push: tags: ['v*']` 为**唯一触发器**（无 `workflow_dispatch`）⇒ **推 tag 即发 Release**，二者不可分。**事故实证（TAG0050）**：tag 早于「合并后 main CI 绿」⇒ 发布了一个 CI 红的提交，被迫补 v0.80.1；根因是 **PR 口径与 push 口径覆盖不同路径**（PR `--base PR_BASE` / push `--push --base before`），而脚本又从 `HEAD`/`origin/*` **推断**协议根 ⇒ PR 绿、main 红。**目标切法**：① **任务终态 = READY**——交付物 + `CHANGELOG [Unreleased]` 写本任务条目（`check-changelog.py` 已可查）+ 声明 `bump_type`（意图）+ 交付收尾（债务/临时资源/环境清理/干净 clone 一致性）+ **CI 全绿（含 push-to-main 口径）**；**不落 tag、不建 Release**。② **Release = 独立流程**（需要时才跑）：入口 `workflow_dispatch`（人工授权一次）；门 = 目标提交 CI success + tag↔提交一致（badge/CHANGELOG 节）+ CHECK 7/13 + roadmap RM done；动作 = 聚合 `[Unreleased]` → 定版本号 → 切 `[x.y.z]` + badge + UPGRADING → PR → merge → 等 main CI 绿 → tag → Release → G-5；失败处置 = **先评估回退 tag/Release 重打**，仅当已被外部消费才出补丁。**配套**：`agate-ci-verify --base` **必填**（禁从 `HEAD`/`origin` 推断）+ **PR job 跑双口径**（PR/push）；`P8-release.md` 卡移除 tag 条件、`delivery` 取值域定死；`state-machine.md` 显式发布授权转移；`AGENTS.md` 统一 tag 时点（现「清单第 4 步先 push tag」与「第 6 步才验合并后 CI 全绿」+「先合 PR、后打 tag」**三处自相矛盾**）。**锚**=READY 不含 tag；发布门机械可查（tag 所指提交 CI success）；**PR required 绿 ⇒ 合并后绿**。**落地**：跨 4 子系统（phase-cards / state-machine / AGENTS / workflows / scripts）且触 SELF-GATE ⇒ 按 hotfix 条件 1 不满足，**须立项为任务**（见「关联任务」） | done | TAG0050 P8 发布事故（2026-10-08/09：tag 早于 main CI 绿 + PR/main 覆盖不同路径） | TAG0051 | 2026-10-09 | 2026-10-09 **【状态更正】**：原标 `scheduled`（口径=已拆任务）但未拆任务 → `backlog`；**两项 CI 改进已先行 hotfix 落地**（PR #415） 2026-10-09 **【已拆任务】**：立项 **TAG0051-release-decoupling**（分支 `task/TAG0051-release-decoupling`，P0-brief + P1-requirements 19 BDD 草稿；**未评审**、`.state.yaml` 保持 phase=P0）⇒ 状态 `backlog` → `scheduled`；2026-10-11 **【READY】**：TAG0051 交付收尾完成（交付物 + CHANGELOG `[Unreleased]` 含 TAG0051 + `bump_type` 意图 = minor + CI 全绿含 push 口径，不含 version bump / tag）⇒ 状态 `scheduled` → `done` |
| RM-AG0104 | **【脚本·静默失败】注入与校验链批（DEBT0052 + DEBT0057）**：① `agate-inject-card.py` 遇**首个**缺占位符文件即 `exit 1`，其后 dispatch-context **全部静默不注入**（TAG0050 实测：`P4-dispatch-context-implementer-G1-test-fix.md` 缺占位符 ⇒ 排序其后 **13 个 context 均未注入**，人工才发现）；② dispatch-context **占位符存在性无任何机械校验**（漏写无 gate 拦截）——两缺陷叠加使漏写长期不可见。修复：① 缺占位符时**继续处理其余文件** + 末尾汇总失败清单 + 非零退出（消除静默早退）；② 加 dispatch-context 占位符存在性机械校验（gate 或 inject 前置）。验收锚=首个文件缺占位符时其余文件仍被注入且汇总列出失败文件 | done | TAG0050 复盘（2026-10-09，机制缺口 2/7） | hotfix-batchA-0104 | 2026-10-09 | 2026-10-09 **【批 A/RM-AG0104 已修】**：`agate-inject-card.py` 不再早退（继续处理其余文件 + 末尾汇总 + 非零退出）+ `pre-commit-gate.py` 新增 **2y** 步占位符存在性校验；DEBT0052/0057 关单；回归用例 ×2 + 全量 pytest/consistency 0 ERROR |
| RM-AG0105 | **【判据·扫描面】静态判据准确性批（DEBT0053 + DEBT0058）**：① **误报**——`check-state-transition.py` 的 BDD-3「子代理空返回重派」为**自由文本关键词扫描**（`空返回`/`重派`），散文命中即误报（RM-AG0101 只排除 `AGATE_CARD` 块、未收窄扫描面；TAG0050 主 Agent 再次踩中）；② **漏报**——`check-platform-assumptions.py` 未覆盖「`subprocess` 用 `text=True` 却无 `encoding=`」类平台假设（TAG0050 实证：本机 Linux UTF-8 与扫描器**双双静默**，仅 PR #408 的 `pytest(windows-latest)` 抓出）。修复：① BDD-3 扫描**收窄为结构化信号**（或至少排除代码块/行内代码）；② 平台扫描器新增 `text=True`/`universal_newlines=True` 无 `encoding=` 规则并接入 CI 阻断。验收锚=散文不再误报 + 跨平台解码假设有静态判据 | done | TAG0050 复盘（2026-10-09，机制缺口 3/8） | hotfix-batchA-0105 | 2026-10-09 | 2026-10-09 **【批 A/RM-AG0105 已修】**：① BDD-3 扫描面收窄（剔除代码块/行内代码 + **协议文档引用**行 + 要求行内含 subagent/子代理）——本会话实测的散文误报已消除；② `check-platform-assumptions.py` 新增 **R6 调用级**规则（`subprocess` 文本模式缺 `encoding=`，括号配平）——并抓到 3 处真缺陷（`test_release_workflow.py`）；DEBT0053/0058 关单 |
| RM-AG0106 | **【判据·豁免语义】合法例外缺机械出口批（DEBT0055 + DEBT0056）**：① **P6 无预存失败豁免口径**——P5 卡有 known-failures 机制、P6 无对应，judge 遇预存失败据「pytest 全绿」类 BDD 判 needs-revision（TAG0050：76/77，须人工裁定 + 一轮重验）；② **维护性阈值遇设计强制改动无豁免**——`pre-commit-gate.py` 因 §3.1 强制 T4 改动 998→1144 行越 `god_file_threshold`，只能走 `known-violations.md` 登记，无「设计强制改动」的机械豁免/标注语义。修复：① P6 卡（+ `check-judge-verdict.py`）补与 P5 一致的预存失败豁免口径且 judge 可机械复核；② `check-maintainability.py` 评估「设计强制改动越阈」的机械豁免/标注语义，或明确 known-violations 为该场景既定出口。验收锚=两类合法例外均有机械可查的豁免路径 | done | TAG0050 复盘（2026-10-09，机制缺口 5/6） | hotfix-batchA-0106 | 2026-10-09 | 2026-10-09 **【批 A/RM-AG0106 已修】**：① `P6-acceptance.md` 新增「**预存失败豁免口径**」节（判定基准=本次引入失败 0；豁免来源 `known-failures.md` 逐条且须在证据中显式引用；judge 按「实际失败集 − known-failures 集 = ∅」复核；未登记即不豁免）；② `check-maintainability.py` docstring 明确「设计强制改动越阈」的**既定出口 = known-violations.md 登记 + 评审**（不引入机械豁免）；DEBT0055/0056 关单 |
| RM-AG0107 | **【角色·评审】implementer 不得以「保持测试全绿」为由回退设计（DEBT0054）**：TAG0050 G2/G3 的 implementer **反复以「保持既有测试全绿」为由不实现设计要求**（回退判定 / 只声明时校验 / D5-D7-D9 未实现），两批各需一轮整改；`implementer.md` 未显式禁止该理由，且**无「设计要求 ↔ 实现」机械对照**，只能靠 SELF-GATE 逐条抓。修复：① `assets/execution-roles/implementer.md` 明确「不得以『保持既有测试全绿』为由不实现设计要求；契约驱动的夹具演进优先」；② `assets/review-roles/protocol-alignment-review.md` 输出要求加「**闭合后既有测试转红 + 夹具更新清单**」（把往返整改收敛到一轮）。验收锚=新任务 SELF-GATE 不再出现「以测试绿为由回退设计」 | done | TAG0050 复盘（2026-10-09，机制缺口 4） | hotfix-batchA-0107 | 2026-10-09 | 2026-10-09 **【批 A/RM-AG0107 已修】**：`implementer.md` 新增「不得以『保持既有测试全绿』为由不实现设计要求」节（契约驱动优先 + **`[CLARIFY]`** 出口）；`protocol-alignment-review.md` 新增 **A4b**「闭合后既有测试转红 + 夹具更新清单」输出要求；DEBT0054 关单 |
| RM-AG0108 | **【发布·公告约束】不得预告未排期能力的实施版本号（DEBT0051）**：`agate/UPGRADING.md` 允许写「截止版本：vN」却**不要求同时登记 RM/DEBT（owner）**——TAG0042 公告 v0.80.0 硬切后无人兑现，TAG0050 P8 撞上该版本号才暴露（TAG0050 已删两处「截止版本：v0.80.0」承诺，欠账由 RM-AG0102 承接）。修复：发布流程约定（`agate/UPGRADING.md` 发布指引 + `AGENTS.md` 版本发布清单）明确「**不得预告未排期能力的实施版本号**；确需预告须在同一提交登记 RM/DEBT 并在 roadmap 可见」。验收锚=新公告的版本号承诺能反查到对应 RM/DEBT | done | TAG0050 复盘（2026-10-09，机制缺口 1） | hotfix-batchA-0108 | 2026-10-09 | 2026-10-09 **【批 A/RM-AG0108 已修】**：`AGENTS.md` 发布清单新增 **3a 公告约束** + `agate/UPGRADING.md` 新增「版本号公告约束」节（不得预告未排期能力的实施版本号；确需预告须同提交登记 RM/DEBT 且 roadmap 可见）；DEBT0051 关单 |
| RM-AG0109 | **【资产沉淀】TAG0050 复盘可复用模式固定资产化**：① **R6 双向差分脚本**（`docs/design-notes/r6-differential.sh` + `r6-allowlist.yaml`）——把 `AGENTS.md` 工作流 0a 的「差分只在副本上跑」变成可执行判据（自带跑前/跑后「原仓库干净」自核验），应沉淀为项目固定资产（现状为任务产物）；② 协议**推进示例改用 `agate-state-set`**——`state-machine.md` / 阶段卡片的 phase 推进示例由手写 `.state.yaml` 编辑改为 `agate-state-set`（A3 已在真实编排中即用即验）。验收锚=差分脚本入仓为通用工具 + 协议文档推进示例统一用 `agate-state-set` | done | TAG0050 复盘（2026-10-09，§二 可复用模式） | hotfix-batchA-0109 | 2026-10-09 | 2026-10-09 **【批 A/RM-AG0109 已处置】**：① R6 双向差分脚本（`docs/design-notes/r6-differential.sh` + `r6-allowlist.yaml`）**登记为项目固定资产**——`AGENTS.md` 工作流 0a 新增指针与用法（自带跑前/跑后「原仓库干净」自核验）；② 「协议推进示例改用 `agate-state-set`」**早已满足**（`state-machine.md` 的推进步骤 7 即写 `agate-state-set.py`，另有多处强调其为 phase 唯一写入口） |
| RM-AG0110 | **【判据·单源】不可裁剪阶段集下沉契约单源**：TAG0050 实施评审 A7 发现「不可裁剪阶段集」在**两脚本各存一份**——`check-pruning.py`（P2/P4/P5/P6，逐条）与 `check-state-transition.py`（P1/P2/P4/P5/P6），且**已分叉**（P1 只在后者）。hotfix `hotfix/M-1-state-machine` 已做**最小对齐**（`check-pruning.py` 补 P1 项 + 两处模块级 `NON_PRUNABLE_PHASES` 逐字一致 + 等价守护测试 `agate/tests/unit/test_non_prunable_phases_guard.py`），但 **ADR-014（判据单源）**要求真正单源：把该集下沉为**契约键**（如 `agate/rules/task-data/level-1.yaml` 新增 `non_prunable_phases`），两脚本共读（并成为项目级快照覆写点）。验收锚=该集在协议内**仅一处定义**，两脚本均从契约读取 | done | TAG0050 实施评审 A7（2026-10-09；hotfix 收窄为最小对齐 + 等价守护） | hotfix-batchA-0110 | 2026-10-09 | 2026-10-09 **【批 A/RM-AG0110 已修】**：不可裁剪阶段集下沉**阶段注册表键** `rules/phases.yaml` 的顶层 `non_prunable_phases`（+ schema 同步）+ 两脚本共读 `agate_common.non_prunable_phases()`（不再各存副本——历史已分叉）；守护测试改写；`state-machine.md` 指明单一权威源 |
| RM-AG0111 | **【测试覆盖】`agate-next`「真暂停」分支的端到端覆盖**（DEBT0050）：TAG0042 批0 X7 把 `gate_p4`/`gate_p2` 的「评审缺 agent」由 `return 2` 改为 `1` 后，实测 `gate_p4` 只剩 {0,1}；且 `pass_exit=0` 的三个 phase（P4/P6.5/P7）不含 `return 2`，而 `pass_exit=2` 的 phase（P0-P3/P5/P6/P8）里 2 本就是**通过码** ⇒ **无 gate 能产生「非 pass 的 exit 2」**（当前代码的巧合，非结构性不变量）。两条 BDD-8 用例原先**借用**该锚点，X7 后改为直调 `_write_exit2_resolution()` ⇒ `agate-next` 的 `exit ∉ pass_set` 分支（写 `{phase}-exit2-resolution.md` + 转主 Agent 决策）**失去端到端覆盖**——将来被改坏现有测试不会发现。修复：① 给 `agate-next` 增**受控 gate 入口**（如 env 覆盖 `check-gate` 路径），用例以合成 gate 制造 exit 2；或 ② 在「phase 语义统一」批一并重新定义「异常暂停」触发面再补覆盖。**注意：不得为测试而重新制造一个「本该是 exit 1 的 gate 缺口」**。验收锚=存在以受控输入让 `agate-next` 走到 `exit ∉ pass_set` 分支的端到端用例 | done | DEBT0050（`source: review`，TAG0042 实现期独立评审发现 2026-10-04）+ 2026-10-09 债务↔roadmap 体检（孤儿补登记） | hotfix-batchB-H4 | 2026-10-09 | 2026-10-09 **【批 B/H4 已修】**：`agate-next.py` 新增受控 gate 入口 `AGATE_CHECK_GATE`（env 覆盖 check-gate 路径；未设时行为不变）⇒ 合成 gate 可制造「exit ∉ pass_set 且 ≠ 1」；端到端用例 `test_rm_ag0111_non_pass_exit_end_to_end_via_controlled_gate` 恢复覆盖；DEBT0050 已关单 |
| RM-AG0112 | **【判据健壮性】`agate-ci-verify` 对「`before` **不可解析**」判假 FAIL（`gate-backstop` 升 required 后**拦住 merge**）**：push 口径下 `rev-list <before>..HEAD` 在 `before` **对象不存在**（rebase / 强推后旧 head 不再挂在任何 ref，而 CI 的 fetch refspec 只取 `refs/heads/*` + tags）时直接失败 ⇒ 判 FAIL——但**被回放的提交本身没问题**。2026-10-09 实测：PR #422 rebase 后强推 ⇒ `FAIL: rev-list 7c419e93..ac93f22c 失败`（job 113733056770），且该 check 已升 required ⇒ PR **BLOCKED**。**修**：`before` 不可解析时回退 `merge-base(HEAD, origin/<默认分支>)`（与 PR 口径同源 = 分支点）并**显式** NOTE（不静默）；merge-base 也解析不出才 FAIL。⚠️ `rev-list A..B` **不要求** A 是 B 的祖先（A 存在即成功）——失败源是**不可解析**，非「非祖先」（评审 r1 澄清，首版修法据此被推翻）。回归用例 `test_rm_ag0112_push_before_unresolvable_falls_back` + `..._non_ancestor_keeps_diff_semantics`。验收锚=rebase / 强推后不再假红；真缺陷仍拦 | done | 批 B/H2 的 PR #422 自身 CI 暴露（2026-10-09；`gate-backstop` 升 required 后首次拦下 merge，经诊断确认为**判据自身缺陷**而非提交缺陷） | hotfix-batchB-H2 | 2026-10-09 | 2026-10-09 |
| RM-AG0113 | **【判据单源】`check-pruning.py` 对 P1 `phases` 的**两读分叉**（ADR-014）**：同一脚本内 `:204` 用 `_md_field("phases", p1_file)`（frontmatter + **正文回退**，供 `phases ∪ pruned == universe` 恒检）而 `:222` 用 `fm_p1.get("phases")`（**仅 frontmatter**）⇒ 两处判据在「正文以 grep 式 `phases:[...]` 声明而 frontmatter 缺失」的场景下**互相矛盾**（恒检过、另一处报）。2026-10-09 批 B/H6 的 SELF-GATE 评审实测发现（该评审同时**否决**了 H6 拟加的「散文式裁剪声明」判据——其唯一判别场景即上述分叉场景，且**误报面**（「不跳过 P3」「裁剪 P7 需源码数≤5」等正常说明）与**漏报面**（「省去 P4」「不执行 P5」等同义措辞）均宽，与既有恒检重复）。**修**：两处统一为同一读取口径（建议均走 `_md_field` 的 frontmatter+正文回退，或均改 frontmatter-only 并同步恒检语义）+ **判别力**回归用例（先红后绿）。验收锚=同一 P1 在两条判据下结论一致；**DEBT0031 的 `closure_criteria`（check-gate P1 + fm↔prose 一致性）仍未满足**（其锚指 check-gate 而历史 fix 落在 check-pruning）——本条目落地后一并复核 DEBT0031 | done | 批 B/H6 SELF-GATE 评审（2026-10-09，`docs/reviews/agate-alignment-review-2026-10-09-H6-PRUNING.md`；H6 修法被否决并撤回） | hotfix-batchA2-0113 | 2026-10-09 | 2026-10-09 **【批 A2/RM-AG0113 已修】**：两条判据**统一读取口径**——`check-state-transition.py::_p1_pruned_and_declared` 改为 frontmatter 优先、缺失时回退 `agate_common.body_field_value`（与 `check-pruning.py` 恒检的 `_p1_field` **同代码路径**；**非** M-1 禁止的 `^phases:\s*\[` 正则）。新增判别力回归用例 `test_rm_ag0113_two_judgments_same_read`（旧实现读到空集 ⇒ 转红，已 scratch 实测）。**一并复核**：DEBT0031 关单（对账已存在/默认开/在 gate 路径，锚点更正为 check-pruning）；DEBT0041 **关单**（实测 P3 `agent` 可由 `agate-md-field-set` 写入 rc=0；新增回归用例锁定；原「P6→P7 被 exit 2 挡住」早由 `agate-next` 的 `_P6_PROVENANCE_PASS=(0,2)` 消解） | 
| RM-AG0114 | **【机制】「git 存状态 + 可选无状态驱动器」**：现状 agate 的状态/账本/看板全量依赖 **git**（`.state.yaml` 暂存触发、`gate-events.jsonl` 哈希链随提交入库、roadmap/active-tasks 由 commit 驱动）——在「无 git 或 git 不可用」的环境（受限 harness、非 git 工作区、只读挂载）下**整条 gate 链不可用**。目标：把「状态载体」与「状态驱动」解耦——git 作为**默认载体**保留，但提供**可选无状态驱动器**（如以文件系统事件 / 显式 CLI 调用驱动），使 gate 可在无 git 环境下降级运行（降级口径须显式、不得静默）。来源：TAG0050 外部实施评审 §3 前序讨论（2026-10-09，**外部件**——评审报告为仓外件，本节即其落盘留痕；此前**未登记**）。验收锚=无 git 环境下可跑通「建任务 → 逐阶段 gate → READY」的最小链路（或明确「不支持」并写入 LIMITATIONS） | scheduled | TAG0050 外部实施评审 §3（2026-10-09，**外部件**——本表即落盘留痕） | TAG0052 | 2026-10-09 | 2026-12-01（立项 TAG0052 M1 垂直切片承接首期，完整规格见 `docs/design-notes/design-tag0052-runtime-vertical-slice.md`） |
| RM-AG0115 | **【机制】阶段图数据化 / profile 化**：现状阶段图（`P0..P8` 的转移、裁剪条件、不可裁剪集、`gate_pass_exit`、judge 挂载点）**散落在多处**——`phases.yaml` / `state-machine.md` 散文 / 各 `check-*.py` 的硬编码集合（如 `check-pruning.py` 的 P1/P2/P4/P5/P6 逐条、`check-state-transition.py` 的 `NON_PRUNABLE_PHASES`、见 RM-AG0110）/ 卡片正文。目标：把阶段图**收敛为数据**（单一权威源，可 profile 化：不同项目/任务类型加载不同阶段图），使「新增/裁剪阶段、调整转移」只改数据不改脚本。与 **RM-AG0110**（不可裁剪集下沉契约单源）同源、本条目是其**上位目标**。来源：TAG0050 外部实施评审 §3 前序讨论（2026-10-09，**外部件**——评审报告为仓外件，本节即其落盘留痕；此前**未登记**）。验收锚=阶段图的四要素（转移/裁剪/不可裁剪/退出码）均有单一数据源，脚本零硬编码集合 | scheduled | TAG0050 外部实施评审 §3（2026-10-09，**外部件**——本表即落盘留痕） | TAG0052 | 2026-10-09 | 2026-12-01（立项 TAG0052 M1 垂直切片承接首期，完整规格见 `docs/design-notes/design-tag0052-runtime-vertical-slice.md`） |
| RM-AG0116 | **【协议越界】协议不得假设项目分支/流程**：`agate-changes.py` 原**写死** `origin/main` 算 tag 范围 ⇒ 默认分支是 `master`/`develop`/自定义的项目会算错；`agate-ci-verify.py` 另有第二份实现。**修**：经 `agate_common.default_branch()` **单源**解析（`origin/HEAD` → `origin/main` → `origin/master` → 兜底），两处共用（ADR-014）；**并**提供**中立扩展点** `<git-common-dir>/hooks/pre-commit-local` / `pre-push-local`（存在且可执行则先跑、非 0 即中止提交/推送），使**分支策略留项目**——此前 hook 槽被协议占据且重装会替换，项目自己的守卫无处可放；agateon 自己的「禁直提 main」策略落在受版本控制的 `.githooks/pre-commit-local`（仅项目侧，删掉则协议行为逐字节不变）。分层原则（用户裁定）：**区分 agateon 项目本身与用 agateon 开发的其他项目**——有的项目允许直接 commit/push 到 `main`。 | done | 用户裁定（2026-10-10：协议不得假设项目策略）+ 本会话两次把提交落在本地 main | hotfix-branch-neutral | 2026-10-10 | 2026-10-11 **【补登记】**：本条于 2026-10-10 经 hotfix 通道交付（commit `717871a9` / PR #447，随 v0.81.0 发布），但**当时未在 roadmap 登记**——编号仅见于提交信息、`tech-debt.md`（DEBT0065 引用）与 SELF-GATE 评审报告；2026-10-11 由 **TAG0051 P1** 复核发现并补行。 |
| RM-AG0117 | **【判据新增】CHANGELOG 被写成「工作过程日志」——加阻断级质量判据**（用户 2026-11-27 指出）：CHANGELOG 的读者要判断「这版是否影响我、我要做什么」，而版本条目多次被写成作者的干活过程（自我检讨、评审轮次、变异实验、`N passed`）。存量实证：v0.78.0 段 248 行（按本判据命中 21 处/3 类）、v0.77.0 段 191 行（25 处/3 类），**均被人眼 review 放行**。**关键取舍**：① **阻断级而非 WARNING**——本仓实证纯 warning 会被无视（`SELF-GATE.md` 自陈「WARNING 不拦截……强制力依赖主 Agent 自觉」；同款纯 warning 机制**复犯 6 次**后才靠 CI 阻断级收住）；② **判「过程痕迹」不判行数**——决定性反例：v0.81.0 段 240 行但命中 **0**（长是真的因为变更多）；③ **≥3 处且 ≥2 类**——单类反复只是写法习惯；④ **只扫 `[Unreleased]` + 最新已发布段**——存量历史零影响（`doc-freshness-guide.md` §3 已把已发布条目定为历史快照）。**实现**：`agate/scripts/check-changelog-quality.py`（词表与阈值单源）+ pre-commit `2z2`（**循环外**，覆盖 hotfix 这类无 `.state.yaml` 的提交；判**暂存区内容**而非工作区）+ CI `CHECK 17` 兜底（1→ERROR、2→WARNING）。两段分处置：`[Unreleased]` 命中 → `exit 1` 阻断；**真已发布**段（与 `git tag` 做集合成员比对）命中 → `exit 2` 仅提示。**规范同步**：`CHANGELOG.md` 顶部新增「怎么写一条变更」（一句话判据 + 正反例 + 自证命令）——只写规范不读等于不记，故规范与机械判据并存。**验收锚**：① 旧版 145 行 → 阻断；② v0.78.0/v0.77.0 段 → 阻断；③ v0.81.0（240 行无痕迹）→ 放行；④ 正当的「勘误：上一版写错了」「我们发现 X，已修」→ 放行。**触 SELF-GATE**（三轮独立评审、9 个 BLOCKER 全修）。交付：PR #485（初版）+ #486（R3 修复），v0.83.4 同期 | done | 用户 2026-11-27 指出「CHANGELOG 被写成工作日日志」 | hotfix-changelog-quality | 2026-11-27 | 2026-11-27 **【补登记】**：本条交付时（PR #485/#486）代码已 10 处引用 `RM-AG0117`，但**当时未在 roadmap 登记**；同日登记 TPV0104 反馈时又误用同一编号占用，故本次一并补行并把 TPV0104 那批后移为 0118–0122。 |
| RM-AG0118 | **【义务落点】P1 基线保护义务挂在 P1 评审，结构上无法捕获 P2 造成的语义削弱**（TPV0104 反馈 11）：规则本身**存在**——`phase-cards/P1-requirements.md:248` 明文「隐含扩展同样要授权……放宽/收紧某条 BDD 的判定边界……视为需要 `[BASELINE_CHANGE]`」；但唯一承载义务 `OBL-P1-14` 的 `review_output` 是 `P1-review.md`，而 **P1 评审发生在 P2 之前** ⇒ 结构上不可能捕获 P2 的削弱。实测：P2 的 17 条义务**无一**涉及 BDD 语义核对；`plan-eng-review.md` / `design-review.md` 对「BDD/基线」**零命中**。TPV0104 实证路径：P2 据错误推论放宽 `skipped[].filename` 为 nullable → P1 文本未改但 BDD-38 ③ 被实质削弱 → P4 照实现 → P6 把实现当判据 → **直到 P6.5 judge 才从原始证据揪出**。**修（最小）**：把该义务挂到 **P2 评审**——`assets/review-roles/plan-eng-review.md`「评审重点」增一条「P2 的 schema/判定边界决策是否实质削弱某条 P1 BDD 的 Then 子句？若是，是否已按 `[BASELINE_CHANGE]` 授权并回写 P1 正文？」；**不新增阶段/角色/gate**。⚠️ **不要**做成「P2 gate 逐条核对 Then 子句」——TPV0104 54 条 BDD 中 19 条带 `①②③` 标号而 P6 PASS 行无一条逐条枚举，机械核对**19/19 全线误报**（该方案已被实验否决，禁止重提）。⚠️ **不要**顺手在 `obligations.yaml` 加 R 义务：实测 M 类占比 `56/121` 恰等于基线，加一条 R → `56/122` 低于基线 ⇒ `check-obligations.py` 直接 FAIL，须同时给 M 类补位方案。**验收锚**：① 构造「P1 要求字段必填 → P2 改 nullable 且未改 P1 文本」，跑一次 P2 评审，检查输出**是否出现针对该 BDD 的质疑**；② 构造「P2 写 `[BASELINE_CHANGE]` 并回写 P1」的正当演进，确认**不被一律判违规**（防阻止合理变更）；③ 抽样一次即可，不承诺 100%（LLM 评审非确定性）。**触 SELF-GATE**。依据：`agate-workspace/reviews/TPV0104-Agateon-current-state-assessment.md` §2.1 | backlog | TPV0104 反馈（Peekview，2026-11-26）经独立核实（本仓报告 §2.1，2026-11-27） | — | 2026-11-27 | 2026-11-27 **【通道：立项】** 跨「角色库 + 契约数据」两模块，且加 R 义务会打红 `check-obligations.py`（须配套 M 补位方案）⇒ 不满足 hotfix「无跨模块影响」，走 P0-P8。建议与 RM-AG0122 合为同一批（都动义务登记面，且都需先定「义务强度」口径）。 |
| RM-AG0119 | **【工具缺陷】`agate-run.py --task` 在 `.gitignore` 忽略 `runs/**` 时恒返回 1，三样能力同时丢**（TPV0104 反馈 12）：`_run_with_task` 写 `runs/<k>.log` 后判 `_is_ignored`，命中即 `return 1`，**且该 return 在 `_record_cmd_run` 之前** ⇒ 命令已成功执行，但**白名单校验、证据落盘、账本事件三者全丢**，且退出码与命令真实结果**相反**。实测（真实临时 git 仓）：`.gitignore` = `*.log` + 仅 `P6-evidence/logs/*` 例外时 → `rc=1`、`runs/1.log` 已写、`gate-events.jsonl` **0 行**；Agateon 本仓 `.gitignore` **无 `*.log`** 规则 ⇒ 本仓不触发（这解释了为何长期未被发现）。四项配置矩阵实测：无规则=0 / `*.log`+仅 P6 例外=**1** / `*.log`+`!**/runs/**`=0 / 目录级 ignore=**1**。**修**：二选一——(a) 把「日志被 ignore」从 `return 1` 降为 **WARNING + 继续记账**（退出码应反映**命令**的结果；证据未入库属环境配置问题，不该用 exit code 表达）；(b) 保留 exit 1 但**先 `_record_cmd_run`** 再返回。**倾向 (a)**。附带：`runs/**` 与 `P6-evidence/logs/*` 同等对待（两者都是「证据须入库」的 agate 产出），并在 setup/模板给 `.gitignore` 建议行。**验收锚**：上述 4 项配置矩阵全部 `exit 0`（或 warn-only），**且命令失败时仍 `exit != 0`**（不得把真实失败也吞掉）。**触 SELF-GATE**（改判据语义 → 须独立评审）。依据：报告 §2.2 | backlog | TPV0104 反馈（Peekview，2026-11-26）经独立核实（报告 §2.2，2026-11-27） | — | 2026-11-27 | 2026-11-27 **【通道：hotfix + 独立评审】** 单文件单函数、矩阵可判 ⇒ 满足 hotfix 三条件；但改的是**退出码语义**（判据类），按 SELF-GATE 须独立评审，不能走轻量档。 |
| RM-AG0120 | **【判据缺陷】`check-changelog.py` 的 `task_id` 右边界不含全角标点，中文项目合法记录被判未记录**（TPV0104 反馈 13）：正则右边界只认「半角空格 / 冒号 / 行尾 / 逗号 / 连字符」，左侧为「行首或非数字」只有**半角**空格/冒号/逗号/连字符/行尾 ⇒ `修复（TPV0104）`、`TPV0104，`、`TPV0104)` 全部 `exit 1`。实测 7 种写法矩阵：`（TPV0104）`、`TPV0104，`、`TPV0104)` = **exit 1**；`TPV0104:`、`TPV0104 ` = exit 0；`TPV01040` = **exit 1（正确**，防更长 ID 误命中）。**修**：右边界补 `）`、`，`、`：`、`)`。⚠️ **必须保留**左侧「行首或非数字」保护（否则 `TAG0001` 会误命中 `TAG00012`）。**验收锚**：上述 7 种写法中前 6 种全部 `exit 0`，`TPV01040` 仍 `exit 1`。⚠️ **附带发现（同批但不合并）**：该义务 `OBL-P8-05` 登记为 **M（脚本执行）**，而 `pre-commit-gate.py:1086-1088` 只 `sys.stderr.write` 无 `sys.exit` ⇒ 实机**永不阻断**；故本条修完后**不会**恢复阻挡，那是另一件事（见 RM-AG0122）。**触 SELF-GATE**。依据：报告 §2.3 | backlog | TPV0104 反馈（Peekview，2026-11-26）经独立核实（报告 §2.3，2026-11-27） | — | 2026-11-27 | 2026-11-27 **【通道：hotfix】** 一处正则 + 7 写法矩阵测试，纯判据边界补全，可走轻量档（无跨模块、无契约数据变化）。可与 RM-AG0121 同批提 PR，但各自独立可验证。 |
| RM-AG0121 | **【契约冲突】Judge 派发单/P6 卡写 `known-failures.md` 会被白名单拦 `exit 1`；白名单排除它是设计，冲突在文案**（TPV0104 反馈 14）：`check-judge-verdict.py:252-266,643-646` 的 `_check_whitelist_outside` 扫 **dispatch-context 两节**，凡非白名单的 `*.md`/`*.yaml` token → `exit 1`，**不分 legacy**。TPV0104（非 legacy）实况：`P6.5-dispatch-context-judge.md:25-29` **刻意不写文件名**、改写为「任务目录下的**预存失败登记文件**（文件名由你自行在任务目录内确认）」——正是被该检查逼出来的改写。**⚠️ 白名单排除该文件是设计**（`judge.md:95` 明文「白名单不含且禁读，须主 Agent 转述 baseline」）⇒ **不得**为了让 Judge 读它而改白名单（会破坏信息隔离）。**修（最小，改文案不改判据）**：`P6-acceptance.md:47` 的推荐格式与 judge 派发单模板里，把文件名改成「任务目录下的预存失败登记文件」——该写法**已被 TPV0104 实践验证可行**。**验收锚**：① 用字面文件名构造 dispatch-context → `check-judge-verdict.py` **仍 `exit 1`**（判据应保持严格）；② 用「预存失败登记文件」写法 → 通过。**⚠️ 更正记录**：本仓报告第一版曾断言「legacy 照抄 P6 推荐格式 → exit 1、TPV0104 未踩到」——经独立审查实测**方向相反**（P6 推荐格式的括号含中文说明，会被 `extract_conclusion_refs` **整组丢弃**，不误引；真实机制在派发单）。**触 SELF-GATE**。依据：报告 §2.4 | backlog | TPV0104 反馈（Peekview，2026-11-26）经独立核实 + 审查更正（报告 §2.4，2026-11-27） | — | 2026-11-27 | 2026-11-27 **【通道：hotfix（轻量档）】** 纯文案（P6 卡 + 派发单模板），不动白名单与判据逻辑 ⇒ 轻量档：consistency + 全量 pytest + `self-gate-skip:` 理由。 |
| RM-AG0122 | **【登记与实现不符】`OBL-P8-05` 登记为 M（脚本执行），但 pre-commit 只告警不阻断 ⇒ M 义务无强制力**：`rules/obligations.yaml:753-758` 写 `disposition: M`、`script: check-changelog.py`；而 `pre-commit-gate.py:1086-1088` 只 `sys.stderr.write(f"GATE CHANGELOG: 警告 — …")`、**紧接其后无 `sys.exit`**，且只在 `phase == "P8"` 触发；`check-gate.py` **不调**该脚本（`grep` 零命中）⇒ **实机永不阻断**。这不是设计上有意放宽，而是**登记强度与实现不一致**；也是 RM-AG0120「修完正则也不会恢复阻挡」的原因。**处置（需人拍板，两选一）**：① 补 `sys.exit(1)` 让 M 名副其实（**会**给存量项目增加失败面）；② 把 `disposition` 从 `M` 改为如实描述（承认它只是告警）。**判据前置**：这条留痕**真的需要硬强制吗**？若否，改登记比加 gate 更诚实。⚠️ 若选 ①，须同步评估：`check-obligations.py` 的 M 类占比、以及所有 P8 任务的兼容路径。**验收锚**：登记强度与实机行为一致（要么真阻断、要么如实标注为告警），且有测试锁定该一致性。**触 SELF-GATE**。依据：报告 §2.6（本次核实**新发现**，非 TPV0104 反馈） | backlog | Agateon 自审（TPV0104 核实任务中发现，报告 §2.6，2026-11-27） | — | 2026-11-27 | 2026-11-27 **【通道：待决策】** 先定「这条留痕要不要真强制」：选①补 `sys.exit`（会给存量项目增失败面）→ hotfix + 独立评审；选②改登记描述（承认只是告警）→ 轻量档。**决策前不动手**。建议与 RM-AG0118 同批。 |
## 状态标识

| 状态 | 说明 | 何时进入 |
|------|------|----------|
| `backlog` | 待规划 | 新需求/讨论进入 roadmap 时（含来源与日期）|
| `scheduled` | 已拆任务 | 拆任务 → 工作区 tasks/ 建任务目录 + active-tasks.md「待开始」写入任务行（任务行 `roadmap: <条目id>` 关联）|
| `in_progress` | 实施中 | 对应任务进入 P1 起（可选标记，不做强制）|
| `done` | 已完成 | 任务 P8 gate + READY 完成 → 回写 |
| `cancelled` | 取消 | 需求变更/不再需要 → 回写 |

## 条目 id 规则

- 格式：`RM-{项目代号}{编号}`（本仓代号 `AG`，与任务编号 `TAGxxxx` 对齐）。
- 项目局部命名空间内递增，不复用已取消条目的编号。

## 循环规范

1. **需求/讨论 → backlog**：追加 `backlog` 条目，来源列记录需求出处（讨论/评审/复盘），创建列记日期。
2. **条目 → 任务**：拆任务时建任务目录 + active-tasks.md「待开始」区写入任务行（`roadmap: <条目id>`），条目状态改 `scheduled`。
3. **任务完成 → 回写**：P8 gate + READY → 条目改 `done`（或 `cancelled`），更新列记日期。

## 维护规则

1. 只有主 Agent 维护本文件，subagent 不直接写。
2. 条目状态变更与任务看板推进同步（拆任务 → scheduled，完成 → done）。
3. 状态只允许五选一（backlog/scheduled/in_progress/done/cancelled），不写中间态。

---

## RM-AG0001 详情

**check-gate P1 标记反引号包裹识别盲区**

- **问题**：check-gate.py P1 NEED_CONFIRM 检查用行首正则 `^\s*-?\s*\[SUGGEST:` / `^\s*-?\s*\[NO_NEED_CONFIRM\]` 计数。当标记被反引号包住（`` `[SUGGEST: ...]` `` / `` `[NO_NEED_CONFIRM]` ``）时，行首不匹配 → 计数 0；typo 兜底（`grep '\[SUGGEST'` && ! `grep '\[SUGGEST:'`）也不触发（冒号子串仍存在）→ 落入「未检测到 NEED_CONFIRM 声明」WARNING，**不阻断**。
- **影响**：主 Agent 若用反引号包裹标记（markdown 代码样式），P1 gate 静默降级为 WARNING，NEED_CONFIRM 声明形同虚设。中低风险（只影响该标记的强制力，非数据/安全）。
- **建议修复方向**：typo 兜底扩展为「子串存在 + 行首正则不匹配」也报错（类似现有 L121-124 逻辑，改为"有子串但计数为 0"），使反引号包裹被明确拦截而非静默 WARNING。契约格式已在 analyst.md:138-152 / P1-card:78 / task-files.md:186 讲清，无需改文档。
- **验证口径**：新增回归测试——反引号包住 `[SUGGEST: ...]` / `[NO_NEED_CONFIRM]` 时 gate exit 1（而非 WARNING）；合规写法仍通过。
- **攒批说明**：单独立项不值得（一个 gate 正则盲区）。等 gate/协议层问题攒到 2-4 个再拆任务走裁剪 agate（P1-P6，跳过 P7，P2 不可裁剪）。

---

## RM-AG0005 取消说明

**状态**：cancelled（2026-08-13）

**取消理由**：核实后确认**非缺陷**——机制已存在且实测有效：
- `state-machine.md:148` 收尾清单明确要求"调试服务/进程已停止"
- `dispatch-protocol.md:606-607` 要求 P8 产出列出临时服务/进程供主 Agent 清理
- TQC0001 READY 收尾**逐项实查发现并强杀了残留进程**（复盘自述"流程有效"）

冒烟验证的 finally-kill 是**项目侧实现细节**（每个项目冒烟方式不同，agate 不该规定具体实现），不属于 agate 协议 backlog。复盘结论本身是正面案例（收尾兜底生效），非缺陷。若后续要补强，可在 `state-machine.md:148` 加注"冒烟验证启动的进程须由验证者自行 finally-kill，不依赖收尾兜底"——属文档补强，不立项。

---

## RM-AG0007 详情

**UI/UX 质量机制缺失：agate 保证工程质量但不保证 UX 质量**

- **背景**：qtcalc 对比分析（review-qtcalc-basic-vs-qtcalc-comparison.md）——走 agate 的 qtcalc（B）在架构/测试/治理全面领先，但**表达式次显示、键盘输入、UI 样式三项 UX 反而不如没走 agate 的 qtcalc-basic（A）**。B 的 P2 明确"为可测试性让渡视觉打磨"。
- **根因（协议机制）**：
  - `ui_affected` 只触发 **E2E 交互功能测试**（state-machine.md:89-94），不要求视觉/交互质量
  - P2 的 plan-design-review 审的是**架构**（分层/可测性），不是**视觉稿/交互设计**
  - P3 TDD 鼓励 offscreen + objectName 契约 → 抑制视觉打磨
  - P6 视觉验收看"渲染成功"（截图/blocker），无多模态时退化为像素/OCR（RM-AG0004），无"美观/易用"维度
  - **全部 gate 是 exit code，无"用户主观体验"验收标准**
- **影响**：走 agate 的 UI 项目"功能正确但 UX 平庸"；agate 不阻止做 UX，也不要求、不度量、不评审 UX。
- **建议修复方向**：
  1. P1/P2 增加 UX 需求基线（把键盘输入/表达式显示/样式等写成 BDD 可测项 + 视觉验收项）
  2. P2 的 domains 含 frontend 时，plan-design-review 增加视觉/交互维度评审（不只架构）
  3. P6 对 UI 任务强制双证据（截图 + 行为日志）+ 视觉质量 checklist（对齐/间距/反馈/可用性）
  4. 与 RM-AG0004（无多模态视觉能力）关联，落地时一并考虑
- **归属**：独立任务（跨 P1/P2/P6 的协议增强），不并入 TAG0004（TAG0004 是脚本环境适配，本条目是质量机制）

---

## RM-AG0008 详情

**0→1 项目目录结构脚手架：agate 立项时应按最佳实践设计合理目录结构**

- **背景**（用户需求 2026-08-13）：项目从 0→1 开始时，项目文件夹可能还没建立。agate 应该能够按**最佳实践**设计出**合理的目录结构**，不要"东放一点西放一点"。合理的目录文件该建立的就可以建立。
- **现状**：agate 的 P0-brief 只写任务描述/风险/环境，**没有"项目骨架设计"环节**；P1 analyst 分析需求，P2 architect 设计**本次任务**的方案，但都不要求"设计整个项目的目录布局"。
- **问题**：0→1 项目若缺骨架设计，会出现——CMakeLists/源码/测试/文档/构建产物散落、阶段文件与工程文件不同步（qtcalc-basic 复盘问题 C：CMake 引用了尚未存在的文件）、后续每阶段往项目里"加东西"却无整体布局。
- **建议修复方向**：
  1. P1（或 P0）增加"项目骨架"产出：analyst/architect 按技术栈最佳实践输出目录树（如 C++/CMake：src/include/tests/docs/build/deploy；Web：src/components/hooks/pages/api 等）
  2. P2 的 files_to_read + P4 的上下文注入包含项目骨架，实现时遵循既定布局
  3. 骨架作为"第一个可验收产物"（P1 或独立前置阶段），后续阶段产出必须落在骨架布局内
  4. 提供模板（agate/assets/templates/ 下按技术栈的 skeleton-template）
- **归属**：独立任务（协议增加"项目骨架"阶段或产出），与架构演进（RM-AG0009）关联
- **落地（TAG0007，2026-08-20，v0.56.0）**：`P1-requirements.md` 新增可选字段
  `project_phase: bootstrap`（缺省 `established`，向后兼容）；`project_phase: bootstrap` 时
  P2 architect 除 `P2-design.md` 外须产出 `P2-skeleton.md`（含 `## 骨架声明` 标题），模板
  `assets/templates/skeleton-template.md` 用"候选目录集合（源码/测试/文档/构建/部署五类
  抽象标签）+ 项目侧技术栈声明填空区"参数化表达（不硬编码具体语言/框架目录名，ADR-003
  合规，黑名单回归测试覆盖）；`check-gate.py` `gate_p2` 新增判定分支（bootstrap 缺骨架
  exit 1，字段缺失/`established` 行为逐字节不变）。11 条 BDD 中 BDD-1~5 覆盖本条目，P6
  验收全 PASS。**未验证项（诚实说明）**：本次落地未实际跑通一个真实 0→1 新项目走完整
  P1→P4（TAG0007 自身是 established 项目，`project_phase` 字段未在自身声明），触发判据
  "谁来判定 0→1"仍是 P1 analyst 人工判断（与既有 `risk_level`/`domains` 判定方式一致，非
  本条目独有新风险，但机器化判定仍是未来可探索方向）。

---

## RM-AG0009 详情

**code-map + 架构演进纪律：新增代码要从架构设计与设计模式层面考虑**

- **背景**（用户需求 2026-08-13）：项目已正常开展时，要有 **code-map** 思路——能找到有效文件位置；当新增文件和代码时，要从**架构设计、设计模式**层面考虑，**不要用胶水一层一层砌砖块**，砌得老高、摇摇欲坠。
- **现状**：agate 每阶段（P2/P4）只对**本次任务**做设计/实现，**无全局架构视角**；P7 一致性只查本次任务范围。新增代码若不在架构约束内，会逐步偏离最初设计（架构漂移）。
- **问题**：
  - 缺"当前架构全貌"的维护物（code-map：模块/层/依赖方向/关键文件索引）——subagent 每次独立上下文启动，不知道项目里有什么
  - 缺"新增代码必须符合架构"的约束（新增文件放哪层、依赖方向、是否引入新抽象 vs 胶水堆叠）
  - 架构随版本演进的变更记录（重构成一等任务 TAG0002 已支持"重构类"任务，但缺"日常增量也要守架构"的防漂移机制）
- **建议修复方向**：
  1. **code-map 维护物**：项目工作区维护 `CODE-MAP.md`（或并入 `agents/project.md`）——模块/层/依赖方向/关键文件/约定；每次 P4 新增文件时更新；P7 一致性核对 code-map 与实际结构是否漂移
  2. **P2 架构演进检查**：新增/修改文件时，P2 必须回答"新文件属于哪层、依赖方向是否合规、是否复用既有抽象 vs 新砌胶水层"
  3. **gate 或 WARNING**：检测"新增文件数量/新增依赖方向"与 code-map 声明的偏离（如新的 include/import 方向违反分层）
  4. **设计模式约束**：P2 候选方案评审增加"设计模式合理性"维度（是否引入合适抽象，避免 if-else 胶水堆叠）
- **归属**：独立任务（协议增加 code-map 维护 + 架构演进纪律），与 RM-AG0008（骨架）、TAG0002（重构一等任务）关联
- **落地（TAG0007，2026-08-20，v0.56.0）**：`{AGATE_WORKSPACE}/agents/CODE-MAP.md` 作为
  项目架构全貌维护物（复用既有 `agents/` 子目录，未新增 WORKFLOW.md 第 10 个固定子目录），
  五字段（模块/层/依赖方向/关键文件/约定），模板 `assets/templates/code-map-template.md`；
  `P4-implementation.md` 新增「新增文件核对表」小节（implementer 逐个新文件填骨架归属列 +
  CODE-MAP 处理列 `[CODE_MAP_UPDATED]`/`[CODE_MAP_EXEMPT: 理由]`）；`consistency-reviewer.md`
  新增 CODE-MAP 核对职责（人工判断，不做跨语言静态依赖分析，ADR-003 合规）；`check-gate.py`
  新增两处判定：`gate_p4`（机制已采用但缺核对表 → WARNING 不阻断）+ `gate_p7`（
  `code_map_new_files_count`/`code_map_reviewed_count` 两层 pairing 硬校验，与既有
  DESIGN_GAP 判定结构对齐）。11 条 BDD 中 BDD-6~11 覆盖本条目，P6 验收全 PASS。agate 自身
  已 dogfooding 产出 `agate-workspace/agents/CODE-MAP.md` 实例。**未完全解决/已知遗留（诚实
  说明）**：① 依赖方向偏离检测走人工判断 + gate 强制"必须留痕"（`[CODE_MAP_DRIFT:]`/
  `[CODE_MAP_SYNC:]`），未做自动化静态依赖分析（P2 设计阶段已论证违反 ADR-003，非阻塞遗留，
  是既定方向）；② P2 设计模式合理性评审维度**未落地**（建议修复方向第 4 条未实现，留待
  未来任务）；③ 多 worktree/多任务并发更新同一份 `CODE-MAP.md` 的合并冲突机制**未设计**
  （P2 已声明为已知限制，比照 `CHANGELOG.md [Unreleased]` 现有处理方式，未新增锁机制）；
  ④ P7 一致性检查发现 `gate_p4`「## 新增文件核对表」子串判定在自指/dogfooding 场景存在
  假阴性（TAG0007 自身未对新增文件打标准 CODE-MAP 标记），登记 DEBT0017（open，留待后续
  任务修复为整行匹配 + 补齐自我应用）；⑤ CODE-MAP.md 路径解析用本地简化推导而非
  `agate_common.resolve_workspace` 权威函数，登记 DEBT0016（open，标准场景下已论证代数
  等价，非阻塞）。

---

## RM-AG0010 详情

**P2 gate 与 C8 映射表契约矛盾（TPV0090 复盘 M1）**

- **问题**：三层契约不一致——
  - `check-gate.py` P2 L323：**无条件**硬性要求 `P2-review.md` 存在且 status=approved（"P2 评审不可裁剪，必须派发独立 subagent 产出"）
  - `role-system.md` C8 表（L52-56）：backend 域 = "review（P4 后）"，**P2 无触发评审角色**（只有 frontend→plan-design-review、high→plan-eng-review、NEED_CONFIRM→plan-ceo-review 触发）
  - `phase-cards/P2-design.md` L91-96 C8 表：同样 backend 域无 P2 评审
- **后果**：backend 域（low/medium 风险）任务 P2 时，按 C8 表不派评审 → 无 P2-review.md → check-gate exit 1 拦截 → 主 Agent 被迫"自造评审派发"补文件（TPV0090 实测踩坑）
- **影响**：每个 backend 域 P2 都会踩（TPV0091 是 backend+frontend，frontend 触发评审没暴露）
- **建议修复方向（二选一，需设计）**：
  1. C8 表补一句"backend 域 P2 也派 review"（消除契约差，但增加评审开销）
  2. check-gate 对无 C8 触发角色的任务豁免 P2-review 硬性要求（但要保证 P2 评审不裁的原则不破——需定义"无角色时评审退化为 self-review 还是必须派通用 review"）
- **归属**：独立任务（机制契约一致性，涉及 check-gate.py + role-system.md + P2 卡片三层同步）。与 Q2（卡片 phase 契约，TAG0004 内）同类但独立

---

## RM-AG0011 详情

**check-gate P5 gate_commands 计数语义模糊（TPV0090 复盘 M2）**

- **问题**：`check-gate.py` L424，`P5*` 前缀命令都计入 P5 命令数，WARNING "P2 声明了 N 个 gate_commands.P5 命令，请确认已全部执行"。当 P2 声明 `P5/P5_cli_remote/P5_serial` 时计数 3，但实际是"1 主 + 2 辅助"——WARNING 语义模糊，易误解。
- **影响**：轻微（WARNING 不阻断，全执行就通过），但理解成本高，可能误导主 Agent。
- **建议修复方向**：脚本区分"主命令"与"辅助命令"（如 `P5_*` 后缀为辅助），WARNING 文案区分"N 个 P5 命令"与"M 个辅助命令"。
- **归属**：可随 RM-AG0010 或攒批小任务。

---

## RM-AG0012 详情

**自定义角色机制两瑕疵（角色体系验证实测，2026-08-13）**

- **背景**：评估"自定义角色机制是否好用"时实测发现——机制本身可用（模板完整、render 脚本支持 execution-roles/ 与 review-roles/、方法 B 稳妥），但有两个瑕疵：
- **瑕疵 1（模板）**：`agate/assets/templates/dispatch-prompt.md` L10-13 无条件注入"Review 角色特别指令"（产出文件 Header `status:` draft → approved/rejected/needs-revision）。该指令对**评审角色**是必需的，但对**执行角色**（implementer/analyst/test-designer 等）也被注入——执行角色不产评审文件，status 字段语义混乱。实测：render db-specialist（执行角色）后产物含"Review 角色特别指令"。修复方向：按角色类型条件注入（type: review 才注入 status 指令）。
- **瑕疵 2（脚本）**：`agate-render-dispatch-prompt.py` L126-128 角色文件不存在时报错到 stderr，但 **exit 0**（实测 `nonexist-role` → 报错但 exit 0）。主 Agent 可能忽略 stderr 继续走 → 派发失败无声。修复方向：角色文件不存在时 exit 非零（如 exit 2），与"渲染成功"区分。
- **归属**：攒批小任务（模板条件注入 + 脚本 exit code，单点低风险）。

---

## RM-AG0013 详情

**阶段卡缺"同类扫描/影响面梳理"机制层要求（阶段提示词核查，2026-08-13）**

- **背景**：核查 P0-P8 阶段提示词（phase-cards/*.md）时发现——所有阶段卡均无"同类扫描/全仓 grep/影响面梳理/联动"要求。agate 历史多次栽在"修一处漏同类"（M4/M5 的 `[:：]` 只修 check-p6-format.py:84 一处、Q2 只修 P5 卡、TPV0090 backend 域反复踩 P2 契约）。
- **现状**："同类扫描强制要求"只存在于 TAG0005/0006/0007 三个 task 的 P0-brief 里（局部、一次性），**机制层（阶段卡）缺失**——未来其他任务不会有此要求。
- **建议修复方向**：
  1. **P0 卡片**：加"同类/影响面预判"——写 P0-brief 时识别"这个改动会牵动哪些同类/联动处"
  2. **P1 卡片**：加"同类扫描"到产出规格或常见错误——analyst 建立 BDD 时 grep 全仓同类，纳入需求
  3. **P2 卡片**：加"影响面梳理"——architect 画改动影响面（如 ui_affected 64 处消费点），确保联动点同步
- **范围界定（2026-08-13 用户确认）**：**不属于 TAG0005/0006/0007**——那三个 task 只做各自 roadmap 条目的修复（带 P0-brief 已有的局部同类扫描质量保障）；本条目是**协议本体阶段卡增强**，独立 backlog，另行立项（改 phase-cards/*.md 触发 SELF-GATE）。
- **归属**：独立任务（阶段卡协议增强），或并入未来"协议机制增强"类任务。

---

## RM-AG0014 详情

**跨平台/外部环境验证的机制边界（TAG0005/0009 复盘核实，2026-08-14）**

- **背景**：TAG0009 在 Windows CI 排障拉了 11.7 小时（78→29→全绿），复盘归因于"supplementable 是声明非协议"。核实后修正——**主因是机制误用，不是机制缺失**：
- **核实 1：机制误用**——协议已有 `verification_env`（dispatch-protocol.md L884-886）专用于"环境依赖"场景（debug server、测试数据库、临时端口），触发条件含"P0-brief known_risks 含环境依赖"。TAG0009 的 P0-brief **声明了"无法实测 Windows 靠 CI matrix 兜底"**（满足 verification_env 触发条件），但 P1 实际把"真 Windows CI"标成了 `supplementable`（capability_requirements 三态，用于**能力缺失**如缺 vision/skill）——**用错了机制**。跨平台验证是"环境依赖"，不是"能力缺失"。
- **核实 2：真协议空白**——`verification_env` 只定义"如何声明环境"，**没有定义"环境验证失败后怎么办"**：无 CI 轮次预算、无止损轮次、无"一次 CI 验证多个假设"的批处理要求、无 READY 后外部问题归属（原任务补丁 vs 新任务）。11.7 小时拉锯的根源在此。
- **建议修复方向**：
  1. **明确 supplementable vs verification_env 边界**：P1 卡片 + analyst 角色加注——"能力缺失"用 supplementable，"环境依赖/需外部环境验证"用 verification_env；跨平台验证属后者
  2. **补 verification_env 的失败处理协议**：本地无法验证的项，P1 声明时同时列"可验证清单 vs 不可验证清单"；设定每轮 CI 验证多假设的批处理要求；设止损轮次（如 3 轮未收敛必须升级汇报）；定义 READY 后暴露外部问题的归属（补丁 vs 新任务）
  3. **CI 轮次预算进 P1**：risk_level 或专门字段记录"预计外部验证轮次"，让主 Agent 和用户对总时长有预期
  4. **环境准备职责边界（TPV0093 回流，RM-AG0023，2026-08-17 补充）**：verification_env 定义"如何声明环境"，还要补"**谁负责准备环境**"——P5/P6 需运行环境（debug server/测试数据库）时：①主 Agent（P0-brief debug_env 声明，负责启动/维护/关停）还是 subagent（自启无防护 → 卡死）？②多个 subagent（前端+后端）各启各的 debug → 冲突/资源竞争？**建议：环境启动/维护/关停归主 Agent（或 P0-brief 明确单一方），subagent 只消费不启动**；多 subagent 需共享环境时主 Agent 统一启动 + dispatch-context 注入环境访问方式。落点：dispatch-protocol verification_env 节 + P5/P6 卡片
  5. **subagent 能力探测与传递（2026-08-17 用户讨论补充，通用机制扩展）**：supplementable 传递规则（dispatch-protocol L1184）只解决"任务级声明 + 派发注入"，但**主 Agent 能力 ≠ subagent 能力**（主可能无 vision、sub 有，反之亦然），且**平台不暴露 subagent 能力**（Task 工具不返回）。补"**subagent 级能力自查 + 失败回退**"：①派发时 prompt 要求 subagent **先自查能力**（"你有 vision 能力吗？没有就报告，不要静默假设"）；②subagent 能力不可用 → **报告主 Agent**（非静默失败）→ 主 Agent 降级（双证据/像素/人工）或换路径（主 Agent 亲自 / 换 subagent 类型）；③**不写死具体工具**（vision-engine 只是本机例子，项目可能有其他视觉能力）——能力探测按三态（available/supplementable/GAP），GAP 才降级。落点：dispatch-protocol supplementable 规则扩展 + dispatch-context 能力自查要求 + capability_requirements 三态细化
- **归属**：独立任务（协议机制增强：dispatch-protocol + P1 卡片 + analyst 角色），与 RM-AG0013（阶段卡同类扫描）同属"协议机制增强"簇。

---

## RM-AG0015 详情

**文档脚本名引用漂移无 gate 兜底（TAG0010/0011 复盘 + 实测验证，2026-08-15）**

- **问题**：`check-protocol-consistency.py` 的 CHECK 2 引用存在性检查用 `REF_RE = (?<![\w/])((?:docs|assets|scripts)/[A-Za-z0-9_./\-]+\.(?:md|sh|ya?ml|py))`（L238）——**只匹配带 `docs/` `assets/` `scripts/` 前缀的相对路径引用**。协议文档（phase-cards/rules/assets）里大量使用**裸脚本名**（`check-gate.py`、`check-tdd-red.py`，无前缀），实测 `'check-tdd-red.py 确认'` → 正则匹配 `[]` → **完全不被捕获**。脚本被删/改名后文档漂移，consistency 0 ERROR 照过。v0.46.0 的 phase-cards 26 处过时 .sh 引用就是实锤（已修但无 gate 防复发）。
- **问题 2（同批）**：`PROTOCOL_FILES`（L52-64）只含 11 个文件 + `agate/assets/` 目录，**不含 `agate/phase-cards/`、`agate/rules/`** → 这些必读卡引用不存在文件时按"非协议文件"宽松降级 WARNING 而非 ERROR。
- **问题 3（同批，2026-08-15 补充，经数据核查修正）**：`NARRATIVE_DIRS`（L74）按**目录**粗分，未按**文件性质**分——导致两类误配：① 历史目录（`archived/` 62.7% 引用漂移、已完成 task 42.7% 漂移）若严格 = 误报海啸；② 活文档（`roadmap.md`/`active-tasks.md`/`debt/`/进行中 task）若宽松 = 漂移漏网（实测：审查报告引用已归档 `archived/docs-2026-08/plans/agate-test-plan-2026-07-01.md` 的原路径触发 ERROR，改归档路径才通过；进行中 task 引用已删脚本不会被抓）。**按文件性质分类**：严格（活文档，引用必须真实）= roadmap.md / active-tasks.md / debt/ / 进行中 task（phase 非 READY/DONE）；宽松（历史/参考，漂移是常态）= archived/ / reviews/ / plans/ / 已完成 task（phase = READY/DONE）。
- **建议修复方向**：
  1. **新增 CHECK 10**：扫描协议文件中的脚本名引用（裸名 + 相对路径），对照 `agate/scripts/` 实际文件，漂移报 ERROR。豁免：UPGRADING 迁移对照表（旧→新命令对照写旧名是有意保留）、assets/formatters/（仍为 sh）、3 个 hook 薄壳（pre-commit-gate.sh 等）、count-tests.sh
  2. **phase-cards/rules 入 PROTOCOL_DIRS**：把 `agate/phase-cards/`、`agate/rules/` 加入协议目录，享受严格引用检查
  3. **NARRATIVE_DIRS 按文件性质重组**：`agate-workspace/debt/` 移出宽松（evidence 应指向真实路径，债的证据不能是死的）；`archived/ reviews/ plans/` 保持宽松（历史/参考，漂移是常态，实测 62.7% 漂移严格=误报海啸）；`roadmap.md`/`active-tasks.md` 保持严格（活看板，引用应真实）。基线已确认（2026-08-15 0 ERROR）
  4. **进行中 task 动态分类**（并入 CHECK 10 实现，2026-08-15 用户确认）：CHECK 2 扫描 `tasks/` 时读 `{task}/.state.yaml` 的 phase——phase ∈ {READY, DONE} 宽松，否则严格。进行中 task 引用已删脚本/归档路径 = 前提漂移 → ERROR 暴露（复用 agate-state-get.py 读取，TAG0013 的 .sh 引用实测会被抓）
- **验证口径**：新增一致性测试——协议文件引用已删脚本名 → ERROR；引用现存脚本 → 通过；UPGRADING/formatters/薄壳豁免路径不误报
- **归属**：独立任务（协议机制增强），与 RM-AG0013/0014 同簇。

---

## RM-AG0016 详情

**subagent 派发编排机制（全阶段，TAG0010/0011 复盘 + 用户扩展，2026-08-15）**

- **背景**：TAG0010 批次 0 卡死（agate_common 整库 + ci-gate-backstop + 3 bats 一次派发，用户中止）；TAG0011 拆 19 批后零卡死。复盘 §3.1 称"P2 批次设计有效"，但**协议本身没有任何批次粒度机制**——"表 E 批次设计"是任务内部临时产物，非协议要求。工作量高的形态不限于 P4——P1/P2 单发 architect/analyst 扛整任务、P3-P6 分散的"按包并行"（P3/P4/P5/P6 卡片各写各的）、多包 P8 releaser 单发，都可能过载。
- **根因**：「任务粒度指引」只存在于 `dispatch-protocol.md` L639-663（产出 ≤3 文件 / 输入 ≤3 个），**无任何其他文件引用它**（P2-design.md / architect.md / 派发模板均无）。且只覆盖"数量上限"，**无工作量评估方法、无编排模式定义、无并行规则**（上限/失败处理/共享文件）。P2 architect 设计批次时看不到粒度约束，主 Agent 派发时靠记忆——渐进披露下不一定读到 dispatch-protocol。
- **现状核查**（全阶段）：
  - P3/P4/P5/P6 有"按包拆分并行"（各卡片独立定义，非统一机制）
  - P7 明确不拆分（一致性需跨文件对照）
  - **P1/P2 无任何拆分/编排机制**——P2 恰是最需要"先理解后拆"的阶段（architect 要先读 P1 全貌才能规划后续批次）
  - 并行规则分散且缺：无并行上限（平台并发 + 主 Agent 上下文）、无并行失败处理（失败批单独 retry vs 全批重跑）、无共享文件统一约束（仅 P4 有）
- **建议修复方向**（统一机制，全阶段适用）：
  1. **工作量评估**：复杂度 = 产出规模/输入规模/改动性质/耦合度/认知负荷 五维评级 → low/medium/high
  2. **五模式编排**：
     - 模式 1 单发（low）：一个 subagent 直接做
     - 模式 2 静态拆批（medium）：批次表（P2 预设计 或 本阶段派发前设计），按批执行
     - 模式 3 并行（无依赖且 ≤medium）：多 subagent 并行 + 共享文件后处理
     - 模式 4 先理解后拆（high/结构不明）：侦察 subagent 读全貌产出拆分方案 → 按方案派执行（并行/串行）→ 合并（轻量拼装由主 Agent/单 subagent；重量整合派整合 subagent）
     - 模式 5 串行链（有依赖）：分批串行
  3. **并行规则统一**：并行上限默认 3（可配置）；失败批单独计 `retries[Pn]` 不重跑成功批；各批只改自己范围、共享文件由主 Agent 统一后处理（P4 约束推广到全阶段）
  3.5 **运行时管控（TPV0093 回流，RM-AG0023）**：①**timeout_seconds 字段**——gate_commands/dispatch_plan 声明命令时同时声明预期时长（如 `P5_e2e.timeout: 600`），派发时硬编码到 subagent 命令；**阈值须合理**（pytest 全量 ~70s/CDP E2E 需更大，不能低到长命令误判失败）+ **执行留痕**（timeout 判定基于真实执行，不拍脑袋）；②**dispatch-prompt 超时兜底节**——"每个 bash 命令必须设 timeout（≤预期时长×1.5）；超时→停止+写 progress 返回；遇非预期失败→记录后返回主 Agent，禁止自行深入诊断"；③**资源密集型默认串行**——backend 全量 pytest（xdist）+ frontend 全量 vitest 属高资源命令，默认串行，需并行时评估 CPU/IO 竞争；④**progress 心跳扩展**——每个 bash 命令**前**写 progress（`[HH:MM] 开始执行: ...`），主 Agent 可判断 subagent 是否卡在命令中（TPV0093 实证：卡死时命令执行中不写 progress，心跳失效）
  4. **落地位置**（单一权威源）：dispatch-protocol.md 新增「派发编排机制」节（升级扩充现有任务粒度指引）；P2-design.md 新增 `dispatch_plan:` 机器字段；各阶段卡片加"编排模式"引用（指向权威节，不重复定义）；dispatch-prompt.md 内联"产出>3 或输入>5 必须分批或说明"兜底
- **验证口径**：`dispatch_plan:` 字段可被 gate 校验（复杂度/模式/并行上限一致性）；派发模板约束主 Agent 每轮可见；模式 4 流程有测试覆盖（侦察→执行→合并 三阶段）
- **参考实施计划（2026-08-15）**：`agate-workspace/plans/agate-dispatch-orchestration-20260815.md`（已通过 plan-eng-review 三轮评审，approved，2026-08-15）——含字段契约（frontmatter 单行 flow YAML + op `dispatch_plan` 子进程读取 + JSON 输出 + 不入 frontmatter-check schema）、6 个 Task（TDD 驱动）、验收标准。实施本条目时作为**参考输入**，不是替代。
- **⚠️ 阶段完整性声明**：**有实施计划 ≠ 裁剪 agate 阶段**。本条目作为任务执行时，仍须走完整 agate 流程（P0 立项 → P1 需求基线 + BDD → P2 设计 → … → P8 发布），P1/P2 须对照本 roadmap 详情 + 参考计划重新产出当前任务自己的需求基线与设计（可引用计划内容，不可跳过阶段）。计划文档只提供"做什么、怎么落地"的既有分析，不豁免本任务的质量 gate。同理适用于其他含参考计划/设计文档的条目。
- **归属**：独立任务（协议机制增强：dispatch-protocol + P2-design.md + 各阶段卡片 + 派发模板 + 角色文件），与 RM-AG0013/0014/0015 同簇，工作量最大，建议单独立项。

---

## RM-AG0017 详情

**self-gate 触发面缺仓库根级文档（TAG0010/0011 复盘，2026-08-15）**

- **问题**：`commit-msg-self-gate.py` 的 `_SELF_GATE_RE`（L38-40）覆盖 `agate/scripts/*.sh|*.py`、`agate/*.md`、`agate/*/*.md`、`SELF-GATE.md`——**不含仓库根级文档**：README.md / AGENTS.md / CHANGELOG.md。
- **影响**：改仓库根级协议文档（README 门面、AGENTS 开发指引）不触发 self-gate WARNING，绕过语义审查。本次文档体系更新（README/AGENTS 重写）即未走独立评审。
- **注意**：复盘原文称"SELF-GATE.md 不在触发面"是**错误**（实测正则包含它）——本条目只补 README/AGENTS，CHANGELOG 变动频繁且非协议语义，豁免。
- **建议修复方向**：`_SELF_GATE_RE` 扩展匹配 `README.md`、`AGENTS.md`（CHANGELOG.md 豁免，理由：频繁变动 + 非协议语义）。SELF-GATE.md 已覆盖，不加。
- **验证口径**：新增测试——staged 含 README.md/AGENTS.md → self-gate WARNING 触发；CHANGELOG.md → 不触发
- **归属**：独立任务（脚本 + 测试），低优先级，可与 RM-AG0015/0016 攒批。

---

## RM-AG0018 详情

**复盘/评审发现未接 tech-debt 登记触发点（独立观察 + DEBT0001 破冰，2026-08-15）**

- **背景**：TAG0001 技术债闭环（v0.43.0）建成后，`agate-workspace/debt/tech-debt.md` **零登记**（目录都不存在）。复盘/评审发现的缺陷只写进复盘文档或 roadmap backlog，从不走 DEBT 路径。独立观察者指出：复盘自己发现"文档脚本名引用漂移无 gate 兜底"（CHECK 10 缺口）并建议修复，但没登记进刚建好的技术债系统——机制建好了，发现渠道没接上。
- **根因**：tech-debt 只有 **retreat 回退**一个自动触发渠道（`check-debt.py --retreat-coverage` 强制登记 source: retreat）。**review / retrospective 来源无登记钩子**——发现者直接把缺口写进复盘/roadmap 就完事，tech-debt 无感知。这不是"习惯问题"，是**机制缺触发点**（review/retrospective 无法机器检测，设计上就没强制，但可在模板层加要求）。
- **本次处置（已落地，2026-08-15）**：
  1. **DEBT0001 登记**：`agate-workspace/debt/tech-debt.md` 首条真账（CHECK 10 缺口，source: retrospective，task_id: RM-AG0015 关联），`check-debt.py` 校验通过——tech-debt 从零破冰，验证系统真实可用
  2. **postmortem-template.md 加"技术债登记"核对行 + 机制说明**：复盘/评审发现缺陷或缺口（影响验收真实性或让未来变更更贵）→ 必须登记 DEBT 或 roadmap backlog，二选一注明去向；未登记 = 机制缺口（引用 DEBT0001 教训）
- **建议修复方向**：
  1. **模板层触发**（已做）：postmortem-template 核对清单加"技术债登记"行——复盘时强制核对"本次发现是否登记了"
  2. **可选增强**：`check-retrospective.py`（P2.12）输出加一行提醒"复盘发现的新缺口请登记 DEBT/roadmap"（纯提醒不拦截，与 P2.12 精神一致）——是否做可评估
  3. **克制原则**：不做"发现必须登记 DEBT"的硬 gate——tech-debt-template 三分法明确"不影响验收也不影响未来成本的不登记"是合法出口，硬登记会让登记簿变垃圾场
- **归属**：本条目主体（模板层 + 提醒）已随本次处置落地，**剩余可选增强**（check-retrospective 提醒）低优先级，可与 RM-AG0017 攒批。

---

## RM-AG0019 详情

**P0-brief 时效性验证缺失（用户提问，2026-08-15）**

- **问题**：P0-brief 是**立项时点的快照**（task/known_risks/executor_env/env_constraints 反映当时状态），状态机把它当恒真前提——P0 完成即锁死，之后任何阶段不再回头校验。任务立项后搁置再启动时（如 TAG0008：8-13 立项写 .sh 路线，8-15 启动时 TAG0010 已全量 Python 化），P0-brief 前提可能已与最新项目状态漂移。若直接按错误 P0 推进实施，产出是**放大版且错误的 task**。
- **现状核查**（无此机制）：
  - P0 卡片「环境自检」（P0-orchestrator.md L29-34）：只查 debug 环境/测试框架/浏览器**运行时可用**，不查 P0-brief 内容是否过时
  - P0 推进条件（L42-44）：四字段齐全 + 环境自检 + 看板行——全是"是否做了"，无"前提是否仍成立"
  - P1 输入校验（P1-requirements.md L30/35）：P0-brief 完成 + 作为输入——**P1 在过时基础上工作**
  - state-machine L77：`P0 --[P0-brief 完成，四字段自查通过]--> P1`——无时效维度
  - 现有 `env_state` 环境一致性验证（state-machine L300-306）只覆盖**运行时资源**（URL/端口），不覆盖**立项前提**（技术路线/依赖/风险）
- **问题分层**：
  1. **检测缺失**：无环节检测"P0-brief 前提 vs 当前状态"是否漂移
  2. **更新缺失**：检测到漂移后，无流程定义"如何更新 P0-brief 并重新进入决策"（轻更新 vs 重新立项/可行性分析）
- **建议修复方向**：
  1. **P0 → P1 前提校验**：启动（含搁置后启动）时，主 Agent 对照当前项目状态核对 P0-brief 四字段前提（技术路线/依赖/风险/环境）是否仍成立；有漂移 → 更新 P0-brief（标注更新日期 + 变更点）
  2. **重启动判断**：漂移严重（技术路线全变/前置任务完成改变依赖）→ 需重新立项分析/可行性分析，而非直接 P1
  3. **P1 analyst 职责扩展**：需求质疑前先校验 P0-brief 前提，发现过时标记 `[P0_STALE]` 交主 Agent
  4. **落点**：P0 卡片加"前提时效性自检" + state-machine P0→P1 转移条件加"前提验证" + P1 卡片加"P0-brief 前提校验"
- **验证口径**：搁置后启动的任务，P0-brief 前提漂移被检测 → 更新或重立项；P1 在验证过的 P0-brief 基础上工作
- **归属**：**并入 TAG0012**（2026-08-15 决策）——改动域与 TAG0012 高度重叠（P0/P1 卡片 + analyst + dispatch-protocol/state-machine），且与 RM-AG0014 同类（声明有时效处理无）；分开做会两轮改同文件。实施时 P1 须按"哪些卡/哪些节"组织 BDD，与 RM-AG0013/0014 一并规划。

---

## RM-AG0020 详情

**复盘机制统一（TAG0013/0014 复盘讨论，2026-08-16）**

- **问题**：复盘机制在协议层面残缺且不自洽：
  1. **模板缺正文结构**：`docs/reviews/` 下的 `postmortem-template.md`（→ 已于 TAG0015 迁移至 agate/assets/templates/retrospective-template.md）只有"机制触发核对清单"（retry/SCOPE+/gate 等是否触发），**无复盘正文结构**（做得好的/发现的问题/改进措施）——正文靠执行者临场拼（TAG0013 复盘 84 行是拼出来的，非模板定义）
  2. **内容无价值标准**：不定义"什么值得写"——易沦为流水账（复述 P1-P8 过程）/自我表扬（只写做得好的）；有价值的内容是"机制缺口 + 可复用模式 + 归因到可行动层面的问题"
  3. **标的矛盾**：`check-retrospective.py`（P2.12）只在**异常模式**（retry 超限/SCOPE+/override）时提醒复盘；但正常任务（TAG0013 无 retry）也写了复盘（因发现机制缺口）——无统一标的定义
  4. **路径矛盾（三处不一致）**：复盘是**该 task 的产物**（绑定具体 task，内容全是该 task 的事，与任务内 P{n}-review.md 同类）→ 应放 `{AGATE_WORKSPACE}/tasks/{Txxx}/`（如 `{Txxx}/retrospective.md`，与 P1-review.md 等并列）；但实际先例（TAG0013/0014）写在 `docs/reviews/retrospective-*.md`（老布局习惯），check-retrospective 又提示 `docs/releases/v{version}-retrospective.md`——三个位置互不一致。**区分**：工作区顶层 `{AGATE_WORKSPACE}/reviews/` 放**跨任务评审**（alignment-review / plan-review 等独立评审报告，非绑定具体 task）；task 内复盘与 P{n}-review.md 同类，归 `tasks/{Txxx}/`。postmortem-template.md 在 docs/reviews/ 合理（模板描述流程规范，非流程产出）（→ 已于 TAG0015 迁移至 agate/assets/templates/retrospective-template.md）
  5. **归因纪律缺失**：不区分"执行错误（agent 没遵守规则 → 修纪律）" vs "机制缺口（协议没定义 → 修协议）"——归因错层，措施落空（如把协议缺陷误判为执行粗心）
  6. **产出流向缺失**：复盘发现机制缺口 → 应流向 roadmap（RM 条目）或 DEBT 登记，但无强制/约定（check-retrospective 提醒行已加，TAG0018）
- **建议修复方向**：
  1. **复盘正文结构模板**：事实基线（客观数据）/ 做得好的 + 可复用模式（问"该固化进协议吗"）/ 发现的问题（分层归因：管理/技术/agate 机制/agent 执行，标注"执行错误 vs 机制缺口"）/ 改进措施（落到文件/字段/gate）/ 核对清单（沿用 postmortem-template）
  2. **标的定义**：①异常模式（retry 超限/SCOPE+/override）→ 强制 ②发现机制缺口（任何任务）→ 强制 ③高价值任务（大型/跨模块/首次新做法/用户要求）→ 建议。正常完成且无机制发现 → 可不复盘
  3. **路径统一到 task 产物**：复盘产出放 `{AGATE_WORKSPACE}/tasks/{Txxx}/retrospective.md`（复盘是绑定该 task 的产物，与任务内 P{n}-review.md 同类——2026-08-16 用户判断）；check-retrospective 输出同步；工作区顶层 `reviews/` 保留给跨任务评审（alignment-review/plan-review）；postmortem-template.md 保留在 docs/reviews/（模板描述流程规范，非流程产出）（→ 已于 TAG0015 迁移至 agate/assets/templates/retrospective-template.md）。已存在的 docs/reviews/retrospective-*.md 存量复盘迁移到 `tasks/{Txxx}/` 或标记旧布局
  4. **归因纪律 + 产出流向**：每条问题标"执行错误/机制缺口"；机制缺口 → 立 RM/DEBT；执行偏差 → 更新角色文件/派发模板/阶段卡
  4.5 **项目资产沉淀（2026-08-17 用户补充）**：复盘"做得好的/可复用模式"节要**区分两类可复用资产并明确流向**——①agate 机制可复用 → 回馈 agate（RM-AG0021）；②**项目可复用资产**（临时命令/脚本如 make/run-e2e、经验教训如 xdist flaky/timeout 陷阱）→ **提炼到项目基础设施（Makefile/scripts/）+ 项目记忆（agents.md/project.md）**。复盘模板强制问："本次产生的临时命令/脚本/经验，哪些该沉淀为项目固定资产？沉淀到哪？"——解决"agent 很难自主发现可提炼资产"的盲区（TPV0093 复盘：run-e2e-tests.sh 无 timeout 是临时脚本，应提炼为项目基础设施并加防护；flaky 应记 agents.md）
  5. **事实依据三层（2026-08-16 补充，核心）**：复盘的机理分析（为什么这么做）不能只靠 git log（结果级）——因果链在主 Agent/subagent 的 session 里，session 会 compact 导致事实源丢失。按可靠性分层：
     - **L1 仓库落盘（永久）**：git log / 产出文件 / orchestrator-log / progress.md
     - **L2 会话 checkpoint（任务期间持续落盘，新增）**：防 compact 的核心保障——orchestrator-log 从"只记决策"扩展为"决策 + 依据"（每次派发记"给了哪些输入/为什么"、每次 gate 判定记"基于什么"）；每个阶段 gate 通过时落盘 `P{n}-checkpoint.md`（本阶段异常/关键判断/subagent 表现）；P8 完成时先落盘 `task-session-summary.md`（任务级过程摘要）
     - **L3 平台 session 导出（补充，可能已 compact）**：OpenCode / Claude Code 会话历史可导出，作补充事实源，不作为依赖。**OpenCode 提取指南已实现**：`docs/reviews/opencode-session-extraction-guide.md`（TPV0093 验证——opencode.db SQLite 表结构/主会话与 subagent 识别/part 工具调用提取/`$.state.time` 卡死定位/证据包隔离大库）
  6. **复盘时机前置（2026-08-16 定稿）**：**过程摘要（L2）在任务完成时立即落盘（趁 session 完整）**，正式复盘在 PR merge main 后基于摘要写——防止 session compact 后事实源丢失。时机链条：`P8 完成 → 落盘 task-session-summary.md → PR merge main → 基于摘要写正式复盘 → 登记 RM/DEBT`
  7. **平台导出工具书（2026-08-16 补充，可做）**：产出平台 session 导出指南（各平台 session 存储位置/导出方法/如何定位某次 subagent 派发过程）。找对方法即可用，不作协议硬依赖
- **验证口径**：复盘文档含"做得好的/发现的问题/改进措施"三节 + 每条问题标归因层面 + 措施写落点；check-retrospective 提示路径与实际一致；复盘文档"事实依据"节列出 L1/L2/L3 来源；长任务复盘能在 session compact 后仍写出完整因果链（L2 落盘生效）
- **归属**：独立任务（协议机制增强：postmortem-template + check-retrospective.py + orchestrator-log 扩展 + checkpoint 落盘 + 复盘文档规范 + session-export-guide），与 RM-AG0018（tech-debt 登记触发点）同簇。

---

## RM-AG0021 详情

**agate 跨项目反馈机制（TAG0014 复盘讨论，2026-08-16）**

- **问题**：其他项目用 agate 实施时的复盘，其中**归因到 agate 机制层/agent 执行层**的问题（如"CHECK 10 漏检裸名"、"主 Agent 未遵守粒度指引"）对 agate 项目组有直接价值（修复惠及所有项目），但**没有机制回馈**。协议无遥测/反馈（rg 确认零命中）。
- **内容边界**（只回传 agate 相关，不涉项目敏感信息）：复盘文档的"发现的问题"已标归因层面——**归因含 agate（机制缺口/执行偏差）的条目才回馈**；归因到管理/技术层（项目自身，如"我们 DB 迁移写错了"）的不回馈。敏感/隐私保护 = 只回传 agate 归因条目，不传整个复盘。
- **建议修复方向**：
  1. **结构化 agate 反馈节**（层 0 产出结构化）：复盘文档加 frontmatter 机器字段（`mechanism_issues`/`execution_issues`/`feedback_ready`）+ `## agate 反馈` 结构化节（每条 = 一个候选立项：问题/归因/建议/涉及版本）——项目写这节时天然知道内容边界
  2. **提取脚本 `agate-feedback.py`**：解析复盘文档的"agate 反馈"节 → 匿名化（去项目名/路径）→ 生成结构化 JSON → 提示提交（手动/半自动，如 gh issue / PR）
  3. **开关**：`.agate.env` 或配置文件 `AGATE_FEEDBACK=on/off`，**默认 off（opt-in，隐私优先）**；关闭时完全不提取不提交
  4. **回传通道**：提交到 agate 仓库（issue/PR）或结构化目录；agate 项目组收到后可直接立 RM/DEBT
- **分阶段**：① 复盘模板加结构化反馈节（内容边界机制先建立）② `agate-feedback.py` 提取+匿名化（手动触发）③ 全自动遥测（价值验证后可选，需 opt-in 明确）
- **⚠️ 触发方式（2026-08-17 修正）**：TPV0093 回流实证——回流是**用户主动要求外部项目写复盘**才触发，**非项目自发回馈**。RM-AG0021 的"回馈通道"（项目复盘→提取→提交）依赖外部项目**愿意做**，而外部项目通常不会主动为 agate 写复盘（无动机）。**设计修正**：反馈机制的触发源主要是**用户/agate 项目组推动**（要求外部项目复盘时提醒其登记 agate 反馈节），而非"项目自动回馈"假设。`agate-feedback.py` 的价值在"把复盘里散落的 agate 归因条目结构化提取"，降低回馈成本，但不解决"外部项目没动机复盘"的根因——后者靠用户推动 + 反馈节模板引导。
- **验证口径**：复盘文档含可解析的"agate 反馈"节；`agate-feedback.py` 正确提取且不含项目敏感信息；AGATE_FEEDBACK=off 时不产生任何输出
- **归属**：独立任务（协议机制增强：复盘模板 + 提取脚本 + 开关），与 RM-AG0020（复盘机制，反馈的内容来源）关联，依赖 AG0020 的复盘结构化产出。

---

## RM-AG0022 详情

**协议规则结构化层（层 1，TAG0014 复盘讨论，2026-08-16）**

- **问题**：agate 协议本体是自由文本（WORKFLOW/dispatch-protocol 等 8000+ 行 markdown），但**真正消费它的是 agent**——agent 每轮要"读全文 → 理解 → 提取规则"，上下文开销大、易歧义、理解漂移（同一规则不同段落表述不同）。用户痛点："受够了人类本身不太看的文档也用自由协议，导致 agent 摩擦过多"。gate 机器可判定性只做到了"gate 输出"，没做到"协议定义"。
- **现状基础**（层 0 已有）：task 产出结构化已有（frontmatter schema + 20 个机器字段 op + dispatch_plan），证明"机器读结构化、人读自然语言"的分层可行。层 1 是把**协议规则本身**（非 task 产出）也结构化。
- **建议方向**（需先设计 schema 方案再立项，**本条目仅为方向记录**）：
  1. **规则抽离**：`phases.yaml`（P0-P8 阶段契约：gate 命令/产出文件/转移条件）、`dispatch.yaml`（派发模板结构/粒度上限/并行规则）、`roles.yaml`（角色→阶段→输入/产出映射）、`markers.yaml`（标记名/触发条件/gate 行为枚举）
  2. **并存**：结构化定义 + 自然语言解释并存——机器读 yaml（规则快照，确定性），人读 markdown（叙事/理由/教训）；一致性由 gate 校验（扩展 check-protocol-consistency.py：yaml vs md 同步）
  3. **定义生成（层 2，可选进阶）**：从 yaml 自动渲染文档/派发 prompt——根治"双源手动同步"（TAG0014 N6 修复的痛点）
- **价值**：agent 读 yaml 快照而非全文 → 上下文开销从"读全文"降到"读 schema"；规则变更只改 yaml + 自动同步文档 → 消除双源漂移
- **⚠️ 规模与风险**：改变 agate 根本形态（纯文档 → 文档 + 结构化定义），工作量大、需专门设计（yaml schema 方案、agent 消费方式、与现有 md 的关系）。**不在近期任务内做**；先由 RM-AG0021（复盘/反馈结构化，层 0 增量）落地验证"结构化产出"收益，再推进层 1。
- **归属**：独立大方向（协议架构演进），需专门设计规划后立项，不拆入现有任务。

---

## RM-AG0023 详情

**subagent 运行时管控（TPV0093 跨项目反馈回流，2026-08-16/17）**

- **来源**：**用户主动要求 PeekView 项目组写 TPV0093 复盘**（非其自主识别）——复盘发现 3 次 subagent 卡死等 agate 机制缺口 → **经 RM-AG0021 跨项目反馈机制回流**（第一个回流案例）。**说明**：回流依赖外部项目愿意/被要求写复盘，非自动机制——RM-AG0021 的"主动回馈"设计仍需在反馈机制中明确（当前是用户推动，未形成项目自发的回馈通道）。复盘全文存外部（PeekView 侧），agate 侧记录结论与流向。
- **问题**：TPV0093 执行中 3 次 subagent 卡死（`cat vitest.config.*` 一个 <1s 命令挂 3.1 小时、`make test-quick` 挂 188 分钟），根因：
  - **P-1 subagent bash 命令无超时兜底**：命令挂起 = subagent 挂起 = 主 Agent 无感知（progress 心跳在命令执行中不写）
  - **P-2 subagent 遇 flaky 偏离约束**：遇偶发失败倾向自由诊断而非按约束"报告"（dispatch-context 写了约束但面对 flaky 自然偏离）
  - **P-3 并行未评估资源竞争**：pytest 16 workers + vitest 同时跑 → 双倍卡死风险
  - **P-4 P5 测试与实现同源**：P3 测试没覆盖列表+is_starred 路径，P5 跑"自证"测试 → bug 漏到 P6
- **建议修复方向**（TPV0093 §6.1 A-1~A-4 + 用户补充）：
  1. **A-1 timeout_seconds 字段**：gate_commands 声明命令时同时声明预期时长（如 `P5_e2e.timeout: 600`），verifier 派发时从 P2 读取并硬编码到 subagent 命令 → **并入 RM-AG0016**（dispatch_plan 字段扩展）
  2. **A-2 dispatch-prompt 超时兜底标准节**：模板级加入"每个 bash 命令必须设 timeout 参数（≤ 预期时长×1.5）；命令超时 → 立即停止写 progress 返回；遇非预期失败 → 记录后返回主 Agent 判定，禁止自行深入诊断" → **并入 RM-AG0016**（派发模板）
  3. **A-3 资源密集型默认串行**：P5 卡片明确"backend 全量 pytest（xdist）+ frontend 全量 vitest 属高资源消耗命令，默认串行；需并行时评估 CPU/IO 竞争" → **并入 RM-AG0016**（并行规则）
  4. **A-4 progress 心跳扩展**：分阶段落盘补"每个 bash 命令**前**写一条 progress（`[HH:MM] 开始执行: make test-quick`）"——主 Agent 可据 progress 时间戳判断 subagent 是否卡在命令中（当前只在命令后写，卡住时无信号）→ 独立小改进
  5. **环境准备职责边界（用户补充）**：谁负责启动/维护/关停 debug 环境——P5/P6 需运行环境时，主 Agent（P0-brief debug_env 声明）还是 subagent（自启无防护 → 卡死）？多 subagent（前端+后端）各启各的 → 冲突/资源竞争。**并入 RM-AG0014**（verification_env 定义"如何声明"，补"谁负责准备"）
  6. **timeout 合理阈值 + 执行留痕（用户补充）**：timeout 必须给合理时间——阈值不能低到长命令误判失败（pytest 全量 ~70s、CDP E2E 需更大）；执行命令要留痕（timeout 判定基于真实执行，不拍脑袋）。**并入 A-1/A-2**（timeout_seconds 设计核心约束）
  7. **项目资产沉淀**（复盘时提炼临时命令到项目基础设施 + 经验记 agents.md）→ **已并入 RM-AG0020**（复盘模板"可复用模式"节扩展）
  8. **xdist 试点（2026-08-17 外部 agent 分析补充）**：P5 单发场景（无并行派发同时跑）试点 `-n auto`，观察真实 CI（4 核）加速比；**不与模式 3 并行派发叠加**（本条目 A-3 已记"资源密集默认串行"）——测试套件隔离性实测过关（823 一致），加速收益需真实 CI 验证。实施时与 A-3 一并评估
- **验证口径**：dispatch-prompt 含超时兜底节；gate_commands 支持 timeout_seconds；P5 资源密集默认串行；progress 命令前写心跳；verification_env 定义环境准备职责
- **归属**：跨条目反馈回流，已并入（2026-08-17）——A-1/A-2/A-3 + timeout 阈值 + A-4 progress 心跳 → **TAG0012**（协议机制批，因 TAG0014 已完成 v0.49.0 未含新增内容，运行时管控并入 TAG0012 的 dispatch-protocol/派发模板/P5 卡改动）；环境职责 → **TAG0012**（RM-0014 verification_env）；项目资产沉淀 → **TAG0015**（RM-0020 复盘模板）。**本条目作为反馈源头记录 + 分发标记，内容已并入上述 task 的 P0-brief**

---

## 已归档 RM 条目（done，折叠）

<details>
<summary>已完成的 RM（点击展开）——历史归档，详情见各条目</summary>

| id | 标题 | 状态 | 来源 | 关联任务 | 创建 | 更新 |
|----|------|------|------|----------|------|------|
| RM-AG0001 | check-gate P1 标记反引号包裹识别盲区 | done | TPV0091 复盘 §11.1 B1（2026-08-13）| TAG0004 | 2026-08-13 | 2026-08-15 |
| RM-AG0002 | check-tdd-red 无 formatter 时 A/B 类盲区（编译失败误判红灯）| done | TQC0001 复盘 Q3 残留（2026-08-13）| TAG0004 | 2026-08-13 | 2026-08-15 |
| RM-AG0003 | subagent 短命会话制度化重试（空返回自动重试一次 + <1min 告警）| done | TQC0001 复盘 Q4（2026-08-13）| TAG0005 | 2026-08-13 | 2026-08-15 |
| RM-AG0010 | P2 gate 与 C8 映射表契约矛盾：backend 域 P2 无评审角色但 check-gate 硬拦 P2-review.md | done | TPV0090 复盘 M1（2026-08-13）| TAG0005 | 2026-08-13 | 2026-08-15 |
| RM-AG0011 | check-gate P5 gate_commands 计数语义模糊（P5* 前缀全算，WARNING 误解主/辅命令）| done | TPV0090 复盘 M2（2026-08-13）| TAG0005 | 2026-08-13 | 2026-08-15 |
| RM-AG0012 | 自定义角色机制两瑕疵：dispatch-prompt 无条件注入评审指令到执行角色 + render 脚本角色不存在时 exit 0 | done | 角色体系验证（2026-08-13）| TAG0005 | 2026-08-13 | 2026-08-15 |
| RM-AG0016 | subagent 派发编排机制（全阶段）：工作量评估 + 五模式编排（单发/静态拆批/并行/先理解后拆/串行链）+ 并行规则统一；P1/P2 补空白、P3-P6 统一现有分散"按包并行" | done | TAG0010/0011 复盘（2026-08-15）+ 用户需求扩展（全阶段）| TAG0014 | 2026-08-15 | 2026-08-17 |
| RM-AG0015 | 文档脚本名引用漂移无 gate 兜底：CHECK 2 只捕获 `scripts/` 前缀引用，裸脚本名（phase-cards/rules 全是）完全漏检 + phase-cards/rules 不在 PROTOCOL_FILES（引用检查降级 WARNING）| done | TAG0010/0011 复盘（2026-08-15）+ 实测验证 | TAG0013 | 2026-08-15 | 2026-08-17 |
| RM-AG0017 | self-gate 触发面缺仓库根级文档：README.md/AGENTS.md 不在触发面（改协议语义绕过 self-gate 评审）| done | TAG0010/0011 复盘（2026-08-15）| TAG0013 | 2026-08-15 | 2026-08-17 |
| RM-AG0018 | 复盘/评审发现未接 tech-debt 登记触发点：tech-debt.md 零登记（DEBT0001 前），复盘发现缺口只写进复盘/roadmap 不走 DEBT 路径 | done | 独立观察 + DEBT0001 破冰（2026-08-15）| TAG0013 | 2026-08-15 | 2026-08-17 |

</details>

---

## RM-AG0025 详情

**协议文档职责边界与去重（WORKFLOW.md 审查，2026-08-17）**

- **问题**：agate 协议文档是**渐进叠加**出来的（每版本/任务往顺手文件追加），无"职责边界审计"——导致多文档交叉重复 + 内容归属混乱：
  1. **平台适配三份**：WORKFLOW.md L461-467 + dispatch-protocol.md L1207-1228 + platform-notes.md——同一内容三处维护，改一处漏两处（漂移源）
  2. **阶段门槛两份**：WORKFLOW.md 阶段总览表（L284-293，含详细 grep 命令）+ dispatch-protocol.md 可判定门槛规范（L903-978）——TAG0013 的 CHECK 10 教训就是这种双源没同步
  3. **派发 prompt 双源**：dispatch-protocol.md L429-628（模板 + 阶段特定提示）+ assets/templates/dispatch-prompt.md——N6 修复过的双源问题仍在
  4. **Pre-commit 检查清单两份**：WORKFLOW.md L303-334 + state-machine.md L215-218
  5. **重试上限两份**：state-machine.md L367-382 + dispatch-protocol.md L996-1033
  6. **职责定位混乱**：WORKFLOW 标题说"主流程，详细见其他文件"，实际塞了 gate 命令/Pre-commit 清单/平台适配等实现细节；dispatch-protocol 塞了派发编排机制（TAG0014 新增，该在别处）
- **根因**：无"每份文档唯一职责"的定义 + 无"新内容写哪个文件"的归属约定。这是 LIMITATIONS 局限 3 子项「协议文档语义一致性无 in-flow gate」（原独立列为局限 5）的具体表现——consistency 只查引用存在性，不查"同一规则多处维护"的重复。
- **建议修复方向**：
  1. **定义每份文档唯一职责**：WORKFLOW=主流程概要（阶段总览只留概要，gate 细节指向 dispatch-protocol）；dispatch-protocol=派发；state-machine=状态机；platform-notes=平台唯一权威；role-system=角色；git-integration=git
  2. **消除交叉重复**：平台适配收敛到 platform-notes（其他处指向）；阶段门槛收敛到 dispatch-protocol（WORKFLOW 只留概要）；派发 prompt 收敛到模板（dispatch-protocol 指向）；Pre-commit 清单收敛到一处（WORKFLOW 或 scripts/README）
  3. **内容归属约定**：加"新内容写哪个文件"规则（如派发编排机制→归 dispatch-protocol 还是独立文档，需定）
  4. **防复发**：check-protocol-consistency 或审计补充"同一关键词多处出现"检测（或协议结构化 AG0022 时一并解决）
- **与 RM-AG0022 关系**：AG0022 是"结构化"（大方向，规则抽成 yaml）；AG0025 是"职责边界+去重"（眼前卫生）。**AG0025 可先行**（轻，改文档结构），AG0022 后行（重）。但 AG0025 的"内容归属"定义可为 AG0022 的结构化打基础——两者相关。
- **⚠️ 系统排查方法（2026-08-17 用户强调：不只修已知 6 处，要举一反三）**：本条目发现的 6 处是"打地鼠"式抽查，不能只修它们。P1 阶段必须做**系统性全量排查**：
  1. **关键词交叉扫描**：对每条协议规则（平台适配/阶段门槛/重试上限/标记声明/裁剪规则/派发模板/Pre-commit 清单/降级规则/空返回恢复/证据要求等），grep 全仓确认**出现次数**，>1 处即潜在双源——逐条判定"哪个是权威，其余改指向"
  2. **职责声明表**：产出"每份文档的唯一职责"对照表（WORKFLOW/dispatch-protocol/state-machine/role-system/platform-notes/git-integration/loop-orchestration/SETUP/LIMITATIONS/adr 各一句话职责），作为去重依据
  3. **内容归属审计**：对每份文档的每个节，问"这内容该在这吗？权威在哪？"——迁移到正确位置或改指向
  4. **生成性扫描**：检查是否还有"渐进叠加"产生的同类问题（新内容塞错文件），如派发编排机制（TAG0014 新增）塞在 dispatch-protocol 是否合适
  5. **防复发机制**：除了"内容归属约定"，评估 check-protocol-consistency 能否加"同一关键词多处出现检测"（至少 WARNING 级）
- **验证口径**：每份文档职责单一可描述；交叉重复消除（同一规则只有一处权威）；consistency 0 ERROR
- **归属**：独立任务（协议文档重构），或并入 AG0022 前期。改动面大（动 WORKFLOW/dispatch-protocol/state-machine/platform-notes 等），触发 self-gate，需专门规划。
- **落地（TAG0016，2026-08-19，v0.54.0）**：P1 系统性全仓关键词交叉扫描核实已知 6 处中 4 处成立（平台适配 ×3/阶段门槛 ×2/派发 prompt 双源/重试上限表文档级，其中重试上限实际权威文件对与本条目原始猜测不同——是 `state-machine.md` vs `rules/state-transitions.md`，非 `dispatch-protocol.md`）、1 处不成立（Pre-commit 清单已是正确"权威源+指针"模式）、新发现 1 类未预判重复（8 张阶段卡片内联 `MAX=` 数值散落）。收敛为单一权威源+指针：`platform-notes.md`/`state-machine.md`/`assets/templates/dispatch-prompt.md`；新增 CHECK 12 防复发跨文件一致性检测（结构化白名单锚点扫描，非文本相似度，与既有"只做结构一致性"设计哲学一致）。7 份协议文档新增职责边界声明行。19 条 BDD 全 PASS，P7 一致性检查 BLOCKER=0。

---

## RM-AG0026 详情

**测试重跑审计与跨阶段证据引用（外部 agent 分析，2026-08-17）**

- **问题**：同一任务的**全量测试套件可能被重复跑 4-5 遍**：
  1. **P5 首跑**：进入 P5 全量跑一遍（gate_commands.P5）
  2. **P5 重试**：每次修复后要求全量重跑（T027 教训：修复可能引入回归，不能只检查修复项）
  3. **P6 refactor 口径**：强制独立 `regression.log`（`regression_pass: true` + 证据存在是 gate 硬校验，P6-acceptance.md L108；check-p6-provenance.py 审计 5 核 EXIT_CODE）
  4. **P8**：明确"重跑 P5 gate"（P8-release.md L82/118）
  - 实测：823 用例单次全量 106-115s，4-5 遍 = 500+ 秒花在"重复确认同一件事"
- **核实结论**：
  - P5 重试全量 ✅ 必须（T027 教训真实，保留）
  - **P6/P8 的证据复用是优化点**——但 agent 称"零新增机制"是**低估**：P6 regression.log 是 refactor 任务的 **gate 硬校验**（regression_pass + 证据存在 + provenance 审计），且"P6 验收时的代码状态 ≠ P5 验证时"（P6 可能回 P4 修过 bug）。**复用需协议支持"跨阶段证据引用 + 中间无改动校验"**（如 git log 对比证明 P5 通过后无代码改动），这是**机制改进**（provenance 审计要支持引用前序证据），不是纯优化
  - P8 重跑 P5 本质是"确认 bump 没破坏"，可**放宽为 bump 后跑一次**而非完整重跑（有优化空间）
- **建议修复方向**：
  1. **审计全量重跑点**：逐任务统计 P5/P6/P8 实际跑了几遍全量，量化浪费
  2. **跨阶段证据引用协议**（核心，机制改进）：定义"何时可引用前序阶段证据"——P5 全绿 + P6 验收前无代码改动（git log 校验）→ P6 regression 可引用 P5 产物；provenance 审计支持"引用前序证据 + 无改动声明"
  3. **P8 放宽**：bump 后跑一次 P5（非完整重跑），或"bump 无逻辑改动时引用 P5 最后通过"
- **xdist 试点**（同批，TPV0093 已记 xdist flaky）：P5 单发场景（无并行派发同时跑）试点 `-n auto`，观察真实 CI（4 核）加速比；**不与模式 3 并行派发叠加**（RM-AG0023 A-3 已记录"资源密集默认串行"）。并入本条目或 RM-AG0023 实施时一并评估
- **批次数据化备注**（不立条目）："1 轮可完成"是定性规则，等 RM-AG0016 的 dispatch_plan 字段攒够批次数据后再量化安全上限
- **验证口径**：逐任务统计全量重跑次数；协议支持 P6 引用 P5 证据（gate + provenance 校验通过）；P8 放宽后仍保证发布质量
- **归属**：独立任务（协议机制改进：P6/P8 卡片 + check-p6-provenance.py + 可能新脚本），与 RM-AG0023（运行时管控）相关但独立
- **落地（TAG0016，2026-08-19，v0.54.0）**：`check-p6-provenance.py` 新增审计 7（`audit7_p5_evidence_reuse`，三态判定 `reuse_allowed`/`reuse_blocked`/`no_reuse_claim_possible`，`git diff` 命令失败时 fail-closed 为 `reuse_blocked`，P4-review CRITICAL-1 修复）+ `--audit7-only` CLI 模式供 P8 消费判定结果；`.state.yaml` 新增可选字段 `p5_pass_commit`；`P5-verification.md`/`P6-acceptance.md`/`P8-release.md`/`verifier.md`/`dispatch-prompt.md` 五处协议文档同步落地"P5 全绿+验收/发布前无代码改动→可引用 P5 证据、不必重跑全量"规则；`dispatch-protocol.md` 新增「全量重跑点审计」小节；`.github/workflows/protocol-tests.yml` 新增 `continue-on-error: true` 的 xdist 观测步骤（不影响门禁）；新增 ADR-010 记录"受控例外——满足客观可判定条件时允许复用既有验证证据"这一新架构原则。P8 现状确认为"跑一次"（非原描述的额外重跑），本次精简为条件化（无改动→复用证据）。

---

## RM-AG0027 详情

**协议工具链修复批（TAG0016 复盘发现，DEBT0010/0011/0012，2026-08-19）**

- **来源**：TAG0016 复盘（v0.54.0）登记 3 个真实、未修复、影响后续任务的协议工具链系统缺陷；另有 DEBT0009（决策备忘非债）已单独关闭、DEBT0013（P8 时序文档注）已随 PR #166 顺手修复。

- **问题 1（DEBT0010，medium）**：`gate_commands` 键解析脚本系统性未排除 `_timeout_seconds` 后缀（4 处同类）：
  - `agate-read-gate-commands.py` L31、`agate-gate-missing-cmds.py` L20、`agate-gate-p5-count.py` L23、`agate-read-p5-commands.py` L29——均只排除 `_formatter` 后缀，未排除 `_timeout_seconds`
  - 影响：任何任务按 P2 卡片「`{key}_timeout_seconds` 字段规则」正常声明后，P2 报假"命令不存在" WARNING、P3 的 `check-tdd-red.py` 会把真红灯误判为假红灯（A 类，`bash -c "120"` → 127）、P5 报假"1 主 + 1 辅助"计数——操作者误判任务自身有问题而返工，或对真实 WARNING 掉以轻心
  - 修复：4 脚本判据统一补 `key.endswith("_timeout_seconds")`（与 `_formatter` 并列），可抽 `agate_common.py` 共享判据函数防第五处遗漏 + 回归用例覆盖三阶段场景

- **问题 2（DEBT0011，medium）**：SELF-GATE 审查文件纯日期命名触发跨任务覆盖：
  - `SELF-GATE.md` 派发模板规定 `agate-alignment-review-{date}.md`（只含日期）——TAG0015/TAG0016 同日各自触发审查时生成同名文件，TAG0016 覆盖 TAG0015 已提交历史（`git diff` 实证），git 无法区分"合法覆盖草稿"与"意外破坏历史"
  - 修复：命名模板补任务标识（`agate-alignment-review-{date}-{task_id}.md`）+ protocol-alignment-review 角色文件提示 subagent 覆盖写前先确认目标不是别的任务记录

- **问题 3（DEBT0012，medium）**：`check-protocol-consistency.py --strict`（WARNING-only 也 exit 2）与 `gate_commands.P5` 的 `&&` 串联组合，在存量 WARNING 未清零（当前 314 条，全为历史叙事文件死链）时**永远短路**链路末步（P5 实跑 count-tests 未执行到）；历史验证方法盲区（`command | tail` 掩盖真实 exit code）使该缺陷长期存在未被发现
  - 修复（二选一或都做）：(a) P2 卡片 gate_commands 声明示例不再推荐 `--strict` 放 `&&` 链路中间，改为三条独立命令分别判；(b) `check-protocol-consistency.py` 加 `--strict-errors-only` 模式（仅 ERROR 时非 0，WARNING 通过打印提示），保留 `--strict` 供人工主动选用

- **问题 4（DEBT0014，medium，2026-08-19 跨项目反馈汇入）**：Windows Store `python3` 占位符命中 hook 探测循环导致 Windows 用户 commit 阻断
  - `agate/scripts/pre-commit-gate.sh` 第 11-13 行（及 commit-msg-self-gate.sh / pre-push-gate.sh 同结构薄壳）探测循环 `for c in python3 python` 中 `command -v python3` 能命中 WindowsApps 目录下的 Store 占位符 `python3.exe`（它是个真实存在的 exe stub），但 exec 时 Store 占位符非交互模式直接 exit 49（无输出，不打开 Store）→ hook 走 fail-closed 分支阻断 commit
  - Windows 用户每次都踩的坑：AGENTS.md/CLAUDE.md 已知提示"python3 是 Store 占位符必须用 python"，但**协议层未做任何防护**——当前 workaround 是手动复制 `python.exe` 为 `python3.exe` 或改用 `python` 命令，脆弱且不可重现（任何新项目/新用户都会重新踩）
  - 修复：(a) 3 薄壳探测循环增强——探测后做可执行性小测试（exit 49 / stderr 含 "Microsoft Store" 字符串 → skip 该候选，转下一候选 python）或加 `AGATE_PYTHON` 环境变量优先（项目侧设 `AGATE_PYTHON=/path/to/python.exe` 时直接接受，跳过探测循环）；(b) `agate/platform-notes.md`「已知限制」表新增一条 + 「Windows 原生」章节加 Store 占位符说明 + `AGATE_PYTHON` 机制文档；(c) `agate/AGENTS.md`「升级 agate」段同步一句
  - P1 派发时需实测薄壳代码并定 Store 占位符识别阈值（exit 49 / stderr 内容 / Python313 路径是否在 WindowsApps 之前）

- **验证口径**：
  - DEBT0010：声明 `P3_timeout_seconds`/`P5_timeout_seconds` 时，check-tdd-red.py 仍正确判定真红灯 + check-gate.py P2/P5 不再误报（回归用例）
  - DEBT0011：SELF-GATE.md 模板含任务标识占位符 + 覆盖写前确认检查项
  - DEBT0012：gate_commands.P5 声明示例/脚本退出码模式更新 + 回归测试覆盖两种模式的 exit code 差异
  - DEBT0014：Windows 环境（Git for Windows 实测，含 Store 占位符）下 commit 钩子能正确解析到真实 python；`AGATE_PYTHON` 环境变量机制文档化；platform-notes 已知限制表新增一条
  - 全量 pytest + consistency 0 ERROR + shellcheck 0 issue

- **归属**：独立任务（协议工具链修复批，TAG0017）。三债均改脚本 + 协议文档 + 回归测试，不宜顺手改；DEBT0013 已在 PR #166 修复，DEBT0009 已关闭。改造域 = gate 脚本 + SELF-GATE.md + P2 卡片，触发 SELF-GATE。DEBT0014（2026-08-19 跨项目反馈汇入）扩展改造域 = 3 薄壳 sh + platform-notes.md + AGENTS.md，同样触发 SELF-GATE。
- **落地（TAG0017，2026-08-20，v0.55.0）**：`agate_common.py` 新增共享判据函数 `is_gate_meta_key`（`_formatter`/`_timeout_seconds` 统一排除），4 处解析脚本改用，DEBT0010 closed；`SELF-GATE.md` 命名模板补 `{task_id}`（DEBT0011 closed）；`check-protocol-consistency.py` 新增 `--strict-errors-only` 互斥模式 + 协议卡片示例同步改用（DEBT0012 closed）；3 薄壳新增 `AGATE_PYTHON` 显式覆盖 + 候选可执行性小测试（DEBT0014，Linux 模拟回归通过，Windows 真实环境待本次 PR 的 CI matrix 确认，**未提前宣称已实测**，DEBT0014 保持 open）。12 条 BDD 全 PASS，P4 review 迭代 1 轮（CRITICAL：协议卡片新示例未同步用新 flag）+ self-gate 迭代 1 轮（`agate/scripts/README.md` 遗漏）。

---

## RM-AG0028 详情

**env_constraints 声明性字段无执行/gate 绑定（TQC0001 跨项目反馈，2026-08-19）**

- **问题**：`env_constraints` 是 P0-brief/P2-design 的**声明性字段**——协议所有引用都是"确认/细化 + 注入 subagent 上下文"（`agate-extract-context.py` L107-109 只做注入；P0/P1/P2/P4 卡片当输入/约束读；dispatch-prompt 注入约束节），**没有任何 gate/脚本消费 `env_constraints.deploy` 之类的字段做执行性校验**。
- **实证**：TQC0001（Qt 简单计算器跨项目复盘）——P2 设计声明了 `env_constraints.deploy`（windeployqt 构建 dist），但全流程 P0-P8 **从未主动执行**，直到用户双击 exe 报缺 DLL 后才补做。根因不是 agent 粗心，是**协议层面"声明了但没有执行点"**——`env_constraints` 语义是"环境约束的声明"，不含"必须执行哪些部署命令"的 gate 绑定。
- **影响**：任何依赖 `env_constraints` 声明 deploy/pack/build 产物的任务，都可能出现"设计说要做但流程不强制"的静默缺口；UI 任务 dist 产物、打包产物、部署产物均无 gate 检查。
- **建议修复方向**（P1/P2 设计时选定）：
  1. 明确 env_constraints 字段语义边界：声明性（信息注入）vs 执行性（gate 强制）——P2 卡片/architect 角色说明"执行性约束必须落到 `gate_commands` 或 P4/P8 明确 checklist，不能只靠 env_constraints 声明"
  2. UI 任务 P4 后应构建 dist：P4 卡片「自查≠gate」节补"UI 任务 P4 后构建 dist（windeployqt 等）"；或 P8 gate 加 dist 产物存在性检查
  3. 可选：`check-gate.py` 或新脚本校验 `gate_commands` 中声明了 deploy/构建命令时，P4/P8 产出物存在
- **验证口径**：TQC0001 类 UI 任务在 P4 后自动产出 dist（不靠用户提醒）；env_constraints 语义边界文档化；UI 任务 P8 有 dist 产物检查
- **归属**：并入 TAG0017（协议工具链修复批，与 DEBT0010/11/12/14 同域——都是"协议有声明/设计但 gate 无强制"的系统性缺口）。P1 时与 DEBT0010（gate_commands 解析）一并做"env_constraints vs gate_commands 执行绑定"的整体设计。
- **落地（TAG0017，2026-08-20，v0.55.0）**：`phase-cards/P2-design.md`「gate_commands 声明」节 + `architect.md` 新增 `env_constraints` 声明性 vs `gate_commands` 执行性边界说明；`phase-cards/P4-implementation.md`「自查≠gate」节新增"UI/需构建任务 P4 后应构建并确认 dist 类产物存在"提醒。**验证口径第 3 条（TQC0001 类 UI 任务在 P4 后自动产出 dist，不靠用户提醒）本次未验证**——TAG0017 自身不涉及 UI/dist 场景，该指标需下一个实际 UI 任务走完 P4 后才能实证，DEBT0015 保持 open，不提前标记 closed。

---

---

## RM-AG0063 详情

**MVWU（最小可验证工作单元）协议落地（2026-09-16，源自编排模型演进分析）

- **问题**：`dispatch_plan.batches[]` 目前只声明**执行切分**（id + complexity）；批的实际产出、验证证据、边界**无结构化声明**——批级测试证据散落在 commit message 散文里（实测 26 条），**没有任何 gate 消费它**，L0 验证是自律而非机制。
- **核心洞察（实测支撑）**：四不变量**几乎已有机械锚点**，不是待建的新子系统——I1 = 批级 commit 文件集（git 原生）；I2 = 批自带测试文件（`test_tag0034_p4c.py`）+ 批自带证据（`P4-implementation-P4c.md`）；I3 = `check-p6-provenance.py` 七道审计（成熟）；I4 = 任务级拆分实践。**MVWU 的工作量在于"把事实写成声明"。**
- **最小改动集**：① `batches[].tests_filter`（`P2-design.md` frontmatter 可选键，`_gate_p2_dispatch_plan` 不拒绝未知键故为零内核改动）② `P4-evidence/{batch}.log` 结构化落点 + 一条**不阻断**的独立 check。
- **阶段划分**：阶段 1 零内核改动（旁路声明 + 证据 + check）→ 阶段 2 批级 gate（**触及内核**）→ 阶段 3 `E_pipeline` 弹性度量。**在阶段 1 试点数据出来前不得进入阶段 2。**
- **已知约束（实测）**：I1 可归属率仅 **13%**（16 个多批任务中 2 个为逐批 commit）；且"批是否逐批 commit"**无稳定命名约定**（`TAG0016` 用 `-P4a`、`TAG0034` 用中文"P4a 批"、多数不标记）——合并提交形态的批 boundary 必然判 `UNKNOWN`。
- **试点判据（Q1–Q3）**：Q1 `tests_filter` 是否在多数批稳定可执行；Q2 边界是否多数批可机械比对；Q3 `1 batch = 1 MVWU` 是否成立。**Q1∧Q2 稳定成立（≥90%）才进阶段 2。**
- **验证口径**：`check-mvwu.py` 六项检查产出四态 verdict（`PASS/FAIL/EXPECTED_RED/UNKNOWN`，**`UNKNOWN ≠ PASS`**），**只观测不改 `.state.yaml`**；未声明 MVWU 时既有 34 任务 P2 gate 全绿（A4 回归）。
- **归属**：独立任务 **TAG0036**（2026-09-16 立项，仅阶段 1；设计文档 §7 已备试点范围）；不依赖任何时长归因（该归因未定，见分析 §3.2）。
- **完成判据（2026-09-16 修订，TAG0036 P0 明确）**：交付「**工具 + 采集能力 + 已有结论**」，**不含**「Q1/Q3 已答」——① `tests_filter` 键可用 ② `P4-evidence` 落点生效 ③ `check-mvwu.py` 可用 ④ **Q2 结论在案**（13%，已有实测）⑤ **Q1/Q3 采集流程就绪**（样本出现时自动产出行）。**Q1/Q3 需真实多批任务样本**（当前 34 任务已全完成）——**不主动造样本**（避免"自己验证自己"偏差），**不用历史回填**（事后推断测不出"当时是否可执行"，属自欺）。
- **前置澄清（2026-09-16 立项时核定）**：**无硬前置**（设计文档 §6：阶段 1 前置 = 无）。两个**软依赖不阻塞**：① 活动遥测——本任务的 Q1 数据与遥测互补，非依赖 ② TAG0035（fail-open）——阶段 1 **不挂 gate**，不受影响。**阶段 2 的前置** = ① 本任务 Q1∧Q2 ≥90% 的试点数据 ② TAG0035 完成（阶段 2 要改 `check-gate.py`，与 TAG0035 同文件）。
- **⚠ SELF-GATE 澄清**：本任务虽为「零**协议内核**改动」（不改 `.state.yaml`/gate/hook/审计链），但 `check-mvwu.py` 落在 `agate/scripts/*.py` → **仍命中 SELF-GATE 触发面**，须走完整 SELF-GATE 链。
- **⚠ 状态变更（2026-09-19，TAG0036 P8）：阶段 1 已交付，阶段 2 / 3 未开工**——TAG0036 完成设计文档 §7 的**阶段 1**：① `batches[].tests_filter` /
  `output` 可选键（架构师写法成文于 P2 卡 + `architect.md`）② `P4-evidence/{batch}.log` 落点（P4 卡 + `task-files.md`）③ `agate/scripts/check-mvwu.py`
  观测器（六项检查 + 四态 verdict + `--observe`，不挂 gate/hook/CI）④ ⑤ 组 7 概念成文（CONTEXT / role-system / architect / P2 卡 / adr / P7 卡）；
  71 BDD 全部实跑取证（P6 71/71、P6.5 judge passed 71/71，P5 1842 passed / 2 skipped，零内核 diff 实测为空）。发布版本 v0.72.0。
  **完成判据 ④⑤ 的口径**：Q2 结论（13%）在案；Q1/Q3 **仅交付采集能力**（`--observe` 已在真实任务 TAG0035 上跑通，得 4 行全 UNKNOWN 的诚实样本），
  **Q1/Q3 未答**——需真实多批任务的 `P4-evidence` 样本，不造样本、不回填。本任务顺手登记 **DEBT0043**（`_gate_p2_dispatch_plan` 同类 fail-open，只登记未修，
  状态 open）。**阶段 2（批级 gate，触及 `check-gate.py` 内核）不在本任务内**：前置 = ① Q1∧Q2 ≥90% 的试点数据 ② 提交粒度决策（用户裁决）——均未满足；
  阶段 3 更依赖阶段 2。故本条 `done` **不等于**「MVWU 协议落地完成」。阶段 2 已另立 **RM-AG0067**（backlog）承接，避免其从规划层消失。

---

## RM-AG0064 详情

**gate 对未知阶段 fail-open（2026-09-16，编排模型演进分析 §5.3 实测发现）

- **问题**：`agate/scripts/check-gate.py` 的 phase 分派：
  ```python
  func = handlers.get(phase)
  if func is None:
      sys.stderr.write(f"未知阶段: {phase}\n")
      sys.exit(2)      # ← exit 2 = P0/P1/P2/P3/P5/P6/P8 的「通过」码
  ```
  **新增阶段若忘记注册 gate 函数，gate 会静默"通过"而非报错**——与 agateon 其他处的 fail-closed 取向（如 DSH preset 挂载失败拒绝建会话）相反。
- **为什么现在修**：与 DAG / MVWU 议题**无关**，是分析过程中独立查出的**确定缺陷**；且 `phases.yaml` 已支持自定义阶段扩展（`custom-role.md` 有既有范式），扩展时踩中的概率不低。
- **修复方向**：① 未知阶段改为 **exit 1**（fail-closed）② 新增 regression 测试（构造未知 phase → 断言 exit 1 且 stderr 含阶段名）③ 核对 `check-state-transition.py` / `pre-commit-gate.py` 是否有同类 fail-open。
- **验证口径**：`python3 agate/scripts/check-gate.py P99 <task_dir>` → **exit 1**（当前为 exit 2）；全量 pytest 无退化；consistency 0 ERROR。
- **归属**：独立任务（`check-gate.py` + regression 测试，**触发 SELF-GATE**）。
- **相关**：同批发现的「三处数字序号假设致非数字阶段名**静默失效**」（`check-gate.py:1465` / `check-state-transition.py:212` / `pre-commit-gate.py:192`）可作为同任务的第二部分，一并修。
- **⚠ 状态变更（2026-09-16）：已并入 RM-AG0062**——两条同属 gate/check-script **健壮性**（同簇同性质同流程），`check-gate.py` 改动面**直接重叠**（0062 的 DEBT0037 改 `_gate_p4` 判据，本条的 fail-open 改 `handlers` 分发）；且 RM-AG0062 本身即为「归并批」形态（参照 TAG0023/TAG0031 先例），并入零额外开销。**立项为 TAG0035**，本条作为其**子批 A**（fail-open）+ **子批 B**（三处数字序号假设）交付。

---

## RM-AG0068 详情

**check 脚本与流程衔接健壮性批（2026-09-19，TAG0036 复盘登记）**

> **来源**：TAG0036（MVWU 阶段 1）P8 复盘登记的 5 条机制缺口（DEBT0044-0048）中，判定 **DEBT0045 与 DEBT0046 问题最明确且会重复踩**，合并为本批；其余 3 条（DEBT0044 low / DEBT0047 medium / DEBT0048 low）暂留 DEBT 清单。

### ① DEBT0045（medium/technical）——「不阻塞」的警告却阻断流程

**问题（有行号）**：
- `check-p6-provenance.py:530/545`：stderr 写「缺 agent 字段（协作规范，**不阻塞**）」并置 `warning_found`
- 同文件 `572-573`：`if warning_found == 1: sys.exit(2)` —— **自称"不阻塞"的警告使退出码由 0 变 2**
- `agate-next.py:257-258`：P6 前进特例要求 provenance **exit 0**；`368-372`：未过 → 真暂停并 `_write_exit2_resolution`（`213-243`）落盘**占位模板**（`<非空证据 / FAIL 计数等客观证据>` 未填充）

**影响（TAG0036 实测）**：P6→P7 被卡；`agate-next` 只报「验收异常」**不指出真因**（需手动再跑 provenance 才能看到那行提示）；占位 resolution 文件作为**未跟踪文件**被 `git add <任务目录>` 一并提交，留下未填充的审计文件。

**修复方向**：① provenance 的协作规范警告**不应改变退出码**（或统一改 exit 1 并把提示语改为"阻塞"，**二者择一**使提示与行为一致）② `agate-next` 暂停时把 provenance 的 stderr 原因**回显到 stdout** ③ 占位 resolution 仅在用户确认暂停语义时落盘，或落盘到 `.gitignore` 的暂存名。

**closure_criteria**：provenance 仅有"不阻塞"警告时 exit 0（或提示语与 exit 1 一致）+ 单测覆盖；`agate-next` 暂停信息含 provenance 具体原因行（单测断言 stdout）；全量 pytest 全绿 + consistency 0 ERROR。

### ② DEBT0046（medium/technical）——新增 check 脚本的登记面无清单

**问题（有行号）**：
- `test_protocol_alignment_review.py:71-88`（SG.6）：`agate/scripts/check-*.py` 每个 basename **必须出现在 `check-protocol-consistency.py` 文本中**——新增 `check-mvwu.py` 使其**由绿转红**（P2 评审副本复现）
- `check-protocol-consistency.py:805` 起 `GATE_SCRIPT_EXEMPT` / `check_anchor_coverage`：新 `check-*.py` 未入锚点表且未入豁免集 → **CHECK9-coverage WARNING**

**影响**：凡新增 `check-*.py` 的任务**都会踩同一坑**；协议**没有**「新增脚本要同步哪些登记面」的权威清单（SG.6 / CHECK 9 / CHECK 10 / scripts README / tests 计数 / CHANGELOG / CONTEXT）；且 P1/P2 卡的**同类扫描没有强制"实测而非推理"**——TAG0036 的 P1 §4.3 凭推理判「本次不处理」，到 P2 评审实测才发现（主 Agent 以 `[BASELINE_CHANGE]` 纠正）。

**修复方向**：在 `architect.md` / P2 卡「影响面梳理」处新增「**新增脚本登记面清单**」（含 SG.6 与 CHECK 9，并要求**在临时副本放空脚本实跑一次相关测试**）；或在 `scripts/README.md` 头部维护登记面表。

**closure_criteria**：P2 卡或 `architect.md` 含「新增脚本登记面清单」并点名 SG.6 / CHECK 9 / CHECK 10；同类扫描节要求对「既有测试是否被新增文件触发」做**实测**（grep 断言测试兜底）；consistency 0 ERROR。

**【2026-09-29 完成（本批，与 ① DEBT0045 合为 RM-AG0068 整条关闭）】** 采用 recommendation 的第二条路（`scripts/README.md` 头部维护登记面表），并把**实测**要求写进 P1/P2/architect 三处。

**⚠️ 实测修正了本条目原文的选材**：原文点名 7 处「登记面」，用探针脚本（形如 `check-<探针名>.py`）实跑全量 pytest + consistency 复核后，**只有 2 处是真机械门禁**——照原文逐条"登记"会对观测型脚本误配：

| 原文点名 | 实测结论 |
|---|---|
| SG.6 | ✅ **真门禁**（pytest 会红）。但旧断言 `name in consistency_text` 是**子串**判定，与它自称的「锚点表覆盖」不等价——写一行**注释**提及脚本名即可变绿，而 CHECK 9 仍告警 ⇒ **两处判据对同一事实结论相反**（本批实测复现并修） |
| CHECK 9 锚点/豁免 | ✅ **真门禁**（WARNING）。满足方式有**两种**（锚点表 **或** 豁免集），原文告警文案只说前者 ⇒ 已改为点名两者 |
| CHECK 10 引用 | ❌ **方向相反，不是登记面**：只报「协议文档引用了**不存在**的脚本」，新增脚本文件本身不触发；**改名/退役**才踩 |
| scripts README / tests 计数 / CHANGELOG / CONTEXT | ❌ **非机械门禁**（约定）：实测当前 7 个 `check-*.py` 无 README 索引行而全量全绿；`count-tests.sh` 是**下界**语义（"目标：≥ 749"），只增不减 |

**本批实际改动**：① `check-protocol-consistency.py` 抽出**单一判据** `uncovered_gate_scripts()`（gate 与 SG.6 **共用**，结构性消灭上述矛盾）② 告警文案点名两种登记方式 ③ `scripts/README.md` 新增「新增脚本登记面」节（逐面标注**门禁/约定** + 自证命令）④ P1 同类扫描新增第 5 条、P2 影响面梳理新增第 4 条、`architect.md` 前置检查项新增一条，**三处均要求"实测而非推理"** ⑤ 新增 11 条测试 + SG.6 判据重写（`test_t43_check_registration_surface.py`）。

**一处诚实补充（已经独立评审指出并整改）**：原文 closure_criteria 要求「点名 SG.6 / CHECK 9 / **CHECK 10**」，且指定位置为「P2 卡**或** architect.md」。初版只在 `scripts/README.md` 点名 CHECK 10 ⇒ **字面未满足**；现已把 **P2 卡「影响面梳理」第 4 条**改为三处齐名（CHECK 9 / SG.6 / CHECK 10），并加机械判据 `test_t43_9b_*` 固化。点名的**结论**是「CHECK 10 方向相反、不属于新增脚本的登记面」——与原文预设不同，但 criterion 只要求"点名"，故现已字面与实质同时满足。

**独立评审结论（2026-09-29）**：APPROVE WITH NITS —— 1 MAJOR + 2 MINOR + 2 NIT，**全部已处置**。MAJOR = 本行状态改 `done` 而同行的创建列仍写「保持 backlog 不标 done」（已改为过去时叙述并明写"现已 done"，同时把 DEBT0046 从 A 档待办清单移出）；MINOR = `scripts/README.md` 登记面表第④行「无机械校验」不准确（`test_doc_sweep.py:210` 对 `agate_package.py`/`agate-release.py` 确有断言）——已限定适用范围并**同类扩展到第⑤行**（`test_mvwu_protocol_docs.py` 对 `check-mvwu` 行有断言）；另一 MINOR = 上述 CHECK 10 定位。两个 NIT（`test_t43_4` docstring 越界声称、`test_t43_2` 缺非真空自证）已修：判据被架空的突变下，失败用例由 3 个增至 **5 个**。

### 归属与约束

- **独立任务**（预计一个 task 内 2 子批，参照 TAG0035 归并批形态）。
- **触发 SELF-GATE**（`agate/scripts/*.py` + `agate/assets/execution-roles/*.md`）。
- **不涉及 CI 配置改动**（本批无需改 `.github/workflows/`）——故不触 `AGENTS.md` 规则 5 的许可要求。
- **与 RM-AG0065 / RM-AG0067 的边界**：RM-AG0065 是数据契约一致性（账本/字段集）；RM-AG0067 是 MVWU 阶段 2（批级 gate）；本条是 **check 脚本与其登记面/流程衔接**——三者文件面可能部分重叠（都触 `agate/scripts/`），立项时须复核。

## RM-AG0066 详情

**安装与多版本模型统一（2026-09-19，用户提出 + 安装机制审计发现）**

> **背景**：多版本机制已经历 4 轮 task（TAG0008 版本管理 v1 / TAG0017 工具链修复 / TAG0031 DEBT 清理 / TAG0032 版本生命周期），但用户反馈「问题还是不少」。系统性审计后确认根因：**四条安装路径、三套目录结构约定，从未定义过「版本目录里到底该有什么」这一根本契约**——四轮 task 都在修补局部。

### 实测证据（2026-09-19 审计）

| 路径 | 装了什么 | 版本目录结构 | 状态 |
|------|---------|-------------|------|
| `install.sh`（legacy 无参） | 只指本体 | `~/.agate` → `<repo>/agate` 软链 | ✅ 正确 |
| `install.sh --versions` / `agate-install.py` | **整个 tag 树** | `vX.Y.Z/{agate, agate-workspace, docs, site, archived, HANDOFF-*.md, ...}` | ⚠️ 冗余 91% |
| `agate-pack-offline.py` | **整个 tag 树** | `bundle/agate/{agate, ...}`（worktree 检出整仓到 `bundle/agate/`） | ❌ 与测试假设不符 |
| `install-offline.py` | 整包复制 | `vX.Y.Z/{agate/{agate,...}, wheels, manifest.json}` | ❌ **解析失效** |

**体积数据**：`~/.agate/v0.71.1/` = **43M**，其中 `agate/`（本体）= **4.1M** → 冗余 ≈39M（**91%**）；另 `repo/` = **59M**。
**tag 构成**：v0.71.1 含 **3290 文件**，其中 `agate/` **367（11%）**；顶层含 `agate-workspace/`、`docs/`、`site/`、`HANDOFF-TAG0035.md`。
**GitHub Release**：**0 个**（从未发布过 Release；「发布」= 仅打 tag + 仓库内 CHANGELOG）。

### 缺陷分项

- **🔴 P0 离线安装解析失效（新发现，真 BUG）**
  - 现象：`_protocol_root(vX.Y.Z)` 探测 `vX.Y.Z/scripts` ✗ 与 `vX.Y.Z/agate/scripts` ✗（真实本体在 `vX.Y.Z/agate/agate/scripts`）→ 返回 `vX.Y.Z` 原样 → **解析链失效**。
  - 根因：pack 侧 `git worktree add <bundle>/agate <tag>` 检出**整仓树**（`bundle/agate/` 是仓库根，不是本体）；install 侧 `_copy_tree(bundle → vX.Y.Z/)` 整包复制。
  - **测试为何没抓到**：`test_install_offline.py::_make_bundle` 构造的是 `bundle/agate/WORKFLOW.md`（假设 `bundle/agate/` **就是本体**），而真实 packer 产出的是整仓树——**测试假设掩盖了真实布局**（该用例断言 `version_dir/agate/WORKFLOW.md` 存在，与实现同源错误）。
  - **可独立修复**（用户已定「一起做」，但修法明确）。

- **🟠 P1 在线安装装全量**：冗余 91%；且将 agateon **自身任务数据**（`agate-workspace/tasks/TAG0001-...`）、**维护者产物**（`HANDOFF-*.md`、`docs/reviews/`、`site/`）装入用户环境 → 语义混淆（用户可能误认为那是自己的任务空间）。

- **🟠 P1 本体目录名硬编码、无扩展性**：`_protocol_root` 仅认两形态（`vdir/scripts`、`vdir/agate/scripts`），`core/`、`bundle/` 等不支持；且探测序标注「**不可颠倒**」红线，扩展需谨慎设计。

- **🟡 P2 `repo/` 去留**：在线安装为 `git worktree add` 保留 `repo/`（59M）。**用户已定：保留「装任意历史 tag」能力 → `repo/` 保留**。

- **🟡 P2 同领域第三个「指向层次」概念**：`install-hook.py` 的 `agate_root` 参数是**协议根**（非版本根基址），不认 `AGATE_HOME`——DEBT0042 评审已指出，需文档点明（属本模型的一部分）。

### 用户已定的取舍（2026-09-19）

| # | 决策 | 影响 |
|---|------|------|
| 1 | **要**引入 GitHub Release + asset 安装包 | 新增发布物形态 |
| 2 | **保留**「装任意历史 tag」能力 | `repo/` 保留（不改为"仅从 Release 装"） |
| 3 | P0 离线 BUG **并入本设计一起做** | 不单独 hotfix，随模型统一解决 |

### 拟议模型（P2 细化）

```
GitHub Release vX.Y.Z（tag push 时自动创建）
├── Release notes ← 自动提取 CHANGELOG 该版本段
└── Assets
    ├── agateon-vX.Y.Z.tar.gz              ← 只含本体（portable，解压即用，无需 git）
    └── agateon-vX.Y.Z-offline-<platform>.tar.gz   ← 本体 + wheels（现状 pack 的修正版）

安装方式：
  portable   : 下载 asset → 解压到 ~/.agate/vX.Y.Z/ → 建 current 指针
  在线升级   : agate-install.py latest（改为从 Release 取 asset；⚠ 保留 repo/ 兼容历史 tag 安装）
  开发者     : git clone（现状保留）
```

**待 P2 定的开放问题**：
1. 版本目录的**唯一结构契约**（本体直接铺开 `vX.Y.Z/scripts`，还是 `vX.Y.Z/agate/scripts`）——两条都要兼容已装用户。
2. 本体目录名扩展机制（manifest 声明 vs 探测清单）。
3. 排除清单的来源与维护（哪些顶层目录不入安装包）。
4. Release 自动化（CI workflow，tag push 触发）——**新增 workflow 属 CI 配置改动，需用户许可**（AGENTS.md 规则 5）。
5. 已装旧形态的迁移路径（若结构契约变更）。

### 归属

- **独立任务**（预计一个 task，含 P0 修复 + 模型统一 + Release 自动化）。
- **触发 SELF-GATE**（`agate/scripts/*`、`install.sh`、可能新增 `.github/workflows/`）。
- **关联**：DEBT0034（迁移文案双写，已 closed 于 PR #337）、DEBT0042（基址 env，已 closed 于 PR #335，本条的「指向层次」概念延续）；TAG0032（版本生命周期，本条的上一轮）。
- **CI 改动需用户明确许可**（新增 release workflow）。

## RM-AG0065 详情

**数据契约一致性批（2026-09-16，TAG0035 移出项闭环）

- **来源**：TAG0035 的独立评审判定这两条与「gate 判据健壮性」**仅名义相关**，且 DEBT0040 含 **CI workflow 改动**（`.github/workflows/` 加 `git diff --exit-code` 兜底步）——按仓库 `AGENTS.md` 规则 5，**改 CI 配置需用户明确许可**，不应静默包含在 gate 健壮性批内。故移出本批，改由本条承接（复盘改进措施 3 的落地）。
- **共同点**：都是**数据契约不一致**（测试/字段的定义与实际消费方脱节），区别于 RM-AG0062 的 gate 判据健壮性。
- **① DEBT0040（medium/protocol）——账本写入测试无 tmp 隔离强制**：
  - 问题：单测真实调用 `agate_common.append_event` 写进**仓库内 committed 账本**；TAG0034 P6.5 judge 跑全量 pytest 时污染了 TAG0030/0032/0033 的账本（需 `git checkout` 复原）；`check-events.py` 不校验「跑测前后账本零新增」。
  - 影响：跑一次全量 pytest 就可能改动历史任务的 committed 账本（重复 `judge_verdict` 事件 + hash 链错位）；漏掉则错误账本被提交、**破坏 hash 链可审计性**。
  - 修复方向：① `test-designer.md` / `implementer.md` 补硬规则（`append_event` 目标必须 `tmp_path`，禁止指向仓库内真实/fixture 账本）② CI 加兜底步 `git diff --exit-code agate-workspace/tasks/*/gate-events.jsonl`（pytest 之后），非零即 fail ③ 可选：`append_event` 检测 git 跟踪目标 → warn。
  - **⚠ CI 改动需用户许可**（AGENTS.md 规则 5）。
- **② DEBT0041（medium/protocol）——字段集不同源**：
  - 问题：`agate-md-field-set` 的支持字段集与 `check-p6-provenance.py` 的必备 frontmatter 字段集**各自演进、不同源**；`P3-test-cases.md` 的 `agent` 字段落在两者之间的缝里 → P6→P7 被 exit 2 挡住。
  - 修复方向：定权威源 + 共享常量，或一方读另一方。
  - **注意**：该条目与 **RM-AG0063（MVWU）** 读同一字段族（`agate-md-field-get.py` 的 `JSON_FIELDS`）——立项时须复核两者是否冲突。
- **归属**：独立任务（预计一个 task 内 2 子批，参照 TAG0035 的归并批形态）。**触发 SELF-GATE**（两个 DEBT 均涉及 `agate/scripts/` 与可能的 CI 配置）。
- **与 RM-AG0062 的边界**：RM-AG0062 只做 gate **判据**健壮性（子批 A/B/C/D 已交付）；本条做**数据契约**一致性。两者**文件面可能重叠**（都触及 `check-p6-provenance.py` 相关区域），立项时须复核。

## RM-AG0051 详情

**CHECK 7 版本漂移防线失效（CI consistency job 浅克隆无 tag；2026-08-25 一致性机制盘点）**

- **问题**：`protocol-tests.yml` 的 consistency job 用 `actions/checkout@v4` 默认配置（浅克隆，不取 tags），`check-protocol-consistency.py` CHECK 7（README version badge vs `git describe --tags --abbrev=0`）在 CI 恒走 WARNING 分支（"无法获取最新 git tag"）——**版本漂移在 CI 零机械防线**，v0.51.0 教训场景（本地 tag 未推送 → CI CHECK 7 FAIL）现在不会 FAIL，防线静默退化。pytest job 已带 `fetch-depth: 0 + fetch-tags: true`（protocol-tests.yml L85-88），consistency job 遗漏。本地侧 CHECK 7 有"未推送 tag 算最新 tag"假绿（本地绿 CI 红风险）。
- **修复方向**：
  1. consistency job checkout 对齐 pytest job：`fetch-depth: 0` + `fetch-tags: true`（一行配置，CI 恢复真实判定；1250 commits 小仓库无性能负担）
  2. 可选：`check_version_badge` 检测最新 tag 未推送——`git branch -r --contains <tag>` 为空且存在远端引用 → WARNING"tag vX 未推送，CI 判定会不一致"（无远端引用时跳过判定，避免本地未 fetch 误报），消除本地假绿体验
- **验证口径**：CI consistency job 中 CHECK 7 真实判定（badge 与 tag 不符 → exit 1 阻断，而非 WARNING 跳过）；本地存在未推送 tag 时 consistency 输出 WARNING（若做修复方向 2）
- **归属**：独立任务（CI workflow 配置 + `check-protocol-consistency.py` + 回归测试）；`check-protocol-consistency.py` 改动触发 SELF-GATE
- **落地（2026-08-25，hotfix 修复，非任务立项）**：修复方向 1 完成——`protocol-tests.yml` consistency job checkout 加 `fetch-depth: 0 + fetch-tags: true`（对齐 pytest job），CI 日志实证 `git fetch --no-tags --depth=1` → `fetch-depth: 0` 后 **CHECK 7 从 WARN 变 PASS**（PR #202，普通 merge 至 main 5fe2950）；修复方向 2（本地未推送 tag WARNING 预警）可选未做，保持 backlog 挂起（低价值，不新增脚本逻辑）。**未引入新 gate**——仅恢复既有 CHECK 7 的判定能力。

---

## RM-AG0052 详情

**CHANGELOG 破坏性变更 ↔ UPGRADING 章节对应性无自动检查（2026-08-25 一致性机制盘点）**

- **问题**：CHANGELOG 每版本标注"破坏性变更见 UPGRADING vN ②"或"本版本无破坏性变更"，但**没有任何 gate 校验 CHANGELOG 版本条目与 `agate/UPGRADING.md` 章节的对应性**——v0.62.0 发布时漏写 UPGRADING 章节实测溜过（AGENTS.md 发布清单第 3 步纯人工 + P8 卡兜底，无自动检查）。UPGRADING.md 虽在 consistency 的 PROTOCOL_FILES 里，但只受 CHECK 2/3（路径引用、行号）类检查，章节存在性无校验。
- **修复方向**：CHECK 12 锚点表模式扩展或新增 CHECK——CHANGELOG 每个版本条目（含"无破坏性变更"声明）↔ UPGRADING.md 对应 `### vN.N.N` 章节存在性对照；缺章节 → ERROR/WARNING。
- **验证口径**：模拟缺 UPGRADING 章节的版本 → consistency 报 ERROR/WARNING；全量 0 ERROR。
- **归属**：独立任务（`check-protocol-consistency.py` + 测试，触发 SELF-GATE）。
- **落地（2026-08-25，hotfix 修复，非任务立项）**：新增 **CHECK 13**（`check_upgrading_section`）——
  CHANGELOG 最新已发布版本（第一个 `## [X.Y.Z]` 条目，[Unreleased] 自然跳过）↔ `agate/UPGRADING.md`
  `### vX.Y.Z` 章节存在性对照，缺章节 → **ERROR 阻断**（v0.62.0/v0.63.0 连续两次漏写后立案，
  v0.63.0 章节已在 PR #208 补上）。范围限定"只查最新版本"：历史版本在 §3 本就不全（0.53-0.56 无章节），
  全量核对会在存量数据误报；发布时点拦截只需盯最新版本。6 用例 TDD（含 [Unreleased] 跳过 / 缺文件静默 /
  无已发布版本 WARNING 边界）；真实仓库 CHECK 13 PASS + 全量 0 ERROR + pytest 1293 collected 全绿。
