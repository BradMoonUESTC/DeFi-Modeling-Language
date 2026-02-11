from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Type:
    def pretty(self) -> str:
        return str(self)


@dataclass(frozen=True)
class Prim(Type):
    name: str

    def __str__(self) -> str:
        return self.name


@dataclass(frozen=True)
class Generic(Type):
    name: str
    args: tuple[Type, ...]

    def __str__(self) -> str:
        inner = ", ".join(a.pretty() for a in self.args)
        return f"{self.name}<{inner}>"


@dataclass(frozen=True)
class TupleT(Type):
    items: tuple[Type, ...]

    def __str__(self) -> str:
        return "(" + ", ".join(i.pretty() for i in self.items) + ")"


@dataclass(frozen=True)
class Fn(Type):
    params: tuple[Type, ...]
    ret: Type

    def __str__(self) -> str:
        ps = ", ".join(p.pretty() for p in self.params)
        return f"fn({ps})->{self.ret.pretty()}"


@dataclass(frozen=True)
class TypeVar(Type):
    id: int
    hint: Optional[str] = None

    def __str__(self) -> str:
        return f"T{self.id}" + (f"[{self.hint}]" if self.hint else "")


# Common primitives
TBool = Prim("Bool")
TInt = Prim("Int")
TDecimal = Prim("Decimal")
TString = Prim("String")
TUnit = Prim("Unit")

TTimestamp = Prim("Timestamp")
TDuration = Prim("Duration")
TRatio = Prim("Ratio")


def Amount(asset: Type) -> Type:
    return Generic("Amount", (asset,))


def Price(a: Type, b: Type) -> Type:
    return Generic("Price", (a, b))


def Rate(tb: Type) -> Type:
    return Generic("Rate", (tb,))


def Address(chain: Type, tag: Type) -> Type:
    return Generic("Address", (chain, tag))


def OnchainData(inner: Type) -> Type:
    return Generic("OnchainData", (inner,))

