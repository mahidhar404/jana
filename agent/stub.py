"""A stand-in model for tests. Tests never call a real model."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from agent.models import Generation, Messages, ToolCall, ToolTurn


@dataclass
class StubModel:
    """Answers with the queued replies in order, and records what it was asked.

    A reply is a dict (sent as JSON), a string (sent as is) or a Generation
    (a failure, say). An empty queue answers as a failed call.
    """

    replies: list[Any] = field(default_factory=list)
    name: str = "stub:model"
    calls: list[Messages] = field(default_factory=list)
    # For the story agent: each entry is one step, a list of (tool name, arguments)
    # calls, or a string for a plain text reply.
    tool_replies: list[Any] = field(default_factory=list)
    tool_calls: list[list[dict[str, Any]]] = field(default_factory=list)
    tools_offered: list[list[str]] = field(default_factory=list)

    def chat_with_tools(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        *,
        temperature: float = 0.7,
        max_tokens: int = 4000,
    ) -> ToolTurn:
        del temperature, max_tokens
        self.tool_calls.append(messages)
        self.tools_offered.append([t["function"]["name"] for t in tools])
        if not self.tool_replies:
            return ToolTurn({}, [], Generation("", "model", "stub", 0, error="no reply queued"))
        step = self.tool_replies.pop(0)
        if isinstance(step, str):
            return ToolTurn(
                {"role": "assistant", "content": step},
                [],
                Generation(step, "model", "stub", 1, 10, 10),
            )
        calls = [
            ToolCall(f"call-{len(self.tool_calls)}-{i}", name, json.dumps(args, ensure_ascii=False))
            for i, (name, args) in enumerate(step)
        ]
        message = {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "id": c.id,
                    "type": "function",
                    "function": {"name": c.name, "arguments": c.arguments},
                }
                for c in calls
            ],
        }
        return ToolTurn(message, calls, Generation("", "model", "stub", 1, 10, 10))

    def complete(
        self,
        messages: Messages,
        *,
        json_schema: dict[str, Any] | None = None,
        temperature: float = 0.4,
        max_tokens: int = 600,
    ) -> Generation:
        self.calls.append(messages)
        if not self.replies:
            return Generation("", "model", "stub", 0, error="no reply queued")
        reply = self.replies.pop(0)
        if isinstance(reply, Generation):
            return reply
        text = reply if isinstance(reply, str) else json.dumps(reply, ensure_ascii=False)
        return Generation(text, "model", "stub", 1, 10, 10)
