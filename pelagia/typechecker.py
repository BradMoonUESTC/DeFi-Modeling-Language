from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from . import ast
from .diagnostics import DiagBag, DiagLevel, Diagnostic
from .types import (
    Address,
    Amount,
    Fn,
    Generic,
    Prim,
    TDuration,
    TRatio,
    TString,
    TBool,
    TDecimal,
    TInt,
    TUnit,
    Type,
)


@dataclass
class CheckResult:
    diags: DiagBag


class Env:
    def __init__(self) -> None:
        self.chains: dict[str, ast.ChainDecl] = {}
        self.addresses: dict[str, ast.AddressDecl] = {}
        self.contracts: dict[str, ast.OnchainContractDecl] = {}
        self.interfaces: dict[str, ast.InterfaceDecl] = {}
        self.adapters: dict[str, ast.AdapterDecl] = {}
        self.compositions: dict[str, ast.CompositionDecl] = {}
        self.protocols: dict[str, ast.ProtocolDecl] = {}
        self.verifies: list[ast.VerifyDecl] = []


class Scope:
    def __init__(self, parent: Optional["Scope"] = None, *, structs: Optional[dict[str, dict[str, Type]]] = None) -> None:
        self.parent = parent
        self.values: dict[str, Type] = {}
        if structs is not None:
            self.structs = structs
        elif parent is not None:
            self.structs = parent.structs
        else:
            self.structs: dict[str, dict[str, Type]] = {}

    def get(self, name: str) -> Optional[Type]:
        if name in self.values:
            return self.values[name]
        if self.parent:
            return self.parent.get(name)
        return None

    def set(self, name: str, ty: Type) -> None:
        self.values[name] = ty


def check_program(prog: ast.Program) -> CheckResult:
    diags = DiagBag()
    env = Env()

    # Pass-1: collect symbols
    for d in prog.decls:
        if isinstance(d, ast.ChainDecl):
            _insert_unique(diags, env.chains, d.name, d, "E1008", "重复定义 chain")
        elif isinstance(d, ast.AddressDecl):
            _insert_unique(diags, env.addresses, d.name, d, "E1008", "重复定义 address")
        elif isinstance(d, ast.OnchainContractDecl):
            _insert_unique(diags, env.contracts, d.name, d, "E1008", "重复定义 onchain contract")
        elif isinstance(d, ast.InterfaceDecl):
            _insert_unique(diags, env.interfaces, d.name, d, "E1008", "重复定义 interface")
        elif isinstance(d, ast.AdapterDecl):
            _insert_unique(diags, env.adapters, d.name, d, "E1008", "重复定义 adapter")
        elif isinstance(d, ast.CompositionDecl):
            _insert_unique(diags, env.compositions, d.name, d, "E1008", "重复定义 composition")
        elif isinstance(d, ast.ProtocolDecl):
            _insert_unique(diags, env.protocols, d.name, d, "E1008", "重复定义 protocol")
        elif isinstance(d, ast.VerifyDecl):
            env.verifies.append(d)
        else:
            diags.add(Diagnostic("E1999", DiagLevel.ERROR, f"unsupported decl: {type(d).__name__}", d.span))

    # Pass-5: chain/address domain checks (MVP)
    for a in env.addresses.values():
        _check_address_decl(diags, env, a)

    for c in env.contracts.values():
        _check_onchain_contract(diags, env, c)

    # Pass-6: adapter implements interface
    for ad in env.adapters.values():
        _check_adapter(diags, env, ad)

    # Pass-6: composition use and operation checks
    for c in env.compositions.values():
        _check_composition(diags, env, c)

    for p in env.protocols.values():
        _check_protocol(diags, env, p)

    for v in env.verifies:
        _check_verify(diags, env, v)

    return CheckResult(diags=diags)


def _insert_unique(diags: DiagBag, mp: dict[str, object], name: str, node: object, code: str, msg: str) -> None:
    if name in mp:
        # best-effort: show both spans if possible
        prev = mp[name]
        sec = []
        if hasattr(prev, "span"):
            sec.append((getattr(prev, "span"), "首次定义在这里"))
        diags.add(Diagnostic(code, DiagLevel.ERROR, f"{msg}: {name}", getattr(node, "span"), secondary_spans=sec))
    else:
        mp[name] = node


