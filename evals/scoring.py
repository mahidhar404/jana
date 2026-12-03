"""The measures of docs/BRIEF.md section 6, worked out in code from a run's attempts.

Drafted by Claude for Mahi to review and own (docs/WORKING_AGREEMENT.md rule 4).

An attempt passes when the answer parsed, the error was detected or not as the case
says, and, for a sentence with an error, the corrected sentence matches one of the
accepted fixes and the rule id is right. Each measure is also reported on its own.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from statistics import fmean

from agent.schemas import CorrectionResult
from evals.cases import EvalCase

FINAL_PUNCTUATION = ".!?"


@dataclass(frozen=True)
class Attempt:
    """One run of one case."""

    case_id: str
    output: CorrectionResult | None
    error: str | None
    latency_ms: int
    input_tokens: int
    output_tokens: int


@dataclass(frozen=True)
class Verdict:
    schema_valid: bool
    detected_right: bool
    corrected_right: bool
    rule_right: bool

    @property
    def passed(self) -> bool:
        return self.schema_valid and self.detected_right and self.corrected_right \
            and self.rule_right


def normalise(sentence: str) -> str:
    """Whitespace and final punctuation only. Capitals stay: in German they are grammar."""
    return re.sub(r"\s+", " ", sentence).strip().rstrip(FINAL_PUNCTUATION).strip()


def judge(case: EvalCase, attempt: Attempt) -> Verdict:
    out = attempt.output
    if out is None:
        return Verdict(False, False, False, False)
    detected = out.has_error == case.has_error
    accepted = {normalise(s) for s in case.expected_corrected}
    corrected = normalise(out.corrected_sentence) in accepted
    if case.has_error:
        rule = any(e.rule_id == case.rule_id for e in out.errors)
    else:
        rule = not out.errors
    return Verdict(True, detected, corrected, rule)


def _rate(values: list[bool]) -> float | None:
    return sum(values) / len(values) if values else None


def measures(cases: list[EvalCase], attempts: list[Attempt]) -> dict[str, float | int | None]:
    by_case = {c.id: c for c in cases}
    verdicts = [(by_case[a.case_id], a, judge(by_case[a.case_id], a)) for a in attempts]
    flagged = [c for c, a, v in verdicts if a.output is not None and a.output.has_error]
    with_error = [(c, a) for c, a, _ in verdicts if c.has_error]
    per_case: dict[str, list[bool]] = defaultdict(list)
    for case, _, verdict in verdicts:
        per_case[case.id].append(verdict.passed)
    ok = [a for _, a, v in verdicts if v.schema_valid]
    return {
        "attempts": len(attempts),
        "cases": len(per_case),
        "pass_rate": _rate([v.passed for *_, v in verdicts]),
        "pass_all_k": _rate([all(runs) for runs in per_case.values()]),
        "schema_validity": _rate([v.schema_valid for *_, v in verdicts]),
        "detection_precision": _rate([c.has_error for c in flagged]),
        "detection_recall": _rate([a.output is not None and a.output.has_error
                                   for _, a in with_error]),
        "correction_accuracy": _rate([v.corrected_right for *_, v in verdicts]),
        "rule_accuracy": _rate([v.rule_right for c, _, v in verdicts if c.has_error]),
        "false_alarm_rate": _rate([a.output is not None and a.output.has_error
                                   for c, a, _ in verdicts if not c.has_error]),
        "mean_latency_ms": fmean([a.latency_ms for a in ok]) if ok else None,
        "mean_input_tokens": fmean([a.input_tokens for a in ok]) if ok else None,
        "mean_output_tokens": fmean([a.output_tokens for a in ok]) if ok else None,
    }


def by_rule(cases: list[EvalCase], attempts: list[Attempt]) -> dict[str, dict]:
    rules = sorted({c.rule_id for c in cases})
    return {rule: measures([c for c in cases if c.rule_id == rule],
                           [a for a in attempts
                            if any(c.id == a.case_id and c.rule_id == rule for c in cases)])
            for rule in rules}
