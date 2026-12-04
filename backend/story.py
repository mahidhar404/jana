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

The live reply is one DeepSeek call through `authoring()` (Gemma only when
that call returns nothing). The prompt carries the place, the cast, the
mission, the written opening, every target word for the day, and the whole
transcript, including what he meant in English. A legal line that uses none of
the still-unused targets is sent back once. Turns are read in log order: a
later event that reuses an ordinal is not projected, because sorting on `ord`
alone once zipped stray lines into the opening.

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

# One still-unused target per NPC line, while any remain. The opening is
# already required to spend half the day's words; the live replies spend the
# rest. Asking for all of them in one line turns the character into a word
# list, and "if you can" was measured to spend none (day 1, 4 Dec 2026: eight
# words in the prompt, zero in the reply).
UNUSED_PER_LINE = 1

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
    recalled = recall_targets(conn, day_number)
    # A written day's words were chosen with its scene: eight new and up to four
    # brought back. All of them are the day's, and none is cut to make room.
    # Cutting the list to `limit` once dropped half of a later day's new words,
    # so they were never recorded as met and never became flashcards.
    planned = plan_targets(conn, day_number)
    if planned:
        have = {r["item_id"] for r in planned}
        return planned + [r for r in recalled if r["item_id"] not in have]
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


def word_used(lemma: str, german: str) -> bool:
    """Whether a lemma appears in the German, including an inflected form.

    The article is not the word. A diminutive is a different lemma: Brötchen
    does not count as Brot.
    """
    skipped = {"der", "die", "das", "sich"}
    words = [part for part in lemma.split() if part.casefold() not in skipped]
    if not words:
        return False
    head = frozenset({lexicon.fold_word(words[-1])})
    return any(lexicon.is_known(token, head) for token in lexicon.WORD.findall(german))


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


class DayLocked(Exception):
    """A day past the one he is on must not be written into the log.

    The map already refuses the tap. `GET /api/story?day=N` used to append
    `day_opened` for any N, so the request itself skipped ahead.
    """

    def __init__(self, day: int, next_day: int | None) -> None:
        self.day = day
        self.next_day = next_day
        detail = f"day {day} is locked"
        if next_day is not None:
            detail = f"{detail}; day {next_day} opens next"
        super().__init__(detail)


def count_learner_turns(conn: sqlite3.Connection, day_id: int) -> int:
    """His own lines. A planned opening line given to his character does not count."""
    return conn.execute(
        """SELECT count(*) FROM story_turn
           WHERE day_id = ? AND speaker = 'learner' AND coalesce(provenance, '') != ?""",
        (day_id, STORY),
    ).fetchone()[0]


def _next_unopened(conn: sqlite3.Connection) -> int | None:
    """The first day that does not exist yet, once every earlier day is finished."""
    rows = conn.execute("SELECT id, day_number FROM story_day").fetchall()
    by_number = {int(row["day_number"]): int(row["id"]) for row in rows}
    for number in range(1, storyplan.DAYS + 1):
        day_id = by_number.get(number)
        if day_id is None:
            return number
        if count_learner_turns(conn, day_id) < TURNS_PER_DAY:
            return None
    return None


def episode_targets(plan: dict[str, Any] | None) -> list[dict[str, str]]:
    """The day's words with their English, for the episode screen.

    A placeholder gloss (`[…]`) is not English a learner can use, so that word
    is left out rather than shown with brackets.
    """
    targets: list[dict[str, str]] = []
    for word in (plan or {}).get("_targets") or []:
        if not isinstance(word, dict):
            continue
        de = str(word.get("lemma") or "").strip()
        en = str(word.get("gloss") or "").strip()
        if de and en and not en.startswith("["):
            targets.append({"de": de, "en": en})
    return targets


def open_day(conn: sqlite3.Connection, day_number: int | None = None) -> Day:
    """Today's episode, opened with its planned scene if it does not exist yet."""
    if day_number is not None and not 1 <= day_number <= storyplan.DAYS:
        raise ValueError(f"day {day_number} is outside the story")
    row = (
        conn.execute(
            "SELECT * FROM story_day WHERE status = 'open' ORDER BY day_number DESC LIMIT 1"
        ).fetchone()
        if day_number is None
        else conn.execute("SELECT * FROM story_day WHERE day_number = ?", (day_number,)).fetchone()
    )

    if row is None:
        allowed = _next_unopened(conn)
        if day_number is None:
            if allowed is None:
                raise DayLocked(storyplan.DAYS, None)
            number = allowed
        elif allowed != day_number:
            raise DayLocked(day_number, allowed)
        else:
            number = day_number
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


