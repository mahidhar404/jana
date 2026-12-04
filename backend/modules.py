"""The four Goethe B1 exam modules: Lesen, Hören, Schreiben, Sprechen.

Each module is a thin composition of parts that already exist — the scheduler
picks what to practise, backend/generation.py produces material that backend/lexicon.py
has checked against the syllabus, and backend/grader.py marks what can be marked without a
model. Nothing here re-implements those.

Audio without an audio stack
----------------------------
Hören and Sprechen normally need a speech pipeline: ffmpeg, an ASR model, a TTS
voice. None of that is installed, and installing it is a multi-hour detour that
would have delayed every other module.

The browser already ships both. `SpeechSynthesis` has German voices on macOS,
and `SpeechRecognition` does German dictation. So the server sends *text* and
the client speaks it; the client transcribes speech and sends *text* back. The
audio never crosses the wire and the server needs no audio stack at all.

The trade is honest and worth naming: browser ASR is weaker than whisper
large-v3 and will mis-hear a beginner's accent, so Sprechen scoring here is
indicative rather than exam-grade. It is the right call anyway, because a
mediocre speaking loop used daily beats an excellent one that ships in November.
The interface is text either way, so swapping whisper in later changes one
adapter and nothing else.
"""

from __future__ import annotations

import random
import sqlite3
from dataclasses import dataclass, field
from typing import Any

from backend import agent_service, events, grader
from backend.generation import Generated, due_words, generate, scene, scene_hint, vocab_line

# Which exercise comes up next. Variety, not security, so the standard generator.
pick = random.Random().choice  # noqa: S311 - choosing a practice task, not a secret

SCHREIBEN_MIN_WORDS = 40
SCHREIBEN_MAX = 20  # four criteria, each marked 0-5
SPRECHEN_MAX = 10
# A dictation counts as heard when four words in five are right: a beginner's
# typing slips should not fail a sentence they understood.
HOEREN_PASS = 0.8

QUESTIONS_CONTRACT = """Reply with JSON only:
{"%s": "<German text>",
 "en": "<natural English, one sentence per German sentence, same order>",
 "questions": [{"q": "<question or statement in German>", "en": "<English>",
                "options": ["<a>", "<b>", "<c>"],
                "options_en": ["<a in English>", "<b in English>", "<c in English>"],
                "answer": "<the correct option, copied exactly>"}]}"""
TRUE_FALSE = (
    'Each statement has the options ["richtig", "falsch"] and its answer is one of them. '
    'options_en is ["right", "wrong"].'
)


@dataclass
class Material:
    """Something to read, hear, write about or say."""

    text: str
    translation: str = ""
    questions: list[dict[str, Any]] = field(default_factory=list)
    item_ids: list[int] = field(default_factory=list)
    provenance: str = "template"
    validated: bool = False
    coverage: float = 0.0
    new_words: list[str] = field(default_factory=list)


def _material(made: Generated, words: list[sqlite3.Row], text_key: str = "text") -> Material:
    body = made.body or {}
    return Material(
        text=str(body.get(text_key, "")),
        translation=str(body.get("en", "")),
        questions=list(body.get("questions", [])),
        item_ids=[r["item_id"] for r in words],
        provenance=made.provenance,
        validated=True,
        coverage=made.coverage,
        new_words=made.new_words,
    )


# --------------------------------------------------------------------- Lesen
def lesen(conn: sqlite3.Connection, day: int | None = None) -> Material:
    words = due_words(conn, day=day)
    instruction = (
        "You write reading-comprehension material for a Goethe B1 candidate who "
        "is currently a beginner.\n"
        "Write a SHORT German passage of 3-4 sentences about everyday life — "
        "an Indian software engineer preparing to move to Germany.\n"
        "Use ONLY simple A1-A2 vocabulary. Short sentences.\n"
        f"{scene_hint(conn, day)}"
        f"Work in these words if you can: {vocab_line(words)}.\n"
        "Then write exactly 2 comprehension questions in German, each with 3 "
        "options, one correct."
    )
    made = generate(conn, instruction, QUESTIONS_CONTRACT % "text")
    if made.body is None:
        return Material(
            text="Ich wohne in Indien. Ich lerne Deutsch. Ich möchte nach Deutschland fahren.",
            translation="I live in India. I am learning German. I want to go to Germany.",
            questions=[
                {
                    "q": "Wo wohne ich?",
                    "en": "Where do I live?",
                    "options": ["in Indien", "in Deutschland", "in Berlin"],
                    "options_en": ["in India", "in Germany", "in Berlin"],
                    "answer": "in Indien",
                }
            ],
            item_ids=[r["item_id"] for r in words],
            provenance="template",
            validated=True,
            coverage=1.0,
        )
    return _material(made, words)


