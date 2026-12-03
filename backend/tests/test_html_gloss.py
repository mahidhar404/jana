"""The glossary parser, run on a small answer key written the way the corpus writes them."""

from __future__ import annotations

import sys
import unicodedata
from pathlib import Path

import pytest

from backend.db import connect
from backend.ingest import html_gloss

# One pair per block, as in the course's answer keys, including the A2 key's reversed
# pairs, a duplicate, a sentence and a line that is no pair at all.
ANSWER_KEY = """
<html><head><style>p { color: red }</style></head><body>
<p>der Job - job</p><p><br></p>
<p>topic - das Thema</p>
<p>to live - wohnen</p>
<p>arbeiten - to work</p>
<p>jung &ndash; young</p>
<p>der Job - job</p>
<p>Das ist ein sehr langer Satz - a sentence</p>
<p>Vokabeln Kapitel 3</p>
</body></html>
"""


@pytest.fixture
def corpus(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    # macOS stores file names decomposed; the finder must still match them.
    name = unicodedata.normalize("NFD", "003 Lösungen.html")
    folder = tmp_path / "german-a1-goethe" / "Vokabeln"
    folder.mkdir(parents=True)
    (folder / name).write_text(ANSWER_KEY, encoding="utf-8")
    (folder / "notes.html").write_text("<p>der Tisch - table</p>", encoding="utf-8")
    monkeypatch.setattr(html_gloss, "CORPUS_ROOT", tmp_path)
    return folder / name


def test_finds_answer_keys_by_their_decomposed_name(corpus: Path) -> None:
    assert html_gloss.find_files() == [corpus]


def test_parses_pairs_in_either_direction(corpus: Path) -> None:
    rows = {row["lemma"]: row for row in html_gloss.parse(corpus)}

    assert set(rows) == {"Job", "Thema", "wohnen", "arbeiten", "jung"}
    assert (rows["Job"]["gender"], rows["Job"]["pos"]) == ("der", "noun")
    assert (rows["Thema"]["gender"], rows["Thema"]["sense_gloss_en"]) == ("das", "topic")
    assert (rows["wohnen"]["pos"], rows["wohnen"]["sense_gloss_en"]) == ("verb", "to live")
    assert rows["arbeiten"]["pos"] == "verb"
    assert (rows["jung"]["pos"], rows["jung"]["gender"]) == ("other", None)


def test_loads_once_with_the_level_taken_from_the_path(
    corpus: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("JANA_DB", str(tmp_path / "gloss.db"))
    monkeypatch.setattr(sys, "argv", ["html_gloss"])

    html_gloss.main()
    html_gloss.main()

    conn = connect()
    levels = {row["cefr_level"] for row in conn.execute("SELECT cefr_level FROM item")}
    count = conn.execute("SELECT COUNT(*) FROM item").fetchone()[0]
    conn.close()
    assert (count, levels) == (5, {"A1"})


def test_dry_run_writes_nothing(
    corpus: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    monkeypatch.setenv("JANA_DB", str(tmp_path / "dry.db"))
    monkeypatch.setattr(sys, "argv", ["html_gloss", "--dry-run"])

    html_gloss.main()

    assert "5 pairs from 1 files (2 gendered nouns, 2 verbs)" in capsys.readouterr().out
    assert not (tmp_path / "dry.db").exists()


def test_no_answer_keys_is_an_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(html_gloss, "CORPUS_ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["html_gloss"])
    with pytest.raises(SystemExit, match="no glossary HTML"):
        html_gloss.main()
