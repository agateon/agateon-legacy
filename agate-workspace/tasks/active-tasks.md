# 任务看板 (Task Board) — agate 仓库

> `.state.yaml` 是单任务的权威状态，`active-tasks.md` 是全局汇总视图（主 Agent 维护，subagent 不直接改）。

---

## 任务列表

### 进行中的任务

| 编号 | 任务名称 | 状态 | 阶段 | 优先级 | 依赖 | 创建日期 | 更新日期 |
|------|----------|------|------|--------|------|----------|----------|

### 待开始

| 编号 | 任务名称 | 状态 | 阶段 | 优先级 | 依赖 | 创建日期 | 更新日期 |
|------|----------|------|------|--------|------|----------|----------|
| TAG0038 | 协议自我调节与自我认知（RM-AG0071 比例阀接线 + RM-AG0074 度量 + RM-AG0078 债务可见性） | ⬜ | P0 | 高 | — | 2026-09-29 | 2026-09-29 |
| TAG0040 | 派发成本治理（RM-AG0072 面板重放/产物体量 + RM-AG0073 上下文供给） | ⬜ | P0 | 高 | — | 2026-09-29 | 2026-09-29 |
| TAG0041 | 平台适配层卫生（RM-AG0075 临时产物/服务生命周期 + RM-AG0076 agent-team 定位） | ✅ | 直改（未走 P0-P8） | 中 | RM-AG0075 / RM-AG0076 **均 done**（2026-09-29 走直改通道交付，看板未同步）⇒ 本条**实际已完成**（2026-10-10 triage 核实） | 2026-09-29 | 2026-10-10 |

### 已完成（归档）

<details>
<summary>已完成的 task（点击展开）——历史归档，详情见各 task 目录 + .state.yaml</summary>

