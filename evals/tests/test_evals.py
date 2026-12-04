"""The harness on a stub model: measures worked out by hand, failures never hidden."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent.stub import StubModel
from evals import cases as case_files
from evals import gate, report, runner, scoring
from evals.cases import EvalCase

ERROR = {
    "id": "e1",
    "task": "correction",
    "rule_id": "PREP_DAT_FIXED",
    "cefr": "A1",
    "input": "Ich fahre mit der Bus.",
    "has_error": True,
    "expected_corrected": ["Ich fahre mit dem Bus."],
    "expected_span": "der",
    "source": "test",
    "verified": True,
}
CLEAN = {
    "id": "c1",
    "task": "correction",
    "rule_id": "NONE",
    "cefr": "A1",
    "input": "Ich wohne in Berlin.",
    "has_error": False,
    "expected_corrected": ["Ich wohne in Berlin."],
    "source": "test",
    "verified": True,
}


def right_fix() -> dict:
    return {
        "has_error": True,
        "corrected_sentence": "Ich fahre mit dem Bus",
        "errors": [
            {
                "span": "der",
                "correction": "dem",
                "rule_id": "PREP_DAT_FIXED",
                "explanation": "mit takes the dative",
            }
        ],
    }


def no_error(sentence: str) -> dict:
    return {"has_error": False, "errors": [], "corrected_sentence": sentence}


def write_cases(tmp_path: Path, *rows: dict) -> Path:
    path = tmp_path / "cases.jsonl"
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
    return path


def test_the_shipped_case_files_load() -> None:
    for path in case_files.CASES.glob("*.jsonl"):
        assert case_files.load(path)


def test_a_case_with_an_unknown_rule_is_refused() -> None:
    with pytest.raises(ValueError, match="not in the taxonomy"):
        EvalCase.model_validate({**ERROR, "rule_id": "ART_TYPO"})


def test_a_case_that_contradicts_itself_is_refused() -> None:
    with pytest.raises(ValueError, match="disagree"):
        EvalCase.model_validate({**CLEAN, "has_error": True})


def test_final_punctuation_and_spaces_are_ignored_but_capitals_are_not() -> None:
    assert scoring.normalise("Ich  fahre mit dem Bus. ") == "Ich fahre mit dem Bus"
    assert scoring.normalise("ich fahre") != scoring.normalise("Ich fahre")


def test_measures_match_ones_worked_out_by_hand() -> None:
    cases = [EvalCase.model_validate(ERROR), EvalCase.model_validate(CLEAN)]
    # Error case: k=2, one right, one with the wrong rule. Clean case: one right, one
    # false alarm.
    stub = StubModel(
        [
            right_fix(),
            {**right_fix(), "errors": [{**right_fix()["errors"][0], "rule_id": "ART_GENDER"}]},
            no_error("Ich wohne in Berlin."),
            {
                "has_error": True,
                "corrected_sentence": "Ich wohne im Berlin.",
                "errors": [
                    {"span": "in", "correction": "im", "rule_id": "OTHER", "explanation": "x"}
                ],
            },
        ]
    )
    m = scoring.measures(cases, runner.run(cases, stub, k=2))
    assert m["pass_rate"] == 2 / 4
    assert m["pass_all_k"] == 0.0
    assert m["detection_recall"] == 1.0
    assert m["detection_precision"] == 2 / 3
    assert m["false_alarm_rate"] == 1 / 2
    assert m["rule_accuracy"] == 1 / 2
    assert m["schema_validity"] == 1.0


def test_a_broken_reply_counts_as_a_failure() -> None:
    cases = [EvalCase.model_validate(ERROR)]
    m = scoring.measures(cases, runner.run(cases, StubModel(["not json"]), k=1))
    assert m["schema_validity"] == 0.0
    assert m["pass_rate"] == 0.0


def test_the_record_carries_its_metadata_and_every_failure(tmp_path: Path) -> None:
    path = write_cases(tmp_path, ERROR, {**CLEAN, "verified": False})
    cases = case_files.load(path)
    attempts = runner.run(cases, StubModel([right_fix(), "garbage"]), k=1)
    record = report.record(path, cases, attempts, "stub:model", 1)
    assert record["meta"]["cases_sha"] == case_files.file_sha(path)
    assert record["meta"]["instruction"]["name"] == "correction"
    assert record["verified"]["pass_rate"] == 1.0
    assert record["unverified"]["pass_rate"] == 0.0
    assert [f["case"] for f in record["failures"]] == ["c1"]
    assert record["failures"][0]["failed_checks"] == ["schema_valid"]
    rendered = report.markdown(record)
    assert "## Failures (1)" in rendered
    assert "failed schema_valid" in rendered


def test_a_rule_miss_names_only_the_rule_check(tmp_path: Path) -> None:
    path = write_cases(tmp_path, ERROR)
    cases = case_files.load(path)
    wrong_rule = {
        **right_fix(),
        "errors": [{**right_fix()["errors"][0], "rule_id": "ART_GENDER"}],
    }
    record = report.record(path, cases, runner.run(cases, StubModel([wrong_rule]), k=1), "m", 1)
    assert record["failures"][0]["failed_checks"] == ["rule_right"]
    assert "failed rule_right" in report.markdown(record)


def run_record(tmp_path: Path, replies: list) -> dict:
    path = write_cases(tmp_path, ERROR)
    cases = case_files.load(path)
    return report.record(path, cases, runner.run(cases, StubModel(replies), k=1), "m", 1)


def test_the_gate_fails_a_regression_on_verified_cases(tmp_path: Path) -> None:
    good = run_record(tmp_path, [right_fix()])
    bad = run_record(tmp_path, [no_error("Ich fahre mit der Bus.")])
    assert gate.check(good, good).passed
    result = gate.check(bad, good)
    assert result.gated
    assert not result.passed


def test_the_gate_says_when_there_is_nothing_to_gate(tmp_path: Path) -> None:
    path = write_cases(tmp_path, {**ERROR, "verified": False})
    cases = case_files.load(path)
    record = report.record(path, cases, runner.run(cases, StubModel([right_fix()]), k=1), "m", 1)
    result = gate.check(record, record)
    assert result.passed
    assert not result.gated