def _check_address_decl(diags: DiagBag, env: Env, a: ast.AddressDecl) -> None:
    # Expect Address<chain, tag>
    if not isinstance(a.type_, Generic) or a.type_.name != "Address" or len(a.type_.args) != 2:
        diags.add(
            Diagnostic(
                "E3000",
                DiagLevel.ERROR,
                f"address 声明类型必须是 Address<Chain, Tag>，但得到 {a.type_.pretty()}",
                a.span,
            )
        )
        return
    chain_ty = a.type_.args[0]
    if not isinstance(chain_ty, Prim):
        diags.add(Diagnostic("E3001", DiagLevel.ERROR, "chain 参数必须是标识符类型", a.span))
        return
    chain_name = chain_ty.name
    if chain_name not in env.chains:
        diags.add(
            Diagnostic(
                "E3001",
                DiagLevel.ERROR,
                f"未知 chain: {chain_name}",
                a.span,
                hint="先声明 chain ethereum { ... } 再使用 Address<ethereum,...>",
            )
        )
    if not (a.value.startswith("0x") or a.value.startswith("0X")):
        diags.add(Diagnostic("E3003", DiagLevel.ERROR, "address 字面量必须以 0x 开头", a.span))


def _check_onchain_contract(diags: DiagBag, env: Env, c: ast.OnchainContractDecl) -> None:
    if c.chain not in env.chains:
        diags.add(
            Diagnostic(
                "E3001",
                DiagLevel.ERROR,
                f"onchain contract 引用未知 chain: {c.chain}",
                c.span,
            )
        )
    if c.address_ref not in env.addresses:
        diags.add(
            Diagnostic(
                "E3004",
                DiagLevel.ERROR,
                f"onchain contract 引用未知 address: {c.address_ref}",
                c.span,
            )
        )
        return
    addr = env.addresses[c.address_ref]
    # address type must be Address<chain,...>
    if isinstance(addr.type_, Generic) and addr.type_.name == "Address" and len(addr.type_.args) == 2:
        chain_ty = addr.type_.args[0]
        if isinstance(chain_ty, Prim) and chain_ty.name != c.chain:
            diags.add(
                Diagnostic(
                    "E3002",
                    DiagLevel.ERROR,
                    f"onchain contract 链域不匹配：contract on {c.chain} 但地址是 Address<{chain_ty.name},...>",
                    c.span,
                    secondary_spans=[(addr.span, "address 声明在这里")],
                )
            )


def _check_protocol(diags: DiagBag, env: Env, p: ast.ProtocolDecl) -> None:
    # state/struct initializer checks (MVP)
    # collect struct field maps for dotted field access
    struct_map: dict[str, dict[str, Type]] = {}
    for st in p.structs:
        struct_map[st.name] = {f.name: f.type_ for f in st.fields}

    base_scope = Scope(structs=struct_map)
    for aname, adecl in env.addresses.items():
        base_scope.set(aname, adecl.type_)

    if p.state is not None:
        for f in p.state.fields:
            if f.init is not None:
                got = _infer_expr(diags, base_scope, f.init)
                if got.pretty() != f.type_.pretty():
                    diags.add(
                        Diagnostic(
                            "E2000",
                            DiagLevel.ERROR,
                            f"state 字段初始化类型不匹配：{f.name} 期望 {f.type_.pretty()} 得到 {got.pretty()}",
                            f.span,
                        )
                    )

    for st in p.structs:
        for f in st.fields:
            if f.init is not None:
                got = _infer_expr(diags, base_scope, f.init)
                if got.pretty() != f.type_.pretty():
                    diags.add(
                        Diagnostic(
                            "E2000",
                            DiagLevel.ERROR,
                            f"struct {st.name} 字段初始化类型不匹配：{f.name} 期望 {f.type_.pretty()} 得到 {got.pretty()}",
                            f.span,
                        )
                    )

    for u in p.uses:
        if u.kind == "adapter":
            if u.name not in env.adapters:
                diags.add(Diagnostic("E5002", DiagLevel.ERROR, f"未知 adapter: {u.name}", u.span))
        elif u.kind == "protocol":
            if u.name not in env.protocols:
                diags.add(Diagnostic("E5002", DiagLevel.ERROR, f"未知 protocol: {u.name}", u.span))
        else:
            diags.add(Diagnostic("E5002", DiagLevel.ERROR, f"未知 use kind: {u.kind}", u.span))

    # sources
    for s in p.sources:
        _check_source(diags, env, s)

    # operations (same as composition op checks)
    # Build base scope for operations: addresses + state fields + sources + builtins
    op_base = Scope(structs=struct_map)
    for aname, adecl in env.addresses.items():
        op_base.set(aname, adecl.type_)

    # builtins (MVP)
    default_chain = next(iter(env.chains.keys()), "ethereum")
    op_base.set("caller", Address(Prim(default_chain), Prim("any")))
    op_base.set("self", Address(Prim(default_chain), Prim("any")))
    op_base.set("Trusted", Prim("TrustLevel"))
    op_base.set("VerifiedByProof", Prim("TrustLevel"))
    op_base.set("Optimistic", Prim("TrustLevel"))

    if p.state is not None:
        for f in p.state.fields:
            op_base.set(f"state.{f.name}", f.type_)

    src_map = {s.name: s for s in p.sources}
    for s in p.sources:
        op_base.set(s.name, s.type_)

    for op in p.operations:
        _check_operation(diags, env, op, op_base=op_base, sources=src_map)