def _lesen_teil1(conn: sqlite3.Connection, day: int | None) -> Material:
    words = due_words(conn, day=day)
    instruction = (
        "You write reading-comprehension material for a Goethe B1 candidate who "
        "is currently a beginner.\n"
        "Write a SHORT German blog post or email of 3-4 sentences.\n"
        "Use ONLY simple A1-A2 vocabulary.\n"
        f"Work in these words if you can: {vocab_line(words)}.\n"
        "Then write exactly 2 true/false (richtig/falsch) statements in German "
        "based on the text."
    )
    made = generate(conn, instruction, f"{QUESTIONS_CONTRACT % 'text'}\n{TRUE_FALSE}")
    return lesen(conn, day) if made.body is None else _material(made, words)


def _lesen_teil3(conn: sqlite3.Connection, day: int | None) -> Material:
    words = due_words(conn, day=day)
    instruction = (
        "You write reading-comprehension material for a Goethe B1 candidate who "
        "is a beginner.\n"
        "Write 3 short German classified ads or notices (Anzeigen), separated by "
        "blank lines. Use simple A1-A2 vocabulary.\n"
        f"Work in these words if you can: {vocab_line(words)}.\n"
        "Then write 3 matching questions, e.g. 'Who is looking for a bike?', whose "
        "options are the people in the ads."
    )
    made = generate(conn, instruction, QUESTIONS_CONTRACT % "text")
    return lesen(conn, day) if made.body is None else _material(made, words)


LESEN_TEILE = {1: _lesen_teil1, 2: lesen, 3: _lesen_teil3}


def lesen_teil(conn: sqlite3.Connection, teil: int = 2, day: int | None = None) -> Material:
    return LESEN_TEILE.get(teil, _lesen_teil3)(conn, day)


# --------------------------------------------------------------------- Hören
def hoeren(conn: sqlite3.Connection, day: int | None = None) -> Material:
    """A sentence for the browser to speak. The learner types what he heard."""
    words = due_words(conn, 3, day=day)
    instruction = (
        "You write listening practice for a German beginner.\n"
        "Write ONE short German sentence, 6-10 words, simple A1-A2 vocabulary, "
        "about everyday life.\n"
        f"{scene_hint(conn, day)}"
        f"Use one of these words: {vocab_line(words)}."
    )
    contract = 'Reply with JSON only: {"de": "<the sentence>", "en": "<English>"}'
    made = generate(conn, instruction, contract)
    if made.body is None:
        return Material(
            text="Ich fahre morgen nach Berlin.",
            translation="I am going to Berlin tomorrow.",
            item_ids=[r["item_id"] for r in words],
            provenance="template",
            validated=True,
            coverage=1.0,
        )
    return _material(made, words, "de")


def _hoeren_teil1(conn: sqlite3.Connection, day: int | None) -> Material:
    words = due_words(conn, 3, day=day)
    instruction = (
        "You write listening practice for a German beginner.\n"
        "Write a short German announcement (Ansage) of 3-4 sentences.\n"
        "Use ONLY simple A1-A2 vocabulary.\n"
        f"Use some of these words: {vocab_line(words)}.\n"
        "Then write exactly 2 true/false (richtig/falsch) comprehension "
        "statements in German."
    )
    made = generate(conn, instruction, f"{QUESTIONS_CONTRACT % 'de'}\n{TRUE_FALSE}")
    return hoeren(conn, day) if made.body is None else _material(made, words, "de")


def _hoeren_teil2(conn: sqlite3.Connection, day: int | None) -> Material:
    words = due_words(conn, 3, day=day)
    instruction = (
        "You write listening practice for a German beginner.\n"
        "Write a short German dialogue (4-6 lines) between two speakers.\n"
        "Use ONLY simple A1-A2 vocabulary.\n"
        f"Use some of these words: {vocab_line(words)}.\n"
        "Then write exactly 2 multiple-choice comprehension questions in German, "
        "each with 3 options."
    )
    made = generate(conn, instruction, QUESTIONS_CONTRACT % "de")
    return hoeren(conn, day) if made.body is None else _material(made, words, "de")


