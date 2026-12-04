"""Optional recording of every model call.

The backend installs a recorder that writes to Chroma (`model_calls`). The agent
package itself never imports the backend: a missing recorder is a no-op, which
is what tests want until they install one.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from agent.models import Generation

Recorder = Callable[[dict[str, Any]], None]


@dataclass(frozen=True)
class Call:
    """One model call, plus whether the checks accepted its answer."""

    task: str
    generation: Generation
    prompt: str
    passed: bool | None = None
    attempts: int = 1
    error: str | None = None

    def payload(self) -> dict[str, Any]:
        generation = self.generation
        return {
            "task": self.task,
            "model": generation.model,
            "provider": generation.provider,
            "prompt": self.prompt,
            "output": generation.text,
            "passed": self.passed,
            "attempts": self.attempts,
            "error": self.error or generation.error,
            "latency_ms": generation.latency_ms,
            "input_tokens": generation.input_tokens,
            "output_tokens": generation.output_tokens,
        }


class _Sink:
    """Holds the recorder so tests can swap it without a global statement."""

    recorder: Recorder | None = None


def set_recorder(recorder: Recorder | None) -> None:
    _Sink.recorder = recorder


def record(call: Call) -> None:
    if _Sink.recorder is None:
        return
    _Sink.recorder(call.payload())
