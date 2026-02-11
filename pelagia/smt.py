from __future__ import annotations

from dataclasses import dataclass

from . import ast


@dataclass(frozen=True)
class SmtDoc:
    decls: list[str]
    asserts: list[str]

    def render(self) -> str:
        lines: list[str] = []
        lines.append("(set-logic ALL)")
        lines.extend(self.decls)
        lines.extend(self.asserts)
        lines.append("(check-sat)")
        return "\n".join(lines) + "\n"


def export_verify_to_smt(program: ast.Program) -> SmtDoc:
    # MVP: assume all symbols are Int unless used in boolean context.
    symbols: dict[str, str] = {}
    asserts: list[str] = []

    for d in program.decls:
        if isinstance(d, ast.VerifyDecl):
            for prop in d.properties:
                expr = _expr_to_smt(prop.expr, symbols)
                asserts.append(f"(assert {expr})")

    decls = [f"(declare-fun {name} () {sort})" for name, sort in sorted(symbols.items())]
    return SmtDoc(decls=decls, asserts=asserts)


def _sym(name: str) -> str:
    # sanitize identifier for SMT
    out = []
    for ch in name:
        if ch.isalnum() or ch in "_-":
            out.append(ch)
        else:
            out.append("_")
    s = "".join(out)
    if s == "":
        s = "sym"
    return s


def _note(symbols: dict[str, str], name: str, sort: str) -> str:
    s = _sym(name)
    prev = symbols.get(s)
    if prev is None:
        symbols[s] = sort
    else:
        # if previously Int, upgrade to Real if needed
        if prev == "Int" and sort == "Real":
            symbols[s] = "Real"
    return s


def _expr_to_smt(e: ast.Expr, symbols: dict[str, str]) -> str:
    if isinstance(e, ast.ELitBool):
        return "true" if e.value else "false"
    if isinstance(e, ast.ELitInt):
        return str(e.value)
    if isinstance(e, ast.ELitDuration):
        # represent duration as Int seconds (MVP)
        return str(e.seconds)
    if isinstance(e, ast.ELitDecimal):
        # represent decimals as Real
        return e.text.replace("_", "")
    if isinstance(e, ast.EIdent):
        # unknown sort default Int
        return _note(symbols, e.name, "Int")
    if isinstance(e, ast.EDotted):
        return _note(symbols, "_".join(e.parts), "Int")
    if isinstance(e, ast.EUnary):
        if e.op == "not":
            return f"(not {_expr_to_smt(e.expr, symbols)})"
        if e.op == "-":
            return f"(- {_expr_to_smt(e.expr, symbols)})"
        return _expr_to_smt(e.expr, symbols)
    if isinstance(e, ast.EBinary):
        op = e.op
        a = _expr_to_smt(e.left, symbols)
        b = _expr_to_smt(e.right, symbols)
        if op == "and":
            return f"(and {a} {b})"
        if op == "or":
            return f"(or {a} {b})"
        if op == "==":
            return f"(= {a} {b})"
        if op == "!=":
            return f"(not (= {a} {b}))"
        if op in ("<", "<=", ">", ">="):
            return f"({op} {a} {b})"
        if op in ("+", "-", "*", "/"):
            return f"({op} {a} {b})"
        # fallback: uninterpreted
        return _note(symbols, f"unknown_{op}", "Int")
    if isinstance(e, ast.EIf):
        c = _expr_to_smt(e.cond, symbols)
        t = _expr_to_smt(e.then, symbols)
        f = _expr_to_smt(e.els, symbols)
        return f"(ite {c} {t} {f})"
    if isinstance(e, ast.ECall):
        fn = _expr_to_smt(e.fn, symbols)
        args = " ".join(_expr_to_smt(a, symbols) for a in e.args)
        # treat as uninterpreted function application
        return f"({fn} {args})"
    if isinstance(e, ast.EIndex):
        base = _expr_to_smt(e.base, symbols)
        idx = _expr_to_smt(e.index, symbols)
        name = _note(symbols, f"idx_{base}", "Int")
        return f"({name} {idx})"
    # unknown node
    return _note(symbols, "unknown_expr", "Int")

