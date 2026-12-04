"""English under every learner-facing German string.

`en` is the field the episode uses; `translation` is the same string when an
older payload used that name. The bank already stores whichever the authoring
model was asked for, and a block that lines up sentence for sentence is split
onto each sentence.

Anything still missing is a dictionary gloss: the closed class in wordlookup,
then the syllabus. Serving a task does not call a model. A model on the way
out of `/api/teil` would hold every old exercise on the network, and the
English would be unreviewed. Unknown words stay as written rather than being
invented.
"""

from __future__ import annotations

import re
import sqlite3
from typing import Any, TypeGuard

from backend import wordlookup

# `en` on an object translates the first of these that is present. The long
# stimulus comes before the short label, so a topic does not take the
# translation that belongs to the passage.
STIMULUS = (
    "presentation",
    "monologue",
    "text",
    "sentence",
    "task",
    "prompt",
    "scenario",
    "question",
    "q",
    "de",
    "topic",
    "title",
    "to",
)

# German the learner reads as a list of strings. The English is a sibling list
# of the same length, so the German strings stay what grading compares.
GERMAN_LISTS = ("rules", "points", "must_cover", "keywords", "options", "expects")

# The seven Teile in teile.py carry these on a fresh task. The bank stores only
# the German, so a served row has to be given the English back. The other eight
# never had an instruction on the payload at all.
INSTRUCTIONS: dict[tuple[str, int], tuple[str, str]] = {
    ("lesen", 1): (
        "Lesen Sie den Text. Sind die Aussagen richtig oder falsch?",
        "Read the text. Are the statements true or false?",
    ),
    ("lesen", 2): (
        "Lesen Sie den Text und beantworten Sie die Fragen.",
        "Read the text and answer the questions.",
    ),
    ("lesen", 3): (
        "Lesen Sie die Anzeigen a–f. Welche Anzeige passt zu welcher "
        "Situation? Eine Situation passt zu keiner Anzeige — wählen Sie x.",
        "Match each situation to an ad. One matches none — choose x.",
    ),
    ("lesen", 4): (
        "Ist die Person dafür oder dagegen?",
        "Is each writer for or against?",
    ),
    ("lesen", 5): (
        "Lesen Sie die Hausordnung und beantworten Sie die Fragen.",
        "Read the rules and answer the questions.",
    ),
    ("hoeren", 1): (
        "Sie hören den Text zweimal. Sind die Aussagen richtig oder falsch?",
        "You hear the text twice. Are the statements true or false?",
    ),
    ("hoeren", 2): (
        "Sie hören den Text nur EINMAL. Richtig oder falsch?",
        "You hear this ONCE. True or false?",
    ),
    ("hoeren", 3): (
        "Sie hören den Text zweimal. Schreiben Sie, was Sie hören.",
        "You hear the text twice. Write down what you hear.",
    ),
    ("hoeren", 4): (
        "Wer sagt das? A, B oder beide?",
        "Who says this? A, B, or both?",
    ),
    ("schreiben", 1): (
        "Schreiben Sie eine E-Mail.",
        "Write an email.",
    ),
    ("schreiben", 2): (
        "Schreiben Sie Ihre Meinung in einem Forum.",
        "Write your opinion in a forum.",
    ),
    ("schreiben", 3): (
        "Schreiben Sie eine formelle Nachricht (ca. 40 Wörter). Benutzen Sie 'Sie'.",
        "Write a formal message (~40 words). Use the formal 'Sie'.",
    ),
    ("sprechen", 1): (
        "Planen Sie gemeinsam. Sprechen Sie über alle Punkte.",
        "Plan together. Talk about every point.",
    ),
    ("sprechen", 2): (
        "Halten Sie einen kurzen Vortrag zu dem Thema.",
        "Give a short presentation on the topic.",
    ),
    ("sprechen", 3): (
        "Stellen Sie zwei Fragen zur Präsentation und geben Sie eine Rückmeldung.",
        "Ask two questions about the presentation and give feedback.",
    ),
}

# Option words the exam prints as the answer itself. They are not in the
# Wortliste; a gloss that left them in German would not be English.
EXAM_LABELS = {
    "richtig": "right",
    "falsch": "wrong",
    "dafür": "for",
    "dagegen": "against",
    "beide": "both",
}

