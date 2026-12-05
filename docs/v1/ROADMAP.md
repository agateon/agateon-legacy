# Agateon v1.0.0 轻量里程碑与决策台账（Living Roadmap）

> **用途**：防止跨多轮开发与多 Harness 协同（Gemini / OpenCode / DSH / Claude Code / Codex）遗忘已冻结设计或偏离主干。每次收口合入 `main` 时同步勾选更新。

## 里程碑总览

- [x] **M0：仓库断代整改与分布式研发基座落地**（方案 A：旧版永久保留于 `release/v0.90` 与 `v0.90.0` tag；`main` 干净断代为全新 `v1.0.0` 结构；`dev/auto-dev` 运行 `.agents/PROTOCOL.md`）
  - [x] 全新 `src/agateon/`、`tests/`、`docs/v1/` 目录结构
  - [x] 冻结 `docs/v1/PRODUCT-BASELINE.md`、`docs/v1/SYSTEM-TECH-SPEC.md` 与 `docs/v1/ARCHITECTURE-AND-PROTO1.md`
  - [x] 落地 `.agents/` 分布式基座（`PROTOCOL.md` v6.2 含 Gemini/DSH/OpenCode 三适配器、`PLAYBOOK.md`、`scripts/init.sh`、`lock.json` v2）与 `ci.yml` / `auto-pr.yml`（已开启自动 PR 合流与 `lint-and-test` 门禁）
- [x] **M1（Goal G1 / Prototype 1）：Linux/WSL2 + OpenCode 可信核心闭环**（已合入 `main` @ `2be7122a`，L3 实测证据见 `.agents/current/L3-EVIDENCE.md`）
  - [x] Step 1：OS 沙箱封装（`bwrap` 优先 / `unshare` 回退）+ 正反向 5 项越权探针 + Git Worktree（`.git` 只读保护）与非 Git CoW 暂存隔离
  - [x] Step 2：SQLite WAL 哈希链账本 + `Pre-Action Gate`（不可伪造 HMAC-SHA256 原子 `ActionGrant` + 本地 Mock HTTP 20 线程并发安全验证）
  - [x] Step 3：`HarnessAdapter` 协议 + 无污染 `SKILL.md` 注入剥离 + 真实 **OpenCode 1.19.6** Git 与非 Git 双闭环 L3 实测通过
  - [x] Step 4：`OutcomeContract` 三层来源 + 4 字段证据缺口 Tier 1/2 验证 + `Verifiable Receipt` 离线验真 + 全仓 AST 依赖倒置守卫与 CLI 组合根
- [ ] **M2（Goal G2）：Profile 任务流、Skill 生命周期、三层记忆与 DSH 接入**
  - [ ] 6 要素 `Profile` DAG 编排与动态 `PlanRevision` 重排
  - [ ] 空白 Harness 的 `SKILL.md` 调研、整改体检与四态生命周期（`candidate → experimental → verified → revoked`）
  - [ ] 厂商中立三层本地 AUDN 记忆库
  - [ ] 接入第二家真实 Harness：**DSH（DeepSeekHarness）** 薄适配器，验证可选 Tier 3 异源交叉复核
- [ ] **M3（Goal G3）：API-First 控制面与桌面/手机 PWA 工作台**
  - [ ] FastAPI `/api/v1/*` + OpenAPI 3.1 + SSE 实时事件流 + `agateon --json` CLI + 极薄 `agateon mcp`
  - [ ] 四视图响应式 Web 工作台（行动流 / 多项目任务流 / 能力与记忆库 / 环境与路由配置）
- [ ] **M4（Goal G4）：跨平台补齐与 `v1.0.0` 发布**
  - [ ] macOS Seatbelt 沙箱 + Claude Code / Codex 适配器实测
  - [ ] `uv tool install agateon` / `pipx` 打包分发、端到端长跑测试、发布 `v1.0.0`

---

## 已冻结关键决策台账（不可随意推翻）

1. **彻底断代（方案 A）**：旧版完整保留在 `release/v0.90` 与 `v0.90.0` tag；`main` 彻底清空旧版 `agate/` 与 `agate-workspace/`，在 `dev/auto-dev` 上运行 `.agents/PROTOCOL.md`（v6.2）分布式多 Harness 协作。
2. **第一性原理**：以可验证信任保护人类注意力；不做重型代码 Diff IDE，交付精炼可读的证据型 `Verifiable Receipt`。
3. **概念克制**：稳定在 9 个一等概念，彻底分离 `Profile`（给 Agateon 控制面用的任务流与治理蓝图）与 `Skill`（给底层 Harness 用的开放标准 `SKILL.md` 执行装备）。
4. **Harness-First**：不强求裸 LLM API Key；优先驱动 Harness 原生能力，控制面确定性掌握状态机、隔离、门禁、验证与审计。
5. **诚实安全与验证口径**：目录分离不等于安全边界（须 OS/容器沙箱 + 5 项正反向实测）；静态扫描只是风险降低措施；Tier 2 是单 Harness 隔离上下文复核而非绝对独立；单 Harness 完整可用，异源复核为可选增强。
6. **第一轮锁定**：Linux / WSL2 + OpenCode（次选 DSH）；`DeterministicScriptHarness` 仅用于控制面自动化测试，不替代真实 Harness 验收。
