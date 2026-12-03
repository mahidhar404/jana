"""A stand-in model for tests. Tests never call a real model."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from agent.models import Generation, Messages


@dataclass
class StubModel:
    """Answers with the queued replies in order, and records what it was asked.

    A reply is a dict (sent as JSON), a string (sent as is) or a Generation
    (a failure, say). An empty queue answers as a failed call.
    """

    replies: list[Any] = field(default_factory=list)
    name: str = "stub:model"
    calls: list[Messages] = field(default_factory=list)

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
