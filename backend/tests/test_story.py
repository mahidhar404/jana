"""The daily episode, and the one decision that makes it teach.

The learner may answer in English or in German, and the system reads which he
chose. Getting that detection wrong is not cosmetic: German mistaken for English
gets "translated" into nonsense, and English mistaken for German gets
"corrected" into nonsense. Both destroy the turn.
"""

from __future__ import annotations

import inspect
import tempfile
import unittest
from pathlib import Path

import pytest

from agent.stub import StubModel
from backend import events, project, story, storyplan
from backend.db import connect, init_db
from backend.tests import story_fixtures


class TestLanguageDetection(unittest.TestCase):
    def test_plain_english_is_english(self) -> None:
        for text in (
            "I would like a coffee please",
            "Where is the train station?",
            "My name is Mahidhar and I am from India",
            "Can you help me with the apartment",
        ):
            assert story.detect_language(text) == "en", text

    def test_attempted_german_is_german(self) -> None:
        for text in (
            "Ich möchte einen Kaffee bitte",
            "Wo ist der Bahnhof?",
            "Ich komme aus Indien und ich bin müde",
            "Können Sie mir bitte helfen",
        ):
            assert story.detect_language(text) == "de", text

    def test_broken_beginner_german_still_counts_as_german(self) -> None:
        """His German will be wrong. That is the point of correcting it."""
        assert story.detect_language("Ich habe gestern mit meine Bruder gesprochen") == "de"

    def test_ties_fall_back_to_english(self) -> None:
        """Translating by mistake shows a correct sentence; correcting does not."""
        assert story.detect_language("ok") == "en"
        assert story.detect_language("hmm") == "en"

    def test_empty_input_does_not_crash(self) -> None:
        assert story.detect_language("") == "en"
        assert story.detect_language("123 !!!") == "en"


class TestSpine(unittest.TestCase):
    """The hand-written spine the generated story must follow."""

    def test_sixty_days_in_six_acts_without_gaps(self) -> None:
        assert len(storyplan.SPINE) == storyplan.DAYS == 60
        covered = [d for act in storyplan.ACTS for d in range(act["from_day"], act["to_day"] + 1)]
        assert covered == list(range(1, 61))

    def test_every_day_has_a_topic_and_a_beat(self) -> None:
        for topic, beat in storyplan.SPINE:
            assert topic
            assert beat

    def test_it_lands_on_day_one_and_marries_on_day_sixty(self) -> None:
        assert "lands" in storyplan.SPINE[0][1]
        assert "wedding" in storyplan.SPINE[-1][1]

    def test_the_spine_covers_the_core_goethe_topics(self) -> None:
        topics = {topic for topic, _ in storyplan.SPINE}
        for required in (
            "Wohnen",
            "Arbeit und Beruf",
            "Gesundheit",
            "Reisen",
            "Einkaufen",
            "Ämter und Behörden",
            "Familie",
            "Freizeit und Hobbys",
        ):
            assert required in topics

    def test_an_unwritten_day_falls_back_to_the_spine(self) -> None:
        scene = storyplan.scene(12)
        assert not scene.planned
        assert scene.theme == storyplan.SPINE[11][0]
        with pytest.raises(ValueError, match="outside the story"):
            storyplan.scene(61)


class TestDayPersistence(unittest.TestCase):
    def setUp(self) -> None:
        self.conn = connect(Path(tempfile.mkdtemp()) / "story.db")
        init_db(self.conn)

    def test_turns_are_stored_in_order(self) -> None:
        self.conn.execute(
            """INSERT INTO story_day (day_number, date, title, setting_de,
                   setting_en, npc_name, npc_role, theme, target_ids, created_at)
               VALUES (1, '2026-08-28', 'Ankunft', 'Flughafen', 'Airport',
                       'Frau Weber', 'Beamtin', 'Reisen', '[]', 'now')"""
        )
        self.conn.commit()
        for ordinal, (speaker, text) in enumerate(
            [("npc", "Guten Morgen."), ("learner", "Hallo."), ("npc", "Ihren Pass, bitte.")],
            start=1,
        ):
            story._save_turn(self.conn, 1, ordinal, story.Turn(speaker, text, validated=True))
        row = self.conn.execute("SELECT * FROM story_day WHERE id = 1").fetchone()
        day = story._load(self.conn, row)
        assert [t.de for t in day.turns] == ["Guten Morgen.", "Hallo.", "Ihren Pass, bitte."]
        assert day.learner_turns == 1
        assert not day.complete


if __name__ == "__main__":
    unittest.main()


