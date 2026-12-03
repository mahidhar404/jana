"""The regression gate: a change fails when verified scores drop below the baseline.

Only verified cases gate (docs/BRIEF.md section 5). With none verified there is
nothing to gate, and the gate says so rather than passing quietly.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

# The most a measure may fall below the baseline before the gate fails. 5 points is
# about one case in twenty at k=1; tighten it once there are 50 verified cases.
TOLERANCE = 0.05
GATED = (
    "pass_rate",
    "pass_all_k",
    "schema_validity",
    "detection_precision",
    "detection_recall",
    "correction_accuracy",
    "rule_accuracy",
)


@dataclass(frozen=True)
class GateResult:
    passed: bool
    gated: bool
    lines: list[str]


def check(run: dict[str, Any], baseline: dict[str, Any]) -> GateResult:
    if run["meta"]["cases_sha"] != baseline["meta"]["cases_sha"]:
        return GateResult(
            False,
            False,
            ["The case file changed since the baseline; rerun and commit a new baseline."],
        )
    now, then = run["verified"], baseline["verified"]
    if not now or not then:
        return GateResult(
            True, False, ["No verified cases: nothing gated. Verify cases to turn the gate on."]
        )
    lines, passed = [], True
    for name in GATED:
        before, after = then.get(name), now.get(name)
        if before is None or after is None:
            continue
        drop = before - after
        ok = drop <= TOLERANCE
        passed &= ok
        lines.append(f"{'ok  ' if ok else 'FAIL'} {name}: {before:.0%} -> {after:.0%}")
    return GateResult(passed, True, lines)
