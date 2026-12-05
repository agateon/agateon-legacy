# Agateon v1.0.0 轻量里程碑与决策台账（Living Roadmap）

> **用途**：防止跨多轮开发与多 Harness 协同（Gemini / OpenCode / DSH / Claude Code / Codex）遗忘已冻结设计或偏离主干。每次收口合入 `main` 时同步勾选更新。

## 里程碑总览

- [x] **M0：仓库断代整改与分布式研发基座落地**（方案 A：旧版永久保留于 `release/v0.90` 与 `v0.90.0` tag；`main` 干净断代为全新 `v1.0.0` 结构；`dev/auto-dev` 运行 `.agents/PROTOCOL.md` v7.0）
  - [x] 全新 `src/agateon/`、`tests/`、`docs/v1/` 目录结构
  - [x] 冻结 `docs/v1/PRODUCT-BASELINE.md`、`docs/v1/SYSTEM-TECH-SPEC.md` 与 `docs/v1/ARCHITECTURE-AND-PROTO1.md`
  - [x] 落地 `.agents/` 分布式基座（`PROTOCOL.md` v7.0 含 Gemini/DSH/OpenCode 三适配器、`proto.py` 确定性状态机、`SKILL.md`、`PLAYBOOK.md`、`scripts/init.sh`、`lock.json` v2）与 `ci.yml` / `auto-pr.yml`（已开启自动 PR 合流与 `lint-and-test` / `protocol-gate` 门禁）
- [x] **M1（Goal G1 / Prototype 1）：Linux/WSL2 + OpenCode 可信核心闭环**（已合入 `main` @ `2be7122a`，L3 实测证据见 `.agents/archive/G1/L3-EVIDENCE.md`）
  - [x] Step 1：OS 沙箱封装（`bwrap` 优先 / `unshare` 回退）+ 正反向 5 项越权探针 + Git Worktree（`.git` 只读保护）与非 Git CoW 暂存隔离
  - [x] Step 2：SQLite WAL 哈希链账本 + `Pre-Action Gate`（不可伪造原子 `ActionGrant` + 本地 Mock HTTP 20 线程并发安全验证）
  - [x] Step 3：`HarnessAdapter` 协议 + 无污染 `SKILL.md` 注入剥离 + 真实 **OpenCode 1.19.6** Git 与非 Git 双闭环 L3 实测通过
  - [x] Step 4：`OutcomeContract` 三层来源 + 4 字段证据缺口 Tier 1/2 验证 + `Verifiable Receipt` 离线验真 + 全仓 AST 依赖倒置守卫与 CLI 组合根
- [x] **M2（Goal G2，L2 闭环已完成，待本地节点 `T999` 完成 L3 真机验收后合入 `main`）：`Profile` 任务流、`Skill` 生命周期、三层记忆与 DSH 接入**
  - [x] Phase 1（`T101`–`T105`、`T198` 已完成，`last_gate_sha=59dd433e`）：SQLite WAL v2 与 Intent-Before-Dispatch、6 要素 `Profile` DAG、动态 `PlanRevision` 重排、`Skill` 静态扫描与四态生命周期、三层本地 AUDN 记忆库与 Phase 1 红队检查点
  - [x] Phase 2 L2（`T106a`–`T108b`、`T998` 已完成）：第二家真实 Harness **DSH（DeepSeekHarness）** 薄适配器与 CmdStream IR、可选 Tier 3 异源交叉复核与单 Harness 诚实降级、CLI 组合根（`profile`/`skill`/`memory`/`run-flow`）与终态红队审计（7/7 契约条款 100% 映射）
  - [ ] Phase 2 L3（`T999`，`node_requirement: local_opencode`）：本地真实 Linux/WSL2 OS 沙箱 + 真实 OpenCode/DSH 端到端验收与证据落盘
