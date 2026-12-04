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

from agent import models, storyteller, tasks, trace
from agent.embeddings import EMBED_MODEL, embed
from agent.models import Messages, ModelClient
from agent.schemas import (
    CorrectionResult,
    DayPlan,
    GrammarExplanation,
    JsonObject,
    LearnerLine,
    NpcLine,
    Preference,
    SchreibenGrade,
    SentenceExplanation,
    SprechenGrade,
    StoryBible,
    StoryVerdict,
    TutorTurn,
)
from agent.structured import Answer, Checker, german_strings
from agent.tasks import Scene
from backend import lexicon, store

Tool = storyteller.Tool
AgentRun = storyteller.AgentRun

__all__ = [
    "EMBED_MODEL",
    "AgentRun",
    "DayPlan",
    "Preference",
    "Scene",
    "StoryBible",
    "StoryVerdict",
    "Tool",
    "embed",
    "german_strings",
]

_clients: dict[str, ModelClient] = {}


def use(client: ModelClient | None) -> None:
    """Route every task to `client`; None goes back to the configured models."""
    _clients.clear()
    if client is not None:
        _clients["default"] = client
        # Tests do not need every stub reply written to Chroma.
        trace.set_recorder(None)
    else:
        _install_recorder()


def _install_recorder() -> None:
    """Every live model call is kept in Chroma for training data and cost."""

    def record(call: dict[str, Any]) -> None:
        store.append_model_call(
            store.ModelCall(
                task=str(call["task"]),
                model=str(call["model"]),
                provider=str(call["provider"]),
                prompt=str(call["prompt"]),
                output=str(call["output"]),
                passed=call.get("passed"),
                attempts=int(call.get("attempts") or 1),
                error=call.get("error"),
                latency_ms=int(call.get("latency_ms") or 0),
                input_tokens=int(call.get("input_tokens") or 0),
                output_tokens=int(call.get("output_tokens") or 0),
            )
        )

    trace.set_recorder(record)


def authoring() -> ModelClient:
    """Every task: DeepSeek first, the local Gemma as the fallback."""
    if "default" not in _clients:
        models.load_dotenv()
        _clients["default"] = models.default_client()
        _install_recorder()
    return _clients["default"]


def syllabus_check(conn: sqlite3.Connection, *, strict_names: bool = False) -> Checker:
    """The vocabulary check, with the story's cast and place names allowed as names.

    Names used to pass only by being capitalised mid-sentence, which let any
    capitalised noun through and failed a name at the start of a sentence. The
    cast list is the precise version of that rule. The live NPC uses
    `strict_names` so a capitalised word that is not in that list counts as
    unknown, the same way the story workshop does.
    """
    from backend import storyplan  # noqa: PLC0415 - storyplan imports store, which imports this

    names = {lexicon.fold_word(name) for name in storyplan.names()}
    allowed = lexicon.build(conn) | names
    return lambda text: lexicon.check(text, allowed, strict_names=strict_names)


def npc_line(conn: sqlite3.Connection, scene: Scene) -> Answer[NpcLine]:
    """The character's next line. DeepSeek first, Gemma only if that call fails.

    The scene carries the storyline, the day's vocabulary, the transcript and
    the target words not yet said. See `agent/instructions/npc.md`.
    """
    return tasks.npc_line(authoring(), syllabus_check(conn, strict_names=True), scene)


def learner_line(conn: sqlite3.Connection, scene: Scene, english: str) -> Answer[LearnerLine]:
    return tasks.learner_line(authoring(), syllabus_check(conn), scene, english)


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


# ------------------------------------------------------------------ the story
def tool_client() -> storyteller.ToolClient:
    """The model that can call tools: DeepSeek (Gemma's server does not do tools).

    A test's stub is used when it can call tools, so the story engine is tested
    without the network. The workshop calls this without `authoring()`, and
    `authoring()` is otherwise the only place that installs the Chroma recorder.
    `storyteller` already records each tool round; without the install those
    records are a no-op and never reach `model_calls`.
    """
    current = _clients.get("default")
    if current is not None and hasattr(current, "chat_with_tools"):
        return current  # type: ignore[return-value]
    models.load_dotenv()
    _install_recorder()
    return models.client_for("deepseek")  # type: ignore[return-value]


def story_bible(spine: str, brief: str) -> Answer[StoryBible]:
    return tasks.story_bible(authoring(), spine, brief)


def write_day(
    brief: str, tools: list[storyteller.Tool], validate: storyteller.Validator
) -> storyteller.AgentRun[DayPlan]:
    return tasks.write_day(tool_client(), brief, tools, validate)


def judge_day(context: str, day: str) -> Answer[StoryVerdict]:
    return tasks.judge_day(authoring(), context, day)


def compare_days(context: str, a: str, b: str) -> Answer[Preference]:
    return tasks.compare_days(authoring(), context, a, b)


def health() -> dict[str, Any]:
    """Whether each of the two models answers, and which model it is."""
    models.load_dotenv()
    configured = models.configured()
    return {
        name: {
            "up": name in configured and models.reachable(name),
            "model": models.client_for(name).name if name in configured else "",
        }
        for name in models.PREFERENCE
    }
