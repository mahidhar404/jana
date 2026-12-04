"""The daily episode: one day, one scene, one conversation.

The shape
---------
Each day the learner walks somewhere and meets someone. That person speaks
German. The learner answers — and here is the part that makes this teach rather
than entertain: he may answer in *either* language, and the system reads which
one he chose as a statement about how much help he needs.

  * He types **English**. His character says it in German, and he sees the
    sentence he meant, correctly formed. This is modelling: comprehensible
    input aimed exactly at what he was already trying to express, which is the
    most receptive moment there is.
  * He types **German**. It is corrected, the rule is named, and the attempt is
    logged at a higher rung. This is pushed output.

Nobody chooses a difficulty setting. The language he types *is* the difficulty
setting, it can change mid-conversation, and it costs him nothing to slide back
down on a sentence he cannot manage yet.

Why the story exists at all
---------------------------
The architecture doc ruled a narrative engine out of scope: a fixed exam format
rewards format drilling per minute more than immersion does. That is right about
retrieval and wrong about encoding. Encoding specificity says a memory is
easiest to reach through a cue resembling the one it was laid down with — so a
word met while haggling over a flat in a scene the learner was *in* has a hook
that the same word on a flashcard does not.

The resolution is not to pick a side. The story is where vocabulary is met; the
exam modules are where it is retrieved, and they keep their exam shape. Each
day's Lesen, Hören, Schreiben and Sprechen draw their material from that day's
conversation, so the drilling is exam-format *and* context-anchored.

The story is planned before he arrives
--------------------------------------
Since 4 December 2026 the sixty days are a romance: he lands in Germany on day 1,
meets her, and marries her on day 60 (decision V4). The spine (acts, a Goethe
topic and a beat per day) is written by hand in `storyplan.py`; DeepSeek writes
each day's scene, missions and opening lines offline in `storyline.py`, where a
judge scores them. A day opens with its stored opening, already checked, and the
live conversation follows the day's brief.

Everything he does in a day is an event (`day_opened`, `story_turn`); the
`story_day`, `story_turn` and `story_vocab` tables are their projection.
"""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass, field
from datetime import date as date_type
from typing import Any

from backend import (
    agent_service,
    events,
    explain,
    lexicon,
    project,
    scheduler,
    storyplan,
    wordlookup,
)
from backend.tutor import detect_targets

# A session, not a marathon. Fifty turns is two model calls and a TTS
# playback each — an hour that never finishes, so the map never moves.
# Twelve learner turns is about fifteen minutes and is what the activity
# card already advertised.
TURNS_PER_DAY = 12

# How many days after first meeting a word the story brings it back.
#
# Expanding rather than uniform, because the forgetting curve is a curve: the
# gap that is useful right after learning is useless a month later, and a fixed
# weekly review spends most of its effort on words that were not going to be
# forgotten this week. These are the classic expanding intervals, capped at 35
# days so that a word met in September is still revisited before January.
#
# FSRS already schedules the *drills*. This is a different job: it decides which
# old words the conversation should walk past again, so the review happens in
# context rather than on a card. The two are complementary and both run.
REVIEW_OFFSETS = (1, 3, 7, 16, 35)

# A reply that is mostly ASCII words and has no German function words is the
# learner asking to be translated rather than corrected.
GERMAN_MARKERS = re.compile(
    r"\b(ich|du|er|sie|es|wir|ihr|der|die|das|ein|eine|und|ist|sind|nicht|"
    r"mit|für|auf|zu|von|habe|hat|bin|kann|möchte|nach|aus|im|am|bei|"
    r"sehr|auch|noch|schon|wie|was|wo|wann|warum|guten|danke|bitte)\b",
    re.I,
)
ENGLISH_MARKERS = re.compile(
    r"\b(i|you|he|she|it|we|they|the|a|an|and|is|are|not|with|for|on|to|"
    r"from|have|has|am|can|would|want|my|your|what|where|when|why|how|"
    r"please|thanks|hello|sorry)\b",
    re.I,
)


def detect_language(text: str) -> str:
    """'de' if he attempted German, 'en' if he wants it translated.

    Counting marker words beats any single heuristic here because the two
    languages share so much short vocabulary — "was", "hat", "die", "in", "so"
    are all valid in both — and a beginner's German is full of English anyway.
    Ties go to English, because translating German by mistake shows him a
    correct sentence, while correcting English produces nonsense.
    """
    german = len(GERMAN_MARKERS.findall(text))
    english = len(ENGLISH_MARKERS.findall(text))
    if not re.search(r"[a-zA-ZäöüßÄÖÜ]", text):
        return "en"
    return "de" if german > english else "en"