def _check_source(diags: DiagBag, env: Env, s: ast.SourceDecl) -> None:
    # source type should be OnchainData<T>
    inner: Optional[Type] = None
    if isinstance(s.type_, Generic) and s.type_.name == "OnchainData" and len(s.type_.args) == 1:
        inner = s.type_.args[0]
    else:
        diags.add(
            Diagnostic(
                "E6003",
                DiagLevel.ERROR,
                f"source 类型必须是 OnchainData<T>，但得到 {s.type_.pretty()}",
                s.span,
            )
        )
    if inner is not None and s.decode_as is not None and s.decode_as.pretty() != inner.pretty():
        diags.add(
            Diagnostic(
                "E6004",
                DiagLevel.ERROR,
                f"decode as 类型与 OnchainData 内部类型不一致：{s.decode_as.pretty()} vs {inner.pretty()}",
                s.span,
            )
        )
    # trust level
    if s.trust is not None and s.trust not in {"Trusted", "VerifiedByProof", "Optimistic"}:
        diags.add(
            Diagnostic(
                "E6005",
                DiagLevel.ERROR,
                f"未知 trust level: {s.trust}",
                s.span,
                hint="可选值：Trusted / VerifiedByProof / Optimistic",
            )
        )
    # from call resolution
    if s.from_call is None:
        diags.add(Diagnostic("E6006", DiagLevel.ERROR, "source 缺少 from 字段", s.span))
        return
    fn = s.from_call.fn
    if not isinstance(fn, ast.EDotted) or len(fn.parts) < 3:
        diags.add(
            Diagnostic(
                "E6007",
                DiagLevel.ERROR,
                "source from 调用必须形如 chain.Contract.fn(...)",
                s.from_call.span,
            )
        )
        return
    chain, contract, fname = fn.parts[-3], fn.parts[-2], fn.parts[-1]
    if chain not in env.chains:
        diags.add(Diagnostic("E3001", DiagLevel.ERROR, f"source from 引用未知 chain: {chain}", s.from_call.span))
    if contract not in env.contracts:
        diags.add(Diagnostic("E6008", DiagLevel.ERROR, f"source from 引用未知 onchain contract: {contract}", s.from_call.span))
        return
    c = env.contracts[contract]
    if c.chain != chain:
        diags.add(
            Diagnostic(
                "E3002",
                DiagLevel.ERROR,
                f"source 链域不匹配：from 使用 {chain} 但 contract {contract} 绑定在 {c.chain}",
                s.from_call.span,
                secondary_spans=[(c.span, "contract 绑定在这里")],
            )
        )
    sigs = {vf.name: vf for vf in c.view_fns}
    if fname not in sigs:
        diags.add(Diagnostic("E6009", DiagLevel.ERROR, f"contract {contract} 不存在 view fn: {fname}", s.from_call.span))
        return
    vf = sigs[fname]
    # check return type binding
    if inner is not None and vf.ret.pretty() != inner.pretty():
        diags.add(
            Diagnostic(
                "E6010",
                DiagLevel.ERROR,
                f"source 返回类型不匹配：view fn 返回 {vf.ret.pretty()} 但 source 声明为 OnchainData<{inner.pretty()}>",
                s.span,
                secondary_spans=[(vf.span, "view fn 签名在这里")],
            )
        )
    if len(vf.params) != len(s.from_call.args):
        diags.add(
            Diagnostic(
                "E2010",
                DiagLevel.ERROR,
                f"source from 参数数量不匹配：期望 {len(vf.params)} 得到 {len(s.from_call.args)}",
                s.from_call.span,
                secondary_spans=[(vf.span, "view fn 签名在这里")],
            )
        )
    # infer arg types from known addresses and literals only
    scope = Scope()
    for aname, adecl in env.addresses.items():
        scope.set(aname, adecl.type_)
    for i, arg in enumerate(s.from_call.args):
        at = _infer_expr(diags, scope, arg)
        if i < len(vf.params):
            _, expected = vf.params[i]
            if expected.pretty() != at.pretty():
                diags.add(
                    Diagnostic(
                        "E2013",
                        DiagLevel.ERROR,
                        f"source from 参数类型不匹配：期望 {expected.pretty()} 得到 {at.pretty()}",
                        arg.span,
                        secondary_spans=[(vf.span, "view fn 签名在这里")],
                    )
                )

    # freshness type check (Duration)
    if s.freshness is not None:
        ft = _infer_expr(diags, scope, s.freshness)
        if ft.pretty() != TDuration.pretty():
            diags.add(
                Diagnostic(
                    "E6001",
                    DiagLevel.ERROR,
                    f"freshness 必须是 Duration（例如 20s/5m/1h），但得到 {ft.pretty()}",
                    s.freshness.span,
                )
            )


