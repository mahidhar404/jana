"""The story workshop: what the checks refuse, when a challenger replaces the
champion, and that every draft is kept."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from agent.stub import StubModel
from backend import db, store, storyline, storyplan
from backend.agent_service import DayPlan
from backend.tests import story_fixtures

WORDS = ("hallo", "brauchen", "hilfe", "suchen", "ja", "bitte", "was", "brot", "sie")


def verdict(score: int) -> dict:
    criterion = {"score": score, "reason": "because"}
    return {name: criterion for name in storyline.RUBRIC} | {"fix_en": "More stakes."}


@pytest.fixture
def conn(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> sqlite3.Connection:
    store.put(
        "words",
        [
            store.Record(
                "word:1",
                "Brot — bread",
                {"sql_id": 1, "lemma": "Brot", "gender": "das", "gloss_en": "bread", "cefr": "A1"},
            )
        ],
    )
    store.put("lexicon", [store.Record(f"form:{w}", w, {"cefr": "A1"}) for w in WORDS])
    story_fixtures.write_bible()
    monkeypatch.setenv("JANA_DB", str(tmp_path / "r.db"))
    return db.connect()


def test_checks_refuse_hard_german_and_strangers(conn) -> None:
    shop = storyline.Workshop(conn)
    good = DayPlan.model_validate(story_fixtures.plan(3))
    checks = storyline.check_day(good, [], shop.allowed(), {"lena"})
    assert checks.eligible

    # The opening never says Zug: a day that teaches none of its words is refused.
    checks = storyline.check_day(good, [{"lemma": "der Zug"}], shop.allowed(), {"lena"})
    assert checks.target_coverage == 0.0
    assert not checks.eligible
    assert any("Not yet used: ['der Zug']" in p for p in checks.problems)

    hard = story_fixtures.plan(3)
    hard["opening"][0]["de"] = "Die Eisenbahnverkehrsordnung verbietet Schwarzfahren."
    hard["npc_id"] = "boris"
    checks = storyline.check_day(DayPlan.model_validate(hard), [], shop.allowed(), {"lena"})
    assert not checks.german_ok
    assert not checks.cast_ok
    assert any("boris" in p for p in checks.problems)

    titled = story_fixtures.plan(3)
    titled["title_de"] = "Die Eisenbahnverkehrsordnung"
    checks = storyline.check_day(DayPlan.model_validate(titled), [], shop.allowed(), {"lena"})
    assert not checks.german_ok
    assert any("title" in p for p in checks.problems)


def test_a_cast_name_is_german_the_check_accepts(conn) -> None:
    shop = storyline.Workshop(conn)
    assert storyline.lexicon.check("Lena sucht Brot.", shop.allowed()).ok


def test_target_words_count_in_any_form() -> None:
    assert storyline.lemma_used("das Brot", "Zwei Brote, bitte.")
    # Brötchen is its own lemma. A diminutive must not satisfy the day's target.
    assert not storyline.lemma_used("das Brot", "Zwei Brötchen, bitte.")
    assert not storyline.lemma_used("der Zug", "Hallo!")


def test_the_gate() -> None:
    assert storyline.replaces(0.60, 0.70, wins=2, eligible=True)  # preferred both ways
    assert storyline.replaces(0.73, 0.70, wins=1, eligible=True)  # split, clearly higher
    assert not storyline.replaces(0.71, 0.70, wins=1, eligible=True)  # split, within margin
    assert not storyline.replaces(0.90, 0.70, wins=0, eligible=True)  # lost both ways
    assert not storyline.replaces(0.90, 0.70, wins=2, eligible=False)  # failed the checks


def test_a_first_draft_is_written_judged_and_kept(conn, stub_model: StubModel) -> None:
    hard = story_fixtures.plan(3)
    hard["opening"][0]["de"] = "Die Eisenbahnverkehrsordnung verbietet das."
    good = {k: v for k, v in story_fixtures.plan(3).items() if not k.startswith("_")}
    hard = {k: v for k, v in hard.items() if not k.startswith("_")}
    stub_model.tool_replies = [
        [("recall_story", {"query": "Lena"})],
        [("submit", hard)],
        [("submit", good)],
    ]
    stub_model.replies = [verdict(4)]

    result = storyline.Workshop(conn).write_day(3)

    assert result["outcome"] == "champion"
    saved = storyplan.day_plan(3)
    assert saved is not None
    assert saved["_version"] == 1
    assert saved["_score"] == result["score"]
    assert saved["_fix"] == "More stakes."
    # The refusal named the word the learner does not know.
    refusals = [m["content"] for m in stub_model.tool_calls[2] if m["role"] == "tool"]
    assert any("Eisenbahnverkehrsordnung" in r for r in refusals)
    runs = store.get("story_runs", where={"day": 3})
    assert [r["metadata"]["outcome"] for r in runs] == ["champion"]


def test_a_challenger_must_win_to_replace_the_champion(conn, stub_model: StubModel) -> None:
    story_fixtures.write_day(3, score=0.95)
    good = {
        k: v for k, v in story_fixtures.plan(3, title_en="Better").items() if not k.startswith("_")
    }

    stub_model.tool_replies = [[("submit", good)]]
    stub_model.replies = [
        verdict(3),
        {"better": "A", "reason": "x"},
        {"better": "B", "reason": "x"},
    ]
    lost = storyline.Workshop(conn).write_day(3, revise=True)
    assert lost["outcome"] == "kept the champion"
    assert (storyplan.day_plan(3) or {})["title_en"] == "The supermarket"

    stub_model.tool_replies = [[("submit", good)]]
    stub_model.replies = [
        verdict(3),
        {"better": "B", "reason": "x"},
        {"better": "A", "reason": "x"},
    ]
    won = storyline.Workshop(conn).write_day(3, revise=True)
    assert won["outcome"] == "champion"
    assert (storyplan.day_plan(3) or {})["title_en"] == "Better"
    assert (storyplan.day_plan(3) or {})["_version"] == 2
    # Both drafts are kept, the loser too.
    assert len(store.get("story_runs", where={"day": 3})) == 2


def test_an_existing_day_is_not_rewritten_by_build(conn, stub_model: StubModel) -> None:
    story_fixtures.write_day(4)
    assert storyline.Workshop(conn).write_day(4)["outcome"] == "exists"
    assert stub_model.tool_calls == []


def test_a_bible_with_dangling_ids_is_refused() -> None:
    book = storyline.StoryBible.model_validate(story_fixtures.bible())
    assert storyline.bible_problems(book) == ""
    broken = story_fixtures.bible()
    broken["days"][4]["cast_ids"] = ["nobody"]
    broken["days"] = broken["days"][:59]
    problems = storyline.bible_problems(storyline.StoryBible.model_validate(broken))
    assert "exactly 1 to 60" in problems
    assert "nobody" in problems


def test_the_bible_is_written_with_its_cast_and_places(conn, stub_model: StubModel) -> None:
    store.collection("story").delete(ids=["bible"])
    stub_model.replies = [story_fixtures.bible()]
    shop = storyline.Workshop(conn)
    shop.book = None
    shop.write_bible()
    assert storyplan.cast()["lena"]["name"] == "Lena"
    assert store.get("story", ids=["place:ber"])[0]["metadata"]["name"] == "Flughafen BER"
    assert "Act 6, The wedding (days 51-60)" in stub_model.calls[0][0]["content"]


def test_the_report_names_the_weakest_days(conn) -> None:
    story_fixtures.write_day(1, score=0.9)
    story_fixtures.write_day(2, score=0.4)
    report = storyline.report()
    assert report["days_written"] == 2
    assert report["weakest_days"][0] == 2


def test_the_export_is_the_whole_story_in_order(conn, tmp_path: Path) -> None:
    story_fixtures.write_day(2)
    text = storyline.export(tmp_path / "story.md").read_text()
    assert "**Lena** (lena)" in text
    assert text.index("### Day 1: not written yet") < text.index("### Day 2: Der Supermarkt")
    assert "Hallo! Brauchen Sie Hilfe?" in text
