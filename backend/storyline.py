"""The story workshop: DeepSeek writes the sixty days, a judge scores them, and
each run keeps a day only if it beats the version already stored.

    uv run python -m backend.storyline bible            # cast, places, 60 outlines
    uv run python -m backend.storyline build            # write every day not yet written
    uv run python -m backend.storyline improve --from 1 --to 60   # one challenger per day
    uv run python -m backend.storyline report           # scores, weakest days and criteria
    uv run python -m backend.storyline export           # context/story.md, to read and review

Why it is built this way
------------------------
The story is generated before the learner arrives, not while he waits: a day's
opening scene is written, checked and judged hours earlier, so day 14 opens in
milliseconds and its German has already passed the vocabulary check. And because
generation is offline, it can be repeated: `improve` writes a challenger for each
day and keeps it only if it wins, so running it again and again makes the story
better and never worse. That is the same champion/challenger gate the Gemma
adapters go through (`train/gate.py`).

How a day is written (agentic RAG, `agent/storyteller.py`)
---------------------------------------------------------
1. Code allocates the day's target words: eight new words close in meaning to the
   day's topic and outline, at the act's level, never given to an earlier day;
   plus up to four words from earlier days at expanding intervals (1, 3, 7, 16, 35
   days back), so the story walks past them again.
2. DeepSeek gets the brief (the premise, today's outline and tomorrow's, the last
   three days as written, the cast, the target words, the grammar focus) and tools
   over the Chroma workspace: `recall_story`, `find_words`, `find_real_german`
   (sentences real speakers said on the course recordings) and `check_german`.
3. It submits; `submit` refuses German outside the learner's vocabulary and
   speakers who are not in the cast, and the model revises.

How a day is judged
-------------------
Two kinds of evidence, because neither is enough alone.

- **Checks, computed** (`Checks`): every German line passes the vocabulary check;
  the speakers are cast; the opening has three to six lines of at most fourteen
  words; how many of the target words the opening uses. A day that fails the
  first two is never stored, whatever the judge thinks.
- **The judge, DeepSeek as LLM-as-judge** (`agent/instructions/story_judge.md`):
  eight criteria scored 1-5 against written anchors: continuity, arc, character,
  level, learning, engagement, authenticity, respect.

`total = 0.7 * judge mean / 5 + 0.3 * checks score`. A challenger replaces the
champion only if it passes the checks and then either wins a head-to-head
comparison asked in both orders (A/B and B/A, which cancels the judge's habit of
preferring whichever version it read first), or splits it and scores at least
MARGIN higher. A judge that is the same model as the writer prefers its own
style; the head-to-head and the computed checks are the guard against that, and
the rubric is a draft for Mahi to change.

Everything is kept: each draft, its checks, its verdict and the decision go to
`story_runs` (append-only), so the improvement is visible run by run.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import statistics
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from backend import agent_service, lexicon, store, storyplan
from backend.agent_service import DayPlan, StoryBible, StoryVerdict
from backend.db import connect, init_db
from backend.story import REVIEW_OFFSETS

RUBRIC = (
    "continuity",
    "arc",
    "character",
    "level",
    "learning",
    "engagement",
    "authenticity",
    "respect",
)
JUDGE_WEIGHT = 0.7
CHECKS_WEIGHT = 0.3
MARGIN = 0.02
NEW_WORDS_PER_DAY = 8
REVIEW_WORDS_PER_DAY = 4
OPENING_LINES = (3, 6)
MAX_LINE_WORDS = 14
# A day must use at least this share of its words in the opening. Without it the
# first build accepted a day that used none of its eight (day 11): a day that
# teaches no new word breaks i+1, whatever the judge thinks of the story.
MIN_COVERAGE = 0.5
LEVELS = {1: ["A1"], 2: ["A1"], 3: ["A1", "A2"], 4: ["A1", "A2"], 5: ["A1", "A2", "B1"]}
LEVELS[6] = LEVELS[5]
BIBLE_ATTEMPTS = 2
# Below this a recorded sentence is about something else; it would mislead the writer.
REAL_GERMAN_SIMILARITY = 0.5

PROTAGONIST_BRIEF = (
    "The hero is a software engineer in his late twenties from India, who has a job "
    f"offer in {storyplan.CITY} and lands there on day 1 knowing only a few words of "
    "German. The reader plays him; he is called 'learner' in scene lines. Choose "
    "everyone else, including the woman he will marry."
)


# ------------------------------------------------------------------ checks
@dataclass
class Checks:
    german_ok: bool
    cast_ok: bool
    shape_ok: bool
    target_coverage: float
    unknown: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    taught: bool = True

    @property
    def eligible(self) -> bool:
        return self.german_ok and self.cast_ok and self.taught

    @property
    def score(self) -> float:
        return (self.target_coverage + float(self.shape_ok) + float(self.cast_ok)) / 3


def lemma_used(lemma: str, german: str) -> bool:
    """Whether a target word appears in the German, in any inflected form."""
    words = [w for w in lemma.split() if w.lower() not in {"der", "die", "das", "sich"}]
    if not words:
        return False
    head = frozenset({lexicon.fold_word(words[-1])})
    return any(lexicon.is_known(token, head) for token in lexicon.WORD.findall(german))


def outside(german: str, allowed: frozenset[str]) -> list[str]:
    """Words he does not know, names included unless they are the story's own.

    The general check lets any capitalised word after the first through as a
    probable name, so "Eisenbahnverkehrsordnung" mid-sentence passes. In the
    story every name is known in advance (the cast and the places, which
    `allowed` contains), so a capitalised word that is not one counts as unknown.
    """
    report = lexicon.check(german, allowed)
    return sorted(set(report.unknown) | set(report.proper_nouns))


def check_day(
    plan: DayPlan, targets: list[dict[str, Any]], allowed: frozenset[str], cast_ids: set[str]
) -> Checks:
    problems: list[str] = []
    unknown: set[str] = set()
    # The journey map and the episode header show title_de as German the learner
    # can tap. A title that skipped the check would be unvalidated German on day 1.
    title_hard = outside(plan.title_de, allowed)
    if title_hard:
        unknown.update(title_hard)
        problems.append(f"title '{plan.title_de}' uses words outside his vocabulary: {title_hard}")
    for line in plan.opening:
        hard = outside(line.de, allowed)
        if len(hard) > lexicon.TOLERATED_NEW_WORDS:
            unknown.update(hard)
            problems.append(f"'{line.de}' uses words outside his vocabulary: {hard}")
    speakers = {line.speaker for line in plan.opening} | {plan.npc_id}
    strangers = sorted(s for s in speakers - {"learner"} if s not in cast_ids)
    if strangers:
        problems.append(f"speakers not in the cast: {strangers}; use these ids: {sorted(cast_ids)}")
    lo, hi = OPENING_LINES
    long_lines = [line.de for line in plan.opening if len(line.de.split()) > MAX_LINE_WORDS]
    shape_ok = lo <= len(plan.opening) <= hi and not long_lines
    if not shape_ok:
        problems.append(
            f"the opening needs {lo}-{hi} lines of at most {MAX_LINE_WORDS} words"
            + (f"; too long: {long_lines[:2]}" if long_lines else "")
        )
    german = " ".join(line.de for line in plan.opening)
    used = [t["lemma"] for t in targets if lemma_used(t["lemma"], german)]
    coverage = len(used) / len(targets) if targets else 1.0
    taught = coverage >= MIN_COVERAGE
    if not taught:
        missing = [t["lemma"] for t in targets if t["lemma"] not in used]
        need = -(-len(targets) // 2)
        problems.append(
            f"use at least {need} of today's {len(targets)} words in the opening; "
            f"you used {len(used)}. Not yet used: {missing}"
        )
    return Checks(
        not unknown,
        not strangers,
        shape_ok,
        round(coverage, 3),
        sorted(unknown),
        problems,
        taught,
    )


def judge_mean(verdict: StoryVerdict) -> float:
    return statistics.mean(getattr(verdict, name).score for name in RUBRIC)


def total(verdict: StoryVerdict | None, checks: Checks) -> float:
    judged = judge_mean(verdict) / 5 if verdict else 0.0
    return round(JUDGE_WEIGHT * judged + CHECKS_WEIGHT * checks.score, 4)


def replaces(
    challenger: float, champion: float, wins: int, eligible: bool, comparisons: int = 2
) -> bool:
    """The gate. `wins` is how many of the two orderings preferred the challenger."""
    if not eligible:
        return False
    if wins == comparisons:
        return True
    return wins > 0 and challenger >= champion + MARGIN


@dataclass
class Draft:
    """One attempt at a day, as it goes into `story_runs`."""

    day: int
    run: Any  # agent_service.AgentRun
    outcome: str
    plan: dict[str, Any] | None = None
    verdict: StoryVerdict | None = None
    checks: Checks | None = None
    score: float = 0.0
    note: str = ""


# ------------------------------------------------------------------ rendering
def render_day(plan: dict[str, Any], cast: dict[str, dict[str, Any]]) -> str:
    def who(cid: str) -> str:
        return "He" if cid == "learner" else cast.get(cid, {}).get("name", cid)

    lines = [
        f"Day {plan['day']}: {plan['title_de']} ({plan['title_en']}) at {plan['place_id']}",
        f"Topic: {plan['goethe_topic']}. Grammar: {plan['grammar_focus']}",
        f"Summary: {plan['summary_en']}",
        f"Main mission: {plan['main_mission_en']}",
        "Side missions: "
        + "; ".join(f"{m['title_en']}: {m['task_en']}" for m in plan["side_missions"]),
        f"Conversation partner: {who(plan['npc_id'])}. Brief: {plan['npc_brief_en']}",
        "Opening:",
        *(f"  {who(line['speaker'])}: {line['de']}  ({line['en']})" for line in plan["opening"]),
        f"Ending: {plan['cliffhanger_en']}",
    ]
    return "\n".join(lines)


def _outline(book: dict[str, Any], day: int) -> str:
    for entry in book["days"]:
        if entry["day"] == day:
            people = ", ".join(entry["cast_ids"])
            where = f"at {entry['place_id']}, with {people}"
            return f"{entry['title_de']}: {entry['logline_en']} ({where})"
    return "(no outline)"


def _cast_line(book: dict[str, Any]) -> str:
    return "\n".join(
        f"- {c['id']}: {c['name']}, {c['role_en']}. {c['description_en']} "
        f"Wants: {c['goal_en']} (from day {c['first_day']})"
        for c in book["cast"]
    )


def _places_line(book: dict[str, Any]) -> str:
    return "\n".join(f"- {p['id']}: {p['name_de']}. {p['description_en']}" for p in book["places"])


def _words_line(targets: list[dict[str, Any]]) -> str:
    return "\n".join(
        f"- {t['lemma']} ({t['gloss']})"
        + (f" [met on day {t['from_day']}: bring it back]" if t.get("from_day") else "")
        for t in targets
    )


# ------------------------------------------------------------------ the workshop
class Workshop:
    """One story run: a read-model connection, the vocabulary, the bible."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn
        self.book = storyplan.bible()
        self.base_lexicon = lexicon.build(conn)

    # ---------------------------------------------------------- the bible
    def write_bible(self, force: bool = False) -> dict[str, Any]:
        if self.book and not force:
            return self.book
        problem = ""
        for _ in range(BIBLE_ATTEMPTS):
            answer = agent_service.story_bible(storyplan.spine_text(), PROTAGONIST_BRIEF + problem)
            if answer.output is None:
                problem = f"\n\nThe last attempt failed: {answer.error}. Reply with valid JSON."
                continue
            problem_text = bible_problems(answer.output)
            if not problem_text:
                self._save_bible(answer.output)
                return self.book or {}
            problem = f"\n\nThe last attempt had these problems; fix them: {problem_text}"
        raise RuntimeError(f"no usable story bible after {BIBLE_ATTEMPTS} attempts{problem}")

    def _save_bible(self, book: StoryBible) -> None:
        data = book.model_dump()
        records = [
            store.Record(
                "bible",
                f"{book.premise_en} {book.protagonist_en}",
                {"kind": "bible", "json": json.dumps(data, ensure_ascii=False), "at": _now()},
            )
        ]
        records += [
            store.Record(
                f"cast:{c.id}",
                f"{c.name}: {c.role_en}. {c.description_en} Wants: {c.goal_en}",
                {"kind": "cast", "cast_id": c.id, "name": c.name, "first_day": c.first_day},
            )
            for c in book.cast
        ]
        records += [
            store.Record(
                f"place:{p.id}",
                f"{p.name_de}: {p.description_en}",
                {"kind": "place", "place_id": p.id, "name": p.name_de, "first_day": p.first_day},
            )
            for p in book.places
        ]
        store.put("story", records)
        store.append(
            "story_runs",
            [
                store.Record(
                    f"bible:{_now()}",
                    book.premise_en,
                    {"kind": "bible", "json": records[0].metadata["json"]},
                )
            ],
        )
        self.book = data

    # ---------------------------------------------------------- words
    def targets(
        self, day: int, taken: set[int], plans: dict[int, dict[str, Any]]
    ) -> list[dict[str, Any]]:
        book = self.book or {}
        topic, beat = storyplan.SPINE[day - 1]
        query = f"{topic}: {beat}. {_outline(book, day)}"
        levels = LEVELS[storyplan.act_for(day)["id"]]
        hits = store.search("words", query, n=80, where={"cefr": {"$in": levels}})
        fresh: list[dict[str, Any]] = []
        for hit in hits:
            meta = hit["metadata"]
            gloss = str(meta.get("gloss_en", ""))
            if meta["sql_id"] in taken or gloss.startswith("[") or not gloss:
                continue
            lemma = (
                f"{meta['gender']} {meta['lemma']}" if meta.get("gender") else str(meta["lemma"])
            )
            fresh.append({"item_id": meta["sql_id"], "lemma": lemma, "gloss": gloss})
            if len(fresh) == NEW_WORDS_PER_DAY:
                break
        review: list[dict[str, Any]] = []
        for offset in REVIEW_OFFSETS:
            earlier = plans.get(day - offset)
            if not earlier:
                continue
            for word in earlier.get("_targets", [])[:2]:
                if not word.get("from_day") and len(review) < REVIEW_WORDS_PER_DAY:
                    review.append({**word, "from_day": day - offset})
        return fresh + review

    # ---------------------------------------------------------- tools
    def tools(self, day: int) -> list[agent_service.Tool]:
        def recall_story(args: dict[str, Any]) -> list[dict[str, Any]]:
            hits = store.search("story", str(args["query"]), n=8)
            return [
                {"id": h["id"], "text": h["document"][:600]}
                for h in hits
                if h["metadata"].get("kind") != "day" or int(h["metadata"].get("day", 0)) < day
            ]

        def find_words(args: dict[str, Any]) -> list[str]:
            hits = store.search("words", str(args["topic"]), n=int(args.get("n", 12)))
            metas = [h["metadata"] for h in hits]
            return [
                f"{m.get('gender') or ''} {m['lemma']} ({m.get('gloss_en', '')})".strip()
                for m in metas
            ]

        def find_real_german(args: dict[str, Any]) -> list[str]:
            hits = store.search("clips", str(args["query"]), n=8)
            return [h["document"] for h in hits if h["similarity"] > REAL_GERMAN_SIMILARITY]

        def check_german(args: dict[str, Any]) -> dict[str, Any]:
            hard = outside(str(args["text"]), self.allowed())
            return {"ok": len(hard) <= lexicon.TOLERATED_NEW_WORDS, "outside_his_vocabulary": hard}

        def text(name: str, about: str) -> dict[str, Any]:
            return {
                "type": "object",
                "properties": {name: {"type": "string", "description": about}},
                "required": [name],
            }

        Tool = agent_service.Tool
        return [
            Tool(
                "recall_story",
                "Search what already happened in the story, the cast and the places, by meaning.",
                text("query", "what to look for, in English"),
                recall_story,
            ),
            Tool(
                "find_words",
                "Find words from his vocabulary list for a topic.",
                text("topic", "a topic or situation, in English or German"),
                find_words,
            ),
            Tool(
                "find_real_german",
                "Find sentences real German speakers said on recordings, to borrow phrasing.",
                text("query", "the situation or a German sentence"),
                find_real_german,
            ),
            Tool(
                "check_german",
                "Check German text against his vocabulary; lists the words he does not know.",
                text("text", "German text"),
                check_german,
            ),
        ]

    def allowed(self) -> frozenset[str]:
        names = {lexicon.fold_word(n) for n in storyplan.names() | {storyplan.CITY}}
        return self.base_lexicon | names

    # ---------------------------------------------------------- one day
    def brief(
        self,
        day: int,
        targets: list[dict[str, Any]],
        plans: dict[int, dict[str, Any]],
        revise: dict[str, Any] | None,
    ) -> str:
        book = self.book or {}
        act = storyplan.act_for(day)
        topic, beat = storyplan.SPINE[day - 1]
        before = [
            f"Day {n}: {plans[n]['title_en']}. {plans[n]['summary_en']} "
            f"Ending: {plans[n]['cliffhanger_en']}"
            for n in range(max(1, day - 3), day)
            if n in plans
        ]
        grammar = grammar_for(self.conn, day)
        tomorrow = _outline(book, day + 1) if day < storyplan.DAYS else "the story ends today"
        parts = [
            f"PREMISE: {book.get('premise_en', '')}",
            f"HE: {book.get('protagonist_en', '')}",
            f"TODAY: day {day} of 60, act {act['id']} '{act['name']}' "
            f"(days {act['from_day']}-{act['to_day']}). Topic: {topic}. Beat: {beat}.",
            f"TODAY'S OUTLINE: {_outline(book, day)}",
            f"TOMORROW'S OUTLINE (set it up): {tomorrow}",
            "THE STORY SO FAR:\n" + ("\n".join(before) or "(this is the first day)"),
            "CAST:\n" + _cast_line(book),
            "PLACES:\n" + _places_line(book),
            "TARGET WORDS (use at least half in the opening):\n" + _words_line(targets),
            f"GRAMMAR FOCUS: {grammar}",
            f"Write day {day}. Use `day: {day}`, `goethe_topic: {topic}`, "
            f"`grammar_focus: {grammar}`.",
        ]
        if revise:
            parts.append(
                "THE CURRENT VERSION OF THIS DAY (write a better one; keep what works):\n"
                + render_day(revise, {c["id"]: c for c in book.get("cast", [])})
                + f"\nTHE JUDGE SAID: {revise.get('_fix', '')}"
            )
        return "\n\n".join(parts)

    def judge(
        self, day: int, plan: dict[str, Any], plans: dict[int, dict[str, Any]]
    ) -> StoryVerdict | None:
        book = self.book or {}
        cast = {c["id"]: c for c in book.get("cast", [])}
        before = [
            f"Day {n}: {plans[n]['summary_en']} Ending: {plans[n]['cliffhanger_en']}"
            for n in range(max(1, day - 2), day)
            if n in plans
        ]
        topic, beat = storyplan.SPINE[day - 1]
        act = storyplan.act_for(day)["name"]
        tomorrow = _outline(book, day + 1) if day < storyplan.DAYS else "none, the story ends"
        context = "\n".join(
            [
                f"PREMISE: {book.get('premise_en', '')}",
                f"DAY {day} OF 60, act {act}. Topic {topic}. Beat: {beat}.",
                f"OUTLINE: {_outline(book, day)}",
                f"NEXT DAY'S OUTLINE: {tomorrow}",
                "STORY SO FAR:\n" + ("\n".join(before) or "(first day)"),
                "CAST:\n" + _cast_line(book),
            ]
        )
        return agent_service.judge_day(context, render_day(plan, cast)).output

    def compare(self, day: int, champion: dict[str, Any], challenger: dict[str, Any]) -> int:
        """How many of the two orderings prefer the challenger (0, 1 or 2)."""
        cast = {c["id"]: c for c in (self.book or {}).get("cast", [])}
        book = self.book or {}
        context = (
            f"PREMISE: {book.get('premise_en', '')}\nOUTLINE OF DAY {day}: {_outline(book, day)}"
        )
        a, b = render_day(champion, cast), render_day(challenger, cast)
        first = agent_service.compare_days(context, a, b).output
        second = agent_service.compare_days(context, b, a).output
        return int(bool(first and first.better.strip().upper() == "B")) + int(
            bool(second and second.better.strip().upper() == "A")
        )

    def write_day(self, day: int, revise: bool = False) -> dict[str, Any]:
        """Write one challenger for a day, judge it, and keep it if it wins."""
        plans = storyplan.all_days()
        champion = plans.get(day)
        if champion and not revise:
            return {"day": day, "outcome": "exists", "score": champion.get("_score")}
        taken = {
            int(t["item_id"])
            for n, p in plans.items()
            if n != day
            for t in p.get("_targets", [])
            if not t.get("from_day")
        }
        targets = champion["_targets"] if champion else self.targets(day, taken, plans)
        cast_ids = {c["id"] for c in (self.book or {}).get("cast", [])}
        allowed = self.allowed()

        def validate(plan: DayPlan) -> str | None:
            if plan.day != day:
                return f"this is day {day}, not day {plan.day}"
            checks = check_day(plan, targets, allowed, cast_ids)
            refused = not checks.eligible or not checks.shape_ok
            return "; ".join(checks.problems[:4]) if refused else None

        brief = self.brief(day, targets, plans, champion if revise else None)
        run = agent_service.write_day(brief, self.tools(day), validate)
        if run.output is None:
            self._log(Draft(day, run, "failed", note=run.error or ""))
            return {"day": day, "outcome": "failed", "error": run.error}
        plan = {**run.output.model_dump(), "_targets": targets}
        checks = check_day(run.output, targets, allowed, cast_ids)
        verdict = self.judge(day, plan, plans)
        score = total(verdict, checks)
        sound = checks.eligible and verdict is not None
        wins = self.compare(day, champion, plan) if champion is not None else 2
        keep = (
            replaces(score, float(champion.get("_score") or 0), wins, sound)
            if champion is not None
            else sound
        )
        draft = Draft(
            day,
            run,
            "champion" if keep else "kept the champion",
            plan,
            verdict,
            checks,
            score,
            f"wins {wins}/2",
        )
        if keep:
            self._save_day(draft, int((champion or {}).get("_version") or 0) + 1)
        self._log(draft)
        return {
            "day": day,
            "outcome": draft.outcome,
            "score": score,
            "wins": wins,
            "judge": judge_mean(verdict) if verdict else None,
            "coverage": checks.target_coverage,
        }

    def _save_day(self, draft: Draft, version: int) -> None:
        plan = {**(draft.plan or {}), "_fix": draft.verdict.fix_en if draft.verdict else ""}
        document = (
            f"Day {draft.day}: {plan['title_de']} ({plan['title_en']}). "
            f"{plan['summary_en']} Ending: {plan['cliffhanger_en']}"
        )
        meta = {
            "kind": "day",
            "day": draft.day,
            "version": version,
            "score": draft.score,
            "judge": judge_mean(draft.verdict) if draft.verdict else 0.0,
            "coverage": draft.checks.target_coverage if draft.checks else 0.0,
            "json": json.dumps(plan, ensure_ascii=False),
            "verdict": draft.verdict.model_dump_json() if draft.verdict else "",
            "at": _now(),
        }
        store.put("story", [store.Record(f"day:{draft.day}", document, meta)])

    def _log(self, draft: Draft) -> None:
        """Every draft, kept or not, with its checks, verdict and cost."""
        summary = draft.plan["summary_en"] if draft.plan else draft.note
        meta = {
            "kind": "draft",
            "day": draft.day,
            "outcome": draft.outcome,
            "note": draft.note,
            "score": draft.score,
            "plan": json.dumps(draft.plan, ensure_ascii=False) if draft.plan else "",
            "verdict": draft.verdict.model_dump_json() if draft.verdict else "",
            "checks": json.dumps(asdict(draft.checks)) if draft.checks else "",
            "rounds": draft.run.rounds,
            "tools": json.dumps(draft.run.calls),
            "input_tokens": draft.run.input_tokens,
            "output_tokens": draft.run.output_tokens,
            "latency_ms": draft.run.latency_ms,
            "at": _now(),
        }
        record = store.Record(
            f"run:{draft.day:02d}:{_now()}",
            f"Day {draft.day} draft ({draft.outcome}): {summary}",
            meta,
        )
        store.append("story_runs", [record])


