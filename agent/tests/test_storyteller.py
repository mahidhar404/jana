"""The story agent's loop: it may research, it is told why a submission failed, and
it stops at the first accepted one or when it runs out of rounds."""

from __future__ import annotations

from pydantic import BaseModel

from agent import storyteller, trace
from agent.stub import StubModel


class Note(BaseModel):
    text: str


def job(validate: storyteller.Validator | None = None) -> storyteller.Assignment[Note]:
    return storyteller.Assignment("system", "brief", Note, validate)


def lookup_tool(seen: list[str]) -> storyteller.Tool:
    def run(args: dict) -> list[str]:
        seen.append(args["query"])
        return ["der Bahnhof (station)"]

    params = {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}
    return storyteller.Tool("lookup", "Look something up.", params, run)


def test_it_researches_then_submits_and_stops() -> None:
    seen: list[str] = []
    stub = StubModel(
        tool_replies=[[("lookup", {"query": "station"})], [("submit", {"text": "Am Bahnhof."})]]
    )
    run = storyteller.run(stub, job(), [lookup_tool(seen)])
    assert run.output == Note(text="Am Bahnhof.")
    assert seen == ["station"]
    assert [c["tool"] for c in run.calls] == ["lookup", "submit"]
    # The tool's answer went back to the model before it submitted.
    tool_messages = [m for m in stub.tool_calls[1] if m["role"] == "tool"]
    assert "Bahnhof" in tool_messages[0]["content"]


def test_each_round_records_whether_the_submission_was_accepted() -> None:
    seen: list[dict] = []
    trace.set_recorder(seen.append)
    stub = StubModel(
        tool_replies=[
            [("lookup", {"query": "station"})],
            [("submit", {"text": "Die Eisenbahnverkehrsordnung."})],
            [("submit", {"text": "Der Zug."})],
        ]
    )

    def validate(note: Note) -> str | None:
        return "too hard" if "Eisenbahn" in note.text else None

    run = storyteller.run(stub, job(validate), [lookup_tool([])])
    assert run.output == Note(text="Der Zug.")
    assert [row["passed"] for row in seen] == [None, False, True]


def test_a_refused_submission_is_explained_and_revised() -> None:
    stub = StubModel(
        tool_replies=[
            [("submit", {"text": "Die Eisenbahnverkehrsordnung."})],
            [("submit", {"text": "Der Zug."})],
        ]
    )

    def validate(note: Note) -> str | None:
        return "too hard: Eisenbahnverkehrsordnung" if "Eisenbahn" in note.text else None

    run = storyteller.run(stub, job(validate), [])
    assert run.output == Note(text="Der Zug.")
    refusal = [m for m in stub.tool_calls[1] if m["role"] == "tool"][0]["content"]
    assert "too hard: Eisenbahnverkehrsordnung" in refusal


def test_a_wrong_shape_is_refused_with_the_reason() -> None:
    stub = StubModel(tool_replies=[[("submit", {"words": "x"})], [("submit", {"text": "ok"})]])
    run = storyteller.run(stub, job(), [])
    assert run.output == Note(text="ok")
    assert "shape is wrong" in [m for m in stub.tool_calls[1] if m["role"] == "tool"][0]["content"]


def test_it_gives_up_after_the_last_round() -> None:
    stub = StubModel(tool_replies=["thinking..."] * 3)
    run = storyteller.run(stub, job(), [], max_rounds=3)
    assert run.output is None
    assert run.error == "no accepted submission in 3 rounds"


def test_a_failed_call_ends_the_run_with_its_error() -> None:
    run = storyteller.run(StubModel(), job(), [])
    assert run.output is None
    assert run.error == "no reply queued"


def test_an_unknown_tool_is_named_back_to_the_model() -> None:
    stub = StubModel(tool_replies=[[("search_web", {})], [("submit", {"text": "ok"})]])
    storyteller.run(stub, job(), [])
    reply = [m for m in stub.tool_calls[1] if m["role"] == "tool"][0]["content"]
    assert "no tool called 'search_web'" in reply


def test_research_ends_and_only_submit_is_offered() -> None:
    seen: list[str] = []
    stub = StubModel(
        tool_replies=[
            [("lookup", {"query": "one"})],
            [("lookup", {"query": "two"})],
            [("lookup", {"query": "three"})],
            [("submit", {"text": "Am Bahnhof."})],
        ]
    )
    run = storyteller.run(stub, job(), [lookup_tool(seen)], max_rounds=5, research_rounds=2)
    assert run.output == Note(text="Am Bahnhof.")
    assert stub.tools_offered[:2] == [["lookup", "submit"]] * 2
    assert stub.tools_offered[2:] == [["submit"], ["submit"]]
    # Told once, at the turn, and a research call after it is not run.
    told = [m for m in stub.tool_calls[2] if m["content"] == storyteller.WRITE_NOW]
    assert len(told) == 1
    assert seen == ["one", "two"]


def test_a_refusal_is_kept_in_the_trail_with_the_rounds_left() -> None:
    stub = StubModel(tool_replies=[[("submit", {"text": "x"})], [("submit", {"text": "y"})]])
    run = storyteller.run(stub, job(lambda n: "no" if n.text == "x" else None), [], max_rounds=4)
    first = run.calls[0]
    assert first["accepted"] is False
    assert "Not accepted: no" in first["answer"]
    assert "(3 rounds left.)" in first["answer"]
    assert run.calls[1]["accepted"] is True
