"""Jana's context layer: the hand-owned files every other part reads.

`grammar_rules.toml` is the rule taxonomy. Nothing here calls a model, writes
anything, or depends on the rest of the code base.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from functools import cache
from pathlib import Path

HERE = Path(__file__).resolve().parent


@dataclass(frozen=True)
class GrammarRule:
    rule_id: str
    meaning: str
    example: str


@cache
def grammar_rules() -> tuple[GrammarRule, ...]:
    data = tomllib.loads((HERE / "grammar_rules.toml").read_text())
    return tuple(GrammarRule(rule_id, r["meaning"], r["example"])
                 for rule_id, r in data["rules"].items())


def rule_ids() -> frozenset[str]:
    return frozenset(r.rule_id for r in grammar_rules())
