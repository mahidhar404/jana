"""The eval command line end to end, on a stub model and a temporary directory."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

import evals.__main__ as cli
from agent.stub import StubModel
from evals import bakeoff
from evals.tests.test_evals import CLEAN, ERROR, no_error, right_fix, write_cases


@pytest.fixture
def workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    write_cases(tmp_path, ERROR, CLEAN)
    monkeypatch.setattr(cli.case_files, "CASES", tmp_path)
    monkeypatch.setattr(cli, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(cli, "BASELINES", tmp_path / "baselines")
    monkeypatch.setattr(cli.models, "load_dotenv", lambda: None)
    return tmp_path


def invoke(monkeypatch: pytest.MonkeyPatch, *argv: str) -> int:
    monkeypatch.setattr(sys, "argv", ["evals", *argv])
    return cli.main()


def run_once(workspace: Path, monkeypatch: pytest.MonkeyPatch, replies: list) -> Path:
    stub = StubModel(replies, name="stub:model")
    monkeypatch.setattr(cli.models, "client_for", lambda provider, name: stub)
    assert invoke(monkeypatch, "run", "--model", "gemma", "--k", "1", "--cases", "cases.jsonl") == 0
    (written,) = (workspace / "runs").glob("*.json")
    return written


def committed(run: Path, dirty: bool = False) -> None:
    """Mark a run as measured on a clean or a dirty tree, whatever the real tree is."""
    record = json.loads(run.read_text())
    record["meta"]["commit"]["dirty"] = dirty
    run.write_text(json.dumps(record))


def test_a_run_on_uncommitted_code_cannot_become_the_baseline(
    workspace: Path, monkeypatch, capsys
) -> None:
    run = run_once(workspace, monkeypatch, [right_fix(), no_error(CLEAN["input"])])
    committed(run, dirty=True)
    assert invoke(monkeypatch, "baseline", str(run)) == 1
    assert "refused" in capsys.readouterr().out
    assert not (workspace / "baselines").exists()


def test_a_run_on_a_different_instruction_cannot_become_the_baseline(
    workspace: Path, monkeypatch, capsys
) -> None:
    run = run_once(workspace, monkeypatch, [right_fix(), no_error(CLEAN["input"])])
    committed(run)
    record = json.loads(run.read_text())
    record["meta"]["instruction"]["sha"] = "0" * 12
    run.write_text(json.dumps(record))
    assert invoke(monkeypatch, "baseline", str(run)) == 1
    assert "instruction" in capsys.readouterr().out
    assert not (workspace / "baselines").exists()


def test_check_reports_every_case_file(workspace: Path, monkeypatch, capsys) -> None:
    assert invoke(monkeypatch, "check") == 0
    assert "cases.jsonl: 2 cases, 2 verified" in capsys.readouterr().out


def test_a_run_writes_json_and_markdown(workspace: Path, monkeypatch) -> None:
    written = run_once(workspace, monkeypatch, [right_fix(), no_error(CLEAN["input"])])
    record = json.loads(written.read_text())
    assert record["meta"]["model"] == "stub:model"
    assert record["verified"]["pass_rate"] == 1.0
    assert written.with_suffix(".md").exists()


def test_only_filters_cases_by_id_prefix(workspace: Path, monkeypatch) -> None:
    stub = StubModel([right_fix()])
    monkeypatch.setattr(cli.models, "client_for", lambda provider, name: stub)
    invoke(
        monkeypatch, "run", "--model", "gemma", "--k", "1", "--cases", "cases.jsonl", "--only", "e"
    )
    assert len(stub.calls) == 1


def test_the_gate_passes_a_run_against_itself_and_fails_a_regression(
    workspace: Path, monkeypatch, capsys
) -> None:
    good = run_once(workspace, monkeypatch, [right_fix(), no_error(CLEAN["input"])])
    committed(good)
    assert invoke(monkeypatch, "baseline", str(good)) == 0
    assert invoke(monkeypatch, "gate", str(good)) == 0
    good.unlink()
    good.with_suffix(".md").unlink()
    bad = run_once(workspace, monkeypatch, [no_error(ERROR["input"]), no_error(CLEAN["input"])])
    assert invoke(monkeypatch, "gate", str(bad)) == 1


def test_the_gate_refuses_a_model_with_no_baseline(workspace: Path, monkeypatch, capsys) -> None:
    run = run_once(workspace, monkeypatch, [right_fix(), no_error(CLEAN["input"])])
    assert invoke(monkeypatch, "gate", str(run)) == 1
    assert "no baseline" in capsys.readouterr().out


def test_a_missing_baseline_names_the_committed_files(workspace: Path, monkeypatch, capsys) -> None:
    run = run_once(workspace, monkeypatch, [right_fix(), no_error(CLEAN["input"])])
    baselines = workspace / "baselines"
    baselines.mkdir()
    (baselines / "ollama-gemma4-12b-mlx.json").write_text("{}")
    assert invoke(monkeypatch, "gate", str(run)) == 1
    assert "ollama-gemma4-12b-mlx.json" in capsys.readouterr().out


def test_bakeoff_scores_syllabus_conformance() -> None:
    allowed = frozenset({"ich", "fahre", "mit", "dem", "bus"})
    replies = [{"de": "Ich fahre mit dem Bus."}, {"de": "Ich gönne mir eine Kreuzfahrt."}]
    replies += ["not json"] * (len(bakeoff.PROMPTS) - 2)
    result = bakeoff.score(StubModel(replies), allowed, repeats=1)
    assert result["n"] == len(bakeoff.PROMPTS)
    assert result["in_syllabus"] == 1
    assert result["failures"][0]["outside_syllabus"]
    assert result["failures"][1]["error"] == "no JSON object in the reply"
