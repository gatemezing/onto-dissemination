"""Refuse anything but a read-only SPARQL query (design rule 8)."""
from __future__ import annotations

import re
from functools import lru_cache

from pyparsing import ParseResults
from rdflib.plugins.sparql.parser import parseQuery
from rdflib.plugins.sparql.parserutils import CompValue
from rdflib.term import URIRef, Variable

QUERY_FORMS = ("SelectQuery", "AskQuery", "ConstructQuery", "DescribeQuery")

# The tokens that may hold a '#' or a keyword that is not code: IRIs, strings and comments, as the
# SPARQL 1.1 grammar defines them (IRIREF [139], STRING_LITERAL* [156]-[159]). One alternation,
# scanned left to right, so a '#' inside an IRI is not a comment and a quote inside a comment is not
# a string.
_LEX = re.compile(
    r'(?P<iri><[^<>"{}|^`\\\x00-\x20]*>)'
    r'|(?P<str>"""(?:(?:"|"")?(?:[^"\\]|\\.))*"""'
    r"|'''(?:(?:'|'')?(?:[^'\\]|\\.))*'''"
    r'|"(?:[^"\\\n\r]|\\.)*"'
    r"|'(?:[^'\\\n\r]|\\.)*')"
    r"|(?P<comment>#[^\n\r]*)",
    re.S)
_TRAILING_VALUES = re.compile(r"[{}]|(?<![\w:?$])VALUES\b", re.I)


class NotReadOnly(ValueError):
    pass


def _strip(query: str) -> str:
    """The query without strings or comments, for the keyword checks. IRIs are kept whole."""
    def sub(m: re.Match) -> str:
        return m.group(0) if m.lastgroup == "iri" else '""' if m.lastgroup == "str" else ""
    return _LEX.sub(sub, query)


def _for_parser(query: str) -> str:
    """The query as rdflib can check it, with the same tokens.

    rdflib (7.6) finds the text of a SERVICE clause by searching the whole query again, and in that
    search a '#' inside an IRI or a string hides the rest of its line: a valid one-line query with
    PREFIX owl: <…owl#> before SERVICE fails to parse. Comments are dropped, and a line break follows
    every IRI or string that holds a '#'. Neither changes a token.
    """
    def sub(m: re.Match) -> str:
        if m.lastgroup == "comment":
            return ""
        return m.group(0) + ("\n" if "#" in m.group(0) else "")
    return _LEX.sub(sub, query)


@lru_cache(maxsize=64)
def _parse(query: str) -> ParseResults:
    try:
        return parseQuery(_for_parser(query))
    except Exception as e:  # rdflib raises pyparsing errors
        raise NotReadOnly(f"not a SPARQL 1.1 query this server can check: {str(e).splitlines()[0]}") from None


def _nodes(tree):
    """Every CompValue in a parse tree."""
    stack = [tree]
    while stack:
        n = stack.pop()
        if isinstance(n, CompValue):
            yield n
            stack.extend(dict.values(n))
        elif isinstance(n, (list, tuple, ParseResults)):
            stack.extend(n)


def _shown(term) -> str:
    if isinstance(term, URIRef):
        return f"<{term}>"
    if isinstance(term, Variable):
        return f"?{term}"
    if isinstance(term, CompValue) and term.name == "pname":
        return f"{dict.get(term, 'prefix') or ''}:{dict.get(term, 'localname') or ''}"
    return str(term)


def query_form(query: str) -> str:
    """'select', 'ask', 'construct' or 'describe'; raises NotReadOnly otherwise.

    SERVICE is read from the parse tree, not the text: only an IRI <repository:…> (a repository of the
    same GraphDB host) is allowed. A variable or a prefixed name is refused, since it could name any
    endpoint.
    """
    parsed = _parse(query)
    name = parsed[1].name
    if name not in QUERY_FORMS:
        raise NotReadOnly(f"only SELECT, ASK, CONSTRUCT and DESCRIBE are allowed, not {name}")
    for n in _nodes(parsed):
        if n.name == "ServiceGraphPattern":
            term = dict.get(n, "term")
            if not (isinstance(term, URIRef) and str(term).startswith("repository:")):
                raise NotReadOnly(f"SERVICE {_shown(term)} is refused: only SERVICE <repository:…> on the same host")
    return name.removesuffix("Query").lower()


def has_top_limit(query: str) -> bool:
    """Whether the outer query has a LIMIT (one in a subquery does not count)."""
    lo = dict.get(_parse(query)[1], "limitoffset")
    return lo is not None and dict.get(lo, "limit") is not None


def has_top_offset(query: str) -> bool:
    """Whether the outer query has an OFFSET (one in a subquery does not count)."""
    lo = dict.get(_parse(query)[1], "limitoffset")
    return lo is not None and dict.get(lo, "offset") is not None


def has_top_order(query: str) -> bool:
    """Whether the outer query has an ORDER BY, which pages need to be disjoint."""
    return dict.get(_parse(query)[1], "orderby") is not None


def with_limit(query: str, n: int, offset: int = 0) -> str | None:
    """The query with LIMIT n (and OFFSET offset, when above 0) added at its top level, or None when it has
    a LIMIT already, or an OFFSET when one is asked for.

    A trailing VALUES clause comes after the solution modifiers, so the clause goes before it.
    """
    if has_top_limit(query) or (offset and has_top_offset(query)):
        return None
    clause = f"LIMIT {n}" + (f" OFFSET {offset}" if offset else "")
    if dict.get(_parse(query)[1], "valuesClause") is None:
        return f"{query.rstrip()}\n{clause}"
    depth = 0
    for start, end in _code(query):
        for k in _TRAILING_VALUES.finditer(query, start, end):
            if k.group(0) == "{":
                depth += 1
            elif k.group(0) == "}":
                depth -= 1
            elif depth == 0:
                return f"{query[:k.start()].rstrip()}\n{clause}\n{query[k.start():]}"
    return None  # not found: send the query as it is rather than break it


def _code(query: str):
    """(start, end) of each stretch of the query outside IRIs, strings and comments."""
    pos = 0
    for m in _LEX.finditer(query):
        yield pos, m.start()
        pos = m.end()
    yield pos, len(query)
