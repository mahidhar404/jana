"""Model bake-off (arch doc §9.1), run against this learner's own syllabus.

Reputation and public benchmarks are the wrong instrument here. A model that
tops a multilingual leaderboard may still reach for C1 vocabulary when asked for
A2, and that failure is invisible to every benchmark and fatal to this project.

So the measure is the one that matters for Jana: given a scene and a target
word list, how often does the model produce German that stays inside the Goethe
syllabus, first try? That number comes from backend/lexicon.py, which already runs
on every generation in production — so this script is not a separate eval, it is
the production check pointed at a fixed prompt set.

Usage:
    uv run -m evals.bakeoff --provider gemma
    uv run -m evals.bakeoff --provider deepseek
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from pathlib import Path

from pydantic import BaseModel

from agent import models
from agent.structured import Prompt, ask
from backend import lexicon
from backend.db import connect, init_db

# Appended run log. It lives with the other eval runs, which are gitignored,
# so a bake-off does not grow a file inside the package. The first two
# measurements are evals/baselines/bakeoff-v1.jsonl.
RESULTS = Path(__file__).resolve().parent / "runs" / "bakeoff.jsonl"

# Fixed prompts. Frozen so a score today is comparable with a score in December.
PROMPTS = [
    "Write one short German sentence about arriving at an airport.",
    "Write one short German sentence about renting a flat.",
    "Write one short German sentence about a doctor's appointment.",
    "Write one short German sentence about buying groceries.",
    "Write one short German sentence about taking the train to work.",
    "Write one short German sentence about the weather in winter.",
    "Write one short German sentence about calling your family.",
    "Write one short German sentence about a problem with the heating.",
    "Write one short German sentence about learning a language.",
    "Write one short German sentence about a job interview.",
]

SYSTEM = (
    "You write German for a beginner preparing for the Goethe B1 exam. "
    "Use only simple A1-A2 vocabulary, at most 12 words."
)


class Sentence(BaseModel):
    de: str


def score(client: models.ModelClient, allowed: frozenset[str], repeats: int) -> dict:
    passed = total = 0
    latencies: list[int] = []
    failures: list[dict] = []
    for _ in range(repeats):
        for prompt in PROMPTS:
            answer = ask(client, Prompt(SYSTEM, prompt, temperature=0.7, max_tokens=200), Sentence)
            total += 1
            if answer.output is None:
                failures.append({"prompt": prompt, "error": answer.error})
                continue
            latencies.append(answer.generation.latency_ms)
            report = lexicon.check(answer.output.de, allowed)
            if report.ok:
                passed += 1
            else:
                failures.append(
                    {
                        "prompt": prompt,
                        "de": answer.output.de,
                        "outside_syllabus": report.unknown[:6],
                    }
                )
    return {
        "model": client.name,
        "n": total,
        "in_syllabus": passed,
        "pass_rate": round(passed / total, 3) if total else 0.0,
        "p50_ms": int(statistics.median(latencies)) if latencies else 0,
        "failures": failures[:8],
    }


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--provider", required=True, choices=["deepseek", "gemma"])
    ap.add_argument("--models", default="", help="comma-separated; default the provider's")
    ap.add_argument("--repeats", type=int, default=1)
    args = ap.parse_args()

    models.load_dotenv()
    conn = connect()
    init_db(conn)
    allowed = lexicon.build(conn)
    print(
        f"syllabus: {len(allowed)} permitted forms, "
        f"{len(PROMPTS) * args.repeats} generations per model\n"
    )
    names = [m.strip() for m in args.models.split(",") if m.strip()] or [None]
    RESULTS.parent.mkdir(exist_ok=True)
    with RESULTS.open("a") as handle:
        for name in names:
            started = time.perf_counter()
            result = score(models.client_for(args.provider, name), allowed, args.repeats)
            result["wall_s"] = round(time.perf_counter() - started, 1)
            handle.write(json.dumps({**result, "at": time.time()}) + "\n")
            print(
                f"  {result['model']:34s} {result['in_syllabus']:3d}/{result['n']:<3d} "
                f"in syllabus ({result['pass_rate']:.0%}), p50 {result['p50_ms']} ms"
            )
            for failure in result["failures"][:3]:
                print(f"    {failure}")


if __name__ == "__main__":
    main()