| 编号 | 任务名称 | 状态 | 最终阶段 | 优先级 | 完成日期 |
|------|----------|------|----------|--------|----------|
| TAG0055 | 控制面运行时 M4：历史只读导入、反向回归、Profile 驱动规则与全量文档治理（自主迭代交付，未走 P0-P8，已合入 `main`，待发 `v0.90.0`） | ✅✅ | 自主迭代（已合入） | 高 | 2026-12-03 |
| TAG0054 | 控制面运行时 M3：多 Harness 适配器（DSH/Claude/Codex/OpenCode）与本地 HTTP/MCP/Web UI 产品面（自主迭代交付，未走 P0-P8，已合入 `main`） | ✅✅ | 自主迭代（已合入） | 高 | 2026-12-02 |
| TAG0053 | 控制面运行时 M2：Claims / 多 Profile 组合 / 多 WorkUnit 波次调度 / Tier 路由 / 语义复核框架与 Human Attention Queue（自主迭代交付，未走 P0-P8，已合入 `main`） | ✅✅ | 自主迭代（已合入） | 高 | 2026-12-02 |
| TAG0052 | 控制面运行时 M1：核心实体、SQLite WAL、Git Worktree 隔离、独立确定性 Verifier 与 `agate-rt.py`（自主迭代交付，未走 P0-P8，已合入 `main`） | ✅✅ | 自主迭代（已合入） | 高 | 2026-12-02 |
| TAG0051 | 任务与发布解耦（RM-AG0103：任务止于 READY；Release 独立流程 + 发布门）——**首个契约级任务**（`agate-task-init` 创建） | ✅✅ | READY | 高 | 2026-10-11 |
| TAG0050 | 任务数据契约：结构化判定、可信写入与任务版本（RM-AG0099，吸收 RM-AG0085/0087/0097 + RM-AG0059①）：10 批（A0–A4/B/C/D/E/F）+ 批外前置 hotfix（agate-run I-2）；每批独立 PR/gate/评审 + SELF-GATE + C8；v0.80.0（PR #408）+ v0.80.1 补丁（PR #409/#410）；77 BDD 全 PASS（P6.5 judge 77/77 round2）；复盘 + DEBT0051–0059 | ✅✅ | DONE | 高 | 2026-10-09 |
| TAG0042 | 项目形态命令化 + 规则脚本化（160 项义务的归宿）：agate-config 声明层 + agate-run 执行层 + 关卡层分级 + obligations 登记表；6 批串行（批 0 hotfix #401→v0.78.1..v0.78.3；批 1-6 走 P0-P8）→ v0.79.0；22 BDD 全 PASS（P6.5 judge 22/22 round2）；每批 SELF-GATE 独立评审 + self-gate-review 留痕；BDD-18 经用户批准基线变更（重盘 fallback） | ✅✅ | READY | 高 | 2026-10-06 |
| TAG0039 | 校验器健壮性批（RM-AG0077 + RM-AG0080）：**直改未走 P0-P8**——6 formatter 大输出承载 + 连带修二次方正则与无界超时 + 10 处静默跳出示明 + provenance 奇偶 + roadmap 列数告警 + 四字段对齐；子批 B 经全量扫描放弃 | ✅✅ | 直改（未走流程） | 中 | 2026-09-29 |
| TAG0037 | 安装与多版本模型统一（RM-AG0066）：版本目录结构契约 + GitHub Release/本体安装包（portable）+ 三路径统一 + 修离线安装解析失效（P0 真 BUG） | ✅ | READY | 高 | 2026-09-20 |
| TAG0036 | MVWU 阶段 1 试点（RM-AG0063）：`batches[].tests_filter` + `P4-evidence/{batch}.log` + 不阻断的 `check-mvwu.py`（四态 verdict）+ Q1/Q2/Q3 数据采集 | ✅ | READY | 中 | 2026-09-19 |
| TAG0035 | gate 健壮性批（RM-AG0062 归并 + RM-AG0064 并入）：check-gate.py 未知阶段 fail-open→exit 1（BDD-1/2/3）+ 三处数字序号假设致非数字阶段名静默失效修复（check-gate.py 回退检测/check-state-transition.py phase_num/pre-commit-gate.py WARNING，BDD-4/5/6/7）+ _gate_p4 完整度判据放宽（DEBT0037，历史commit扫描，BDD-8/9/10）+ check-judge-verdict.py 黑白名单3处假阳性修复（DEBT0038，路径token化豁免，BDD-11/12/13/14）；DEBT0040/0041 已移出范围仍 open。4 子批 hunk 级精确 commit，14 BDD 全 PASS，P6.5 judge 两轮复核（首轮 needs-revision 因 BDD-3/7 缺全量证据→补证后 14/14 passed），P7 一致性 BLOCKER=0，2 条 DESIGN_GAP 均 REVIEWED → v0.71.1 | ✅✅ | READY | 中 | 2026-09-16 |
| TAG0034 | 派发路由（配置驱动跨 CLI/model 派发 + tmux 观测，RM-AG0060 epic）：新增项目级 agate-workspace/dispatch-routing.yaml，按 (phase,role) 声明候选 {cli,model,effort?} 或引用命名档位——查表→直接派首选→仅基础设施失败（launch/infra/无可解析产出）才逐级回落→默认派发；无 probe（try-and-fall）。tier（bulk/standard/deep）+ effort 两正交轴。cli 可为 native（弱缓解）或另一 CLI 起子进程（强缓解）。新增 dispatch_route 事件带理由码（枚举无 gate_fail 值）——候选回落≠状态机 retry，gate FAIL 绝不换候选。gate/状态机/phases.yaml 全不动。P4a 核心+native / P4b 子进程 / P4c tmux 串行子批。DEBT0039 并入。53 BDD 全 PASS，P6.5 judge 53/53 passed，P7 一致性 BLOCKER=0，SELF-GATE alignment-review aligned → v0.71.0 | ✅✅ | READY | 高 | 2026-09-10 |
| TAG0033 | Codex 命令流适配器 + 平台接入（RM-AG0061，RM-AG0055 §3.4.4 预留扩展点的落地 + RM-AG0060 b 块前置）：CodexAdapter 加入 agate-cmdstream-adapters.py 使 subagent 存活/卡死检测覆盖 Codex（rollout JSONL + spawn_agent 子会话）+ platform-notes.md Codex 章补完整 + SETUP.md 步骤 2-Codex + fixture 单测 + 真机验证清单；检测引擎/阈值/CommandRecord IR/既有三平台适配器零改动。P5→P4 回退修 F1（真机 status=failed 终态误判，DEBT0035）。30 BDD 全 PASS，P6.5 judge 30/30 passed，P7 一致性 BLOCKER=0 → v0.70.0 | ✅✅ | READY | 高 | 2026-09-09 |
| TAG0025 | Agateon 品牌改名执行 Phase 0-1（RM-AG0035 剩余工作②）：品牌声明（Agateon formerly agate）+ GitHub 主仓改名 agate→agateon + 硬编码 URL 同批更新（design §4 实测 7 处）+ 本机 remote 迁移；按评审通过的 design-rename-execution.md 三层解耦（外部品牌改/内部命名空间不动），Phase 2（v1.0 别名+prose+brand-check）/3（门户）不在范围 | ✅✅ | READY | 高 | 2026-08-26 |
| TAG0024 | 工具链批（RM-AG0048 一期 agate-md-field-set + DEBT0019/20 check-gate roadmap-done 健壮性 + RM-AG0049/50 协议文档自洽 + BDD-30 check-pruning 隔离修复）：结构化字段写入工具（写即校验 + 自描述 + 权限引导 + 同源铁律，消灭手写 frontmatter 摩擦）+ 5 项前置修复合并：30 条 BDD 全 PASS，P6.5 judge 独立复核 passed，P7 一致性 BLOCKER=0 → v0.63.0 | ✅✅ | READY | 中 | 2026-08-25 |
| TAG0023 | 机制校验补强批（RM-AG0042 retries 强制记录 + RM-AG0043 roadmap 回写校验 + RM-AG0044 环境敏感测试治理 + RM-AG0045 声明写时校验）：TAG0019-21 复盘独立评审确认的 4 个 agate 机制缺口合并处理 | ✅✅ | READY | 高 | 2026-08-25 |

