"""The shape of every model output. Free text is never parsed with a regex."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class NpcLine(BaseModel):
    de: str = Field(description="What the character says, German only")
    en: str = Field(description="The same, in natural English")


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
