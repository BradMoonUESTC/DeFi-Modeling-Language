from __future__ import annotations

from dataclasses import dataclass

from . import ast
from .flow import summarize_program_flows


@dataclass(frozen=True)
class DotGraph:
    lines: list[str]

    def render(self) -> str:
        return "\n".join(self.lines) + "\n"


def flow_graph_dot(program: ast.Program) -> DotGraph:
    # Minimal DOT:
    # - operation node
    # - asset nodes
    # - edges op -> asset labeled net_into_self (symbolic)
    summaries = summarize_program_flows(program)
    lines: list[str] = []
    lines.append("digraph pelagia_flow {")
    lines.append('  rankdir="LR";')
    lines.append('  node [shape=box, fontname="Menlo"];')

    for s in summaries:
        op_node = f'op_{_esc(s.op_name)}'
        lines.append(f'  "{op_node}" [label="op {s.op_name}"];')
        for asset, af in s.by_asset.items():
            asset_node = f'asset_{_esc(asset)}'
            lines.append(f'  "{asset_node}" [shape=ellipse, label="{asset}"];')
            net = " + ".join(af.net_into_self_terms()) if af.net_into_self_terms() else "0"
            lines.append(f'  "{op_node}" -> "{asset_node}" [label="net_into_self: {net}"];')

    lines.append("}")
    return DotGraph(lines=lines)


def _esc(s: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "_-" else "_" for ch in s)

