"""The modules that schedule and grade reach no model, no network and no front end.

They are why two front ends can share one engine, and why a grade can be trusted: the
learner cannot check a model's work, so none is done here.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
PURE = ("core", "fsrs", "scheduler", "grader", "lexicon")
FORBIDDEN = {
    "backend.web",
    "backend.session",
    "backend.agent_service",
    "backend.memory",
    "agent",
    "openai",
    "anthropic",
    "httpx",
    "fastapi",
}


def imported(module: str) -> set[str]:
    """Every module a file imports, by full name, including `from backend import x`."""
    names: set[str] = set()
    for node in ast.walk(ast.parse((BACKEND / f"{module}.py").read_text())):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
    return names


@pytest.mark.parametrize("module", PURE)
def test_a_pure_module_imports_no_model_network_or_front_end(module: str) -> None:
    reached = {
        name
        for name in imported(module)
        for forbidden in FORBIDDEN
        if name == forbidden or name.startswith(f"{forbidden}.")
    }
    assert not reached, f"{module} imports {reached}"
