"""Codex roster and unlock contracts.

The journey map locks days the learner has not played. The codex opens a
person or place once the story has written their day, so the arc can be
reviewed without playing it. These tests keep the two rules from collapsing
into each other.
"""

from __future__ import annotations

import sqlite3
import tempfile
from pathlib import Path

from backend import journey, storyplan
from backend.db import connect, init_db
from backend.tests import story_fixtures


def _db() -> sqlite3.Connection:
    conn = connect(Path(tempfile.mkdtemp()) / "codex.db")
    init_db(conn)
    return conn


def test_codex_roster_names_place_and_people_without_the_learner() -> None:
    story_fixtures.write_bible()
    story_fixtures.write_day(1)
    book = journey.codex(_db())
    assert [d["day"] for d in book["days"]] == list(range(1, journey.TOTAL_DAYS + 1))
    # The opening names Lena twice and the learner once. One name, no learner.
    assert book["days"][0] == {
        "day": 1,
        "written": True,
        "title": "Der Supermarkt",
        "place": "Supermarkt",
        "people": ["Lena"],
    }
    assert book["days"][1] == {"day": 2, "written": False, "place": "", "people": []}


def test_a_later_written_scene_unlocks_ahead_of_an_unwritten_bible_day() -> None:
    # Herr Krause's bible day is 2. Only day 6 exists, and he is in it.
    story_fixtures.write_bible()
    story_fixtures.write_day(
        6,
        title_de="Der Schlüssel",
        place_id="ber",
        npc_id="herr_krause",
        cast_ids=["herr_krause"],
        opening=[
            {"speaker": "herr_krause", "de": "Guten Tag.", "en": "Good day."},
            {"speaker": "learner", "de": "Guten Tag.", "en": "Good day."},
            {"speaker": "herr_krause", "de": "Der Schlüssel.", "en": "The key."},
        ],
    )
    book = journey.codex(_db())
    krause = next(p for p in book["people"] if p["id"] == "herr_krause")
    assert krause["first_day"] == 6
    assert krause["unlocked"]
    assert krause["about"] == "Grumpy."
    airport = next(p for p in book["places"] if p["id"] == "ber")
    assert airport["first_day"] == 6
    assert airport["unlocked"]
    assert book["days"][5] == {
        "day": 6,
        "written": True,
        "title": "Der Schlüssel",
        "place": "Flughafen BER",
        "people": ["Herr Krause"],
    }
    # Tom never appears, but his bible day was written, so the cast entry opens.
    tom = next(p for p in book["people"] if p["id"] == "tom")
    assert tom["first_day"] == 6
    assert tom["unlocked"]
    # Lena's bible day was not written, and no scene contains her.
    lena = next(p for p in book["people"] if p["id"] == "lena")
    assert lena["first_day"] == 3
    assert not lena["unlocked"]
    assert lena["about"] == ""
    market = next(p for p in book["places"] if p["id"] == "markt")
    assert not market["unlocked"]


def test_written_arc_unlocks_codex_while_unplayed_days_stay_locked() -> None:
    """Reviewing the arc is not the same as having played it.

    Codex opens every person and place once their day is written. The journey
    still locks every day the learner has not reached, and hides that day's
    mission. The two views agree on which days exist.
    """
    story_fixtures.write_bible()
    for n in range(1, storyplan.DAYS + 1):
        story_fixtures.write_day(n, title_de=f"Tag {n}")
    conn = _db()
    book = journey.codex(conn)
    built = journey.build(conn)
    assert len(book["days"]) == journey.TOTAL_DAYS
    assert all(d["written"] and d["place"] and d["people"] for d in book["days"])
    assert all(p["unlocked"] and p["about"] for p in book["people"])
    assert all(p["unlocked"] and p["about"] for p in book["places"])
    assert [d["written"] for d in book["days"]] == [d["written"] for d in built["days"]]
    assert built["today"] == 1
    assert built["days"][0]["state"] == "today"
    assert built["days"][0]["mission"]
    assert all(d["state"] == "locked" and d["mission"] == "" for d in built["days"][1:])
