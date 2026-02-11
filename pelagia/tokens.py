from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from .diagnostics import SourcePos, SourceSpan


class TokenKind(str, Enum):
    IDENT = "IDENT"
    INT = "INT"
    DECIMAL = "DECIMAL"
    DURATION = "DURATION"
    STRING = "STRING"

    LBRACE = "{"
    RBRACE = "}"
    LPAREN = "("
    RPAREN = ")"
    LBRACK = "["
    RBRACK = "]"
    LT = "<"
    GT = ">"
    COMMA = ","
    COLON = ":"
    SEMI = ";"
    DOT = "."

    ARROW = "->"
    ASSIGN = "="
    PLUS_ASSIGN = "+="
    MINUS_ASSIGN = "-="
    STAR_ASSIGN = "*="
    SLASH_ASSIGN = "/="
    PLUS = "+"
    MINUS = "-"
    STAR = "*"
    SLASH = "/"

    EQ = "=="
    NEQ = "!="
    LE = "<="
    GE = ">="

    KW = "KW"
    EOF = "EOF"


@dataclass(frozen=True)
class Token:
    kind: TokenKind
    text: str
    span: SourceSpan
    kw: str | None = None


KEYWORDS = {
    # top-level / blocks
    "import",
    "chain",
    "address",
    "model",
    "protocol",
    "implements",
    "interface",
    "adapter",
    "composition",
    "mode",
    "use",
    "as",
    "onchain",
    "contract",
    "on",
    "at",
    "abi",
    "view",
    "fn",
    "event",
    "source",
    "from",
    "decode",
    "trust",
    "freshness",
    "with",
    "proof",
    "verify",
    "against",
    "property",
    "stream",
    "filter",
    "window",
    "derive",
    "state",
    "struct",
    "operation",
    "atomic",
    "caller",
    "require",
    "transition",
    "flow",
    "ensure",
    "emit",
    "to",
    "minted",
    "burned",
    "process",
    "per",
    "pure",
    "governance",
    "mechanism",
    "adjustable",
    "precheck",
    "governance_invariant",
    "upgrade_policy",
    "capability",
    "bind",
    "map",
    "step",
    "compensate",
    "scenario",
    "for",
    "initial_state",
    "events",
    "assert",
    "replay",
    "blocks",
    "inject",
    "risk_topology",
    "protocols",
    "edge",
    "label",
    "cascade",
    "output",
    "dependency_graph",
    "kind",
    "risk_firewall",
    "collateral",
    "entity",
    "relation",
    "constraint",
    "invariant",
    "exposure",
    "trigger",
    "propagation",
    "impact",
    "severity",
    "sensitivity",
    # statements / expr
    "let",
    "if",
    "then",
    "else",
    "and",
    "or",
    "not",
    "forall",
    "exists",
    "return",
    "pause",
    "allow",
    "satisfies",
    "after",
    "true",
    "false",
    # misc
    "chain_id",
    "finality",
    "rpc",
}


def _span(file: str, start: SourcePos, end: SourcePos) -> SourceSpan:
    return SourceSpan(file=file, start=start, end=end)


class LexerError(Exception):
    pass