_BREAK = re.compile(r"(?<=[.!?])\s+")
# One sentence has nothing to line up under another.
_MIN_ALIGNED = 2
_LABEL = re.compile(r"[A-Za-z]")

_GRADE_FIELDS = (
    ("model_answer", "model_answer_en"),
    ("better_version", "better_version_en"),
    ("expected", "expected_en"),
)


def is_label(text: str) -> bool:
    """A single letter is an option key (`a`, `x`), not a sentence."""
    return bool(_LABEL.fullmatch(text.strip()))


def gloss(conn: sqlite3.Connection, text: str, index: dict[str, dict] | None = None) -> str:
    """Word-for-word English. Empty when there is nothing to translate."""
    if not text.strip():
        return ""
    labelled = EXAM_LABELS.get(text.strip().casefold())
    if labelled:
        return labelled
    built = wordlookup.build_index(conn) if index is None else index
    return _splice(conn, text, built)


def lexicon_index(conn: sqlite3.Connection) -> dict[str, dict]:
    """One pass over the syllabus, shared by every sentence in a payload."""
    return wordlookup.build_index(conn)


def fill(
    conn: sqlite3.Connection, node: dict[str, Any], index: dict[str, dict] | None = None
) -> dict[str, Any]:
    """Fill `en` inside `node` only. Does not add a Teil instruction."""
    _walk(node, conn, lexicon_index(conn) if index is None else index)
    return node


def attach(conn: sqlite3.Connection, task: dict[str, Any]) -> dict[str, Any]:
    """Fill `en` on every German string this payload shows, and the Teil instruction."""
    fill(conn, task)
    _instructions(task)
    return task


def annotate_grade(conn: sqlite3.Connection, result: dict[str, Any]) -> dict[str, Any]:
    """English for German the grader hands back: the model answer and the transcript."""
    if result.get("error"):
        return result
    index = wordlookup.build_index(conn)
    for source, target in _GRADE_FIELDS:
        _copy_gloss(result, source, target, conn, index)
    _fixes(result, conn, index)
    return result


def _walk(node: Any, conn: sqlite3.Connection, index: dict[str, dict]) -> None:
    if isinstance(node, dict):
        _fill_dict(node, conn, index)
        for value in list(node.values()):
            _walk(value, conn, index)
        return
    if isinstance(node, list):
        for item in node:
            _walk(item, conn, index)


def _fill_dict(node: dict[str, Any], conn: sqlite3.Connection, index: dict[str, dict]) -> None:
    _alias(node)
    _fill_lists(node, conn, index)
    primary = _primary(node)
    if primary is not None:
        _fill_primary(node, primary, conn, index)
    _fill_others(node, primary, conn, index)


def _alias(node: dict[str, Any]) -> None:
    """`translation` and `en` name one string. Episode payloads use `en`."""
    en = _text(node.get("en"))
    translation = _text(node.get("translation"))
    if not en and translation:
        node["en"] = translation
    elif en and not translation and "translation" in node:
        node["translation"] = en


def _fill_lists(node: dict[str, Any], conn: sqlite3.Connection, index: dict[str, dict]) -> None:
    for key in GERMAN_LISTS:
        items = node.get(key)
        if not _string_list(items):
            continue
        node[f"{key}_en"] = _english_list(items, node.get(f"{key}_en"), conn, index)


def _fill_primary(
    node: dict[str, Any], key: str, conn: sqlite3.Connection, index: dict[str, dict]
) -> None:
    german = _sentences(str(node[key]))
    english = _sentences(_text(node.get("en")))
    if english and len(german) == len(english):
        _remember_lines(node, german, english)
        return
    if english:
        _remember_lines(node, german, [gloss(conn, part, index) for part in german])
        return
    translated = [gloss(conn, part, index) for part in german]
    _remember_lines(node, german, translated)
    joined = " ".join(part for part in translated if part)
    if joined:
        node["en"] = joined


def _fill_others(
    node: dict[str, Any],
    primary: str | None,
    conn: sqlite3.Connection,
    index: dict[str, dict],
) -> None:
    for key in STIMULUS:
        if key == primary:
            continue
        value = node.get(key)
        if not isinstance(value, str) or not value.strip() or is_label(value):
            continue
        en_key = f"{key}_en"
        if _text(node.get(en_key)):
            continue
        node[en_key] = gloss(conn, value, index)


