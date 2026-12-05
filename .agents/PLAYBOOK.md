# Agateon v1.0.0 研发核心手册（PLAYBOOK）

> 精简高频索引（严格保持 <= 200 行）。产品与架构完整真相见 `docs/v1/PRODUCT-BASELINE.md` 与 `docs/v1/ARCHITECTURE-AND-PROTO1.md`。

## 1. 仓库拓扑
- `src/agateon/core/`：确定性控制面核心（9 实体模型、`ledger.py`、`contract.py`、`gate.py`、`assurance.py`、`flow.py`、`skills.py`、`memory.py`）
- `src/agateon/isolation/`：OS 沙箱封装（`sandbox.py`）、正反向 5 项越权探针（`probe.py`）、工作区隔离（`workspace.py`）
- `src/agateon/adapters/`：薄 Harness 适配器（`base.py`、`opencode.py`、`script_harness.py`、`cmdstream.py`）
- `src/agateon/cli/`：一等 CLI（`agateon ... --json`）
- `src/agateon/api/`：M3 FastAPI `/api/v1/*` + SSE（M1 暂不实现）
- `tests/`：`unit/`（单测）、`security/`（OS 沙箱越权 + Gate 拦截）、`integration/`（端到端闭环）
- `docs/v1/`：`PRODUCT-BASELINE.md`、`ARCHITECTURE-AND-PROTO1.md`、`ROADMAP.md`

## 2. 常用命令与门禁
- **10 秒自举健康检查**：`./.agents/scripts/init.sh`
- **代码风格检查（L1）**：`ruff check src tests`
- **自动化测试（L1/L2）**：`pytest -m "not real_harness"`
- **安全越权专项测试**：`pytest -m security -v`
- **真实 Harness 实测（L3，需本机已安装 opencode）**：`pytest -m real_harness -v`
- **`hygiene_cmd`**：`ruff check src tests && pytest -q -m "not real_harness"`

## 3. 工程与安全铁律（违反必打回）
1. **绝不扩张概念**：严守 9 个一等概念，不新增重型子系统或外部中间件（Redis/Kafka）。
2. **绝不假装隔离**：目录分离不等于安全边界；沙箱探针必须包含正向对照与 5 项反向越权实测，无 OS 沙箱时只能标 `DEGRADED/BLOCKED`。
3. **绝不暴露宿主机敏感凭证**：沙箱内隐藏 `$HOME`（`~/.ssh`、`~/.aws`、`~/.gnupg`、`~/.config/agateon`），仅最小化挂载 Harness 必需认证路径。
4. **保护共享 `.git` 元数据**：Worktree 执行期间沙箱内主仓 `.git` 只读或不可写，所有 Git 元数据写操作由控制面在沙箱外执行。
5. **绝不弱化验证**：每条 `Evidence` 必须含 `executed`、`scope_covered`、`claims_proven`、`uncovered_gaps`；禁止把 `DeterministicScriptHarness` 当成真实 OpenCode 验收。
6. **零项目目录污染**：测试与运行态全部通过临时 `AGATEON_HOME` 与临时目录隔离，严禁向用户项目写入隐藏状态文件。

## 4. 按需加载技能索引（`.agents/skills/`）
- 当前按需扩充；同类工程踩坑出现两次时，优先固化进 `init.sh` / Linter / 测试，其次拆分为独立 `.agents/skills/<name>/SKILL.md`。
