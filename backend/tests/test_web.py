"""The HTTP adapter, and the one property it must never lose."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.db import connect, init_db
from backend.ingest.html_gloss import load
from backend.web import app

# A handful of A1 words, inline so the tests run without the purchased corpus.
GLOSSARY = [
    ("Tisch", "noun", "der", "table"),
    ("Lampe", "noun", "die", "lamp"),
    ("Buch", "noun", "das", "book"),
    ("Stuhl", "noun", "der", "chair"),
    ("Tür", "noun", "die", "door"),
    ("Fenster", "noun", "das", "window"),
    ("Hund", "noun", "der", "dog"),
    ("Katze", "noun", "die", "cat"),
    ("Haus", "noun", "das", "house"),
    ("wohnen", "verb", None, "to live"),
    ("arbeiten", "verb", None, "to work"),
    ("kaufen", "verb", None, "to buy"),
    ("groß", "other", None, "big"),
    ("klein", "other", None, "small"),
]


class TestApi(unittest.TestCase):
    """Each test gets its own database — the API is stateful by design."""

    def setUp(self) -> None:
        self._previous = os.environ.get("JANA_DB")
        os.environ["JANA_DB"] = str(Path(tempfile.mkdtemp()) / "web.db")

        conn = connect()
        init_db(conn)
        rows = [
            {"lemma": lemma, "pos": pos, "gender": gender, "sense_gloss_en": en, "source": "test"}
            for lemma, pos, gender, en in GLOSSARY
        ]
        load(conn, rows, cefr="A1")
        conn.close()

        self.client = TestClient(app)

    def tearDown(self) -> None:
        if self._previous is None:
            os.environ.pop("JANA_DB", None)
        else:
            os.environ["JANA_DB"] = self._previous

    def test_typed_question_never_carries_its_answer(self) -> None:
        """A browser is untrusted. Grading stays server-side."""
        body = self.client.post("/api/session", json={}).json()
        seen = 0
        for _ in range(40):
            q = body.get("question")
            if q is None:
                break
            assert "answer" not in q, f"answer leaked in {q['task_type']}"
            seen += 1
            # Answer wrong on purpose so the session does not retire early.
            response = "definitely-not-the-answer"
            body = self.client.post(
                "/api/answer",
                json={
                    "session_id": body["session_id"],
                    "item_id": q["item_id"],
                    "response": response,
                    "latency_ms": 900,
                },
            ).json()
        assert seen > 0

    def test_state_survives_a_client_restart(self) -> None:
        """The web tier holds no session state; a fresh client resumes."""
        started = self.client.post("/api/session", json={}).json()
        first = started["question"]["item_id"]
        self.client.post(
            "/api/answer",
            json={
                "session_id": started["session_id"],
                "item_id": first,
                "response": "x",
                "latency_ms": 100,
            },
        )

        resumed = TestClient(app).get("/api/state").json()
        assert resumed["session_id"] == started["session_id"]
        assert resumed["progress"]["asked"] == 1

    def test_override_is_logged(self) -> None:
        body = self.client.post("/api/session", json={}).json()
        q = body["question"]
        answered = self.client.post(
            "/api/answer",
            json={
                "session_id": body["session_id"],
                "item_id": q["item_id"],
                "response": "wrong",
                "latency_ms": 500,
            },
        ).json()
        r = self.client.post(
            "/api/override",
            json={
                "session_id": body["session_id"],
                "item_id": q["item_id"],
                "attempt_event_id": answered["outcome"]["attempt_event_id"],
                "learner_correct": True,
            },
        )
        assert r.status_code == 200
        assert r.json()["logged"] > 0

    def test_schreiben_teile(self) -> None:
        for teil in (1, 2, 3):
            res = self.client.get(f"/api/schreiben?teil={teil}").json()
            assert res["teil"] == teil
            assert res["task"]
            assert res["en"]

    def test_sprechen_teile(self) -> None:
        for teil in (1, 2, 3):
            res = self.client.get(f"/api/sprechen?teil={teil}").json()
            assert res["teil"] == teil
            assert "data" in res

    def test_a_locked_day_is_refused_and_not_opened(self) -> None:
        assert self.client.get("/api/story?day=0").status_code == 404
        assert self.client.get("/api/story?day=61").status_code == 404
        locked = self.client.get("/api/story?day=4")
        assert locked.status_code == 409
        said = self.client.post("/api/story/say", json={"text": "Hello", "day": 4})
        assert said.status_code == 409
        replied = self.client.post("/api/story/reply", json={"day": 4})
        assert replied.status_code == 409

        opened = self.client.get("/api/story")
        assert opened.status_code == 200
        assert opened.json()["day_number"] == 1
        assert self.client.get("/api/story?day=2").status_code == 409

        conn = connect()
        days = [row[0] for row in conn.execute("SELECT day_number FROM story_day")]
        conn.close()
        assert days == [1]

    def test_lesen_and_hoeren_teile(self) -> None:
        # The stub model has nothing queued, so every generation fails and the
        # routes must fall back to their fixed material.
        l_res = self.client.get("/api/lesen?teil=1").json()
        assert l_res.get("text")
        h_res = self.client.get("/api/hoeren?teil=3").json()
        assert h_res.get("text")


if __name__ == "__main__":
    unittest.main()
