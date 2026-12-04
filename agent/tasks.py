"""What Jana asks a model to do. One function per task, each a goal and a schema.

Tasks take plain values and return an `Answer`; they read no database and know
nothing of the backend. The backend passes in what a task needs, including the
syllabus check, through `backend/agent_service.py`.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import context
from agent import instructions, storyteller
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
from agent.structured import (
    STRUCTURAL_KEYS,
    Answer,
    Checker,
    Prompt,
    ask,
    ask_german,
    german_strings,
)

SCHREIBEN_FOCUS = {
    2: "For Teil 2, check that he states his opinion clearly and argues for it.",
    3: "For Teil 3, check for formal register: Sie, a formal greeting and sign-off.",
}
SPRECHEN_FOCUS = {
    1: "For Teil 1, grade on interaction, negotiation and making suggestions.",
    2: "For Teil 2, grade on structure, coherence and covering every keyword.",
    3: "For Teil 3, grade on spontaneous reaction.",
}


@dataclass(frozen=True)
class Scene:
    """Where today's story takes place, and the words it should walk past."""

    setting: str
    npc: str
    theme: str
    vocabulary: str
    # Short brief kept for callers that have no written day yet.
    brief: str = ""
    # The sixty-day arc plus today's beat, mission and opening.
    storyline: str = ""
    # The whole transcript. Empty before anyone has spoken.
    history: str = ""
    # Target lemmas not yet said, and how to recognise one in a reply.
    uncovered: tuple[str, ...] = ()
    mentioned: Callable[[str, str], bool] | None = None


# Articles are not the word. "die Milch" is covered when he says "Milch".
_ARTICLES = frozenset({"der", "die", "das", "sich"})


def _mentions(text: str, lemma: str) -> bool:
    """Whether the lemma's head word is written out in `text`.

    Real inflection (Brot/Brote, Apfel/Äpfel) is decided by the caller, which
    has the lexicon. This default is the head-word check used when nobody
    passed one.
    """
    parts = [part for part in lemma.split() if part.casefold() not in _ARTICLES]
    head = (parts[-1] if parts else lemma).casefold()
    return bool(head) and head in text.casefold()


def npc_line(client: ModelClient, check: Checker, scene: Scene) -> Answer[NpcLine]:
    """One line from today's character.

    The character is a guide through today's beat and a vocabulary coach.
    The call carries the full storyline, the day's vocabulary and the whole
    transcript. The line should move the mission and use a target word that
    has not been said yet. `options` are the constrained replies he can tap.
    One reminder if the first legal line misses those words; if that pass
    fails, the first legal line stands, because he is waiting.
    """
    covers = scene.mentioned or _mentions
    prompt = _npc_prompt(scene)
    answer = ask_german(client, prompt, NpcLine, check, _spoken)
    if answer.output is None or not _misses_target(answer.output.de, scene.uncovered, covers):
        return answer
    named = ", ".join(scene.uncovered)
    reminded = Prompt(
        prompt.system,
        (
            f"{prompt.user}\n\n"
            "That line used none of the still-uncovered target words. "
            f"Use at least one of these in de, in a natural form: {named}. "
            "Keep the mission moving. options stays two or three short German "
            "sentences he could say next, and at least one of them uses one of those words."
        ),
        temperature=prompt.temperature,
        max_tokens=prompt.max_tokens,
    )
    second = ask_german(client, reminded, NpcLine, check, _spoken)
    return second if second.output is not None else answer


def _misses_target(
    german: str, uncovered: Sequence[str], covers: Callable[[str, str], bool]
) -> bool:
    return bool(uncovered) and not any(covers(german, lemma) for lemma in uncovered)


def _npc_prompt(scene: Scene) -> Prompt:
    system = instructions.load("npc").render(
        setting=scene.setting, npc=scene.npc, theme=scene.theme
    )
    storyline = scene.storyline.strip() or scene.brief.strip()
    if not storyline:
        storyline = "No written storyline for this day. Stay in the scene and on today's topic."
    vocabulary = scene.vocabulary.strip() or "No target words for today."
    if scene.history.strip():
        transcript = scene.history.strip()
    else:
        transcript = (
            "Nothing has been said yet. Open the scene: greet him and take "
            "the first step of the mission."
        )
    user = "\n".join(
        (
            "STORYLINE",
            storyline,
            "",
            "DAY VOCABULARY",
            vocabulary,
            "",
            "HISTORY",
            transcript,
            "",
            "Say your next line. Advance the mission by one step. "
            "If a target word is still uncovered, use at least one in de. "
            "Put two or three constrained replies in options.",
        )
    )
    return Prompt(system, user, temperature=0.75, max_tokens=700)


def learner_line(
    client: ModelClient, check: Checker, scene: Scene, english: str
) -> Answer[LearnerLine]:
    system = instructions.load("render").render(
        setting=scene.setting,
        npc=scene.npc,
        storyline=scene.storyline.strip() or "No storyline was given.",
        vocabulary=scene.vocabulary.strip() or "No target words were given.",
        history=scene.history.strip() or "Nothing has been said yet.",
    )
    prompt = Prompt(system, f'He wants to say: "{english}"', temperature=0.75, max_tokens=500)
    return ask_german(client, prompt, LearnerLine, check, _spoken)


