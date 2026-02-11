from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from . import ast
from .diagnostics import DiagBag, DiagLevel, Diagnostic, SourcePos, SourceSpan
from .tokens import Lexer, LexerError, Token, TokenKind
from .types import Fn, Generic, Prim, TupleT, Type


class ParseError(Exception):
    pass


@dataclass
class ParseResult:
    program: Optional[ast.Program]
    diags: DiagBag


class Parser:
    def __init__(self, tokens: list[Token], diags: DiagBag) -> None:
        self.toks = tokens
        self.diags = diags
        self.i = 0

    def _peek(self, n: int = 0) -> Token:
        j = min(self.i + n, len(self.toks) - 1)
        return self.toks[j]

    def _at(self, kind: TokenKind, kw: str | None = None) -> bool:
        t = self._peek()
        if t.kind != kind:
            return False
        if kind == TokenKind.KW and kw is not None:
            return t.kw == kw
        return True

    def _take(self) -> Token:
        t = self._peek()
        self.i = min(self.i + 1, len(self.toks))
        return t

    def _expect(self, kind: TokenKind, kw: str | None = None, msg: str | None = None) -> Token:
        t = self._peek()
        if not self._at(kind, kw):
            m = msg or f"expected {kw or kind.value}, got {t.kind.value}({t.text})"
            raise ParseError(m)
        return self._take()

    def _soft_expect(self, kind: TokenKind, kw: str | None = None, code: str = "E1001") -> Optional[Token]:
        try:
            return self._expect(kind, kw)
        except ParseError as e:
            t = self._peek()
            self.diags.add(
                Diagnostic(
                    code=code,
                    level=DiagLevel.ERROR,
                    message=str(e),
                    primary_span=t.span,
                )
            )
            return None

    def parse_program(self, file: str) -> ast.Program:
        decls: list[ast.Node] = []
        start = self._peek().span
        while not self._at(TokenKind.EOF):
            try:
                decl = self._parse_top_decl()
                if decl is None:
                    self._sync_top()
                else:
                    decls.append(decl)
            except ParseError as e:
                t = self._peek()
                self.diags.add(Diagnostic("E1000", DiagLevel.ERROR, str(e), t.span))
                self._sync_top()
        end = self._peek().span
        span = SourceSpan(file=file, start=start.start, end=end.end)
        return ast.Program(span=span, decls=tuple(decls))

    def _sync_top(self) -> None:
        # Sync to next plausible top-level keyword or EOF
        top_kws = {
            "chain",
            "address",
            "onchain",
            "interface",
            "adapter",
            "composition",
            "protocol",
            "verify",
        }
        while not self._at(TokenKind.EOF):
            if self._at(TokenKind.KW) and (self._peek().kw in top_kws):
                return
            self._take()

    def _parse_top_decl(self) -> Optional[ast.Node]:
        if self._at(TokenKind.KW, "chain"):
            return self._parse_chain()
        if self._at(TokenKind.KW, "address"):
            return self._parse_address()
        if self._at(TokenKind.KW, "onchain"):
            return self._parse_onchain_contract()
        if self._at(TokenKind.KW, "interface"):
            return self._parse_interface()
        if self._at(TokenKind.KW, "adapter"):
            return self._parse_adapter()
        if self._at(TokenKind.KW, "composition"):
            return self._parse_composition()
        if self._at(TokenKind.KW, "protocol"):
            return self._parse_protocol()
        if self._at(TokenKind.KW, "verify"):
            return self._parse_verify()
        raise ParseError(f"unknown top-level declaration starting with {self._peek().text!r}")

    # ------------------------------- decls -----------------------------------

    def _parse_chain(self) -> ast.ChainDecl:
        kw = self._expect(TokenKind.KW, "chain")
        name = self._expect(TokenKind.IDENT).text
        self._expect(TokenKind.LBRACE)
        fields: dict[str, ast.Expr] = {}
        while not self._at(TokenKind.RBRACE):
            k_tok = self._expect(TokenKind.KW)  # chain_id/finality/rpc/...
            self._expect(TokenKind.COLON)
            v = self._parse_expr()
            self._expect(TokenKind.SEMI)
            fields[k_tok.kw or k_tok.text] = v
        r = self._expect(TokenKind.RBRACE)
        span = SourceSpan(kw.span.file, kw.span.start, r.span.end)
        return ast.ChainDecl(span=span, name=name, fields=fields)

    def _parse_address(self) -> ast.AddressDecl:
        kw = self._expect(TokenKind.KW, "address")
        name = self._expect(TokenKind.IDENT).text
        self._expect(TokenKind.COLON)
        ty = self._parse_type()
        self._expect(TokenKind.ASSIGN)
        val = self._expect(TokenKind.STRING).text  # raw inside quotes, lexer stored decoded content
        semi = self._expect(TokenKind.SEMI)
        span = SourceSpan(kw.span.file, kw.span.start, semi.span.end)
        return ast.AddressDecl(span=span, name=name, type_=ty, value=val)

    def _parse_onchain_contract(self) -> ast.OnchainContractDecl:
        kw = self._expect(TokenKind.KW, "onchain")
        self._expect(TokenKind.KW, "contract")
        name = self._expect(TokenKind.IDENT).text
        self._expect(TokenKind.KW, "on")
        chain = self._expect(TokenKind.IDENT).text
        self._expect(TokenKind.KW, "at")
        addr_ref = self._expect(TokenKind.IDENT).text
        self._expect(TokenKind.LBRACE)
        abi: Optional[str] = None
        view_fns: list[ast.ContractFnSig] = []
        events: list[ast.ContractEventSig] = []
        while not self._at(TokenKind.RBRACE):
            if self._at(TokenKind.KW, "abi"):
                self._take()
                self._expect(TokenKind.COLON)
                abi = self._expect(TokenKind.STRING).text
                self._expect(TokenKind.SEMI)
                continue
            if self._at(TokenKind.KW, "view"):
                view_fns.append(self._parse_view_fn_sig())
                continue
            if self._at(TokenKind.KW, "event"):
                events.append(self._parse_event_sig())
                continue
            raise ParseError(f"unexpected token in onchain contract: {self._peek().text!r}")
        r = self._expect(TokenKind.RBRACE)
        span = SourceSpan(kw.span.file, kw.span.start, r.span.end)
        return ast.OnchainContractDecl(
            span=span,
            name=name,
            chain=chain,
            address_ref=addr_ref,
            abi=abi,
            view_fns=tuple(view_fns),
            events=tuple(events),
        )

    def _parse_view_fn_sig(self) -> ast.ContractFnSig:
        kw = self._expect(TokenKind.KW, "view")
        self._expect(TokenKind.KW, "fn")
        name = self._expect(TokenKind.IDENT).text
        self._expect(TokenKind.LPAREN)
        params = self._parse_params_until(TokenKind.RPAREN)
        self._expect(TokenKind.RPAREN)
        self._expect(TokenKind.ARROW)
        ret = self._parse_type()
        semi = self._expect(TokenKind.SEMI)
        span = SourceSpan(kw.span.file, kw.span.start, semi.span.end)
        return ast.ContractFnSig(span=span, name=name, params=params, ret=ret)

    def _parse_event_sig(self) -> ast.ContractEventSig:
        kw = self._expect(TokenKind.KW, "event")
        name = self._expect(TokenKind.IDENT).text
        self._expect(TokenKind.LPAREN)
        params = self._parse_params_until(TokenKind.RPAREN)
        self._expect(TokenKind.RPAREN)
        semi = self._expect(TokenKind.SEMI)
        span = SourceSpan(kw.span.file, kw.span.start, semi.span.end)
        return ast.ContractEventSig(span=span, name=name, params=params)

    def _parse_interface(self) -> ast.InterfaceDecl:
        kw = self._expect(TokenKind.KW, "interface")
        name = self._expect(TokenKind.IDENT).text
        self._expect(TokenKind.LBRACE)
        caps: list[ast.Capability] = []
        while not self._at(TokenKind.RBRACE):
            caps.append(self._parse_capability())
        r = self._expect(TokenKind.RBRACE)
        span = SourceSpan(kw.span.file, kw.span.start, r.span.end)
        return ast.InterfaceDecl(span=span, name=name, capabilities=tuple(caps))

    def _parse_capability(self) -> ast.Capability:
        kw = self._expect(TokenKind.KW, "capability")
        name = self._expect(TokenKind.IDENT).text
        self._expect(TokenKind.LPAREN)
        params = self._parse_params_until(TokenKind.RPAREN)
        self._expect(TokenKind.RPAREN)
        ret: Optional[Type] = None
        if self._at(TokenKind.ARROW):
            self._take()
            ret = self._parse_type()
        semi = self._expect(TokenKind.SEMI)
        span = SourceSpan(kw.span.file, kw.span.start, semi.span.end)
        return ast.Capability(span=span, name=name, params=params, ret=ret)

    def _parse_adapter(self) -> ast.AdapterDecl:
        kw = self._expect(TokenKind.KW, "adapter")
        name = self._expect(TokenKind.IDENT).text
        implements: Optional[str] = None
        if self._at(TokenKind.KW, "implements"):
            self._take()
            implements = self._expect(TokenKind.IDENT).text
        self._expect(TokenKind.LBRACE)
        bind_protocol: Optional[str] = None
        maps: list[ast.AdapterMap] = []
        while not self._at(TokenKind.RBRACE):
            if self._at(TokenKind.KW, "bind"):
                b = self._take()
                self._expect(TokenKind.KW, "protocol")
                self._expect(TokenKind.COLON)
                bind_protocol = self._expect(TokenKind.IDENT).text
                self._expect(TokenKind.SEMI)
                continue
            if self._at(TokenKind.KW, "map"):
                maps.append(self._parse_map())
                continue
            raise ParseError(f"unexpected token in adapter: {self._peek().text!r}")
        r = self._expect(TokenKind.RBRACE)
        span = SourceSpan(kw.span.file, kw.span.start, r.span.end)
        return ast.AdapterDecl(
            span=span,
            name=name,
            implements=implements,
            bind_protocol=bind_protocol,
            maps=tuple(maps),
        )

    def _parse_map(self) -> ast.AdapterMap:
        kw = self._expect(TokenKind.KW, "map")
        name = self._expect(TokenKind.IDENT).text
        self._expect(TokenKind.LPAREN)
        params = self._parse_params_until(TokenKind.RPAREN)
        self._expect(TokenKind.RPAREN)
        body = self._parse_block_stmts()
        span = SourceSpan(kw.span.file, kw.span.start, body[-1].span.end if body else kw.span.end)  # best-effort
        return ast.AdapterMap(span=span, name=name, params=params, body=tuple(body))

    def _parse_composition(self) -> ast.CompositionDecl:
        kw = self._expect(TokenKind.KW, "composition")
        name = self._expect(TokenKind.IDENT).text
        mode: Optional[str] = None
        if self._at(TokenKind.KW, "mode"):
            self._take()
            m = self._expect(TokenKind.KW)  # atomic/saga/best_effort
            mode = m.kw or m.text
        self._expect(TokenKind.LBRACE)
        uses: list[ast.UseDecl] = []
        ops: list[ast.OperationDecl] = []
        while not self._at(TokenKind.RBRACE):
            if self._at(TokenKind.KW, "use"):
                uses.append(self._parse_use())
                continue
            # allow operation decl (with optional atomic prefix)
            if self._at(TokenKind.KW, "atomic") or self._at(TokenKind.KW, "operation"):
                ops.append(self._parse_operation())
                continue
            raise ParseError(f"unexpected token in composition: {self._peek().text!r}")
        r = self._expect(TokenKind.RBRACE)
        span = SourceSpan(kw.span.file, kw.span.start, r.span.end)
        return ast.CompositionDecl(span=span, name=name, mode=mode, uses=tuple(uses), operations=tuple(ops))

    def _parse_use(self) -> ast.UseDecl:
        kw = self._expect(TokenKind.KW, "use")
        kind_tok = self._expect(TokenKind.KW)  # protocol|adapter
        name = self._expect(TokenKind.IDENT).text
        alias: Optional[str] = None
        if self._at(TokenKind.KW, "as"):
            self._take()
            alias = self._expect(TokenKind.IDENT).text
        semi = self._expect(TokenKind.SEMI)
        span = SourceSpan(kw.span.file, kw.span.start, semi.span.end)
        return ast.UseDecl(span=span, kind=kind_tok.kw or kind_tok.text, name=name, alias=alias)

    def _parse_operation(self) -> ast.OperationDecl:
        is_atomic = False
        if self._at(TokenKind.KW, "atomic"):
            is_atomic = True
            self._take()
        op_kw = self._expect(TokenKind.KW, "operation")
        name = self._expect(TokenKind.IDENT).text
        self._expect(TokenKind.LPAREN)
        params = self._parse_params_until(TokenKind.RPAREN)
        self._expect(TokenKind.RPAREN)
        self._expect(TokenKind.LBRACE)
        require_expr: Optional[ast.Expr] = None
        transition_stmts: list[ast.Stmt] = []
        flows: list[ast.FlowLine] = []
        ensure_expr: Optional[ast.Expr] = None
        while not self._at(TokenKind.RBRACE):
            if self._at(TokenKind.KW, "require"):
                self._take()
                require_expr = self._parse_block_expr_single()
                continue
            if self._at(TokenKind.KW, "transition"):
                self._take()
                transition_stmts = self._parse_block_stmts()
                continue
            if self._at(TokenKind.KW, "flow"):
                self._take()
                flows = self._parse_flow_block()
                continue
            if self._at(TokenKind.KW, "ensure"):
                self._take()
                ensure_expr = self._parse_block_expr_single()
                continue
            # allow let/stmt inside operation body (but we only typecheck within transition in MVP)
            raise ParseError(f"unexpected token in operation: {self._peek().text!r}")
        r = self._expect(TokenKind.RBRACE)
        span = SourceSpan(op_kw.span.file, op_kw.span.start, r.span.end)
        return ast.OperationDecl(
            span=span,
            name=name,
            is_atomic=is_atomic,
            params=params,
            require=require_expr,
            transition=tuple(transition_stmts),
            flows=tuple(flows),
            ensure=ensure_expr,
        )

    def _parse_protocol(self) -> ast.ProtocolDecl:
        kw = self._expect(TokenKind.KW, "protocol")
        name = self._expect(TokenKind.IDENT).text
        implements: Optional[str] = None
        if self._at(TokenKind.KW, "implements"):
            self._take()
            implements = self._expect(TokenKind.IDENT).text
        self._expect(TokenKind.LBRACE)
        state: Optional[ast.StateDecl] = None
        structs: list[ast.StructDecl] = []
        uses: list[ast.UseDecl] = []
        sources: list[ast.SourceDecl] = []
        ops: list[ast.OperationDecl] = []
        while not self._at(TokenKind.RBRACE):
            if self._at(TokenKind.KW, "state"):
                if state is not None:
                    raise ParseError("protocol 内 state 重复定义")
                state = self._parse_state_decl()
                continue
            if self._at(TokenKind.KW, "struct"):
                structs.append(self._parse_struct_decl())
                continue
            if self._at(TokenKind.KW, "use"):
                uses.append(self._parse_use())
                continue
            if self._at(TokenKind.KW, "source"):
                sources.append(self._parse_source())
                continue
            if self._at(TokenKind.KW, "atomic") or self._at(TokenKind.KW, "operation"):
                ops.append(self._parse_operation())
                continue
            # MVP: ignore other protocol items for now
            raise ParseError(f"unexpected token in protocol: {self._peek().text!r}")
        r = self._expect(TokenKind.RBRACE)
        span = SourceSpan(kw.span.file, kw.span.start, r.span.end)
        return ast.ProtocolDecl(
            span=span,
            name=name,
            implements=implements,
            state=state,
            structs=tuple(structs),
            uses=tuple(uses),
            sources=tuple(sources),
            operations=tuple(ops),
        )

    def _parse_state_decl(self) -> ast.StateDecl:
        kw = self._expect(TokenKind.KW, "state")
        self._expect(TokenKind.LBRACE)
        fields: list[ast.StateField] = []
        while not self._at(TokenKind.RBRACE):
            n = self._expect(TokenKind.IDENT)
            self._expect(TokenKind.COLON)
            ty = self._parse_type()
            init: Optional[ast.Expr] = None
            if self._at(TokenKind.ASSIGN):
                self._take()
                init = self._parse_expr()
            semi = self._expect(TokenKind.SEMI)
            span = SourceSpan(n.span.file, n.span.start, semi.span.end)
            fields.append(ast.StateField(span=span, name=n.text, type_=ty, init=init))
        r = self._expect(TokenKind.RBRACE)
        span = SourceSpan(kw.span.file, kw.span.start, r.span.end)
        return ast.StateDecl(span=span, fields=tuple(fields))

    def _parse_struct_decl(self) -> ast.StructDecl:
        kw = self._expect(TokenKind.KW, "struct")
        name_tok = self._expect(TokenKind.IDENT)
        self._expect(TokenKind.LBRACE)
        fields: list[ast.StructField] = []
        while not self._at(TokenKind.RBRACE):
            n = self._expect(TokenKind.IDENT)
            self._expect(TokenKind.COLON)
            ty = self._parse_type()
            init: Optional[ast.Expr] = None
            if self._at(TokenKind.ASSIGN):
                self._take()
                init = self._parse_expr()
            semi = self._expect(TokenKind.SEMI)
            span = SourceSpan(n.span.file, n.span.start, semi.span.end)
            fields.append(ast.StructField(span=span, name=n.text, type_=ty, init=init))
        r = self._expect(TokenKind.RBRACE)
        span = SourceSpan(kw.span.file, kw.span.start, r.span.end)
        return ast.StructDecl(span=span, name=name_tok.text, fields=tuple(fields))

    def _parse_source(self) -> ast.SourceDecl:
        kw = self._expect(TokenKind.KW, "source")
        name = self._expect(TokenKind.IDENT).text
        self._expect(TokenKind.COLON)
        ty = self._parse_type()
        self._expect(TokenKind.LBRACE)
        from_call: Optional[ast.ECall] = None
        at_expr: Optional[ast.Expr] = None
        trust: Optional[str] = None
        freshness: Optional[ast.Expr] = None
        decode_as: Optional[Type] = None
        while not self._at(TokenKind.RBRACE):
            if self._at(TokenKind.KW, "from"):
                self._take()
                e = self._parse_expr()
                if not isinstance(e, ast.ECall):
                    raise ParseError("source from 必须是函数调用表达式，例如 chain.Contract.fn(args)")
                from_call = e
                self._expect(TokenKind.SEMI)
                continue
            if self._at(TokenKind.KW, "at"):
                self._take()
                # accept optional 'block' ident
                if self._at(TokenKind.IDENT) and self._peek().text == "block":
                    self._take()
                at_expr = self._parse_expr()
                self._expect(TokenKind.SEMI)
                continue
            if self._at(TokenKind.KW, "trust"):
                self._take()
                # allow KW or IDENT
                if self._at(TokenKind.KW):
                    trust = self._take().text
                else:
                    trust = self._expect(TokenKind.IDENT).text
                self._expect(TokenKind.SEMI)
                continue
            if self._at(TokenKind.KW, "freshness"):
                self._take()
                if self._at(TokenKind.LE):
                    self._take()
                else:
                    raise ParseError("freshness 字段需要 `<=`")
                freshness = self._parse_expr()
                self._expect(TokenKind.SEMI)
                continue
            if self._at(TokenKind.KW, "decode"):
                self._take()
                self._expect(TokenKind.KW, "as")
                decode_as = self._parse_type()
                self._expect(TokenKind.SEMI)
                continue
            raise ParseError(f"unexpected token in source: {self._peek().text!r}")
        r = self._expect(TokenKind.RBRACE)
        span = SourceSpan(kw.span.file, kw.span.start, r.span.end)
        return ast.SourceDecl(
            span=span,
            name=name,
            type_=ty,
            from_call=from_call,
            at=at_expr,
            trust=trust,
            freshness=freshness,
            decode_as=decode_as,
        )

    def _parse_verify(self) -> ast.VerifyDecl:
        kw = self._expect(TokenKind.KW, "verify")
        target = self._expect(TokenKind.IDENT).text
        self._expect(TokenKind.LBRACE)
        props: list[ast.PropertyDecl] = []
        while not self._at(TokenKind.RBRACE):
            pkw = self._expect(TokenKind.KW, "property")
            name = self._expect(TokenKind.IDENT).text
            self._expect(TokenKind.COLON)
            e = self._parse_expr()
            semi = self._expect(TokenKind.SEMI)
            pspan = SourceSpan(pkw.span.file, pkw.span.start, semi.span.end)
            props.append(ast.PropertyDecl(span=pspan, name=name, expr=e))
        r = self._expect(TokenKind.RBRACE)
        span = SourceSpan(kw.span.file, kw.span.start, r.span.end)
        return ast.VerifyDecl(span=span, target=target, properties=tuple(props))

    # ------------------------------ blocks -----------------------------------

    def _parse_flow_block(self) -> list[ast.FlowLine]:
        self._expect(TokenKind.LBRACE)
        lines: list[ast.FlowLine] = []
        while not self._at(TokenKind.RBRACE):
            name_tok = self._expect(TokenKind.IDENT)
            self._expect(TokenKind.COLON)
            asset = self._expect(TokenKind.IDENT).text
            if self._at(TokenKind.KW, "from"):
                self._take()
                frm = self._parse_expr()
                self._expect(TokenKind.KW, "to")
                to = self._parse_expr()
                semi = self._expect(TokenKind.SEMI)
                span = SourceSpan(name_tok.span.file, name_tok.span.start, semi.span.end)
                lines.append(ast.FlowLine(span=span, name=name_tok.text, asset=asset, kind="transfer", frm=frm, to=to))
            elif self._at(TokenKind.KW, "minted"):
                self._take()
                self._expect(TokenKind.KW, "to")
                to = self._parse_expr()
                semi = self._expect(TokenKind.SEMI)
                span = SourceSpan(name_tok.span.file, name_tok.span.start, semi.span.end)
                lines.append(ast.FlowLine(span=span, name=name_tok.text, asset=asset, kind="minted", to=to))
            elif self._at(TokenKind.KW, "burned"):
                self._take()
                self._expect(TokenKind.KW, "from")
                frm = self._parse_expr()
                semi = self._expect(TokenKind.SEMI)
                span = SourceSpan(name_tok.span.file, name_tok.span.start, semi.span.end)
                lines.append(ast.FlowLine(span=span, name=name_tok.text, asset=asset, kind="burned", frm=frm))
            else:
                raise ParseError("invalid flow line, expected from/to or minted/burned")
        self._expect(TokenKind.RBRACE)
        return lines

    def _parse_block_stmts(self) -> list[ast.Stmt]:
        self._expect(TokenKind.LBRACE)
        out: list[ast.Stmt] = []
        while not self._at(TokenKind.RBRACE):
            out.append(self._parse_stmt())
        self._expect(TokenKind.RBRACE)
        return out

    def _parse_block_expr_single(self) -> ast.Expr:
        # block_expr is { expr (; expr)* }, MVP: take first expr, but allow semis.
        lb = self._expect(TokenKind.LBRACE)
        e = self._parse_expr()
        while self._at(TokenKind.SEMI):
            self._take()
            # allow trailing semis and ignore additional expressions for MVP
            if self._at(TokenKind.RBRACE):
                break
            _ = self._parse_expr()
        rb = self._expect(TokenKind.RBRACE)
        span = SourceSpan(lb.span.file, lb.span.start, rb.span.end)
        # preserve original expr span; caller uses expression span anyway
        return e

    # ------------------------------ stmts ------------------------------------

    def _parse_stmt(self) -> ast.Stmt:
        if self._at(TokenKind.KW, "let"):
            return self._parse_let()
        if self._at(TokenKind.KW, "if"):
            return self._parse_if_stmt()
        if self._at(TokenKind.KW, "return"):
            return self._parse_return()
        # assignment or expr;
        expr = self._parse_expr()
        if self._at(TokenKind.ASSIGN) or self._at(TokenKind.PLUS_ASSIGN) or self._at(TokenKind.MINUS_ASSIGN) or self._at(TokenKind.STAR_ASSIGN) or self._at(TokenKind.SLASH_ASSIGN):
            op = self._take().text
            val = self._parse_expr()
            semi = self._expect(TokenKind.SEMI)
            span = SourceSpan(expr.span.file, expr.span.start, semi.span.end)
            return ast.SAssign(span=span, target=expr, op=op, value=val)
        semi = self._expect(TokenKind.SEMI)
        span = SourceSpan(expr.span.file, expr.span.start, semi.span.end)
        return ast.SExpr(span=span, expr=expr)

    def _parse_let(self) -> ast.SLet:
        kw = self._expect(TokenKind.KW, "let")
        name = self._expect(TokenKind.IDENT).text
        ann: Optional[Type] = None
        if self._at(TokenKind.COLON):
            self._take()
            ann = self._parse_type()
        self._expect(TokenKind.ASSIGN)
        v = self._parse_expr()
        semi = self._expect(TokenKind.SEMI)
        span = SourceSpan(kw.span.file, kw.span.start, semi.span.end)
        return ast.SLet(span=span, name=name, ann=ann, value=v)

    def _parse_if_stmt(self) -> ast.SIf:
        kw = self._expect(TokenKind.KW, "if")
        cond = self._parse_expr()
        then = self._parse_block_stmts()
        els: Optional[list[ast.Stmt]] = None
        if self._at(TokenKind.KW, "else"):
            self._take()
            els = self._parse_block_stmts()
        span = SourceSpan(kw.span.file, kw.span.start, (els[-1].span.end if els else then[-1].span.end if then else cond.span.end))
        return ast.SIf(span=span, cond=cond, then=tuple(then), els=tuple(els) if els else None)

    def _parse_return(self) -> ast.SReturn:
        kw = self._expect(TokenKind.KW, "return")
        if self._at(TokenKind.SEMI):
            semi = self._take()
            span = SourceSpan(kw.span.file, kw.span.start, semi.span.end)
            return ast.SReturn(span=span, value=None)
        v = self._parse_expr()
        semi = self._expect(TokenKind.SEMI)
        span = SourceSpan(kw.span.file, kw.span.start, semi.span.end)
        return ast.SReturn(span=span, value=v)

    # ------------------------------ types ------------------------------------

    def _parse_type(self) -> Type:
        # fn type
        if self._at(TokenKind.KW, "fn"):
            self._take()
            self._expect(TokenKind.LPAREN)
            params: list[Type] = []
            if not self._at(TokenKind.RPAREN):
                params.append(self._parse_type())
                while self._at(TokenKind.COMMA):
                    self._take()
                    params.append(self._parse_type())
            self._expect(TokenKind.RPAREN)
            self._expect(TokenKind.ARROW)
            ret = self._parse_type()
            return Fn(tuple(params), ret)

        # tuple type (at least 2)
        if self._at(TokenKind.LPAREN):
            lp = self._take()
            items: list[Type] = [self._parse_type()]
            self._expect(TokenKind.COMMA)
            items.append(self._parse_type())
            while self._at(TokenKind.COMMA):
                self._take()
                items.append(self._parse_type())
            self._expect(TokenKind.RPAREN)
            return TupleT(tuple(items))

        # generic or simple
        name = self._expect(TokenKind.IDENT).text
        if self._at(TokenKind.LT):
            self._take()
            args: list[Type] = [self._parse_type()]
            while self._at(TokenKind.COMMA):
                self._take()
                args.append(self._parse_type())
            self._expect(TokenKind.GT)
            return Generic(name, tuple(args))
        return Prim(name)

    def _parse_params_until(self, closing: TokenKind) -> tuple[tuple[str, Type], ...]:
        params: list[tuple[str, Type]] = []
        if self._at(closing):
            return tuple()
        while True:
            # allow keywords as parameter names (e.g. event Transfer(from,to,value))
            if self._at(TokenKind.IDENT):
                n = self._take().text
            elif self._at(TokenKind.KW):
                n = self._take().text
            else:
                raise ParseError(f"expected parameter name, got {self._peek().kind.value}({self._peek().text})")
            self._expect(TokenKind.COLON)
            ty = self._parse_type()
            params.append((n, ty))
            if self._at(TokenKind.COMMA):
                self._take()
                continue
            break
        return tuple(params)

    # ------------------------------ exprs ------------------------------------

    def _parse_expr(self) -> ast.Expr:
        return self._parse_or()

    def _parse_or(self) -> ast.Expr:
        e = self._parse_and()
        while self._at(TokenKind.KW, "or"):
            op = self._take().text
            r = self._parse_and()
            e = ast.EBinary(span=self._merge(e.span, r.span), op=op, left=e, right=r)
        return e

    def _parse_and(self) -> ast.Expr:
        e = self._parse_eq()
        while self._at(TokenKind.KW, "and"):
            op = self._take().text
            r = self._parse_eq()
            e = ast.EBinary(span=self._merge(e.span, r.span), op=op, left=e, right=r)
        return e

    def _parse_eq(self) -> ast.Expr:
        e = self._parse_cmp()
        while self._at(TokenKind.EQ) or self._at(TokenKind.NEQ):
            op = self._take().text
            r = self._parse_cmp()
            e = ast.EBinary(span=self._merge(e.span, r.span), op=op, left=e, right=r)
        return e

    def _parse_cmp(self) -> ast.Expr:
        e = self._parse_add()
        while self._at(TokenKind.LE) or self._at(TokenKind.GE) or self._at(TokenKind.LT) or self._at(TokenKind.GT):
            op = self._take().text
            r = self._parse_add()
            e = ast.EBinary(span=self._merge(e.span, r.span), op=op, left=e, right=r)
        return e

    def _parse_add(self) -> ast.Expr:
        e = self._parse_mul()
        while self._at(TokenKind.PLUS) or self._at(TokenKind.MINUS):
            op = self._take().text
            r = self._parse_mul()
            e = ast.EBinary(span=self._merge(e.span, r.span), op=op, left=e, right=r)
        return e

    def _parse_mul(self) -> ast.Expr:
        e = self._parse_unary()
        while self._at(TokenKind.STAR) or self._at(TokenKind.SLASH):
            op = self._take().text
            r = self._parse_unary()
            e = ast.EBinary(span=self._merge(e.span, r.span), op=op, left=e, right=r)
        return e

    def _parse_unary(self) -> ast.Expr:
        if self._at(TokenKind.KW, "not") or self._at(TokenKind.MINUS):
            op_tok = self._take()
            op = op_tok.text
            e = self._parse_unary()
            return ast.EUnary(span=SourceSpan(op_tok.span.file, op_tok.span.start, e.span.end), op=op, expr=e)
        return self._parse_postfix()

    def _parse_postfix(self) -> ast.Expr:
        e = self._parse_primary()
        while True:
            if self._at(TokenKind.DOT):
                self._take()
                # allow keywords after dot (e.g. source.trust, event params named from/to)
                if self._at(TokenKind.IDENT):
                    part = self._take().text
                elif self._at(TokenKind.KW):
                    part = self._take().text
                else:
                    raise ParseError(f"expected identifier after '.', got {self._peek().kind.value}({self._peek().text})")
                if isinstance(e, ast.EDotted):
                    e = ast.EDotted(span=e.span, parts=e.parts + (part,))
                elif isinstance(e, ast.EIdent):
                    e = ast.EDotted(span=e.span, parts=(e.name, part))
                else:
                    # degrade to dotted expr with placeholder
                    e = ast.EDotted(span=e.span, parts=("<?>", part))
                continue
            if self._at(TokenKind.LPAREN):
                lp = self._take()
                args: list[ast.Expr] = []
                if not self._at(TokenKind.RPAREN):
                    args.append(self._parse_expr())
                    while self._at(TokenKind.COMMA):
                        self._take()
                        args.append(self._parse_expr())
                rp = self._expect(TokenKind.RPAREN)
                e = ast.ECall(span=SourceSpan(lp.span.file, e.span.start, rp.span.end), fn=e, args=tuple(args))
                continue
            if self._at(TokenKind.LBRACK):
                lb = self._take()
                idx = self._parse_expr()
                rb = self._expect(TokenKind.RBRACK)
                e = ast.EIndex(span=SourceSpan(lb.span.file, e.span.start, rb.span.end), base=e, index=idx)
                continue
            break
        return e

    def _parse_primary(self) -> ast.Expr:
        t = self._peek()
        if self._at(TokenKind.INT):
            tok = self._take()
            val = int(tok.text.replace("_", ""))
            return ast.ELitInt(span=tok.span, value=val)
        if self._at(TokenKind.DURATION):
            tok = self._take()
            secs = _duration_to_seconds(tok.text)
            return ast.ELitDuration(span=tok.span, seconds=secs, raw=tok.text)
        if self._at(TokenKind.DECIMAL):
            tok = self._take()
            return ast.ELitDecimal(span=tok.span, text=tok.text)
        if self._at(TokenKind.STRING):
            tok = self._take()
            return ast.ELitString(span=tok.span, value=tok.text)
        if self._at(TokenKind.KW, "true") or self._at(TokenKind.KW, "false"):
            tok = self._take()
            return ast.ELitBool(span=tok.span, value=(tok.kw == "true"))
        # treat some keywords as special identifiers in expressions
        if self._at(TokenKind.KW) and (self._peek().kw in {"caller", "self", "state"}):
            tok = self._take()
            return ast.EIdent(span=tok.span, name=tok.kw or tok.text)
        if self._at(TokenKind.IDENT):
            tok = self._take()
            return ast.EIdent(span=tok.span, name=tok.text)
        if self._at(TokenKind.LPAREN):
            lp = self._take()
            e = self._parse_expr()
            rp = self._expect(TokenKind.RPAREN)
            return e
        if self._at(TokenKind.LBRACK):
            return self._parse_list_lit()
        if self._at(TokenKind.KW, "if"):
            return self._parse_if_expr()
        raise ParseError(f"unexpected token in expression: {t.text!r}")

    def _parse_if_expr(self) -> ast.EIf:
        kw = self._expect(TokenKind.KW, "if")
        c = self._parse_expr()
        self._expect(TokenKind.KW, "then")
        t = self._parse_expr()
        self._expect(TokenKind.KW, "else")
        f = self._parse_expr()
        span = SourceSpan(kw.span.file, kw.span.start, f.span.end)
        return ast.EIf(span=span, cond=c, then=t, els=f)

    def _parse_list_lit(self) -> ast.EList:
        lb = self._expect(TokenKind.LBRACK)
        items: list[ast.Expr] = []
        if not self._at(TokenKind.RBRACK):
            items.append(self._parse_expr())
            while self._at(TokenKind.COMMA):
                self._take()
                items.append(self._parse_expr())
        rb = self._expect(TokenKind.RBRACK)
        span = SourceSpan(lb.span.file, lb.span.start, rb.span.end)
        return ast.EList(span=span, items=tuple(items))

    def _merge(self, a: SourceSpan, b: SourceSpan) -> SourceSpan:
        return SourceSpan(file=a.file, start=a.start, end=b.end)


def parse_text(text: str, file: str) -> ParseResult:
    diags = DiagBag()
    try:
        toks = Lexer(text, file).tokens()
    except LexerError as e:
        # best-effort: attach to start of file
        fake_span = SourceSpan(file=file, start=SourcePos(1, 1), end=SourcePos(1, 1))
        diags.add(Diagnostic("E1000", DiagLevel.ERROR, str(e), fake_span))
        return ParseResult(program=None, diags=diags)
    p = Parser(toks, diags)
    prog = p.parse_program(file)
    return ParseResult(program=prog, diags=diags)


def _duration_to_seconds(text: str) -> int:
    # Supports: ms, s, m, h, d, w
    t = text.replace("_", "")
    if t.endswith("ms"):
        n = int(t[:-2])
        # MVP: store as seconds rounding down
        return n // 1000
    unit = t[-1]
    n = int(t[:-1])
    mult = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}.get(unit)
    if mult is None:
        # fallback: treat as seconds
        return n
    return n * mult

