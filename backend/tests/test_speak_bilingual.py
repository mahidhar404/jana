"""What a speak call has to carry for the episode screen.

An English line comes back as German plus the English he typed, and the day's
turn target comes with it. A German attempt is corrected in German; this test
does not invent an English gloss the correction does not return.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from agent.stub import StubModel
from backend import story
from backend.db import connect, init_db
from backend.tests import story_fixtures
from backend.web import app


@pytest.fixture
def conn() -> Iterator[sqlite3.Connection]:
    db = connect()
    init_db(db)
    yield db
    db.close()


def test_english_speak_includes_both_languages_and_the_day_target(
    conn: sqlite3.Connection, stub_model: StubModel
) -> None:
    story_fixtures.write_bible()
    story_fixtures.write_day(1)
    stub_model.replies.append({"de": "Ich bin hier.", "note": ""})
    spoken = story.speak(conn, "I am here.", day_number=1)
    assert spoken["day_number"] == 1
    assert spoken["turns_target"] == story.TURNS_PER_DAY
    assert spoken["turns_used"] == 1
    assert spoken["turn"]["de"] == "Ich bin hier."
    assert spoken["turn"]["en"] == "I am here."
    assert spoken["turn"]["input_lang"] == "en"


def test_episode_pairs_keep_german_and_english_and_drop_a_placeholder() -> None:
    pairs = story.episode_pairs(
        {
            "_targets": [
                {"lemma": "das Brot", "gloss": "bread"},
                {"lemma": "das X", "gloss": "[missing]"},
            ],
            "options": [
                {"de": "Ja, bitte.", "en": "Yes, please."},
                {"de": "Nein"},
            ],
        }
    )
    assert pairs["targets"] == [{"de": "das Brot", "en": "bread"}]
    assert pairs["options"] == [{"de": "Ja, bitte.", "en": "Yes, please."}]


def test_story_payload_includes_the_day_targets_and_reply_options() -> None:
    story_fixtures.write_bible()
    story_fixtures.write_day(
        1,
        _targets=[{"item_id": 1, "lemma": "das Brot", "gloss": "bread"}],
        options=[{"de": "Ja, bitte.", "en": "Yes, please."}],
    )
    body = TestClient(app).get("/api/story", params={"day": 1}).json()
    assert body["turns_target"] == story.TURNS_PER_DAY
    assert body["targets"] == [{"de": "das Brot", "en": "bread"}]
    assert body["options"] == [{"de": "Ja, bitte.", "en": "Yes, please."}]
    assert body["turns"][0]["de"]
    assert body["turns"][0]["en"]
