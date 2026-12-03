"""Typed questions: their answers stay on the server until the learner has answered."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from backend import bank, grammar
from backend.db import connect, init_db
from backend.ingest.grammar import load as load_curriculum
from backend.web import app

DRILLS = {
    "cloze": {
        "sentence": "Ich fahre ___ dem Zug.",
        "answer": "mit",
        "why": "mit always takes the dative.",
    },
    "transform": {
        "sentence": "Er kauft ein Auto.",
        "instruction_de": "Schreiben Sie im Perfekt.",
        "instruction_en": "Rewrite in the perfect tense.",
        "answer": "Er hat ein Auto gekauft.",
        "why": "kaufen is a weak verb with haben.",
    },
    "choose": {
        "options": ["Ich helfe dir.", "Ich helfe dich.", "Ich helfe du."],
        "answer": "Ich helfe dir.",
        "why": "helfen takes the dative.",
    },
    "order": {
        "words": ["morgen", "fahre", "ich", "nach", "Berlin"],
        "answer": "Ich fahre morgen nach Berlin.",
        "why": "The conjugated verb is the second element.",
    },
}


@pytest.fixture
def drill() -> tuple[int, int]:
    """The id of a grammar point and of a banked drill for it."""
    conn = connect()
    init_db(conn)
    load_curriculum(conn, None)
    point_id = next(p["id"] for p in grammar.progress(conn) if p["name"] == "Artikel und Genus")
    task = {"modul": "grammatik", "teil": None, "provenance": "test", "body": DRILLS}
    exercise_id = bank.save(conn, task, grammar_point_id=point_id)
    conn.close()
    return point_id, exercise_id


def test_no_drill_reaches_the_browser_with_its_answer(drill: tuple[int, int]) -> None:
    point_id, _ = drill
    served = TestClient(app).get(f"/api/grammar/point/{point_id}").json()
    assert set(served["body"]) == set(DRILLS)
    for shape, body in served["body"].items():
        assert not set(grammar.HELD_BACK) & set(body), f"{shape} leaked {body}"


def test_marking_reads_the_answer_from_the_bank(drill: tuple[int, int]) -> None:
    point_id, exercise_id = drill
    client = TestClient(app)
    marked = client.post(
        "/api/grammar/answer",
        # An answer sent by the client is ignored: the request has no field for it.
        json={"exercise_id": exercise_id, "shape": "cloze", "response": "mit", "answer": "x"},
    ).json()
    assert (marked["correct"], marked["expected"]) == (True, "mit")
    assert marked["why"] == DRILLS["cloze"]["why"]

    conn = connect()
    payload = json.loads(
        conn.execute("SELECT payload_json FROM event ORDER BY id DESC LIMIT 1").fetchone()[0]
    )
    conn.close()
    assert (payload["grammar_point_id"], payload["response"]) == (point_id, "mit")


def test_a_wrong_order_is_named_and_the_answer_shown(drill: tuple[int, int]) -> None:
    _, exercise_id = drill
    marked = (
        TestClient(app)
        .post(
            "/api/grammar/answer",
            json={
                "exercise_id": exercise_id,
                "shape": "order",
                "response": "Ich morgen fahre nach Berlin",
            },
        )
        .json()
    )
    assert not marked["correct"]
    assert marked["expected"] == DRILLS["order"]["answer"]
    assert marked["note"] == "Right words, wrong order."


def test_an_unknown_drill_or_shape_is_refused(drill: tuple[int, int]) -> None:
    _, exercise_id = drill
    client = TestClient(app)
    missing = {"exercise_id": exercise_id + 99, "shape": "cloze", "response": "mit"}
    assert client.post("/api/grammar/answer", json=missing).status_code == 404
    bad_shape = {"exercise_id": exercise_id, "shape": "guess", "response": "mit"}
    assert client.post("/api/grammar/answer", json=bad_shape).status_code == 422


@pytest.fixture
def clip() -> int:
    conn = connect()
    init_db(conn)
    cursor = conn.execute(
        """INSERT INTO clip (source, start_s, end_s, text, path, created_at)
           VALUES ('pruefungstraining/b1', 0, 3, 'Der Zug fährt um acht Uhr ab.', 'c1.mp3', '')"""
    )
    conn.commit()
    conn.close()
    assert cursor.lastrowid is not None
    return cursor.lastrowid


def test_a_dictation_is_served_without_its_transcript(clip: int) -> None:
    served = TestClient(app).get("/api/hoeren/real").json()
    assert served["body"]["clip_id"] == clip
    assert "Zug" not in json.dumps(served)


def test_a_dictation_is_marked_against_the_transcript_on_the_server(clip: int) -> None:
    client = TestClient(app)
    response = {"clip_id": clip, "response": "Der Zug fährt um acht ab"}
    marked = client.post("/api/hoeren/real/answer", json=response).json()
    assert marked["missed"] == ["uhr"]
    assert marked["expected"] == "Der Zug fährt um acht Uhr ab."
    missing = {"clip_id": clip + 1, "response": "x"}
    assert client.post("/api/hoeren/real/answer", json=missing).status_code == 404
