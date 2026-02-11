from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .diagnostics import DiagBag
from .parser import parse_text
from .typechecker import check_program


@dataclass(frozen=True)
class DriverResult:
    parse_diags: DiagBag
    check_diags: DiagBag

    def exit_code(self) -> int:
        return 1 if self.parse_diags.has_errors() or self.check_diags.has_errors() else 0


def check_text(text: str, file: str = "<memory>") -> DriverResult:
    pr = parse_text(text, file)
    if pr.program is None:
        return DriverResult(parse_diags=pr.diags, check_diags=DiagBag())
    cr = check_program(pr.program)
    return DriverResult(parse_diags=pr.diags, check_diags=cr.diags)


def check_file(path: Path) -> DriverResult:
    return check_text(path.read_text(encoding="utf-8"), str(path))

