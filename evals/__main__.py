"""Run the evals: `uv run -m evals run --model deepseek --k 5`.

Subcommands:
  run       run the cases on a model, write evals/runs/<stamp>.json and .md
  baseline  commit a run as the baseline for its model
  gate      check a run against its model's baseline; exit 1 on a regression
  check     validate the case files without calling a model
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from agent import instructions, models
from evals import cases as case_files
from evals import gate, report, runner

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs"
BASELINES = HERE / "baselines"


def _slug(model: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", model.lower()).strip("-")


def run(args: argparse.Namespace) -> int:
    models.load_dotenv()
    client = models.client_for(args.model, args.model_name)
    path = case_files.CASES / args.cases
    cases = case_files.load(path)
    if args.only:
        cases = [c for c in cases if c.id.startswith(args.only)]
    print(f"{len(cases)} cases x k={args.k} on {client.name}", file=sys.stderr)
    attempts = runner.run(
        cases,
        client,
        args.k,
        lambda done, total: print(f"\r  {done}/{total}", end="", file=sys.stderr),
    )
    print(file=sys.stderr)
    record = report.record(path, cases, attempts, client.name, args.k)
    RUNS.mkdir(exist_ok=True)
    stem = f"{record['meta']['at'].replace(':', '')}-{_slug(client.name)}"
    (RUNS / f"{stem}.json").write_text(json.dumps(record, indent=2, ensure_ascii=False))
    (RUNS / f"{stem}.md").write_text(report.markdown(record))
    print(report.markdown(record))
    print(f"written: evals/runs/{stem}.json", file=sys.stderr)
    return 0


def baseline(args: argparse.Namespace) -> int:
    record = json.loads(Path(args.run).read_text())
    if record["meta"]["commit"]["dirty"]:
        # A baseline must be traceable to the code that earned it.
        print("refused: that run measured uncommitted changes; commit, rerun, then baseline")
        return 1
    recorded = record["meta"]["instruction"]
    current = instructions.load(recorded["name"])
    if recorded["sha"] != current.sha:
        # The run's hash is the wording that was scored. Baselining it after the
        # file changed would make the gate compare a new prompt to an old score.
        print(
            f"refused: that run measured instruction {recorded['name']} {recorded['sha']}; "
            f"the file is {current.sha}. Rerun, then baseline."
        )
        return 1
    BASELINES.mkdir(exist_ok=True)
    target = BASELINES / f"{_slug(record['meta']['model'])}.json"
    target.write_text(json.dumps(record, indent=2, ensure_ascii=False))
    print(f"baseline written: {target}")
    return 0


def gate_command(args: argparse.Namespace) -> int:
    record = json.loads(Path(args.run).read_text())
    target = BASELINES / f"{_slug(record['meta']['model'])}.json"
    if not target.exists():
        # The filename is the model string of the run. The committed Gemma file is
        # still named for the Ollama client (`ollama-gemma4-12b-mlx`); a run through
        # mlx_lm.server does not open it, and must not be scored against it silently.
        present = sorted(path.name for path in BASELINES.glob("*.json"))
        extra = f" Committed baselines: {', '.join(present)}." if present else ""
        print(f"no baseline for {record['meta']['model']} at {target.name}.{extra}")
        return 1
    result = gate.check(record, json.loads(target.read_text()))
    print("\n".join(result.lines))
    return 0 if result.passed else 1


def check(args: argparse.Namespace) -> int:
    for path in sorted(case_files.CASES.glob("*.jsonl")):
        loaded = case_files.load(path)
        verified = sum(c.verified for c in loaded)
        print(f"{path.name}: {len(loaded)} cases, {verified} verified")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="evals", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("run")
    p.add_argument("--model", required=True, choices=["deepseek", "gemma"])
    p.add_argument("--model-name", help="override the provider's default model")
    p.add_argument("--k", type=int, default=5)
    p.add_argument("--cases", default="grammar_core.jsonl")
    p.add_argument("--only", help="run only case ids with this prefix")
    p.set_defaults(func=run)
    for name, func in (("baseline", baseline), ("gate", gate_command)):
        q = sub.add_parser(name)
        q.add_argument("run", help="path to a run's .json")
        q.set_defaults(func=func)
    sub.add_parser("check").set_defaults(func=check)
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
