"""Answers capped by size, LIMITs on every query form, the retry rule and the call's deadline (no network)."""
import asyncio
import json
import time
from urllib.parse import parse_qs

import httpx
import pytest
import rdflib

from era_mcp import sparql
from era_mcp.config import Settings
from era_mcp.sparql import Client, EndpointError, complete_bindings, complete_statements

CHUNK = 8192


def sent_query(request: httpx.Request) -> str:
    return parse_qs(request.content.decode())["query"][0]


class Endless:
    """A streamed answer of `chunks` pieces of CHUNK bytes that counts how many were read."""

    def __init__(self, head: bytes, piece: bytes, chunks: int = 2000):
        self.head, self.piece, self.chunks, self.read = head, piece, chunks, 0

    async def __aiter__(self):
        yield self.head
        self.read += 1
        for _ in range(self.chunks):
            self.read += 1
            yield self.piece


def json_rows(n_per_chunk: int = 40) -> tuple[bytes, bytes]:
    row = json.dumps({"x": {"type": "literal", "value": "é" * 40}, "n": {"type": "literal", "value": "1"}})
    head = b'{ "head" : { "vars" : [ "x", "n" ] }, "results" : { "bindings" : [ '
    piece = ((row + ", ") * n_per_chunk).encode()
    return head, piece


def transport_for(body, seen=None, status=200, content_type="application/sparql-results+json"):
    def handler(request):
        if seen is not None:
            seen.append(request)
        return httpx.Response(status, content=body, headers={"content-type": content_type})
    return httpx.MockTransport(handler)


# ------------------------------------------------------------ the byte cap

async def test_large_select_stops_at_the_cap_and_keeps_complete_rows():
    head, piece = json_rows()
    stream = Endless(head, piece)
    c = Client(Settings(max_bytes=50_000), transport=transport_for(stream))
    a = await c.query("prod", "rinf-plus", "SELECT ?x ?n WHERE { ?x ?p ?n }", max_rows=5000)
    assert a.truncated and a.columns == ["x", "n"]
    assert 0 < len(a.rows) < 5000
    assert all(r["x"] == "é" * 40 and r["n"] == "1" for r in a.rows)  # no half row
    assert a.provenance["bytes_read"] == 50_000 and a.provenance["max_bytes"] == 50_000
    assert stream.read <= 50_000 // len(piece) + 3  # it stopped reading, not read it all and cut it
    assert "ERA_MAX_BYTES" in a.notes[0] and a.as_dict()["notes"] == a.notes


async def test_small_select_is_unchanged():
    body = json.dumps({"head": {"vars": ["x"]}, "results": {"bindings": [
        {"x": {"type": "literal", "value": str(i)}} for i in range(3)]}}).encode()
    c = Client(Settings(max_bytes=50_000), transport=transport_for(body))
    a = await c.query("prod", "rinf-plus", "SELECT ?x WHERE { ?x ?p ?o }", max_rows=10)
    assert not a.truncated and [r["x"] for r in a.rows] == ["0", "1", "2"] and not a.notes
    assert "notes" not in a.as_dict()


async def test_answer_exactly_at_the_cap_is_not_cut():
    body = json.dumps({"head": {"vars": ["x"]}, "results": {"bindings": []}}).encode()
    c = Client(Settings(max_bytes=len(body)), transport=transport_for(body))
    a = await c.query("prod", "rinf-plus", "SELECT ?x WHERE { ?x ?p ?o }")
    assert not a.truncated and a.rows == []


async def test_ask_past_the_cap_is_an_error_not_a_guess():
    c = Client(Settings(max_bytes=5), transport=transport_for(b'{"head": {}, "boolean": true}'))
    with pytest.raises(EndpointError) as e:
        await c.query("prod", "rinf-plus", "ASK { ?s ?p ?o }")
    assert e.value.kind == "error" and "ERA_MAX_BYTES" in str(e.value)


def test_complete_bindings_drops_the_row_the_cut_fell_in():
    raw = ('{"head":{"vars":["x"]},"results":{"bindings":[{"x":{"type":"literal","value":"a \\"q\\" b"}},'
           '{"x":{"type":"literal","value":"Köln Hbf"}},{"x":{"type":"literal","value":"Mü').encode()
    raw = raw[:-1]  # and in the middle of the ü's two bytes
    columns, rows = complete_bindings(raw)
    assert columns == ["x"] and [r["x"]["value"] for r in rows] == ['a "q" b', "Köln Hbf"]


