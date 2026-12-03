"""The tutor's turn: the model's reply when it validates, a template when it does not,
and producing a target word counts as studying it."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator

import pytest

from agent.stub import StubModel
from backend import tutor
from backend.db import connect, init_db


@pytest.fixture
def conn() -> Iterator[sqlite3.Connection]:
    conn = connect(":memory:")
    init_db(conn)
    conn.execute(
        """INSERT INTO item (lemma, pos, gender, plural, sense_gloss_en, cefr_level, source)
           VALUES ('Hund', 'noun', 'der', 'Hunde', 'dog', 'A1', 'test')"""
    )
    conn.commit()
    yield conn
    conn.close()


def turn(de: str) -> dict:
    return {
        "de": de,
        "en": "The dog.",
        "literal_en": "The | dog",
        "correction": "",
        "grammar_tip": "Hund is masculine.",
        "encouragement": "Good.",
        "quick_replies": ["Der Hund.", "Ein Hund.", "Hund.", "Hunde."],
    }


def test_a_valid_reply_reaches_the_learner(conn, stub_model: StubModel) -> None:
    stub_model.replies.append(turn("Der Hund."))
    result = tutor.reply(conn, [], "")
    assert result.de == "Der Hund."
    assert result.validated
    assert result.provenance == "stub"
    assert len(result.quick_replies) == 3


def test_german_outside_the_syllabus_falls_back_to_a_template(conn, stub_model) -> None:
    stub_model.replies.extend([turn("Der Hund philosophiert unaufhörlich.")] * 3)
    result = tutor.reply(conn, [], "")
    assert result.provenance == "template"
    assert "philosophiert" in result.rejected
    assert "Hund" in result.encouragement


def test_producing_a_target_word_is_logged_as_a_rung_3_attempt(conn, stub_model) -> None:
    stub_model.replies.append(turn("Der Hund."))
    result = tutor.reply(conn, [], "Ich habe einen Hund.", session_id=1)
    assert result.targets_used == ["Hund"]
    (row,) = conn.execute("SELECT payload_json FROM event WHERE kind = 'attempt'").fetchall()
    assert json.loads(row["payload_json"])["rung"] == 3


def test_an_inflected_target_still_counts() -> None:
    rows = [{"lemma": "Hund"}]
    assert tutor.detect_targets("Die Hunde bellen.", rows, frozenset()) == ["Hund"]  # type: ignore[arg-type]


def test_with_nothing_due_the_template_is_a_greeting() -> None:
    assert tutor._fallback([]).de.startswith("Hallo")