HOEREN_TEILE = {1: _hoeren_teil1, 2: _hoeren_teil2, 3: hoeren}


def hoeren_teil(conn: sqlite3.Connection, teil: int = 1, day: int | None = None) -> Material:
    """Teil 3 is dictation: one sentence, heard and typed."""
    return HOEREN_TEILE.get(teil, _hoeren_teil2)(conn, day)


def grade_hoeren(heard: str, original: str) -> dict[str, Any]:
    """Word-level comparison. Deterministic — no model needed to diff two strings."""
    said = grader.normalize(heard).split()
    want = grader.normalize(original).split()
    matched = sum(1 for word in want if word in said)
    accuracy = matched / len(want) if want else 0.0
    return {
        "accuracy": round(accuracy, 2),
        "correct": accuracy >= HOEREN_PASS,
        "missed": [w for w in want if w not in said],
        "expected": original,
    }


# ------------------------------------------------------------------ Schreiben
SCHREIBEN_TEIL1_TASKS = [
    (
        "Schreiben Sie eine E-Mail an Ihren Freund. Sie ziehen nach Deutschland.",
        "Write an email to your friend. You are moving to Germany.",
    ),
    (
        "Schreiben Sie eine E-Mail an Ihren Chef. Sie sind krank.",
        "Write an email to your boss. You are ill.",
    ),
    (
        "Schreiben Sie eine E-Mail an Ihren Vermieter. Die Heizung ist kaputt.",
        "Write an email to your landlord. The heating is broken.",
    ),
    (
        "Schreiben Sie eine E-Mail an einen Freund. Sie laden ihn zum Essen ein.",
        "Write an email to a friend. You are inviting him to dinner.",
    ),
]

FORUM_TASK = (
    "In einem Forum lesen Sie einen Beitrag zum Thema '{de}'. Schreiben Sie Ihre Meinung dazu.",
    "In a forum you read a post about '{en}'. Write your opinion.",
)
SCHREIBEN_TEIL2_TASKS = [
    (FORUM_TASK[0].format(de=de), FORUM_TASK[1].format(en=en))
    for de, en in (
        ("Sollen Kinder Handys haben?", "Should children have phones?"),
        ("Soziale Medien", "Social media"),
        ("Online lernen", "Learning online"),
        ("Gesundes Essen", "Healthy eating"),
    )
]

SCHREIBEN_TEIL3_TASKS = [
    (
        "Schreiben Sie einen formellen Brief an ein Sprachinstitut. "
        "Sie möchten einen Deutschkurs besuchen.",
        "Write a formal letter to a language institute. You would like to attend a German course.",
    ),
    (
        "Schreiben Sie eine formelle E-Mail an ein Hotel. Sie möchten sich beschweren.",
        "Write a formal email to a hotel. You would like to complain.",
    ),
    (
        "Schreiben Sie eine formelle E-Mail für eine Bewerbung. Sie suchen einen Job.",
        "Write a formal email for an application. You are looking for a job.",
    ),
    (
        "Schreiben Sie eine formelle E-Mail an Ihren Vermieter. Sie haben eine Bitte.",
        "Write a formal email to your landlord. You have a request.",
    ),
]


SCHREIBEN_TASKS = {1: SCHREIBEN_TEIL1_TASKS, 2: SCHREIBEN_TEIL2_TASKS, 3: SCHREIBEN_TEIL3_TASKS}


def schreiben_prompt(teil: int | None = None) -> tuple[str, str, int]:
    """Returns (task_de, task_en, teil_number), from any Teil when none is given."""
    teil = teil or pick(list(SCHREIBEN_TASKS))
    task, english = pick(SCHREIBEN_TASKS.get(teil, SCHREIBEN_TEIL3_TASKS))
    return task, english, teil


def _fixed_schreiben(teil: int) -> dict[str, Any]:
    task, english, resolved = schreiben_prompt(teil)
    return {"task": task, "en": english, "min_words": SCHREIBEN_MIN_WORDS, "teil": resolved}


