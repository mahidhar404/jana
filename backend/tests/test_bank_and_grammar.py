"""The exercise bank, and grammar riding the same scheduler as vocabulary."""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from backend import agent_service, bank, grammar
from backend.db import connect, init_db
from backend.ingest.grammar import load as load_curriculum
from backend.project import rebuild


def fresh() -> sqlite3.Connection:
    conn = connect(Path(tempfile.mkdtemp()) / "b.db")
    init_db(conn)
    return conn


TASK = {
    "modul": "lesen",
    "teil": 4,
    "day": 1,
    "provenance": "remote",
    "validated": True,
    "instruction_de": "Dafür oder dagegen?",
    "body": {
        "question": "Handys in der Schule?",
        "opinions": [{"name": "Lena", "text": "Gute Idee.", "stance": "dafür"}],
    },
}


class TestNothingIsDiscarded(unittest.TestCase):
    """Every generated question is kept. That was the whole point of the bank."""

    def test_a_task_survives_a_round_trip(self) -> None:
        conn = fresh()
        exercise_id = bank.save(conn, TASK)
        revived = bank.get(conn, exercise_id)
        assert revived is not None
        assert revived["body"] == TASK["body"]
        assert revived["teil"] == 4
        assert revived["from_bank"]

    def test_saving_the_same_task_twice_does_not_duplicate(self) -> None:
        conn = fresh()
        first = bank.save(conn, TASK)
        second = bank.save(conn, dict(TASK))
        assert first == second
        assert conn.execute("SELECT count(*) FROM exercise").fetchone()[0] == 1

    def test_an_unseen_task_is_served_before_a_seen_one(self) -> None:
        conn = fresh()
        bank.save(conn, TASK)
        second = dict(TASK, body={**TASK["body"], "question": "Autos in der Stadt?"})
        bank.save(conn, second)
        first = bank.unseen(conn, "lesen", 4)
        assert first is not None
        bank.mark_seen(conn, first["exercise_id"])
        nxt = bank.unseen(conn, "lesen", 4)
        assert nxt is not None
        assert nxt["exercise_id"] != first["exercise_id"]

    def test_the_bank_reports_empty_when_everything_is_seen(self) -> None:
        conn = fresh()
        exercise_id = bank.save(conn, TASK)
        bank.mark_seen(conn, exercise_id)
        assert bank.unseen(conn, "lesen", 4) is None
        assert bank.count(conn, "lesen", 4) == 0


class TestEnglishFieldsAreNotValidatedAsGerman(unittest.TestCase):
    """`why` is an English explanation. Checking it against a German syllabus
    rejects the exercise for containing English, which is what it is for —
    and that is exactly why grammar generation returned None at first."""

    def test_why_is_excluded(self) -> None:
        payload = {"sentence": "Ich fahre ___ dem Zug.", "why": "mit always takes the dative case"}
        german = agent_service.german_strings(payload)
        assert "Ich fahre ___ dem Zug." in german
        assert "mit always takes the dative case" not in german

    def test_instruction_en_is_excluded(self) -> None:
        payload = {
            "instruction_de": "Schreiben Sie im Perfekt.",
            "instruction_en": "Rewrite in the perfect tense.",
        }
        german = agent_service.german_strings(payload)
        assert german == ["Schreiben Sie im Perfekt."]


class TestGrammarScheduling(unittest.TestCase):
    def setUp(self) -> None:
        self.conn = fresh()
        load_curriculum(self.conn, None)

    def test_prerequisites_gate_what_is_offered(self) -> None:
        """Adjective endings before cases is not a harder lesson, it is an
        impossible one. The scheduler must not offer it."""
        offered = {p["name"] for p in grammar.due(self.conn, 40)}
        assert "Artikel und Genus" in offered
        assert "Adjektivdeklination" not in offered

    def test_a_point_unlocks_once_its_prerequisite_is_practised(self) -> None:
        points = {p["name"]: p["id"] for p in grammar.progress(self.conn)}
        locked = {p["name"] for p in grammar.progress(self.conn) if p["locked"]}
        assert "Nominativ" in locked
        for _ in range(3):
            grammar.record(
                self.conn, grammar.GrammarAttempt(points["Artikel und Genus"], "cloze", True, "der")
            )
        rebuild(self.conn)
        still_locked = {p["name"] for p in grammar.progress(self.conn) if p["locked"]}
        assert "Nominativ" not in still_locked

    def test_word_order_errors_are_named_as_such(self) -> None:
        result = grammar.check("order", "Berlin nach fahre ich", "Ich fahre nach Berlin")
        assert not result["correct"]
        assert "order" in result["note"].lower()

    def test_a_genuinely_wrong_answer_gets_no_consolation(self) -> None:
        result = grammar.check("order", "Ich esse Brot", "Ich fahre nach Berlin")
        assert result["note"] == ""

    def test_grammar_attempts_do_not_pollute_item_state(self) -> None:
        """Grammar attempts share the `attempt` kind but carry no item_id."""
        points = {p["name"]: p["id"] for p in grammar.progress(self.conn)}
        grammar.record(
            self.conn, grammar.GrammarAttempt(points["Modalverben"], "cloze", True, "kann")
        )
        rebuild(self.conn)
        assert self.conn.execute("SELECT count(*) FROM item_state").fetchone()[0] == 0
        assert self.conn.execute("SELECT count(*) FROM grammar_state").fetchone()[0] == 1


if __name__ == "__main__":
    unittest.main()