def _check_verify(diags: DiagBag, env: Env, v: ast.VerifyDecl) -> None:
    scope = Scope()
    # expose addresses as values so expressions can reference them
    for aname, adecl in env.addresses.items():
        scope.set(aname, adecl.type_)
    for p in v.properties:
        t = _infer_expr(diags, scope, p.expr)
        _expect_type(diags, t, TBool, p.expr.span, "property 必须是 Bool")

def _check_adapter(diags: DiagBag, env: Env, ad: ast.AdapterDecl) -> None:
    if not ad.implements:
        return
    if ad.implements not in env.interfaces:
        diags.add(Diagnostic("E5001", DiagLevel.ERROR, f"adapter implements 未知 interface: {ad.implements}", ad.span))
        return
    iface = env.interfaces[ad.implements]
    maps_by_name = {m.name: m for m in ad.maps}

    for cap in iface.capabilities:
        if cap.name not in maps_by_name:
            diags.add(
                Diagnostic(
                    "E5003",
                    DiagLevel.ERROR,
                    f"adapter 缺少 capability 映射: {cap.name}",
                    ad.span,
                    secondary_spans=[(cap.span, "interface capability 定义在这里")],
                )
            )
            continue
        m = maps_by_name[cap.name]
        # MVP: strict param list match by count and type pretty string
        if len(m.params) != len(cap.params):
            diags.add(
                Diagnostic(
                    "E5003",
                    DiagLevel.ERROR,
                    f"capability 参数数量不匹配: interface {len(cap.params)} vs map {len(m.params)} ({cap.name})",
                    m.span,
                    secondary_spans=[(cap.span, "interface capability 定义在这里")],
                )
            )
            continue
        for (pn, pty), (mn, mty) in zip(cap.params, m.params):
            if pty.pretty() != mty.pretty():
                diags.add(
                    Diagnostic(
                        "E5003",
                        DiagLevel.ERROR,
                        f"capability 参数类型不匹配: {pn}:{pty.pretty()} vs {mn}:{mty.pretty()}",
                        m.span,
                        secondary_spans=[(cap.span, "interface capability 定义在这里")],
                    )
                )
        if cap.ret is not None:
            # map 没有显式返回类型（当前 parser 子集），先给 warning
            diags.add(
                Diagnostic(
                    "W5001",
                    DiagLevel.WARNING,
                    f"capability {cap.name} 声明了返回类型 {cap.ret.pretty()}，但 map 未显式声明/检查返回类型（MVP 限制）",
                    m.span,
                    secondary_spans=[(cap.span, "interface capability 定义在这里")],
                    hint="后续可扩展 map 支持 `-> Type` 并检查 return 语句",
                )
            )


