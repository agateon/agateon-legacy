# Agateon G2 (M2) — L3 真实 Linux + 真实 OpenCode 端到端实测验收证据

> **Goal ID**：`G2`（Agateon v1.0.0 M2：Profile 任务流、Skill 生命周期、三层 AUDN 记忆与 DSH 接入）  
> **Task ID**：`T999`  
> **实测时间（UTC）**：`2026-12-05T23:19:53Z`  
> **执行节点**：`Agateon_ghs_05`（epoch 43，Linux x86_64 + Python 3.11.2 + `unshare` 内核命名空间沙箱）  
> **真实 Harness**：`opencode` **`1.19.6`**（`--format json`，模型 `xrouter/nx1`，通过 `OPENCODE_CONFIG` 挂载，**零明文密钥入仓**）；本机 `DshAdapter().probe_capabilities()` 诚实回报 `available=false`（未安装 `dsh` 二进制）

---

## 1. 环境与能力探测证据

- **OS 沙箱后端**：`unshare`（`--user --map-root-user --mount --pid --fork`，隐藏宿主机 `$HOME` 为独立 `tmpfs` `256m`，只读保护原工作区与主仓 `.git`）
- **OpenCode 能力探测（`OpenCodeAdapter.probe_capabilities()`）**：
  - `available: true`、`version: "1.19.6"`、`supports_json_stream: true`
  - `minimal_runtime_mounts()` 自动化断言确认 100% 不含 `.ssh` / `.aws` / `.gnupg` / `.config/agateon`
- **DSH 能力探测（`DshAdapter.probe_capabilities()`）**：
  - `available: false`（诚实降级，触发高风险 Goal 单 Harness `Tier 1 + Tier 2` 复核并在 `AssuranceRecord` 与 `VerifiableReceipt` 显式标注 `degraded_from_tier3: true` 与 `uncovered_gaps`）

---

## 2. 真实 OpenCode L3 全量实测命令与结果

实跑命令：`env OPENCODE_CONFIG=<external_config> pytest -m real_harness -v -s`  
实跑结论：**`2 passed, 99 deselected in 25.18s`**（退出码 `0`）

| 测试用例 / 场景 | 隔离模式 | 端到端耗时 | JSON 事件解析数 | M2 控制面闭环要素 | 裁决与回写 | `.agents/` 零污染 | 离线 Receipt 验真 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `goal-l3-git_worktree` | `git_worktree` | **5,708 ms** | `6` | 真实 OpenCode Git 工作区隔离 + Skill 注入剥离 | `PASS` / `write_back_applied: true` | 通过 | `valid: true` |
| `goal-l3-staged_cow` | `staged_cow` | **6,413 ms** | `6` | 真实 OpenCode 非 Git CoW 隔离 + Skill 注入剥离 | `PASS` / `write_back_applied: true` | 通过 | `valid: true` |
| `goal-m2-l3-opencode` | `git_worktree` | **10,784 ms** | `12` | Profile 6 要素 DAG (`v1`) → `DynamicPlanner` (`v2`) → Skill 四态 (`verified`) → 3 层 AUDN 记忆 (`ADD`+`NOOP`+上下文注入) → 单 Harness `Tier 2` 诚实降级 | `PASS` / `write_back_applied: true` | 通过 | `valid: true` |

---

## 3. 离线 `Verifiable Receipt` 验真输出（`agateon verify-receipt --json`）

```json
{
  "goal_id": "goal-m2-l3-opencode",
  "opencode_version": "1.19.6",
  "model": "xrouter/nx1",
  "dsh_available": false,
  "sandbox_backend": "unshare",
  "plan_revision_version": 2,
  "skill_state": "verified",
  "memory_entries_injected": 1,
  "assurance_tier": 2,
  "degraded_from_tier3": true,
  "elapsed_ms": 10784,
  "events_parsed": 12,
  "verdict": "PASS",
  "write_back_applied": true,
  "verify_receipt": {
    "valid": true,
    "ledger_chain_valid": true,
    "head_hash_matched": true,
    "artifact_hash_matched": true,
    "receipt_goal_id": "goal-m2-l3-opencode",
    "reasons": []
  }
}
```

---

## 4. 全量门禁复核结果

- `ruff check src tests`：退出码 `0`（零告警）
- `python3 .agents/scripts/hygiene_check.py --strict-contracts`：退出码 `0`（`7/7` 条款 100% 映射、0 断链、0 陈旧口径）
- `pytest -q -m 'not real_harness'`：退出码 `0`（`99 passed, 2 deselected`）
- `pytest -m real_harness -v -s`：退出码 `0`（`2 passed, 99 deselected`）
- `python3 .agents/scripts/proto.py check` 与 `proto.py verify-diff --strict-scope`：退出码 `0`