def _instructions(task: dict[str, Any]) -> None:
    modul, teil = task.get("modul"), task.get("teil")
    if not isinstance(modul, str) or not isinstance(teil, int):
        return
    pair = INSTRUCTIONS.get((modul, teil))
    if pair is None:
        return
    german, english = pair
    current = str(task.get("instruction_de") or "").strip()
    if not current:
        task["instruction_de"] = german
        current = german
    # Only the matching German gets this English. A custom instruction keeps
    # its own translation rather than a sentence about a different task.
    if current == german and not str(task.get("instruction_en") or "").strip():
        task["instruction_en"] = english


def _copy_gloss(
    result: dict[str, Any],
    source: str,
    target: str,
    conn: sqlite3.Connection,
    index: dict[str, dict],
) -> None:
    text = result.get(source)
    if isinstance(text, str) and text.strip() and not _text(result.get(target)):
        result[target] = gloss(conn, text, index)


def _fixes(result: dict[str, Any], conn: sqlite3.Connection, index: dict[str, dict]) -> None:
    corrections = result.get("corrections")
    if not isinstance(corrections, list) or isinstance(result.get("fixes"), list):
        return
    fixes = []
    for item in corrections:
        if not isinstance(item, dict):
            continue
        was = str(item.get("was") or "")
        now = str(item.get("should_be") or item.get("now") or "")
        fixes.append(
            {
                "was": was,
                "now": now,
                "why": str(item.get("why") or ""),
                "was_en": gloss(conn, was, index) if was.strip() else "",
                "now_en": gloss(conn, now, index) if now.strip() else "",
            }
        )
    result["fixes"] = fixes


def _primary(node: dict[str, Any]) -> str | None:
    for key in STIMULUS:
        value = node.get(key)
        if isinstance(value, str) and value.strip() and not is_label(value):
            return key
    return None


def _remember_lines(node: dict[str, Any], german: list[str], english: list[str]) -> None:
    """One English sentence under each German sentence, once there is more than one."""
    if len(german) < _MIN_ALIGNED or len(german) != len(english):
        return
    node["lines"] = [{"de": de, "en": en} for de, en in zip(german, english, strict=True)]


def _english_list(
    items: list[str], existing: Any, conn: sqlite3.Connection, index: dict[str, dict]
) -> list[str]:
    translated = []
    for position, item in enumerate(items):
        kept = _kept(existing, position)
        if kept:
            translated.append(kept)
        elif is_label(item):
            translated.append("")
        else:
            translated.append(gloss(conn, item, index))
    return translated


def _kept(existing: Any, position: int) -> str:
    if not isinstance(existing, list) or position >= len(existing):
        return ""
    value = existing[position]
    return value.strip() if isinstance(value, str) else ""


def _string_list(items: Any) -> TypeGuard[list[str]]:
    return isinstance(items, list) and bool(items) and all(isinstance(item, str) for item in items)


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in _BREAK.split(text.strip()) if part.strip()]


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _splice(conn: sqlite3.Connection, text: str, index: dict[str, dict]) -> str:
    pieces: list[str] = []
    cursor = 0
    for match in wordlookup.WORD.finditer(text):
        pieces.append(text[cursor : match.start()])
        pieces.append(_token_gloss(conn, match.group(0), index))
        cursor = match.end()
    pieces.append(text[cursor:])
    return re.sub(r"\s+", " ", "".join(pieces)).strip()


def _token_gloss(conn: sqlite3.Connection, token: str, index: dict[str, dict]) -> str:
    # Capital Sie is the formal "you". Folding it with "sie" teaches "she".
    if token == "Sie":  # noqa: S105 - the formal pronoun, not a credential
        return "you"
    entry = wordlookup.lookup(conn, token, index)
    written = _running(entry.gloss) if entry.gloss else token
    if token[:1].isupper() and written[:1].islower():
        return written[:1].upper() + written[1:]
    return written


def _running(gloss_text: str) -> str:
    """The first sense. "in / into" is a dictionary entry, not a sentence."""
    return gloss_text.split("/", maxsplit=1)[0].split("—", maxsplit=1)[0].strip()
