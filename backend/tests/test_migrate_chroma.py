"""Moving SQLite into Chroma: every row arrives, old progress becomes read-only memory."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from backend import db, migrate_chroma, store


def _old_event(conn, kind: str, payload: dict) -> None:
    """A row of the old SQLite log, written as the old app wrote it."""
    conn.execute(
        "INSERT INTO event (ts, kind, payload_json) VALUES ('2026-09-01T10:00:00+00:00', ?, ?)",
        (kind, json.dumps(payload)),
    )


@pytest.fixture
def old_database(tmp_path: Path) -> Path:
    path = tmp_path / "old.db"
    conn = db.connect(path)
    db.init_db(conn)
    conn.execute(
        """INSERT INTO item (id, lemma, gender, sense_gloss_en, cefr_level, source)
           VALUES (1, 'Pass', 'der', 'passport', 'A1', 'test')"""
    )
    conn.execute("INSERT INTO syllabus_token (token, cefr_level, source) VALUES ('pass','A1','t')")
    conn.execute(
        """INSERT INTO clip (id, source, start_s, end_s, text, path, created_at)
           VALUES (1, 'pruefungstraining_1', 0, 2.5, 'Hier ist mein Pass.', 'c.mp3', 'now')"""
    )
    conn.execute(
        """INSERT INTO grammar_point (id, name, cefr_level, description_en, prerequisite_ids)
           VALUES (1, 'Nominativ', 'A1', 'The subject case.', '{"rank": 1, "requires": null}')"""
    )
    vector = (np.ones(8) / np.sqrt(8)).astype(np.float32)
    conn.execute(
        """INSERT INTO embedding (kind, ref_id, text, model, dim, vector, created_at)
           VALUES ('item', 1, 'Pass — passport', 'nomic-embed-text', 8, ?, 'now')""",
        (vector.tobytes(),),
    )
    _old_event(conn, "item_introduced", {"item_id": 1, "modality": "text", "rung": 1})
    _old_event(
        conn,
        "attempt",
        {
            "item_id": 1,
            "correct": False,
            "response": "Pas",
            "task_type": "flashcard",
            "grade": 1,
            "modality": "text",
            "rung": 1,
            "session_id": 1,
        },
    )
    conn.commit()
    conn.close()
    return path


def test_every_row_arrives_and_the_counts_are_verified(old_database: Path) -> None:
    counts = migrate_chroma.run(old_database)
    assert counts == {
        "words": 1,
        "lexicon": 1,
        "clips": 1,
        "grammar": 1,
        "exercises": 0,
        "events": 0,
        "memory": 2,
        "story": 0,
        "story_runs": 0,
        "model_calls": 0,
    }


def test_an_existing_vector_is_reused_with_the_text_it_encodes(old_database: Path) -> None:
    migrate_chroma.run(old_database)
    got = store.collection("words").get(ids=["word:1"], include=["documents", "embeddings"])
    assert got["documents"] == ["Pass — passport"]
    embeddings = got["embeddings"]
    assert embeddings is not None
    assert embeddings[0][0] == pytest.approx(1 / np.sqrt(8))


def test_old_progress_is_readable_memory_and_the_new_log_is_empty(old_database: Path) -> None:
    migrate_chroma.run(old_database)
    memory = store.collection("memory").get(include=["documents", "metadatas"])
    documents, metadatas = memory["documents"] or [], memory["metadatas"] or []
    assert any("flashcard on der Pass (passport): wrong" in d for d in documents)
    assert all(m["era"] == migrate_chroma.ERA for m in metadatas)
    payloads = [json.loads(str(m["payload"])) for m in metadatas]
    assert {"item_id": 1, "modality": "text", "rung": 1} in payloads
    assert store.events() == []


def test_running_it_twice_changes_nothing(old_database: Path) -> None:
    first = migrate_chroma.run(old_database)
    assert migrate_chroma.run(old_database) == first