- [ ] **M3（Goal G3，已按系统校准重排）：本地零信任安全闭环 + 日常高频可用 + 极简 API 与单页焦点工作台**
  - [ ] **本地零信任网络与凭证闭环**：沙箱外轻量 LLM 域名白名单 Egress/Auth Proxy（让联网 OpenCode / DSH 运行在 `--unshare-net` 断网空间，执行沙箱内零凭证文件，补齐 M1/M2 的 `net_isolated: false` 缺口）
  - [ ] **日常零摩擦双轨与活项目保护**：一等 `Workspace` 聚合与跨 Goal 并发写互斥锁、`Fast-Path`（0 额外控制面 LLM 调用税、`NFR-06`）与 `Contract-Path` 双轨、`auto_writeback: false` 零破坏试运行、以及多 `PlanRevision` 指针化上下文装配
  - [ ] **确定性干预与休眠续跑闭环**：SQLite `events.seq` 全局单调游标 + `idempotency_key` 确定性回执（`steer_now` 原地升版契约、`followup`、急停）、`Attempt.harness_session_id` 合盖/断网续跑、以及带 `correlation_id` 的双向审批回调 Webhook
  - [ ] **API-First 与极简单页焦点工作台**：FastAPI `/api/v1/*` + OpenAPI 3.1 + SSE（`Last-Event-ID`）+ 极薄 `agateon mcp`（5 工具）+ 极简单页焦点 PWA（Inbox 审批 / 实时轨迹 / Evidence Receipt，暂不做重型四视图与泳道图）
- [ ] **M4（Goal G4，已按系统校准重排）：跨平台补齐、30 天真实自用打磨与 `v1.0.0` 发布**
  - [ ] macOS Seatbelt 沙箱 + Claude Code / Codex 适配器实测
  - [ ] 基于 M3 30 天高强度真实自用反馈，按需补齐多视图 UI / 增强体验
  - [ ] `uv tool install agateon` / `pipx` 打包分发、端到端长跑测试、发布 `v1.0.0`

---

## 已冻结关键决策台账（不可随意推翻）

1. **彻底断代（方案 A）**：旧版完整保留在 `release/v0.90` 与 `v0.90.0` tag；`main` 彻底清空旧版 `agate/` 与 `agate-workspace/`，在 `dev/auto-dev` 上运行 `.agents/PROTOCOL.md`（v7.0）分布式多 Harness 协作。
2. **第一性原理与核心护城河**：以“可验证信任 + 极低日常摩擦”保护人类注意力；核心押注**可运行证据驱动的 `OutcomeContract` + `Verifiable Receipt`**（直击 AI 交付审查瓶颈）与**本地零信任执行安全网关（OS 沙箱 + 沙箱外 Egress/Auth Proxy + `Pre-Action Gate`）**，不做重型代码 Diff IDE。
3. **概念克制与清晰分层**：稳定在 9 个一等概念 + 一等 `Workspace` 写锁容器；明确分离 `Profile`（控制面治理与验收剧本，区别于 `dsh --profile` 运行时插件叠层）与 `Skill`（给底层 Harness 用的开放标准 `SKILL.md` 执行装备）；支持 `Fast-Path / Contract-Path` 双轨以消除日常小微调的仪式税。
4. **Harness-First 与调用税红线**：不强求裸 LLM API Key；优先驱动 Harness 原生能力，控制面确定性掌握状态机、写锁、隔离、门禁、干预回执与验证；强制遵守 `NFR-06`（`Fast-Path` 额外控制面调用 = 0，`Contract-Path` 前置 ≤ 1 次）。
5. **诚实安全与验证口径**：目录分离不等于安全边界（须 OS 沙箱 5 项探针 + 沙箱外 Egress/Auth Proxy 凭证不进沙箱）；静态扫描只是风险降低措施；Tier 2 是单 Harness 隔离上下文复核而非绝对独立；单 Harness 完整可用，异源复核为可选增强。
6. **外部输入零信任与结构分权**：不做 24×7 常驻群聊 LLM Router，不默认开启无授权后台投机执行，不引入高误报的语义 Watchdog；外部信息可多路接入，但执行权限、契约升版与干预回执必须由控制面代码确定性把关。
7. **分阶段实测锁定**：M1 已完成 Linux/WSL2 + OpenCode 实测，M2 已完成 L2 闭环待 `T999` 本地 L3 实测，M3 优先打通 Egress/Auth Proxy + 日常双轨 + 极简单页闭环，`DeterministicScriptHarness` 仅作自动化测试桩，不替代真实 Harness 验收。
