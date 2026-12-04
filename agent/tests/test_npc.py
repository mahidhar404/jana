"""The character DeepSeek plays: guide for today's beat, coach via options."""

from dataclasses import dataclass, field

from agent.models import Generation
from agent.stub import StubModel
from agent.tasks import Scene, npc_line


@dataclass
class Check:
    ok: bool
    unknown: list[str] = field(default_factory=list)
    coverage: float = 1.0
    new_words: list[str] = field(default_factory=list)


def allow_all(_text: str) -> Check:
    return Check(True)


def test_the_prompt_carries_the_storyline_the_vocabulary_and_the_history() -> None:
    stub = StubModel(
        [{"de": "Wo ist die Milch?", "en": "Where is the milk?", "options": ["Ja.", "Nein."]}]
    )
    scene = Scene(
        "Supermarkt",
        "Lena",
        "Einkaufen",
        "- die Milch (milk) — still uncovered; today's word",
        storyline="His mission: Ask where the bread is.",
        history="Er: Hallo.",
        uncovered=("die Milch",),
    )
    answer = npc_line(stub, allow_all, scene)
    assert answer.output is not None
    assert answer.output.de == "Wo ist die Milch?"
    system = stub.calls[0][0]["content"]
    user = stub.calls[0][1]["content"]
    assert "guide through today's beat" in system
    assert "vocabulary coach, through constrained options" in system
    assert "STORYLINE" in user
    assert "His mission: Ask where the bread is." in user
    assert "DAY VOCABULARY" in user
    assert "die Milch" in user
    assert "HISTORY" in user
    assert "Er: Hallo." in user
    assert len(stub.calls) == 1


def test_a_line_that_misses_the_uncovered_word_is_asked_once_more() -> None:
    stub = StubModel(
        [
            {"de": "Wo ist es?", "en": "Where is it?", "options": ["Ja.", "Nein."]},
            {
                "de": "Wo ist die Milch?",
                "en": "Where is the milk?",
                "options": ["Die Milch, bitte.", "Nein, danke."],
            },
        ]
    )
    scene = Scene(
        "Supermarkt",
        "Lena",
        "Einkaufen",
        "die Milch",
        storyline="Buy milk.",
        history="Lena: Hallo.",
        uncovered=("die Milch",),
    )
    answer = npc_line(stub, allow_all, scene)
    assert answer.output is not None
    assert answer.output.de == "Wo ist die Milch?"
    assert len(stub.calls) == 2
    reminder = stub.calls[1][1]["content"].split("That line used none", 1)[1]
    assert "die Milch" in reminder
    assert "STORYLINE" in stub.calls[1][1]["content"]


def test_a_failed_reminder_keeps_the_first_legal_line() -> None:
    stub = StubModel(
        [
            {"de": "Wo ist es?", "en": "Where is it?", "options": ["Ja.", "Nein."]},
            Generation("", "m", "stub", 1, error="timeout"),
        ]
    )
    scene = Scene(
        "Supermarkt",
        "Lena",
        "Einkaufen",
        "die Milch",
        storyline="Buy milk.",
        history="Lena: Hallo.",
        uncovered=("die Milch",),
    )
    answer = npc_line(stub, allow_all, scene)
    assert answer.output is not None
    assert answer.output.de == "Wo ist es?"


def test_an_option_outside_the_syllabus_is_rejected_with_the_line() -> None:
    def check(text: str) -> Check:
        if "Quanten" in text:
            return Check(False, ["Quanten"])
        return Check(True)

    stub = StubModel(
        [
            {
                "de": "Wo ist die Milch?",
                "en": "Where is the milk?",
                "options": ["Quanten, bitte.", "Nein."],
            },
            {
                "de": "Wo ist die Milch?",
                "en": "Where is the milk?",
                "options": ["Die Milch, bitte.", "Nein, danke."],
            },
        ]
    )
    scene = Scene(
        "Supermarkt",
        "Lena",
        "Einkaufen",
        "die Milch",
        storyline="Buy milk.",
        history="Lena: Hallo.",
        uncovered=("die Milch",),
    )
    answer = npc_line(stub, check, scene)
    assert answer.output is not None
    assert answer.output.options == ["Die Milch, bitte.", "Nein, danke."]
    assert "Quanten" in stub.calls[1][-1]["content"]


def test_a_scene_with_no_storyline_says_so() -> None:
    stub = StubModel([{"de": "Hallo!", "en": "Hello!", "options": ["Ja.", "Nein."]}])
    npc_line(stub, allow_all, Scene("Berlin", "Lena", "Reisen", "die Milch"))
    assert "No written storyline for this day." in stub.calls[0][1]["content"]


def test_an_empty_history_asks_the_character_to_open_on_the_mission() -> None:
    stub = StubModel([{"de": "Hallo!", "en": "Hello!", "options": ["Hallo!", "Ja."]}])
    scene = Scene("Berlin", "Lena", "Reisen", "", brief="Land at the airport.")
    npc_line(stub, allow_all, scene)
    user = stub.calls[0][1]["content"]
    assert "Land at the airport." in user
    assert "Nothing has been said yet." in user
    assert "No target words for today." in user