| TAG0028 | subagent 存活可观测性与受控自主再派发（RM-AG0055）：命令流日志机制（三平台数据源适配器 + 调用/活动冻结 + 无效重复检测 + 截断排除，阈值两级 expected×2 复用 RM-AG0023）——检测定位'证据+触发核查不自动判死'；心跳文件生命周期；受控自主再派发（执行角色权限下放，judge 例外）；设计文档 v5 已闭环（4 轮评审 + 三平台实机验证） | ✅✅ | READY | 高 | 2026-09-03 |
| TAG0031 | DEBT 存量修复批（DEBT0002/3/4/7/16/17/18）：版本管理域（hash 双实现合并+manifest 信任边界+卸载扫描限流 WARNING）+ 测试隔离（check_pruning 临时 git 仓库）+ check-gate.py 健壮性（resolve_workspace 权威解析/核对表整行判定/fail-closed 降级）——低风险脚本修复，仿 TAG0024 工具链批先例；15 条 BDD 全 PASS，P6.5 judge 独立复核通过，P7 一致性 BLOCKER=0 → v0.67.2 | ✅✅ | READY | 低 | 2026-09-04 |
| TAG0029 | gate 命令解析器修复批（RM-AG0056 + DEBT0027 high + DEBT0023）：agate-read-gate-commands.py 值清洗剥离行内注释+引号闭合校验（DEBT0027 假绿灯：测试没跑却被当红灯放行）+ check-tdd-red judge 分支语法错误不得计入红灯证据 + P3* 键收集收紧（DEBT0023）+ 平台假设扫描器 fixture 数据面豁免并纳入 P3/P4 常驻面（RM-AG0056）——三处同源指向同一解析器，强合并单 task | ✅✅ | READY | 高 | 2026-09-04 |
| TAG0030 | 验收盲区机制批（RM-AG0057 四类 + DEBT0024/25/26）：测试副作用/环境还原 gate（创建型 E2E 清理钩子）+ P1 人工体验路径验收节（seed 后页面有内容 BDD）+ plan-design-review 形态驱动化（读 ui_render_shape 加载维度组）+ 布局方案 ≥2 候选下沉 UI 层 + 视觉契约断言（DOM 度量）+ TAG0027 复盘三连（真实 gate 夹具/新 CHECK 先全量扫描/大任务拆小）——协议卡/评审角色/模板文档面 | ✅✅ | READY | 高 | 2026-09-04 |
| TAG0032 | 版本管理生命周期可用性批（RM-AG0058 整合：入口断链 + 元仓库 gap + update 路径） | ✅✅ | DONE | 中 | 2026-09-07 |
| TAG0027 | 编排语义统一落地（RM-AG0054，全量四 phase）：推进侧状态机 CLI（agate next/advance）+ 方案 A 渲染时注入 + 护栏 1 机械化；BDD 26/26 + judge 26/26 → v0.66.0 | ✅✅ | READY | 高 | 2026-09-03 |
| TAG0026 | 维护性反模式 gate（RM-AG0046）：G0 两条 + check-maintainability.py + P4 三重门槛挂载；13 BDD → v0.65.0 | ✅✅ | READY | 高 | 2026-08-30 |
| TAG0022 | 三连任务确认问题修复批（RM-AG0037 ruff 合并强制 + RM-AG0038 M2 迁移闭环 + RM-AG0039 judge 强制化 + RM-AG0040 M3 实证 + RM-AG0041 环境测试根治）：TAG0019-21 全面分析确认的 5 个问题合并处理 | ✅✅ | READY | 高 | 2026-08-23 |
| TAG0021 | 协议结构化层（RM-AG0022）：rules/{phases,dispatch,roles}.yaml + JSON Schema + S-1~S-6 双向一致性 gate + gate 脚本从 grep markdown 迁移读 YAML（M0-M3 渐进）；RM-0031 写时校验与 RM-0036 双语锚点的地基 | ✅✅ | READY | 高 | 2026-08-23 |
| TAG0020 | 独立 Judge 机制（RM-AG0032）：P6.5 验收独立裁判（judge 角色 fresh context 信息隔离 + 三层防造假 + append-only 事件账本 + 三档预算）；TAG0018 实证 LLM 评审≈0 净收益为立项锚 | ✅✅ | READY | 高 | 2026-08-22 |
| TAG0019 | 风险分路由（RM-AG0031，ceremony routing）：agate-risk-score.py 客观信号算分 + ceremony 档位（thin/standard/full：客观信号脚本算分，analyst 只解释不决定）+ fail-closed 声明 checklist + requirements-review 审声明 + thin 档跳过 LLM 评审（M3 实证数据验收，TAG0018 成本账 LLM 评审≈0 净收益）；配套 subagent 返回前自检 gate + 写时 schema 校验（联动 RM-AG0022）：15 条 BDD 全 PASS，P4 review approved，P8 发布检查全绿 → v0.58.0 | ✅✅ | READY | 高 | 2026-08-22 |
| TAG0018 | agate 原生支持 DSH 平台（RM-AG0030）：assets/templates/dsh/ 三件套 + SETUP.md 步骤 2-DSH + platform-notes DSH 条目 + test_dsh_preset.py 8 用例（实机验证 preset 挂载/人格，修复 tool-fs-search 缺必填配置）：19 条 BDD 全 PASS，P4 review approved + self-gate review aligned → v0.57.0 | ✅✅ | READY | 高 | 2026-08-21 |
| TAG0007 | agate 项目结构管理机制（RM-AG0008 0→1 骨架脚手架 + RM-AG0009 CODE-MAP 架构演进纪律）：P1 需求 needs-revision 1 轮修复、P2 方案 rejected 1 轮修复（gate_p7 pairing 字段对应关系）、P4 实现 4 批并行（skeleton-docs/code-map-docs/gate-script-both/dogfood-bootstrap）review 一次通过、P7 一致性发现 gate_p4 自指假阴性登记 DEBT0017：11 条 BDD 全 PASS → v0.56.0 | ✅✅ | READY | 高 | 2026-08-20 |
| TAG0017 | agate 协议工具链修复批（RM-AG0027/0028，TAG0016 复盘 + TQC0001 跨项目反馈）：DEBT0010 gate_commands 解析未排除 _timeout_seconds（4 脚本 + is_gate_meta_key 共享判据函数，修复 P2/P3/P5 误判）+ DEBT0011 SELF-GATE 审查文件命名补 {task_id} 防跨任务覆盖 + DEBT0012 check-protocol-consistency.py 新增 --strict-errors-only 消除 --strict 与 && 链路短路 + DEBT0014 Windows Store python3 占位符命中 hook 探测循环（AGATE_PYTHON 显式覆盖 + 候选可执行性小测试）+ DEBT0015 env_constraints 声明性/执行性边界文档化：12 条 BDD 全 PASS，5 批并行 + 3 轮 review/self-gate 迭代修复 → v0.55.0 | ✅✅ | READY | 高 | 2026-08-20 |
| TAG0016 | agate 协议卫生与测试效率（RM-AG0025 + RM-AG0026）：协议文档职责边界与去重（全仓关键词交叉扫描核实 6 处已知重复中 4 处成立/1 处不成立/新发现 1 类未预判重复，收敛为单一权威源+指针）+ CHECK 12 防复发跨文件一致性检测 + 测试重跑审计与跨阶段证据引用（P5→P6/P8 无改动时可复用证据机制，审计7 + --audit7-only CLI + ADR-010）+ xdist CI 观测试点：19 条 BDD 全 PASS，2 个 P4-review CRITICAL 均修复（fail-closed + 小节裁剪防误报），4 条 DEBT 登记（含系统性扫描发现的 gate_commands 解析缺陷） → v0.54.0 | ✅✅ | READY | 高 | 2026-08-19 |
| TAG0015 | agate 复盘与反馈机制统一（RM-AG0020 + RM-AG0021）：复盘模板迁入协议本体（正文四节结构/内容价值标准/归因分层/技术债强制说明/资产沉淀标注/frontmatter 三字段/agate 反馈节）+ check-retrospective.py 路径与机制缺口信号扩展 + orchestrator-log 决策依据扩展 + L2 会话 checkpoint 两件套 + 新增 agate-feedback.py 跨项目反馈（ADR-007 合规）：20 条 BDD 全 PASS → v0.53.0 | ✅✅ | READY | 高 | 2026-08-19 |
| TAG0012 | agate 协议机制增强批（RM-AG0013 同类扫描/影响面梳理 + RM-AG0014 verification_env 失败处理协议/环境准备职责边界 + RM-AG0019 P0-brief 时效性 + RM-AG0023 运行时管控 timeout_seconds/命令超时兜底/资源密集型串行）：23 条 BDD 全 PASS，12 个协议文件改动 → v0.52.0 | ✅✅ | READY | 高 | 2026-08-18 |
| TAG0006 | agate UI/UX 验收质量机制（RM-AG0007 UX 需求/评审/验收 + RM-AG0004 视觉验收能力边界 + RM-AG0006 GUI 框架评估 + SCOPE+ UI/UX 覆盖任意渲染形态）：P1 vision 三态/UX 分类框架 + P2 UI 设计节/渲染形态适配 + P6 双证据三态分档/avg-hash 降级 → v0.51.0 | ✅✅ | READY | 高 | 2026-08-18 |
| TAG0008 | agate 版本管理机制（v1）：多版本共存 + 项目锁定 + 程序化安装/升级（agate-install / agate-resolve / hook 解析入口 / summary 版本显示 / 离线部署包 + 环境探测）→ v0.50.0 | ✅✅ | READY | 高 | 2026-08-16 |
| TAG0014 | agate 派发编排机制（全阶段，RM-AG0016）：工作量评估 + 五模式编排 + 并行规则统一（dispatch_plan 可选字段 + 权威节 + 8 卡统一 + 模板兜底）→ v0.49.0 | ✅✅ | READY | 高 | 2026-08-16 |
| T001 | agate v2.0 结构化数据改造（A+B+C+D 全做，一个 task）→ v0.40.0 | ✅✅ | READY | 高 | 2026-08-10 |
| TAG0003 | agate 工作区架构（agate-workspace/ 目录规范 + roadmap 任务管理循环 + .agate.env 配置 + docs/tasks 迁移工具）→ v0.41.0 | ✅✅ | READY | 高 | 2026-08-12 |
| TAG0002 | 重构一等任务（Phase A：change_type: refactor + P6 重构验收口径 + gate 分流）→ v0.42.0 | ✅✅ | READY | 高 | 2026-08-12 |
| TAG0001 | agate 技术债登记闭环（Phase 1-3：模板+schema 校验+回退强制+P8 确认+回填验证 + debt/ 归类修正）→ v0.43.0 | ✅✅ | READY | 高 | 2026-08-12 |
| TAG0004 | agate 脚本环境适配（Windows 原生兼容 + Linux 基线回归）：S1 空格路径 fail-open / S3 encoding / S2 中文证据 / M4M5 全角冒号 / M6 CRLF / M9 元字符 / Q1 路径归一化 / Q2 卡片 / Q5 文档 / RM-AG0001 / RM-AG0002+TPV0090-M4 / CI windows matrix → v0.44.0 | ✅✅ | READY | 高 | 2026-08-13 |
| TAG0005 | agate 机制修复批：P2 gate vs C8 契约（RM-AG0010）/ P5 计数语义（RM-AG0011）/ 自定义角色两瑕疵（RM-AG0012）/ 短命会话重试（RM-AG0003）→ v0.45.0 | ✅✅ | READY | 高 | 2026-08-13 |
| TAG0009 | agate 测试套件平台无关化：78 个 Windows bats 失败根治（静态扫描器 gate + 批量修正 + Linux 模拟覆盖 Windows 分支）→ v0.45.0 | ✅✅ | READY | 高 | 2026-08-14 |
| TAG0010 | agate 产品逻辑 Python 化（阶段一）：30 个 sh → py（hook 保留 sh 薄壳），消解 bash 在 Windows 模拟层问题；TAG0008 依赖本任务 → v0.46.0 | ✅✅ | READY | 高 | 2026-08-15 |
| TAG0011 | agate 测试框架迁移（阶段二）：60 个 .bats → pytest + 协议文档全量重写 + CI 同步（达成全 Python）→ v0.47.0 | ✅✅ | READY | 高 | 2026-08-15 |
| TAG0013 | agate 脚本一致性批：CHECK 10 文档引用漂移 gate（RM-AG0015）+ self-gate 触发面补 README/AGENTS（RM-AG0017）+ tech-debt 登记提醒（RM-AG0018 剩余）→ v0.48.0 | ✅✅ | READY | 高 | 2026-08-16 |

