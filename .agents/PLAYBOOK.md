# Agateon v1.0.0 研发核心手册（PLAYBOOK）

> 精简高频索引（严格保持 <= 200 行）。产品与技术完整真相见 `docs/v1/PRODUCT-BASELINE.md`、`docs/v1/SYSTEM-TECH-SPEC.md`（冻结）与 `docs/v1/ARCHITECTURE-AND-PROTO1.md`。

## 1. 仓库拓扑与依赖倒置边界
- `src/agateon/domain/`：纯净的 9 个一等领域模型与支撑值对象（零 I/O、零外部依赖，AST 守卫）
- `src/agateon/plugins/`：5 类核心端口 Protocol（`HarnessAdapter` / `SandboxBackend` / `WorkspaceIsolator` / `Verifier` / `StoragePort`）与支持 `entry_points` 的轻量注册表 `ExtensionRegistry`
- `src/agateon/storage/`：实现 `StoragePort`（SQLite WAL、Schema 迁移、原子 `ActionGrant` 扣减、`artifacts`、双收件箱与 SHA-256 哈希链账本）
- `src/agateon/isolation/`：实现 `SandboxBackend` 与 `WorkspaceIsolator`（Linux `bwrap` / `unshare` 封装、正反向 5 项越权探针、Git Worktree / Staged 工作区隔离）
- `src/agateon/adapters/`：实现 `HarnessAdapter`（`opencode.py`、`script_harness.py`、`cmdstream.py`）
- `src/agateon/control/`：确定性控制面（`contract.py`、`gate.py`、`assurance.py`、`flow.py`、`skills.py`、`memory.py`）
- `src/agateon/cli/`、`api/`、`mcp/`：薄交付接口层与启动组合根（M1 已交付 `probe`/`run-proto`/`verify-receipt`，M3 做 API/MCP）
- `tests/`：`unit/`（单测与全仓 AST 守卫）、`security/`（OS 沙箱越权 + Gate 拦截）、`integration/`（端到端闭环与 `real_harness` L3 测试）
- **严格依赖倒置与无环边界**：
  - `domain/` 零外部依赖；`plugins/` 仅依赖 `domain/`；
  - `control/` **只依赖 `domain/` 与 `plugins/` 抽象端口**，严禁直接导入 `storage/`、`isolation/`、`adapters/` 具体实现；
  - `storage/`、`isolation/`、`adapters/` 仅实现 `plugins/` 端口，**三者之间严禁互相导入**；
  - 由 `cli/`（及后续 `api/`）作为组合根完成具体实现装配并注入 `control/`。

## 2. 常用命令与门禁
- **快速自举健康检查**：`./.agents/scripts/init.sh`
- **代码风格检查（L1）**：`ruff check src tests`
- **自动化测试（L1/L2）**：`pytest -m "not real_harness"`
- **安全越权专项测试**：`pytest -m security -v`
- **真实 Harness 实测（L3，需本机已安装并认证 opencode）**：`pytest -m real_harness -v`（只读 `.git` 保护下 OpenCode 配置需设 `"snapshot": false`）
- **Prototype 1 CLI 入口**：`agateon probe --json`、`agateon run-proto ... --json`、`agateon verify-receipt --receipt <p> --db <db> --json`
- **`hygiene_cmd`**：`ruff check src tests && pytest -q -m "not real_harness"`

## 3. 工程与安全铁律（违反必打回）
1. **绝不扩张概念**：严守 9 个一等概念，不新增重型子系统、IoC 框架或外部中间件（Redis/Kafka）。
2. **绝不假装隔离**：目录分离不等于安全边界；Linux 沙箱优先 `bwrap`，无 `bwrap` 时自动回退 `unshare --user --map-root-user --mount`（已实测在云端沙盒可用）；沙箱探针必须包含正向对照与 5 项反向越权实测，无 OS 沙箱时只能标 `DEGRADED/BLOCKED`，且 M1 联网 OpenCode 态如实标注 `net_isolated: false`。
3. **绝不暴露宿主机敏感凭证**：沙箱内隐藏 `$HOME`（`~/.ssh`、`~/.aws`、`~/.gnupg`、`~/.config/agateon`），仅最小化挂载 Harness 必需认证路径。
4. **保护共享 `.git` 元数据**：Worktree 执行期间沙箱内主仓 `.git` 只读或不可写，所有 Git 元数据写操作由控制面在沙箱外执行。
5. **绝不弱化验证**：每条 `Evidence` 必须含 `executed`、`scope_covered`、`claims_proven`、`uncovered_gaps`；禁止把 `DeterministicScriptHarness` 当成真实 OpenCode 验收。
6. **零项目目录污染**：测试与运行态全部通过临时 `AGATEON_HOME` 与临时目录隔离，严禁向用户项目写入隐藏状态文件。
7. **代码即事实与分层防漂移**：仅在改动目录拓扑、入口命令或公开契约时同 PR 更新活文档（`README*`/`PLAYBOOK.md`/`AGENTS.md`）；`docs/v1/*` 冻结基线平时不动、过时即归档；文档修订不叠前后矛盾补丁，代码不留死分支/脏垫片，评审不抓措辞小毛病。

## 4. 按需加载技能索引（`.agents/skills/`）
- 当前按需扩充；同类工程踩坑出现两次时，优先固化进 `init.sh` / Linter / AST 守卫 / 测试，其次拆分为独立 `.agents/skills/<name>/SKILL.md`。
