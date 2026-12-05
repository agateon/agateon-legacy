# Goal G1 — Agateon v1.0.0 Prototype 1（Linux/WSL2 + OpenCode 可信核心闭环）

> **Goal ID**：`G1`  
> **基准文档**：`docs/v1/PRODUCT-BASELINE.md`、`docs/v1/SYSTEM-TECH-SPEC.md`（已冻结）、`docs/v1/ARCHITECTURE-AND-PROTO1.md`  
> **目标平台与首轮 Harness**：Linux / WSL2 + **OpenCode**（`DeterministicScriptHarness` 仅用于控制面自动化测试，**不可替代 L3 真实 OpenCode 验收**）

## 北极星目标

交付可运行的 Agateon v1.0.0 第一个垂直原型，用真实运行证据证明四条核心主干成立（严格遵守 `SYSTEM-TECH-SPEC.md` §3.2 的 M1 诚实安全边界）：
1. **真安全隔离**：OS 沙箱经正反向 5 项越权实测（原目录写拒绝、敏感 `$HOME` 隐藏、无网独立校验器/脚本走 `--unshare-net` 断网阻断、子进程继承、强杀零残留；M1 OpenCode 联网执行态如实标注 `net_isolated: false`）；Git Worktree 共享 `.git` 元数据防篡改；非 Git 暂存副本支持并发回写冲突检测。
2. **托管通道授权门禁**：`Pre-Action Gate` 签发不可伪造 HMAC `ActionGrant`，SQLite 原子扣减预算、撤销即时生效，经本地 Mock 外部通道实测拦截未授权/超预算/已撤销调用（M1 不夸大为拦截联网自由 Shell 进程的任意外联）。
3. **单 Harness 完整闭环**：以 **OpenCode** 打通 Git 与非 Git 两条真实任务闭环，支持 `SKILL.md` 来源/哈希/权限校验、按次无污染 `.agents/skills/` 注入与回写自动剥离。
4. **诚实证据语义与可验凭证**：`OutcomeContract` 区分 `user_explicit` / `model_derived` / `unconfirmed_assumption` 三层来源；`Evidence` 必含 `executed` / `scope_covered` / `claims_proven` / `uncovered_gaps`；单测通过但漏掉 `user_explicit` 条款绝不误判为 `PASS`；导出带 SHA-256 哈希链的 `Verifiable Receipt` 并通过离线验真。

## 硬红线
- 严守 9 个一等概念与依赖倒置边界：`control/` 只依赖 `domain/` 与 `plugins/` 抽象端口；`storage/`、`isolation/`、`adapters/` 仅实现端口且三者互不导入；由 `cli/` 启动组合根完成具体实现装配。
- 严禁在 G1 提前做 Web UI、FastAPI、多机分布式或复杂外部代理平台。
- 严禁把 `DeterministicScriptHarness` 当成真实 OpenCode 验收证据。
- 严禁在测试中触碰宿主机真实 `~/.ssh`、`~/.aws`、`~/.config/agateon/` 或全局 OpenCode 配置。

## 三层验收门禁（L1 / L2 / L3）
- **L1（每轮）**：`ruff check src tests` 零告警 + 任务 `verify_cmd` 退出码 `0`。
- **L2（阶段收口）**：`pytest -m "not real_harness"`（含全部 `unit`、`security`、`integration` 测试）+ 云端 `Agateon v1 CI` 全绿。
- **L3（合入 `main` 前门禁）**：在真实 Linux/WSL2 环境使用真实 `opencode` 跑通 Git 与非 Git 各 1 条端到端任务，并将实测证据（含冷启动耗时、JSON 解析稳定性、凭证最小挂载验证与离线 Receipt 验真输出）写入 `.agents/current/L3-EVIDENCE.md`。