def _check_composition(diags: DiagBag, env: Env, c: ast.CompositionDecl) -> None:
    # use checks
    for u in c.uses:
        if u.kind == "adapter":
            if u.name not in env.adapters:
                diags.add(Diagnostic("E5002", DiagLevel.ERROR, f"未知 adapter: {u.name}", u.span))
        elif u.kind == "protocol":
            if u.name not in env.protocols:
                diags.add(Diagnostic("E5002", DiagLevel.ERROR, f"未知 protocol: {u.name}", u.span))
        else:
            diags.add(Diagnostic("E5002", DiagLevel.ERROR, f"未知 use kind: {u.kind}", u.span))

    for op in c.operations:
        _check_operation(diags, env, op)


def _check_operation(
    diags: DiagBag,
    env: Env,
    op: ast.OperationDecl,
    *,
    op_base: Optional[Scope] = None,
    sources: Optional[dict[str, ast.SourceDecl]] = None,
) -> None:
    scope = Scope(op_base)
    # ledger update records: asset -> set(amount_var_names)
    add_updates: dict[str, set[str]] = {}
    sub_updates: dict[str, set[str]] = {}
    # params into scope
    for n, ty in op.params:
        scope.set(n, ty)

    if op.require is not None:
        if sources:
            _enforce_source_policies(diags, op.require, sources)
        t = _infer_expr(diags, scope, op.require)
        _expect_type(diags, t, TBool, op.require.span, "require 必须是 Bool")

    # transition
    for st in op.transition:
        _check_stmt(diags, scope, st, add_updates, sub_updates)

    # flow: referenced amounts must match asset
    for fl in op.flows:
        amt_ty = scope.get(fl.name)
        if amt_ty is None:
            diags.add(
                Diagnostic(
                    "E5005",
                    DiagLevel.ERROR,
                    f"flow 引用未定义变量: {fl.name}",
                    fl.span,
                    hint="在 transition 中用 let 定义 amount 变量，或把它作为 operation 参数",
                )
            )
            continue
        expected = Amount(Prim(fl.asset))
        if amt_ty.pretty() != expected.pretty():
            diags.add(
                Diagnostic(
                    "E2001",
                    DiagLevel.ERROR,
                    f"flow 量纲不一致: {fl.name} 类型是 {amt_ty.pretty()}，但该行声明 asset 为 {fl.asset}",
                    fl.span,
                    hint=f"把 {fl.name} 的类型改为 {expected.pretty()}，或修正 flow 行 asset",
                )
            )

        # flow-transition ledger consistency (MVP):
        # If tokens move into self, require a corresponding "+=" accounting update using the same amount var.
        if fl.kind == "transfer":
            frm = fl.frm.name if isinstance(fl.frm, ast.EIdent) else None
            to = fl.to.name if isinstance(fl.to, ast.EIdent) else None
            if to == "self":
                if fl.name not in add_updates.get(fl.asset, set()):
                    diags.add(
                        Diagnostic(
                            "E5006",
                            DiagLevel.ERROR,
                            f"flow 入金未在 transition 中做账：缺少对某个 Amount<{fl.asset}> 账本变量的 `+= {fl.name}`",
                            fl.span,
                            hint="在 transition 中加入类似：balance += amount_var;",
                        )
                    )
            if frm == "self":
                if fl.name not in sub_updates.get(fl.asset, set()):
                    diags.add(
                        Diagnostic(
                            "E5006",
                            DiagLevel.ERROR,
                            f"flow 出金未在 transition 中做账：缺少对某个 Amount<{fl.asset}> 账本变量的 `-= {fl.name}`",
                            fl.span,
                            hint="在 transition 中加入类似：balance -= amount_var;",
                        )
                    )

    if op.ensure is not None:
        if sources:
            _enforce_source_policies(diags, op.ensure, sources)
        t2 = _infer_expr(diags, scope, op.ensure)
        _expect_type(diags, t2, TBool, op.ensure.span, "ensure 必须是 Bool")