def test_complete_bindings_with_nothing_complete():
    assert complete_bindings(b'{"head":{"vars":["x"]},"results":{"bindings":[{"x":{"ty') == (["x"], [])
    assert complete_bindings(b'{"head":{"va') == ([], [])


# ------------------------------------------------------------ CONSTRUCT and DESCRIBE

TURTLE_STATEMENT = ('<http://ex.org/s{i}> <http://www.w3.org/2000/01/rdf-schema#comment> """Line one .\n\n'
                    'A blank line above, a quote " and two "" here .\n#not a comment\n<not an IRI> . """@en ;\n'
                    '    <http://ex.org/p> "short . "^^<http://www.w3.org/2001/XMLSchema#string>, 1.5, ex:a.b .\n\n')


def turtle(n: int) -> str:
    return "@prefix ex: <http://ex.org/> .\n\n" + "".join(TURTLE_STATEMENT.format(i=i) for i in range(n))


async def test_construct_without_limit_is_sent_with_one_and_says_so():
    seen = []
    c = Client(Settings(), transport=transport_for(turtle(2).encode(), seen, content_type="text/turtle"))
    a = await c.query("prod", "ERA-Onto", "CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }", max_rows=50)
    assert sent_query(seen[0]).rstrip().endswith("LIMIT 50")
    assert a.provenance["limit_added"] and not a.truncated
    assert any("LIMIT 50 was added" in n for n in a.notes)
    assert len(rdflib.Graph().parse(data=a.text, format="turtle")) == 8  # 4 triples a statement


async def test_describe_without_limit_is_sent_with_one():
    seen = []
    c = Client(Settings(), transport=transport_for(turtle(1).encode(), seen, content_type="text/turtle"))
    await c.query("prod", "ERA-Onto", "DESCRIBE <http://data.europa.eu/949/Track>")
    assert sent_query(seen[0]).rstrip().endswith("LIMIT 200")


async def test_construct_with_its_own_limit_is_left_alone():
    seen = []
    c = Client(Settings(), transport=transport_for(turtle(1).encode(), seen, content_type="text/turtle"))
    q = "CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o } LIMIT 7"
    a = await c.query("prod", "ERA-Onto", q)
    assert sent_query(seen[0]) == q and not a.provenance["limit_added"] and not a.notes


async def test_construct_cut_ends_at_the_last_complete_statement():
    doc = turtle(40)
    cap = 20 * 200  # max_rows=20, at 200 bytes a row, below ERA_MAX_BYTES
    assert len(doc.encode()) > cap
    c = Client(Settings(), transport=transport_for(doc.encode(), content_type="text/turtle"))
    a = await c.query("prod", "ERA-Onto", "CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o } LIMIT 999", max_rows=20)
    assert a.truncated and a.provenance["bytes_read"] == cap and len(a.text.encode()) <= cap + 1
    g = rdflib.Graph().parse(data=a.text, format="turtle")  # valid Turtle, every statement whole
    subjects = {str(s) for s in g.subjects()}
    assert len(g) == 4 * len(subjects) and 0 < len(subjects) < 40
    assert "cut after its last complete statement" in a.notes[0]


def test_complete_statements_never_ends_inside_a_long_string():
    one = TURTLE_STATEMENT.format(i=0)
    doc = "@prefix ex: <http://ex.org/> .\n" + one
    # every cut inside the statement goes back to the prefix line; a cut after it keeps it whole
    for k in range(1, len(one) - 1):
        assert complete_statements(doc[:len(doc) - len(one) + k]) == "@prefix ex: <http://ex.org/> .\n"
    assert complete_statements(doc + "<http://ex.org/t>") == doc[:doc.rindex(".") + 1] + "\n"


def test_complete_statements_reads_long_strings_by_the_grammar():
    first = '<http://ex.org/s> <http://ex.org/p> """a \\""" . <x> . "" b""" .'
    kept = complete_statements(first + '\n<http://ex.org/t')
    assert kept == first + "\n"
    (literal,) = rdflib.Graph().parse(data=kept, format="turtle").objects()
    assert str(literal) == 'a """ . <x> . "" b'
    assert complete_statements('<http://ex.org/s> <http://ex.org/p> "no end . \n') == ""


# ------------------------------------------------------------ retries and the deadline

def failing_then_ok(first, seen, delay=0.0):
    ok = json.dumps({"head": {"vars": ["x"]}, "results": {"bindings": []}}).encode()

    async def handler(request):
        seen.append(time.monotonic())
        if len(seen) == 1:
            if delay:
                await asyncio.sleep(delay)
            if isinstance(first, Exception):
                raise first
            return httpx.Response(first, content=b"busy")
        return httpx.Response(200, content=ok, headers={"content-type": "application/sparql-results+json"})
    return httpx.MockTransport(handler)


