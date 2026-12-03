"""Every German string a model writes for the learner passes the syllabus check.

The lexicon here is the function words alone, and the check lets one new word through
as i+1, so the made-up words below are always two: more than it will tolerate.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator

import pytest

from agent.stub import StubModel
from backend import agent_service, events, grammar, modules, story
from backend.db import connect, init_db
from backend.ingest.grammar import load as load_curriculum

OFF_SYLLABUS = "Ich blorpe quargelig."
ON_SYLLABUS = "Ich bin hier."


@pytest.fixture
def conn() -> Iterator[sqlite3.Connection]:
    db = connect()
    init_db(db)
    yield db
    db.close()


def tutor_reply(quick_replies: list[str]) -> dict:
    return {
        "de": ON_SYLLABUS,
        "en": "I am here.",
        "literal_en": "I am here.",
        "correction": "",
        "grammar_tip": "",
        "encouragement": "",
        "quick_replies": quick_replies,
    }


def test_the_replies_the_tutor_offers_are_checked(conn, stub_model: StubModel) -> None:
    stub_model.replies.extend([tutor_reply([OFF_SYLLABUS])] * 3)
    refused = agent_service.tutor_turn(conn, "", [{"role": "user", "content": "Hallo"}])
    assert refused.output is None

    stub_model.replies.append(tutor_reply(["Ja, gern."]))
    accepted = agent_service.tutor_turn(conn, "", [{"role": "user", "content": "Hallo"}])
    assert accepted.output is not None


def test_a_model_answer_for_sprechen_is_checked(conn, stub_model: StubModel) -> None:
    grade = {"score": 6, "good": "Clear.", "fix": "Verb second.", "model_answer": OFF_SYLLABUS}
    stub_model.replies.extend([grade] * 3)
    result = modules.grade_sprechen(conn, "ich bin hier", "Wo sind Sie?")
    assert "grading unavailable" in result["error"]


def test_a_better_version_for_schreiben_is_checked(conn, stub_model: StubModel) -> None:
    grade = {
        "erfuellung": 3,
        "kohaerenz": 3,
        "wortschatz": 3,
        "strukturen": 3,
        "corrections": [{"was": "ich bin", "should_be": OFF_SYLLABUS, "why": "Made up."}],
        "feedback": "Good.",
        "better_version": ON_SYLLABUS,
    }
    stub_model.replies.extend([grade] * 3)
    result = modules.grade_schreiben(conn, "ich bin hier", 1)
    assert "grading unavailable" in result["error"]


def test_a_grammar_drill_answer_is_checked(conn, stub_model: StubModel) -> None:
    load_curriculum(conn, None)
    point_id = next(p["id"] for p in grammar.progress(conn) if p["name"] == "Artikel und Genus")
    drills = {
        "cloze": {"sentence": "Ich bin ___.", "answer": "hier", "why": "A place."},
        "transform": {
            "sentence": "Ich bin hier.",
            "instruction_de": "Fragen Sie.",
            "instruction_en": "Ask.",
            "answer": OFF_SYLLABUS,
            "why": "Made up.",
        },
    }
    stub_model.replies.extend([drills] * 3)
    assert grammar.build(conn, point_id) is None


def test_a_correction_is_validated_only_when_it_passes_the_check(
    conn, stub_model: StubModel
) -> None:
    def correction(sentence: str) -> dict:
        return {"has_error": False, "errors": [], "corrected_sentence": sentence}

    stub_model.replies.append(correction(OFF_SYLLABUS))
    assert not story._check_learner(conn, OFF_SYLLABUS).validated
    stub_model.replies.append(correction(ON_SYLLABUS))
    assert story._check_learner(conn, ON_SYLLABUS).validated


@pytest.mark.parametrize(
    ("input_lang", "correction", "correct", "grade"),
    [
        ("de", "", True, events.GOOD),
        ("de", "bin → ist (VERB_CONJ)", False, events.AGAIN),
        ("en", "A tip, not an error.", True, events.GOOD),
    ],
)
def test_a_story_attempt_logs_a_grade_that_agrees_with_it(
    conn, input_lang: str, correction: str, correct: bool, grade: int
) -> None:
    targets = conn.execute("SELECT 7 AS item_id, 'hier' AS lemma, 'text' AS modality").fetchall()
    turn = story.Turn(
        "learner", ON_SYLLABUS, correction=correction, input_lang=input_lang, validated=True
    )
    story._log_production(conn, None, targets, turn)
    payload = json.loads(conn.execute("SELECT payload_json FROM event").fetchone()[0])
    assert (payload["correct"], payload["grade"]) == (correct, grade)


def test_an_unchecked_correction_reaches_the_browser_marked_as_such(
    conn, stub_model: StubModel
) -> None:
    # The opening line falls back to a fixed template: no reply is queued for it.
    story.open_day(conn)
    stub_model.replies.append(
        {"has_error": True, "errors": [], "corrected_sentence": "Ich blorpe quargelig hier."}
    )
    spoken = story.speak(conn, "Ich blorpe quargelig.")
    assert spoken["turn"]["validated"] is False
    stored = story.open_day(conn).turns[-1]
    assert (stored.de, stored.validated) == ("Ich blorpe quargelig hier.", False)
