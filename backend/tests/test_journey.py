"""The journey map is a view of the arc. It must not invent progress."""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

import pytest

from backend import journey, story, storyplan
from backend.db import connect, init_db
from backend.tests import story_fixtures


def _db() -> sqlite3.Connection:
    conn = connect(Path(tempfile.mkdtemp()) / "journey.db")
    init_db(conn)
    return conn


def _open_day(conn: sqlite3.Connection, n: int, learner_turns: int = 0) -> None:
    conn.execute(
        """INSERT INTO story_day (day_number, date, title, setting_de,
               setting_en, npc_name, npc_role, theme, target_ids, created_at)
           VALUES (?, '2026-09-01', 't', 's', 's', 'npc', 'npc', 'theme', '[]',
                   '2026-09-01T00:00:00Z')""",
        (n,),
    )
    day_id = conn.execute("SELECT id FROM story_day WHERE day_number = ?", (n,)).fetchone()[0]
    # An opening NPC line so the day exists as a conversation, not an empty row.
    conn.execute(
        """INSERT INTO story_turn (day_id, ord, speaker, de, created_at)
           VALUES (?, 1, 'npc', 'Guten Tag.', '2026-09-01T00:00:00Z')""",
        (day_id,),
    )
    for i in range(learner_turns):
        conn.execute(
            """INSERT INTO story_turn (day_id, ord, speaker, de, created_at)
               VALUES (?, ?, 'learner', 'Hallo.', '2026-09-01T00:00:00Z')""",
            (day_id, i + 2),
        )
    conn.commit()


