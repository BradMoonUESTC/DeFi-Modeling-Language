from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from . import ast


@dataclass
class AssetFlowSummary:
    asset: str
    inflow: list[str] = field(default_factory=list)   # into self
    outflow: list[str] = field(default_factory=list)  # out of self
    minted: list[str] = field(default_factory=list)   # minted to someone (counts as out of system into recipient)
    burned: list[str] = field(default_factory=list)   # burned from someone

    def net_into_self_terms(self) -> list[str]:
        # net = inflow - outflow + (minted? not into self) - (burned? not from self)
        # minted/burned are system-level; we keep them separate.
        return [*self.inflow, *[f"-{t}" for t in self.outflow]]


@dataclass
class OperationFlowSummary:
    op_name: str
    by_asset: dict[str, AssetFlowSummary]


def summarize_operation_flows(op: ast.OperationDecl) -> OperationFlowSummary:
    by_asset: dict[str, AssetFlowSummary] = {}

    def get(asset: str) -> AssetFlowSummary:
        if asset not in by_asset:
            by_asset[asset] = AssetFlowSummary(asset=asset)
        return by_asset[asset]

    for fl in op.flows:
        s = get(fl.asset)
        if fl.kind == "transfer":
            # classify relative to self if possible
            frm = _as_ident(fl.frm)
            to = _as_ident(fl.to)
            if to == "self":
                s.inflow.append(fl.name)
            elif frm == "self":
                s.outflow.append(fl.name)
            else:
                # neither side is self; keep as informational (treat as outflow unknown)
                s.outflow.append(f"{fl.name}@external")
        elif fl.kind == "minted":
            s.minted.append(fl.name)
        elif fl.kind == "burned":
            s.burned.append(fl.name)
        else:
            s.outflow.append(f"{fl.name}@unknown_kind")

    return OperationFlowSummary(op_name=op.name, by_asset=by_asset)


def summarize_program_flows(program: ast.Program) -> list[OperationFlowSummary]:
    out: list[OperationFlowSummary] = []
    for d in program.decls:
        if isinstance(d, ast.CompositionDecl):
            for op in d.operations:
                out.append(summarize_operation_flows(op))
        if isinstance(d, ast.ProtocolDecl):
            for op in d.operations:
                out.append(summarize_operation_flows(op))
    return out


def format_flow_summaries(summaries: Iterable[OperationFlowSummary]) -> str:
    lines: list[str] = []
    for s in summaries:
        lines.append(f"operation {s.op_name}")
        for asset, af in sorted(s.by_asset.items(), key=lambda x: x[0]):
            net = " + ".join(af.net_into_self_terms()) if af.net_into_self_terms() else "0"
            lines.append(f"  asset {asset}")
            lines.append(f"    inflow: {', '.join(af.inflow) if af.inflow else '-'}")
            lines.append(f"    outflow: {', '.join(af.outflow) if af.outflow else '-'}")
            lines.append(f"    minted: {', '.join(af.minted) if af.minted else '-'}")
            lines.append(f"    burned: {', '.join(af.burned) if af.burned else '-'}")
            lines.append(f"    net_into_self: {net}")
    return "\n".join(lines) + ("\n" if lines else "")


def _as_ident(e: ast.Expr | None) -> str | None:
    if e is None:
        return None
    if isinstance(e, ast.EIdent):
        return e.name
    return None

