from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .diagnostics import SourceSpan
from .types import Type


@dataclass(frozen=True)
class Node:
    span: SourceSpan


# ----------------------------- Expressions -----------------------------------


class Expr(Node):
    pass


@dataclass(frozen=True)
class EIdent(Expr):
    name: str


@dataclass(frozen=True)
class ELitInt(Expr):
    value: int


@dataclass(frozen=True)
class ELitDecimal(Expr):
    text: str


@dataclass(frozen=True)
class ELitDuration(Expr):
    seconds: int
    raw: str


@dataclass(frozen=True)
class ELitString(Expr):
    value: str


@dataclass(frozen=True)
class ELitBool(Expr):
    value: bool


@dataclass(frozen=True)
class EDotted(Expr):
    parts: tuple[str, ...]


@dataclass(frozen=True)
class ECall(Expr):
    fn: Expr
    args: tuple[Expr, ...]


@dataclass(frozen=True)
class EIndex(Expr):
    base: Expr
    index: Expr


@dataclass(frozen=True)
class EUnary(Expr):
    op: str
    expr: Expr


@dataclass(frozen=True)
class EBinary(Expr):
    op: str
    left: Expr
    right: Expr


@dataclass(frozen=True)
class EIf(Expr):
    cond: Expr
    then: Expr
    els: Expr


@dataclass(frozen=True)
class EList(Expr):
    items: tuple[Expr, ...]


# ----------------------------- Statements ------------------------------------


class Stmt(Node):
    pass


@dataclass(frozen=True)
class SLet(Stmt):
    name: str
    ann: Optional[Type]
    value: Expr


@dataclass(frozen=True)
class SAssign(Stmt):
    target: Expr  # ident / index / dotted
    op: str       # =, +=, -=, *=, /=
    value: Expr


@dataclass(frozen=True)
class SExpr(Stmt):
    expr: Expr


@dataclass(frozen=True)
class SIf(Stmt):
    cond: Expr
    then: tuple[Stmt, ...]
    els: Optional[tuple[Stmt, ...]] = None


@dataclass(frozen=True)
class SReturn(Stmt):
    value: Optional[Expr]


# ----------------------------- Decls -----------------------------------------


@dataclass(frozen=True)
class ChainDecl(Node):
    name: str
    fields: dict[str, Expr]


@dataclass(frozen=True)
class AddressDecl(Node):
    name: str
    type_: Type
    value: str  # raw string (e.g. 0x...)


@dataclass(frozen=True)
class Capability(Node):
    name: str
    params: tuple[tuple[str, Type], ...]
    ret: Optional[Type]


@dataclass(frozen=True)
class InterfaceDecl(Node):
    name: str
    capabilities: tuple[Capability, ...]


@dataclass(frozen=True)
class AdapterMap(Node):
    name: str
    params: tuple[tuple[str, Type], ...]
    body: tuple[Stmt, ...]


@dataclass(frozen=True)
class AdapterDecl(Node):
    name: str
    implements: Optional[str]  # interface name
    bind_protocol: Optional[str]
    maps: tuple[AdapterMap, ...]


@dataclass(frozen=True)
class FlowLine(Node):
    name: str
    asset: str
    kind: str  # transfer/minted/burned
    frm: Optional[Expr] = None
    to: Optional[Expr] = None


@dataclass(frozen=True)
class OperationDecl(Node):
    name: str
    is_atomic: bool
    params: tuple[tuple[str, Type], ...]
    require: Optional[Expr]
    transition: tuple[Stmt, ...]
    flows: tuple[FlowLine, ...]
    ensure: Optional[Expr]


@dataclass(frozen=True)
class UseDecl(Node):
    kind: str  # protocol|adapter
    name: str
    alias: Optional[str]


@dataclass(frozen=True)
class CompositionDecl(Node):
    name: str
    mode: Optional[str]
    uses: tuple[UseDecl, ...]
    operations: tuple[OperationDecl, ...]

@dataclass(frozen=True)
class ContractFnSig(Node):
    name: str
    params: tuple[tuple[str, Type], ...]
    ret: Type


@dataclass(frozen=True)
class ContractEventSig(Node):
    name: str
    params: tuple[tuple[str, Type], ...]


@dataclass(frozen=True)
class OnchainContractDecl(Node):
    name: str
    chain: str
    address_ref: str
    abi: Optional[str]
    view_fns: tuple[ContractFnSig, ...]
    events: tuple[ContractEventSig, ...]


@dataclass(frozen=True)
class SourceDecl(Node):
    name: str
    type_: Type
    from_call: ECall | None  # dotted call expression
    at: Optional[Expr]
    trust: Optional[str]
    freshness: Optional[Expr]
    decode_as: Optional[Type]


@dataclass(frozen=True)
class StateField(Node):
    name: str
    type_: Type
    init: Optional[Expr]


@dataclass(frozen=True)
class StateDecl(Node):
    fields: tuple[StateField, ...]


@dataclass(frozen=True)
class StructField(Node):
    name: str
    type_: Type
    init: Optional[Expr]


@dataclass(frozen=True)
class StructDecl(Node):
    name: str
    fields: tuple[StructField, ...]


@dataclass(frozen=True)
class ProtocolDecl(Node):
    name: str
    implements: Optional[str]
    state: Optional[StateDecl]
    structs: tuple[StructDecl, ...]
    uses: tuple[UseDecl, ...]
    sources: tuple[SourceDecl, ...]
    operations: tuple[OperationDecl, ...]


@dataclass(frozen=True)
class PropertyDecl(Node):
    name: str
    expr: Expr


@dataclass(frozen=True)
class VerifyDecl(Node):
    target: str
    properties: tuple[PropertyDecl, ...]


@dataclass(frozen=True)
class Program(Node):
    decls: tuple[Node, ...] = field(default_factory=tuple)