@dataclass
class Turn:
    speaker: str
    de: str
    en: str = ""
    correction: str = ""
    learner_input: str = ""
    input_lang: str = ""
    ord: int = 0
    provenance: str = "template"
    validated: bool = False
    new_words: list[str] = field(default_factory=list)


@dataclass
class Day:
    id: int
    day_number: int
    title: str
    setting_de: str
    setting_en: str
    npc_name: str
    npc_role: str
    theme: str
    status: str
    turns: list[Turn] = field(default_factory=list)

    @property
    def learner_turns(self) -> int:
        """His own lines: the planned opening may give his character a line too."""
        return sum(1 for t in self.turns if t.speaker == "learner" and t.provenance != STORY)

    @property
    def complete(self) -> bool:
        return self.learner_turns >= TURNS_PER_DAY


# Provenance of the lines written by the story workshop rather than live.
STORY = "story"


def revisit_days(day_number: int) -> list[int]:
    """Earlier days whose vocabulary is due to reappear today."""
    return [day_number - offset for offset in REVIEW_OFFSETS if day_number - offset >= 1]


def recall_targets(conn: sqlite3.Connection, day_number: int, limit: int = 4) -> list[sqlite3.Row]:
    """Words from earlier episodes that today's conversation should walk past.

    Ordered by how long ago they were met, oldest first, because the oldest is
    the closest to being lost.
    """
    days = revisit_days(day_number)
    if not days:
        return []
    return conn.execute(
        """SELECT i.id AS item_id, 'text' AS modality, 1 AS rung, NULL AS due_at,
                   i.lemma, i.gender, i.pos, i.sense_gloss_en, d.day_number,
                   d.title AS from_scene
            FROM story_vocab v
            JOIN story_day d ON d.id = v.day_id
            JOIN item i      ON i.id = v.item_id
            WHERE d.day_number IN (SELECT value FROM json_each(?))
              AND i.sense_gloss_en NOT LIKE '[%'
            ORDER BY d.day_number ASC, random()
            LIMIT ?""",
        (json.dumps(days), limit),
    ).fetchall()


def _targets(
    conn: sqlite3.Connection, limit: int = 8, day_number: int | None = None
) -> list[sqlite3.Row]:
    """Today's word list: what FSRS says is due, plus what the story owes back.

    Blending the two is the point. FSRS alone would drill the right words with
    no context; the story alone would introduce new vocabulary and never return
    to it. Together, a word is met in a scene, drilled on a card, and then met
    again in a later scene at an expanding interval.
    """
    reviews, fresh = scheduler.plan(conn)
    rows = list(reviews) + list(fresh)
    glossed = [r for r in rows if not r["sense_gloss_en"].startswith("[")]
    due = (glossed or rows)[:limit]

    if day_number is None:
        return due
    # The day's own words, chosen when the story was written, come first: they
    # are the ones its scene was built around.
    planned = plan_targets(conn, day_number)
    due = planned + [r for r in due if r["item_id"] not in {p["item_id"] for p in planned}]
    recalled = recall_targets(conn, day_number)
    seen = {r["item_id"] for r in due}
    return due[: max(0, limit - len(recalled))] + [r for r in recalled if r["item_id"] not in seen]


def plan_targets(conn: sqlite3.Connection, day_number: int) -> list[sqlite3.Row]:
    """The words the story workshop allocated to this day, as target rows."""
    plan = storyplan.day_plan(day_number)
    ids = [int(t["item_id"]) for t in (plan or {}).get("_targets", [])]
    if not ids:
        return []
    return conn.execute(
        """SELECT i.id AS item_id, 'text' AS modality, 1 AS rung, NULL AS due_at,
                  i.lemma, i.gender, i.pos, i.sense_gloss_en, NULL AS day_number,
                  NULL AS from_scene
           FROM item i WHERE i.id IN (SELECT value FROM json_each(?))""",
        (json.dumps(ids),),
    ).fetchall()


