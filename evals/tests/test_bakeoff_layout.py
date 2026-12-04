"""Bake-off output stays with the other runs, not beside the package."""

from __future__ import annotations

from evals import bakeoff


def test_bakeoff_appends_under_runs() -> None:
    assert bakeoff.RESULTS.parent.name == "runs"
    assert bakeoff.RESULTS.name == "bakeoff.jsonl"
