"""C# outline: a brace-aware walk over tokens, no parser. It reads declarations, never statements, so it needs to
know where a declaration ends: at `;`, at the brace that closes its body, or at the `;` after `=>`.

Strings, comments and preprocessor lines are tokens or dropped before the walk, so a brace inside them cannot
shift a body. What it cannot see (a `#if` with braces in both branches) costs a member, never a wrong one elsewhere.
"""

from __future__ import annotations

import hashlib
import re
from bisect import bisect_right
from typing import NamedTuple

from seamline.domain.outline import Member, Outline, Param, TypeDecl

TOKEN = re.compile(
    r"(?P<skip>//[^\n]*|/\*.*?\*/|^[ \t]*#[^\n]*)"
    r'|(?P<s>\$*@\$*"(?:[^"]|"")*"|\$*""".*?"""|\$*"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\')'
    r"|(?P<n>\d[\w.]*)"
    r"|(?P<i>@?[A-Za-z_]\w*)"
    r"|(?P<o>=>|\?\?=?|[=!<>+\-*/%&|^]=|&&|\|\||::|[^\s\w])",
    re.S | re.M,
)
TYPE_KEYWORDS = frozenset({"class", "struct", "interface", "record", "enum"})
MODIFIERS = frozenset({
    "public", "private", "protected", "internal", "static", "abstract", "virtual", "override", "sealed", "readonly",
    "async", "extern", "new", "partial", "unsafe", "const", "volatile", "required", "file", "event", "implicit",
    "explicit",
})  # fmt: skip
PARAM_MODIFIERS = frozenset({"ref", "out", "in", "params", "scoped", "readonly"})
ACCESSORS = frozenset({"get", "set", "init", ";", "public", "private", "protected", "internal", "required"})
_KEYWORD_TEXT = (
    "abstract as base bool break byte case catch char checked class const continue decimal default delegate do "
    "double else enum event explicit extern false finally fixed float for foreach goto if implicit in int interface "
    "internal is lock long namespace new null object operator out override params private protected public readonly "
    "ref return sbyte sealed short sizeof stackalloc static string struct switch this throw true try typeof uint "
    "ulong unchecked unsafe ushort using virtual void volatile while var async await yield when where get set init "
    "value nameof record with and or not "
)
KEYWORDS = frozenset(_KEYWORD_TEXT.split())


class Tok(NamedTuple):
    kind: str  # s string, n number, i identifier or keyword, o operator or punctuation
    text: str
    line: int


def outline(text: str) -> Outline:
    toks = _lex(text)
    walker = _Walker(toks, _pairs(toks))
    walker.region(0, len(toks), None)
    return Outline(tuple(walker.types))


def _lex(text: str) -> list[Tok]:
    newlines = [i for i, char in enumerate(text) if char == "\n"]
    return [
        Tok(m.lastgroup or "o", m.group(0), bisect_right(newlines, m.start()) + 1)
        for m in TOKEN.finditer(text)
        if m.lastgroup != "skip"
    ]


def _pairs(toks: list[Tok]) -> dict[int, int]:
    """Index of every opening bracket -> index of the bracket that closes it. Unbalanced ones are left out."""
    closing = {")": "(", "]": "[", "}": "{"}
    stacks: dict[str, list[int]] = {"(": [], "[": [], "{": []}
    pairs: dict[int, int] = {}
    for index, tok in enumerate(toks):
        if tok.text in stacks:
            stacks[tok.text].append(index)
        elif tok.text in closing and stacks[closing[tok.text]]:
            pairs[stacks[closing[tok.text]].pop()] = index
    return pairs


