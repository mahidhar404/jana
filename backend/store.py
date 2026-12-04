"""The workspace: one Chroma vector database holding everything Jana knows and
everything the learner has done.

Decided 4 December 2026 (Mahi): Chroma replaces SQLite as the store. Every
record is a document with a vector, so anything can be recalled by meaning,
by DeepSeek or by the local Gemma model, from one place.

Two kinds of collection, and the difference is the one rule that survives
from the SQLite design:

| Kind | Collections | Writes |
|---|---|---|
| Content | words, lexicon, clips, grammar, exercises, story | `put`: insert or replace |
| History | events, memory, story_runs, model_calls | `append` only; never update or delete |

The learner's progress (spaced repetition included) is *derived* by replaying
`events` in order; it is never stored as a record that gets edited. That keeps
the event-sourcing guarantee: drop every derived thing, replay, same state.

Chroma has no transactions and no unique constraints beyond the id, so this
module is the only place that writes to it, and it enforces append-only in
code. (Chroma's persistent client keeps its own data in a SQLite file inside
`data/chroma/`; that is Chroma's internal storage, not a store Jana manages.)
"""

from __future__ import annotations

import json
import os
import threading
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from typing import Any

import chromadb
import numpy as np
from chromadb.api import ClientAPI

from backend.agent_service import embed

ROOT = Path(__file__).resolve().parent.parent
CHROMA_PATH = Path(os.environ.get("JANA_CHROMA_PATH", ROOT / "data" / "chroma"))

CONTENT = ("words", "lexicon", "clips", "grammar", "exercises", "story")
HISTORY = ("events", "memory", "story_runs", "model_calls")
COLLECTIONS: dict[str, str] = {
    "words": "B1 vocabulary items: lemma, gender, gloss, level",
    "lexicon": "every permitted word form, for the vocabulary check",
    "clips": "transcribed human recordings, with the path of the audio file",
    "grammar": "the grammar points, with prerequisites",
    "exercises": "every validated exercise, kept so it can be served again",
    "events": "the learner's event log: append-only facts, replayed for progress",
    "memory": "the learner's history before the 4 December 2026 reset, read-only",
    "story": "the sixty-day story: its bible, cast, places and the best version of each day",
    "story_runs": "every story draft and every judge verdict, kept to show the story improving",
    "model_calls": "every model call: task, model, prompt, output, checks, latency, tokens",
}

# Chroma refuses larger batches; it reports its own limit, which is higher.
BATCH = 1000

# Appends number themselves from the collection's count, so two threads appending at
# once (a web request and the prefetcher) would take the same number. One lock per
# process is enough: one process writes to the learner's log.
_APPEND_LOCK = threading.Lock()

# Judge prompts on the stored sixty days are 11,905–16,094 characters. A cap of
# 8,000 kept the instruction and dropped the day, so the row was neither a trace
# nor training data. 48,000 holds a judge prompt and a comparison of two rendered
# days, and still stops a runaway prompt.
MODEL_CALL_TEXT_LIMIT = 48_000

Embedder = Callable[[list[str]], Sequence[Sequence[float]]]


class AppendOnlyError(RuntimeError):
    """A write that would change or remove history."""


@dataclass(frozen=True)
class Record:
    id: str
    document: str
    metadata: dict[str, Any] = field(default_factory=dict)
    embedding: Sequence[float] | None = None


@dataclass(frozen=True)
class ModelCall:
    """One model call kept for training data and cost. Append-only."""

    task: str
    model: str
    provider: str
    prompt: str
    output: str
    passed: bool | None = None
    attempts: int = 1
    error: str | None = None
    latency_ms: int = 0
    input_tokens: int = 0
    output_tokens: int = 0


@cache
def client() -> ClientAPI:
    CHROMA_PATH.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(CHROMA_PATH))


def collection(name: str) -> chromadb.Collection:
    if name not in COLLECTIONS:
        raise KeyError(f"unknown collection {name!r}; known: {sorted(COLLECTIONS)}")
    return client().get_or_create_collection(
        name,
        embedding_function=None,  # vectors come from nomic-embed-text, never Chroma's default
        configuration={"hnsw": {"space": "cosine"}},
        metadata={"about": COLLECTIONS[name]},
    )


