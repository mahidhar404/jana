"""Ask a model for one structured answer, and for German that passes a check.

This is the one loop every task uses. A reply that is not valid JSON for its
schema is a failure that is recorded, not hidden; German that a check rejects is
sent back with the words that failed, then given up on.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel, ValidationError

from agent import trace
from agent.models import Generation, Messages, ModelClient
from agent.schemas import json_schema

T = TypeVar("T", bound=BaseModel)

MAX_RETRIES = 2
# A one- or two-letter string is a label such as an option letter, not a word.
LABEL_LENGTH = 2

# Fields that carry English or structure rather than German. Checking them against
# a German syllabus rejects an exercise for containing English, which is what they
# are for; forgetting one gave a silent 100% template-fallback rate, twice.
STRUCTURAL_KEYS = frozenset(
    {
        "en",
        "english",
        "translation",
        "explanation",
        "hint_en",
        "why",
        "instruction_en",
        "note",
        "rule",
        "feedback",
        "good",
        "fix",
        "literal_en",
        "grammar_tip",
        "encouragement",
        "correction",
        "key",
        "answer",
        "stance",
        "who",
        "speaker",
        "id",
        "correct",
        "true",
    }
)


class GermanCheck(Protocol):
    """What a syllabus check reports. The backend's `lexicon.Report` is one."""

    @property
    def ok(self) -> bool: ...
    @property
    def unknown(self) -> list[str]: ...
    @property
    def coverage(self) -> float: ...
    @property
    def new_words(self) -> list[str]: ...


Checker = Callable[[str], GermanCheck]


@dataclass
class Answer[T: BaseModel]:
    """A task's result: the output, or why there is none, and what it took."""

    output: T | None
    generation: Generation
    attempts: int = 1
    error: str | None = None
    rejected: list[str] = field(default_factory=list)
    coverage: float = 0.0
    new_words: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.output is not None

    @property
    def provenance(self) -> str:
        return self.generation.provider if self.ok else "none"


@dataclass(frozen=True)
class Prompt:
    """What a task says to the model, and how freely it may answer."""

    system: str
    user: str | Messages
    temperature: float = 0.3
    max_tokens: int = 800


def ask[T: BaseModel](client: ModelClient, prompt: Prompt, schema: type[T]) -> Answer[T]:
    """One call, one schema-checked answer."""
    generation = client.complete(
        _messages(prompt, schema),
        json_schema=json_schema(schema),
        temperature=prompt.temperature,
        max_tokens=prompt.max_tokens,
    )
    if not generation.ok:
        trace.record(
            trace.Call(
                schema.__name__,
                generation,
                _prompt_text(prompt),
                passed=False,
                error=generation.error,
            )
        )
        return Answer(None, generation, error=generation.error)
    output, error = parse(generation.text, schema)
    trace.record(
        trace.Call(
            schema.__name__,
            generation,
            _prompt_text(prompt),
            passed=output is not None,
            error=error,
        )
    )
    return Answer(output, generation, error=error)


