# Agateon G1 (Prototype 1) — L3 真实 Linux + 真实 OpenCode 端到端实测验收证据

> **Goal ID**：`G1`（Agateon v1.0.0 Prototype 1）  
> **Task ID**：`T999`  
> **实测时间（UTC）**：`2026-12-05T08:38:56Z`  
> **执行节点**：`Agateon_ghs_05`（epoch 17，Linux x86_64 + Python 3.11.2 + `unshare` 内核命名空间沙盒）  
> **真实 Harness**：`opencode` **`1.19.6`**（`--format json` 原生流式事件输出，模型 `xrouter/nx1`，自定义 OpenAI 兼容 Provider，**零明文密钥入仓**）

---

## 1. 环境与能力探测证据

- **OS 沙箱后端**：`unshare`（`--user --map-root-user --mount --pid --fork`，无网探针附加 `--net`）
  - 5 项正向对照：全部 `true`（含最小凭证只读挂载可读、隔离工作区可写）
  - 5 项反向内核越权实测：全部 `true`（原目录 abs/`../`/symlink 写拒且 SHA-256 零变化、`$HOME` 敏感目录隐藏、断网阻断、`sh -c` 孙进程继承、`SIGKILL` 零孤儿残留）
  - 离线探针判定：`PASS`（`fs_isolated: true`、`net_isolated: true`）；OpenCode 联网执行态按 `SYSTEM-TECH-SPEC.md` §3.2 如实标注 `allow_network=True`（`net_isolated: false`）
- **OpenCode 能力探测（`OpenCodeAdapter.probe_capabilities()`）**：
  - `available: true`
  - `version: "1.19.6"`
  - `supports_json_stream: true`
  - `supports_worktree: true`、`supports_os_sandbox: true`、`supports_skill_dir: true`
- **凭证最小挂载核验（`OpenCodeAdapter.minimal_runtime_mounts()`）**：
  - 沙盒内以 `tmpfs`（`256m`）完整隐藏宿主机 `$HOME`（`~/.ssh`、`~/.aws`、`~/.gnupg`、`~/.config/agateon` 均不可见）；
  - 仅只读挂载 OpenCode 必需的 `~/.local/share/opencode/auth.json` 及用户级二进制目录（`~/.local/bin`、`~/.local/lib/node_modules`），自动化断言确认挂载列表 100% 不含任何敏感目录路径。

---

## 2. 真实 OpenCode 双模式端到端实测数据

测试套件：`pytest -m real_harness -v -s`（`tests/integration/test_real_opencode_l3.py::test_real_opencode_l3_git_and_non_git_end_to_end`）

| 场景 | 隔离模式 | 端到端耗时（含冷启动+探针+推理+回写） | JSON 事件解析数 | JSON Schema 一次通过率 | 裁决与回写 | `.agents/` 零污染 | 离线 Receipt 验真 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Git 仓库任务** (`goal-l3-git_worktree`) | `git_worktree`（主仓 `.git` 只读保护） | **5,931 ms** | `6`（`lifecycle`, `tool_call`, `lifecycle`, `lifecycle`, `assistant_text`, `lifecycle`） | **100%**（6/6 结构化事件一次解析通过） | `PASS` / `write_back_applied: true` | 通过（原仓无 `.agents/` 残留） | `valid: true` |
| **非 Git 目录任务** (`goal-l3-staged_cow`) | `staged_cow`（CoW 暂存 + 并发哈希校验） | **6,851 ms** | `6`（`lifecycle`, `tool_call`, `lifecycle`, `lifecycle`, `assistant_text`, `lifecycle`） | **100%**（6/6 结构化事件一次解析通过） | `PASS` / `write_back_applied: true` | 通过（原目录无 `.agents/` 残留） | `valid: true` |

---

## 3. 离线 `Verifiable Receipt` 验真输出（CLI `agateon verify-receipt --json`）

```json
[
  {
    "mode": "git_worktree",
    "opencode_version": "1.19.6",
    "model": "xrouter/nx1",
    "sandbox_backend": "unshare",
    "elapsed_ms": 5931,
    "events_parsed": 6,
    "verdict": "PASS",
    "write_back_applied": true,
    "verify_receipt": {
      "valid": true,
      "ledger_chain_valid": true,
      "head_hash_matched": true,
      "artifact_hash_matched": true,
      "receipt_goal_id": "goal-l3-git_worktree",
      "reasons": []
    }
  },
  {
    "mode": "staged_cow",
    "opencode_version": "1.19.6",
    "model": "xrouter/nx1",
    "sandbox_backend": "unshare",
    "elapsed_ms": 6851,
    "events_parsed": 6,
    "verdict": "PASS",
    "write_back_applied": true,
    "verify_receipt": {
      "valid": true,
      "ledger_chain_valid": true,
      "head_hash_matched": true,
      "artifact_hash_matched": true,
      "receipt_goal_id": "goal-l3-staged_cow",
      "reasons": []
    }
  }
]
```

---

## 4. L3 实测发现并当轮修复的真实工程问题

1. **最小挂载透传缺口**：`PrototypeFlowRunner.run_goal_loop()` 此前构造 `SandboxPolicy` 时未透传适配器的 `minimal_credential_mounts` / `minimal_env`；已补齐透传并在 `OpenCodeAdapter` 新增非重叠 `minimal_runtime_mounts()`（兼容用户级 `~/.local/bin/opencode` 安装）及标准用户目录二进制回退发现。
2. **沙盒隐藏 `$HOME` 的 `tmpfs` 容量**：`UnshareSandboxBackend` 原 `64m` 上限在真实 OpenCode 首次初始化缓存与会话库时偏紧；已调优至 `256m`，所有临时会话数据随沙盒退出自动销毁、零污染宿主机 `$HOME`。
3. **只读 `.git` 与 OpenCode 内部 Snapshot 兼容**：在 `GitWorktreeIsolator` 只读保护主仓 `.git` 时，需在 OpenCode 配置中设置 `"snapshot": false`（避免 OpenCode 尝试写受保护的 `.git` 对象），由 Agateon 控制面在沙箱外统一负责 diff 与受控回写。

---

## 5. 全量门禁实跑结果

- `ruff check src tests`：退出码 `0`（零告警）
- `pytest -m 'not real_harness' -v`：退出码 `0`（`45 passed`）
- `pytest -m real_harness -v`：退出码 `0`（`1 passed`，Git 与非 Git 双真实 OpenCode 闭环全绿）
- `test -s .agents/current/L3-EVIDENCE.md`：退出码 `0`
