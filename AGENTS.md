# Agateon v1.0.0 — Entry Index (`AGENTS.md`)

Agateon `main` is the **clean-slate v1.0.0** codebase (legacy `v0.90.0` is preserved permanently on branch `release/v0.90` and tag `v0.90.0`).

## Required Reading Before Any Work
1. **Distributed Multi-Agent Protocol**: `.agents/PROTOCOL.md` (v6.2 — lock/CAS, `dev/auto-dev`, `IN_REVIEW`, L1/L2/L3, platform adapters for Gemini Task / DSH / OpenCode).
2. **Core Engineering Playbook**: `.agents/PLAYBOOK.md` (commands, `hygiene_cmd`, engineering & safety invariants).
3. **Frozen Product & Architecture Truth**:
   - `docs/v1/PRODUCT-BASELINE.md`
   - `docs/v1/ARCHITECTURE-AND-PROTO1.md`
   - `docs/v1/ROADMAP.md`

## Zero-Drift & No-Patching Rule
Code is the source of truth. Any change to architecture, contracts, commands, or safety rules MUST holistically update matching docs (or link to the single source of truth / archive obsolete docs) in the same PR. Never pile incremental patches onto stale code or docs.

## Quick Health Check
```bash
./.agents/scripts/init.sh
```
