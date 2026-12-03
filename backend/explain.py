"""Word-by-word breakdown and grammar explanation.

Two different jobs, deliberately routed differently.

**Literal breakdown** is mostly a dictionary problem, not a language-model
problem. `backend/wordlookup.py` already resolves any inflected form back to its
entry, so the alignment is computed locally, in order, with no model call and no
latency. That matters because the learner will press it on almost every line.

**Grammar explanation** is the opposite: "why dative here?" needs reasoning
about a specific sentence, and there is no lookup table for it. That goes to a
model — but it answers in *English*, which is the safe direction (D4), because
the learner can audit an English explanation and cannot audit German.

The split is the same one that runs through the whole system: anything a table
can answer should never cost a model call.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from backend import agent_service, wordlookup


def literal(conn: sqlite3.Connection, german: str) -> list[dict[str, Any]]:
    """Word-for-word alignment. Pure lookup — no model, no network."""
    return wordlookup.annotate(conn, german)


def grammar(german: str) -> dict[str, Any]:
    answer = agent_service.explain_grammar(german)
    if answer.output is None:
        return {
            "error": f"explanation unavailable: {answer.error}",
            "summary": "",
            "points": [],
            "word_order": "",
        }
    return {**answer.output.model_dump(), "provenance": answer.provenance}


def correct(german: str) -> dict[str, Any]:
    """Check what the learner produced. Runs on every turn he writes German.

    A failed check says so. It never reports the sentence as correct, because a
    beginner told a wrong sentence is right learns the error.
    """
    if not german.strip():
        return {"has_error": False, "errors": [], "corrected_sentence": "", "provenance": "none"}
    answer = agent_service.correct(german)
    if answer.output is None:
        return {
            "has_error": None,
            "errors": [],
            "corrected_sentence": german,
            "provenance": "none",
            "error": f"correction unavailable: {answer.error}",
        }
    return {**answer.output.model_dump(), "provenance": answer.provenance}
