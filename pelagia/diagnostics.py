from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Iterable, Optional


@dataclass(frozen=True)
class SourcePos:
    line: int
    col: int


@dataclass(frozen=True)
class SourceSpan:
    file: str
    start: SourcePos
    end: SourcePos

    def format_primary(self) -> str:
        return f"{self.file}:{self.start.line}:{self.start.col}"


class DiagLevel(str, Enum):
    ERROR = "error"
    WARNING = "warning"
    NOTE = "note"


@dataclass
class Diagnostic:
    code: str
    level: DiagLevel
    message: str
    primary_span: SourceSpan
    secondary_spans: list[tuple[SourceSpan, str]] = field(default_factory=list)
    hint: Optional[str] = None

    def format(self) -> str:
        out = [f"{self.code}: {self.message}", f"  --> {self.primary_span.format_primary()}"]
        for sp, msg in self.secondary_spans:
            out.append(f"  note: {msg} ({sp.format_primary()})")
        if self.hint:
            out.append(f"  hint: {self.hint}")
        return "\n".join(out)

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "level": self.level.value,
            "message": self.message,
            "primary": {
                "file": self.primary_span.file,
                "start": {"line": self.primary_span.start.line, "col": self.primary_span.start.col},
                "end": {"line": self.primary_span.end.line, "col": self.primary_span.end.col},
            },
            "secondary": [
                {
                    "file": sp.file,
                    "start": {"line": sp.start.line, "col": sp.start.col},
                    "end": {"line": sp.end.line, "col": sp.end.col},
                    "message": msg,
                }
                for (sp, msg) in self.secondary_spans
            ],
            "hint": self.hint,
        }


class DiagBag:
    def __init__(self) -> None:
        self._items: list[Diagnostic] = []

    def add(self, d: Diagnostic) -> None:
        self._items.append(d)

    def extend(self, ds: Iterable[Diagnostic]) -> None:
        self._items.extend(ds)

    @property
    def items(self) -> list[Diagnostic]:
        return self._items

    def has_errors(self) -> bool:
        return any(d.level == DiagLevel.ERROR for d in self._items)

    def format_all(self) -> str:
        return "\n\n".join(d.format() for d in self._items)

    def to_list(self) -> list[dict]:
        return [d.to_dict() for d in self._items]

