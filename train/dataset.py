"""Build Gemma's training set from everything in the Chroma workspace.

    uv run python -m train.dataset            # writes data/train/<version>/

Every example is a short instructor conversation in the chat format mlx-lm trains
on: Jana's system prompt, what the learner asks, how Jana answers. Sources:

- words (2,988): article, plural and gloss from the word list itself, plus a real
  sentence from a recording that uses the word. No teacher: the data is the answer.
- clips (4,938): the meaning in English and one teaching note, from DeepSeek, twenty
  transcripts a call. Transcripts DeepSeek judges garbled are dropped.
- grammar (34): explanation, examples and a typical mistake corrected, from DeepSeek.
  German examples must pass the vocabulary check.
- exercises (56): the stored reference answer.
- memory (the old story): the learner's own lines, with the corrections given then.

The eval cases are never trained on: an example that contains an eval sentence is
dropped, or the evals would measure memory instead of skill.

DeepSeek's answers are cached in `data/train/teacher/` by record id, so a rebuild
pays only for records it has not seen. Nothing here is committed: `data/` holds
the course-derived clips, and a model trained on them stays on this machine.
"""

from __future__ import annotations

import hashlib
import json
import random
import sys
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

from agent import models
from backend import lexicon, store

ROOT = Path(__file__).resolve().parent.parent
TRAIN_DIR = ROOT / "data" / "train"
TEACHER_DIR = TRAIN_DIR / "teacher"
EVAL_CASES = ROOT / "evals" / "cases"

SYSTEM = (
    "Du bist Jana, eine geduldige Deutschlehrerin für Lernende auf dem Weg zum "
    "Goethe-Zertifikat B1. Du sprichst einfaches Deutsch (A2 bis B1), korrigierst Fehler "
    "freundlich und genau und erklärst Grammatik kurz auf Englisch."
)
VALID_SHARE = 0.05
SEED = 20261204
CLIPS_PER_CALL = 20
WORKERS = 8
ARTICLES = {"der", "die", "das"}
# A sample sentence for a word: long enough to give context, short enough to read.
SAMPLE_WORDS = (4, 14)
# Exercise bodies above this are reading passages, too long to be one example.
MAX_BODY_CHARS = 2500

Messages = list[dict[str, str]]


def chat(user: str, answer: str) -> dict[str, Any]:
    return {
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": user},
            {"role": "assistant", "content": answer},
        ]
    }


@dataclass(frozen=True)
class Example:
    source: str
    record: dict[str, Any]


# ------------------------------------------------------------------ teacher cache


def _cache_path(name: str) -> Path:
    TEACHER_DIR.mkdir(parents=True, exist_ok=True)
    return TEACHER_DIR / f"{name}.jsonl"


def load_cache(name: str) -> dict[str, dict[str, Any]]:
    path = _cache_path(name)
    if not path.exists():
        return {}
    rows = (json.loads(line) for line in path.read_text().splitlines() if line.strip())
    return {row["id"]: row for row in rows}


def save_cache(name: str, rows: Iterable[dict[str, Any]]) -> None:
    with _cache_path(name).open("a") as out:
        for row in rows:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")


def ask_deepseek(prompt: str, max_tokens: int) -> dict[str, Any] | None:
    """One JSON answer from DeepSeek, or None when it fails twice."""
    client = models.client_for("deepseek")
    for _ in range(2):
        reply = client.complete(
            [{"role": "user", "content": prompt}],
            json_schema={"type": "object"},
            temperature=0.3,
            max_tokens=max_tokens,
        )
        if reply.ok:
            try:
                return json.loads(reply.text)
            except json.JSONDecodeError:
                continue
    return None


# ----------------------------------------------------------------------- words


def _sentence_index(clips: list[str]) -> dict[str, str]:
    """First short recorded sentence containing each word form, by exact word."""
    index: dict[str, str] = {}
    for text in clips:
        if not SAMPLE_WORDS[0] <= len(text.split()) <= SAMPLE_WORDS[1]:
            continue
        for word in set(lexicon.WORD.findall(text)):
            index.setdefault(word, text)
    return index