def _within_vocabulary(german: str, allowed: frozenset[str]) -> bool:
    """The workshop's bar: one unfamiliar word may stand, a second may not.

    A capitalised word that is not a cast or place name counts. Stamping
    `validated=True` without this would speak a day that reached Chroma
    some other way as if the workshop had checked it.
    """
    report = lexicon.check(german, allowed)
    hard = set(report.unknown) | set(report.proper_nouns)
    return len(hard) <= lexicon.TOLERATED_NEW_WORDS


def _story_words(conn: sqlite3.Connection) -> frozenset[str]:
    names = {lexicon.fold_word(name) for name in storyplan.names() | {storyplan.CITY}}
    return lexicon.build(conn) | names


def _opening(conn: sqlite3.Connection, day: Day) -> list[Turn]:
    """The planned opening lines, written and checked by the story workshop.

    Without a plan for the day, the other character opens the scene live, as
    every day did before the story was planned.
    """
    plan = storyplan.day_plan(day.day_number)
    if not plan:
        return [_npc_turn(conn, day, [])]
    people = storyplan.cast()
    allowed = _story_words(conn)
    turns: list[Turn] = []
    for line in plan["opening"]:
        speaker = line["speaker"]
        if speaker != "learner" and speaker not in people:
            continue
        german = line["de"]
        turns.append(
            Turn(
                "learner" if speaker == "learner" else "npc",
                german,
                line["en"],
                provenance=STORY,
                validated=_within_vocabulary(german, allowed),
            )
        )
    return turns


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


_FORMAL = frozenset({"Sie", "Ihnen", "Ihr"})
_INFORMAL = frozenset({"du", "dich", "dir", "dein", "deine", "deinen", "deinem"})
# Curated replies. Three is enough to be a choice and few enough to be a path.
OPTION_COUNT = 3
# The last few of his turns are when the scene lands the ending.
ENDING_TURNS = 3
CHOICE = "choice"
_ARTICLES = frozenset({"der", "die", "das"})


def _next_ord(conn: sqlite3.Connection, day_number: int) -> int:
    """The next free ordinal.

    `len(turns) + 1` collides once a reused ordinal has been dropped from the
    read model: the next line would sort back into the middle of the scene.
    """
    row = conn.execute(
        "SELECT coalesce(max(ord), 0) FROM story_turn WHERE day_id = ?",
        (day_number,),
    ).fetchone()
    return int(row[0]) + 1


def _history(day: Day) -> str:
    """The whole scene, in order, with what he meant in English.

    A short tail used to be the cap. A day is an opening plus twelve exchanges,
    so the cap dropped the welcome and the character answered the middle.
    """
    lines = []
    for turn in day.turns:
        who = day.npc_name if turn.speaker == "npc" else "He"
        line = f"{who}: {turn.de}"
        if turn.speaker == "learner" and turn.learner_input and turn.input_lang == "en":
            line += f"  [he meant: {turn.learner_input}]"
        elif turn.en:
            line += f"  ({turn.en})"
        lines.append(line)
    return "\n".join(lines)


def _word_pairs(plan: dict[str, Any], targets: list[sqlite3.Row]) -> list[tuple[str, str]]:
    """The day's allocated words, or the scheduler's list when the day is unwritten."""
    pairs: list[tuple[str, str]] = []
    seen: set[str] = set()
    for target in plan.get("_targets") or []:
        lemma = str(target.get("lemma") or "").strip()
        if not lemma or lemma.casefold() in seen:
            continue
        seen.add(lemma.casefold())
        pairs.append((lemma, str(target.get("gloss") or "")))
    if pairs:
        return pairs
    for row in targets:
        if str(row["sense_gloss_en"]).startswith("["):
            continue
        surface = f"{row['gender']} {row['lemma']}".strip() if row["gender"] else str(row["lemma"])
        if surface.casefold() in seen:
            continue
        seen.add(surface.casefold())
        pairs.append((surface, str(row["sense_gloss_en"])))
    return pairs