def bible_problems(book: StoryBible) -> str:
    problems = []
    if [d.day for d in book.days] != list(range(1, storyplan.DAYS + 1)):
        problems.append(
            f"days must be exactly 1 to {storyplan.DAYS} in order (got {len(book.days)})"
        )
    cast = {c.id for c in book.cast}
    places = {p.id for p in book.places}
    for d in book.days:
        missing = [c for c in d.cast_ids if c not in cast]
        if missing:
            problems.append(f"day {d.day} names cast ids not in the cast: {missing}")
        if d.place_id not in places:
            problems.append(f"day {d.day} uses place {d.place_id!r}, which is not in the places")
    return "; ".join(problems[:8])


def grammar_for(conn: sqlite3.Connection, day: int) -> str:
    """The grammar points in curriculum order, spread across the sixty days."""
    points = conn.execute(
        """SELECT name FROM grammar_point
           ORDER BY coalesce(json_extract(prerequisite_ids, '$.rank'), id)"""
    ).fetchall()
    if not points:
        return "Präsens"
    return str(points[min(len(points) - 1, (day - 1) * len(points) // storyplan.DAYS)]["name"])


def report() -> dict[str, Any]:
    plans = storyplan.all_days()
    verdicts = {}
    for record in store.get("story", where={"kind": "day"}):
        raw = record["metadata"].get("verdict")
        if raw:
            verdicts[int(record["metadata"]["day"])] = StoryVerdict.model_validate_json(str(raw))
    by_criterion = (
        {
            name: round(statistics.mean(getattr(v, name).score for v in verdicts.values()), 2)
            for name in RUBRIC
        }
        if verdicts
        else {}
    )
    scores = {n: p.get("_score") or 0.0 for n, p in plans.items()}
    runs = store.collection("story_runs").count()
    return {
        "days_written": len(plans),
        "mean_score": round(statistics.mean(scores.values()), 4) if scores else None,
        "weakest_days": sorted(scores, key=lambda n: scores[n])[:5],
        "by_criterion": by_criterion,
        "drafts_and_verdicts_kept": runs,
    }


EXPORT = store.ROOT / "context" / "story.md"


def export(path: Path = EXPORT) -> Path:
    """The whole story as one Markdown file, for Mahi to read and review."""
    book = storyplan.bible()
    if book is None:
        raise RuntimeError("no story yet: run `python -m backend.storyline build`")
    cast = {c["id"]: c for c in book["cast"]}
    plans = storyplan.all_days()
    lines = [
        "# The sixty-day story",
        "",
        "Written by DeepSeek inside the spine in `backend/storyplan.py`, judged and kept by",
        "`backend/storyline.py`. Generated: edit the spine or rerun `improve`, not this file.",
        "",
        f"**Premise.** {book['premise_en']}",
        "",
        f"**He.** {book['protagonist_en']}",
        "",
        "## Cast",
        "",
        *(
            f"- **{c['name']}** ({c['id']}), {c['role_en']}, from day {c['first_day']}. "
            f"{c['description_en']} Wants: {c['goal_en']}"
            for c in book["cast"]
        ),
        "",
        "## Places",
        "",
        *(
            f"- **{p['name_de']}** ({p['id']}), from day {p['first_day']}. {p['description_en']}"
            for p in book["places"]
        ),
    ]
    for act in storyplan.ACTS:
        lines += ["", f"## Act {act['id']}: {act['name']} (days {act['from_day']}-{act['to_day']})"]
        for day in range(act["from_day"], act["to_day"] + 1):
            plan = plans.get(day)
            if plan is None:
                lines += ["", f"### Day {day}: not written yet"]
                continue
            lines += [
                "",
                f"### Day {day}: {plan['title_de']} ({plan['title_en']})",
                "",
                f"Score {plan.get('_score')}, version {plan.get('_version')}.",
                "",
                "```",
                render_day(plan, cast),
                "```",
            ]
    path.write_text("\n".join(lines) + "\n")
    return path


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def main() -> None:
    parser = argparse.ArgumentParser(description="Write, judge and improve the sixty-day story.")
    parser.add_argument("command", choices=["bible", "build", "improve", "report", "export"])
    parser.add_argument("--from", dest="first", type=int, default=1)
    parser.add_argument("--to", dest="last", type=int, default=storyplan.DAYS)
    parser.add_argument("--force", action="store_true", help="bible: write a new one")
    args = parser.parse_args()
    if args.command == "report":
        print(json.dumps(report(), indent=2))
        return
    if args.command == "export":
        print(f"written {export()}")
        return
    conn = connect()
    init_db(conn)
    shop = Workshop(conn)
    if args.command == "bible" or shop.book is None:
        shop.write_bible(force=args.force)
        book = shop.book or {}
        print(f"bible: {len(book.get('cast', []))} people, {len(book.get('places', []))} places")
        if args.command == "bible":
            return
    for day in range(args.first, args.last + 1):
        result = shop.write_day(day, revise=args.command == "improve")
        print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