class Lexer:
    def __init__(self, text: str, file: str) -> None:
        self.text = text
        self.file = file
        self.i = 0
        self.line = 1
        self.col = 1

    def _peek(self, n: int = 0) -> str:
        j = self.i + n
        if j >= len(self.text):
            return ""
        return self.text[j]

    def _adv(self) -> str:
        ch = self._peek()
        if ch == "":
            return ""
        self.i += 1
        if ch == "\n":
            self.line += 1
            self.col = 1
        else:
            self.col += 1
        return ch

    def _pos(self) -> SourcePos:
        return SourcePos(self.line, self.col)

    def tokens(self) -> list[Token]:
        out: list[Token] = []
        while True:
            tok = self._next()
            out.append(tok)
            if tok.kind == TokenKind.EOF:
                break
        return out

    def _next(self) -> Token:
        # skip whitespace + comments
        while True:
            ch = self._peek()
            if ch in (" ", "\t", "\r", "\n"):
                self._adv()
                continue
            if ch == "/" and self._peek(1) == "/":
                while self._peek() not in ("", "\n"):
                    self._adv()
                continue
            if ch == "/" and self._peek(1) == "*":
                self._adv()
                self._adv()
                while True:
                    if self._peek() == "" :
                        raise LexerError("Unterminated block comment")
                    if self._peek() == "*" and self._peek(1) == "/":
                        self._adv(); self._adv()
                        break
                    self._adv()
                continue
            break

        start = self._pos()
        ch = self._peek()
        if ch == "":
            return Token(TokenKind.EOF, "", _span(self.file, start, start))

        # multi-char operators
        two = ch + self._peek(1)
        if two in ("->", "==", "!=", "<=", ">=", "+=", "-=", "*=", "/="):
            self._adv(); self._adv()
            kind = {
                "->": TokenKind.ARROW,
                "==": TokenKind.EQ,
                "!=": TokenKind.NEQ,
                "<=": TokenKind.LE,
                ">=": TokenKind.GE,
                "+=": TokenKind.PLUS_ASSIGN,
                "-=": TokenKind.MINUS_ASSIGN,
                "*=": TokenKind.STAR_ASSIGN,
                "/=": TokenKind.SLASH_ASSIGN,
            }[two]
            end = self._pos()
            return Token(kind, two, _span(self.file, start, end))

        # single-char punctuation/operators
        singles = {
            "{": TokenKind.LBRACE,
            "}": TokenKind.RBRACE,
            "(": TokenKind.LPAREN,
            ")": TokenKind.RPAREN,
            "[": TokenKind.LBRACK,
            "]": TokenKind.RBRACK,
            "<": TokenKind.LT,
            ">": TokenKind.GT,
            ",": TokenKind.COMMA,
            ":": TokenKind.COLON,
            ";": TokenKind.SEMI,
            ".": TokenKind.DOT,
            "=": TokenKind.ASSIGN,
            "+": TokenKind.PLUS,
            "-": TokenKind.MINUS,
            "*": TokenKind.STAR,
            "/": TokenKind.SLASH,
        }
        if ch in singles:
            self._adv()
            end = self._pos()
            return Token(singles[ch], ch, _span(self.file, start, end))

        # string
        if ch == '"':
            self._adv()
            s = []
            while True:
                c = self._peek()
                if c == "":
                    raise LexerError("Unterminated string literal")
                if c == '"':
                    self._adv()
                    break
                if c == "\\":
                    self._adv()
                    esc = self._peek()
                    if esc == "":
                        raise LexerError("Unterminated escape")
                    self._adv()
                    mapping = {"n": "\n", "t": "\t", '"': '"', "\\": "\\"}
                    s.append(mapping.get(esc, esc))
                else:
                    s.append(self._adv())
            end = self._pos()
            return Token(TokenKind.STRING, "".join(s), _span(self.file, start, end))

        # number (int/decimal)
        if ch.isdigit():
            buf = [self._adv()]
            while self._peek().isdigit() or self._peek() == "_":
                buf.append(self._adv())
            # duration suffix (no whitespace), e.g. 20s, 5m, 1h, 2d, 3w, 100ms
            if self._peek().isalpha():
                # read unit: ms or single-letter
                unit = []
                # allow 'ms'
                if self._peek() == "m" and self._peek(1) == "s":
                    unit.append(self._adv()); unit.append(self._adv())
                else:
                    unit.append(self._adv())
                text = "".join(buf) + "".join(unit)
                end = self._pos()
                return Token(TokenKind.DURATION, text, _span(self.file, start, end))
            if self._peek() == "." and self._peek(1).isdigit():
                buf.append(self._adv())
                while self._peek().isdigit() or self._peek() == "_":
                    buf.append(self._adv())
                end = self._pos()
                return Token(TokenKind.DECIMAL, "".join(buf), _span(self.file, start, end))
            end = self._pos()
            return Token(TokenKind.INT, "".join(buf), _span(self.file, start, end))

        # ident / keyword
        if ch.isalpha() or ch == "_":
            buf = [self._adv()]
            while True:
                c = self._peek()
                if c.isalnum() or c == "_":
                    buf.append(self._adv())
                else:
                    break
            text = "".join(buf)
            end = self._pos()
            if text in KEYWORDS:
                return Token(TokenKind.KW, text, _span(self.file, start, end), kw=text)
            return Token(TokenKind.IDENT, text, _span(self.file, start, end))

        raise LexerError(f"Unexpected character: {ch!r} at {self.file}:{start.line}:{start.col}")