class _Walker:
    def __init__(self, toks: list[Tok], pairs: dict[int, int]) -> None:
        self.toks = toks
        self.pairs = pairs
        self.types: list[TypeDecl] = []
        self.namespace = ""

    def region(self, start: int, stop: int, owner: str | None) -> list[Member]:
        """The declarations between start and stop; `owner` is the type whose body this is, None outside types."""
        members: list[Member] = []
        head = i = start
        while i < stop:
            text = self.toks[i].text
            if text in ("(", "[") and i in self.pairs:
                i = self.pairs[i] + 1
            elif text == "{" and self._assigns(head, i):  # an initializer or a lambda: part of the declaration
                i = self.pairs.get(i, stop) + 1
            elif text == "{" or (text == "=>" and not self._assigns(head, i)):
                end = self.pairs.get(i, stop) if text == "{" else self._statement_end(i, stop)
                members += self._declaration(self._top(head, i), (i + 1, end), owner)
                head = i = end + 1
            elif text in (";", "}"):
                members += self._declaration(self._top(head, i), None, owner) if text == ";" else []
                head = i = i + 1
            else:
                i += 1
        return members

    def _assigns(self, start: int, end: int) -> bool:
        return any(self.toks[i].text == "=" for i in self._top(start, end))

    def _statement_end(self, start: int, stop: int) -> int:
        i = start
        while i < stop and self.toks[i].text != ";":
            i = self.pairs[i] + 1 if i in self.pairs else i + 1
        return min(i, stop)

    def _top(self, start: int, end: int) -> list[int]:
        """Indices of a declaration head outside brackets, without leading attributes; a bracket's opening token
        stays as a marker for the group."""
        top: list[int] = []
        i = start
        while i < end:
            if self.toks[i].text == "[" and not top and i in self.pairs:
                i = self.pairs[i] + 1
                continue
            top.append(i)
            i = self.pairs[i] + 1 if self.toks[i].text in "([{" and i in self.pairs else i + 1
        return top

    def _declaration(self, top: list[int], body: tuple[int, int] | None, owner: str | None) -> list[Member]:
        texts = [self.toks[i].text for i in top]
        if not texts or texts[0] in ("using", "extern", "namespace", "delegate", "=", "global"):
            if texts and texts[0] == "namespace":
                self._namespace("".join(texts[1:]), body)
            return []
        keyword = next((i for i, t in enumerate(texts) if t in TYPE_KEYWORDS), None)
        if keyword is not None and "(" not in texts[:keyword]:
            self._type(top, keyword, body)
            return []
        if owner is None:
            return []
        return [self._member(top, texts, body, owner)]

    def _namespace(self, name: str, body: tuple[int, int] | None) -> None:
        """A block namespace holds its body; a file-scoped one (`namespace Shop;`) the rest of the file."""
        if body is None:
            self.namespace = name
            return
        outer, self.namespace = self.namespace, name if not self.namespace else f"{self.namespace}.{name}"
        self.region(body[0], body[1], None)
        self.namespace = outer

    def _type(self, top: list[int], keyword: int, body: tuple[int, int] | None) -> None:
        texts = [self.toks[i].text for i in top]
        at = keyword + 1 if texts[keyword + 1 : keyword + 2] not in (["struct"], ["class"]) else keyword + 2
        name = texts[at] if at < len(texts) else ""
        colon = next((i for i in range(at, len(texts)) if texts[i] == ":"), None)
        bases: tuple[str, ...] = ()
        if colon is not None:
            stop = next((i for i in range(colon, len(texts)) if texts[i] == "where"), len(texts))
            bases = tuple(_simple_name(part) for part in _split(texts[colon + 1 : stop]) if part)
        index = len(self.types)
        modifiers = frozenset(texts[:keyword]) & MODIFIERS
        kind = texts[keyword]
        line = self.toks[top[min(at, len(top) - 1)]].line
        self.types.append(TypeDecl(name, kind, bases, modifiers, line, namespace=self.namespace))
        if body and kind != "enum":
            members = tuple(self.region(body[0], body[1], name))
            self.types[index] = TypeDecl(name, kind, bases, modifiers, line, members, self.namespace)

    def _member(self, top: list[int], texts: list[str], body: tuple[int, int] | None, owner: str) -> Member:
        modifiers = frozenset(texts) & MODIFIERS
        call = self._call(top, texts)
        if call is not None:
            at, paren = call
            name = texts[at]
            only_modifiers = all(t in MODIFIERS for t in texts[:at])
            kind = "ctor" if name == owner and only_modifiers else "method"
            params = self._params(top[paren])
        else:
            assign = texts.index("=") if "=" in texts else len(texts)
            at = max((i for i in range(assign) if self.toks[top[i]].kind == "i"), default=0)
            name, kind, params = texts[at], "field" if body is None or "=" in texts else "property", ()
            if "this" in texts[:assign] and at + 1 < len(texts) and texts[at + 1] == "[":
                name = "this"
        line = self.toks[top[at]].line
        if body is None or kind == "field":
            return Member(name, kind, modifiers, params, line)
        return self._with_body(Member(name, kind, modifiers, params, line), body)

    def _call(self, top: list[int], texts: list[str]) -> tuple[int, int] | None:
        """(index of the name, index of its parameter list) in `top`, or None for a property or field. A tuple
        return type is a group too, so the list is the first group after a name that is not a modifier."""
        for paren, text in enumerate(texts):
            at = _before_generics(texts, paren - 1) if text == "(" and paren > 0 else -1
            if at >= 0 and self.toks[top[at]].kind == "i" and texts[at] not in MODIFIERS:
                return at, paren
        return None

    def _params(self, open_index: int) -> tuple[Param, ...]:
        close = self.pairs.get(open_index, open_index)
        params = []
        for raw in _split_toks(self.toks[open_index + 1 : close]):
            param = _param(raw)
            if param is not None:
                params.append(param)
        return tuple(params)

    def _with_body(self, member: Member, body: tuple[int, int]) -> Member:
        toks = self.toks[body[0] : body[1]]
        if not toks or all(t.text in ACCESSORS for t in toks):
            return member
        exact = " ".join(t.text for t in toks)
        shape = " ".join(_shape(t) for t in toks)
        return Member(
            member.name, member.kind, member.modifiers, member.params, member.line, len(toks), _hash(exact),
            _hash(shape),
        )  # fmt: skip