UMLAUT = {"a": "ä", "o": "ö", "u": "ü", "A": "Ä", "O": "Ö", "U": "Ü"}


def umlauted(stem: str) -> str:
    """Put the umlaut on the last a, o or u (au becomes äu): Platz -> Plätz, Maus -> Mäus."""
    for last in range(len(stem) - 1, -1, -1):
        if stem[last] in UMLAUT:
            at = last - 1 if stem[last] in "uU" and last > 0 and stem[last - 1] in "aA" else last
            return stem[:at] + UMLAUT[stem[at]] + stem[at + 1 :]
    return stem


def plural_form(lemma: str, plural: str) -> str | None:
    """The word list's plural notation as a word: ('Stift', '-e') -> 'die Stifte'.

    '-e' adds an ending, '¨-e' also umlauts the stem, '-' means no change, and
    'Pl.' marks a word that exists only in the plural.
    """
    if plural == "Pl.":
        return None
    if not plural.startswith(("-", "¨")):
        return f"die {plural}"
    ending = plural.lstrip("¨").removeprefix("-")
    stem = umlauted(lemma) if plural.startswith("¨") else lemma
    if ending == "een" and stem.endswith("um"):  # Museum -> Museen
        return f"die {stem[:-2]}en"
    return f"die {stem}{ending}"


def word_examples(words: list[dict[str, Any]], sentences: dict[str, str]) -> list[Example]:
    out = []
    for w in words:
        lemma, gloss = str(w["lemma"]), str(w.get("gloss_en", ""))
        if not gloss or gloss.startswith("["):
            continue
        gender = w.get("gender")
        head = f"{gender} {lemma}" if gender in ARTICLES else lemma
        form = plural_form(lemma, str(w["plural"])) if w.get("plural") else None
        plural = f" (Plural: {form})" if form else ""
        if w.get("plural") == "Pl.":
            plural = " (nur Plural)"
        example = sentences.get(lemma)
        sample = f"\nBeispiel: „{example}“" if example else ""
        out.append(
            Example("words", chat(f"Was bedeutet „{lemma}“?", f"{head}{plural}: {gloss}.{sample}"))
        )
        out.append(
            Example(
                "words",
                chat(f'Wie sagt man "{gloss}" auf Deutsch?', f"Auf Deutsch: {head}{plural}."),
            )
        )
    return out


# ----------------------------------------------------------------------- clips


class ClipNote(BaseModel):
    n: int
    usable: bool
    en: str = ""
    note: str = ""


class ClipBatch(BaseModel):
    items: list[ClipNote]


CLIP_PROMPT = """You are preparing teaching material for a German learner on the way to B1.
Below are numbered German sentences transcribed automatically from recordings. For each:
- "usable": false if the transcript is garbled, cut off mid-word, not German, or makes no sense
- "en": a natural English translation
- "note": ONE short teaching note in English about a useful word, phrase or grammar point in it
Return JSON: {"items": [{"n": 1, "usable": ..., "en": ..., "note": ...}, ...]}, one per sentence.

Sentences:
"""


def _teach_clips(batch: list[tuple[str, str]]) -> list[dict[str, Any]]:
    # Numbered 1..n rather than by record id: DeepSeek sometimes rewrote "clip:41" as 41,
    # and a batch whose ids no longer match is a batch thrown away.
    listing = "\n".join(f'{n}: "{text}"' for n, (_, text) in enumerate(batch, start=1))
    answer = ask_deepseek(CLIP_PROMPT + listing, max_tokens=4000)
    if answer is None:
        return []
    try:
        notes = ClipBatch.model_validate(answer).items
    except ValidationError:
        return []
    out = []
    for note in notes:
        if 1 <= note.n <= len(batch):
            cid, text = batch[note.n - 1]
            out.append({"id": cid, "text": text, **note.model_dump(exclude={"n"})})
    return out


