"""Smoke tests for the clean-slate Agateon v1.0.0 workspace."""

from __future__ import annotations

import json

from agateon import __version__
from agateon.cli.main import main


def test_version_cli_json(capsys) -> None:
    rc = main(["--version", "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload == {"name": "agateon", "version": __version__}
