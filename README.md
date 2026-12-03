<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/logo-lockup-dark-bg.svg">
    <img alt="Agateon" width="320" src="docs/brand/logo-lockup.svg">
  </picture>
</p>

# Agateon
> An Intent-to-Outcome AI agent control-plane runtime that verifies autonomous work the way a build system verifies a compiler.

[![version](https://img.shields.io/badge/version-v0.83.4-blue)](https://github.com/randomgitsrc/agateon)
[![license](https://img.shields.io/badge/license-MIT-green)](LICENSE)

[English](README.md) | [中文](README.zh-CN.md)

## What is Agateon?

Agateon is a **local stateful AI agent control-plane runtime** (Python 3.8+ stdlib + PyYAML + SQLite WAL, no external database or daemon required). Instead of trusting an LLM agent to self-report "done" inside a long chat session, Agateon turns a high-level **Intent** into bounded, verifiable **WorkUnits**, executes them in isolated environments across pluggable agent harnesses (DSH, Claude Code, Codex, OpenCode, or any CLI), and gates completion on **independent 4-state verification** (`PASS` / `FAIL` / `UNKNOWN` / `NEEDS_HUMAN_DECISION`).

Behavior is governed by **composable versioned Profiles** (`general-task`, `research-evidence`, `software-task`, or compositions like `research-evidence+software-task`) that drive isolation mode (`git_worktree` vs `workspace`), worker/reviewer role templates, default verification commands, and claim/semantic-review gates. Everything is accessible through one shared engine via **CLI (`agate-rt.py`)**, **local HTTP API**, **MCP Server**, and a **standalone local Web UI**.

> agent gates on → Agateon

## Why Agateon?

LLM agents are powerful but brittle on multi-step work: context degrades, edits spill outside scope, rate limits stall progress, and "looks right" becomes the only quality signal. Agateon moves control and verification out of the agent's prompt and into a deterministic local control plane:

- **Profile-driven execution & assurance.** Profiles declare isolation mode (`git_worktree` for code vs `workspace` for non-code tasks), worker/reviewer role instructions, default verification commands, and strictness rules (`require_claims_evidence`, `require_semantic_review`). Composing profiles (`a+b`) applies strictest-wins merging so safety never downgrades.
- **Transactional state & crash recovery.** Every `Task`, `WorkUnit`, `Dispatch`, `AssuranceRecord`, and `Event` commits atomically to local SQLite WAL (`.agate-runtime/runtime.db`). Intent is recorded before external launch; interrupted runs converge deterministically via 5-way `UNKNOWN` reconciliation without duplicate side effects.
- **Mechanical isolation & independent verification.** Software tasks run in detached Git Worktrees with mechanical changeset scope audits; verification runs outside the Worker context via deterministic `argv` commands, artifact SHA-256 checks, and optional independent semantic review using a separate candidate model.
- **Unified Human Attention Queue.** Scope violations, workspace conflicts, unbacked claims, and `NEEDS_HUMAN_DECISION` verdicts surface in one inbox across CLI, HTTP API, MCP, and Web UI (`APPROVE` / `REJECT` / `RETRY`).

## How it works

```
Intent + Outcome + Claims
  │ bound to Composable Profile(s) (general-task / research-evidence / software-task / a+b)
  ▼
Task ──▶ WorkUnits (ScopeSpec · depends_on · expected_outputs · VerifySpec · tier/role)
  │ scheduled in dependency-gated, scope-disjoint Waves (WorkUnitScheduler + DispatchTierRouter)
  ▼
Dispatch (frozen contract SHA-256 · role templates injected · Git Worktree or workspace isolation)
  │ executed via pluggable Harness Adapter (DSH / Claude Code / Codex / OpenCode / Subprocess CLI)
  ▼
Independent Assurance (DeterministicVerifier + optional IndependentSemanticReviewer)
  ├── PASS                 ──▶ controlled changeset import ──▶ next Wave / Task COMPLETED
  ├── FAIL                 ──▶ bounded failure recorded (never silently retried on business failure)
  └── UNKNOWN / NEEDS_HUMAN_DECISION ──▶ Human Attention Queue (CLI / HTTP / MCP / Web UI)
```

Full runtime architecture, CLI reference, and migration playbook: [`docs/guides/v0.9.0-runtime-guide.md`](docs/guides/v0.9.0-runtime-guide.md).

## Quick start

1. **Install Agateon** (versioned layout under `~/.agate/vX.Y.Z/` with `latest` / `current` pointers):
   ```bash
   curl -sSL https://raw.githubusercontent.com/randomgitsrc/agateon/main/install.sh | bash
   ```
   Version management commands (see [`agate/UPGRADING.md`](agate/UPGRADING.md) for the full lifecycle matrix):
   ```bash
   install.sh --versions                                  # enter versioned layout explicitly
   python3 ~/.agate/scripts/agate-install.py latest       # update to the latest version (idempotent)
   python3 ~/.agate/scripts/agate-install.py v0.83.4      # pin a specific version
   python3 ~/.agate/scripts/agate-install.py --check      # environment probe
   ```
2. **Run a task with the v0.9.0 Control-Plane Runtime (`agate-rt.py`):**
   ```bash
   # Create a Task with a single or composed Profile (a+b) and optional Claims
   python3 agate/scripts/agate-rt.py create \
     --task-id T1 --title "Ship Feature X" --intent "Implement and verify feature X" \
     --profile software-task --claim "All unit tests pass"

   # Plan bounded WorkUnits (supports --depends-on, --tier, --role, --verify-cmd)
   python3 agate/scripts/agate-rt.py plan \
     --task-id T1 --wu-id wu1 --objective "Update src/app.py" \
     --include "src/" --expected-output "src/app.py" --verify-cmd "python3 -m pytest -q"

   # Execute dependency-gated, scope-disjoint waves
   python3 agate/scripts/agate-rt.py schedule --task-id T1

   # Inspect tasks or resolve Human Attention items
   python3 agate/scripts/agate-rt.py list-tasks
   python3 agate/scripts/agate-rt.py attention --task-id T1
   ```
3. **Launch the local Web UI / HTTP API or MCP Server:**
   ```bash
   python3 agate/scripts/agate-rt.py serve-http --port 8765   # JSON API + Web UI at http://127.0.0.1:8765/ui
   python3 agate/scripts/agate-rt.py serve-mcp                # JSON-RPC 2.0 MCP Server over stdio
   ```
4. **(Optional) Register platform orchestrator & git hooks** for the Markdown workflow:
   ```bash
   python3 ~/.agate/scripts/agate-setup.py
   ```

## Supported harnesses & platforms

| Harness / Platform | Runtime Adapter (`agate/adapters/`) | Legacy P0–P8 Setup (`agate-setup.py`) |
|--------------------|-------------------------------------|---------------------------------------|
| DSH                | `DshAdapter` (`dsh acp --headless` + Cordis plugin) | Agent-preset trio |
| Claude Code        | `ClaudeCodeAdapter`                 | Agent markdown file |
| Codex              | `CodexCliAdapter`                   | Skill registration |
| OpenCode           | `OpenCodeAdapter`                   | Agent markdown file |
| Custom CLI         | `SubprocessCliAdapter`              | — |

Platform details (including native Windows / Git for Windows) are in [`agate/platform-notes.md`](agate/platform-notes.md) and [`agate/SETUP.md`](agate/SETUP.md).

## Legacy compatibility mode (P0–P8 Markdown protocol)

Agateon v0.9.0 remains **100% backward-compatible** with existing `P0–P8` + `P6.5` Markdown tasks (`agate-workspace/tasks/`), phase cards (`agate/WORKFLOW.md`), and `check-*.py` git hooks:

- Runtime state lives in `.agate-runtime/` and never mutates `agate-workspace/tasks/`.
- Import historical Markdown tasks & `gate-events.jsonl` read-only into SQLite/Web UI with `agate-rt.py import-legacy --tasks-dir agate-workspace/tasks`.
- Export hash-chained `gate-events.jsonl` (validated by `agate/scripts/check-events.py`) with `agate-rt.py export-ledger --task-id <ID> --output <DIR>`.
- Roll back to pure Markdown mode at any time by removing `.agate-runtime/`.

## Uninstalling

```bash
# Remove platform artifacts + every project agateon was installed into (incl. git hooks), then the body
python3 ~/.agate/scripts/agate-setup.py --uninstall --all-projects --purge
```

Three guarantees:

| Guarantee | Detail |
|-----------|--------|
| **Never deletes your files by mistake** | Every removal is gated on **verified ownership** (symlink points into this install? content equals the authoritative template?); anything unprovable is **kept and reported**, never guessed at |
| **Never touches your work data** | `agate-workspace/` (tasks / retros / tech debt), `.agate-runtime/`, `.agate-version`, `AGENTS.md` etc. are **reported, not deleted** — those are your results, not install artifacts |
| **Leaves no broken state** | Any hook that existed before is backed up at install time and **restored** on uninstall; otherwise you would be left with dangling symlinks to deleted scripts (**a stale copy-mode hook stays executable and makes `git commit` fail outright (a dangling symlink, or a non-executable copy, is silently ignored by git)**) |

Step by step:

```bash
python3 ~/.agate/scripts/agate-setup.py --list                      # see what is installed (incl. ledger projects)
python3 ~/.agate/scripts/agate-setup.py --uninstall --dry-run       # preview removals
python3 ~/.agate/scripts/agate-setup.py --uninstall --scope global  # global artifacts only
python3 ~/.agate/scripts/agate-setup.py --uninstall --all-projects  # global + every ledged project
python3 ~/.agate/scripts/agate-setup.py --uninstall --purge         # then delete the body itself
```

If the install root is not the default (i.e. `AGATE_HOME` was set), substitute the real path for `~/.agate`; `--list` prints it.

## Documentation

| If you want to… | Read |
|-----------------|------|
| Use the v0.9.0 Control-Plane Runtime (Profiles, CLI, HTTP API, MCP, Web UI, migration) | [`docs/guides/v0.9.0-runtime-guide.md`](docs/guides/v0.9.0-runtime-guide.md) |
| Read the installed package entry point (for agents and users) | [`agate/AGENTS.md`](agate/AGENTS.md) |
| Integrate Agateon into a project for the first time | [`agate/SETUP.md`](agate/SETUP.md) |
| Understand the legacy P0–P8 Markdown workflow and pruning rules | [`agate/WORKFLOW.md`](agate/WORKFLOW.md) |
| Look up rules & schemas (`phases.yaml` / `dispatch.yaml` / `roles.yaml` / `dispatch-tiers.yaml`) | [`agate/rules/`](agate/rules/) |
| Adapt Agateon to your platform (DSH / Claude Code / Codex / OpenCode / Windows) | [`agate/platform-notes.md`](agate/platform-notes.md) |
| Review design boundaries & trust model | [`agate/LIMITATIONS.md`](agate/LIMITATIONS.md) |
| Check breaking changes before upgrading | [`agate/UPGRADING.md`](agate/UPGRADING.md) |
| Look up the glossary / architecture decision records | [`agate/CONTEXT.md`](agate/CONTEXT.md) · [`agate/adr.md`](agate/adr.md) |
| Run the test suite (maintainers) | [`agate/tests/README.md`](agate/tests/README.md) |

## Design boundaries

Agateon is a **local-first** control plane (SQLite WAL + Git Worktree / workspace isolation), not an OS-level security sandbox or distributed multi-tenant scheduler. It mechanically enforces state transactions, scope boundaries, deterministic command verification, and Worker/Reviewer candidate separation — while verification depth still depends on the `VerifySpec` / tests you declare and the model diversity of your configured candidates. See [`agate/LIMITATIONS.md`](agate/LIMITATIONS.md) for the full trust model and runtime requirements.

## Contributing

Agateon itself is developed with Agateon. Start at [`agate/AGENTS.md`](agate/AGENTS.md) and run the test suite with (add `-n auto` for parallel speedup):

```bash
python3 -m pytest agate/tests/
```

## License

[MIT](LICENSE)
