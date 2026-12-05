# Agateon

**Open-Domain, Goal-Driven, Verifiable Control Plane Above AI Harnesses.**

[中文文档 (README.zh-CN.md)](README.zh-CN.md) · [Product Design Baseline](docs/v1/PRODUCT-BASELINE.md) · [System Tech Spec](docs/v1/SYSTEM-TECH-SPEC.md) · [Architecture & Prototype 1](docs/v1/ARCHITECTURE-AND-PROTO1.md) · [Roadmap](docs/v1/ROADMAP.md)

> **v1.0.0 Clean-Slate Rebuild**: `main` is the clean-slate `v1.0.0` architecture (**M0–M1** merged; **M2** L2 closure complete, awaiting local L3 real-harness verification). Legacy `v0.90.0` is permanently preserved on branch [`release/v0.90`](https://github.com/randomgitsrc/agateon/tree/release/v0.90) and tag [`v0.90.0`](https://github.com/randomgitsrc/agateon/releases/tag/v0.90.0).

---

## Why Agateon?

In the AI era, execution is getting cheap — **human attention is the scarcest, most expensive resource**.

Modern AI coding harnesses (Claude Code, OpenAI Codex, OpenCode, DeepSeek Harness) are already extraordinary executors. They natively ship Git worktrees, subagents, `SKILL.md` / MCP loading, and local sandboxes. Yet people still feel forced to babysit sessions and read walls of diffs because single-session harnesses lack a **verifiable control plane**:

- Can you walk away knowing an agent won't escape into your original workspace or trigger irreversible external actions?
- Can you trust that "all subtasks passed" actually satisfies your original goal — without the model silently weakening acceptance criteria?
- If you start with a blank harness (or switch vendors tomorrow), do your workflows, skills, and project knowledge survive?

**Agateon sits *above* your existing harnesses** so you can hand off complex, open-domain goals and verify the outcome quickly from concise, objective evidence — without becoming a full-time AI babysitter.

---

## What Agateon Does (and Deliberately Does NOT Do)

### Four Core Pillars
1. **Goal-Driven Verifiable Delivery**: Anchors every mission to an immutable `OutcomeContract` (explicitly tagging `user_explicit`, `model_derived`, and `unconfirmed_assumption` clauses), runs outcome-oriented tiered verification (`Tier 1` deterministic evidence → `Tier 2` single-harness isolated-context review → optional `Tier 3` cross-model review), and delivers a **concise, evidence-backed `Verifiable Receipt`** anchored by a local SHA-256 hash-chain ledger.
2. **Profile-Driven Flows & Blank-Harness Skill Provisioning**: Separates **`Profile`** (control-plane orchestration & governance blueprint) from **`Skill`** (AAIF open-standard `SKILL.md` equipment provisioned to harnesses). Even with a brand-new blank harness, Agateon can discover, adapt, risk-scan, and ephemerally inject skills without polluting your project or global config.
3. **True Execution-Time Isolation & `Pre-Action Gate`**: Never confuses directory separation (`git worktree` / CoW staged copy) with a security boundary. Combines workspace separation + runtime-probed OS/container sandboxing + `Pre-Action Gate` with unforgeable, atomic-budget `ActionGrant` tokens for external side effects.
4. **Vendor-Neutral Local Memory & Minimal Supervision**: Stores preferences, workspace knowledge, and verified Profiles/Skills locally in SQLite WAL (with write-time AUDN curation). Runs autonomously by default, silences non-blocking scope creep into `Follow-up Proposals`, and only escalates genuine high-risk or ambiguous decisions to `Human Inbox`.

### Clear Boundaries
- **Works with ONE harness**: No mandatory multi-vendor setup and no extra raw LLM API keys required (Harness-First).
- **Drives native harness capabilities instead of rebuilding them**: Uses native worktrees, sandboxes, JSON schemas, and `SKILL.md` loaders where available; provides control-plane fallbacks where harnesses fall short (non-Git directories, shared `.git` protection, external side effects).
- **Explicit non-goals**: Not an LLM API proxy/gateway, not a coding harness, not a heavy code-diff IDE, not an IM channel router, and not a corporate org-chart ERP.

---

## Architecture & Repository Layout

Agateon v1.0.0 uses a **Hexagonal (Ports-and-Adapters) Python 3.11+ `src/` layout** with a lightweight, Cordis-inspired extension registry (`src/agateon/plugins/`) for clean pluggability without heavy IoC framework overhead:

```text
agateon/
├── AGENTS.md                         # Entry index for multi-harness collaboration
├── .agents/                          # Distributed multi-agent dev protocol (v7.0)
│   ├── PROTOCOL.md                   # Lock/CAS, dev/auto-dev, L1/L2/L3, platform adapters
│   ├── PLAYBOOK.md                   # Concise engineering handbook & hygiene commands
│   ├── lock.json                     # Global distributed lease lock (v2)
│   └── scripts/init.sh               # Quick environment bootstrap & baseline health check
├── docs/v1/
│   ├── PRODUCT-BASELINE.md           # Frozen product design baseline
│   ├── SYSTEM-TECH-SPEC.md           # Frozen system requirements & technical spec
│   ├── ARCHITECTURE-AND-PROTO1.md    # Architecture & Prototype 1 engineering spec
│   └── ROADMAP.md                    # Living M0–M4 milestone & decision ledger
├── src/agateon/
│   ├── domain/                       # Pure 9 first-class domain models (zero I/O)
│   ├── plugins/                      # Extension Protocols & lightweight Registry (entry_points)
│   ├── storage/                      # SQLite WAL, migrations, SHA-256 hash-chain ledger
│   ├── isolation/                    # OS Sandbox backends, 5-test Runtime Probe, Workspace Isolators
│   ├── adapters/                     # Thin Harness Adapters (OpenCode, DSH, future Claude/Codex) & CmdStream
│   ├── control/                      # Deterministic Control Plane (Profile, Planner, Contract, Gate, Assurance, Flow, Skills, Memory)
│   ├── cli/                          # First-class CLI (`agateon ... --json`)
│   ├── api/                          # M3: FastAPI /api/v1/* + OpenAPI 3.1 + SSE
│   └── mcp/                          # M3: Thin MCP facade over Control Plane
├── web/                              # M3: API-First Desktop + Mobile PWA Workbench
└── tests/
    ├── unit/                         # Fast deterministic unit tests
    ├── security/                     # Real OS sandbox positive/negative escape & Gate tests
    └── integration/                  # End-to-end Git, non-Git & real-harness vertical slices
```

**Strict dependency inversion (enforced by AST CI guard)**: `control/` depends only on `domain/` and `plugins/` port Protocols; `storage/`, `isolation/`, and `adapters/` implement ports and never import one another; `cli/` (and M3 `api/`) acts as the composition root.

---

## Development Status & Quick Check

Agateon v1.0.0 is built incrementally in small, verifiable vertical slices:
- **M0 (Done)**: Clean-slate repository layout, frozen docs, `.agents/` distributed dev foundation & CI.
- **M1 (Done — Prototype 1)**: Linux/WSL2 OS Sandbox (`bwrap` / `unshare`) + 5-test positive/negative runtime probe → `Pre-Action Gate` → real **OpenCode** single-harness vertical slice (Git & non-Git L3 verified) → evidence-gap verification & offline SHA-256 `Verifiable Receipt`.
- **M2 (L2 Complete, Awaiting L3)**: 6-element `Profile` DAG & conflict serialization, dynamic `PlanRevision` replanner & 4-class change boundaries, `SKILL.md` static risk scanner & 4-state lifecycle, 3-layer local AUDN memory, **DSH** thin adapter & CmdStream IR, optional `Tier 3` heterogeneous cross-review with honest single-harness Tier 2 fallback, and `agateon profile/skill/memory/run-flow --json`.
- **M3–M4**: Local Zero-Trust Egress/Auth Proxy + API-First Web/Mobile PWA & MCP (M3) → macOS/Claude/Codex & `v1.0.0` release (M4).

```bash
# Quick baseline health check (Python 3.11+, ruff, non-real-harness pytest)
./.agents/scripts/init.sh

# First-class CLI commands (all support --json)
agateon probe --json
agateon profile list --db <db> --json
agateon skill list --db <db> --json
agateon memory list --db <db> --json
agateon run-flow --workspace <dir> --db <db> --receipt <receipt.json> --profile-file <profile.json> --json
agateon verify-receipt --receipt <receipt.json> --db <db> --json
```

## License

See [LICENSE](LICENSE).