class TestJourneyMap(unittest.TestCase):
    def test_fresh_learner_is_on_day_one_and_the_rest_are_locked(self) -> None:
        built = journey.build(_db())
        assert built["today"] == 1
        assert built["total_days"] == storyplan.DAYS
        assert built["days"][0]["state"] == "today"
        assert all(d["state"] == "locked" for d in built["days"][1:])

    def test_completing_a_day_lights_the_next_one(self) -> None:
        conn = _db()
        _open_day(conn, 1, learner_turns=story.TURNS_PER_DAY)
        built = journey.build(conn)
        assert built["today"] == 2
        assert built["days"][0]["state"] == "done"
        assert built["days"][1]["state"] == "today"
        assert built["days"][2]["state"] == "locked"

    def test_an_unfinished_day_stays_today_even_with_turns(self) -> None:
        conn = _db()
        _open_day(conn, 1, learner_turns=3)
        built = journey.build(conn)
        assert built["today"] == 1
        assert built["days"][0]["turns_used"] == 3
        assert built["days"][0]["state"] == "today"

    def test_every_fifth_day_is_a_checkpoint(self) -> None:
        built = journey.build(_db())
        checks = [d["day"] for d in built["days"] if d["checkpoint"]]
        assert checks == list(range(5, 61, 5))

    def test_acts_cover_the_arc_without_gaps_or_overlap(self) -> None:
        covered = []
        for act in journey.ACTS:
            covered.extend(range(act["from_day"], act["to_day"] + 1))
        assert covered == list(range(1, storyplan.DAYS + 1))

    def test_locked_day_has_no_activities(self) -> None:
        detail = journey.day_detail(_db(), 4)
        assert detail["day"]["state"] == "locked"
        assert detail["activities"] == []

    def test_today_rack_leads_with_the_episode(self) -> None:
        detail = journey.day_detail(_db(), 1)
        kinds = [a["kind"] for a in detail["activities"]]
        assert kinds[0] == "episode"
        assert detail["activities"][0]["hero"]
        for kind in ("vocabulary", "listening", "reading", "writing", "speaking", "grammar", "due"):
            assert kind in kinds

    def test_checkpoint_day_adds_a_checkpoint_card(self) -> None:
        conn = _db()
        for n in range(1, 5):
            _open_day(conn, n, learner_turns=story.TURNS_PER_DAY)
        detail = journey.day_detail(conn, 5)
        assert detail["day"]["checkpoint"]
        assert "checkpoint" in [a["kind"] for a in detail["activities"]]

    def test_out_of_range_day_is_rejected(self) -> None:
        with pytest.raises(ValueError, match="day 0"):
            journey.day_detail(_db(), 0)
        with pytest.raises(ValueError, match="day 999"):
            journey.day_detail(_db(), 999)

    def test_codex_people_unlock_when_their_day_is_written(self) -> None:
        story_fixtures.write_bible()
        book = journey.codex(_db())
        assert [p["id"] for p in book["people"]] == ["herr_krause", "lena", "tom"]
        # Bible alone is not enough: unlock when the day plan exists.
        assert not any(p["unlocked"] for p in book["people"])
        assert all(p["about"] == "" for p in book["people"])
        assert len(book["days"]) == journey.TOTAL_DAYS
        assert all(not d["written"] for d in book["days"])

    def test_someone_written_into_today_is_unlocked_before_the_bibles_day(self) -> None:
        # The bible puts Lena on day 3; the day writer brought her into day 1.
        story_fixtures.write_bible()
        story_fixtures.write_day(1)
        book = journey.codex(_db())
        lena = next(p for p in book["people"] if p["id"] == "lena")
        assert lena["first_day"] == 1
        assert lena["unlocked"]
        assert lena["about"]
        market = next(p for p in book["places"] if p["id"] == "markt")
        assert market["unlocked"]
        # Tom's first written day is not day 1, so he stays locked until that day exists.
        tom = next(p for p in book["people"] if p["id"] == "tom")
        assert not tom["unlocked"]
        day1 = next(d for d in book["days"] if d["day"] == 1)
        assert day1["written"]
        assert day1["people"]

    def test_codex_is_empty_before_the_story_is_written(self) -> None:
        book = journey.codex(_db())
        assert book["people"] == []
        assert book["places"] == []
        assert len(book["days"]) == journey.TOTAL_DAYS
        assert all(not d["written"] for d in book["days"])

    def test_the_map_shows_todays_mission_and_hides_the_future(self) -> None:
        story_fixtures.write_bible()
        story_fixtures.write_day(1, main_mission_en="Get through passport control.")
        story_fixtures.write_day(2, main_mission_en="Find the flat.")
        days = journey.build(_db())["days"]
        assert days[0]["mission"] == "Get through passport control."
        assert days[0]["written"]
        assert days[1]["title"] == "Der Supermarkt"
        assert days[1]["mission"] == ""  # locked
        assert not days[2]["written"]

    def test_an_unplayed_day_counts_the_words_its_plan_gave_it(self) -> None:
        story_fixtures.write_bible()
        targets = [{"item_id": i, "lemma": f"w{i}", "gloss": "g"} for i in range(1, 9)]
        story_fixtures.write_day(1, _targets=targets)
        detail = journey.day_detail(_db(), 1)
        vocab = next(a for a in detail["activities"] if a["kind"] == "vocabulary")
        assert vocab["count"] == 8

    def test_journey_writes_nothing(self) -> None:
        """A view. Opening the map must not create a story_day."""
        conn = _db()
        before = conn.total_changes
        journey.build(conn)
        journey.day_detail(conn, 1)
        journey.codex(conn)
        n = conn.execute("SELECT count(*) FROM story_day").fetchone()[0]
        assert n == 0
        assert conn.total_changes == before

    def test_words_to_b1_counts_distinct_items_not_modalities(self) -> None:
        """item_state is (item_id, modality). Two rows is one word studied."""
        conn = _db()
        conn.executemany(
            "INSERT INTO item (lemma, pos, sense_gloss_en, source) VALUES (?, 'noun', ?, 'test')",
            [(f"Wort{i}", f"gloss {i}") for i in range(5)],
        )
        ids = [row[0] for row in conn.execute("SELECT id FROM item")]
        for iid in ids[:2]:
            conn.execute(
                "INSERT INTO item_state (item_id, modality, rung) VALUES (?, 'text', 1)",
                (iid,),
            )
            conn.execute(
                "INSERT INTO item_state (item_id, modality, rung) VALUES (?, 'audio', 1)",
                (iid,),
            )
        conn.commit()
        remaining = journey.build(conn)["words_to_b1"]
        # 5 items, 2 tracked (4 modality rows). Counting rows would report 1.
        assert remaining == 3

    def test_codex_collected_count_is_not_the_truncated_list(self) -> None:
        conn = _db()
        n = journey.CODEX_LIST_LIMIT + 50
        conn.executemany(
            "INSERT INTO item (lemma, pos, sense_gloss_en, source) VALUES (?, 'noun', ?, 'test')",
            [(f"Wort{i}", f"gloss {i}") for i in range(n)],
        )
        ids = [row[0] for row in conn.execute("SELECT id FROM item")]
        conn.executemany(
            "INSERT INTO item_state (item_id, modality, rung) VALUES (?, 'text', 1)",
            [(iid,) for iid in ids],
        )
        conn.commit()
        book = journey.codex(conn)
        assert len(book["words"]) == journey.CODEX_LIST_LIMIT
        assert book["collected_words"] == n

    def test_act_for_raises_outside_the_arc(self) -> None:
        with pytest.raises(ValueError, match="day 61 is not in any act"):
            journey._act_for(61)

    def test_a_day_completes_in_a_session_not_a_marathon(self) -> None:
        assert story.TURNS_PER_DAY >= 8
        assert story.TURNS_PER_DAY <= 12


if __name__ == "__main__":
    unittest.main()
