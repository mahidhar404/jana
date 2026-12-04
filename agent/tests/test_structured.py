from dataclasses import dataclass, field

from agent import trace
from agent.models import Generation
from agent.schemas import CorrectionResult, NpcLine, SchreibenGrade, json_schema
from agent.structured import Prompt, ask, ask_german, german_strings, parse
from agent.stub import StubModel


@dataclass
class Check:
    ok: bool
    unknown: list[str] = field(default_factory=list)
    coverage: float = 1.0
    new_words: list[str] = field(default_factory=list)


def allow_all(text: str) -> Check:
    return Check(True)


def test_ask_returns_the_schema_valid_answer() -> None:
    stub = StubModel([{"has_error": False, "errors": [], "corrected_sentence": "Ich bin da."}])
    answer = ask(stub, Prompt("system", "Ich bin da."), CorrectionResult)
    assert answer.ok
    assert answer.output is not None
    assert answer.output.corrected_sentence == "Ich bin da."
    assert answer.provenance == "stub"


def test_a_schema_mismatch_is_a_recorded_failure() -> None:
    answer = ask(StubModel([{"has_error": "maybe"}]), Prompt("system", "x"), CorrectionResult)
    assert not answer.ok
    assert answer.error is not None
    assert answer.error.startswith("schema mismatch")


def test_a_failed_call_is_a_recorded_failure() -> None:
    failed = Generation("", "m", "stub", 5, error="timeout")
    answer = ask(StubModel([failed]), Prompt("system", "x"), CorrectionResult)
    assert not answer.ok
    assert answer.error == "timeout"
    assert answer.provenance == "none"


def test_json_inside_prose_is_still_read() -> None:
    output, error = parse('Sure! {"de": "Hallo", "en": "Hello"} Hope that helps.', NpcLine)
    assert error is None
    assert output is not None
    assert output.de == "Hallo"


def test_german_outside_the_syllabus_is_sent_back_with_the_words() -> None:
    stub = StubModel([{"de": "Die Quantenmechanik", "en": "x"}, {"de": "Hallo", "en": "Hello"}])

    def check(text: str) -> Check:
        return Check(False, ["Quantenmechanik"]) if "Quanten" in text else Check(True)

    answer = ask_german(stub, Prompt("system", "go"), NpcLine, check, lambda o: [o.de])
    assert answer.output is not None
    assert answer.output.de == "Hallo"
    assert answer.attempts == 2
    assert answer.rejected == ["Quantenmechanik"]
    assert "Quantenmechanik" in stub.calls[1][-1]["content"]


def test_german_that_never_passes_is_given_up_on() -> None:
    stub = StubModel([{"de": "Quanten", "en": "x"}] * 3)
    answer = ask_german(stub, Prompt("s", "go"), NpcLine, lambda t: Check(False, ["Quanten"]))
    assert not answer.ok
    assert answer.attempts == 3
    assert answer.error == "German outside the syllabus"


def test_every_german_attempt_is_recorded_including_a_later_success() -> None:
    seen: list[dict] = []
    trace.set_recorder(seen.append)
    stub = StubModel([{"de": "Die Quantenmechanik", "en": "x"}, {"de": "Hallo", "en": "Hello"}])

    def check(text: str) -> Check:
        return Check(False, ["Quantenmechanik"]) if "Quanten" in text else Check(True)

    answer = ask_german(stub, Prompt("system", "go"), NpcLine, check, lambda o: [o.de])
    assert answer.ok
    assert [row["passed"] for row in seen] == [False, True]
    assert [row["attempts"] for row in seen] == [1, 2]
    assert "Quantenmechanik" in seen[0]["error"]


def test_a_syllabus_rejection_is_recorded_on_every_attempt() -> None:
    seen: list[dict] = []
    trace.set_recorder(seen.append)
    stub = StubModel([{"de": "Quanten", "en": "x"}] * 3)
    answer = ask_german(stub, Prompt("s", "go"), NpcLine, lambda t: Check(False, ["Quanten"]))
    assert not answer.ok
    assert len(seen) == 3
    assert all(row["passed"] is False for row in seen)


def test_english_fields_are_not_checked_as_german() -> None:
    assert german_strings({"de": "Guten Morgen", "en": "Good morning", "id": "a"}) == [
        "Guten Morgen"
    ]


def test_schemas_are_strict_for_providers_that_enforce_them() -> None:
    schema = json_schema(SchreibenGrade)
    assert schema is not None
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == set(schema["properties"])
    assert "maximum" not in str(schema)