</details>

---

## 状态符号

| 状态 | 符号 | 说明 |
|------|------|------|
| 待开始 | ⬜ | 任务已创建，P1 尚未开始 |
| 进行中 | 🔄 | 正在执行某个阶段 |
| 暂停 | ⏸️ | gate 失败超限 / 等待人工决策 |
| 已完成 | ✅✅ | P8 gate 通过 + READY |
| 已取消 | ❌ | 需求变更或不再需要 |
| 已合并 | 🔀 | 合入另一个任务 |

---

## 阶段产出

| 阶段 | 产出文件 | 门槛（见 state-machine.md） |
|------|----------|------|
| P0 | P0-brief.md | 主 Agent 亲自写，四字段非空 |
| P1 | P1-requirements.md | ≥1 条 BDD + 无行首 [NEED_CONFIRM] + 无 CAPABILITY_GAP |
| P2 | P2-design.md + P2-review.md | review.status=approved |
| P3 | P3-test-design.md | TDD 红灯正确（`check-tdd-red.py` exit 0） |
| P4 | P4-implementation.md | 文件非空 + gate 通过 |
| P5 | P5-verification.md | 所有测试通过 |
| P6 | P6-acceptance.md + P6-evidence/ | provenance 三道审计通过 |
| P7 | P7-consistency.md | BLOCKER=0 + DESIGN_GAP 全配对 |
| P8 | P8-release.md | version bump + CHANGELOG |

---

## 目录结构

```
{AGATE_WORKSPACE}/tasks/
├── active-tasks.md          ← 本文件
├── T001-v2.0-structured/
│   ├── .state.yaml          ← 单任务权威状态
│   ├── P0-brief.md
│   ├── P1-requirements.md
│   ├── P2-design.md
│   ├── P7-consistency.md    ← 含 DESIGN_GAP + REVIEWED 配对
│   └── ...                  ← 其余阶段产出
└── ...
```

---

## 维护规则

1. 只有主 Agent 改这个文件，subagent 不直接写
2. 每次阶段推进后，同步更新对应任务行（状态/阶段/更新日期）
3. `.state.yaml` 是权威来源——怀疑不一致时从 `.state.yaml` 全表重建
4. 新任务编号 = 当前最大编号 + 1，不复用已取消任务的编号