def _check_stmt(
    diags: DiagBag,
    scope: Scope,
    st: ast.Stmt,
    add_updates: dict[str, set[str]],
    sub_updates: dict[str, set[str]],
) -> None:
    if isinstance(st, ast.SLet):
        ty = _infer_expr(diags, scope, st.value)
        if st.ann is not None and st.ann.pretty() != ty.pretty():
            diags.add(
                Diagnostic(
                    "E2000",
                    DiagLevel.ERROR,
                    f"let 注解类型不匹配: 注解 {st.ann.pretty()} 但推导得到 {ty.pretty()}",
                    st.span,
                )
            )
            ty = st.ann
        scope.set(st.name, ty)
        return

    if isinstance(st, ast.SAssign):
        # MVP: allow assigning to identifier or state.<field>
        lhs_name: Optional[str] = None
        if isinstance(st.target, ast.EIdent):
            lhs_name = st.target.name
        elif isinstance(st.target, ast.EDotted) and len(st.target.parts) == 2 and st.target.parts[0] == "state":
            lhs_name = "state." + st.target.parts[1]
        else:
            diags.add(Diagnostic("E2003", DiagLevel.ERROR, "MVP 仅支持对标识符或 state.<field> 赋值", st.span))
            return

        lhs = scope.get(lhs_name)
        if lhs is None:
            diags.add(Diagnostic("E2004", DiagLevel.ERROR, f"赋值目标未定义: {lhs_name}", st.span))
            return
        rhs = _infer_expr(diags, scope, st.value)
        if st.op != "=":
            # for += etc, require same type
            _expect_same(diags, lhs, rhs, st.span, "复合赋值两侧类型必须一致")
        else:
            _expect_same(diags, lhs, rhs, st.span, "赋值两侧类型必须一致")

        # record ledger updates for += / -= where rhs is a named amount var
        if st.op in ("+=", "-=") and isinstance(st.value, ast.EIdent):
            rhs_ty = scope.get(st.value.name)
            if isinstance(rhs_ty, Generic) and rhs_ty.name == "Amount" and len(rhs_ty.args) == 1:
                asset_ty = rhs_ty.args[0]
                asset = asset_ty.pretty()
                if st.op == "+=":
                    add_updates.setdefault(asset, set()).add(st.value.name)
                else:
                    sub_updates.setdefault(asset, set()).add(st.value.name)
        return

    if isinstance(st, ast.SExpr):
        _ = _infer_expr(diags, scope, st.expr)
        return

    if isinstance(st, ast.SIf):
        ct = _infer_expr(diags, scope, st.cond)
        _expect_type(diags, ct, TBool, st.cond.span, "if 条件必须是 Bool")
        then_scope = Scope(scope)
        for s in st.then:
            _check_stmt(diags, then_scope, s, add_updates, sub_updates)
        if st.els is not None:
            else_scope = Scope(scope)
            for s in st.els:
                _check_stmt(diags, else_scope, s, add_updates, sub_updates)
        return

    if isinstance(st, ast.SReturn):
        if st.value is not None:
            _ = _infer_expr(diags, scope, st.value)
        return

    diags.add(Diagnostic("E2999", DiagLevel.ERROR, f"unsupported stmt: {type(st).__name__}", st.span))


