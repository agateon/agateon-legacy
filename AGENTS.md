# Agateon v1.0.0 — Entry Index (`AGENTS.md`)

Agateon `main` is the **clean-slate v1.0.0** codebase (legacy `v0.90.0` is preserved permanently on branch `release/v0.90` and tag `v0.90.0`).

## Required Reading Before Any Work
1. **Distributed Multi-Agent Protocol**: `.agents/PROTOCOL.md` (v6.2 — lock/CAS, `dev/auto-dev`, `IN_REVIEW`, L1/L2/L3, platform adapters for Gemini Task / DSH / OpenCode).
2. **Core Engineering Playbook**: `.agents/PLAYBOOK.md` (commands, `hygiene_cmd`, engineering & safety invariants).
3. **Frozen Product & Architecture Truth**:
   - `docs/v1/PRODUCT-BASELINE.md`
   - `docs/v1/SYSTEM-TECH-SPEC.md` (Frozen System Tech Spec)
   - `docs/v1/ARCHITECTURE-AND-PROTO1.md`
   - `docs/v1/ROADMAP.md`

## Code-as-Truth & Low-Friction Doc Hygiene
- **Live entry docs** (`README*`, `.agents/PLAYBOOK.md`, `AGENTS.md`) track only directory layout, commands, and public contracts — update them in the same PR only when those facts change; do not duplicate internal code details.
- **Frozen baselines** (`docs/v1/*`) are NOT rewritten on routine small commits; revise holistically only on architecture-level shifts, and archive obsolete docs promptly.
- **No dirty patches**: avoid contradicting doc addenda or leftover dead code/shims, while avoiding petty doc-wording nitpicks in review.

## Quick Health Check
```bash
./.agents/scripts/init.sh
```