class TestExchangeIsTwoPhases(unittest.TestCase):
    """The learner's line and the reply are separate calls, on purpose.

    Doing both model calls before responding meant four to five seconds where
    he had spoken and the scene showed nothing, then both lines appeared at
    once. Conversation does not work that way and neither does an animation
    that has to know who is talking. If these ever merge back into one request,
    the flow breaks again — hence the test.
    """

    def test_speak_and_reply_exist_separately(self) -> None:
        assert callable(story.speak)
        assert callable(story.reply)

    def test_speak_returns_only_the_learner(self) -> None:
        source = inspect.getsource(story.speak)
        assert "_npc_turn" not in source, "speak() must not generate the reply as well"

    def test_reply_returns_only_the_other_character(self) -> None:
        source = inspect.getsource(story.reply)
        assert "_render_learner" not in source
        assert "_check_learner" not in source

    def test_combined_say_still_works_for_scripts(self) -> None:
        source = inspect.getsource(story.say)
        assert "speak(" in source
        assert "reply(" in source


def test_a_planned_day_opens_with_its_checked_scene_and_no_model_call(tmp_path) -> None:
    story_fixtures.write_bible()
    story_fixtures.write_day(1)
    conn = connect(tmp_path / "r.db")
    init_db(conn)
    conn.executemany(
        "INSERT INTO syllabus_token (token, cefr_level, source) VALUES (?, 'A1', 'test')",
        [(word,) for word in ("hallo", "brauchen", "hilfe", "suchen", "brot")],
    )
    conn.commit()
    day = story.open_day(conn, 1)
    assert [t.de for t in day.turns][:2] == ["Hallo! Brauchen Sie Hilfe?", "Ja, bitte."]
    assert all(t.provenance == story.STORY and t.validated for t in day.turns)
    assert day.title == "Der Supermarkt"
    assert day.npc_name == "Lena"
    # His character's planned line is not one of his twelve turns.
    assert day.learner_turns == 0


def _day_with_milk(tmp_path: Path):
    story_fixtures.write_bible()
    story_fixtures.write_day(
        1,
        _targets=[
            {"item_id": 1, "lemma": "das Brot", "gloss": "bread"},
            {"item_id": 2, "lemma": "die Milch", "gloss": "milk"},
        ],
    )
    conn = connect(tmp_path / "r.db")
    init_db(conn)
    conn.execute(
        "INSERT INTO syllabus_token (token, cefr_level, source) VALUES ('milch', 'A1', 'test')"
    )
    conn.commit()
    return conn


def test_the_storyline_includes_the_arc_and_todays_mission(tmp_path: Path) -> None:
    conn = _day_with_milk(tmp_path)
    conn.close()
    text = story._storyline_for(1)
    assert "Ask Lena where the bread is." in text
    assert "She leaves her phone behind." in text
    assert "Lena: the woman he will marry" in text
    assert "lands" in text
    assert "wedding" in text
    assert "day 60" in text


def test_an_unwritten_day_still_sends_the_whole_arc() -> None:
    text = story._storyline_for(12)
    assert "museum" in text
    assert "wedding" in text
    assert "no cast written yet" in text


def test_day_vocabulary_marks_words_already_said(tmp_path: Path) -> None:
    conn = _day_with_milk(tmp_path)
    day = story.open_day(conn, 1)
    text, uncovered = story._vocabulary_for(day, [])
    assert "das Brot" in text
    assert "already said" in text
    assert "die Milch" in text
    assert "still uncovered" in text
    assert uncovered == ["die Milch"]
    conn.close()


def test_review_words_are_the_bias_once_todays_words_are_said(tmp_path: Path) -> None:
    conn = _day_with_milk(tmp_path)
    day = story.open_day(conn, 1)
    day.turns.append(story.Turn("npc", "Hier ist die Milch.", "Here is the milk."))
    review = {
        "lemma": "Wasser",
        "gender": "das",
        "sense_gloss_en": "water",
        "from_scene": "Tag 1",
    }
    text, uncovered = story._vocabulary_for(day, [review])
    assert "already said" in text
    assert "he met this in 'Tag 1'" in text
    assert uncovered == ["das Wasser"]
    conn.close()


def test_without_a_plan_the_due_words_are_the_day_vocabulary() -> None:
    day = story.Day(1, 4, "Tag", "Berlin", "Berlin", "Lena", "Lena", "Reisen", "open")
    rows = [
        {"lemma": "Zug", "gender": "der", "sense_gloss_en": "[skip]"},
        {"lemma": "Milch", "gender": "die", "sense_gloss_en": "milk"},
    ]
    text, uncovered = story._vocabulary_for(day, rows)
    assert "Milch" in text
    assert "Zug" not in text
    assert uncovered == ["die Milch"]


