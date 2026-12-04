"""The exercise bank: every question ever generated, kept.

Why this exists
---------------
Until now every call to /api/teil generated a fresh task, showed it once, and
threw it away. Three things were lost each time:

  * **The question itself.** A Lesen Teil 3 that took four seconds and a remote
    call to build is gone the moment the page changes. There is no way to revisit
    the one he got wrong, and no way to build a mock exam out of material he has
    already been graded on.
  * **The money and the wait.** Regenerating an equivalent task is a paid call
    and a multi-second pause on a screen that should feel instant. D5 said
    precompute and serve from cache; this is the cache that was missing.
  * **The evidence.** Which formats produce bad German, which prompts drift,
    which model was serving when quality dipped — none of that is answerable if
    the artefacts are discarded.

So every generated task is written to Chroma's `exercises` collection (with a
vector, so it can be found by meaning), mirrored into the read model, and reused.
Retrieval prefers what he has not seen; only when the bank is
exhausted for a (module, Teil, day) does it generate something new.

The bank is content, not learner state — the same distinction as `sentence`. His
*attempts* at these exercises are events, and they reference `exercise_id`, so
replaying the log can still say exactly which question he was looking at.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from backend import agent_service, events, project, store

# How many unseen exercises to keep per slot before the generator stops adding.
TARGET_PER_SLOT = 8


def save(
    conn: sqlite3.Connection,
    task: dict[str, Any],
    item_ids: list[int] | None = None,
    grammar_point_id: int | None = None,
) -> int:
    """Persist a generated task and return its id. Idempotent on identical bodies."""
    body = json.dumps(task.get("body", {}), ensure_ascii=False, sort_keys=True)
    modul = task.get("modul") or task.get("exam_module") or "unknown"
    teil = task.get("teil")

    existing = conn.execute(
        "SELECT id FROM exercise WHERE exam_module = ? AND coalesce(teil,-1) = ? AND body_json = ?",
        (modul, teil if teil is not None else -1, body),
    ).fetchone()
    if existing:
        return int(existing["id"])

    exercise_id = conn.execute("SELECT coalesce(max(id), 0) + 1 FROM exercise").fetchone()[0]
    row = {
        "sql_id": exercise_id,
        "item_ids": json.dumps(item_ids or []),
        "module": modul,
        "task_type": f"{modul}_teil{teil}" if teil else modul,
        "prompt": task.get("instruction_de", ""),
        "reference_answer": "",
        "source": "generated",
        "generated_by": task.get("provenance", "unknown"),
        "validated": bool(task.get("validated")),
        "body": body,
        "teil": teil,
        "day": task.get("day"),
        "grammar_point_id": grammar_point_id,
        "created_at": events.now(),
    }
    # Chroma first: the read model row below is rebuilt from this record at the
    # next start, so a crash in between loses nothing.
    german = " ".join(agent_service.german_strings(task.get("body", {})))[:2000]
    store.put(
        "exercises",
        [
            store.Record(
                f"exercise:{exercise_id}", f"{modul} Teil {teil}: {german or body[:2000]}", row
            )
        ],
    )
    conn.execute(
        """INSERT INTO exercise
               (id, item_ids, exam_module, task_type, prompt, reference_answer,
                distractors_json, source, generated_by, validated,
                body_json, teil, day_number, grammar_point_id, created_at,
                seen_count)
           VALUES (?, ?, ?, ?, ?, '', NULL, 'generated', ?, ?, ?, ?, ?, ?, ?, 0)""",
        (
            exercise_id,
            row["item_ids"],
            modul,
            row["task_type"],
            row["prompt"],
            row["generated_by"],
            int(row["validated"]),
            body,
            teil,
            row["day"],
            grammar_point_id,
            row["created_at"],
        ),
    )
    conn.commit()
    return exercise_id


def unseen(
    conn: sqlite3.Connection, modul: str, teil: int | None, day: int | None = None
) -> dict[str, Any] | None:
    """An exercise he has not been shown, preferring today's story if there is one."""
    rows = conn.execute(
        """SELECT * FROM exercise
           WHERE exam_module = ? AND coalesce(teil,-1) = ?
           ORDER BY (day_number IS NOT ? ), seen_count, id""",
        (modul, teil if teil is not None else -1, day),
    ).fetchall()
    for row in rows:
        if (row["seen_count"] or 0) == 0:
            return _revive(row)
    return None


def unseen_for_point(conn: sqlite3.Connection, point_id: int) -> dict[str, Any] | None:
    """A grammar exercise for this point that he has not been shown."""
    row = conn.execute(
        """SELECT * FROM exercise
           WHERE grammar_point_id = ? AND coalesce(seen_count,0) = 0
           ORDER BY id LIMIT 1""",
        (point_id,),
    ).fetchone()
    return _revive(row) if row else None


def count(conn: sqlite3.Connection, modul: str, teil: int | None, unseen_only: bool = True) -> int:
    return conn.execute(
        """SELECT count(*) FROM exercise
           WHERE exam_module = ? AND coalesce(teil,-1) = ?
             AND (? = 0 OR coalesce(seen_count,0) = 0)""",
        (modul, teil if teil is not None else -1, int(unseen_only)),
    ).fetchone()[0]


def get(conn: sqlite3.Connection, exercise_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM exercise WHERE id = ?", (exercise_id,)).fetchone()
    return _revive(row) if row else None


def mark_seen(conn: sqlite3.Connection, exercise_id: int) -> None:
    """Seeing an exercise is the learner's history, not the exercise's: an event."""
    ts = events.now()
    events.append(conn, "exercise_seen", {"exercise_id": exercise_id}, ts=ts)
    project.apply(conn, ts, "exercise_seen", {"exercise_id": exercise_id})
    conn.commit()


def _revive(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "exercise_id": row["id"],
        "modul": row["exam_module"],
        "teil": row["teil"],
        "instruction_de": row["prompt"],
        "instruction_en": "",
        "body": json.loads(row["body_json"] or "{}"),
        "provenance": row["generated_by"],
        "validated": bool(row["validated"]),
        "day": row["day_number"],
        "grammar_point_id": row["grammar_point_id"],
        "from_bank": True,
    }


def stats(conn: sqlite3.Connection) -> dict[str, Any]:
    rows = conn.execute(
        """SELECT exam_module, teil, count(*) n,
                  sum(coalesce(seen_count,0) = 0) fresh
           FROM exercise GROUP BY exam_module, teil
           ORDER BY exam_module, teil"""
    ).fetchall()
    return {
        "total": conn.execute("SELECT count(*) FROM exercise").fetchone()[0],
        "slots": [
            {"modul": r["exam_module"], "teil": r["teil"], "stored": r["n"], "unseen": r["fresh"]}
            for r in rows
        ],
    }
