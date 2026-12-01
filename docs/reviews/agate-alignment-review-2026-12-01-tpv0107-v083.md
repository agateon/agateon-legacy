# SELF-GATE 独立评审报告：TPV0107 v0.83.x 止血批四项修复

- **评审日期**：2026-12-01
- **评审分支**：`fix/tpv0107-v083-stabilization`（基线 `origin/main` @ `67b40481`）
- **评审角色**：独立协议与代码评审专家（独立子代理上下文 `c_7845d7fc18a0ac77`）
- **最终状态**：`ALIGNED / APPROVED`（首轮检出 2 项 BLOCKER + 2 项 MINOR，已全数修复并复验通过）

---

## 一、改动范围

1. `agate/scripts/check-changelog.py`（`RM-AG0120`）：右边界正则扩展为 `( |:|$|,|-|\)|）|，|：|、|。|\.)`，保留左侧 `(^|[^0-9])` 更长任务 ID 防误命中保护。
2. `agate/scripts/agate-debt-check.py`：新增 `check_unfenced_debt_sections()`，对含非空正文但缺少 ```` ```yaml ```` 围栏块的 `## DEBT\d+` 节 fail-closed 报错，同时保持存量 `tech-debt.md` 与 BDD-10 纯正文向后兼容。
3. `agate/scripts/check-judge-verdict.py`：非 legacy 任务 `_verdict_hash()` 改为对规范化 `{status, partial, criteria: sorted([[norm_bdd, verdict, evidence_digests]])}` 求 SHA-256（legacy 任务保持全文 SHA-256）。
4. `agate/assets/templates/dsh/agent.cordis.yml`：`tool-subagent` 显式开启 `modelSelection: true` 与 `modelDiscovery: true`。

---

## 二、首轮独立评审发现与整改闭环

| 编号 | 级别 | 独立评审发现 | 整改落点 | 复验结果 |
|---|---|---|---|---|
| **B1** | BLOCKER | 协议脚本改动提交缺可兑现的 `self-gate-review:` 路径留痕，触发 `test_tag0051_self_gate.py::test_bdd_22_protocol_commits_carry_falsifiable_self_gate_review` 失败 | 落盘本报告 `docs/reviews/agate-alignment-review-2026-12-01-tpv0107-v083.md` 并写入 commit message `self-gate-review:` trailer | `test_tag0051_self_gate.py` 15/15 PASS |
| **B2** | BLOCKER | `_verdict_hash()` 初版仅哈希 `(status, partial, [(bdd, verdict)])` 而未纳入证据文件指纹，导致多轮同项 FAIL 返工后哈希不变，绕过 `check-events.py` 的 `MAX_JUDGE_VERDICT_EVENTS = 2` 预算护栏 | 新增 `_evidence_digest_list()` 与 `_normalize_bdd_token()`，将每条 `criteria` 引用证据的规范化内容 SHA-256 纳入哈希载荷；同时处理 `c.get("verdict") or ""` 防 `None` 字符串化 | 仅改说明文字哈希不变；返工更新证据文件后即使同项仍 FAIL 哈希亦更新，单测覆盖通过 |
| **M1** | MINOR | `test_unfenced_debt_section_fails_closed` 未通过 `check-debt.py` 端到端断言 `returncode == 1`，且缺合法块与无围栏节混合用例 | 改为调用 `_run_check_debt(...)` 断言 `returncode == 1`，并新增合法围栏块 + 无围栏节混合文件用例 | `test_agate_debt_check.py` 全绿 |
| **M2** | MINOR | `check-judge-verdict.py` 第 687 行注释滞后，`bdd` 编号未做数字归一 | 同步更新注释并增加 `_normalize_bdd_token()`（`BDD-01` → `BDD-1`） | `test_check_judge_verdict.py` 全绿 |
