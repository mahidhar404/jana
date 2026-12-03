"""Generated practice material: what it is built around, and the one way it is made.

Every exercise, exam task and grammar drill is generated here, so every one passes
the same syllabus check on the way out. A generator that called the model another
way would be a generator whose German nobody checked.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from typing import Any

from backend import agent_service, scheduler


@dataclass
class Generated:
    """A generated body, or None, with what the syllabus check measured.

    `rejected` is a running measurement of how often the model leaves the syllabus.
    """

    body: dict[str, Any] | None
    provenance: str
    coverage: float = 0.0
    rejected: list[str] = field(default_factory=list)
    new_words: list[str] = field(default_factory=list)


def generate(
    conn: sqlite3.Connection,
    instruction: str,
    contract: str,
    german_keys: frozenset[str] = frozenset(),
) -> Generated:
    """An exercise whose German stays inside the syllabus, or no exercise.

    `german_keys` are keys usually treated as structure that hold German in this shape.
    """
    answer = agent_service.write_exercise(conn, instruction, contract, german_keys)
    if answer.output is None:
        return Generated(None, "none", rejected=answer.rejected)
    return Generated(
        answer.output.as_dict(),
        answer.provenance,
        answer.coverage,
        answer.rejected,
        answer.new_words,
    )


def due_words(conn: sqlite3.Connection, n: int = 6, day: int | None = None) -> list[sqlite3.Row]:
    """What an exercise should be built around.

    When a day is given, the day's own conversation comes first. That is the
    whole point of anchoring practice to the story: meeting `Postleitzahl` again
    in a reading passage, an hour after the border officer asked for it, is a
    retrieval with a cue attached. The same word drawn at random from 2,000
    items is a cue-free retrieval, which is harder in the useless way.

    The FSRS queue fills whatever the day cannot, so a thin conversation never
    starves an exercise.
    """
    chosen: list[sqlite3.Row] = []
    if day is not None:
        chosen = list(_story_words(conn, day, n))
    if len(chosen) < n:
        reviews, fresh = scheduler.plan(conn)
        rows = list(reviews) + list(fresh)
        glossed = [r for r in rows if not r["sense_gloss_en"].startswith("[")]
        seen = {r["item_id"] for r in chosen}
        chosen += [r for r in (glossed or rows) if r["item_id"] not in seen]
    return chosen[:n]


def vocab_line(rows: list[sqlite3.Row]) -> str:
    return ", ".join(f"{r['gender'] + ' ' if r['gender'] else ''}{r['lemma']}" for r in rows)


def scene(conn: sqlite3.Connection, day: int | None) -> sqlite3.Row | None:
    if day is None:
        return None
    return conn.execute(
        "SELECT title, setting_de, npc_name, theme FROM story_day WHERE day_number = ?", (day,)
    ).fetchone()


def scene_hint(conn: sqlite3.Connection, day: int | None) -> str:
    """Tell the generator which scene today's practice belongs to.

    Without this the exercises are set in a generic everyday-life nowhere. With
    it, the reading passage happens in the place the learner was this morning,
    which is the difference between reviewing a word and remembering a moment.
    """
    row = scene(conn, day)
    if row is None:
        return ""
    return (
        f'Set it in the same scene he lived today: "{row["title"]}" — '
        f"{row['setting_de']}, where he met {row['npc_name']}.\n"
    )


def _story_words(conn: sqlite3.Connection, day: int, n: int) -> list[sqlite3.Row]:
    """Vocabulary from a day's conversation, newest scenes first."""
    return conn.execute(
        """SELECT i.id AS item_id, 'text' AS modality, 1 AS rung, NULL AS due_at,
                  i.lemma, i.gender, i.pos, i.sense_gloss_en
           FROM story_vocab v
           JOIN story_day d ON d.id = v.day_id
           JOIN item i      ON i.id = v.item_id
           WHERE d.day_number = ? AND i.sense_gloss_en NOT LIKE '[%'
           ORDER BY random() LIMIT ?""",
        (day, n),
    ).fetchall()
