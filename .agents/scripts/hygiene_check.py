#!/usr/bin/env python3
"""Deterministic repository hygiene & executable-contract gate (PROTOCOL v6.4).

Checks:
1. Full-repo Markdown broken local relative links (excluding archive/ and fenced code blocks).
2. Stale/superseded architecture claims across active Markdown docs.
3. Executable Goal contract coverage (`G*-C*` clauses in `.agents/current/GOAL.md`
   mapped to `@pytest.mark.contract("G*-C*")` in `tests/`), with optional `--phase <P>`
   filtering for mid-Goal Phase Gates (`T198`/`T298`).
4. Orphan / unreferenced Markdown file detection (surfaced for `T998` disposal).
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
CLAUSE_ID_RE = re.compile(r"\b(G\d+-C\d+)\b")
PHASE_TAG_RE = re.compile(r"\[(?:phase:)?(P\d+)\]", re.IGNORECASE)
CONTRACT_MARK_RE = re.compile(r"""@pytest\.mark\.contract\(\s*["'](G\d+-C\d+)["']\s*\)""")

STALE_PATTERNS: tuple[tuple[str, str], ...] = (
    ("agate-rt.py", "Legacy v0.90 runtime entrypoint"),
    ("storage ← isolation", "Superseded pre-DI dependency arrow"),
    ("4 类扩展 Protocol", "Outdated 4-port count (frozen spec has 5 ports)"),
)

STANDARD_ENTRYPOINTS: set[str] = {
    "README.md",
    "README.zh-CN.md",
    "AGENTS.md",
    "CLAUDE.md",
    ".agents/PROTOCOL.md",
    ".agents/PLAYBOOK.md",
}


def _git_tracked_files() -> list[str]:
    proc = subprocess.run(
        ["git", "ls-files"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def _strip_fenced_code(text: str) -> str:
    out: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            out.append(line)
    return "\n".join(out)


def _is_archived(rel_posix: str) -> bool:
    return rel_posix.startswith(("docs/archive/", ".agents/archive/"))


def check_broken_links(md_files: list[str]) -> list[str]:
    errors: list[str] = []
    for rel in md_files:
        if _is_archived(rel):
            continue
        md_path = REPO_ROOT / rel
        if not md_path.is_file():
            continue
        cleaned = _strip_fenced_code(md_path.read_text(encoding="utf-8"))
        for match in LINK_RE.finditer(cleaned):
            raw_target = match.group(1).strip().split()[0]
            if not raw_target or raw_target.startswith(("#", "http://", "https://", "mailto:")):
                continue
            target_no_anchor = raw_target.split("#", 1)[0]
            if not target_no_anchor:
                continue
            resolved = (md_path.parent / target_no_anchor).resolve()
            if not resolved.exists():
                errors.append(f"{rel}: broken link -> {raw_target}")
    return errors


def check_stale_claims(md_files: list[str]) -> list[str]:
    errors: list[str] = []
    for rel in md_files:
        if _is_archived(rel) or rel.startswith(".agents/current/"):
            continue
        md_path = REPO_ROOT / rel
        if not md_path.is_file():
            continue
        text = md_path.read_text(encoding="utf-8")
        for needle, reason in STALE_PATTERNS:
            if needle in text:
                errors.append(f"{rel}: stale pattern {needle!r} ({reason})")
    return errors


def find_orphan_docs(all_files: list[str], md_files: list[str]) -> list[str]:
    corpus_parts: list[str] = []
    for rel in all_files:
        if _is_archived(rel):
            continue
        p = REPO_ROOT / rel
        if p.is_file() and p.suffix in {".md", ".py", ".yaml", ".yml", ".toml", ".sh"}:
            corpus_parts.append(p.read_text(encoding="utf-8", errors="ignore"))
    corpus = "\n".join(corpus_parts)

    orphans: list[str] = []
    for rel in md_files:
        if (
            _is_archived(rel)
            or rel in STANDARD_ENTRYPOINTS
            or rel.startswith(".agents/current/")
        ):
            continue
        name = Path(rel).name
        if rel not in corpus and (name == "README.md" or name not in corpus):
            orphans.append(rel)
    return orphans


def _extract_goal_clauses(goal_text: str, phase: str | None = None) -> list[str]:
    if not phase:
        return sorted(set(CLAUSE_ID_RE.findall(goal_text)))

    target = phase.upper()
    if not target.startswith("P"):
        target = f"P{target}"

    matched: set[str] = set()
    for line in goal_text.splitlines():
        clauses_in_line = CLAUSE_ID_RE.findall(line)
        if not clauses_in_line:
            continue
        tags = {t.upper() for t in PHASE_TAG_RE.findall(line)}
        if target in tags:
            matched.update(clauses_in_line)
    return sorted(matched)


def check_goal_contracts(
    all_files: list[str], *, phase: str | None = None
) -> tuple[list[str], list[str]]:
    goal_path = REPO_ROOT / ".agents/current/GOAL.md"
    if not goal_path.is_file():
        return [], []
    goal_clauses = _extract_goal_clauses(goal_path.read_text(encoding="utf-8"), phase=phase)
    if not goal_clauses:
        return [], []

    mapped: set[str] = set()
    for rel in all_files:
        if rel.startswith("tests/") and rel.endswith(".py"):
            p = REPO_ROOT / rel
            if p.is_file():
                mapped.update(CONTRACT_MARK_RE.findall(p.read_text(encoding="utf-8")))

    unmapped = [cid for cid in goal_clauses if cid not in mapped]
    return goal_clauses, unmapped


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Agateon repository hygiene gate (PROTOCOL v6.4)")
    parser.add_argument(
        "--strict-contracts",
        action="store_true",
        help="Fail if any G*-C* clause in .agents/current/GOAL.md lacks a @pytest.mark.contract test.",
    )
    parser.add_argument(
        "--phase",
        default=None,
        help="Optional phase filter (e.g. P1, P2) for mid-Goal Phase Gate contract checks.",
    )
    args = parser.parse_args(argv)

    all_files = _git_tracked_files()
    md_files = [f for f in all_files if f.endswith(".md")]

    broken_links = check_broken_links(md_files)
    stale_claims = check_stale_claims(md_files)
    orphans = find_orphan_docs(all_files, md_files)
    goal_clauses, unmapped_clauses = check_goal_contracts(all_files, phase=args.phase)

    failed = False
    if broken_links:
        failed = True
        print("[hygiene] FAIL: Broken Markdown links:")
        for item in broken_links:
            print(f"  - {item}")

    if stale_claims:
        failed = True
        print("[hygiene] FAIL: Stale/superseded architecture claims:")
        for item in stale_claims:
            print(f"  - {item}")

    if goal_clauses:
        scope_label = f" (phase {args.phase.upper()})" if args.phase else ""
        print(
            f"[hygiene] Goal contract clauses{scope_label}: "
            f"{len(goal_clauses) - len(unmapped_clauses)}/{len(goal_clauses)} "
            f"mapped to @pytest.mark.contract tests"
        )
        if unmapped_clauses:
            prefix = "FAIL" if args.strict_contracts else "INFO"
            print(f"[hygiene] {prefix}: Unmapped Goal clauses: {', '.join(unmapped_clauses)}")
            if args.strict_contracts:
                failed = True
    elif args.phase and args.strict_contracts:
        failed = True
        print(f"[hygiene] FAIL: No Goal clauses found matching --phase {args.phase!r}.")

    if orphans:
        print("[hygiene] INFO: Unreferenced/orphan Markdown files (review in T998):")
        for item in orphans:
            print(f"  - {item}")

    if failed:
        return 1

    print(f"[hygiene] OK ({len(md_files)} Markdown files checked, 0 broken links, 0 stale claims).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
