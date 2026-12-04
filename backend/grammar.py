"""Grammar practice, scheduled on the same forgetting curve as vocabulary.

A rule is forgotten on the same curve a word is, so it gets the same machinery
rather than a parallel scheduler that would drift out of step. Attempts go to
the event log with kind `attempt` and a `grammar_point_id`; backend/project.py
projects them into `grammar_state` with the same FSRS used for items.

What a grammar exercise is
--------------------------
Four shapes, because a rule tested one way is a rule half-learned:

  cloze     — the gap is exactly the thing the rule decides (an ending, an
              article, a preposition). Nothing else is missing.
  transform — rewrite the sentence into the target structure. This is the one
              that catches a rule known only as a table.
  choose    — three near-identical sentences, one correct. Trains the
              discrimination that the exam actually asks for.
  order     — reassemble a scrambled sentence. The only honest way to drill
              German word order, which no amount of gap-filling reaches.

Everything is validated against the syllabus like the rest, banked like the
rest, and anchored to the day's story where the vocabulary allows.
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from typing import Any, Literal, get_args

from backend import bank, english, events, generation
from backend.ingest.grammar import curriculum

Shape = Literal["cloze", "transform", "choose", "order"]
SHAPES: tuple[Shape, ...] = get_args(Shape)
# Kept on the server until the learner has answered: the answer itself, and the
# explanation, which names it ("mit always takes the dative").
HELD_BACK = ("answer", "why")
# Drills whose English is never filled in by gloss: see `public`.
UNFILLED = frozenset({"order", "choose"})
# Every drill's answer is German he is shown once he has answered, so it is checked
# against the syllabus like the rest, although `answer` is usually structure.
GERMAN_KEYS = frozenset({"answer"})
# A point unlocks what depends on it after three good reviews: once is luck, and
# adjective endings built on cases half-known are built on sand.
KNOWN_AFTER_REPS = 3

INSTRUCTION = """You write grammar exercises for a Goethe B1 candidate.

Write FOUR exercises about ONE grammar point, all using simple A1-A2 vocabulary,
in this order:

1. cloze — a German sentence with ONE gap written as ___ . The gap must be
   exactly what this rule decides (an ending, an article, a preposition).
2. transform — a German sentence, plus an instruction telling him what to change
   it into. Give the expected result.
3. choose — a German sentence in three near-identical versions, exactly one
   correct. The wrong ones must be wrong for THIS rule, not some other one.
4. order — a correct German sentence, given also as its words shuffled.

