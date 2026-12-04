"""Every test runs on a temporary database, a temporary Chroma store, a stub model
and a fake embedder.

Tests never touch `data/jana.db` or `data/chroma/` and never call a real model.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pytest

from agent import trace
from agent.stub import StubModel
from backend import agent_service, memory, store


def fake_embed(texts: list[str]) -> list[np.ndarray]:
    """Deterministic 8-dimensional unit vectors: equal texts get equal vectors."""
    out = []
    for text in texts:
        digest = hashlib.sha256(text.encode()).digest()[:8]
        vector = np.frombuffer(digest, dtype=np.uint8).astype(np.float32) + 1.0
        out.append(vector / np.linalg.norm(vector))
    return out


@pytest.fixture(autouse=True)
def temporary_store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(store, "CHROMA_PATH", tmp_path / "chroma")
    monkeypatch.setattr(store, "embed", fake_embed)
    store.client.cache_clear()
    yield
    store.client.cache_clear()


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
    trace.set_recorder(None)
