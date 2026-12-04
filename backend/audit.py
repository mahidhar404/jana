"""Checks on the learner's real database that a test cannot make.

Tests run on a temporary database, so they cannot see model-authored German that
slipped into `item`, or a gloss where the model echoed German instead of translating.
This reads whatever database `JANA_DB` names, changes nothing, and exits non-zero when
it finds either.

    uv run python -m backend.audit
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass

from backend.db import connect

# Sources that mean a model wrote the item. The learner studies only German a human
# wrote; a model's German is checked and shown, never made into an item.
MODEL_SOURCES = ("deepseek", "gemma", "ollama", "claude", "openrouter")
# A gloss containing German letters is the model echoing the word, not translating it.
GERMAN_LETTERS = "*[äöüßÄÖÜ]*"
SHOWN = 5


@dataclass(frozen=True)
class Finding:
    check: str
    lemmas: list[str]


# Each check: its name, a query for the items that fail it, and the query's parameters.
CHECKS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "items without a source",
        "SELECT lemma FROM item WHERE source IS NULL OR source = ''",
        (),
    ),
    (
        "items written by a model",
        """SELECT lemma FROM item WHERE EXISTS
           (SELECT 1 FROM json_each(?) WHERE item.source LIKE '%' || value || '%')""",
        (json.dumps(MODEL_SOURCES),),
    ),
    (
        "generated glosses with German letters",
        "SELECT lemma FROM item WHERE gloss_source IS NOT NULL AND sense_gloss_en GLOB ?",
        (GERMAN_LETTERS,),
    ),
)


def audit(conn: sqlite3.Connection) -> list[Finding]:
    """Every check that failed, with the items that failed it."""
    findings = []
    for check, query, parameters in CHECKS:
        lemmas = [row[0] for row in conn.execute(query, parameters)]
        if lemmas:
            findings.append(Finding(check, lemmas))
    return findings


def main() -> None:
    conn = connect()
    findings = audit(conn)
    conn.close()
    for finding in findings:
        shown = ", ".join(finding.lemmas[:SHOWN])
        print(f"{finding.check}: {len(finding.lemmas)} ({shown})")
    if findings:
        raise SystemExit(1)
    print("clean")


if __name__ == "__main__":
    main()
