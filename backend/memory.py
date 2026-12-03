"""Semantic memory: everything the learner has met, searchable by meaning.

Why this is vector search and not a vector database
---------------------------------------------------
The ask was a vector DB from day one so nothing is lost and the system can grow
beyond one user. The need behind it is real — "find the conversation where I
talked about renting a flat" cannot be answered by keyword search, because the
learner will not remember which words he used.

But Pinecone, Qdrant or Chroma would add a network service, a second store to
keep consistent with SQLite, and an operational surface, in exchange for
approximate-nearest-neighbour indexing that matters at ten million vectors and
is pure overhead at ten thousand. Four months of daily conversation is roughly
40k rows. Brute-force cosine over 40k × 768 float32 is about 120 MB of maths —
single-digit milliseconds, and exact rather than approximate.

So vectors live in SQLite next to the data they describe. One store, one backup,
one transaction boundary, and no service to run.

**When to change this:** past roughly 100k vectors, or the first time a second
process needs concurrent writes, move to Postgres + pgvector. The table shape
here is deliberately the same one pgvector wants, so that migration is a copy
and a change of driver — not a redesign. Do not pre-emptively move; measure the
search latency first, the same discipline §6 applies to retrieval generally.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

import numpy as np

from backend.agent_service import EMBED_MODEL, embed
from backend.db import connect, init_db

EMBED_DIM = 768
BATCH = 32

# Kinds of thing searched by meaning by default. Each row points back at its source
# table, so a hit can always be traced to the conversation or item it came from.
KINDS = ("item", "story_turn", "sentence")


class EmbedderUnavailable(RuntimeError):
    """The embedding model cannot be reached, so nothing can be searched by meaning."""

    def __init__(self) -> None:
        super().__init__(f"{EMBED_MODEL} is not reachable; start Ollama and pull it")


@dataclass(frozen=True)
class Hit:
    kind: str
    ref_id: int
    text: str
    score: float
    meta: dict[str, Any]


def available() -> bool:
    return embed(["ping"]) is not None


# ------------------------------------------------------------------ indexing
SOURCES = {
    "item": """SELECT id, lemma || ' — ' || sense_gloss_en FROM item
               WHERE sense_gloss_en NOT LIKE '[%'""",
    "story_turn": "SELECT id, de || ' — ' || coalesce(en, '') FROM story_turn",
    "sentence": "SELECT id, de FROM sentence",
    # Searched only by audio.find_clip. A clip cut while the embedder was down is found
    # here and embedded on the next `memory index`.
    "clip": "SELECT id, text FROM clip",
}


def _pending(conn: sqlite3.Connection, kind: str) -> list[tuple[int, str]]:
    """Rows of this kind that have no embedding yet."""
    done = {
        row[0]
        for row in conn.execute(
            "SELECT ref_id FROM embedding WHERE kind = ? AND model = ?", (kind, EMBED_MODEL)
        )
    }
    return [
        (ref_id, text)
        for ref_id, text in conn.execute(SOURCES[kind])
        if ref_id not in done and text and text.strip()
    ]


def index(
    conn: sqlite3.Connection, kinds: Iterable[str] = tuple(SOURCES), progress: bool = False
) -> dict[str, int]:
    """Embed everything not yet embedded. Safe to run repeatedly, and resumes where an
    earlier run stopped."""
    written: dict[str, int] = {}
    for kind in kinds:
        todo = _pending(conn, kind)
        count = 0
        for start in range(0, len(todo), BATCH):
            chunk = todo[start : start + BATCH]
            vectors = embed([text for _, text in chunk])
            if vectors is None:
                raise EmbedderUnavailable
            _store(conn, kind, zip(chunk, vectors, strict=True))
            count += len(chunk)
            if progress:
                print(f"  {kind}: {count}/{len(todo)}", flush=True)
        written[kind] = count
    return written


def remember(
    conn: sqlite3.Connection, kind: str, ref_id: int, text: str, meaning: str | None = None
) -> bool:
    """Embed one row as it is written, so it is searchable at once.

    `meaning` is what to embed when it differs from the text shown on a hit.
    False when the embedder is unreachable: searchability is lost, never the row.
    """
    vectors = embed([meaning or text])
    if not vectors:
        return False
    _store(conn, kind, [((ref_id, text), vectors[0])])
    return True


def forget(conn: sqlite3.Connection, kind: str, ref_id: int) -> None:
    """Drop a row's embedding when the row itself is removed."""
    conn.execute("DELETE FROM embedding WHERE kind = ? AND ref_id = ?", (kind, ref_id))