def _infer_expr(diags: DiagBag, scope: Scope, e: ast.Expr) -> Type:
    if isinstance(e, ast.ELitInt):
        return TInt
    if isinstance(e, ast.ELitDuration):
        return TDuration
    if isinstance(e, ast.ELitDecimal):
        return TDecimal
    if isinstance(e, ast.ELitString):
        return TString
    if isinstance(e, ast.ELitBool):
        return TBool
    if isinstance(e, ast.EIdent):
        t = scope.get(e.name)
        if t is None:
            diags.add(Diagnostic("E2005", DiagLevel.ERROR, f"未定义变量: {e.name}", e.span))
            return Prim("<?>")
        return t
    if isinstance(e, ast.EDotted):
        # MVP: resolve dotted paths by stepwise projection
        joined = ".".join(e.parts)
        t0 = scope.get(joined)
        if t0 is not None:
            return t0

        base_name = e.parts[0]
        cur = scope.get(base_name)
        if cur is None:
            # special-case state.<field> injected as "state.<field>"
            if len(e.parts) == 2 and e.parts[0] == "state":
                cur = scope.get("state." + e.parts[1])
                if cur is not None:
                    return cur
            return Prim("<?>")

        for part in e.parts[1:]:
            # OnchainData projections
            if isinstance(cur, Generic) and cur.name == "OnchainData" and len(cur.args) == 1:
                inner = cur.args[0]
                if part == "value":
                    cur = inner
                    continue
                if part == "trust":
                    cur = Prim("TrustLevel")
                    continue
                if part == "freshness":
                    cur = TDuration
                    continue
            # struct field projections
            if isinstance(cur, Prim) and cur.name in scope.structs:
                fields = scope.structs[cur.name]
                if part in fields:
                    cur = fields[part]
                    continue
                diags.add(
                    Diagnostic(
                        "E2015",
                        DiagLevel.ERROR,
                        f"未知字段：{cur.name}.{part}",
                        e.span,
                        hint=f"可用字段: {', '.join(sorted(fields.keys()))}" if fields else None,
                    )
                )
                return Prim("<?>")
            # unknown projection
            return Prim("<?>")
        return cur
    if isinstance(e, ast.EUnary):
        t = _infer_expr(diags, scope, e.expr)
        if e.op == "not":
            _expect_type(diags, t, TBool, e.span, "not 只能用于 Bool")
            return TBool
        if e.op == "-":
            # allow numeric-like
            return t
        return t
    if isinstance(e, ast.EBinary):
        l = _infer_expr(diags, scope, e.left)
        r = _infer_expr(diags, scope, e.right)
        op = e.op
        if op in ("and", "or"):
            _expect_type(diags, l, TBool, e.left.span, "逻辑运算两侧必须是 Bool")
            _expect_type(diags, r, TBool, e.right.span, "逻辑运算两侧必须是 Bool")
            return TBool
        if op in ("==", "!=", "<", "<=", ">", ">="):
            # MVP: require same type for comparisons
            _expect_same(diags, l, r, e.span, "比较两侧类型必须一致（MVP）")
            return TBool
        if op in ("+", "-"):
            # enforce same dimension/type
            _expect_same(diags, l, r, e.span, "加减两侧类型必须一致")
            return l
        if op == "*":
            # Amount<A> * Price<A,B> => Amount<B>
            if _is_generic(l, "Amount", 1) and _is_generic(r, "Price", 2):
                a1 = l.args[0]  # type: ignore[attr-defined]
                a2 = r.args[0]  # type: ignore[attr-defined]
                b = r.args[1]   # type: ignore[attr-defined]
                if a1.pretty() != a2.pretty():
                    diags.add(
                        Diagnostic(
                            "E2001",
                            DiagLevel.ERROR,
                            f"量纲不一致: Amount<{a1.pretty()}> * Price<{a2.pretty()},...>",
                            e.span,
                        )
                    )
                return Amount(b)
            # fallback: numeric multiplication
            _expect_same(diags, l, r, e.span, "乘法两侧类型必须一致（MVP）")
            return l
        if op == "/":
            if _is_generic(l, "Amount", 1) and _is_generic(r, "Amount", 1):
                a1 = l.args[0]  # type: ignore[attr-defined]
                a2 = r.args[0]  # type: ignore[attr-defined]
                if a1.pretty() != a2.pretty():
                    diags.add(
                        Diagnostic(
                            "E2001",
                            DiagLevel.ERROR,
                            f"量纲不一致: Amount<{a1.pretty()}> / Amount<{a2.pretty()}>",
                            e.span,
                        )
                    )
                return TRatio
            _expect_same(diags, l, r, e.span, "除法两侧类型必须一致（MVP）")
            return l
        return Prim("<?>")
    if isinstance(e, ast.ECall):
        ft = _infer_expr(diags, scope, e.fn)
        if isinstance(ft, Fn):
            if len(ft.params) != len(e.args):
                diags.add(Diagnostic("E2010", DiagLevel.ERROR, "函数调用参数数量不匹配", e.span))
            for i, arg in enumerate(e.args):
                at = _infer_expr(diags, scope, arg)
                if i < len(ft.params):
                    _expect_same(diags, ft.params[i], at, arg.span, "函数参数类型不匹配")
            return ft.ret
        # unknown call target
        diags.add(Diagnostic("E2011", DiagLevel.ERROR, "调用目标不是函数类型（MVP）", e.span))
        return Prim("<?>")
    if isinstance(e, ast.EIndex):
        _ = _infer_expr(diags, scope, e.base)
        _ = _infer_expr(diags, scope, e.index)
        return Prim("<?>")
    if isinstance(e, ast.EIf):
        ct = _infer_expr(diags, scope, e.cond)
        _expect_type(diags, ct, TBool, e.cond.span, "if 条件必须是 Bool")
        tt = _infer_expr(diags, scope, e.then)
        ft = _infer_expr(diags, scope, e.els)
        if tt.pretty() != ft.pretty():
            diags.add(
                Diagnostic(
                    "E2012",
                    DiagLevel.ERROR,
                    f"if 表达式两分支类型不一致: {tt.pretty()} vs {ft.pretty()}",
                    e.span,
                )
            )
        return tt
    if isinstance(e, ast.EList):
        # infer homogeneous list
        if not e.items:
            return Generic("List", (Prim("<?>"),))
        first = _infer_expr(diags, scope, e.items[0])
        for it in e.items[1:]:
            t = _infer_expr(diags, scope, it)
            if t.pretty() != first.pretty():
                diags.add(
                    Diagnostic(
                        "E2014",
                        DiagLevel.ERROR,
                        f"list 字面量元素类型不一致: {first.pretty()} vs {t.pretty()}",
                        it.span,
                    )
                )
        return Generic("List", (first,))
    diags.add(Diagnostic("E2998", DiagLevel.ERROR, f"unsupported expr: {type(e).__name__}", e.span))
    return Prim("<?>")