def _before_generics(texts: list[str], at: int) -> int:
    """Index of the name in front of `Name<T>`, or `at` itself when no generic arguments close there."""
    if texts[at] != ">":
        return at
    depth = 0
    while at > 0:
        depth += {">": 1, "<": -1}.get(texts[at], 0)
        if depth == 0:
            break
        at -= 1
    return at - 1


def _param(toks: list[Tok]) -> Param | None:
    """`[NotNull] this IShippingService? shipping = null` -> Param("IShippingService?", "shipping", True)."""
    while toks and toks[0].text == "[":
        toks = toks[next((i for i, t in enumerate(toks) if t.text == "]"), len(toks) - 1) + 1 :]
    receiver = bool(toks) and toks[0].text == "this"
    words = [t for t in toks if t.text not in PARAM_MODIFIERS and t.text != "this"]
    texts = [t.text for t in words]
    if "=" in texts:
        words = words[: texts.index("=")]
    return Param(_joined(words[:-1]), words[-1].text, receiver) if len(words) >= 2 else None


def _shape(tok: Tok) -> str:
    if tok.kind == "i" and tok.text not in KEYWORDS:
        return "$I"
    return {"s": "$S", "n": "$N"}.get(tok.kind, tok.text)


def _hash(text: str) -> str:
    return hashlib.blake2b(text.encode(), digest_size=8).hexdigest()


def _split(texts: list[str]) -> list[list[str]]:
    """Comma-separated parts outside angle brackets and groups."""
    parts: list[list[str]] = [[]]
    depth = 0
    for text in texts:
        depth += {"<": 1, ">": -1, "(": 1, ")": -1}.get(text, 0)
        if text == "," and depth == 0:
            parts.append([])
        else:
            parts[-1].append(text)
    return parts


def _split_toks(toks: list[Tok]) -> list[list[Tok]]:
    parts: list[list[Tok]] = [[]]
    depth = 0
    for tok in toks:
        depth += {"<": 1, ">": -1, "(": 1, ")": -1, "[": 1, "]": -1, "{": 1, "}": -1}.get(tok.text, 0)
        if tok.text == "," and depth == 0:
            parts.append([])
        else:
            parts[-1].append(tok)
    return [part for part in parts if part]


def _simple_name(texts: list[str]) -> str:
    """`Shop.Base<Order>` -> `Base`, `Base(X)` (a record's base) -> `Base`."""
    head = []
    for text in texts:
        if text in ("<", "("):
            break
        head.append(text)
    return "".join(head).rsplit(".", 1)[-1].removeprefix("global::")


def _joined(toks: list[Tok]) -> str:
    out = ""
    for previous, tok in zip([None, *toks], toks, strict=False):
        word = previous is not None and previous.kind == "i" and tok.kind == "i"
        out += (" " if word else "") + tok.text
    return out
