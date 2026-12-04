"""The sixty-day map, derived from the story plan and the event log.

This module does not open days, call a model, or write anything. The journey
is a *view*: sixty nodes whose titles and missions come from the story plan in
Chroma (`storyplan`) and whose state comes from the projected `story_day` and
`story_turn` tables. Dropping the tables and replaying still produces the same
map, because the only facts it reads are in the log.

Acts are English. The episode titles stay German — they are material, not
chrome — but the learner has to be able to see *where they are in the story*
before they can read the story.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from backend import storyplan
from backend.grammar import progress as grammar_progress
from backend.story import STORY, TURNS_PER_DAY, day_vocabulary

# Six acts of ten days, from the story's spine. The names are the journey, not
# the syllabus: "Act II · First dates" on day 14 is a reason to open day 15 that
# "theme: Gesundheit" will never supply.
ACTS: list[dict[str, Any]] = [{**act, "place": act["name_de"]} for act in storyplan.ACTS]
TOTAL_DAYS = storyplan.DAYS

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
    """His own lines; a planned opening line given to his character does not count."""
    return conn.execute(
        "SELECT count(*) FROM story_turn WHERE day_id = ? AND speaker = 'learner'"
        " AND coalesce(provenance, '') != ?",
        (day_id, STORY),
    ).fetchone()[0]


def _new_words(conn: sqlite3.Connection, day_id: int) -> int:
    return conn.execute("SELECT count(*) FROM story_vocab WHERE day_id = ?", (day_id,)).fetchone()[
        0
    ]


def today_number(opened: dict[int, sqlite3.Row], turns: dict[int, int]) -> int:
    """The first incomplete day. Sequential on purpose — the app decides."""
    for n in range(1, TOTAL_DAYS + 1):
        row = opened.get(n)
        if row is None:
            return n
        if turns.get(n, 0) < TURNS_PER_DAY:
            return n
    return TOTAL_DAYS


def build(conn: sqlite3.Connection) -> dict[str, Any]:
    """The whole map. Cheap: a handful of counts, no generation."""
    opened = _opened(conn)
    turns = {n: _learner_turns(conn, row["id"]) for n, row in opened.items()}
    words = {n: _new_words(conn, row["id"]) for n, row in opened.items()}
    today = today_number(opened, turns)

    plans = storyplan.all_days()
    days = []
    for n in range(1, TOTAL_DAYS + 1):
        scene = storyplan.scene(n, plans)
        plan = scene.plan or {}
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
                "title": scene.title,
                "title_en": plan.get("title_en", ""),
                "setting": scene.setting,
                "npc": scene.npc,
                "theme": scene.theme,
                # A game shows today's mission and what is done, never the future.
                "mission": plan.get("main_mission_en", "") if state != "locked" else "",
                "summary": plan.get("summary_en", "") if state == "done" else "",
                "written": scene.planned,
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
        "total_days": TOTAL_DAYS,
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
    if day < 1 or day > TOTAL_DAYS:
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

    planned = (storyplan.day_plan(day) or {}).get("_targets", [])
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
                # Before the scene is played, the words the story plan gave the day.
                "count": len(vocab) or len(planned) or node["new_words"],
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

    People and places come from the story bible, plus a day-by-day list for
    all sixty days once those days are written. A person or place unlocks when
    their first written day exists in the story — not when the learner has
    reached it — so the Codex can show the full cast and every day's scene
    after `storyline build`, which is what reviewing the arc needs.
    """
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

    # People and places are the story's cast, from the bible DeepSeek wrote. Until
    # the story has been written there are none, and the codex says so.
    first = storyplan.first_days()
    written = set(storyplan.all_days())
    people_by_id = storyplan.cast()
    places_by_id = storyplan.places()
    people = [
        {
            "id": person["id"],
            "name": person["name"],
            "role": person["role_en"],
            "about": person["description_en"] if first[person["id"]] in written else "",
            "first_day": first[person["id"]],
            "unlocked": first[person["id"]] in written,
        }
        for person in sorted(people_by_id.values(), key=lambda c: first[c["id"]])
    ]
    places = [
        {
            "id": place["id"],
            "name": place["name_de"],
            "about": place["description_en"] if first[place["id"]] in written else "",
            "first_day": first[place["id"]],
            "unlocked": first[place["id"]] in written,
        }
        for place in sorted(places_by_id.values(), key=lambda p: first[p["id"]])
    ]

    # One row per day of the arc: who is there and where, once that day is written.
    days: list[dict[str, Any]] = []
    for n in range(1, TOTAL_DAYS + 1):
        plan = storyplan.day_plan(n)
        if plan is None:
            days.append({"day": n, "written": False, "place": "", "people": []})
            continue
        place = places_by_id.get(str(plan.get("place_id") or ""), {})
        raw_ids = [
            *(plan.get("cast_ids") or []),
            plan.get("npc_id") or "",
            *(line.get("speaker") or "" for line in plan.get("opening") or []),
        ]
        cast_ids = list(dict.fromkeys(str(cid) for cid in raw_ids if cid))
        names = [
            people_by_id[cid]["name"]
            for cid in cast_ids
            if cid != "learner" and cid in people_by_id
        ]
        days.append(
            {
                "day": n,
                "written": True,
                "title": plan.get("title_de", ""),
                "place": place.get("name_de", plan.get("place_id", "")),
                "people": names,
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
        "days": days,
        "collected_words": collected,
        "total_words": total_items,
    }
