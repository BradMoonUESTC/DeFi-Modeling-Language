from __future__ import annotations

import argparse
import sys
import json
from pathlib import Path

from .driver import check_file
from .parser import parse_text
from .flow import format_flow_summaries, summarize_program_flows
from .graph import flow_graph_dot
from .smt import export_verify_to_smt


def cmd_check(path: Path, as_json: bool) -> int:
    res = check_file(path)
    if as_json:
        payload = {
            "file": str(path),
            "exit_code": res.exit_code(),
            "parse": res.parse_diags.to_list(),
            "check": res.check_diags.to_list(),
        }
        sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
        return res.exit_code()
    if res.parse_diags.items:
        print(res.parse_diags.format_all())
    if res.check_diags.items:
        print(res.check_diags.format_all())
    return res.exit_code()

def cmd_smt(path: Path, out: Path | None) -> int:
    text = path.read_text(encoding="utf-8")
    pr = parse_text(text, str(path))
    if pr.diags.items:
        print(pr.diags.format_all())
    if pr.program is None or pr.diags.has_errors():
        return 1
    doc = export_verify_to_smt(pr.program)
    rendered = doc.render()
    if out is None:
        sys.stdout.write(rendered)
    else:
        out.write_text(rendered, encoding="utf-8")
    return 0


def cmd_flow(path: Path) -> int:
    text = path.read_text(encoding="utf-8")
    pr = parse_text(text, str(path))
    if pr.diags.items:
        print(pr.diags.format_all())
    if pr.program is None or pr.diags.has_errors():
        return 1
    summaries = summarize_program_flows(pr.program)
    sys.stdout.write(format_flow_summaries(summaries))
    return 0


def cmd_graph(path: Path) -> int:
    text = path.read_text(encoding="utf-8")
    pr = parse_text(text, str(path))
    if pr.diags.items:
        print(pr.diags.format_all())
    if pr.program is None or pr.diags.has_errors():
        return 1
    dot = flow_graph_dot(pr.program).render()
    sys.stdout.write(dot)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="pelagia")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_check = sub.add_parser("check", help="parse + typecheck a .pel file")
    p_check.add_argument("file", type=str)
    p_check.add_argument("--json", action="store_true", help="emit diagnostics as JSON")
    p_smt = sub.add_parser("smt", help="export verify properties to SMT-LIB2")
    p_smt.add_argument("file", type=str)
    p_smt.add_argument("--out", type=str, default=None)
    p_flow = sub.add_parser("flow", help="summarize operation flow constraints")
    p_flow.add_argument("file", type=str)
    p_graph = sub.add_parser("graph", help="export minimal DOT flow graph")
    p_graph.add_argument("file", type=str)

    ns = ap.parse_args(argv)
    if ns.cmd == "check":
        return cmd_check(Path(ns.file), bool(ns.json))
    if ns.cmd == "smt":
        out = Path(ns.out) if ns.out else None
        return cmd_smt(Path(ns.file), out)
    if ns.cmd == "flow":
        return cmd_flow(Path(ns.file))
    if ns.cmd == "graph":
        return cmd_graph(Path(ns.file))
    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