def schreiben_task(
    conn: sqlite3.Connection, day: int | None = None, teil: int = 1
) -> dict[str, Any]:
    """A writing task about today's scene, falling back to the fixed Teil bank.

    Anchoring matters more here than anywhere else: writing about the flat he
    was shown this morning recruits the vocabulary he met this morning, while a
    generic "write to your landlord" recruits whatever he happens to remember.
    """
    row = scene(conn, day)
    if row is None:
        return _fixed_schreiben(teil)
    instruction = (
        "You set writing tasks for a Goethe B1 candidate.\n"
        f'He spent today in this scene: "{row["title"]}" — {row["setting_de"]}, '
        f"where he met {row['npc_name']}. Topic: {row['theme']}.\n"
        "Write ONE short email task in German that follows on from that scene. "
        "Simple A1-A2 wording. Two sentences at most.\n"
        f"He should be able to use: {vocab_line(due_words(conn, 6, day=day))}."
    )
    contract = (
        'Reply with JSON only: {"task": "<the task, in German>", "en": "<the same in English>"}'
    )
    made = generate(conn, instruction, contract)
    if made.body is None:
        return _fixed_schreiben(teil)
    return {
        "task": str(made.body.get("task", "")),
        "en": str(made.body.get("en", "")),
        "min_words": SCHREIBEN_MIN_WORDS,
        "teil": teil,
        "day": day,
    }


def grade_schreiben(conn: sqlite3.Connection, text: str, teil: int = 1) -> dict[str, Any]:
    """Graded on the authoring model: this needs real German judgement."""
    answer = agent_service.grade_schreiben(conn, text, teil)
    if answer.output is None:
        return {"error": f"grading unavailable: {answer.error}", "tier": answer.provenance}
    result = answer.output.model_dump()
    result["total"] = sum(
        result[k] for k in ("erfuellung", "kohaerenz", "wortschatz", "strukturen")
    )
    result["max"] = SCHREIBEN_MAX
    result["tier"] = answer.provenance
    result["words"] = len(text.split())
    return result


# ------------------------------------------------------------------- Sprechen
SPRECHEN_TEIL1_TASKS = [
    {
        "scenario": "Sie und Ihr Freund möchten zusammen eine Geburtstagsparty organisieren.",
        "en": "You and your friend want to organize a birthday party together.",
        "points": ["Wann?", "Wo?", "Essen und Trinken?", "Musik?", "Gäste?"],
        "points_en": ["When?", "Where?", "Food and drink?", "Music?", "Guests?"],
    },
    {
        "scenario": "Sie und Ihr Kollege möchten einen Ausflug machen.",
        "en": "You and your colleague want to take a trip.",
        "points": ["Wohin?", "Wann?", "Verkehrsmittel?", "Aktivitäten?", "Kosten?"],
        "points_en": ["Where to?", "When?", "Transport?", "Activities?", "Cost?"],
    },
    {
        "scenario": "Sie und ein Freund möchten eine Lerngruppe gründen.",
        "en": "You and a friend want to start a study group.",
        "points": ["Welches Fach?", "Wie oft?", "Wo?", "Wer noch?", "Materialien?"],
        "points_en": ["Which subject?", "How often?", "Where?", "Who else?", "Materials?"],
    },
    {
        "scenario": "Sie ziehen um und brauchen Hilfe von einem Freund.",
        "en": "You are moving and need help from a friend.",
        "points": [
            "Wann?",
            "Was transportieren?",
            "Wer hilft noch?",
            "Essen für Helfer?",
            "Fahrzeug?",
        ],
        "points_en": [
            "When?",
            "What to transport?",
            "Who else is helping?",
            "Food for the helpers?",
            "A vehicle?",
        ],
    },
]

SPRECHEN_TEIL2_TASKS = [
    {
        "topic": "Haustiere",
        "en": "Pets",
        "keywords": ["Vorteile", "Nachteile", "persönliche Erfahrung", "Situation in Ihrem Land"],
        "keywords_en": [
            "Advantages",
            "Disadvantages",
            "Personal experience",
            "The situation in your country",
        ],
    },
    {
        "topic": "Sport",
        "en": "Sport",
        "keywords": [
            "Warum wichtig?",
            "Welche Sportarten?",
            "persönliche Erfahrung",
            "Situation in Ihrem Land",
        ],
        "keywords_en": [
            "Why it matters",
            "Which sports?",
            "Personal experience",
            "The situation in your country",
        ],
    },
    {
        "topic": "Sprachen lernen",
        "en": "Learning languages",
        "keywords": [
            "Vorteile",
            "Wie am besten?",
            "persönliche Erfahrung",
            "Situation in Ihrem Land",
        ],
        "keywords_en": [
            "Advantages",
            "The best way?",
            "Personal experience",
            "The situation in your country",
        ],
    },
    {
        "topic": "Stadt oder Land",
        "en": "City or countryside",
        "keywords": [
            "Vorteile Stadt",
            "Vorteile Land",
            "persönliche Erfahrung",
            "Situation in Ihrem Land",
        ],
        "keywords_en": [
            "Advantages of the city",
            "Advantages of the countryside",
            "Personal experience",
            "The situation in your country",
        ],
    },
]

