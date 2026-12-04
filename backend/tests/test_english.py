"""English under the German, without giving an answer away.

The invariants: English is never checked as German; a drill's English never
lays out its answer; an exam part gets its own instruction and never another
part's.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator

import pytest

from agent import structured
from backend import english, grammar
from backend.db import connect, init_db

WORDS = [
    ("ich", "I"),
    ("fahren", "to drive"),
    ("morgen", "tomorrow"),
    ("nach", "to / after"),
    ("helfen", "to help"),
    ("Zug", "train"),
]


@pytest.fixture
def conn() -> Iterator[sqlite3.Connection]:
    db = connect()
    init_db(db)
    db.executemany(
        "INSERT INTO item (lemma, pos, sense_gloss_en, source) VALUES (?, 'x', ?, 'test')",
        WORDS,
    )
    db.commit()
    yield db
    db.close()


def _task(shape: str, drill: dict) -> dict:
    return {"point": {"id": 1}, "body": {shape: drill}}


def _strings(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for v in value.values() for s in _strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in _strings(v)]
    return []


def test_an_order_drill_gets_no_gloss_of_its_answer(conn: sqlite3.Connection) -> None:
    drill = {
        "words": ["morgen", "fahre", "ich", "nach", "Berlin"],
        "answer": "Morgen fahre ich nach Berlin.",
        "why": "verb second",
    }
    shown = grammar.public(conn, _task("order", drill))["body"]["order"]
    # A word-for-word gloss is the answer in English word order.
    assert "en" not in shown
    assert "answer" not in shown
    assert not any("tomorrow" in s.casefold() for s in _strings(shown))


def test_an_order_drill_keeps_the_translation_the_model_wrote(conn: sqlite3.Connection) -> None:
    drill = {
        "words": ["morgen", "fahre", "ich", "nach", "Berlin"],
        "answer": "Morgen fahre ich nach Berlin.",
        "en": "I am going to Berlin tomorrow.",
        "why": "verb second",
    }
    shown = grammar.public(conn, _task("order", drill))["body"]["order"]
    assert shown["en"] == "I am going to Berlin tomorrow."


def test_a_choose_drill_has_no_english_per_option(conn: sqlite3.Connection) -> None:
    drill = {
        "options": ["Ich helfe dir.", "Ich helfe dich.", "Ich helfe du."],
        "options_en": ["I help you.", "I help you. (wrong case)", "I help you. (wrong)"],
        "en": "I am helping you.",
        "answer": "Ich helfe dir.",
        "why": "helfen takes the dative.",
    }
    shown = grammar.public(conn, _task("choose", drill))["body"]["choose"]
    assert "options_en" not in shown
    assert shown["en"] == "I am helping you."
    assert not any("wrong" in s for s in _strings(shown))


def test_a_cloze_gets_english_and_keeps_its_answer_back(conn: sqlite3.Connection) -> None:
    drill = {"sentence": "Ich fahre ___ dem Zug.", "answer": "mit", "why": "dative"}
    shown = grammar.public(conn, _task("cloze", drill))["body"]["cloze"]
    assert shown["en"]
    assert "answer" not in shown


def test_english_fields_are_never_checked_as_german() -> None:
    reply = {
        "q": "Wo wohnt er?",
        "en": "Where does he live?",
        "options": ["in Berlin"],
        "options_en": ["in Berlin, of course"],
        "points_en": ["When?"],
    }
    german = structured.german_strings(reply)
    assert "Wo wohnt er?" in german
    assert not any(s in german for s in ("Where does he live?", "in Berlin, of course", "When?"))
    assert structured.is_structural_key("keywords_en")


def test_an_exam_part_gets_its_own_instruction(conn: sqlite3.Connection) -> None:
    task = english.attach(conn, {"modul": "lesen", "teil": 1})
    assert task["instruction_de"].startswith("Lesen Sie den Text.")
    assert task["instruction_en"] == "Read the text. Are the statements true or false?"


def test_a_custom_instruction_is_not_given_another_tasks_english(
    conn: sqlite3.Connection,
) -> None:
    task = english.attach(
        conn, {"modul": "lesen", "teil": 1, "instruction_de": "Lesen Sie die E-Mail."}
    )
    assert task["instruction_de"] == "Lesen Sie die E-Mail."
    assert "instruction_en" not in task


def test_formal_sie_is_you_and_an_exam_label_is_english(conn: sqlite3.Connection) -> None:
    assert english.gloss(conn, "Sie") == "you"
    assert english.gloss(conn, "richtig") == "right"
    assert english.gloss(conn, "") == ""


def test_aligned_sentences_are_kept_line_by_line(conn: sqlite3.Connection) -> None:
    node = {
        "text": "Ich fahre morgen. Ich fahre nach Berlin.",
        "en": "I go tomorrow. I go to Berlin.",
    }
    english.fill(conn, node)
    assert node["lines"] == [
        {"de": "Ich fahre morgen.", "en": "I go tomorrow."},
        {"de": "Ich fahre nach Berlin.", "en": "I go to Berlin."},
    ]
