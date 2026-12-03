"""Every test runs against a stub model and no embedder. Tests never call a real model."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from agent.stub import StubModel
from backend import agent_service, memory


@pytest.fixture(autouse=True)
def stub_model(monkeypatch: pytest.MonkeyPatch) -> Iterator[StubModel]:
    monkeypatch.setattr(memory, "embed", lambda texts: None)
    stub = StubModel()
    agent_service.use(stub)
    yield stub
    agent_service.use(None)
