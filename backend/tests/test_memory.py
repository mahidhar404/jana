"""Semantic memory on a fake embedder: exact cosine ranking, idempotent indexing,
and an unreachable embedder that is reported rather than mistaken for "no hits"."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend import audio, memory
from backend.db import connect, init_db
from backend.web import app

# Each text embeds to a fixed axis, so the nearest neighbour is known in advance.
AXES = {"dog": 0, "flat": 1, "train": 2}


def fake_embed(texts: list[str]) -> list[np.ndarray]:
    vectors = []
    for text in texts:
        vector = np.zeros(3, dtype=np.float32)
        for word, axis in AXES.items():
            if word in text.lower():
                vector[axis] = 1.0
        vectors.append(vector)
    return vectors


@pytest.fixture
def conn(monkeypatch: pytest.MonkeyPatch) -> Iterator[sqlite3.Connection]:
    monkeypatch.setattr(memory, "embed", fake_embed)
    conn = connect(":memory:")
    init_db(conn)
    for lemma, gloss in (("Hund", "dog"), ("Wohnung", "flat"), ("Zug", "train")):
        conn.execute(
            "INSERT INTO item (lemma, sense_gloss_en, source) VALUES (?, ?, 'test')",
            (lemma, gloss),
        )
    conn.commit()
    yield conn
    conn.close()


def test_indexing_twice_embeds_each_row_once(conn) -> None:
    assert memory.index(conn, kinds=("item",))["item"] == 3
    assert memory.index(conn, kinds=("item",))["item"] == 0
    assert memory.stats(conn)["by_kind"] == {"item": 3}


def test_search_ranks_by_meaning(conn) -> None:
    memory.index(conn, kinds=("item",))
    hits = memory.search(conn, "renting a flat", kinds=("item",), limit=1)
    assert hits[0].text.startswith("Wohnung")
    assert hits[0].score == 1.0


def test_related_vocabulary_returns_the_items(conn) -> None:
    memory.index(conn, kinds=("item",))
    (top, *_) = memory.related_vocabulary(conn, "my dog", limit=3)
    assert top["lemma"] == "Hund"


def test_an_empty_index_finds_nothing(conn) -> None:
    assert memory.search(conn, "dog") == []


def test_an_unreachable_embedder_is_reported_not_mistaken_for_no_hits(conn, monkeypatch) -> None:
    monkeypatch.setattr(memory, "embed", lambda texts: None)
    with pytest.raises(memory.EmbedderUnavailable):
        memory.index(conn, kinds=("item",))
    with pytest.raises(memory.EmbedderUnavailable):
        memory.search(conn, "dog")
    assert memory.stats(conn)["by_kind"] == {}
    assert memory.stats(conn)["available"] is False


def test_recall_says_when_it_cannot_search(monkeypatch) -> None:
    monkeypatch.setattr(memory, "embed", lambda texts: None)
    response = TestClient(app).get("/api/recall", params={"q": "dog"})
    assert response.status_code == 503
    assert "not reachable" in response.json()["detail"]


def test_without_an_embedder_a_sentence_falls_back_to_synthesis(conn, monkeypatch) -> None:
    monkeypatch.setattr(memory, "embed", lambda texts: None)
    assert audio.find_clip(conn, "Der Hund schläft.") is None


def test_a_clip_cut_while_the_embedder_was_down_is_indexed_later(conn) -> None:
    conn.execute(
        """INSERT INTO clip (source, start_s, end_s, text, path, created_at)
           VALUES ('course', 0, 2, 'Mein Hund schläft.', 'c.mp3', '')"""
    )
    conn.commit()
    assert memory.index(conn)["clip"] == 1
    (hit,) = memory.search(conn, "Mein Hund schläft.", kinds=("clip",))
    assert hit.text == "Mein Hund schläft."