def linked_items(conn: sqlite3.Connection, german: str) -> list[int]:
    """Which items a turn used, so the day can be revisited later.

    Resolved once, when the turn is written, and kept in the turn's event: the
    link is what later days read. Deliberately tolerant — a word that cannot be
    resolved is skipped, not guessed at.
    """
    index = wordlookup.build_index(conn)
    ids: set[int] = set()
    for token in wordlookup.WORD.findall(german):
        entry = wordlookup.lookup(conn, token, index)
        if not entry.found or not entry.gloss:
            continue
        row = conn.execute("SELECT id FROM item WHERE lemma = ? LIMIT 1", (entry.lemma,)).fetchone()
        if row:
            ids.add(int(row["id"]))
    return sorted(ids)


def _vocab_line(rows: list[sqlite3.Row]) -> str:
    parts = []
    for row in rows:
        if row["sense_gloss_en"].startswith("["):
            continue
        surface = f"{(row['gender'] + ' ') if row['gender'] else ''}{row['lemma']}"
        try:
            scene = row["from_scene"]
        except (IndexError, KeyError):
            scene = None
        recall = f" [he met this in '{scene}' — bring it back]" if scene else ""
        parts.append(f"{surface} ({row['sense_gloss_en']}){recall}")
    return ", ".join(parts)


def episode_pairs(plan: dict[str, Any] | None) -> dict[str, list[dict[str, str]]]:
    """German with its English, for the episode screen.

    `_targets` is the day's word list (`lemma` and `gloss`). `options` is a
    suggested reply, and only appears once a plan carries that list. A
    placeholder gloss (`[…]`) is not English a learner can use.
    """
    plan = plan or {}
    targets: list[dict[str, str]] = []
    for word in plan.get("_targets") or []:
        if not isinstance(word, dict):
            continue
        de = str(word.get("lemma") or "").strip()
        en = str(word.get("gloss") or "").strip()
        if de and en and not en.startswith("["):
            targets.append({"de": de, "en": en})
    options: list[dict[str, str]] = []
    for option in plan.get("options") or []:
        if not isinstance(option, dict):
            continue
        de = str(option.get("de") or "").strip()
        en = str(option.get("en") or "").strip()
        if de and en:
            options.append({"de": de, "en": en})
    return {"targets": targets, "options": options}


def open_day(conn: sqlite3.Connection, day_number: int | None = None) -> Day:
    """Today's episode, opened with its planned scene if it does not exist yet."""
    row = (
        conn.execute(
            "SELECT * FROM story_day WHERE status = 'open' ORDER BY day_number DESC LIMIT 1"
        ).fetchone()
        if day_number is None
        else conn.execute("SELECT * FROM story_day WHERE day_number = ?", (day_number,)).fetchone()
    )

    if row is None:
        highest = conn.execute("SELECT coalesce(max(day_number), 0) FROM story_day").fetchone()[0]
        number = day_number or highest + 1
        scene = storyplan.scene(number)
        targets = _targets(conn, day_number=number)
        opened = {
            "day": number,
            "date": date_type.today().isoformat(),
            "title": scene.title,
            "setting": scene.setting,
            "npc": scene.npc,
            "theme": scene.theme,
            "target_ids": [r["item_id"] for r in targets],
        }
        ts = events.now()
        events.append(conn, "day_opened", opened, ts=ts)
        project.apply(conn, ts, "day_opened", opened)
        conn.commit()
        row = conn.execute("SELECT * FROM story_day WHERE day_number = ?", (number,)).fetchone()

    day = _load(conn, row)
    if not day.turns:
        for ord_, line in enumerate(_opening(conn, day), start=1):
            _save_turn(conn, day.day_number, ord_, line)
        day = _load(
            conn, conn.execute("SELECT * FROM story_day WHERE id = ?", (day.id,)).fetchone()
        )
    return day


def _opening(conn: sqlite3.Connection, day: Day) -> list[Turn]:
    """The planned opening lines, written and checked by the story workshop.

    Without a plan for the day, the other character opens the scene live, as
    every day did before the story was planned.
    """
    plan = storyplan.day_plan(day.day_number)
    if not plan:
        return [_npc_turn(conn, day, [])]
    people = storyplan.cast()
    return [
        Turn(
            "learner" if line["speaker"] == "learner" else "npc",
            line["de"],
            line["en"],
            provenance=STORY,
            validated=True,
        )
        for line in plan["opening"]
        if line["speaker"] == "learner" or line["speaker"] in people
    ]


