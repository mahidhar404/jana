"""The one way the backend reaches the agent.

Every model call goes through here. It holds the clients, and it gives each German
task the syllabus check built from the learner's database, so no generated German
reaches a learner without passing `lexicon.check()`.

Tests swap in a stub with `use()`; the app builds real clients on first use, which
is also the only time `.env` is read.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from agent import models, tasks
from agent.embeddings import EMBED_MODEL, embed
from agent.models import Messages, ModelClient
from agent.schemas import (
    CorrectionResult,
    GrammarExplanation,
    JsonObject,
    LearnerLine,
    NpcLine,
    SchreibenGrade,
    SentenceExplanation,
    SprechenGrade,
    TutorTurn,
)
from agent.structured import Answer, Checker, german_strings
from agent.tasks import Scene
from backend import lexicon

__all__ = ["EMBED_MODEL", "Scene", "embed", "german_strings"]

_clients: dict[str, ModelClient] = {}


def use(client: ModelClient | None) -> None:
    """Route every task to `client`; None goes back to the configured models."""
    _clients.clear()
    if client is not None:
        _clients["authoring"] = _clients["local"] = client


def authoring() -> ModelClient:
    """German the learner learns from: strongest remote first, local fallback."""
    if "authoring" not in _clients:
        models.load_dotenv()
        _clients["authoring"] = models.authoring_client()
    return _clients["authoring"]


def local() -> ModelClient:
    if "local" not in _clients:
        models.load_dotenv()
        _clients["local"] = models.local_client()
    return _clients["local"]


def syllabus_check(conn: sqlite3.Connection) -> Checker:
    allowed = lexicon.build(conn)
    return lambda text: lexicon.check(text, allowed)


def npc_line(conn: sqlite3.Connection, scene: Scene, history: str) -> Answer[NpcLine]:
    return tasks.npc_line(authoring(), syllabus_check(conn), scene, history)


def learner_line(conn: sqlite3.Connection, **scene: str) -> Answer[LearnerLine]:
    return tasks.learner_line(authoring(), syllabus_check(conn), **scene)


def tutor_turn(conn: sqlite3.Connection, targets: str, conversation: Messages) -> Answer[TutorTurn]:
    return tasks.tutor_turn(
        authoring(), syllabus_check(conn), targets=targets, conversation=conversation
    )


def write_exercise(
    conn: sqlite3.Connection,
    instruction: str,
    contract: str,
    german_keys: frozenset[str] = frozenset(),
) -> Answer[JsonObject]:
    return tasks.write_exercise(
        authoring(), syllabus_check(conn), instruction, contract, german_keys
    )


def correct(sentence: str) -> Answer[CorrectionResult]:
    return tasks.correct(authoring(), sentence)


def explain_grammar(german: str) -> Answer[GrammarExplanation]:
    return tasks.explain_grammar(authoring(), german)


def explain_sentence(german: str) -> Answer[SentenceExplanation]:
    return tasks.explain_sentence(authoring(), german)


def grade_schreiben(conn: sqlite3.Connection, text: str, teil: int) -> Answer[SchreibenGrade]:
    return tasks.grade_schreiben(authoring(), syllabus_check(conn), text, teil)


def grade_sprechen(
    conn: sqlite3.Connection, transcript: str, prompt: str, teil: int
) -> Answer[SprechenGrade]:
    return tasks.grade_sprechen(authoring(), syllabus_check(conn), transcript, prompt, teil)


def label_words(instruction: str, payload: str, max_tokens: int = 2000) -> dict[str, Any]:
    """Offline jobs; an empty dict when the model gave no usable answer."""
    answer = tasks.label_words(authoring(), instruction, payload, max_tokens)
    return answer.output.as_dict() if answer.output else {}


def health() -> dict[str, Any]:
    """What the app can reach: the local model, and the remote that authors German."""
    models.load_dotenv()
    remotes = models.configured_remotes()
    return {
        "ollama": models.ollama_up(),
        "local_model": local().name,
        "remote": bool(remotes),
        "remote_model": models.client_for(remotes[0]).name if remotes else "",
    }
