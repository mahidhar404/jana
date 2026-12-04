"""The parts stay apart: the agent knows nothing of the backend or the evals, and the
backend reaches the agent through one module."""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def imports(package: str) -> dict[Path, set[str]]:
    found: dict[Path, set[str]] = {}
    for path in (ROOT / package).rglob("*.py"):
        if "tests" in path.parts:
            continue
        names: set[str] = set()
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.ImportFrom) and node.module:
                names.add(node.module.split(".")[0])
            elif isinstance(node, ast.Import):
                names.update(alias.name.split(".")[0] for alias in node.names)
        found[path] = names
    return found


def test_the_agent_never_imports_the_backend_or_the_evals() -> None:
    for path, names in imports("agent").items():
        assert not names & {"backend", "evals"}, path


def test_only_the_agent_service_imports_the_agent() -> None:
    importers = {p.name for p, names in imports("backend").items() if "agent" in names}
    assert importers == {"agent_service.py"}


def test_the_app_never_imports_the_evals() -> None:
    for package in ("backend", "agent", "context"):
        for path, names in imports(package).items():
            assert "evals" not in names, path


def test_only_models_and_embeddings_reach_a_provider_sdk() -> None:
    sdk_users = {p.name for p, names in imports("agent").items() if names & {"openai"}}
    assert sdk_users == {"models.py", "embeddings.py"}


def test_context_imports_nothing_from_the_other_packages() -> None:
    for path, names in imports("context").items():
        assert not names & {"backend", "agent", "evals", "train"}, path


def test_the_backend_and_the_agent_do_not_import_train() -> None:
    for package in ("backend", "agent"):
        for path, names in imports(package).items():
            assert "train" not in names, path


def test_only_the_bakeoff_imports_the_backend_from_evals() -> None:
    importers = {p.name for p, names in imports("evals").items() if "backend" in names}
    assert importers == {"bakeoff.py"}