def _vocabulary_brief(pairs: list[tuple[str, str]], spoken: str) -> tuple[str, list[str]]:
    unused_bits: list[str] = []
    used_bits: list[str] = []
    unused: list[str] = []
    for lemma, gloss in pairs:
        shown = f"{lemma} ({gloss})" if gloss else lemma
        if word_used(lemma, spoken):
            used_bits.append(shown)
        else:
            unused.append(lemma)
            unused_bits.append(shown)
    if unused_bits:
        lines = [
            "Still unused today. This line must use at least "
            f"{UNUSED_PER_LINE}, in a natural inflected form: " + "; ".join(unused_bits)
        ]
        if used_bits:
            lines.append(
                "Already spoken in this scene. Do not spend this line only on these "
                "while unused words remain: " + "; ".join(used_bits)
            )
        return "\n".join(lines), unused
    if used_bits:
        return (
            "Every target word has already been spoken. Use one of them again, and not "
            "the same one as your previous line: " + "; ".join(used_bits),
            [],
        )
    return "", []


def _uses_unused(german: str, unused: list[str]) -> bool:
    found = sum(1 for lemma in unused if word_used(lemma, german))
    return found >= min(UNUSED_PER_LINE, len(unused))


def _nudge(previous: str, unused: list[str]) -> str:
    return (
        f"You answered: {previous}\n"
        "That line uses none of today's still-unused words. Say the line again. "
        "Answer what he just said, and use one of these words naturally: " + "; ".join(unused)
    )


def _place_line(day: Day, plan: dict[str, Any]) -> str:
    place = storyplan.places().get(plan.get("place_id", ""), {})
    name = place.get("name_de") or day.setting_de
    description = place.get("description_en") or ""
    return f"{name}. {description}" if description else name


def _cast_line(plan: dict[str, Any], people: dict[str, dict[str, Any]]) -> str:
    ids = list(plan.get("cast_ids") or [])
    npc_id = plan.get("npc_id")
    if npc_id and npc_id not in ids:
        ids.insert(0, npc_id)
    parts = []
    for cid in ids:
        person = people.get(cid)
        if not person:
            continue
        role = person.get("role_en") or ""
        parts.append(f"{person['name']}, {role}".rstrip(", "))
    return "; ".join(parts)


def _opening_text(plan: dict[str, Any], people: dict[str, dict[str, Any]]) -> str:
    lines = []
    for line in plan.get("opening") or []:
        speaker = line.get("speaker")
        who = "He" if speaker == "learner" else people.get(speaker, {}).get("name", speaker)
        german = line.get("de") or ""
        english = line.get("en") or ""
        lines.append(f"{who}: {german}" + (f" ({english})" if english else ""))
    return "\n".join(lines)


def _address(plan: dict[str, Any]) -> str:
    tokens: list[str] = []
    for line in plan.get("opening") or []:
        if line.get("speaker") == "learner":
            continue
        tokens.extend(lexicon.WORD.findall(line.get("de") or ""))
    formal = sum(token in _FORMAL for token in tokens)
    informal = sum(token.casefold() in _INFORMAL for token in tokens)
    if formal and informal:
        return "The opening uses both Sie and du. Keep the form of address from your last line."
    if formal:
        return "Use Sie (formal). Do not switch to du."
    if informal:
        return "Use du (informal). Do not switch to Sie."
    return "Use Sie until the scene has clearly switched to du."


def _brief(plan: dict[str, Any]) -> str:
    parts: list[str] = []
    if plan.get("npc_brief_en"):
        parts.append(f"How you behave: {plan['npc_brief_en']}")
    if plan.get("main_mission_en"):
        parts.append(f"His mission today: {plan['main_mission_en']}")
    sides = [
        str(item.get("title_en"))
        for item in plan.get("side_missions") or []
        if isinstance(item, dict) and item.get("title_en")
    ]
    if sides:
        parts.append("Side missions: " + "; ".join(sides))
    if plan.get("summary_en"):
        parts.append(f"Where the story is: {plan['summary_en']}")
    return "\n".join(parts)


