"""Cursors for paging through a SELECT answer (design rule 6).

A cursor is the offset of the next page and the page size, tied to the query, repository and environment
it came from: sent with any other query it is refused. It is not signed, since it grants nothing a client
could not ask for itself with its own OFFSET; it only saves the client from writing one. Each page runs
the query again with LIMIT and OFFSET, so a page far in costs GraphDB the rows before it.
"""
from __future__ import annotations

import base64
import hashlib
import json

VERSION = 1
MAX_PAGE = 5000
MAX_OFFSET = 1_000_000


def _key(env: str, repository: str, query: str) -> str:
    return hashlib.sha256("\x00".join((env, repository, query)).encode("utf-8")).hexdigest()[:16]


def encode(env: str, repository: str, query: str, offset: int, page: int) -> str:
    raw = json.dumps({"v": VERSION, "k": _key(env, repository, query), "o": offset, "n": page},
                     separators=(",", ":")).encode("ascii")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode(cursor: str, env: str, repository: str, query: str) -> tuple[int, int]:
    """The offset and page size a cursor holds; ValueError when it is not one for this query."""
    try:
        data = json.loads(base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)))
    except (ValueError, TypeError):
        raise ValueError("not a cursor this server gave: send next_cursor as it came") from None
    if not isinstance(data, dict) or data.get("v") != VERSION:
        raise ValueError("not a cursor this server gave: send next_cursor as it came")
    if data.get("k") != _key(env, repository, query):
        raise ValueError("this cursor is for another query, repository or environment: send it with the "
                         "query it came with, unchanged")
    offset, page = data.get("o"), data.get("n")
    if not (isinstance(offset, int) and isinstance(page, int) and 0 < offset <= MAX_OFFSET
            and 0 < page <= MAX_PAGE) or isinstance(offset, bool) or isinstance(page, bool):
        raise ValueError("not a cursor this server gave: send next_cursor as it came")
    return offset, page
