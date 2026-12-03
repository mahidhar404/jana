"""The sixty-day map, derived from the arc and the event log.

This module does not open days, call a model, or write anything. The journey
is a *view*: sixty nodes whose state is computed from `story_day` plus the
hand-written `ARC`. Dropping the tables and replaying still produces the same
map, because the only facts it reads are already in the log-backed story.

Acts are English. The episode titles stay German — they are material, not
chrome — but the learner has to be able to see *where they are in the story*
before they can read the story.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from backend.grammar import progress as grammar_progress
from backend.story import ARC, TURNS_PER_DAY, day_vocabulary

# Six acts of ten days. The names are the journey, not the syllabus: a learner
# who can see "Act II · Finding a rhythm" on day 14 has a reason to open day 15
# that "theme: Gesundheit" will never supply.
ACTS: list[dict[str, Any]] = [
    {"id": 1, "name": "Arrival", "place": "Frankfurt → Berlin", "from_day": 1, "to_day": 10},
    {"id": 2, "name": "Finding a rhythm", "place": "Neukölln", "from_day": 11, "to_day": 20},
    {"id": 3, "name": "Making a life", "place": "The city", "from_day": 21, "to_day": 30},
    {"id": 4, "name": "Settling in", "place": "Berlin", "from_day": 31, "to_day": 40},
    {"id": 5, "name": "Belonging", "place": "Kreuzberg", "from_day": 41, "to_day": 50},
    {"id": 6, "name": "The last stretch", "place": "The exam centre", "from_day": 51, "to_day": 60},
]

# Every fifth day is a checkpoint: exam format, real timing. Not a reward and
# not optional flavour — it is the measuring instrument the intent file names.
CHECKPOINT_EVERY = 5

# The displayed list is paged; collected_words is a separate COUNT so the
# headline does not silently become "800 of 1200" for a learner who has 1200.
CODEX_LIST_LIMIT = 800

# Minutes the activity rack claims. These are pacing, not a timer: the episode
# is as long as the conversation, the drills as long as the queue.
MINUTES = {
    "episode": 15,
    "vocabulary": 5,
    "listening": 8,
    "reading": 10,
    "writing": 12,
    "speaking": 8,
    "grammar": 8,
    "due": 6,
    "checkpoint": 20,
}


def _act_for(day: int) -> dict[str, Any]:
    for act in ACTS:
        if act["from_day"] <= day <= act["to_day"]:
            return act
    raise ValueError(f"day {day} is not in any act")


def _opened(conn: sqlite3.Connection) -> dict[int, sqlite3.Row]:
    return {
        int(row["day_number"]): row
        for row in conn.execute("SELECT * FROM story_day ORDER BY day_number")
    }


def _learner_turns(conn: sqlite3.Connection, day_id: int) -> int:
    return conn.execute(
        "SELECT count(*) FROM story_turn WHERE day_id = ? AND speaker = 'learner'",
        (day_id,),
    ).fetchone()[0]


def _new_words(conn: sqlite3.Connection, day_id: int) -> int:
    return conn.execute("SELECT count(*) FROM story_vocab WHERE day_id = ?", (day_id,)).fetchone()[
        0
    ]


def today_number(opened: dict[int, sqlite3.Row], turns: dict[int, int]) -> int:
    """The first incomplete day. Sequential on purpose — the app decides."""
    for n in range(1, len(ARC) + 1):
        row = opened.get(n)
        if row is None:
            return n
        if turns.get(n, 0) < TURNS_PER_DAY:
            return n
    return len(ARC)


def build(conn: sqlite3.Connection) -> dict[str, Any]:
    """The whole map. Cheap: a handful of counts, no generation."""
    opened = _opened(conn)
    turns = {n: _learner_turns(conn, row["id"]) for n, row in opened.items()}
    words = {n: _new_words(conn, row["id"]) for n, row in opened.items()}
    today = today_number(opened, turns)

    days = []
    for n, (title, setting, npc, theme) in enumerate(ARC, start=1):
        learner = turns.get(n, 0)
        complete = learner >= TURNS_PER_DAY
        if complete:
            state = "done"
        elif n == today:
            state = "today"
        else:
            state = "locked"
        days.append(
            {
                "day": n,
                "title": title,
                "setting": setting,
                "npc": npc,
                "theme": theme,
                "state": state,
                "checkpoint": n % CHECKPOINT_EVERY == 0,
                "turns_used": learner,
                "turns_target": TURNS_PER_DAY,
                "new_words": words.get(n, 0),
            }
        )

    due = conn.execute(
        "SELECT count(*) FROM item_state WHERE due_at <= datetime('now')"
    ).fetchone()[0]
    total_items = conn.execute("SELECT count(*) FROM item").fetchone()[0]
    # item_state is keyed (item_id, modality). Counting rows here reports
    # "0 words to B1" once a learner has practised more than half the pool
    # in both text and audio, while hundreds of lemmas are untouched.
    tracked = conn.execute("SELECT count(DISTINCT item_id) FROM item_state").fetchone()[0]

    return {
        "today": today,
        "total_days": len(ARC),
        "acts": ACTS,
        "days": days,
        "words_to_b1": max(0, total_items - tracked),
        "due_today": due,
    }


def day_detail(conn: sqlite3.Connection, day: int) -> dict[str, Any]:
    """What tapping a node expands into: the activity rack.

    Activities other than the episode are generated *from* the episode — the
    six words the doctor used, the recording of what she said. That is the
    encoding-specificity argument made visible: you practise the scene you
    were just in, in the format the exam will ask.
    """
    if day < 1 or day > len(ARC):
        raise ValueError(f"day {day} is outside the arc")

    journey = build(conn)
    node = next(d for d in journey["days"] if d["day"] == day)
    act = _act_for(day)

    due = journey["due_today"]
    at_risk = conn.execute(
        """SELECT count(*) FROM item_state
           WHERE due_at <= datetime('now') AND (stability IS NULL OR stability < 3)"""
    ).fetchone()[0]

    vocab: list[dict[str, Any]] = []
    if node["state"] != "locked":
        vocab = day_vocabulary(conn, day)

    who = node["npc"].split(",")[-1].strip()
    cta = "replay" if node["state"] == "done" else ("resume" if node["turns_used"] else "start")

    activities: list[dict[str, Any]] = []
    if node["state"] != "locked":
        activities.append(
            {
                "kind": "episode",
                "hero": True,
                "minutes": MINUTES["episode"],
                "turns": node["turns_target"],
                "cta": cta,
                "who": who,
            }
        )
        activities.append(
            {
                "kind": "vocabulary",
                "hero": False,
                "minutes": MINUTES["vocabulary"],
                "count": len(vocab) or node["new_words"],
                "who": who,
            }
        )
        activities.append(
            {
                "kind": "listening",
                "hero": False,
                "minutes": MINUTES["listening"],
                "real_recording": True,
            }
        )
        activities.append(
            {
                "kind": "reading",
                "hero": False,
                "minutes": MINUTES["reading"],
            }
        )
        activities.append(
            {
                "kind": "writing",
                "hero": False,
                "minutes": MINUTES["writing"],
            }
        )
        activities.append(
            {
                "kind": "speaking",
                "hero": False,
                "minutes": MINUTES["speaking"],
            }
        )
        activities.append(
            {
                "kind": "grammar",
                "hero": False,
                "minutes": MINUTES["grammar"],
            }
        )
        activities.append(
            {
                "kind": "due",
                "hero": False,
                "minutes": MINUTES["due"],
                "count": due,
                "at_risk": at_risk,
            }
        )
        if node["checkpoint"]:
            activities.append(
                {
                    "kind": "checkpoint",
                    "hero": False,
                    "minutes": MINUTES["checkpoint"],
                }
            )

    return {
        "day": node,
        "act": act,
        "new_words": [
            {
                "lemma": w.get("lemma"),
                "en": w.get("en") or w.get("gloss"),
                "gender": w.get("gender"),
            }
            for w in vocab
        ],
        "due_today": due,
        "due_at_risk": at_risk,
        "activities": activities,
    }


def codex(conn: sqlite3.Connection) -> dict[str, Any]:
    """Everything the learner has met: words, grammar, people, places.

    Locked entries stay visible. A greyed-out person on day 40 that you have
    not met yet is a reason to keep walking; hiding them would make the codex
    look empty on day 3, which is when a collection needs to feel like one.
    """
    opened = _opened(conn)
    turns = {n: _learner_turns(conn, row["id"]) for n, row in opened.items()}
    today = today_number(opened, turns)
    unlocked_days = {n for n in range(1, today + 1)}

    words_rows = conn.execute(
        """SELECT i.lemma, i.gender, i.pos, i.sense_gloss_en AS en,
                  i.cefr_level, min(d.day_number) AS first_day,
                  max(s.stability) AS stability
           FROM item i
           LEFT JOIN story_vocab v ON v.item_id = i.id
           LEFT JOIN story_day d ON d.id = v.day_id
           LEFT JOIN item_state s ON s.item_id = i.id
           WHERE v.item_id IS NOT NULL OR s.item_id IS NOT NULL
           GROUP BY i.id
           ORDER BY first_day IS NULL, first_day, i.lemma
           LIMIT ?""",
        (CODEX_LIST_LIMIT,),
    ).fetchall()
    words = [
        {
            "lemma": r["lemma"],
            "gender": r["gender"],
            "pos": r["pos"],
            "en": r["en"],
            "cefr_level": r["cefr_level"],
            "first_day": r["first_day"],
            "stability_days": round(r["stability"], 1) if r["stability"] else None,
            "seen": True,
        }
        for r in words_rows
    ]

    people: list[dict[str, Any]] = []
    seen_people: set[str] = set()
    places: list[dict[str, Any]] = []
    seen_places: set[str] = set()
    for n, (title, setting, npc, _theme) in enumerate(ARC, start=1):
        if npc not in seen_people:
            seen_people.add(npc)
            people.append(
                {
                    "name": npc,
                    "role": title,
                    "first_day": n,
                    "unlocked": n in unlocked_days,
                }
            )
        if setting not in seen_places:
            seen_places.add(setting)
            places.append(
                {
                    "name": setting,
                    "first_day": n,
                    "unlocked": n in unlocked_days,
                }
            )

    total_items = conn.execute("SELECT count(*) FROM item").fetchone()[0]
    collected = conn.execute(
        """SELECT count(DISTINCT i.id) FROM item i
           LEFT JOIN story_vocab v ON v.item_id = i.id
           LEFT JOIN item_state s ON s.item_id = i.id
           WHERE v.item_id IS NOT NULL OR s.item_id IS NOT NULL"""
    ).fetchone()[0]
    return {
        "words": words,
        "grammar": grammar_progress(conn),
        "people": people,
        "places": places,
        "collected_words": collected,
        "total_words": total_items,
    }