Every "why" is one short sentence of ENGLISH naming the rule."""

CONTRACT = """Reply with JSON only:
{"cloze": {"sentence": "Ich fahre ___ dem Zug.", "en": "I am going ___ by train.",
           "answer": "mit", "why": "mit always takes the dative."},
 "transform": {"sentence": "Er kauft ein Auto.", "en": "He is buying a car.",
               "instruction_de": "Schreiben Sie im Perfekt.",
               "instruction_en": "Rewrite in the perfect tense.",
               "answer": "Er hat ein Auto gekauft.", "why": "kaufen is a weak verb with haben."},
 "choose": {"options": ["Ich helfe dir.", "Ich helfe dich.", "Ich helfe du."],
            "en": "I am helping you.",
            "answer": "Ich helfe dir.", "why": "helfen takes the dative."},
 "order": {"words": ["morgen", "fahre", "ich", "nach", "Berlin"],
           "answer": "Ich fahre morgen nach Berlin.",
           "en": "I am going to Berlin tomorrow.",
           "why": "The conjugated verb is the second element."}}"""


def point(conn: sqlite3.Connection, point_id: int) -> dict | None:
    for entry in curriculum(conn):
        if entry["id"] == point_id:
            return entry
    return None


def _known(points: list[dict], state: dict[int, sqlite3.Row]) -> set[str]:
    """Points reviewed often enough to unlock the points that require them."""
    return {
        p["name"]
        for p in points
        if p["id"] in state and (state[p["id"]]["reps"] or 0) >= KNOWN_AFTER_REPS
    }


def due(conn: sqlite3.Connection, limit: int = 5) -> list[dict]:
    """Grammar points to practise: overdue first, then the next unlearned one.

    Prerequisites are enforced here rather than suggested. Adjective endings
    before cases is not a harder lesson, it is an impossible one, and letting
    the scheduler offer it because it happens to be due would waste the session.
    """
    points = curriculum(conn)
    state = {r["point_id"]: r for r in conn.execute("SELECT * FROM grammar_state")}
    known = _known(points, state)

    ready = [p for p in points if not p["requires"] or p["requires"] in known]

    overdue = [
        p for p in ready if p["id"] in state and (state[p["id"]]["due_at"] or "") <= events.now()
    ]
    fresh = [p for p in ready if p["id"] not in state]

    out = []
    for entry in overdue + fresh:
        row = state.get(entry["id"])
        out.append(
            {**entry, "reps": row["reps"] if row else 0, "due_at": row["due_at"] if row else None}
        )
        if len(out) >= limit:
            break
    return out


def build(conn: sqlite3.Connection, point_id: int, day: int | None = None) -> dict[str, Any] | None:
    """Four exercises for one grammar point, from the bank or newly generated."""
    entry = point(conn, point_id)
    if entry is None:
        return None

    stored = bank.unseen_for_point(conn, point_id)
    if stored is not None:
        bank.mark_seen(conn, stored["exercise_id"])
        return public(conn, {**stored, "point": entry})

    words = generation.vocab_line(generation.due_words(conn, 5, day=day))
    instruction = (
        f"{INSTRUCTION}\n\nThe grammar point is: {entry['name']} "
        f"({entry['level']}) — {entry['description']}\n"
        f"Use these words where they fit: {words}\n"
    )
    made = generation.generate(conn, instruction, CONTRACT, GERMAN_KEYS)
    if made.body is None:
        return None

    task = {
        "modul": "grammatik",
        "teil": None,
        "day": day,
        "instruction_de": entry["name"],
        "instruction_en": entry["description"],
        "provenance": made.provenance,
        "validated": True,
        "body": made.body,
    }
    task["exercise_id"] = bank.save(conn, task, grammar_point_id=point_id)
    bank.mark_seen(conn, task["exercise_id"])
    return public(conn, {**task, "point": entry})


def public(conn: sqlite3.Connection, task: dict[str, Any]) -> dict[str, Any]:
    """The task as the browser sees it: every drill without its answer or explanation.

    `en` is the stimulus in English. Two drills keep only the English the model
    wrote as a translation, and get nothing filled in, because filled-in English
    would give the answer away:

    - order: a word-for-word gloss keeps the German word order ("Tomorrow drive
      I to Berlin"), which is the answer laid out in English.
    - choose: English cannot show a case error ("dir" and "dich" are both
      "you"), so English per option is either three identical lines or a label
      saying which one is wrong. The sentence's meaning, once, is enough.
    """
    index = english.lexicon_index(conn)
    body = {}
    for shape, drill in task["body"].items():
        shown = {key: value for key, value in drill.items() if key not in HELD_BACK}
        if shape in UNFILLED:
            shown.pop("options_en", None)
        else:
            english.fill(conn, shown, index)
        body[shape] = shown
    return {**task, "body": body}


def _normalise(text: str) -> str:
    text = re.sub(r"[^\w\sÄÖÜäöüß]", " ", text or "")
    return re.sub(r"\s+", " ", text).strip().casefold()


def check(shape: str, response: str, answer: str) -> dict[str, Any]:
    """Mark one grammar answer. Deterministic — no model needed to compare two strings."""
    got, want = _normalise(response), _normalise(answer)
    correct = got == want
    note = ""
    # Word order is what these test, so say whether the words were right
    # and only the order wrong — that is a different mistake and a smaller one.
    if (
        not correct
        and shape in ("transform", "order")
        and sorted(got.split()) == sorted(want.split())
    ):
        note = "Right words, wrong order."
    return {"correct": correct, "expected": answer, "note": note}


@dataclass(frozen=True)
class Marking:
    point_id: int
    correct: bool
    expected: str
    note: str
    why: str


def mark(conn: sqlite3.Connection, exercise_id: int, shape: Shape, response: str) -> Marking | None:
    """Mark a response against the drill the bank holds, or None if there is no such drill.

    The answer never leaves the server before this, so it is read here rather than
    taken from the request.
    """
    stored = bank.get(conn, exercise_id)
    if stored is None or stored["grammar_point_id"] is None:
        return None
    drill = stored["body"].get(shape)
    if not drill or "answer" not in drill:
        return None
    result = check(shape, response, drill["answer"])
    return Marking(
        stored["grammar_point_id"],
        result["correct"],
        result["expected"],
        result["note"],
        drill.get("why", ""),
    )


@dataclass(frozen=True)
class GrammarAttempt:
    point_id: int
    shape: Shape
    correct: bool
    response: str
    session_id: int | None = None
    exercise_id: int | None = None


def record(conn: sqlite3.Connection, attempt: GrammarAttempt) -> int:
    """Log a grammar attempt. Same event kind as vocabulary; same scheduler."""
    shape = attempt.shape
    return events.append(
        conn,
        "attempt",
        {
            "session_id": attempt.session_id,
            "item_id": None,
            "grammar_point_id": attempt.point_id,
            "modality": "grammar",
            "rung": SHAPES.index(shape) + 1,
            "task_type": f"grammar_{shape}",
            "exercise_id": attempt.exercise_id,
            "response": attempt.response,
            "correct": attempt.correct,
            "grade": events.GOOD if attempt.correct else events.AGAIN,
            "latency_ms": None,
        },
    )


def progress(conn: sqlite3.Connection) -> list[dict]:
    """The curriculum with the learner's state on each point, for the map view."""
    points = curriculum(conn)
    state = {r["point_id"]: r for r in conn.execute("SELECT * FROM grammar_state")}
    known = _known(points, state)
    out = []
    for entry in points:
        row = state.get(entry["id"])
        locked = bool(entry["requires"]) and entry["requires"] not in known
        out.append(
            {
                **entry,
                "reps": row["reps"] if row else 0,
                "lapses": row["lapses"] if row else 0,
                "stability_days": round(row["stability"], 1) if row and row["stability"] else None,
                "due_at": row["due_at"] if row else None,
                "locked": locked,
                "started": row is not None,
            }
        )
    return out
