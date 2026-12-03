"""Every test runs against a stub model. Tests never call a real one."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from agent.stub import StubModel
from backend import agent_service


@pytest.fixture(autouse=True)
def stub_model() -> Iterator[StubModel]:
    stub = StubModel()
    agent_service.use(stub)
    yield stub
    agent_service.use(None)
