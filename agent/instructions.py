"""Instructions are files, versioned by their content hash.

The eval harness records the hash beside every score, so a number always says
which wording produced it.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from string import Template

HERE = Path(__file__).resolve().parent / "instructions"


@dataclass(frozen=True)
class Instruction:
    name: str
    template: str

    @property
    def sha(self) -> str:
        return hashlib.sha256(self.template.encode()).hexdigest()[:12]

    def render(self, **values: str) -> str:
        return Template(self.template).substitute(values).strip()


@cache
def load(name: str) -> Instruction:
    return Instruction(name, (HERE / f"{name}.md").read_text())