def _live_scene(day: Day, targets: list[sqlite3.Row]) -> tuple[agent_service.Scene, str, list[str]]:
    plan = storyplan.day_plan(day.day_number) or {}
    people = storyplan.cast()
    spoken = " ".join(turn.de for turn in day.turns)
    vocabulary, unused = _vocabulary_brief(_word_pairs(plan, targets), spoken)
    brief = _brief(plan)
    cliff = str(plan.get("cliffhanger_en") or "").strip()
    if cliff:
        # He does not see the ending until the day is complete. The character
        # does, so the scene walks toward it instead of chatting.
        remaining = TURNS_PER_DAY - day.learner_turns
        if remaining <= ENDING_TURNS:
            brief += (
                "\nThis is one of the last turns. Land today's ending now, inside the scene, "
                f"without narrating it from outside: {cliff}"
            )
        else:
            brief += (
                "\nYou are not a free chat. Move one step along his mission toward this ending, "
                f"and do not play the ending yet: {cliff}"
            )
    scene = agent_service.Scene(
        setting=_place_line(day, plan),
        npc=day.npc_name,
        theme=day.theme,
        vocabulary=vocabulary,
        brief=brief,
        cast=_cast_line(plan, people),
        opening=_opening_text(plan, people),
        address=_address(plan),
        mission=str(plan.get("main_mission_en") or ""),
    )
    return scene, _history(day), unused


def _npc_turn(conn: sqlite3.Connection, day: Day, targets: list[sqlite3.Row]) -> Turn:
    scene, history, unused = _live_scene(day, targets)
    answer = agent_service.npc_line(conn, scene, history)
    # One revision when the line is legal German and still ignores the day's
    # remaining words. A second failure keeps the first legal line.
    if answer.output is not None and unused and not _uses_unused(answer.output.de, unused):
        revised = agent_service.npc_line(
            conn, scene, history + "\n\n" + _nudge(answer.output.de, unused)
        )
        if revised.output is not None and _uses_unused(revised.output.de, unused):
            answer = revised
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
    """He said it in English; his character says it in German, inside today's scene."""
    scene, _, _ = _live_scene(day, _targets(conn, day_number=day.day_number))
    answer = agent_service.learner_line(conn, scene, english)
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
            _line_english(conn, german),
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
        _line_english(conn, corrected),
        correction=note,
        learner_input=german,
        input_lang="de",
        provenance=result["provenance"],
        # The correction model writes this sentence, so it passes the same check as
        # every other generated line before it counts as German he can learn from.
        validated=lexicon.check(corrected, lexicon.build(conn)).ok,
    )


def _line_english(conn: sqlite3.Connection, german: str) -> str:
    """A gloss line for German that has no stored translation.

    Unknown words are left out. Inventing an English word for them would be a
    confident wrong meaning under the sentence.
    """
    parts: list[str] = []
    for word in wordlookup.annotate(conn, german):
        gloss = str(word.get("gloss") or "").strip()
        if not gloss or gloss.startswith("["):
            continue
        parts.append(gloss)
    return " ".join(parts)


def _option_frames(lemma: str, gloss: str, beat: int) -> list[tuple[str, str]]:
    """Short lines that can only be said by using the target word.

    The frames are function words plus that one word, so the vocabulary check
    can refuse a line instead of the learner seeing broken German. The check
    knows words, not grammar, so a frame is offered only where its grammar
    holds for every word it can receive:

    - der: nominative only. The accusative is not the lemma for weak and
      adjectival nouns ("den Kollegen", "den Bekannten"), and "den Bekannte"
      would be taught as correct.
    - die and das: the accusative singular is the lemma, so "möchte" and
      "haben" frames are safe. A noun with no article is plural-only ("Eltern")
      and gets none.
    - a verb (its gloss starts with "to"): "Ich möchte" plus the whole lemma,
      "sich" as "mich".
    - anything else, an adjective or an adverb: no frame. A missing option is
      a slower turn; a wrong one is an error he learns.
    """
    parts = [part for part in lemma.split() if part]
    gender = parts[0].casefold() if parts and parts[0].casefold() in _ARTICLES else ""
    head = parts[-1] if parts else lemma
    nice = "" if not gloss or gloss.startswith("[") else gloss.strip()
    shown = nice or head
    if gender == "der":
        frames = [
            (f"Wo ist der {head}?", f"Where is the {shown}?"),
            (f"Ist das der {head}?", f"Is that the {shown}?"),
        ]
    elif gender:
        frames = [
            (f"Wo ist {gender} {head}?", f"Where is the {shown}?"),
            (f"Ich möchte {gender} {head}.", f"I would like the {shown}."),
            (f"Haben Sie {gender} {head}?", f"Do you have the {shown}?"),
        ]
    elif nice.casefold().startswith("to "):
        verb = " ".join("mich" if part == "sich" else part for part in parts)
        meaning = nice[3:].split("/")[0].strip()
        return [(f"Ich möchte {verb}.", f"I would like to {meaning}.")]
    else:
        return []
    start = beat % len(frames)
    return frames[start:] + frames[:start]


