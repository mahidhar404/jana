"""The backend's side of every model call: German is checked, failures are honest."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from agent import trace
from agent.stub import StubModel
from backend import agent_service, explain, modules, store, story
from backend.db import connect, init_db


@pytest.fixture
def conn(tmp_path, monkeypatch) -> Iterator:
    monkeypatch.setenv("JANA_DB", str(tmp_path / "jana.db"))
    db = connect(str(tmp_path / "jana.db"))
    init_db(db)
    yield db
    db.close()


def test_a_failed_correction_never_says_the_sentence_is_right(stub_model: StubModel) -> None:
    result = explain.correct("Ich habe ein Hund.")
    assert result["has_error"] is None
    assert "correction unavailable" in result["error"]


def test_a_correction_comes_back_in_the_taxonomy(stub_model: StubModel) -> None:
    stub_model.replies.append(
        {
            "has_error": True,
            "errors": [
                {
                    "span": "ein",
                    "correction": "einen",
                    "rule_id": "ART_ACC_MASC",
                    "explanation": "Hund is masculine; haben takes the accusative.",
                }
            ],
            "corrected_sentence": "Ich habe einen Hund.",
        }
    )
    result = explain.correct("Ich habe ein Hund.")
    assert result["corrected_sentence"] == "Ich habe einen Hund."
    assert result["errors"][0]["rule_id"] == "ART_ACC_MASC"
    assert "ART_ACC_MASC" in stub_model.calls[0][0]["content"]


def test_unchecked_german_from_the_learner_is_not_marked_validated(conn) -> None:
    turn = story._check_learner(conn, "Ich habe ein Hund.")
    assert not turn.validated
    assert turn.correction == "Could not check this sentence."


def test_the_npc_falls_back_to_a_safe_line_when_generation_fails(conn) -> None:
    day = story.open_day(conn)
    assert day.turns[0].de == "Entschuldigung, wie bitte?"
    assert day.turns[0].provenance == "template"


def test_an_npc_line_full_of_invented_names_is_not_shown(conn, stub_model: StubModel) -> None:
    stub_model.replies.append(
        {
            "de": "Ich und Mahidhar und Eisenbahnverkehrsordnung.",
            "en": "Me and two names that are not in the cast.",
        }
    )
    day = story.open_day(conn)
    assert day.turns[0].de == "Entschuldigung, wie bitte?"
    assert day.turns[0].provenance == "template"


def test_generated_german_reaches_the_story_with_its_provenance(conn, stub_model) -> None:
    stub_model.replies.append({"de": "Guten Morgen!", "en": "Good morning!"})
    day = story.open_day(conn)
    assert day.turns[0].de == "Guten Morgen!"
    assert day.turns[0].provenance == "stub"


def test_a_grader_failure_is_reported_not_scored(conn, stub_model: StubModel) -> None:
    result = modules.grade_schreiben(conn, "Ich bin müde.", 1)
    assert "grading unavailable" in result["error"]
    assert "total" not in result


def test_a_grade_is_totalled_from_the_four_criteria(conn, stub_model: StubModel) -> None:
    stub_model.replies.append(
        {
            "erfuellung": 4,
            "kohaerenz": 3,
            "wortschatz": 3,
            "strukturen": 2,
            "corrections": [],
            "feedback": "Gut.",
            "better_version": "Ich bin müde.",
        }
    )
    result = modules.grade_schreiben(conn, "Ich bin müde.", 1)
    assert (result["total"], result["max"]) == (12, 20)


def test_use_routes_every_task_to_the_given_client(stub_model: StubModel) -> None:
    assert agent_service.authoring() is stub_model


def test_a_stubbed_workshop_does_not_record_tool_rounds(stub_model: StubModel) -> None:
    agent_service.write_day("Day brief", [], lambda _payload: None)
    assert stub_model.tool_calls
    assert store.counts()["model_calls"] == 0


def test_write_day_tool_rounds_are_appended_to_model_calls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The story CLI never calls authoring(), so the tool client must record."""
    agent_service.use(None)
    trace.set_recorder(None)
    stub = StubModel()
    monkeypatch.setattr(agent_service.models, "load_dotenv", lambda: None)
    monkeypatch.setattr(agent_service.models, "client_for", lambda _name: stub)

    run = agent_service.write_day("Day 6 brief", [], lambda _payload: None)

    assert run.error == "no reply queued"
    assert store.counts()["model_calls"] == 1
    metadatas = store.collection("model_calls").get(include=["metadatas"])["metadatas"]
    assert metadatas
    meta = metadatas[0]
    assert meta is not None
    assert meta["task"] == "DayPlan"
    assert meta["prompt"] == "Day 6 brief"
    assert meta["provider"] == "stub"
