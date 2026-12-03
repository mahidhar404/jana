"""The audit of the real database, run on a small one with a fault of each kind."""

from __future__ import annotations

import sqlite3

import pytest

from backend import audit
from backend.db import connect, init_db


def database(rows: list[tuple[str, str | None, str, str | None]]) -> sqlite3.Connection:
    conn = connect()
    init_db(conn)
    conn.executemany(
        """INSERT INTO item (lemma, pos, sense_gloss_en, cefr_level, item_type, source,
                             gloss_source)
           VALUES (?, 'noun', ?, 'A1', 'vocab', ?, ?)""",
        [(lemma, gloss, source, gloss_source) for lemma, gloss, source, gloss_source in rows],
    )
    conn.commit()
    return conn


def test_a_clean_database_has_no_findings(capsys: pytest.CaptureFixture) -> None:
    database([("Tisch", "table", "wortliste", None), ("Lampe", "lamp", "wortliste", "gemma")])
    audit.main()
    assert capsys.readouterr().out.strip() == "clean"


def test_each_fault_is_named_with_its_items(capsys: pytest.CaptureFixture) -> None:
    conn = database(
        [
            ("Tisch", "table", "", None),
            ("Stuhl", "chair", "deepseek:deepseek-chat", None),
            ("Tür", "Tür", "wortliste", "gemma"),
        ]
    )
    found = {finding.check: finding.lemmas for finding in audit.audit(conn)}
    assert found == {
        "items without a source": ["Tisch"],
        "items written by a model": ["Stuhl"],
        "generated glosses with German letters": ["Tür"],
    }
    with pytest.raises(SystemExit):
        audit.main()
    assert "items written by a model: 1 (Stuhl)" in capsys.readouterr().out
