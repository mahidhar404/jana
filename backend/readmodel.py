"""The read model: Chroma's records laid out as tables, rebuilt at every start.

Chroma is the only store Jana keeps (decision V2, 4 December 2026). It is good at
two things, keeping records and finding them by meaning, and poor at the third
thing the app does all day: joins, counts and filters across thousands of rows
("words due today that the story has not used yet"). So the app queries a SQL
*read model* that is built from Chroma when a process starts and thrown away when
it stops. It is the CQRS split: Chroma takes the writes and holds the truth, SQL
answers the reads.

Three rules keep the two from drifting:

1. Every write goes to Chroma first (`events.append`, `bank.save`, `audio`), and
   only then to the read model. A crash between the two loses nothing: the next
   start rebuilds the read model from Chroma.
2. Learner state is never loaded as state. It is replayed from the `events`
   collection by `project.rebuild`, so the read model's progress is the event
   log's progress by construction.
3. The read model file lives in the temp folder, carries the process id, and is
   deleted at exit. Nothing reads it except the process that built it.

`publish` is the way back for the offline ingest jobs, which still build content
in SQL: it pushes changed content rows to Chroma, re-embedding only rows whose
text changed.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable
from typing import Any

from backend import migrate_chroma, store
from backend.store import Record


def _json_field(value: Any) -> Any:
    """`store.clean` turned lists and dicts into JSON strings; turn them back."""
    if isinstance(value, str) and value[:1] in "[{":
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value
    return value


def _words(rows: list[dict[str, Any]]) -> list[tuple]:
    out = []
    for r in rows:
        m = r["metadata"]
        out.append(
            (
                m["sql_id"],
                m["lemma"],
                m.get("pos"),
                m.get("gender"),
                m.get("plural"),
                m.get("gloss_en", ""),
                m.get("cefr"),
                m.get("wortliste_ref"),
                m.get("principal_parts"),
                m.get("item_type", "vocab"),
                m.get("source", ""),
                m.get("gloss_source"),
            )
        )
    return out


def _lexicon(rows: list[dict[str, Any]]) -> list[tuple]:
    return [
        (r["document"], r["metadata"].get("cefr"), r["metadata"].get("source", "")) for r in rows
    ]


def _clips(rows: list[dict[str, Any]]) -> list[tuple]:
    return [
        (
            r["metadata"]["sql_id"],
            r["metadata"].get("source", ""),
            r["metadata"]["start_s"],
            r["metadata"]["end_s"],
            r["document"],
            r["metadata"]["path"],
            r["metadata"].get("created_at", ""),
        )
        for r in rows
    ]


def _grammar(rows: list[dict[str, Any]]) -> list[tuple]:
    out = []
    for r in rows:
        m = r["metadata"]
        extra = {k: _json_field(m.get(k)) for k in ("rank", "requires", "lesson") if k in m}
        out.append(
            (
                m["sql_id"],
                m["name"],
                m.get("cefr"),
                m.get("description_en"),
                json.dumps(extra, ensure_ascii=False),
            )
        )
    return out


def _exercises(rows: list[dict[str, Any]]) -> list[tuple]:
    out = []
    for r in rows:
        m = r["metadata"]
        out.append(
            (
                m["sql_id"],
                m.get("item_ids", "[]"),
                m.get("module"),
                m.get("task_type", ""),
                m.get("prompt", ""),
                m.get("reference_answer", ""),
                m.get("distractors"),
                m.get("source", "generated"),
                m.get("generated_by", "unknown"),
                int(bool(m.get("validated"))),
                m.get("body"),
                m.get("teil"),
                # Exercises written for the old story keep that day as `old_day`, so
                # they are served as general practice, never as a new day's scene.
                m.get("day"),
                m.get("grammar_point_id"),
                m.get("created_at"),
            )
        )
    return out


def _events(rows: list[dict[str, Any]]) -> list[tuple]:
    ordered = sorted(rows, key=lambda r: int(r["metadata"]["seq"]))
    return [
        (
            int(r["metadata"]["seq"]),
            r["metadata"]["ts"],
            r["metadata"]["kind"],
            r["metadata"]["payload"],
        )
        for r in ordered
    ]


LOADS: tuple[tuple[str, str, Callable[[list[dict[str, Any]]], list[tuple]]], ...] = (
    (
        "words",
        """INSERT INTO item (id, lemma, pos, gender, plural, sense_gloss_en, cefr_level,
               wortliste_ref, principal_parts, item_type, source, gloss_source)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        _words,
    ),
    ("lexicon", "INSERT OR IGNORE INTO syllabus_token VALUES (?, ?, ?)", _lexicon),
    (
        "clips",
        "INSERT INTO clip (id, source, start_s, end_s, text, path, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        _clips,
    ),
    (
        "grammar",
        "INSERT INTO grammar_point (id, name, cefr_level, description_en, prerequisite_ids)"
        " VALUES (?, ?, ?, ?, ?)",
        _grammar,
    ),
    (
        "exercises",
        """INSERT INTO exercise (id, item_ids, exam_module, task_type, prompt,
               reference_answer, distractors_json, source, generated_by, validated,
               body_json, teil, day_number, grammar_point_id, created_at, seen_count)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
        _exercises,
    ),
    ("events", "INSERT INTO event (id, ts, kind, payload_json) VALUES (?, ?, ?, ?)", _events),
)


def hydrate(conn: sqlite3.Connection) -> dict[str, int]:
    """Fill an empty read model from Chroma, then replay the log into progress."""
    from backend import project  # noqa: PLC0415 - project imports db, which imports this

    loaded: dict[str, int] = {}
    if store.exists():
        for name, sql, rows in LOADS:
            values = rows(store.everything(name))
            conn.executemany(sql, values)
            loaded[name] = len(values)
        conn.commit()
    project.rebuild(conn)
    return loaded


# ------------------------------------------------------------------ the way back
BUILDERS = {
    "words": migrate_chroma.words,
    "lexicon": migrate_chroma.lexicon,
    "clips": migrate_chroma.clips,
    "grammar": migrate_chroma.grammar,
}


def publish(conn: sqlite3.Connection, names: tuple[str, ...] = tuple(BUILDERS)) -> dict[str, int]:
    """Push content an ingest job wrote into the read model back to Chroma.

    A record whose text is unchanged keeps its vector and only has its metadata
    replaced; a new or reworded one is embedded. Returns records written per
    collection.
    """
    written: dict[str, int] = {}
    for name in names:
        records = BUILDERS[name](conn)
        have = {r["id"]: r["document"] for r in store.everything(name)}
        fresh = [r for r in records if have.get(r.id) != r.document]
        same = [r for r in records if have.get(r.id) == r.document]
        store.put(name, fresh)
        target = store.collection(name)
        for start in range(0, len(same), store.BATCH):
            chunk = same[start : start + store.BATCH]
            target.update(
                ids=[r.id for r in chunk],
                metadatas=[store.clean(r.metadata) or {"_": 0} for r in chunk],
            )
        written[name] = len(records)
    return written


__all__ = ["Record", "hydrate", "publish"]