def _load(conn: sqlite3.Connection, row: sqlite3.Row) -> Day:
    turns = [
        Turn(
            speaker=t["speaker"],
            de=t["de"],
            en=t["en"] or "",
            correction=t["correction"] or "",
            learner_input=t["learner_input"] or "",
            input_lang=t["input_lang"] or "",
            ord=t["ord"],
            provenance=t["provenance"] or "",
            validated=bool(t["validated"]),
        )
        for t in conn.execute(
            "SELECT * FROM story_turn WHERE day_id = ? ORDER BY ord", (row["id"],)
        )
    ]
    return Day(
        id=row["id"],
        day_number=row["day_number"],
        title=row["title"],
        setting_de=row["setting_de"],
        setting_en=row["setting_en"],
        npc_name=row["npc_name"],
        npc_role=row["npc_role"],
        theme=row["theme"],
        status=row["status"],
        turns=turns,
    )


def _save_turn(conn: sqlite3.Connection, day_number: int, ord_: int, turn: Turn) -> None:
    """A line of the conversation is a fact: an event, then its projection."""
    payload = {
        "day": day_number,
        "ord": ord_,
        "speaker": turn.speaker,
        "de": turn.de,
        "en": turn.en,
        "learner_input": turn.learner_input,
        "input_lang": turn.input_lang,
        "correction": turn.correction,
        "provenance": turn.provenance,
        "validated": turn.validated,
        "item_ids": linked_items(conn, turn.de),
    }
    ts = events.now()
    events.append(conn, "story_turn", payload, ts=ts)
    project.apply(conn, ts, "story_turn", payload)
    conn.commit()


def _history(day: Day, limit: int = 10) -> str:
    lines = []
    for turn in day.turns[-limit:]:
        who = day.npc_name if turn.speaker == "npc" else "Er"
        lines.append(f"{who}: {turn.de}")
    return "\n".join(lines)


def _npc_turn(conn: sqlite3.Connection, day: Day, targets: list[sqlite3.Row]) -> Turn:
    plan = storyplan.day_plan(day.day_number) or {}
    brief = " ".join(
        part
        for part in (
            plan.get("npc_brief_en", ""),
            f"Today's mission for him: {plan['main_mission_en']}" if plan else "",
            f"Where the story is: {plan['summary_en']}" if plan else "",
        )
        if part
    )
    scene = agent_service.Scene(
        day.setting_de, day.npc_name, day.theme, _vocab_line(targets), brief
    )
    answer = agent_service.npc_line(conn, scene, _history(day) if day.turns else "")
    if answer.output is None:
        return Turn(
            "npc",
            "Entschuldigung, wie bitte?",
            "Sorry, what was that?",
            provenance="template",
            validated=True,
        )
    return Turn(
        "npc",
        answer.output.de,
        answer.output.en,
        provenance=answer.provenance,
        validated=True,
        new_words=answer.new_words,
    )


def _render_learner(conn: sqlite3.Connection, day: Day, english: str) -> Turn:
    """He said it in English; his character says it in German."""
    answer = agent_service.learner_line(
        conn, setting=day.setting_de, npc=day.npc_name, english=english
    )
    if answer.output is None:
        return Turn(
            "learner",
            english,
            english,
            learner_input=english,
            input_lang="en",
            provenance="template",
            correction="Could not render that — try shorter English.",
        )
    return Turn(
        "learner",
        answer.output.de,
        english,
        correction=answer.output.note,
        learner_input=english,
        input_lang="en",
        provenance=answer.provenance,
        validated=True,
        new_words=answer.new_words,
    )


def _check_learner(conn: sqlite3.Connection, german: str) -> Turn:
    """He attempted German; correct it and name the rule."""
    result = explain.correct(german)
    if result.get("error"):
        return Turn(
            "learner",
            german,
            "",
            correction="Could not check this sentence.",
            learner_input=german,
            input_lang="de",
            provenance="none",
        )
    note = " · ".join(
        f"{e['span']} → {e['correction']} ({e['rule_id']})" for e in result["errors"][:2]
    )
    corrected = result["corrected_sentence"] or german
    return Turn(
        "learner",
        corrected,
        "",
        correction=note,
        learner_input=german,
        input_lang="de",
        provenance=result["provenance"],
        # The correction model writes this sentence, so it passes the same check as
        # every other generated line before it counts as German he can learn from.
        validated=lexicon.check(corrected, lexicon.build(conn)).ok,
    )


