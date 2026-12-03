"""Eval cases: the answer key. Mahi writes them; the app never reads them.

The format is docs/BRIEF.md section 5. Loading checks every case against it and
against the rule taxonomy, so a typo in a case fails loudly instead of scoring as
a miss forever.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, model_validator

import context

CASES = Path(__file__).resolve().parent / "cases"


class EvalCase(BaseModel):
    model_config = {"extra": "forbid"}

    id: str
    task: Literal["correction"]
    rule_id: str
    cefr: Literal["A1", "A2", "B1"]
    input: str
    has_error: bool
    expected_corrected: list[str]
    expected_span: str | None = None
    key_points: list[str] = []
    source: str
    verified: bool
    notes: str = ""

    @model_validator(mode="after")
    def _consistent(self) -> EvalCase:
        if self.rule_id not in context.rule_ids():
            raise ValueError(f"{self.id}: rule_id {self.rule_id} is not in the taxonomy")
        if self.has_error == (self.rule_id == "NONE"):
            raise ValueError(f"{self.id}: has_error and rule_id NONE disagree")
        if not self.expected_corrected:
            raise ValueError(f"{self.id}: expected_corrected is empty")
        return self


def load(path: Path) -> list[EvalCase]:
    cases = [
        EvalCase.model_validate_json(line) for line in path.read_text().splitlines() if line.strip()
    ]
    ids = [c.id for c in cases]
    duplicates = {i for i in ids if ids.count(i) > 1}
    if duplicates:
        raise ValueError(f"duplicate case ids in {path.name}: {sorted(duplicates)}")
    return cases


def file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def dump(cases: list[EvalCase]) -> str:
    return "\n".join(json.dumps(c.model_dump(), ensure_ascii=False) for c in cases) + "\n"