def correct(client: ModelClient, sentence: str) -> Answer[CorrectionResult]:
    rules = "\n".join(
        f"- {r.rule_id}: {r.meaning}" + (f" ({r.example})" if r.example else "")
        for r in context.grammar_rules()
    )
    system = instructions.load("correction").render(rules=rules)
    return ask(client, Prompt(system, sentence, temperature=0.2), CorrectionResult)


def explain_grammar(client: ModelClient, german: str) -> Answer[GrammarExplanation]:
    system = instructions.load("grammar").render()
    return ask(client, Prompt(system, german, temperature=0.2, max_tokens=700), GrammarExplanation)


def explain_sentence(client: ModelClient, german: str) -> Answer[SentenceExplanation]:
    system = instructions.load("explain_sentence").render()
    return ask(client, Prompt(system, german, max_tokens=400), SentenceExplanation)


def tutor_turn(
    client: ModelClient, check: Checker, *, targets: str, conversation: Messages
) -> Answer[TutorTurn]:
    system = instructions.load("tutor").render(targets=targets)
    prompt = Prompt(system, conversation, temperature=0.7, max_tokens=600)
    return ask_german(client, prompt, TutorTurn, check, _tutor_german)


def grade_schreiben(
    client: ModelClient, check: Checker, text: str, teil: int
) -> Answer[SchreibenGrade]:
    system = instructions.load("schreiben").render(teil_focus=SCHREIBEN_FOCUS.get(teil, ""))
    prompt = Prompt(system, f"The student wrote:\n\n{text}", max_tokens=900)
    return ask_german(client, prompt, SchreibenGrade, check, _rewritten_german)


def grade_sprechen(
    client: ModelClient, check: Checker, transcript: str, prompt: str, teil: int
) -> Answer[SprechenGrade]:
    system = instructions.load("sprechen").render(teil_focus=SPRECHEN_FOCUS.get(teil, ""))
    asked = Prompt(system, f"Question: {prompt}\n\nHe said: {transcript}", max_tokens=600)
    return ask_german(client, asked, SprechenGrade, check, lambda grade: [grade.model_answer])


def write_exercise(
    client: ModelClient,
    check: Checker,
    instruction: str,
    contract: str,
    german_keys: frozenset[str] = frozenset(),
) -> Answer[JsonObject]:
    """An exam exercise whose shape the backend's exercise spec describes.

    `german_keys` names keys that are usually structure but are German in this shape,
    such as a grammar drill's `answer`, which is a sentence the learner is shown.
    """
    prompt = Prompt(f"{instruction}\n\n{contract}", "Produce it now.", 0.6, max_tokens=900)
    structural = STRUCTURAL_KEYS - german_keys
    return ask_german(
        client,
        prompt,
        JsonObject,
        check,
        lambda output: german_strings(output.as_dict(), structural),
    )


def label_words(
    client: ModelClient, instruction: str, payload: str, max_tokens: int = 2000
) -> Answer[JsonObject]:
    """Offline lexicography: glosses, verdicts and classes for lists of words."""
    prompt = Prompt(instruction, payload, temperature=0.0, max_tokens=max_tokens)
    return ask(client, prompt, JsonObject)


def _spoken(output: NpcLine | LearnerLine) -> list[str]:
    """German the learner may read or tap. English fields stay out of the check.

    The character's constrained options are sentences he might say next, so a
    C1 option is the same failure as a C1 line.
    """
    if isinstance(output, NpcLine):
        return [output.de, *output.options]
    return [output.de]


def _tutor_german(output: TutorTurn) -> list[str]:
    """The tutor's line, and the replies the learner is offered to say back."""
    return [output.de, *output.quick_replies]


def _rewritten_german(output: SchreibenGrade) -> list[str]:
    """The German the grader writes for him to learn from; what he wrote is his own."""
    return [output.better_version, *(fix.should_be for fix in output.corrections)]


# ------------------------------------------------------------------ the story
def story_bible(client: ModelClient, spine: str, brief: str) -> Answer[StoryBible]:
    """The cast, places and sixty one-line outlines. One long call."""
    system = instructions.load("story_bible").render(spine=spine)
    return ask(client, Prompt(system, brief, temperature=0.9, max_tokens=8000), StoryBible)


def write_day(
    client: storyteller.ToolClient,
    brief: str,
    tools: list[storyteller.Tool],
    validate: storyteller.Validator,
) -> storyteller.AgentRun[DayPlan]:
    """One day, researched with tools and submitted when its German passes."""
    job = storyteller.Assignment(instructions.load("story_day").render(), brief, DayPlan, validate)
    return storyteller.run(client, job, tools)


def judge_day(client: ModelClient, context: str, day: str) -> Answer[StoryVerdict]:
    system = instructions.load("story_judge").render()
    prompt = Prompt(system, f"{context}\n\nTHE DAY:\n{day}", temperature=0.1, max_tokens=1200)
    return ask(client, prompt, StoryVerdict)


def compare_days(client: ModelClient, context: str, a: str, b: str) -> Answer[Preference]:
    system = instructions.load("story_compare").render()
    user = f"{context}\n\nVERSION A:\n{a}\n\nVERSION B:\n{b}"
    return ask(client, Prompt(system, user, temperature=0.0, max_tokens=300), Preference)
