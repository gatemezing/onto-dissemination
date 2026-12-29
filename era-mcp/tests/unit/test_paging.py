"""Paging a SELECT with cursors (design rule 6), on a mocked endpoint that honours LIMIT and OFFSET."""
import json
import re
from urllib.parse import parse_qs

import httpx

from era_mcp import paging
from era_mcp.config import Settings
from era_mcp.readonly import with_limit
from era_mcp.server import build
from era_mcp.sparql import Client

ROWS = [f"http://example.org/x/{i:04d}" for i in range(450)]
ORDERED = "SELECT ?x WHERE { ?x a ?c } ORDER BY ?x"
TAIL = re.compile(r"\nLIMIT (\d+)(?: OFFSET (\d+))?\s*$")


def server_for(rows=ROWS, settings=None, sent=None):
    def handler(request):
        q = parse_qs(request.content.decode())["query"][0]
        if sent is not None:
            sent.append(q)
        m = TAIL.search(q)
        limit, offset = (int(m.group(1)), int(m.group(2) or 0)) if m else (len(rows), 0)
        bindings = [{"x": {"type": "uri", "value": v}} for v in rows[offset:offset + limit]]
        return httpx.Response(200, json={"head": {"vars": ["x"]}, "results": {"bindings": bindings}})

    settings = settings or Settings()
    return build(settings, Client(settings, transport=httpx.MockTransport(handler), environ={}))


def result(res):
    sc = getattr(res, "structured_content", None) or getattr(res, "structuredContent", None)
    d = sc if sc is not None else json.loads(res.content[0].text)
    return d.get("result", d)


async def call(s, **args):
    return result(await s.call_tool("sparql", {"repository": "rinf-plus", **args}))


async def test_pages_through_450_rows():
    sent = []
    s = server_for(sent=sent)
    seen, sizes, cursor = [], [], None
    for _ in range(5):
        args = {"query": ORDERED, "max_rows": 200, **({"cursor": cursor} if cursor else {})}
        d = await call(s, **args)
        seen += [r["x"] for r in d["rows"]]
        sizes.append(d["row_count"])
        cursor = d["next_cursor"]
        if cursor is None:
            break
    assert sizes == [200, 200, 50]
    assert seen == ROWS  # every row once, in order
    pages = [q for q in sent if q.startswith(ORDERED)]  # the others ask for the ontology version
    assert [q[len(ORDERED):] for q in pages] == ["\nLIMIT 201", "\nLIMIT 201 OFFSET 200", "\nLIMIT 201 OFFSET 400"]


async def test_the_cursor_keeps_the_page_size():
    s = server_for()
    first = await call(s, query=ORDERED, max_rows=100)
    second = await call(s, query=ORDERED, max_rows=7, cursor=first["next_cursor"])
    assert second["row_count"] == 100 and second["rows"][0]["x"] == ROWS[100]


async def test_a_short_answer_has_no_next_page():
    d = await call(server_for(rows=ROWS[:12]), query=ORDERED, max_rows=200)
    assert d["row_count"] == 12 and d["next_cursor"] is None and not d["truncated"]


async def test_a_cursor_for_another_query_is_refused():
    s = server_for()
    first = await call(s, query=ORDERED, max_rows=50)
    d = await call(s, query=ORDERED.replace("?c", "?k"), cursor=first["next_cursor"])
    assert d["gap"] == "bad_request" and "another query" in d["message"]
    d = await call(s, query=ORDERED, env="uat", cursor=first["next_cursor"])
    assert d["gap"] == "bad_request"


async def test_a_made_up_cursor_is_refused():
    s = server_for()
    for bad in ("not-a-cursor", "e30", paging.encode("prod", "rinf-plus", ORDERED, 0, 50),
                paging.encode("prod", "rinf-plus", ORDERED, 10, 10**6)):
        d = await call(s, query=ORDERED, cursor=bad)
        assert d["gap"] == "bad_request", bad


async def test_no_order_by_says_pages_may_overlap():
    d = await call(server_for(), query="SELECT ?x WHERE { ?x a ?c }", max_rows=100)
    assert d["next_cursor"] and any("ORDER BY" in n for n in d["notes"])


async def test_a_query_with_its_own_limit_or_offset_has_no_cursor():
    s = server_for()
    d = await call(s, query=ORDERED + " LIMIT 300", max_rows=100)
    assert "next_cursor" not in d and d["truncated"] and any("no cursor" in n for n in d["notes"])
    d = await call(s, query=ORDERED + " OFFSET 10", max_rows=100)
    assert d.get("next_cursor") is None and any("no cursor" in n for n in d["notes"])


async def test_a_page_cut_by_bytes_continues_after_its_last_row():
    s = server_for(settings=Settings(max_bytes=3000))
    d = await call(s, query=ORDERED, max_rows=200)
    kept = d["row_count"]
    assert d["truncated"] and 0 < kept < 200
    assert paging.decode(d["next_cursor"], "prod", "rinf-plus", ORDERED) == (kept, 200)
    nxt = await call(s, query=ORDERED, cursor=d["next_cursor"])
    assert nxt["rows"][0]["x"] == ROWS[kept]


def test_offset_goes_before_a_trailing_values():
    q = "SELECT ?x WHERE { ?x a ?c } VALUES ?c { <http://example.org/C> }"
    out = with_limit(q, 51, offset=50)
    assert "LIMIT 51 OFFSET 50\nVALUES ?c" in out
    assert with_limit("SELECT ?x WHERE { ?x a ?c } OFFSET 3", 10, offset=5) is None