def test_speak_sends_the_storyline_the_day_vocabulary_and_the_history(
    tmp_path: Path, stub_model: StubModel
) -> None:
    conn = _day_with_milk(tmp_path)
    story.open_day(conn, 1)
    stub_model.replies.append({"de": "Ja, bitte.", "note": ""})
    spoken = story.speak(conn, "Yes please", day_number=1)
    assert spoken["turn"]["de"] == "Ja, bitte."
    system = stub_model.calls[0][0]["content"]
    assert "Ask Lena where the bread is." in system
    assert "die Milch" in system
    assert "still uncovered" in system
    assert "Lena: Hallo!" in system
    assert "wedding" in system
    assert len(stub_model.calls) == 1
    conn.close()


def test_reply_advances_with_an_uncovered_word_and_keeps_the_options(
    tmp_path: Path, stub_model: StubModel
) -> None:
    conn = _day_with_milk(tmp_path)
    story.open_day(conn, 1)
    stub_model.replies.extend(
        [
            {"de": "Wo ist es?", "en": "Where is it?", "options": ["Ja.", "Nein."]},
            {
                "de": "Wo ist die Milch?",
                "en": "Where is the milk?",
                "options": ["Die Milch, bitte.", "Nein, danke.", "Ja.", "Ja, bitte."],
            },
        ]
    )
    answered = story.reply(conn, 1)
    assert answered["turn"]["de"] == "Wo ist die Milch?"
    assert answered["turn"]["options"] == ["Die Milch, bitte.", "Nein, danke.", "Ja."]
    assert len(stub_model.calls) == 2
    first = stub_model.calls[0][1]["content"]
    assert "STORYLINE" in first
    assert "DAY VOCABULARY" in first
    assert "HISTORY" in first
    assert "Ask Lena where the bread is." in first
    assert "lands" in first
    assert "Lena: Hallo!" in first
    reminder = stub_model.calls[1][1]["content"].split("That line used none", 1)[1]
    assert "die Milch" in reminder
    assert "Brot" not in reminder

    project.rebuild(conn)
    reloaded = story.open_day(conn, 1)
    assert reloaded.turns[-1].de == "Wo ist die Milch?"
    assert reloaded.turns[-1].options == ["Die Milch, bitte.", "Nein, danke.", "Ja."]
    conn.close()


def test_a_planned_opening_outside_the_vocabulary_is_not_marked_validated(tmp_path) -> None:
    story_fixtures.write_bible()
    story_fixtures.write_day(
        1,
        opening=[
            {"speaker": "lena", "de": "Hallo Eisenbahnverkehrsordnung.", "en": "One new word."},
            {
                "speaker": "lena",
                "de": "Die Eisenbahnverkehrsordnung gilt hier jetzt.",
                "en": "Two new words.",
            },
            {"speaker": "learner", "de": "Ja, bitte.", "en": "Yes, please."},
        ],
    )
    conn = connect(tmp_path / "r.db")
    init_db(conn)
    conn.execute(
        "INSERT INTO syllabus_token (token, cefr_level, source) VALUES ('hallo', 'A1', 'test')"
    )
    conn.commit()
    day = story.open_day(conn, 1)
    by_line = {turn.de: turn.validated for turn in day.turns}
    # One unfamiliar word is the workshop's tolerance; a second is not.
    assert by_line["Hallo Eisenbahnverkehrsordnung."] is True
    assert by_line["Die Eisenbahnverkehrsordnung gilt hier jetzt."] is False
    assert by_line["Ja, bitte."] is True


def test_a_future_day_is_not_written_into_the_log(tmp_path) -> None:
    conn = connect(tmp_path / "r.db")
    init_db(conn)
    with pytest.raises(ValueError, match="outside the story"):
        story.open_day(conn, 0)
    with pytest.raises(story.DayLocked, match="day 4 is locked"):
        story.open_day(conn, 4)
    assert events.count(conn, "day_opened") == 0

    first = story.open_day(conn, 1)
    assert first.day_number == 1
    assert story.open_day(conn).day_number == 1
    with pytest.raises(story.DayLocked, match="day 2 is locked"):
        story.open_day(conn, 2)
    assert events.count(conn, "day_opened") == 1

    start = len(story.open_day(conn, 1).turns)
    for offset in range(story.TURNS_PER_DAY):
        story._save_turn(conn, 1, start + offset + 1, story.Turn("learner", "Hallo."))
    second = story.open_day(conn, 2)
    assert second.day_number == 2
    story.open_day(conn, 1)
    assert events.count(conn, "day_opened") == 2