def clean(metadata: dict[str, Any]) -> dict[str, str | int | float | bool]:
    """Chroma takes str, int, float and bool. None is dropped; anything else is JSON."""
    out: dict[str, str | int | float | bool] = {}
    for key, value in metadata.items():
        if value is None:
            continue
        if isinstance(value, str | int | float | bool):
            out[key] = value
        else:
            out[key] = json.dumps(value, ensure_ascii=False, sort_keys=True)
    return out


def default_embedder(texts: list[str]) -> Sequence[Sequence[float]]:
    vectors = embed(texts)
    if vectors is None:
        raise RuntimeError("the embedding model is unreachable: start Ollama (nomic-embed-text)")
    return [v.tolist() for v in vectors]


def _vectors(records: Sequence[Record], embedder: Embedder) -> list[list[float]]:
    missing = [i for i, r in enumerate(records) if r.embedding is None]
    fresh: dict[int, list[float]] = {}
    for start in range(0, len(missing), 64):
        chunk = missing[start : start + 64]
        made = embedder([records[i].document for i in chunk])
        fresh.update({i: list(map(float, v)) for i, v in zip(chunk, made, strict=True)})
    return [
        fresh[i] if r.embedding is None else list(map(float, r.embedding))
        for i, r in enumerate(records)
    ]


def _write(name: str, records: Sequence[Record], embedder: Embedder, *, upsert: bool) -> int:
    target = collection(name)
    for start in range(0, len(records), BATCH):
        chunk = records[start : start + BATCH]
        args: dict[str, Any] = {
            "ids": [r.id for r in chunk],
            "documents": [r.document for r in chunk],
            "metadatas": [clean(r.metadata) or {"_": 0} for r in chunk],
            "embeddings": _vectors(chunk, embedder),
        }
        (target.upsert if upsert else target.add)(**args)
    return len(records)


def put(name: str, records: Sequence[Record], embedder: Embedder = default_embedder) -> int:
    """Insert or replace content. History collections refuse this."""
    if name in HISTORY:
        raise AppendOnlyError(f"{name} is history: use append(), which never replaces")
    return _write(name, records, embedder, upsert=True)


def append(
    name: str,
    records: Sequence[Record],
    embedder: Embedder = default_embedder,
    *,
    skip_existing: bool = False,
) -> int:
    """Insert history. An id that already exists is an error, or skipped if asked."""
    if name not in HISTORY:
        raise ValueError(f"{name} is content: use put()")
    have = set(collection(name).get(ids=[r.id for r in records], include=[])["ids"])
    if have and not skip_existing:
        raise AppendOnlyError(
            f"{name} already holds {sorted(have)[:3]}: history is never rewritten"
        )
    new = [r for r in records if r.id not in have]
    return _write(name, new, embedder, upsert=False) if new else 0


def append_model_call(call: ModelCall, embedder: Embedder = default_embedder) -> str:
    """Append one model call. History: the id is new, and a later put is refused."""
    with _APPEND_LOCK:
        seq = collection("model_calls").count() + 1
        record_id = f"call:{seq:09d}"
        document = (
            f"{call.task} · {call.provider}:{call.model}\n"
            f"{call.prompt[:500]}\n→ {call.output[:500]}"
        )
        append(
            "model_calls",
            [
                Record(
                    record_id,
                    document,
                    {
                        "seq": seq,
                        "task": call.task,
                        "model": call.model,
                        "provider": call.provider,
                        "prompt": call.prompt[:MODEL_CALL_TEXT_LIMIT],
                        "output": call.output[:MODEL_CALL_TEXT_LIMIT],
                        "passed": "" if call.passed is None else call.passed,
                        "attempts": call.attempts,
                        "error": call.error or "",
                        "latency_ms": call.latency_ms,
                        "input_tokens": call.input_tokens,
                        "output_tokens": call.output_tokens,
                        "ts": datetime.now(UTC).isoformat(timespec="milliseconds"),
                    },
                )
            ],
            embedder,
        )
    return record_id


