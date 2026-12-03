"""Run every case k times through the same correction task the app uses."""

from __future__ import annotations

from collections.abc import Callable

from agent import tasks
from agent.models import ModelClient
from evals.cases import EvalCase
from evals.scoring import Attempt

Progress = Callable[[int, int], None]


def run(
    cases: list[EvalCase], client: ModelClient, k: int, progress: Progress | None = None
) -> list[Attempt]:
    """Sequential on purpose: k=5 on a local model in parallel cooks a laptop, and
    latency measured under contention is not the latency a learner sees."""
    attempts: list[Attempt] = []
    total = len(cases) * k
    for case in cases:
        for _ in range(k):
            answer = tasks.correct(client, case.input)
            generation = answer.generation
            attempts.append(
                Attempt(
                    case.id,
                    answer.output,
                    answer.error,
                    generation.latency_ms,
                    generation.input_tokens,
                    generation.output_tokens,
                )
            )
            if progress:
                progress(len(attempts), total)
    return attempts
