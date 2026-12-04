"""A run's record: the numbers, the metadata that makes them a result, and every failure.

A number without its model, instruction hash, commit, k and case-file hash is not a
result (docs/BRIEF.md section 6), so the record carries all of them.
"""

from __future__ import annotations

import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent import instructions
from evals.cases import EvalCase, file_sha
from evals.scoring import Attempt, by_rule, judge, measures

ROOT = Path(__file__).resolve().parent.parent


def git_commit() -> dict[str, Any]:
    """The commit a run measured, so a score can be traced to the code that earned it."""
    binary = shutil.which("git")
    if binary is None:
        raise RuntimeError("git is not installed; a run must record the commit it measured")

    def git(*args: str) -> str:
        return subprocess.run(  # noqa: S603 - fixed git arguments, no shell
            [binary, *args], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout.strip()

    return {
        "sha": git("rev-parse", "--short", "HEAD"),
        "dirty": bool(git("status", "--porcelain", "--untracked-files=no")),
    }


def record(
    cases_path: Path, cases: list[EvalCase], attempts: list[Attempt], model: str, k: int
) -> dict[str, Any]:
    verified = [c for c in cases if c.verified]
    unverified = [c for c in cases if not c.verified]

    def subset(group: list[EvalCase]) -> list[Attempt]:
        ids = {c.id for c in group}
        return [a for a in attempts if a.case_id in ids]

    by_id = {c.id: c for c in cases}
    failures = []
    for attempt in attempts:
        verdict = judge(by_id[attempt.case_id], attempt)
        if verdict.passed:
            continue
        # A reply that did not parse failed the schema. The other three checks
        # are not false in their own right; they were never reached.
        failed_checks = (
            ["schema_valid"]
            if not verdict.schema_valid
            else [
                name
                for name in ("detected_right", "corrected_right", "rule_right")
                if not getattr(verdict, name)
            ]
        )
        failures.append(
            {
                "case": attempt.case_id,
                "verified": by_id[attempt.case_id].verified,
                "rule_id": by_id[attempt.case_id].rule_id,
                "input": by_id[attempt.case_id].input,
                "expected": by_id[attempt.case_id].expected_corrected,
                "actual": attempt.output.model_dump() if attempt.output else None,
                "error": attempt.error,
                "failed_checks": failed_checks,
            }
        )
    instruction = instructions.load("correction")
    return {
        "meta": {
            "model": model,
            "task": "correction",
            "instruction": {"name": instruction.name, "sha": instruction.sha},
            "commit": git_commit(),
            "at": datetime.now(UTC).isoformat(timespec="seconds"),
            "k": k,
            "cases_file": cases_path.name,
            "cases_sha": file_sha(cases_path),
        },
        "verified": measures(verified, subset(verified)) if verified else None,
        "unverified": measures(unverified, subset(unverified)) if unverified else None,
        "by_rule": by_rule(cases, attempts),
        "failures": failures,
    }


def _pct(value: float | int | None) -> str:
    return "—" if value is None else f"{value:.0%}"


def markdown(run: dict[str, Any]) -> str:
    meta = run["meta"]
    lines = [
        f"# Eval run: {meta['task']} on {meta['model']}",
        "",
        f"- at {meta['at']}, commit {meta['commit']['sha']}"
        + (" (uncommitted changes)" if meta["commit"]["dirty"] else ""),
        f"- instruction `{meta['instruction']['name']}` sha {meta['instruction']['sha']}",
        f"- cases `{meta['cases_file']}` sha {meta['cases_sha']}, k={meta['k']}",
        "",
    ]
    rows = [
        "pass_rate",
        "pass_all_k",
        "schema_validity",
        "detection_precision",
        "detection_recall",
        "correction_accuracy",
        "rule_accuracy",
        "false_alarm_rate",
    ]
    lines += ["| measure | verified | unverified |", "|---|--:|--:|"]
    for row in rows:
        lines.append(
            f"| {row} | {_pct((run['verified'] or {}).get(row))} "
            f"| {_pct((run['unverified'] or {}).get(row))} |"
        )
    for group in ("verified", "unverified"):
        if run[group]:
            g = run[group]
            lines.append(
                f"\n{group}: {g['cases']} cases, {g['attempts']} attempts, "
                f"mean latency {g['mean_latency_ms'] or 0:.0f} ms"
            )
    lines += [
        "",
        "## By rule",
        "",
        "| rule | cases | pass_rate | pass_all_k |",
        "|---|--:|--:|--:|",
    ]
    for rule, m in run["by_rule"].items():
        lines.append(
            f"| {rule} | {m['cases']} | {_pct(m['pass_rate'])} | {_pct(m['pass_all_k'])} |"
        )
    lines += ["", f"## Failures ({len(run['failures'])})", ""]
    for f in run["failures"]:
        actual = f["actual"]["corrected_sentence"] if f["actual"] else f"error: {f['error']}"
        rules = ", ".join(e["rule_id"] for e in f["actual"]["errors"]) if f["actual"] else ""
        missed = ", ".join(f.get("failed_checks") or [])
        lines.append(
            f"- **{f['case']}** ({f['rule_id']}{'' if f['verified'] else ', unverified'}) "
            f"`{f['input']}` → expected {f['expected']}, got `{actual}`"
            + (f" [{rules}]" if rules else "")
            + (f" — failed {missed}" if missed else "")
        )
    return "\n".join(lines) + "\n"
