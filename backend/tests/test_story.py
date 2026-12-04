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

from backend import events, story, storyplan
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


def test_speak_options_use_the_days_word_and_the_scene_names_its_ending(
    tmp_path, monkeypatch
) -> None:
    story_fixtures.write_bible()
    story_fixtures.write_day(1)
    conn = connect(tmp_path / "opt.db")
    init_db(conn)
    day = story.open_day(conn, 1)
    scene, _, _ = story._live_scene(day, [])
    assert "Ask Lena where the bread is." in scene.brief
    assert "She leaves her phone behind." in scene.brief
    assert "do not play the ending yet" in scene.brief

    options = story.speak_options(conn, day)
    assert len(options) >= 2
    assert all("Brot" in option["de"] for option in options)
    assert all(option["en"] for option in options)

    def boom(*_args, **_kwargs):
        raise AssertionError("a curated line must not call a model")

    monkeypatch.setattr(story.explain, "correct", boom)
    monkeypatch.setattr(story.agent_service, "learner_line", boom)
    monkeypatch.setattr(story.agent_service, "npc_line", boom)
    spoken = story.speak(conn, options[0]["de"], day_number=1)
    assert spoken["turn"]["de"] == options[0]["de"]
    assert spoken["turn"]["en"]
    assert spoken["turn"]["provenance"] == story.CHOICE
    assert options[0]["de"] not in {item["de"] for item in spoken["options"]}


@pytest.mark.parametrize(
    ("lemma", "gloss", "expected"),
    [
        # A weak or adjectival masculine noun is not its lemma in the accusative.
        ("der Bekannte", "acquaintance", {"Wo ist der Bekannte?", "Ist das der Bekannte?"}),
        ("der Kollege", "colleague", {"Wo ist der Kollege?", "Ist das der Kollege?"}),
        (
            "die Ankunft",
            "arrival",
            {"Wo ist die Ankunft?", "Ich möchte die Ankunft.", "Haben Sie die Ankunft?"},
        ),
        ("ankommen", "to arrive", {"Ich möchte ankommen."}),
        ("sich freuen", "to be happy", {"Ich möchte mich freuen."}),
        ("schwierig", "difficult", set()),  # an adjective has no safe frame
        ("Eltern", "parents", set()),  # plural-only: "Wo ist die Eltern?" is wrong
    ],
)
def test_option_frames_are_grammatical_for_the_word_they_get(
    lemma: str, gloss: str, expected: set[str]
) -> None:
    frames = story._option_frames(lemma, gloss, 0)
    assert {de for de, _ in frames} == expected
    assert not any(" to to " in f" {en} " for _, en in frames)
