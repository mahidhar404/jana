"""Exam-task generation on a stub model: generated German is used only when it
validates, the bank is stocked only with generated tasks, and a stalled generator
stops the prefetch instead of filling the bank with templates."""

from __future__ import annotations

import sqlite3
import sys
from collections.abc import Iterator

import pytest

from agent.stub import StubModel
from backend import bank, prefetch, teile
from backend.db import connect, init_db

ADS = {
    "ads": [{"key": "a", "text": "Der Hund ist hier."}],
    "situations": [{"text": "Der Hund ist hier.", "answer": "a"}],
    "en": "a dog",
}


@pytest.fixture
def conn() -> Iterator[sqlite3.Connection]:
    conn = connect(":memory:")
    init_db(conn)
    conn.execute(
        """INSERT INTO item (lemma, pos, gender, sense_gloss_en, cefr_level, source)
           VALUES ('Hund', 'noun', 'der', 'dog', 'A1', 'test')"""
    )
    conn.commit()
    yield conn
    conn.close()


@pytest.mark.parametrize("slot", sorted(teile.BUILDERS))
def test_every_teil_has_a_template_when_the_model_is_down(conn, slot) -> None:
    task = teile.BUILDERS[slot](conn, None)
    assert task.provenance == "template"
    assert task.body
    assert task.instruction_de


def test_generated_german_that_validates_is_used(conn, stub_model: StubModel) -> None:
    stub_model.replies.append(ADS)
    task = teile.lesen_teil3(conn)
    assert task.provenance == "stub"
    assert task.body["ads"][0]["text"] == "Der Hund ist hier."


def test_generated_german_outside_the_syllabus_is_never_shown(conn, stub_model) -> None:
    beyond = {**ADS, "ads": [{"key": "a", "text": "Der Hund philosophiert unaufhörlich."}]}
    stub_model.replies.extend([beyond] * 3)
    task = teile.lesen_teil3(conn)
    assert task.provenance == "template"
    assert "philosophiert" not in str(task.body)


def other_ads() -> dict:
    return {**ADS, "en": "another dog"}


def test_stock_fills_the_bank_and_build_serves_from_it(conn, stub_model) -> None:
    stub_model.replies.extend([ADS, other_ads()])
    assert teile.stock(conn, "lesen", 3, want=2) == 2
    calls = len(stub_model.calls)
    served = teile.build(conn, "lesen", 3)
    assert served is not None
    assert served["exercise_id"]
    assert len(stub_model.calls) == calls
    assert bank.count(conn, "lesen", 3) == 1


def test_stock_stops_when_the_generator_repeats_itself(conn, stub_model) -> None:
    stub_model.replies.extend([ADS] * 5)
    assert teile.stock(conn, "lesen", 3, want=4) == 1


def test_stock_stops_when_the_generator_returns_templates(conn) -> None:
    assert teile.stock(conn, "lesen", 3, want=4) == 0
    assert bank.count(conn, "lesen", 3) == 0


def test_an_unknown_slot_builds_nothing(conn) -> None:
    assert teile.build(conn, "lesen", 9) is None
    assert teile.stock(conn, "lesen", 9) == 0


def test_prefetch_reports_a_stalled_generator(conn, monkeypatch, capsys) -> None:
    monkeypatch.setattr(prefetch, "connect", lambda: conn)
    monkeypatch.setattr(sys, "argv", ["prefetch", "--want", "1"])
    prefetch.main()
    out = capsys.readouterr().out
    assert out.count("(stalled)") == len(prefetch.SLOTS)
    assert "bank holds 0" in out
