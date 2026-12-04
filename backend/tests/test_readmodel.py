"""Chroma is the store; the SQL read model is rebuilt from it at every start.

The test that protects the architecture: write through the app, throw the read
model away, rebuild it from Chroma alone, and get the same learner.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from backend import bank, db, events, project, readmodel, store, story
from backend.tests import story_fixtures


def _content() -> None:
    store.put(
        "words",
        [
            store.Record(
                "word:1",
                "Brot — bread",
                {
                    "sql_id": 1,
                    "lemma": "Brot",
                    "gender": "das",
                    "gloss_en": "bread",
                    "cefr": "A1",
                    "source": "t",
                },
            )
        ],
    )
    store.put(
        "lexicon",
        [
            store.Record(f"form:{w}", w, {"cefr": "A1", "source": "t"})
            for w in ("hallo", "brot", "bitte")
        ],
    )
    store.put(
        "grammar",
        [
            store.Record(
                "grammar:1",
                "Präsens",
                {"sql_id": 1, "name": "Präsens", "cefr": "A1", "rank": 10, "requires": "[]"},
            )
        ],
    )


def _snapshot(conn: sqlite3.Connection) -> dict[str, list[tuple]]:
    queries = {
        "item_state": "SELECT item_id, modality, stability, reps, lapses, due_at"
        " FROM item_state ORDER BY 1, 2",
        "story_day": "SELECT day_number, title, npc_name FROM story_day ORDER BY 1",
        "story_turn": "SELECT day_id, ord, speaker, de, provenance FROM story_turn ORDER BY 1, 2",
        "story_vocab": "SELECT day_id, item_id FROM story_vocab ORDER BY 1, 2",
        "session": "SELECT id, date, ended_at IS NOT NULL FROM session ORDER BY 1",
        "exercise": "SELECT id, exam_module, teil, seen_count FROM exercise ORDER BY 1",
        "event": "SELECT id, kind FROM event ORDER BY 1",
    }
    return {name: [tuple(r) for r in conn.execute(sql)] for name, sql in queries.items()}


def test_a_new_read_model_rebuilds_the_same_learner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _content()
    story_fixtures.write_bible()
    story_fixtures.write_day(1)
    monkeypatch.setenv("JANA_DB", str(tmp_path / "first.db"))
    first = db.connect()

    day = story.open_day(first, 1)
    said = story.Turn("learner", "Hallo, Brot bitte.", "Hi, bread please.")
    story._save_turn(first, 1, len(day.turns) + 1, said)
    events.append(
        first,
        "attempt",
        {
            "item_id": 1,
            "modality": "text",
            "rung": 1,
            "correct": True,
            "grade": 3,
            "task_type": "flashcard",
        },
    )
    task = {"modul": "lesen", "teil": 1, "body": {"text": "Hallo"}, "validated": True}
    exercise_id = bank.save(first, task)
    bank.mark_seen(first, exercise_id)
    project.rebuild(first)
    before = _snapshot(first)
    assert before["story_turn"][0][4] == story.STORY  # the planned opening
    assert (1, 1) in before["story_vocab"]  # "Brot" in his line, linked to its day
    assert before["exercise"] == [(exercise_id, "lesen", 1, 1)]
    assert before["item_state"]

    monkeypatch.setenv("JANA_DB", str(tmp_path / "second.db"))
    second = db.connect()  # a new process's read model, built from Chroma alone
    assert _snapshot(second) == before


def test_appends_go_to_chroma_and_the_read_model_under_one_number(tmp_path: Path) -> None:
    conn = db.connect(tmp_path / "r.db")
    db.init_db(conn)
    seq = events.append(conn, "item_introduced", {"item_id": 7, "modality": "text", "rung": 1})
    assert [e["seq"] for e in store.events()] == [seq]
    assert conn.execute("SELECT id FROM event").fetchone()[0] == seq


def test_the_read_model_refuses_to_rewrite_history(tmp_path: Path) -> None:
    conn = db.connect(tmp_path / "r.db")
    db.init_db(conn)
    events.append(conn, "item_introduced", {"item_id": 7, "modality": "text", "rung": 1})
    with pytest.raises(sqlite3.DatabaseError, match="append-only"):
        conn.execute("UPDATE event SET kind = 'x'")
    with pytest.raises(store.AppendOnlyError):
        store.put("events", [store.Record("event:000000001", "x")])


def test_publish_sends_changed_content_back_without_reembedding_the_rest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _content()
    conn = db.connect(tmp_path / "ingest.db")
    db.init_db(conn)
    readmodel.hydrate(conn)
    conn.execute("UPDATE item SET cefr_level = 'A2' WHERE id = 1")
    conn.execute(
        "INSERT INTO item (id, lemma, sense_gloss_en, source) VALUES (2, 'Milch', 'milk', 't')"
    )
    embedded: list[str] = []
    original = store.embed

    def counting(texts: list[str]):  # noqa: ANN202 - mirrors store.embed
        embedded.extend(texts)
        return original(texts)

    monkeypatch.setattr(store, "embed", counting)
    readmodel.publish(conn, ("words",))
    assert embedded == ["Milch — milk"]  # only the new word
    assert store.get("words", ids=["word:1"])[0]["metadata"]["cefr"] == "A2"


def test_a_reused_ordinal_does_not_rewrite_the_scene(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The real log's events 26-28: a stray line at an ordinal the opening holds.
    _content()
    story_fixtures.write_bible()
    story_fixtures.write_day(1)
    monkeypatch.setenv("JANA_DB", str(tmp_path / "live.db"))
    live = db.connect()
    opening = [t.de for t in story.open_day(live, 1).turns]
    story._save_turn(live, 1, 1, story.Turn("npc", "Guten Morgen.", validated=True))

    monkeypatch.setenv("JANA_DB", str(tmp_path / "replayed.db"))
    replayed = db.connect()
    for conn in (live, replayed):
        rows = conn.execute("SELECT id FROM story_day WHERE day_number = 1").fetchone()
        assert [
            t.de
            for t in story._load(
                conn, conn.execute("SELECT * FROM story_day WHERE id = ?", (rows[0],)).fetchone()
            ).turns
        ] == opening
    # The next real line goes after the opening, not into it.
    assert story._next_ord(replayed, 1) == len(opening) + 1


def test_a_written_day_keeps_every_word_its_plan_gave_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Eight new words and four brought back: twelve, more than the old cut of eight.
    monkeypatch.setenv("JANA_DB", str(tmp_path / "r.db"))
    conn = db.connect()
    conn.executemany(
        "INSERT INTO item (id, lemma, pos, sense_gloss_en, source) VALUES (?, ?, 'noun', ?, 't')",
        [(i, f"Wort{i}", f"word {i}") for i in range(1, 13)],
    )
    conn.commit()
    story_fixtures.write_bible()
    planned = [{"item_id": i, "lemma": f"Wort{i}", "gloss": f"word {i}"} for i in range(1, 13)]
    story_fixtures.write_day(1, _targets=planned)
    assert {r["item_id"] for r in story._targets(conn, day_number=1)} == set(range(1, 13))