def speak(
    conn: sqlite3.Connection,
    text: str,
    session_id: int | None = None,
    day_number: int | None = None,
) -> dict[str, Any]:
    """The learner's half of an exchange, and nothing else.

    Split from the reply on purpose. Doing both in one request meant two model
    calls before anything reached the screen — four or five seconds where the
    learner had spoken and the scene showed nothing, and then his line and the
    answer appeared together. Conversation does not work like that, and neither
    does an animation that has to know who is talking.

    Now his sentence lands as soon as it exists, the scene can play it, and the
    other character is fetched separately while it does.
    """
    day = open_day(conn, day_number)
    language = detect_language(text)
    learner = _check_learner(conn, text) if language == "de" else _render_learner(conn, day, text)

    _save_turn(conn, day.day_number, len(day.turns) + 1, learner)
    _log_production(conn, session_id, _targets(conn, day_number=day.day_number), learner)

    return {
        "turn": learner.__dict__,
        "day_number": day.day_number,
        "turns_used": day.learner_turns + 1,
        "turns_target": TURNS_PER_DAY,
    }


def reply(conn: sqlite3.Connection, day_number: int | None = None) -> dict[str, Any]:
    """The other character's answer. Fetched after the learner's line is on screen."""
    day = open_day(conn, day_number)
    npc = _npc_turn(conn, day, _targets(conn, day_number=day.day_number))
    _save_turn(conn, day.day_number, len(day.turns) + 1, npc)

    return {
        "turn": npc.__dict__,
        "day_number": day.day_number,
        "turns_used": day.learner_turns,
        "turns_target": TURNS_PER_DAY,
        "complete": day.complete,
    }


def say(
    conn: sqlite3.Connection,
    text: str,
    session_id: int | None = None,
    day_number: int | None = None,
) -> dict[str, Any]:
    """Both halves in one call. Kept for scripts and tests; the UI uses the split."""
    spoken = speak(conn, text, session_id, day_number)
    answered = reply(conn, day_number)
    return {
        "learner": spoken["turn"],
        "npc": answered["turn"],
        "turns_used": answered["turns_used"],
        "turns_target": TURNS_PER_DAY,
        "complete": answered["complete"],
        "day_number": answered["day_number"],
    }


def _log_production(
    conn: sqlite3.Connection, session_id: int | None, targets: list[sqlite3.Row], turn: Turn
) -> None:
    """Credit target words the learner's own sentence used.

    Rung 3 when he wrote the German himself; rung 2 when he wrote English and
    read the German back. Both are real exposure, and they are not worth the
    same, so they are not recorded as if they were.
    """
    # An unchecked or unrendered sentence says nothing about what he knows.
    if not targets or not turn.validated:
        return
    lex = lexicon.build(conn)
    used = detect_targets(turn.de, targets, lex)
    rung = 3 if turn.input_lang == "de" else 2
    # German he wrote with errors is a miss. A line he wrote in English and read back
    # is not: what the renderer adds to `correction` then is a tip, not an error.
    correct = turn.input_lang != "de" or not turn.correction
    for row in targets:
        if row["lemma"] not in used:
            continue
        events.append(
            conn,
            "attempt",
            {
                "session_id": session_id,
                "item_id": row["item_id"],
                "modality": row["modality"],
                "rung": rung,
                "task_type": f"story_{turn.input_lang or 'en'}",
                "exercise_id": None,
                "response": turn.de[:200],
                "correct": correct,
                "grade": events.GOOD if correct else events.AGAIN,
                "latency_ms": None,
            },
        )


def day_vocabulary(conn: sqlite3.Connection, day_number: int) -> list[dict]:
    """Every word used in a day's conversation, with its entry.

    This is the join that makes the other modules context-anchored: Lesen,
    Hören, Schreiben and Sprechen for a given day draw from here rather than
    from the global item pool, so the learner meets the same words again in a
    different task while the scene is still vivid.
    """
    rows = conn.execute(
        """SELECT t.de FROM story_turn t JOIN story_day d ON d.id = t.day_id
           WHERE d.day_number = ?""",
        (day_number,),
    ).fetchall()
    seen: dict[str, dict] = {}
    for row in rows:
        for word in explain.literal(conn, row["de"]):
            if word["found"] and word["lemma"] not in seen:
                seen[word["lemma"]] = word
    return list(seen.values())


def transcript(conn: sqlite3.Connection, day_number: int) -> str:
    day_row = conn.execute(
        "SELECT id FROM story_day WHERE day_number = ?", (day_number,)
    ).fetchone()
    if day_row is None:
        return ""
    return "\n".join(
        r["de"]
        for r in conn.execute(
            "SELECT de FROM story_turn WHERE day_id = ? ORDER BY ord", (day_row["id"],)
        )
    )
