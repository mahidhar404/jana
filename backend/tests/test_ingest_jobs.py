"""The offline ingest jobs on a stub model and fake media tools: what they write,
what they refuse to write, and that nothing studied is ever deleted."""

from __future__ import annotations

import sqlite3
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from agent.stub import StubModel
from backend import audio, events, project
from backend.db import connect, init_db
from backend.ingest import __main__ as ingest_main
from backend.ingest import audit_vocab, clips, glosses, lemmas


@pytest.fixture
def conn() -> Iterator[sqlite3.Connection]:
    conn = connect(":memory:")
    init_db(conn)
    yield conn
    conn.close()


def item(conn: sqlite3.Connection, lemma: str, gloss: str, source: str = "test") -> int:
    cursor = conn.execute(
        "INSERT INTO item (lemma, pos, sense_gloss_en, cefr_level, source) "
        "VALUES (?, 'other', ?, 'A1', ?)",
        (lemma, gloss, source),
    )
    conn.commit()
    return int(cursor.lastrowid or 0)


def study(conn: sqlite3.Connection, item_id: int) -> None:
    """Learner history comes from the log, as in the app: an attempt, then a rebuild."""
    events.append(
        conn,
        "attempt",
        {
            "session_id": 1,
            "item_id": item_id,
            "modality": "text",
            "rung": 1,
            "task_type": "test",
            "exercise_id": None,
            "response": "",
            "correct": True,
            "grade": events.GOOD,
            "latency_ms": None,
        },
    )
    project.rebuild(conn)


def run(module, monkeypatch: pytest.MonkeyPatch, conn, *argv: str) -> None:
    monkeypatch.setattr(module, "connect", lambda: conn)
    monkeypatch.setattr(sys, "argv", ["job", *argv])
    module.main()


# ------------------------------------------------------------------- glosses
def test_glosses_write_english_and_refuse_german(conn, stub_model: StubModel) -> None:
    item(conn, "Treppe", "[noun]")
    item(conn, "abbiegen", "[verb]")
    item(conn, "sauer", "[adj]")
    stub_model.replies.append(
        {"Treppe": "staircase", "abbiegen": "abbiegen", "sauer": "sauer / böse"}
    )
    written, merged = glosses.apply(
        conn, glosses.pending(conn), glosses.translate(glosses.pending(conn)), "stub"
    )
    assert (written, merged) == (1, 0)
    assert [r["lemma"] for r in glosses.pending(conn)] == ["abbiegen", "sauer"]


def test_a_gloss_that_exposes_a_duplicate_merges_it_unless_studied(conn) -> None:
    item(conn, "Treppe", "stairs")
    loose = item(conn, "Treppe", "[noun]")
    studied = item(conn, "Handy", "[noun]")
    item(conn, "Handy", "mobile phone")
    study(conn, studied)
    rows = glosses.pending(conn)
    assert glosses.apply(conn, rows, {"Treppe": "stairs", "Handy": "mobile phone"}, "stub") == (
        0,
        1,
    )
    assert conn.execute("SELECT 1 FROM item WHERE id = ?", (loose,)).fetchone() is None
    assert conn.execute("SELECT 1 FROM item WHERE id = ?", (studied,)).fetchone() is not None


def test_the_glosses_job_runs_end_to_end(conn, stub_model, monkeypatch, capsys) -> None:
    item(conn, "Treppe", "[noun]")
    stub_model.replies.extend([{"Treppe": "staircase"}, {"Treppe": "stairs"}])
    run(glosses, monkeypatch, conn, "--dry-run")
    assert "staircase" in capsys.readouterr().out
    run(glosses, monkeypatch, conn)
    assert "1 glossed" in capsys.readouterr().out
    run(glosses, monkeypatch, conn)
    assert "already has an English gloss" in capsys.readouterr().out


# --------------------------------------------------------------- audit_vocab
def test_the_audit_drops_debris_but_never_a_studied_item(
    conn, stub_model, monkeypatch, capsys
) -> None:
    source = audit_vocab.SOURCE
    item(conn, "sauer", "sour", source)
    item(conn, "bachstrasse", "street", source)
    studied = item(conn, "amira", "name", source)
    study(conn, studied)
    verdict = {"sauer": True, "bachstrasse": False, "amira": False}
    stub_model.replies.extend([verdict, verdict])
    run(audit_vocab, monkeypatch, conn, "--dry-run")
    assert len(audit_vocab.harvested(conn)) == 3
    run(audit_vocab, monkeypatch, conn)
    assert audit_vocab.harvested(conn) == ["amira", "sauer"]
    assert "dropped 2" in capsys.readouterr().out