SPRECHEN_TEIL3_PROMPTS = [
    (
        "Stellen Sie sich vor. Wie heißen Sie? Woher kommen Sie?",
        "Introduce yourself. What is your name? Where are you from?",
    ),
    (
        "Erzählen Sie über Ihren Tag. Was machen Sie heute?",
        "Talk about your day. What are you doing today?",
    ),
    ("Warum lernen Sie Deutsch?", "Why are you learning German?"),
    ("Beschreiben Sie Ihre Familie.", "Describe your family."),
    ("Was essen Sie gern? Warum?", "What do you like to eat? Why?"),
]


def _fixed_sprechen(teil: int) -> dict[str, Any]:
    prompt, english = pick(SPRECHEN_TEIL3_PROMPTS)
    return {"prompt": prompt, "en": english, "teil": teil}


def sprechen_task(
    conn: sqlite3.Connection, day: int | None = None, teil: int = 3
) -> dict[str, Any]:
    """A speaking prompt about today's scene."""
    row = scene(conn, day)
    if row is None:
        return _fixed_sprechen(teil)
    instruction = (
        "You set speaking prompts for a Goethe B1 candidate.\n"
        f'He spent today in this scene: "{row["title"]}" — {row["setting_de"]}, '
        f"where he met {row['npc_name']}.\n"
        "Write ONE short German question asking him to talk about it. "
        "Simple A1-A2 wording, one sentence."
    )
    contract = (
        'Reply with JSON only: {"prompt": "<the question in German>", '
        '"en": "<the same in English>"}'
    )
    made = generate(conn, instruction, contract)
    if made.body is None:
        return _fixed_sprechen(teil)
    return {
        "prompt": str(made.body.get("prompt", "")),
        "en": str(made.body.get("en", "")),
        "teil": teil,
        "day": day,
    }


SPRECHEN_TASKS: dict[int, list[dict[str, Any]]] = {
    1: SPRECHEN_TEIL1_TASKS,
    2: SPRECHEN_TEIL2_TASKS,
    3: [{"prompt": prompt, "en": en} for prompt, en in SPRECHEN_TEIL3_PROMPTS],
}


def sprechen_prompt(teil: int | None = None) -> dict[str, Any]:
    """The prompt data for a Teil, from any Teil when none is given."""
    teil = teil if teil in SPRECHEN_TASKS else pick(list(SPRECHEN_TASKS))
    return {"teil": teil, "data": pick(SPRECHEN_TASKS[teil])}


def grade_sprechen(
    conn: sqlite3.Connection, transcript: str, prompt: str, teil: int = 3
) -> dict[str, Any]:
    answer = agent_service.grade_sprechen(conn, transcript, prompt, teil)
    if answer.output is None:
        return {"error": f"grading unavailable: {answer.error}", "tier": answer.provenance}
    return {
        **answer.output.model_dump(),
        "max": SPRECHEN_MAX,
        "tier": answer.provenance,
        "transcript": transcript,
    }


@dataclass
class ModuleAttempt:
    """One answer to an exam-module exercise, and the items it practised."""

    session_id: int | None
    item_ids: list[int]
    module: str
    correct: bool
    response: str


def log_module_attempt(conn: sqlite3.Connection, attempt: ModuleAttempt) -> None:
    """Exam-module work feeds the same learner model as the drills."""
    for item_id in attempt.item_ids:
        events.append(
            conn,
            "attempt",
            {
                "session_id": attempt.session_id,
                "item_id": item_id,
                "modality": "text",
                "rung": 4,
                "task_type": attempt.module,
                "exercise_id": None,
                "response": attempt.response[:200],
                "correct": attempt.correct,
                "grade": events.GOOD if attempt.correct else events.AGAIN,
                "latency_ms": None,
            },
        )
