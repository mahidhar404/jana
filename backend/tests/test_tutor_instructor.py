"""Tests for the Jarvis-style AI German Instructor features.

Verifies:
  * Token lookup (lemma, gender, English definition, plural, inflection resolution).
  * Upgraded tutor Turn model (literal_en, grammar_tip, quick_replies, corrections).
  * Web API endpoints /api/lookup and /api/explain.
"""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from agent.stub import StubModel
from backend import agent_service
from backend.db import connect, init_db
from backend.tutor import _fallback
from backend.web import app
from backend.wordlookup import lookup_token


class TestInstructorLookup(unittest.TestCase):
    def setUp(self) -> None:
        self.conn = connect(":memory:")
        init_db(self.conn)
        self.conn.execute(
            """INSERT INTO item (lemma, pos, gender, plural, sense_gloss_en, cefr_level,
                                   principal_parts, item_type, source)
               VALUES ('Hund', 'noun', 'der', 'Hunde', 'dog', 'A1', NULL, 'vocab', 'test')"""
        )
        self.conn.execute(
            """INSERT INTO item (lemma, pos, gender, plural, sense_gloss_en, cefr_level,
                                   principal_parts, item_type, source)
               VALUES ('fahren', 'verb', NULL, NULL, 'to drive / to travel', 'A1',
                       'fährt, fuhr, ist gefahren', 'vocab', 'test')"""
        )
        self.conn.commit()

    def tearDown(self) -> None:
        self.conn.close()

    def test_lookup_common_function_word(self) -> None:
        d = lookup_token(self.conn, "mit")
        assert d["lemma"] == "mit"
        # Meaning and grammar are separate fields now: "en" is what the word
        # means, "note" is how it is behaving here. Packing both into "en" made
        # the word-by-word line read "with (Dativ)" for a single token.
        assert "with" in d["en"]
        assert "dative" in (d["note"] or "").lower()

    def test_lookup_exact_noun(self) -> None:
        d = lookup_token(self.conn, "Hund")
        assert d["lemma"] == "Hund"
        assert d["gender"] == "der"
        assert d["en"] == "dog"
        assert d["plural"] == "Hunde"

    def test_lookup_inflected_verb(self) -> None:
        d = lookup_token(self.conn, "fährst")
        assert d["lemma"] == "fahren"
        assert "drive" in d["en"]
        assert d["principal_parts"] == "fährt, fuhr, ist gefahren"

    def test_lookup_past_participle(self) -> None:
        d = lookup_token(self.conn, "gefahren")
        assert d["lemma"] == "fahren"
        assert "drive" in d["en"].lower()
        assert "form of" in (d["note"] or "").lower()


class TestInstructorTurnStructure(unittest.TestCase):
    def setUp(self) -> None:
        self.conn = connect(":memory:")
        init_db(self.conn)

    def tearDown(self) -> None:
        self.conn.close()

    def test_fallback_has_literal_and_tips(self) -> None:
        turn = _fallback([])
        assert turn.de
        assert turn.en
        assert turn.literal_en
        assert turn.grammar_tip
        assert len(turn.quick_replies) > 0


class TestInstructorWebApi(unittest.TestCase):
    def setUp(self) -> None:
        self._previous = os.environ.get("JANA_DB")
        os.environ["JANA_DB"] = str(Path(tempfile.mkdtemp()) / "inst_test.db")
        conn = connect()
        init_db(conn)
        conn.execute(
            """INSERT INTO item (lemma, pos, gender, plural, sense_gloss_en, cefr_level,
                                   principal_parts, item_type, source)
               VALUES ('Buch', 'noun', 'das', 'Bücher', 'book', 'A1', NULL, 'vocab', 'test')"""
        )
        conn.commit()
        conn.close()

        self.client = TestClient(app)

    def tearDown(self) -> None:
        if self._previous is None:
            os.environ.pop("JANA_DB", None)
        else:
            os.environ["JANA_DB"] = self._previous

    def test_api_lookup_endpoint(self) -> None:
        res = self.client.get("/api/lookup?word=Buch").json()
        assert res["lemma"] == "Buch"
        assert res["gender"] == "das"
        assert res["en"] == "book"

    def test_api_explain_endpoint(self) -> None:
        agent_service.use(
            StubModel(
                [
                    {
                        "grammar_breakdown": "Akkusativ neuter: ein Buch.",
                        "key_rule": "Direct object takes Akkusativ.",
                    }
                ]
            )
        )
        res = self.client.post("/api/explain", json={"text": "Ich lese ein Buch."}).json()
        assert res["key_rule"] == "Direct object takes Akkusativ."
        assert res["tier"] == "stub"
        assert res["literal"]
        assert len(res["words"]) > 0

    def test_api_explain_says_when_the_model_failed(self) -> None:
        agent_service.use(StubModel([]))
        res = self.client.post("/api/explain", json={"text": "Ich lese ein Buch."}).json()
        assert "explanation unavailable" in res["error"]
        assert res["key_rule"] == ""


if __name__ == "__main__":
    unittest.main()