async def test_read_timeout_is_not_retried():
    seen = []
    c = Client(Settings(), transport=failing_then_ok(httpx.ReadTimeout("slow"), seen))
    with pytest.raises(EndpointError) as e:
        await c.query("prod", "rinf-plus", "SELECT ?x WHERE { ?x ?p ?o }")
    assert e.value.kind == "timeout" and "ERA_TIMEOUT_S" in str(e.value) and len(seen) == 1


async def test_connection_error_is_retried_once():
    seen = []
    c = Client(Settings(), transport=failing_then_ok(httpx.ConnectError("refused"), seen))
    a = await c.query("prod", "rinf-plus", "SELECT ?x WHERE { ?x ?p ?o }")
    assert len(seen) == 2 and a.rows == []


@pytest.mark.parametrize("status", [502, 503, 504])
async def test_quick_gateway_error_is_retried_once(status):
    seen = []
    c = Client(Settings(), transport=failing_then_ok(status, seen))
    a = await c.query("prod", "rinf-plus", "SELECT ?x WHERE { ?x ?p ?o }")
    assert len(seen) == 2 and not a.truncated


async def test_slow_503_is_not_retried(monkeypatch):
    monkeypatch.setattr(sparql, "RETRY_WITHIN_S", 0.05)
    seen = []
    c = Client(Settings(), transport=failing_then_ok(503, seen, delay=0.1))
    with pytest.raises(EndpointError) as e:
        await c.query("prod", "rinf-plus", "SELECT ?x WHERE { ?x ?p ?o }")
    assert e.value.status == 503 and len(seen) == 1


async def test_500_is_not_retried():
    seen = []
    c = Client(Settings(), transport=failing_then_ok(500, seen))
    with pytest.raises(EndpointError):
        await c.query("prod", "rinf-plus", "SELECT ?x WHERE { ?x ?p ?o }")
    assert len(seen) == 1


async def test_deadline_ends_a_slow_call():
    seen = []
    c = Client(Settings(deadline_s=0.2), transport=failing_then_ok(200, seen, delay=5))
    t = time.monotonic()
    with pytest.raises(EndpointError) as e:
        await c.query("prod", "rinf-plus", "SELECT ?x WHERE { ?x ?p ?o }")
    assert e.value.kind == "timeout" and "ERA_DEADLINE_S" in str(e.value)
    assert time.monotonic() - t < 2 and len(seen) == 1


async def test_deadline_counts_the_wait_for_a_slot():
    gate = asyncio.Event()

    async def handler(request):
        await gate.wait()
        return httpx.Response(200, content=b'{"head":{},"boolean":true}')
    transport = httpx.MockTransport(handler)
    holder = Client(Settings(concurrency=1, deadline_s=5), transport=transport)
    waiter = Client(Settings(concurrency=1, deadline_s=0.3), transport=transport)
    waiter._limit = holder._limit  # one shared slot, as in one server
    first = asyncio.create_task(holder.query("prod", "rinf-plus", "ASK { ?s ?p ?o }"))
    await asyncio.sleep(0.05)
    with pytest.raises(EndpointError) as e:  # waits for the only slot past its deadline
        await waiter.query("prod", "rinf-plus", "ASK { ?s ?p ?o }")
    assert e.value.kind == "timeout" and "all of it waiting for a free slot" in str(e.value)
    gate.set()
    assert (await first).rows == [{"boolean": True}]


# ------------------------------------------------------------ settings

def test_settings_read_the_new_variables():
    s = Settings.from_env({"ERA_MAX_BYTES": "1000", "ERA_DEADLINE_S": "30"})
    assert s.max_bytes == 1000 and s.deadline_s == 30.0
    d = Settings.from_env({})
    assert d.max_bytes == 4_000_000 and d.deadline_s == 115.0 and d.deadline_s > d.timeout_s


def test_dev_is_an_environment_with_its_measured_registers():
    s = Settings.from_env({})
    assert s.hosts["dev"] == "https://graph.dev.data.test-era.europa.eu"
    open_dev = {r.repository for r in s.registers if r.env == "dev" and not r.closed}
    assert open_dev == {"rinf-plus", "OCR-KG", "ERA-Onto", "era-lex", "ERADIS-KG", "VKM-KG"}
    assert s.register("dev", "EVR-KG").closed and s.register("dev", "ERATV-KG").closed
    assert Settings.from_env({"ERA_ENDPOINT_DEV": "https://dev.example/"}).hosts["dev"] == "https://dev.example"