def clip_examples(clips: dict[str, str], log: Callable[[str], None]) -> list[Example]:
    cache = load_cache("clips")
    todo = [(cid, text) for cid, text in clips.items() if cid not in cache]
    batches = [todo[i : i + CLIPS_PER_CALL] for i in range(0, len(todo), CLIPS_PER_CALL)]
    if batches:
        log(f"clips: asking DeepSeek about {len(todo)} transcripts in {len(batches)} calls")
        with ThreadPoolExecutor(WORKERS) as pool:
            for done, rows in enumerate(pool.map(_teach_clips, batches), start=1):
                save_cache("clips", rows)
                cache.update({r["id"]: r for r in rows})
                if done % 25 == 0:
                    log(f"clips: {done}/{len(batches)} calls")
    out = []
    for row in cache.values():
        if not row["usable"] or not row["en"]:
            continue
        text = row["text"]
        note = f"\n\nTipp: {row['note']}" if row["note"] else ""
        out.append(
            Example(
                "clips",
                chat(f"Was heißt dieser Satz? „{text}“", f"„{text}“ heißt: {row['en']}{note}"),
            )
        )
    return out


# --------------------------------------------------------------------- grammar


class GrammarExample(BaseModel):
    de: str
    en: str


class Mistake(BaseModel):
    wrong: str
    right: str
    why: str


class GrammarLesson(BaseModel):
    explanation_en: str
    examples: list[GrammarExample]
    mistake: Mistake


GRAMMAR_PROMPT = """Write a short lesson for a German learner (A1 to B1) on: {name} ({cefr}).
Topic: {description}
Use only simple, common German words. Return JSON:
{{"explanation_en": "3 to 5 sentences in English",
  "examples": [{{"de": "...", "en": "..."}}, three examples],
  "mistake": {{"wrong": "a typical learner sentence with this mistake",
               "right": "the corrected sentence", "why": "one sentence in English"}}}}"""


def _teach_grammar(point: dict[str, Any]) -> dict[str, Any] | None:
    answer = ask_deepseek(GRAMMAR_PROMPT.format(**point), max_tokens=1200)
    if answer is None:
        return None
    try:
        lesson = GrammarLesson.model_validate(answer)
    except ValidationError:
        return None
    return {"id": point["id"], "name": point["name"], **lesson.model_dump()}


def grammar_examples(
    points: list[dict[str, Any]], allowed: frozenset[str], log: Callable[[str], None]
) -> list[Example]:
    cache = load_cache("grammar")
    todo = [p for p in points if p["id"] not in cache]
    if todo:
        log(f"grammar: asking DeepSeek for {len(todo)} lessons")
        with ThreadPoolExecutor(WORKERS) as pool:
            rows = [r for r in pool.map(_teach_grammar, todo) if r]
        save_cache("grammar", rows)
        cache.update({r["id"]: r for r in rows})

    def passes(german: str) -> bool:
        return lexicon.check(german, allowed).ok

    out = []
    for lesson in cache.values():
        examples = [e for e in lesson["examples"] if passes(e["de"])]
        shown = "\n".join(f"- {e['de']} ({e['en']})" for e in examples)
        body = lesson["explanation_en"] + (f"\n\nBeispiele:\n{shown}" if shown else "")
        out.append(Example("grammar", chat(f"Erkläre mir bitte: {lesson['name']}", body)))
        m = lesson["mistake"]
        if passes(m["right"]):
            out.append(
                Example(
                    "grammar",
                    chat(f"Korrigiere bitte: {m['wrong']}", f"Richtig: {m['right']}\n{m['why']}"),
                )
            )
    return out


# ------------------------------------------------------------ exercises, memory


def exercise_examples(rows: list[dict[str, Any]]) -> list[Example]:
    out = []
    for r in rows:
        answer = str(r.get("reference_answer") or "").strip()
        prompt = str(r.get("prompt") or "").strip()
        if not answer or not prompt:
            continue
        body = r.get("body")
        context = f"\n\n{body}" if isinstance(body, str) and len(body) < MAX_BODY_CHARS else ""
        out.append(Example("exercises", chat(f"{prompt}{context}", answer)))
    return out


def memory_examples(rows: list[dict[str, Any]]) -> list[Example]:
    out = []
    for r in rows:
        said = str(r.get("learner_input") or "").strip()
        if r.get("type") != "story_turn" or r.get("speaker") != "learner" or not said:
            continue
        note = f"\n{r['correction']}" if r.get("correction") else ""
        out.append(Example("memory", chat(said, f"Auf Deutsch: {r['de']}{note}")))
    return out


