"""Move everything from the SQLite database into the Chroma workspace.

    uv run python -m backend.migrate_chroma [path/to/jana.db]

Reads the SQLite file read-only and writes to `backend.store`. Safe to run
again: content is upserted by id, and history skips ids it already holds.

What goes where:

- **Content** (words, lexicon, clips, grammar, exercises) keeps its meaning.
  Vectors already computed with nomic-embed-text are reused, so only rows that
  were never embedded go to the model.
- **The learner's progress before the reset** (events, story lines, story days,
  flashcard and grammar state, sessions, words met in the story) becomes the
  read-only `memory` collection, tagged `era = before-reset-2026-12-04`. The
  learner starts again at day 1 with an empty `events` log; the tutor can still
  recall what happened before ("you missed die Ankunft in August").
- Exercises keep the story day they were written for as `old_day`, not `day`:
  the old sixty days are replaced, so they must not be served as a new day's
  scene.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

import numpy as np

from backend import store
from backend.store import Record

ERA = "before-reset-2026-12-04"
EMBED_MODEL = "nomic-embed-text"


def _open(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _vectors(conn: sqlite3.Connection, kind: str) -> dict[int, tuple[str, list[float]]]:
    """Existing vectors for one kind: ref_id -> (embedded text, vector)."""
    rows = conn.execute(
        "SELECT ref_id, text, vector FROM embedding WHERE kind = ? AND model = ?",
        (kind, EMBED_MODEL),
    )
    return {
        int(r["ref_id"]): (r["text"], np.frombuffer(r["vector"], dtype=np.float32).tolist())
        for r in rows
    }


def _with_vector(
    rid: str, ref: int, fallback_text: str, meta: dict[str, Any], vectors: dict
) -> Record:
    # The document must be exactly what the vector encodes, so a reused vector
    # brings its own text with it.
    if ref in vectors:
        text, vector = vectors[ref]
        return Record(rid, text, meta, vector)
    return Record(rid, fallback_text, meta)


def words(conn: sqlite3.Connection) -> list[Record]:
    vectors = _vectors(conn, "item")
    out = []
    for r in conn.execute("SELECT * FROM item ORDER BY id"):
        meta = {
            "sql_id": r["id"],
            "lemma": r["lemma"],
            "pos": r["pos"],
            "gender": r["gender"],
            "plural": r["plural"],
            "gloss_en": r["sense_gloss_en"],
            "cefr": r["cefr_level"],
            "wortliste_ref": r["wortliste_ref"],
            "item_type": r["item_type"],
            "source": r["source"],
            "principal_parts": r["principal_parts"],
            "gloss_source": r["gloss_source"],
        }
        out.append(
            _with_vector(
                f"word:{r['id']}", r["id"], f"{r['lemma']} — {r['sense_gloss_en']}", meta, vectors
            )
        )
    return out


def lexicon(conn: sqlite3.Connection) -> list[Record]:
    return [
        Record(f"form:{r['token']}", r["token"], {"cefr": r["cefr_level"], "source": r["source"]})
        for r in conn.execute("SELECT * FROM syllabus_token ORDER BY token")
    ]


def clips(conn: sqlite3.Connection) -> list[Record]:
    vectors = _vectors(conn, "clip")
    return [
        _with_vector(
            f"clip:{r['id']}",
            r["id"],
            r["text"],
            {
                "sql_id": r["id"],
                "source": r["source"],
                "start_s": r["start_s"],
                "end_s": r["end_s"],
                "seconds": round(r["end_s"] - r["start_s"], 2),
                "path": r["path"],
                "exam": r["source"].startswith("pruefungstraining"),
            },
            vectors,
        )
        for r in conn.execute("SELECT * FROM clip ORDER BY id")
    ]


def grammar(conn: sqlite3.Connection) -> list[Record]:
    out = []
    for r in conn.execute("SELECT * FROM grammar_point ORDER BY id"):
        extra = json.loads(r["prerequisite_ids"] or "{}")
        out.append(
            Record(
                f"grammar:{r['id']}",
                f"{r['name']} ({r['cefr_level']}): {r['description_en']}",
                {
                    "sql_id": r["id"],
                    "name": r["name"],
                    "cefr": r["cefr_level"],
                    "description_en": r["description_en"],
                    "rank": extra.get("rank"),
                    "requires": extra.get("requires"),
                    "lesson": extra.get("lesson"),
                },
            )
        )
    return out


def exercises(conn: sqlite3.Connection) -> list[Record]:
    vectors = _vectors(conn, "exercise")
    out = []
    for r in conn.execute("SELECT * FROM exercise ORDER BY id"):
        meta = {
            "sql_id": r["id"],
            "module": r["exam_module"],
            "teil": r["teil"],
            "task_type": r["task_type"],
            "prompt": r["prompt"],
            "reference_answer": r["reference_answer"],
            "distractors": r["distractors_json"],
            "item_ids": r["item_ids"],
            "body": r["body_json"],
            "source": r["source"],
            "generated_by": r["generated_by"],
            "validated": bool(r["validated"]),
            "grammar_point_id": r["grammar_point_id"],
            "old_day": r["day_number"],
            "created_at": r["created_at"],
        }
        fallback = f"{r['prompt']} {r['body_json'] or ''}"[:2000]
        out.append(_with_vector(f"exercise:{r['id']}", r["id"], fallback, meta, vectors))
    return out


def _lemmas(conn: sqlite3.Connection) -> dict[int, str]:
    return {
        r["id"]: f"{r['gender'] + ' ' if r['gender'] else ''}{r['lemma']} ({r['sense_gloss_en']})"
        for r in conn.execute("SELECT id, lemma, gender, sense_gloss_en FROM item")
    }


def _describe_event(kind: str, p: dict[str, Any], lemma: dict[int, str]) -> str:
    word = lemma.get(p.get("item_id", -1), f"item {p.get('item_id')}")
    if kind == "attempt":
        verdict = "right" if p.get("correct") else "wrong"
        said = f', answered "{p["response"]}"' if p.get("response") else ", no answer"
        return f"{p.get('task_type')} on {word}: {verdict}{said} (grade {p.get('grade')})"
    if kind == "item_introduced":
        return f"met {word} for the first time ({p.get('modality')})"
    if kind == "session_started":
        return f"started a study session on {p.get('date')}"
    return f"{kind}: {json.dumps(p, ensure_ascii=False)}"


def memory(conn: sqlite3.Connection) -> list[Record]:
    lemma = _lemmas(conn)
    base = {"era": ERA}
    out: list[Record] = []

    for r in conn.execute("SELECT * FROM event ORDER BY id"):
        p = json.loads(r["payload_json"])
        out.append(
            Record(
                f"old:event:{r['id']}",
                f"{r['ts'][:10]}: {_describe_event(r['kind'], p, lemma)}",
                {
                    **base,
                    "type": "event",
                    "kind": r["kind"],
                    "seq": r["id"],
                    "ts": r["ts"],
                    "payload": p,
                    "item_id": p.get("item_id"),
                    "correct": p.get("correct"),
                },
            )
        )

    days = {r["id"]: r for r in conn.execute("SELECT * FROM story_day")}
    for r in days.values():
        out.append(
            Record(
                f"old:story_day:{r['day_number']}",
                f"Old story, day {r['day_number']}: {r['title']} — {r['setting_de']} "
                f"with {r['npc_name']} (theme {r['theme']})",
                {
                    **base,
                    "type": "story_day",
                    "day": r["day_number"],
                    "date": r["date"],
                    "title": r["title"],
                    "setting": r["setting_de"],
                    "npc": r["npc_name"],
                    "theme": r["theme"],
                },
            )
        )

    turn_vectors = _vectors(conn, "story_turn")
    for r in conn.execute("SELECT * FROM story_turn ORDER BY id"):
        day = days[r["day_id"]]["day_number"]
        meta = {
            **base,
            "type": "story_turn",
            "day": day,
            "ord": r["ord"],
            "speaker": r["speaker"],
            "de": r["de"],
            "en": r["en"],
            "learner_input": r["learner_input"],
            "input_lang": r["input_lang"],
            "correction": r["correction"],
            "provenance": r["provenance"],
            "ts": r["created_at"],
        }
        fallback = f"{r['de']} — {r['en'] or ''}"
        out.append(_with_vector(f"old:story_turn:{r['id']}", r["id"], fallback, meta, turn_vectors))

    for r in conn.execute("SELECT * FROM story_vocab"):
        day = days[r["day_id"]]["day_number"]
        out.append(
            Record(
                f"old:story_vocab:{day}:{r['item_id']}",
                f"Met {lemma.get(r['item_id'])} in the old story on day {day}",
                {
                    **base,
                    "type": "story_vocab",
                    "day": day,
                    "item_id": r["item_id"],
                    "ts": r["first_seen"],
                },
            )
        )

    for r in conn.execute("SELECT * FROM item_state"):
        out.append(
            Record(
                f"old:item_state:{r['item_id']}:{r['modality']}",
                f"Flashcard {lemma.get(r['item_id'])}: stable for {r['stability'] or 0:.1f} days, "
                f"{r['reps']} reviews, {r['lapses']} lapses, at rung {r['rung']}",
                {
                    **base,
                    "type": "item_state",
                    "item_id": r["item_id"],
                    "modality": r["modality"],
                    "stability": r["stability"],
                    "difficulty": r["difficulty"],
                    "due_at": r["due_at"],
                    "rung": r["rung"],
                    "reps": r["reps"],
                    "lapses": r["lapses"],
                    "last_seen_at": r["last_seen_at"],
                },
            )
        )

    names = {r["id"]: r["name"] for r in conn.execute("SELECT id, name FROM grammar_point")}
    for r in conn.execute("SELECT * FROM grammar_state"):
        out.append(
            Record(
                f"old:grammar_state:{r['point_id']}",
                f"Grammar {names.get(r['point_id'])}: stable for {r['stability'] or 0:.1f} days, "
                f"{r['reps']} reviews, {r['lapses']} lapses",
                {
                    **base,
                    "type": "grammar_state",
                    "point_id": r["point_id"],
                    "stability": r["stability"],
                    "reps": r["reps"],
                    "lapses": r["lapses"],
                    "due_at": r["due_at"],
                },
            )
        )

    for r in conn.execute("SELECT * FROM session"):
        out.append(
            Record(
                f"old:session:{r['id']}",
                f"Study session {r['id']} on {r['date']}",
                {
                    **base,
                    "type": "session",
                    "date": r["date"],
                    "planned": r["planned_json"],
                    "started_at": r["started_at"],
                    "ended_at": r["ended_at"],
                },
            )
        )
    return out


def expected(conn: sqlite3.Connection) -> dict[str, int]:
    one = lambda sql: conn.execute(sql).fetchone()[0]  # noqa: E731
    return {
        "words": one("SELECT count(*) FROM item"),
        "lexicon": one("SELECT count(*) FROM syllabus_token"),
        "clips": one("SELECT count(*) FROM clip"),
        "grammar": one("SELECT count(*) FROM grammar_point"),
        "exercises": one("SELECT count(*) FROM exercise"),
        "memory": sum(
            one(f"SELECT count(*) FROM {t}")  # noqa: S608 - fixed table names
            for t in (
                "event",
                "story_day",
                "story_turn",
                "story_vocab",
                "item_state",
                "grammar_state",
                "session",
            )
        ),
    }


def run(path: Path) -> dict[str, int]:
    conn = _open(path)
    for name, build in (
        ("words", words),
        ("lexicon", lexicon),
        ("clips", clips),
        ("grammar", grammar),
        ("exercises", exercises),
    ):
        written = store.put(name, build(conn))
        print(f"{name:10} {written:6} written")
    added = store.append("memory", memory(conn), skip_existing=True)
    print(f"{'memory':10} {added:6} added")
    store.collection("events")  # created empty: the learner starts at day 1

    want, have = expected(conn), store.counts()
    bad = {k: (want[k], have[k]) for k in want if want[k] != have[k]}
    if bad:
        raise SystemExit(f"counts differ (sqlite, chroma): {bad}")
    print("verified:", have)
    return have


if __name__ == "__main__":
    run(Path(sys.argv[1]) if len(sys.argv) > 1 else store.ROOT / "data" / "jana.db")
