"""Agateon v1.0.0 CLI entrypoint."""

from __future__ import annotations

import argparse
import json
import sys

from agateon import __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agateon",
        description="Agateon v1.0.0 — Goal-Driven, Verifiable Control Plane Above AI Harnesses",
    )
    parser.add_argument("--version", action="store_true", help="Print Agateon version and exit.")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.version:
        if args.as_json:
            print(json.dumps({"name": "agateon", "version": __version__}))
        else:
            print(f"agateon {__version__}")
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
