"""The journey map is a view of the arc. It must not invent progress."""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from backend import journey, story
from backend.db import connect, init_db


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
    day_id = conn.execute(
        "SELECT id FROM story_day WHERE day_number = ?", (n,)
    ).fetchone()[0]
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
        self.assertEqual(built["today"], 1)
        self.assertEqual(built["total_days"], len(story.ARC))
        self.assertEqual(built["days"][0]["state"], "today")
        self.assertTrue(all(d["state"] == "locked" for d in built["days"][1:]))

    def test_completing_a_day_lights_the_next_one(self) -> None:
        conn = _db()
        _open_day(conn, 1, learner_turns=story.TURNS_PER_DAY)
        built = journey.build(conn)
        self.assertEqual(built["today"], 2)
        self.assertEqual(built["days"][0]["state"], "done")
        self.assertEqual(built["days"][1]["state"], "today")
        self.assertEqual(built["days"][2]["state"], "locked")

    def test_an_unfinished_day_stays_today_even_with_turns(self) -> None:
        conn = _db()
        _open_day(conn, 1, learner_turns=3)
        built = journey.build(conn)
        self.assertEqual(built["today"], 1)
        self.assertEqual(built["days"][0]["turns_used"], 3)
        self.assertEqual(built["days"][0]["state"], "today")

    def test_every_fifth_day_is_a_checkpoint(self) -> None:
        built = journey.build(_db())
        checks = [d["day"] for d in built["days"] if d["checkpoint"]]
        self.assertEqual(checks, list(range(5, 61, 5)))

    def test_acts_cover_the_arc_without_gaps_or_overlap(self) -> None:
        covered = []
        for act in journey.ACTS:
            covered.extend(range(act["from_day"], act["to_day"] + 1))
        self.assertEqual(covered, list(range(1, len(story.ARC) + 1)))

    def test_locked_day_has_no_activities(self) -> None:
        detail = journey.day_detail(_db(), 4)
        self.assertEqual(detail["day"]["state"], "locked")
        self.assertEqual(detail["activities"], [])

    def test_today_rack_leads_with_the_episode(self) -> None:
        detail = journey.day_detail(_db(), 1)
        kinds = [a["kind"] for a in detail["activities"]]
        self.assertEqual(kinds[0], "episode")
        self.assertTrue(detail["activities"][0]["hero"])
        for kind in ("vocabulary", "listening", "reading", "writing",
                     "speaking", "grammar", "due"):
            self.assertIn(kind, kinds)

    def test_checkpoint_day_adds_a_checkpoint_card(self) -> None:
        conn = _db()
        for n in range(1, 5):
            _open_day(conn, n, learner_turns=story.TURNS_PER_DAY)
        detail = journey.day_detail(conn, 5)
        self.assertTrue(detail["day"]["checkpoint"])
        self.assertIn("checkpoint", [a["kind"] for a in detail["activities"]])

    def test_out_of_range_day_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            journey.day_detail(_db(), 0)
        with self.assertRaises(ValueError):
            journey.day_detail(_db(), 999)

    def test_codex_people_are_locked_until_their_day(self) -> None:
        book = journey.codex(_db())
        self.assertGreater(len(book["people"]), 10)
        self.assertTrue(book["people"][0]["unlocked"])  # day 1 is today
        later = [p for p in book["people"] if p["first_day"] > 1]
        self.assertTrue(later)
        self.assertFalse(any(p["unlocked"] for p in later))

    def test_journey_writes_nothing(self) -> None:
        """A view. Opening the map must not create a story_day."""
        conn = _db()
        before = conn.total_changes
        journey.build(conn)
        journey.day_detail(conn, 1)
        journey.codex(conn)
        n = conn.execute("SELECT count(*) FROM story_day").fetchone()[0]
        self.assertEqual(n, 0)
        self.assertEqual(conn.total_changes, before)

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
        self.assertEqual(remaining, 3)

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
        self.assertEqual(len(book["words"]), journey.CODEX_LIST_LIMIT)
        self.assertEqual(book["collected_words"], n)

    def test_act_for_raises_outside_the_arc(self) -> None:
        with self.assertRaises(ValueError):
            journey._act_for(61)

    def test_a_day_completes_in_a_session_not_a_marathon(self) -> None:
        self.assertGreaterEqual(story.TURNS_PER_DAY, 8)
        self.assertLessEqual(story.TURNS_PER_DAY, 12)


if __name__ == "__main__":
    unittest.main()
