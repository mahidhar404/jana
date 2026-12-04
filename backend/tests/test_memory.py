"""Semantic memory over Chroma on a fake embedder: ranking by meaning across kinds,
and an unreachable embedder that is reported rather than mistaken for "no hits"."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend import audio, events, memory, store
from backend.db import connect, init_db
from backend.web import app

# Each text embeds to a fixed axis, so the nearest neighbour is known in advance.
AXES = {"dog": 0, "hund": 0, "flat": 1, "wohnung": 1, "train": 2, "zug": 2}


def axis_embed(texts: list[str]) -> list[np.ndarray]:
    vectors = []
    for text in texts:
        vector = np.full(4, 0.01, dtype=np.float32)
        for word, axis in AXES.items():
            if word in text.lower():
                vector[axis] = 1.0
        vectors.append(vector / np.linalg.norm(vector))
    return vectors


@pytest.fixture
def conn(monkeypatch: pytest.MonkeyPatch) -> Iterator[sqlite3.Connection]:
    monkeypatch.setattr(store, "embed", axis_embed)
    conn = connect(":memory:")
    init_db(conn)
    words = (("Hund", "dog"), ("Wohnung", "flat"), ("Zug", "train"))
    for item_id, (lemma, gloss) in enumerate(words, start=1):
        conn.execute(
            "INSERT INTO item (id, lemma, sense_gloss_en, source) VALUES (?, ?, ?, 'test')",
            (item_id, lemma, gloss),
        )
    store.put(
        "words",
        [
            store.Record(f"word:{i}", f"{lemma} — {gloss}", {"sql_id": i, "lemma": lemma})
            for i, (lemma, gloss) in enumerate(words, start=1)
        ],
    )
    conn.commit()
    yield conn
    conn.close()


def test_search_ranks_by_meaning(conn) -> None:
    hits = memory.search(conn, "renting a flat", kinds=("item",), limit=1)
    assert hits[0].text.startswith("Wohnung")
    assert hits[0].ref_id == 2
    assert hits[0].score == pytest.approx(1.0, abs=0.01)


def test_related_vocabulary_returns_the_items(conn) -> None:
    (top, *_) = memory.related_vocabulary(conn, "my dog", limit=3)
    assert top["lemma"] == "Hund"


def test_an_empty_collection_finds_nothing(conn) -> None:
    assert memory.search(conn, "dog", kinds=("clip",)) == []


def test_the_learners_own_lines_are_recalled_by_meaning(conn) -> None:
    turn = {
        "day": 1,
        "ord": 1,
        "speaker": "learner",
        "de": "Ich suche eine Wohnung.",
        "en": "I am looking for a flat.",
    }
    events.append(conn, "story_turn", turn)
    events.append(
        conn,
        "story_turn",
        {**turn, "ord": 2, "de": "Der Zug ist spät.", "en": "The train is late."},
    )
    (hit,) = memory.search(conn, "where he lives, his flat", kinds=("story_turn",), limit=1)
    assert "Wohnung" in hit.text
    assert hit.ref_id == 1  # the event's number in the log


def test_an_unreachable_embedder_is_reported_not_mistaken_for_no_hits(conn, monkeypatch) -> None:
    monkeypatch.setattr(store, "embed", lambda texts: None)
    with pytest.raises(memory.EmbedderUnavailable):
        memory.search(conn, "dog", kinds=("item",))
    assert memory.stats(conn)["available"] is False


def test_recall_says_when_it_cannot_search(monkeypatch) -> None:
    monkeypatch.setattr(store, "embed", lambda texts: None)
    store.put(
        "words",
        [store.Record("word:1", "Hund — dog", {"sql_id": 1, "lemma": "Hund"}, [1.0, 0.0])],
    )
    response = TestClient(app).get("/api/recall", params={"q": "dog"})
    assert response.status_code == 503
    assert "not reachable" in response.json()["detail"]


def test_without_an_embedder_a_sentence_falls_back_to_synthesis(conn, monkeypatch) -> None:
    store.put("clips", [store.Record("clip:1", "Mein Hund schläft.", {"sql_id": 1})])
    monkeypatch.setattr(store, "embed", lambda texts: None)
    assert audio.find_clip(conn, "Der Hund schläft.") is None


def test_a_saved_clip_is_in_chroma_and_found_by_its_sentence(conn) -> None:
    clip = audio.Clip("course", 0.0, 2.0, "Mein Hund schläft.")
    clip_id = audio.save(conn, clip, "c.mp3")
    assert store.get("clips", ids=[f"clip:{clip_id}"])[0]["metadata"]["path"] == "c.mp3"
    (hit,) = memory.search(conn, "Mein Hund schläft.", kinds=("clip",))
    assert hit.ref_id == clip_id
