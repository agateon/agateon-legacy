# Agateon v1.0.0 研发核心手册（PLAYBOOK）

> 精简高频索引（严格保持 <= 200 行）。产品与技术完整真相见 `docs/v1/PRODUCT-BASELINE.md`、`docs/v1/SYSTEM-TECH-SPEC.md`（冻结）与 `docs/v1/ARCHITECTURE-AND-PROTO1.md`。

## 1. 仓库拓扑与依赖倒置边界
- `src/agateon/domain/`：纯净的 9 个一等领域模型与支撑值对象（零 I/O、零外部依赖，AST 守卫）
- `src/agateon/plugins/`：5 类核心端口 Protocol（`HarnessAdapter` / `SandboxBackend` / `WorkspaceIsolator` / `Verifier` / `StoragePort`）与支持 `entry_points` 的轻量注册表 `ExtensionRegistry`
- `src/agateon/storage/`：实现 `StoragePort`（SQLite WAL、Schema 迁移、原子 `ActionGrant` 扣减、`artifacts`、双收件箱与 SHA-256 哈希链账本）
- `src/agateon/isolation/`：实现 `SandboxBackend` 与 `WorkspaceIsolator`（Linux `bwrap` / `unshare` 封装、正反向 5 项越权探针、Git Worktree / Staged 工作区隔离）
- `src/agateon/adapters/`：实现 `HarnessAdapter`（`opencode.py`、`script_harness.py`、`cmdstream.py`、M2 新增 `dsh.py`）
- `src/agateon/control/`：确定性控制面（`contract.py`、`gate.py`、`assurance.py`、`flow.py`、`skills.py`、M2 补齐 `profile.py` / `planner.py` / `memory.py`）
- `src/agateon/cli/`、`api/`、`mcp/`：薄交付接口层与启动组合根（M1 交付 CLI，M3 做 API/MCP）
- `tests/`：`unit/`（单测 + 全仓 AST 依赖守卫）、`security/`（OS 沙箱越权 + Gate 拦截 + 脏树防误删）、`integration/`（端到端闭环 + L3 真实 Harness）
- **严格依赖倒置与无环边界（CI 全仓 AST 强制校验）**：
  - `domain/` 零外部依赖；`plugins/` 仅依赖 `domain/`；
  - `control/` **只依赖 `domain/` 与 `plugins/` 抽象端口**，严禁直接导入 `storage/`、`isolation/`、`adapters/` 具体实现；
  - `storage/`、`isolation/`、`adapters/` 仅实现 `plugins/` 端口，**三者之间严禁互相导入**；
  - 由 `cli/`（及后续 `api/`）作为组合根完成具体实现装配并注入 `control/`。

## 2. 常用命令与机械门禁
- **快速自举健康检查**：`./.agents/scripts/init.sh`（自动执行 `ruff` + `hygiene_check.py` + 非真实 Harness `pytest --durations=5`）
- **全仓文档与契约体检**：`python3 .agents/scripts/hygiene_check.py`（中段 `T198` 加 `--strict-contracts --phase P1`，终态 `T998` 加 `--strict-contracts` 强制校验 `GOAL.md` 条款 100% 绑定 `@pytest.mark.contract`）
- **代码风格检查（L1）**：`ruff check src tests`
- **自动化测试（L1/L2）**：`pytest -m "not real_harness" --durations=5`
- **安全越权专项测试**：`pytest -m security -v`
- **真实 Harness 实测（L3，需本机已安装 opencode）**：`pytest -m real_harness -v`
- **`hygiene_cmd`**：`ruff check src tests && python3 .agents/scripts/hygiene_check.py && pytest -q -m "not real_harness" --durations=5`

## 3. 工程与安全铁律（违反必打回）
1. **绝不扩张概念**：严守 9 个一等概念，不新增重型子系统、IoC 框架或外部中间件（Redis/Kafka）。
2. **Fail-Closed 绝不假装隔离**：目录分离不等于安全边界；Linux 沙箱优先 `bwrap`，无 `bwrap` 时自动回退 `unshare --user --map-root-user --mount`；探针返回 `FAIL`/`BLOCKED`（或 `DEGRADED` + 高风险/脚本 Skill）时必须硬中止，严禁回退无沙箱裸跑。
3. **绝不暴露宿主机敏感凭证**：沙箱内隐藏 `$HOME`（`~/.ssh`、`~/.aws`、`~/.gnupg`、`~/.config/agateon`），仅最小化挂载 Harness 必需认证路径。
4. **保护共享 `.git` 与未提交草稿**：Worktree 执行期间沙箱内主仓 `.git` 只读；回写时以 worktree 基线算 diff、以主仓基线查并发与脏文件重叠，严禁误删用户未跟踪/未提交本地文件。
5. **绝不弱化验证**：每条 `Evidence` 必须含 `executed`、`scope_covered`、`claims_proven`、`uncovered_gaps`；禁止把 `DeterministicScriptHarness` 当成真实 Harness L3 验收。
6. **跨会话决策留痕与零漂移口径**：跨轮接口约定与新发现的环境避坑点，实时追加 1–2 行至 `.agents/current/DECISIONS.md`（<= 80 行）；`HANDOFF.md` 与 `DECISIONS.md` 严禁写死易漂移的绝对行号或测试总数，只写机制结论与可复现命令。
7. **防假旋钮 / 零消费铁律**：凡在 `Profile` 或 `HarnessAdapter` 中声明的策略/档位旋钮，必须配行为级正反向测试证明其真实改变了运行时路径，严禁留下零消费死配置。
8. **已知环境防呆（已踩过的坑）**：
   - 测试断言绝不对绝对路径做 `"agateon" not in path` 子串匹配（默认克隆目录名为 `agateon/`，应校验相对路径）；
   - Ubuntu 24.04 CI runner 需在工作流放开 `kernel.apparmor_restrict_unprivileged_userns=0` 才能实跑 `unshare`；
   - 云端沙盒 `/tmp` 为 `noexec` 且 `BASH_ENV` 会在非交互 `bash` 切目录：`init.sh` 保持 POSIX `#!/bin/sh` 并设 `TMPDIR`，测试严禁硬编码 `/tmp/` 路径。

## 4. 按需加载技能索引（`.agents/skills/`）
- 同类工程踩坑出现两次时，优先固化进 `hygiene_check.py` / `init.sh` / AST 守卫 / 测试夹具，其次拆分为 `.agents/skills/<name>/SKILL.md`。