def _store(
    conn: sqlite3.Connection, kind: str, rows: Iterable[tuple[tuple[int, str], np.ndarray]]
) -> None:
    conn.executemany(
        """INSERT OR REPLACE INTO embedding
           (kind, ref_id, text, model, dim, vector, created_at)
           VALUES (?, ?, ?, ?, ?, ?, datetime('now'))""",
        [
            (kind, ref_id, text, EMBED_MODEL, len(vector), vector.astype(np.float32).tobytes())
            for (ref_id, text), vector in rows
        ],
    )
    conn.commit()


# ------------------------------------------------------------------ retrieval
def _matrix(
    conn: sqlite3.Connection, kinds: tuple[str, ...]
) -> tuple[np.ndarray, list[sqlite3.Row]]:
    rows = conn.execute(
        """SELECT kind, ref_id, text, vector FROM embedding
           WHERE kind IN (SELECT value FROM json_each(?)) AND model = ?""",
        (json.dumps(kinds), EMBED_MODEL),
    ).fetchall()
    if not rows:
        return np.empty((0, EMBED_DIM), dtype=np.float32), []
    matrix = np.vstack([np.frombuffer(r["vector"], dtype=np.float32) for r in rows])
    return matrix, rows


def search(
    conn: sqlite3.Connection, query: str, *, kinds: tuple[str, ...] = KINDS, limit: int = 8
) -> list[Hit]:
    """Nearest neighbours by meaning. Exact, not approximate — the corpus is small."""
    vectors = embed([query])
    if vectors is None:
        raise EmbedderUnavailable
    matrix, rows = _matrix(conn, kinds)
    if not len(rows):
        return []
    scores = matrix @ vectors[0]
    order = np.argsort(-scores)[:limit]
    return [
        Hit(
            kind=rows[i]["kind"],
            ref_id=int(rows[i]["ref_id"]),
            text=rows[i]["text"],
            score=round(float(scores[i]), 4),
            meta={},
        )
        for i in order
    ]


def related_vocabulary(
    conn: sqlite3.Connection, text: str, limit: int = 10
) -> list[dict[str, Any]]:
    """Items whose meaning is close to a passage. Used to widen a day's practice."""
    hits = search(conn, text, kinds=("item",), limit=limit)
    if not hits:
        return []
    rows = {
        r["id"]: dict(r)
        for r in conn.execute(
            """SELECT id, lemma, gender, sense_gloss_en, pos, cefr_level
               FROM item WHERE id IN (SELECT value FROM json_each(?))""",
            (json.dumps([h.ref_id for h in hits]),),
        )
    }
    return [{**rows[h.ref_id], "score": h.score} for h in hits if h.ref_id in rows]


def stats(conn: sqlite3.Connection) -> dict[str, Any]:
    rows = conn.execute(
        "SELECT kind, count(*) n FROM embedding WHERE model = ? GROUP BY kind", (EMBED_MODEL,)
    ).fetchall()
    return {
        "model": EMBED_MODEL,
        "available": available(),
        "by_kind": {r["kind"]: r["n"] for r in rows},
        "total": sum(r["n"] for r in rows),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["index", "search", "stats"])
    parser.add_argument("--query", default="")
    args = parser.parse_args()

    conn = connect()
    init_db(conn)
    if args.command == "index":
        if not available():
            raise SystemExit(
                f"embedding model {EMBED_MODEL} unavailable — run: ollama pull {EMBED_MODEL}"
            )
        print(index(conn, progress=True))
    elif args.command == "stats":
        print(json.dumps(stats(conn), indent=2))
    else:
        for hit in search(conn, args.query):
            print(f"  {hit.score:.3f}  [{hit.kind}] {hit.text[:88]}")


if __name__ == "__main__":
    main()
