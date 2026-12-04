"""The append-only event log — the source of truth (arch doc D2).

The log lives in Chroma's `events` collection (since 4 December 2026), where each
fact is also a sentence with a vector, so the tutor can recall "you missed die
Ankunft twice last week" by meaning. `append` writes there first and then mirrors
the row into the read model's `event` table, under the same number.

Everything else in Jana is a projection over this table. The scheduler will be
wrong at first; when it improves the log is replayed and the learner model is
re-derived from day one. That only works if the log records *everything FSRS
will eventually need*, so `attempt` carries an FSRS-shaped grade and a latency
from the very first session, even though Phase 0's projector ignores both.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

from backend import store

# FSRS grade scale, recorded from day 1 so no log migration is needed on Day 3.
AGAIN, HARD, GOOD, EASY = 1, 2, 3, 4

KINDS = {
    "session_started",  # {session_id, date}
    "session_ended",  # {session_id, n_attempts}
    "item_introduced",  # {item_id, modality, rung}
    "exposure",  # {item_id, modality, rung, exercise_id}
    "attempt",  # {item_id, modality, rung, exercise_id, response,
    #  correct, grade, latency_ms}
    "grader_override",  # {attempt_event_id, item_id, machine_correct,
    #  learner_correct, response, reference}
    # Added 4 December 2026, when the log moved to Chroma and the story tables
    # became projections of it (backend/project.py builds them):
    "day_opened",  # {day, date, title, setting, npc, theme, target_ids}
    "story_turn",  # {day, ord, speaker, de, en, learner_input, input_lang,
    #  correction, provenance, validated, item_ids, options}
    "exercise_seen",  # {exercise_id}
}


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def describe(conn: sqlite3.Connection, kind: str, payload: dict[str, Any]) -> str:
    """The event as one English sentence: what gets embedded for recall by meaning."""
    word = ""
    if payload.get("item_id") is not None:
        row = conn.execute(
            "SELECT lemma, gender, sense_gloss_en FROM item WHERE id = ?", (payload["item_id"],)
        ).fetchone()
        if row:
            article = f"{row['gender']} " if row["gender"] else ""
            word = f"{article}{row['lemma']} ({row['sense_gloss_en']})"
    if kind == "attempt":
        verdict = "right" if payload.get("correct") else "wrong"
        said = f', answered "{payload["response"]}"' if payload.get("response") else ""
        return f"{payload.get('task_type', 'drill')} on {word or 'grammar'}: {verdict}{said}"
    if kind == "item_introduced":
        return f"met {word} for the first time"
    if kind == "story_turn":
        who = "he said" if payload.get("speaker") == "learner" else "they said"
        return f"Day {payload.get('day')}, {who}: {payload.get('de')} — {payload.get('en') or ''}"
    if kind == "day_opened":
        return f"Day {payload.get('day')} began: {payload.get('title')} at {payload.get('setting')}"
    return f"{kind} {json.dumps(payload, ensure_ascii=False, sort_keys=True)[:300]}"


def append(
    conn: sqlite3.Connection, kind: str, payload: dict[str, Any], ts: str | None = None
) -> int:
    """Record one fact: in Chroma first, then in the read model. Returns its number."""
    if kind not in KINDS:
        raise ValueError(f"unknown event kind {kind!r}; add it to events.KINDS")
    ts = ts or now()
    seq = store.append_event(kind, payload, describe(conn, kind, payload), ts=ts)
    conn.execute(
        "INSERT INTO event (id, ts, kind, payload_json) VALUES (?, ?, ?, ?)",
        (seq, ts, kind, json.dumps(payload, ensure_ascii=False, sort_keys=True)),
    )
    conn.commit()
    return seq


def replay(
    conn: sqlite3.Connection, kinds: tuple[str, ...] | None = None, since_id: int = 0
) -> Iterator[tuple[int, str, str, dict[str, Any]]]:
    """Yield (id, ts, kind, payload) in log order."""
    sql = "SELECT id, ts, kind, payload_json FROM event WHERE id > ?"
    args: list[Any] = [since_id]
    if kinds:
        sql += f" AND kind IN ({','.join('?' * len(kinds))})"
        args.extend(kinds)
    sql += " ORDER BY id"
    for row in conn.execute(sql, args):
        yield row["id"], row["ts"], row["kind"], json.loads(row["payload_json"])


def count(conn: sqlite3.Connection, kind: str | None = None) -> int:
    if kind:
        return conn.execute("SELECT count(*) FROM event WHERE kind = ?", (kind,)).fetchone()[0]
    return conn.execute("SELECT count(*) FROM event").fetchone()[0]