# ------------------------------------------------------------------- the build


def allowed_forms() -> frozenset[str]:
    """The vocabulary check's word set, read from Chroma instead of SQLite."""
    words = store.collection("words").get(include=["metadatas"])["metadatas"] or []
    forms = store.collection("lexicon").get(include=["documents"])["documents"] or []
    allowed = {lexicon.fold_word(w) for w in lexicon.FUNCTION_WORDS}
    allowed |= {lexicon.fold_word(f) for f in forms}
    for w in words:
        if w.get("cefr") in (None, "A1", "A2", "B1"):
            base = lexicon.fold_word(str(w["lemma"]))
            allowed.add(base)
            allowed.update(base.split())
    return frozenset(allowed)


def eval_sentences() -> set[str]:
    texts: set[str] = set()
    for path in EVAL_CASES.glob("*.jsonl"):
        for line in path.read_text().splitlines():
            if line.strip():
                case = json.loads(line)
                texts.add(case["input"].strip())
                texts.update(s.strip() for s in case.get("expected_corrected", []))
    return {t for t in texts if t}


def leaks(example: Example, held_out: set[str]) -> bool:
    text = " ".join(m["content"] for m in example.record["messages"])
    return any(sentence in text for sentence in held_out)


def _all(name: str, include: list[str]) -> dict[str, Any]:
    return store.collection(name).get(include=include)  # type: ignore[arg-type]


def build(version: str, log: Callable[[str], None] = print) -> dict[str, Any]:
    words = _all("words", ["metadatas"])["metadatas"]
    clips = _all("clips", ["documents"])
    clip_text = dict(zip(clips["ids"], clips["documents"], strict=True))
    grammar = [
        {
            "id": gid,
            "name": m["name"],
            "cefr": m.get("cefr", ""),
            "description": m.get("description_en", ""),
        }
        for gid, m in zip(*_metas("grammar"), strict=True)
    ]
    exercises = _all("exercises", ["metadatas"])["metadatas"]
    memory = _all("memory", ["metadatas"])["metadatas"]
    allowed = allowed_forms()

    examples = (
        word_examples(words, _sentence_index(list(clip_text.values())))
        + clip_examples(clip_text, log)
        + grammar_examples(grammar, allowed, log)
        + exercise_examples(exercises)
        + memory_examples(memory)
    )
    held_out = eval_sentences()
    kept = [e for e in examples if not leaks(e, held_out)]
    random.Random(SEED).shuffle(kept)  # noqa: S311 - a reproducible split, not a secret
    cut = max(1, int(len(kept) * VALID_SHARE))
    valid, train = kept[:cut], kept[cut:]

    out = TRAIN_DIR / version
    out.mkdir(parents=True, exist_ok=True)
    for name, part in (("train", train), ("valid", valid)):
        lines = [json.dumps(e.record, ensure_ascii=False) for e in part]
        (out / f"{name}.jsonl").write_text("\n".join(lines) + "\n")
    data = (out / "train.jsonl").read_bytes() + (out / "valid.jsonl").read_bytes()
    manifest = {
        "version": version,
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "sha256": hashlib.sha256(data).hexdigest()[:16],
        "train": len(train),
        "valid": len(valid),
        "dropped_for_eval_leakage": len(examples) - len(kept),
        "by_source": {
            s: sum(1 for e in kept if e.source == s)
            for s in ("words", "clips", "grammar", "exercises", "memory")
        },
        "system_prompt": SYSTEM,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    return manifest


def _metas(name: str) -> tuple[list[str], list[dict[str, Any]]]:
    got = store.collection(name).get(include=["metadatas"])
    return got["ids"], [dict(m) for m in got["metadatas"] or []]


if __name__ == "__main__":
    models.load_dotenv()
    version = sys.argv[1] if len(sys.argv) > 1 else datetime.now(UTC).strftime("v%Y%m%d")
    print(json.dumps(build(version), indent=2, ensure_ascii=False))
