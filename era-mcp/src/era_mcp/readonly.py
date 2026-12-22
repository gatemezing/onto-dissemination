"""Refuse anything but a read-only SPARQL query (design rule 8)."""
from __future__ import annotations

import re

from rdflib.plugins.sparql.parser import parseQuery

QUERY_FORMS = ("SelectQuery", "AskQuery", "ConstructQuery", "DescribeQuery")
_SERVICE = re.compile(r"\bSERVICE\s+(?:SILENT\s+)?(<[^>]*>|\?\w+|\$\w+|\w*:\w*)", re.IGNORECASE)
_COMMENT = re.compile(r"(?m)#[^\n]*$")
_STRING = re.compile(r'"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)*\'')


class NotReadOnly(ValueError):
    pass


def _strip(query: str) -> str:
    """The query without strings or comments, for the keyword checks."""
    out = _STRING.sub('""', query)
    return _COMMENT.sub("", out)


def query_form(query: str) -> str:
    """'select', 'ask', 'construct' or 'describe'; raises NotReadOnly otherwise."""
    try:
        parsed = parseQuery(query)
    except Exception as e:  # rdflib raises pyparsing errors
        raise NotReadOnly(f"not a SPARQL 1.1 query this server can check: {str(e).splitlines()[0]}") from None
    name = parsed[1].name
    if name not in QUERY_FORMS:
        raise NotReadOnly(f"only SELECT, ASK, CONSTRUCT and DESCRIBE are allowed, not {name}")
    for m in _SERVICE.finditer(_strip(query)):
        target = m.group(1)
        if not target.startswith("<repository:"):
            raise NotReadOnly(f"SERVICE {target} is refused: only SERVICE <repository:…> on the same host")
    return name.removesuffix("Query").lower()


def has_top_limit(query: str) -> bool:
    return re.search(r"\bLIMIT\s+\d+\s*(?:OFFSET\s+\d+\s*)?$", _strip(query).strip(), re.IGNORECASE) is not None
