"""What Jana asks a model to do. One function per task, each a goal and a schema.

Tasks take plain values and return an `Answer`; they read no database and know
nothing of the backend. The backend passes in what a task needs, including the
syllabus check, through `backend/agent_service.py`.
"""

from __future__ import annotations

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
    # The day's brief from the story plan: how this character behaves today, the
    # learner's mission, where the story is. Empty before the story is written.
    brief: str = ""
    # Who is in the scene besides him, the written opening, and Sie or du.
    cast: str = ""
    opening: str = ""
    address: str = ""
    mission: str = ""


def npc_line(client: ModelClient, check: Checker, scene: Scene, history: str) -> Answer[NpcLine]:
    system = instructions.load("npc").render(
        setting=scene.setting,
        npc=scene.npc,
        theme=scene.theme,
        cast=scene.cast or "only you and him",
        address=scene.address or "Use Sie until the scene has switched to du.",
        brief=scene.brief,
        vocabulary=scene.vocabulary,
    )
    blocks: list[str] = []
    if scene.opening:
        blocks.append(
            "Opening of the scene (the start of the transcript, not a second conversation):\n"
            + scene.opening
        )
    if history:
        blocks.append(f"Everything said so far, in order:\n{history}\n\nSay your next line.")
    else:
        blocks.append("Open the scene. Greet him and ask him something about today's mission.")
    prompt = Prompt(system, "\n\n".join(blocks), temperature=0.75, max_tokens=500)
    return ask_german(client, prompt, NpcLine, check, _spoken)


def learner_line(
    client: ModelClient, check: Checker, scene: Scene, english: str
) -> Answer[LearnerLine]:
    system = instructions.load("render").render(
        setting=scene.setting,
        npc=scene.npc,
        address=scene.address or "Match the form of address already used in the scene.",
        scene=scene.mission or "Stay inside the scene.",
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
    """Only the spoken line is German; the rest of a turn is English for the learner."""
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