def ask_german[T: BaseModel](
    client: ModelClient,
    prompt: Prompt,
    schema: type[T],
    check: Checker,
    german: Callable[[T], Sequence[str]] | None = None,
) -> Answer[T]:
    """Ask until the German passes `check`, telling the model which words failed.

    `german` picks the German-bearing text out of an answer; by default every string
    outside `STRUCTURAL_KEYS`.
    """
    pick = german or (lambda output: german_strings(output.model_dump()))
    messages = _messages(prompt, schema)
    rejected: list[str] = []
    answer: Answer[T] = Answer(None, Generation("", "", "none", 0, error="not asked"))
    for attempt in range(1, MAX_RETRIES + 2):
        generation = client.complete(
            messages,
            json_schema=json_schema(schema),
            temperature=prompt.temperature,
            max_tokens=prompt.max_tokens,
        )
        if not generation.ok:
            trace.record(
                trace.Call(
                    schema.__name__,
                    generation,
                    _prompt_text(prompt),
                    passed=False,
                    attempts=attempt,
                    error=generation.error,
                )
            )
            return Answer(None, generation, attempt, generation.error, rejected)
        output, error = parse(generation.text, schema)
        if output is None:
            answer = Answer(None, generation, attempt, error, rejected)
            # A later attempt can succeed. The failed parse still has to be in the
            # log, or a retry hides the reply that did not match the schema.
            trace.record(
                trace.Call(
                    schema.__name__,
                    generation,
                    _prompt_text(prompt),
                    passed=False,
                    attempts=attempt,
                    error=error,
                )
            )
            messages = [
                *messages,
                {"role": "assistant", "content": generation.text},
                {
                    "role": "user",
                    "content": f"That was not valid: {error}. Reply with the JSON object only.",
                },
            ]
            continue
        report = check(" ".join(pick(output)))
        if report.ok:
            trace.record(
                trace.Call(
                    schema.__name__,
                    generation,
                    _prompt_text(prompt),
                    passed=True,
                    attempts=attempt,
                )
            )
            return Answer(
                output, generation, attempt, None, rejected, report.coverage, report.new_words
            )
        rejected.extend(report.unknown)
        answer = Answer(None, generation, attempt, "German outside the syllabus", rejected)
        named = ", ".join(report.unknown[:6])
        trace.record(
            trace.Call(
                schema.__name__,
                generation,
                _prompt_text(prompt),
                passed=False,
                attempts=attempt,
                error=f"German outside the syllabus: {named}" if named else answer.error,
            )
        )
        messages = [
            *messages,
            {"role": "assistant", "content": generation.text},
            {
                "role": "user",
                "content": f"Too advanced: {named}. Rewrite with simple A1-A2 words only.",
            },
        ]
    return answer


def parse[T: BaseModel](text: str, schema: type[T]) -> tuple[T | None, str | None]:
    """Read a reply as the schema. Providers without enforced schemas sometimes wrap
    the JSON in prose or a code fence, so the outermost object is taken."""
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        return None, "no JSON object in the reply"
    try:
        return schema.model_validate(json.loads(text[start : end + 1])), None
    except json.JSONDecodeError as exc:
        return None, f"invalid JSON: {exc.msg}"
    except ValidationError as exc:
        return None, f"schema mismatch: {exc.error_count()} errors, first: {exc.errors()[0]['msg']}"


def is_structural_key(key: str, structural: frozenset[str] = STRUCTURAL_KEYS) -> bool:
    """English is not German. `en` and `translation` are the episode names; `options_en`
    and the other `*_en` siblings are the same thing beside a list or a second field.

    Checking that English against the syllabus rejects a good exercise for containing
    English, which is why a forgotten key once forced every task onto the template.
    """
    return key in structural or key.endswith("_en")


def german_strings(value: Any, structural: frozenset[str] = STRUCTURAL_KEYS) -> list[str]:
    """Every German-bearing string in a reply, for validation: all but structural keys."""
    if isinstance(value, dict):
        return [
            s
            for key, item in value.items()
            if not is_structural_key(key, structural)
            for s in german_strings(item, structural)
        ]
    if isinstance(value, list):
        return [s for item in value for s in german_strings(item, structural)]
    if isinstance(value, str) and len(value.strip()) > LABEL_LENGTH:
        return [value]
    return []


def _prompt_text(prompt: Prompt) -> str:
    user = prompt.user if isinstance(prompt.user, str) else str(prompt.user)
    return f"{prompt.system}\n\n{user}"


def _messages(prompt: Prompt, schema: type[BaseModel]) -> Messages:
    shape = json_schema(schema)
    contract = (
        (
            "\n\nReply with one JSON object matching this schema:\n"
            + json.dumps(shape, ensure_ascii=False)
        )
        if shape
        else ""
    )
    user = prompt.user
    turns = [{"role": "user", "content": user}] if isinstance(user, str) else list(user)
    return [{"role": "system", "content": prompt.system + contract}, *turns]
