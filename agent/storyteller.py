"""The story agent: DeepSeek with tools, retrieving before it writes (agentic RAG).

Plain RAG retrieves once, by the question, and hopes the right context came back.
Writing day 23 of a story needs more than that: what happened on day 7 with her
brother, which words this learner is due to meet, how a real German speaker
phrases "Termin beim Standesamt". The agent decides what it needs to look up,
looks it up, checks its German against the learner's vocabulary, and submits
only when the checks pass. The loop is:

    instruction + the day's brief
      -> research: the model calls tools (recall the story, find words, find real
         German, check German) as often as it needs, for RESEARCH_ROUNDS rounds
      -> writing: only `submit` is offered, and the model is told to write now
      -> model: calls `submit` with the day as JSON
      -> `submit` validates the schema and the German; a failure goes back to the
         model as the tool's answer, and it revises
      -> accepted, or out of rounds

This module knows nothing of the backend. The tools arrive as plain functions,
which is how `agent/` stays free of `backend/` imports (the boundary test).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

from pydantic import BaseModel, ValidationError

from agent import trace
from agent.models import Generation, ToolTurn

MAX_ROUNDS = 12
# Research stops after this many rounds; the rest are for submitting and revising.
# Without the cut-off DeepSeek kept checking and rewording its German until the
# rounds ran out: 9 of the first 11 days failed that way, never once submitting.
RESEARCH_ROUNDS = 7
WRITE_NOW = (
    "Research is over. Write the result now and call `submit`. If a check fails you "
    "will be told why, and can fix it and submit again."
)
# A tool's answer goes back into the conversation; past this it is cut so one
# broad search cannot crowd out the rest of the context.
MAX_TOOL_CHARS = 6000


class ToolClient(Protocol):
    name: str

    def chat_with_tools(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        *,
        temperature: float = 0.7,
        max_tokens: int = 4000,
    ) -> ToolTurn: ...


@dataclass(frozen=True)
class Tool:
    """A function the model may call: its name, what it is for, its parameters."""

    name: str
    description: str
    parameters: dict[str, Any]
    run: Callable[[dict[str, Any]], Any]

    def spec(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


@dataclass
class AgentRun[T: BaseModel]:
    """What the agent produced, and the whole trail of how."""

    output: T | None
    rounds: int = 0
    calls: list[dict[str, Any]] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0
    error: str | None = None

    def add(self, generation: Generation) -> None:
        self.input_tokens += generation.input_tokens
        self.output_tokens += generation.output_tokens
        self.latency_ms += generation.latency_ms


# The submit tool's validator: None to accept, or what the model must fix.
Validator = Callable[[Any], str | None]


@dataclass(frozen=True)
class Assignment[T: BaseModel]:
    """What the agent is asked to produce: its instruction, the brief, the shape."""

    system: str
    brief: str
    schema: type[T]
    validate: Validator | None = None
    temperature: float = 0.8


def run[T: BaseModel](
    client: ToolClient,
    job: Assignment[T],
    tools: list[Tool],
    max_rounds: int = MAX_ROUNDS,
    research_rounds: int = RESEARCH_ROUNDS,
) -> AgentRun[T]:
    """Let the model research, then write and revise until `submit` accepts its answer."""
    submit = Tool(
        "submit",
        "Submit the finished result. It is checked; if a check fails you are told why "
        "and must fix it and submit again.",
        job.schema.model_json_schema(),
        lambda args: args,
    )
    by_name = {t.name: t for t in [*tools, submit]}
    specs = [t.spec() for t in by_name.values()]
    only_submit = {"submit": submit}
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": job.system},
        {"role": "user", "content": job.brief},
    ]
    result: AgentRun[T] = AgentRun(None)

    for round_ in range(1, max_rounds + 1):
        result.rounds = round_
        writing = round_ > research_rounds
        if round_ == research_rounds + 1:
            messages.append({"role": "user", "content": WRITE_NOW})
        offered = only_submit if writing else by_name
        turn = client.chat_with_tools(
            messages,
            [t.spec() for t in offered.values()] if writing else specs,
            temperature=job.temperature,
            max_tokens=6000,
        )
        result.add(turn.generation)

        def _trace(
            passed: bool | None,
            generation: Generation = turn.generation,
            attempt: int = round_,
        ) -> None:
            # `passed` is whether this round's submission was accepted. A research
            # round has no submission, so it stays None; recording it as a pass
            # would train on unchecked drafts.
            trace.record(
                trace.Call(
                    job.schema.__name__,
                    generation,
                    job.brief,
                    passed=passed,
                    attempts=attempt,
                    error=generation.error,
                )
            )

        if turn.generation.error and not turn.calls:
            _trace(False)
            result.error = turn.generation.error
            return result
        messages.append(turn.message)
        if not turn.calls:
            _trace(None)
            messages.append(
                {"role": "user", "content": "Use the tools if you need to, then call `submit`."}
            )
            continue
        submitted = False
        for call in turn.calls:
            if call.name == "submit":
                submitted = True
                answer, accepted = _submit(call.arguments, job)
                left = max_rounds - round_
                if accepted is None:
                    answer += f"\n({left} rounds left.)"
                result.calls.append(
                    {
                        "round": round_,
                        "tool": "submit",
                        "accepted": accepted is not None,
                        "answer": answer[:500],
                    }
                )
            else:
                answer, accepted = _call(call.name, call.arguments, offered), None
                result.calls.append({"round": round_, "tool": call.name})
            messages.append({"role": "tool", "tool_call_id": call.id, "content": answer})
            if accepted is not None:
                result.output = accepted
                _trace(True)
                return result
        _trace(False if submitted else None)
    result.error = f"no accepted submission in {max_rounds} rounds"
    return result


def _arguments(arguments: str) -> tuple[dict[str, Any] | None, str]:
    try:
        return json.loads(arguments or "{}"), ""
    except json.JSONDecodeError as exc:
        return None, f"Your arguments were not valid JSON: {exc}. Try again."


def _call(name: str, arguments: str, tools: dict[str, Tool]) -> str:
    """Run a research tool; whatever happens, the model gets text back."""
    args, problem = _arguments(arguments)
    if args is None:
        return problem
    if name not in tools:
        return f"There is no tool called {name!r}. Tools: {', '.join(sorted(tools))}."
    try:
        out = tools[name].run(args)
    except (KeyError, TypeError, ValueError) as exc:
        return f"The tool failed: {exc}"
    text = out if isinstance(out, str) else json.dumps(out, ensure_ascii=False)
    return text[:MAX_TOOL_CHARS]


def _submit[T: BaseModel](arguments: str, job: Assignment[T]) -> tuple[str, T | None]:
    """Check a submission: the text for the model, and the output if accepted."""
    args, problem = _arguments(arguments)
    if args is None:
        return problem, None
    try:
        output = job.schema.model_validate(args)
    except ValidationError as exc:
        return f"Not accepted, the shape is wrong:\n{exc}", None
    refused = job.validate(output) if job.validate else None
    if refused:
        return f"Not accepted: {refused}", None
    return "Accepted.", output