class _OptionList:
    """Lines offered this turn, minus any he has already said."""

    def __init__(self, spoken: str, allowed: frozenset[str]) -> None:
        self.spoken = spoken
        self.allowed = allowed
        self.rows: list[dict[str, str]] = []
        self.seen: set[str] = set()

    def add(self, german: str, english: str, target: str) -> bool:
        german = german.strip()
        if not german or german in self.seen or german in self.spoken:
            return False
        if not _within_vocabulary(german, self.allowed):
            return False
        self.seen.add(german)
        self.rows.append({"de": german, "en": english, "target": target})
        return True


def _scripted_line(plan: dict[str, Any], spoken: str) -> tuple[str, str] | None:
    for line in plan.get("opening") or []:
        if line.get("speaker") != "learner":
            continue
        german = str(line.get("de") or "")
        if german and german not in spoken:
            return german, str(line.get("en") or "")
    return None


def speak_options(conn: sqlite3.Connection, day: Day) -> list[dict[str, str]]:
    """The next lines he can say. Each one uses a word this day still owes him.

    The workshop's learner line comes first when he has not said it yet: that
    is the scene's own path. The frames after it are how a target word gets
    said when the opening did not give him the sentence.
    """
    plan = storyplan.day_plan(day.day_number) or {}
    spoken = " ".join(turn.de for turn in day.turns if turn.speaker == "learner")
    pairs = _word_pairs(plan, _targets(conn, day_number=day.day_number))
    unused = [(lemma, gloss) for lemma, gloss in pairs if not word_used(lemma, spoken)] or pairs[:1]
    offered = _OptionList(spoken, _story_words(conn))
    scripted = _scripted_line(plan, spoken)
    if scripted:
        offered.add(scripted[0], scripted[1], "")
    per_word = 2 if len(unused) == 1 else 1
    beat = day.learner_turns
    for lemma, gloss in unused:
        if len(offered.rows) >= OPTION_COUNT:
            break
        added = 0
        for german, english in _option_frames(lemma, gloss, beat):
            if len(offered.rows) >= OPTION_COUNT or added >= per_word:
                break
            if offered.add(german, english, lemma):
                added += 1
        beat += 1
    return offered.rows


def _exchange(conn: sqlite3.Connection, day: Day, turn: Turn, **extra: Any) -> dict[str, Any]:
    fresh = open_day(conn, day.day_number)
    return {
        "turn": turn.__dict__,
        "day_number": day.day_number,
        "turns_used": fresh.learner_turns,
        "turns_target": TURNS_PER_DAY,
        "options": speak_options(conn, fresh),
        **extra,
    }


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

    A line he picks from the curated options is stored as itself. Those lines
    were already checked, and sending them through the correction model would
    rewrite the path.
    """
    day = open_day(conn, day_number)
    chosen = next(
        (option for option in speak_options(conn, day) if option["de"] == text.strip()),
        None,
    )
    if chosen:
        learner = Turn(
            "learner",
            chosen["de"],
            chosen["en"],
            learner_input=text.strip(),
            input_lang="de",
            provenance=CHOICE,
            validated=True,
        )
    else:
        language = detect_language(text)
        learner = (
            _check_learner(conn, text) if language == "de" else _render_learner(conn, day, text)
        )

    _save_turn(conn, day.day_number, _next_ord(conn, day.day_number), learner)
    _log_production(conn, session_id, _targets(conn, day_number=day.day_number), learner)
    return _exchange(conn, day, learner)


def reply(conn: sqlite3.Connection, day_number: int | None = None) -> dict[str, Any]:
    """The other character's answer. Fetched after the learner's line is on screen."""
    day = open_day(conn, day_number)
    npc = _npc_turn(conn, day, _targets(conn, day_number=day.day_number))
    _save_turn(conn, day.day_number, _next_ord(conn, day.day_number), npc)
    return _exchange(conn, day, npc, complete=day.complete)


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
    # A curated choice is recognition with the word supplied, not free production.
    rung = 2 if turn.provenance == CHOICE or turn.input_lang != "de" else 3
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
