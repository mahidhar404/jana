"""Score a trained adapter against the base model and keep it only if it is no worse.

    uv run python -m train.gate v1 --k 3

Both are served by `mlx_lm.server` exactly as the app uses Gemma, and both answer the
same correction eval cases k times each. The adapter is promoted
(`data/models/adapters/current`) when its pass rate and its schema validity are at
least the base's. Each decision is appended to `data/models/adapters/promotions.jsonl`
and both eval runs are written to `evals/runs/`, like any other run.

What this gate can and cannot say. The correction set is ten cases, none yet verified
by Mahi, so it catches an adapter that broke the format or forgot basic grammar; it
cannot rank two similar adapters (see `docs/PLAN_REBUILD.md` on the interval of 9 of 10).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from agent import models
from evals import cases as case_files
from evals import report, runner
from train.base_model import BASE_DIR
from train.run import ADAPTERS, promote, stop_server

PORT = 8081
CASES_FILE = "grammar_core.jsonl"
RUNS = Path(__file__).resolve().parent.parent / "evals" / "runs"


def start_server(adapter: Path | None) -> subprocess.Popen[bytes]:
    stop_server()
    args = [sys.executable, "-m", "mlx_lm", "server", "--model", str(BASE_DIR)]
    args += ["--host", "127.0.0.1", "--port", str(PORT)]
    if adapter is not None:
        args += ["--adapter-path", str(adapter)]
    process = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)  # noqa: S603
    for _ in range(120):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{PORT}/v1/models", timeout=2)  # noqa: S310
        except (urllib.error.URLError, ConnectionError):
            time.sleep(1)
            continue
        return process
    process.kill()
    raise RuntimeError("mlx_lm.server did not start within two minutes")


def score(label: str, adapter: Path | None, k: int) -> dict[str, Any]:
    process = start_server(adapter)
    try:
        path = case_files.CASES / CASES_FILE
        cases = case_files.load(path)
        client = models.client_for("gemma")
        attempts = runner.run(cases, client, k)
        record = report.record(path, cases, attempts, f"gemma:{label}", k)
    finally:
        process.terminate()
        process.wait(timeout=30)
    RUNS.mkdir(exist_ok=True)
    stem = f"{record['meta']['at'].replace(':', '')}-gemma-{label}"
    (RUNS / f"{stem}.json").write_text(json.dumps(record, indent=2, ensure_ascii=False))
    measures = record["verified"] or record["unverified"]
    return {
        "label": label,
        "run": f"evals/runs/{stem}.json",
        "pass_rate": measures["pass_rate"],
        "schema_validity": measures["schema_validity"],
        "mean_latency_ms": measures["mean_latency_ms"],
    }


def decide(base: dict[str, Any], adapter: dict[str, Any]) -> bool:
    return (
        adapter["pass_rate"] >= base["pass_rate"]
        and adapter["schema_validity"] >= base["schema_validity"]
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Gate a Gemma adapter on the evals.")
    parser.add_argument("version")
    parser.add_argument("--k", type=int, default=3)
    args = parser.parse_args()
    base = score("base", None, args.k)
    tuned = score(args.version, ADAPTERS / args.version, args.k)
    promoted = promote(args.version, {"base": base, "adapter": tuned}, decide(base, tuned))
    print(json.dumps({"base": base, "adapter": tuned, "promoted": promoted}, indent=2))


if __name__ == "__main__":
    main()
