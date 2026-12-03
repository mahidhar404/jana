"""What Jana asks a model to do. One function per task, each a goal and a schema.

Tasks take plain values and return an `Answer`; they read no database and know
nothing of the backend. The backend passes in what a task needs, including the
syllabus check, through `backend/agent_service.py`.
"""

from __future__ import annotations

import context
from agent import instructions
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
from agent.structured import Answer, Checker, ask, ask_german, german_strings

SCHREIBEN_FOCUS = {
    2: "For Teil 2, check that he states his opinion clearly and argues for it.",
    3: "For Teil 3, check for formal register: Sie, a formal greeting and sign-off.",
}
SPRECHEN_FOCUS = {
    1: "For Teil 1, grade on interaction, negotiation and making suggestions.",
    2: "For Teil 2, grade on structure, coherence and covering every keyword.",
    3: "For Teil 3, grade on spontaneous reaction.",
}


def npc_line(client: ModelClient, check: Checker, *, setting: str, npc: str, theme: str,
             vocabulary: str, history: str) -> Answer[NpcLine]:
    system = instructions.load("npc").render(
        setting=setting, npc=npc, theme=theme,
        vocabulary=f"Work these words in naturally if you can: {vocabulary}" if vocabulary else "")
    user = (f"So far:\n{history}\n\nSay your next line." if history
            else "Open the scene. Greet him and ask him something.")
    return ask_german(client, system, user, NpcLine, check, lambda o: [o.de],
                      temperature=0.75, max_tokens=500)


def learner_line(client: ModelClient, check: Checker, *, setting: str, npc: str,
                 english: str) -> Answer[LearnerLine]:
    system = instructions.load("render").render(setting=setting, npc=npc)
    return ask_german(client, system, f'He wants to say: "{english}"', LearnerLine, check,
                      lambda o: [o.de], temperature=0.75, max_tokens=500)


def correct(client: ModelClient, sentence: str) -> Answer[CorrectionResult]:
    rules = "\n".join(f"- {r.rule_id}: {r.meaning}" + (f" ({r.example})" if r.example else "")
                      for r in context.grammar_rules())
    system = instructions.load("correction").render(rules=rules)
    return ask(client, system, sentence, CorrectionResult, temperature=0.2)


def explain_grammar(client: ModelClient, german: str) -> Answer[GrammarExplanation]:
    return ask(client, instructions.load("grammar").render(), german, GrammarExplanation,
               temperature=0.2, max_tokens=700)


def explain_sentence(client: ModelClient, german: str) -> Answer[SentenceExplanation]:
    return ask(client, instructions.load("explain_sentence").render(), german,
               SentenceExplanation, max_tokens=400)


def tutor_turn(client: ModelClient, check: Checker, *, targets: str,
               conversation: Messages) -> Answer[TutorTurn]:
    system = instructions.load("tutor").render(targets=targets)
    return ask_german(client, system, conversation, TutorTurn, check, lambda o: [o.de],
                      temperature=0.7, max_tokens=600)


def grade_schreiben(client: ModelClient, text: str, teil: int) -> Answer[SchreibenGrade]:
    system = instructions.load("schreiben").render(teil_focus=SCHREIBEN_FOCUS.get(teil, ""))
    return ask(client, system, f"The student wrote:\n\n{text}", SchreibenGrade,
               max_tokens=900)


def grade_sprechen(client: ModelClient, transcript: str, prompt: str,
                   teil: int) -> Answer[SprechenGrade]:
    system = instructions.load("sprechen").render(teil_focus=SPRECHEN_FOCUS.get(teil, ""))
    return ask(client, system, f"Question: {prompt}\n\nHe said: {transcript}", SprechenGrade,
               max_tokens=600)


def write_exercise(client: ModelClient, check: Checker, instruction: str,
                   contract: str) -> Answer[JsonObject]:
    """An exam exercise whose shape the backend's exercise spec describes."""
    return ask_german(client, f"{instruction}\n\n{contract}", "Produce it now.", JsonObject,
                      check, lambda o: _german_of(o), max_tokens=900)


def label_words(client: ModelClient, instruction: str, payload: str,
                max_tokens: int = 2000) -> Answer[JsonObject]:
    """Offline lexicography: glosses, verdicts and classes for lists of words."""
    return ask(client, instruction, payload, JsonObject, temperature=0.0,
               max_tokens=max_tokens)


def _german_of(output: JsonObject) -> list[str]:
    return german_strings(output.as_dict())
