"""The shape of every model output. Free text is never parsed with a regex."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class NpcLine(BaseModel):
    de: str = Field(description="What the character says, German only")
    en: str = Field(description="The same, in natural English")
    options: list[str] = Field(
        default_factory=list,
        description=(
            "Two or three short German sentences he could say next. "
            "Constrained choices that fit the scene."
        ),
    )


class LearnerLine(BaseModel):
    de: str = Field(description="The learner's sentence in German")
    note: str = Field(description="One short English tip about a word or ending, or empty")


class GrammarError(BaseModel):
    span: str = Field(description="Exact substring of the input that is wrong")
    correction: str = Field(description="What it should be")
    rule_id: str = Field(description="An id from the rule taxonomy")
    explanation: str = Field(description="Short, in English, at learner level")


class CorrectionResult(BaseModel):
    has_error: bool
    errors: list[GrammarError]
    corrected_sentence: str = Field(description="The full corrected sentence, or the input")


class GrammarPoint(BaseModel):
    part: str
    rule: str
    why: str


class GrammarExplanation(BaseModel):
    summary: str
    points: list[GrammarPoint]
    word_order: str


class SentenceExplanation(BaseModel):
    grammar_breakdown: str
    key_rule: str


class TutorTurn(BaseModel):
    de: str
    en: str
    literal_en: str
    correction: str
    grammar_tip: str
    encouragement: str
    quick_replies: list[str]


class WritingCorrection(BaseModel):
    was: str
    should_be: str
    why: str


class SchreibenGrade(BaseModel):
    erfuellung: int = Field(ge=0, le=5)
    kohaerenz: int = Field(ge=0, le=5)
    wortschatz: int = Field(ge=0, le=5)
    strukturen: int = Field(ge=0, le=5)
    corrections: list[WritingCorrection]
    feedback: str
    better_version: str


class SprechenGrade(BaseModel):
    score: int = Field(ge=0, le=10)
    good: str
    fix: str
    model_answer: str


class JsonObject(BaseModel):
    """Exercise bodies and offline jobs, whose shape is described in the instruction."""

    model_config = {"extra": "allow"}

    def as_dict(self) -> dict[str, Any]:
        return dict(self.model_extra or {})


def json_schema(schema: type[BaseModel]) -> dict[str, Any] | None:
    """The schema a provider can enforce, made strict: every field required and no
    others. A free-form object has no schema to enforce and returns None."""
    if schema is JsonObject:
        return None
    return _strict(schema.model_json_schema())


def _strict(node: Any) -> Any:
    if isinstance(node, dict):
        node = {k: _strict(v) for k, v in node.items()}
        if node.get("type") == "object" and "properties" in node:
            node["additionalProperties"] = False
            node["required"] = list(node["properties"])
        for bound in ("minimum", "maximum"):
            node.pop(bound, None)
        return node
    if isinstance(node, list):
        return [_strict(v) for v in node]
    return node


# ------------------------------------------------------------------ the story
# The sixty-day story (decision V4, 4 December 2026). DeepSeek writes it; the judge
# scores it; the backend keeps the best version of each day in Chroma.


class CastMember(BaseModel):
    id: str = Field(description="Short lowercase id, e.g. 'lena'")
    name: str = Field(description="The name as it appears in German text")
    role_en: str = Field(description="Who they are to him, in English")
    description_en: str = Field(description="Two sentences: looks, manner, life")
    goal_en: str = Field(description="What they want across the story")
    first_day: int = Field(ge=1, le=60)


class Place(BaseModel):
    id: str = Field(description="Short lowercase id, e.g. 'cafe_kanal'")
    name_de: str = Field(description="The place's name in German, e.g. 'Café am Kanal'")
    description_en: str
    first_day: int = Field(ge=1, le=60)


class DayOutline(BaseModel):
    day: int = Field(ge=1, le=60)
    title_de: str = Field(description="Two to four German words")
    logline_en: str = Field(description="One sentence: what happens and what is at stake")
    place_id: str
    cast_ids: list[str]


class StoryBible(BaseModel):
    premise_en: str
    protagonist_en: str = Field(description="Who he is: background, job, what he wants")
    cast: list[CastMember]
    places: list[Place]
    days: list[DayOutline] = Field(description="Exactly sixty, day 1 to day 60 in order")


class SceneLine(BaseModel):
    speaker: str = Field(description="A cast id, or 'learner' for him")
    de: str = Field(description="German only")
    en: str = Field(description="The same line in natural English")


class SideMission(BaseModel):
    title_en: str
    task_en: str = Field(description="What he has to do, which needs German")


class DayPlan(BaseModel):
    day: int = Field(ge=1, le=60)
    title_de: str
    title_en: str
    place_id: str
    cast_ids: list[str]
    summary_en: str = Field(description="Three or four sentences: what happens today")
    main_mission_en: str = Field(description="The one thing he must achieve today, in English")
    side_missions: list[SideMission] = Field(description="One to three")
    npc_id: str = Field(description="The cast member he talks with in today's conversation")
    npc_brief_en: str = Field(
        description="How that character behaves in the live conversation and what they want"
    )
    opening: list[SceneLine] = Field(description="Three to six lines that open the scene")
    cliffhanger_en: str = Field(description="How the day ends, so he wants tomorrow")
    target_words: list[str] = Field(description="The listed words the opening uses")
    grammar_focus: str
    goethe_topic: str


class Criterion(BaseModel):
    score: int = Field(ge=1, le=5)
    reason: str = Field(description="One sentence that cites the day")


class StoryVerdict(BaseModel):
    continuity: Criterion
    arc: Criterion
    character: Criterion
    level: Criterion
    learning: Criterion
    engagement: Criterion
    authenticity: Criterion
    respect: Criterion
    fix_en: str = Field(description="The two changes that would most improve this day")


class Preference(BaseModel):
    better: str = Field(description="'A' or 'B'")
    reason: str