def append_event(
    kind: str,
    payload: dict[str, Any],
    document: str,
    *,
    ts: str | None = None,
    embedder: Embedder = default_embedder,
) -> int:
    """One learner fact. `seq` orders the log; `document` is what gets embedded.

    Returns the sequence number, which is also the event's id in the read model.
    The vector is made before the lock is taken, so a slow embedder never holds
    up another thread's append.
    """
    vector = list(map(float, embedder([document])[0]))
    with _APPEND_LOCK:
        seq = collection("events").count() + 1
        record = Record(
            id=f"event:{seq:09d}",
            document=document,
            metadata={
                "seq": seq,
                "kind": kind,
                "ts": ts or datetime.now(UTC).isoformat(timespec="milliseconds"),
                "payload": json.dumps(payload, ensure_ascii=False, sort_keys=True),
            },
            embedding=vector,
        )
        append("events", [record], embedder)
    return seq


def events(kinds: Iterable[str] | None = None) -> list[dict[str, Any]]:
    """The whole log in order, payloads decoded. The input to every projection."""
    where: Any = {"kind": {"$in": list(kinds)}} if kinds else None
    got = collection("events").get(where=where, include=["metadatas"])
    rows = [{**m, "payload": json.loads(str(m["payload"]))} for m in got["metadatas"] or []]
    return sorted(rows, key=lambda r: int(r["seq"]))


def search(
    name: str,
    text: str,
    n: int = 5,
    where: Any = None,
    embedder: Embedder = default_embedder,
) -> list[dict[str, Any]]:
    """Nearest records by meaning, with cosine similarity (1 = same direction)."""
    vector = list(map(float, embedder([text])[0]))
    got = collection(name).query(
        query_embeddings=[vector],
        n_results=n,
        where=where,
        include=["documents", "metadatas", "distances"],
    )
    return [
        {"id": i, "document": d, "metadata": m, "similarity": 1.0 - float(dist)}
        for i, d, m, dist in zip(
            got["ids"][0],
            (got["documents"] or [[]])[0],
            (got["metadatas"] or [[]])[0],
            (got["distances"] or [[]])[0],
            strict=True,
        )
    ]


def update_metadata(name: str, record_id: str, changes: dict[str, Any]) -> None:
    """Change some metadata of one content record, keeping its text and vector."""
    if name in HISTORY:
        raise AppendOnlyError(f"{name} is history: its records are never changed")
    target = collection(name)
    got = target.get(ids=[record_id], include=["metadatas"])
    if not got["ids"]:
        raise KeyError(f"{name} has no record {record_id!r}")
    merged = {**(got["metadatas"] or [{}])[0], **changes}
    target.update(ids=[record_id], metadatas=[clean(merged)])


def remove(name: str, ids: Sequence[str]) -> None:
    """Delete content records (a clip whose audio file is gone). History refuses."""
    if name in HISTORY:
        raise AppendOnlyError(f"{name} is history: use append(), which never removes")
    if ids:
        collection(name).delete(ids=list(ids))


def get(name: str, ids: Sequence[str] | None = None, where: Any = None) -> list[dict[str, Any]]:
    """Records by id or by metadata filter, without their vectors."""
    got = collection(name).get(
        ids=list(ids) if ids is not None else None, where=where, include=["documents", "metadatas"]
    )
    return [
        {"id": i, "document": d, "metadata": m or {}}
        for i, d, m in zip(got["ids"], got["documents"] or [], got["metadatas"] or [], strict=True)
    ]


def everything(name: str) -> list[dict[str, Any]]:
    """Every record of a collection, read in pages so a large one is not one query."""
    target = collection(name)
    total, out, page = target.count(), [], 5000
    for offset in range(0, total, page):
        got = target.get(offset=offset, limit=page, include=["documents", "metadatas"])
        out.extend(
            {"id": i, "document": d, "metadata": m or {}}
            for i, d, m in zip(
                got["ids"], got["documents"] or [], got["metadatas"] or [], strict=True
            )
        )
    return out


def exists() -> bool:
    """Whether a workspace has been written at all (tests start without one)."""
    return CHROMA_PATH.exists() and any(CHROMA_PATH.iterdir())


def counts() -> dict[str, int]:
    return {name: collection(name).count() for name in COLLECTIONS}


def unit(vector: Sequence[float]) -> list[float]:
    array = np.asarray(vector, dtype=np.float32)
    norm = float(np.linalg.norm(array))
    return (array / norm if norm else array).tolist()