# -------------------------------------------------------------------- lemmas
def test_lemmas_keep_base_forms_with_english_glosses(conn) -> None:
    verdicts = {
        "sowieso": {"base": True, "pos": "adverb", "en": "anyway"},
        "verkaufte": {"base": False, "pos": "verb", "en": "sold"},
        "gemütlich": {"base": True, "pos": "adjective", "en": "gemütlich"},
        "tisch": {"base": True, "pos": "noun", "en": "table"},
        "kaputt": "broken",
    }
    assert lemmas.load(conn, verdicts, "test", "stub") == (1, 3)
    row = conn.execute("SELECT pos, sense_gloss_en FROM item WHERE lemma = 'sowieso'").fetchone()
    assert (row["pos"], row["sense_gloss_en"]) == ("other", "anyway")


def test_the_lemmas_job_classifies_unknown_syllabus_tokens(
    conn, stub_model, monkeypatch, capsys
) -> None:
    for token in ("sowieso", "ab", "und"):
        conn.execute("INSERT INTO syllabus_token (token, source) VALUES (?, 'test')", (token,))
    conn.commit()
    assert lemmas.candidates(conn) == ["sowieso"]
    verdict = {"sowieso": {"base": True, "pos": "adverb", "en": "anyway"}}
    stub_model.replies.extend([verdict, verdict])
    run(lemmas, monkeypatch, conn, "--dry-run")
    assert "keep  sowieso" in capsys.readouterr().out
    run(lemmas, monkeypatch, conn)
    assert "1 new lemmas" in capsys.readouterr().out


# --------------------------------------------------------------------- clips
@pytest.fixture
def media(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Fake ffmpeg and whisper: two segments per source, and the second fails to cut."""
    saved: list[str] = []
    monkeypatch.setattr(audio, "WORK_DIR", tmp_path / "work")
    monkeypatch.setattr(audio, "CLIP_DIR", tmp_path / "clips")
    monkeypatch.setattr(audio, "ready", lambda: {"ffmpeg": True, "whisper": True})
    monkeypatch.setattr(audio, "to_wav", lambda src, dst: dst.write_bytes(b""))
    monkeypatch.setattr(audio, "transcribe", lambda wav, threads: [{}, {}])
    monkeypatch.setattr(
        audio,
        "segments_to_clips",
        lambda segments, source: [audio.Clip(source, 0, 1, "Hallo."), audio.Clip(source, 1, 2, "")],
    )

    def cut(wav: Path, clip: audio.Clip, destination: Path) -> None:
        if not clip.text:
            raise audio.MediaError("ffmpeg: Invalid duration")

    monkeypatch.setattr(audio, "cut", cut)
    monkeypatch.setattr(audio, "save", lambda conn, clip, path: saved.append(clip.source) or 1)
    monkeypatch.setattr(audio, "stats", lambda conn: {"clips": len(saved), "minutes": 0})
    exam = tmp_path / "exam.mp4"
    exam.write_bytes(b"")
    monkeypatch.setattr(clips, "sources_exam", lambda: [exam])
    return saved


def test_clips_cut_each_segment_and_clean_up(conn, media, monkeypatch, capsys) -> None:
    run(clips, monkeypatch, conn, "--exam")
    assert media == ["exam.mp4"]
    assert not audio.WORK_DIR.exists()
    out = capsys.readouterr().out
    assert "skipped exam.mp4 after 1 clips: ffmpeg: Invalid duration" in out
    assert "+   1 clips" in out


def test_clips_skip_a_source_already_done(conn, media) -> None:
    conn.execute(
        "INSERT INTO clip (source, start_s, end_s, text, path, created_at) "
        "VALUES ('exam.mp4', 0, 1, 'Hallo.', 'x.mp3', datetime('now'))"
    )
    assert clips.process(conn, clips.sources_exam()[0], threads=1) == 0


def test_clips_refuse_to_start_without_tools_or_sources(conn, media, monkeypatch) -> None:
    with pytest.raises(SystemExit, match="nothing to do"):
        run(clips, monkeypatch, conn)
    monkeypatch.setattr(audio, "ready", lambda: {"ffmpeg": False, "whisper": True})
    with pytest.raises(SystemExit, match="ffmpeg"):
        run(clips, monkeypatch, conn, "--exam")


def test_course_sources_skip_missing_courses(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(clips, "CORPUS_ROOT", tmp_path)
    assert clips.sources_courses(limit=3) == []


# ------------------------------------------------------------- ingest main
def test_ingest_reports_missing_wortlisten(conn, monkeypatch, tmp_path, capsys) -> None:
    monkeypatch.setattr(ingest_main.html_gloss, "find_files", lambda: [])
    monkeypatch.setattr(ingest_main, "RAW", tmp_path)
    run(ingest_main, monkeypatch, conn)
    out = capsys.readouterr().out
    assert out.count("MISSING") == len(ingest_main.WORTLISTEN)
    assert "0 items" in out
