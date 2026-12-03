"""Every test runs on a temporary database, a stub model and no embedder.

Tests never touch `data/jana.db` and never call a real model.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from agent.stub import StubModel
from backend import agent_service, memory


@pytest.fixture(autouse=True)
def temporary_database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JANA_DB", str(tmp_path / "jana.db"))


@pytest.fixture(autouse=True)
def stub_model(monkeypatch: pytest.MonkeyPatch) -> Iterator[StubModel]:
    monkeypatch.setattr(memory, "embed", lambda texts: None)
    stub = StubModel()
    agent_service.use(stub)
    yield stub
    agent_service.use(None)
