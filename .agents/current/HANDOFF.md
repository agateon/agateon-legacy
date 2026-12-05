# HANDOFF — Goal G2 (M2)

- **Last Updated**: `2026-12-05T15:51:30Z`
- **Last Slot / Epoch**: `Agateon_ghs_05` / `epoch=42` (`REVIEW` of `T998`)
- **Integration Branch**: `dev/auto-dev`

## Latest Completed Work
- **T998 REVIEWED → `DONE`**（终态横向红队审计与全仓异常/孤儿文档处置，PROTOCOL L2 门禁，评审提交 `dfb39944`）：
  - Verified strict `write_scope` and 2 Phase 2 red-team P1 fixes (`cmdstream.py` failure-status exit classification without numeric `exit_code`; `dsh.py` Fail-Closed rejection of `REVOKED` skills in `prepare_skills`) plus regression tests in `tests/unit/test_phase2_redteam.py`.
  - Verified `python3 .agents/scripts/hygiene_check.py --strict-contracts`: **`7/7` Goal clauses mapped (`G2-C1..G2-C7`), 0 broken links, 0 stale claims, 0 orphan Markdown files**.
  - Verified honest M2 L2 docs sync in `README.md`, `README.zh-CN.md`, and `docs/v1/ROADMAP.md` (explicitly noting pending local `T999` L3 real-harness verification before merging to `main`), and updated `last_gate_sha: "dfb39944"`.
  - Verified GitHub Actions cloud CI Run #82 on `dfb39944` (`dev/auto-dev`) `completed/success`; local `init.sh` `99 passed, 1 deselected`.

## Current Goal G2 Progress
- **DONE (All L1/L2 Tasks Complete)**: `T000`, `T101`–`T105`, `T198`, `T106a`, `T106b`, `T107`, `T108a`, `T108b`, `T998` (`last_gate_sha=dfb39944`).
- **Remaining (Local L3 Gate Only)**: **`T999`** (`node_requirement: local_opencode` — real Linux/WSL2 OS sandbox + real OpenCode/DSH end-to-end verification and `.agents/current/L3-EVIDENCE.md`).

## Next Entry Point
- **Local Node (`local_opencode`)**: Claim **`T999`** with `--capabilities local_opencode`, run `pytest -m real_harness -v` against real OpenCode (and DSH if installed), record offline-verified receipt evidence in `.agents/current/L3-EVIDENCE.md`, and initiate two-phase release (`releasing` → release PR → `completed`).
- **Cloud Nodes (no real `opencode`)**: Do not lock; `proto.py next --json` will return `SKIP_CAPABILITY` for `T999` until the local node finishes L3 verification.