def _expect_type(diags: DiagBag, got: Type, expected: Type, span, msg: str) -> None:
    if got.pretty() != expected.pretty():
        diags.add(Diagnostic("E2006", DiagLevel.ERROR, f"{msg}: 期望 {expected.pretty()} 但得到 {got.pretty()}", span))


def _expect_same(diags: DiagBag, a: Type, b: Type, span, msg: str) -> None:
    if a.pretty() != b.pretty():
        diags.add(Diagnostic("E2001", DiagLevel.ERROR, f"{msg}: {a.pretty()} vs {b.pretty()}", span))


def _is_generic(t: Type, name: str, arity: int) -> bool:
    return isinstance(t, Generic) and t.name == name and len(t.args) == arity


def _enforce_source_policies(diags: DiagBag, e: ast.Expr, sources: dict[str, ast.SourceDecl]) -> None:
    referenced = _find_referenced_sources(e, set(sources.keys()))
    for sname in referenced:
        s = sources[sname]
        if s.trust is None:
            diags.add(
                Diagnostic(
                    "E6001",
                    DiagLevel.ERROR,
                    f"require/ensure 引用了 source `{sname}` 但未声明 trust",
                    e.span,
                    secondary_spans=[(s.span, "source 定义在这里")],
                    hint="在 source 块中加入 `trust Trusted;` 或 `trust VerifiedByProof;`",
                )
            )
        elif s.trust == "Optimistic":
            diags.add(
                Diagnostic(
                    "E6001",
                    DiagLevel.ERROR,
                    f"require/ensure 引用了 source `{sname}` 但 trust=Optimistic（不允许参与硬约束）",
                    e.span,
                    secondary_spans=[(s.span, "source 定义在这里")],
                )
            )
        if s.freshness is None:
            diags.add(
                Diagnostic(
                    "E6001",
                    DiagLevel.ERROR,
                    f"require/ensure 引用了 source `{sname}` 但未声明 freshness",
                    e.span,
                    secondary_spans=[(s.span, "source 定义在这里")],
                    hint="在 source 块中加入 `freshness <= ...;`",
                )
            )


def _find_referenced_sources(e: ast.Expr, names: set[str]) -> set[str]:
    out: set[str] = set()

    def walk(x: ast.Expr) -> None:
        if isinstance(x, ast.EIdent):
            if x.name in names:
                out.add(x.name)
            return
        if isinstance(x, ast.EDotted):
            if x.parts and x.parts[0] in names:
                out.add(x.parts[0])
            return
        if isinstance(x, ast.ECall):
            walk(x.fn)
            for a in x.args:
                walk(a)
            return
        if isinstance(x, ast.EIndex):
            walk(x.base)
            walk(x.index)
            return
        if isinstance(x, ast.EUnary):
            walk(x.expr)
            return
        if isinstance(x, ast.EBinary):
            walk(x.left)
            walk(x.right)
            return
        if isinstance(x, ast.EIf):
            walk(x.cond); walk(x.then); walk(x.els)
            return
        if isinstance(x, ast.EList):
            for it in x.items:
                walk(it)
            return

    walk(e)
    return out

