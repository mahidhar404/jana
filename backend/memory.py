"""Semantic memory: everything the learner has met, searchable by meaning.

Since 4 December 2026 the vectors live in Chroma (`backend/store.py`), beside the
records they describe: every word, clip, exercise and event is written there with
its nomic-embed-text vector at the moment it is written, so there is nothing left
to index afterwards. This module is the search over it, shaped as before (a `Hit`
with a kind and a read-model id) so its callers did not change.

The earlier version kept vectors in SQLite and argued against a vector database
at this scale. That argument was about cost, and it still holds for speed: exact
cosine over 40k rows is milliseconds either way. What changed is the decision to
keep one store (V2), and Chroma is that store.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from dataclasses import dataclass
from typing import Any

from backend import store
from backend.agent_service import EMBED_MODEL, embed
from backend.db import connect, init_db

KINDS = ("item", "story_turn", "past")

# A search kind -> the collection it lives in, the filter inside it, and the
# metadata field holding the read-model id.
WHERE: dict[str, tuple[str, Any, str]] = {
    "item": ("words", None, "sql_id"),
    "clip": ("clips", None, "sql_id"),
    "exercise": ("exercises", None, "sql_id"),
    "story_turn": ("events", {"kind": "story_turn"}, "seq"),
    "event": ("events", None, "seq"),
    # Everything before the 4 December reset: old conversations, old mistakes.
    "past": ("memory", None, "seq"),
}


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


def _embedder(texts: list[str]) -> list[list[float]]:
    vectors = store.embed(texts)
    if vectors is None:
        raise EmbedderUnavailable
    return [list(map(float, v)) for v in vectors]


def search(
    conn: sqlite3.Connection, query: str, *, kinds: tuple[str, ...] = KINDS, limit: int = 8
) -> list[Hit]:
    """Nearest neighbours by meaning across the asked kinds, best first.

    `conn` is unused since the move to Chroma; it stays so callers did not change.
    """
    del conn
    hits: list[Hit] = []
    for kind in kinds:
        name, where, id_field = WHERE[kind]
        if store.collection(name).count() == 0:
            continue
        for found in store.search(name, query, n=limit, where=where, embedder=_embedder):
            meta = found["metadata"] or {}
            hits.append(
                Hit(
                    kind=kind,
                    ref_id=int(meta.get(id_field) or 0),
                    text=found["document"],
                    score=round(found["similarity"], 4),
                    meta={},
                )
            )
    return sorted(hits, key=lambda h: -h.score)[:limit]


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
    del conn
    by_kind = store.counts()
    return {
        "model": EMBED_MODEL,
        "store": "chroma",
        "available": available(),
        "by_kind": by_kind,
        "total": sum(by_kind.values()),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["search", "stats"])
    parser.add_argument("--query", default="")
    args = parser.parse_args()

    conn = connect()
    init_db(conn)
    if args.command == "stats":
        print(json.dumps(stats(conn), indent=2))
    else:
        for hit in search(conn, args.query, kinds=("item", "story_turn", "past", "clip")):
            print(f"  {hit.score:.3f}  [{hit.kind}] {hit.text[:88]}")


if __name__ == "__main__":
    main()
