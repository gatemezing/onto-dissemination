"""class_profile and shapes on hand-written answers (no network)."""
import json
from urllib.parse import parse_qs

import httpx

from era_mcp.config import Settings
from era_mcp.readonly import query_form
from era_mcp.schema import applied_shapes, runnable
from era_mcp.server import build
from era_mcp.sparql import Client

ERA = "http://data.europa.eu/949/"
SH = "http://www.w3.org/ns/shacl#"
S = ERA + "shapes/"
BOOLEAN = "http://www.w3.org/2001/XMLSchema#boolean"


def result(res):
    sc = getattr(res, "structured_content", None) or getattr(res, "structuredContent", None)
    d = sc if sc is not None else json.loads(res.content[0].text)
    return d.get("result", d)


def rows(*dicts):
    def cell(v):
        if isinstance(v, bool):
            return {"type": "literal", "value": str(v).lower(), "datatype": BOOLEAN}
        if isinstance(v, int):
            return {"type": "literal", "value": str(v), "datatype": "http://www.w3.org/2001/XMLSchema#integer"}
        return {"type": "uri" if v.startswith("http") else "literal", "value": v}
    return httpx.Response(200, json={"head": {"vars": []},
                                     "results": {"bindings": [{k: cell(v) for k, v in d.items()} for d in dicts]}})


def server(answer):
    """answer(query) -> response, for every query the tool sends."""
    def handler(request):
        return answer(parse_qs(request.content.decode())["query"][0])
    return build(Settings(), Client(Settings(), transport=httpx.MockTransport(handler), environ={}))


def edge(s, k, o):
    return {"s": s, "k": SH + k, "o": o}


def test_applied_follows_lists_and_leaves_out_the_untargeted():
    edges = [edge(S + "Node", "targetClass", ERA + "Track"), edge(S + "Node", "property", S + "A"),
             edge(S + "A", "or", S + "B"),
             edge(S + "Orphan", "property", S + "C"),
             *[edge(S + n, "path", ERA + n.lower()) for n in ("A", "B", "C", "D")]]
    shapes, listed, reached = applied_shapes(edges)
    assert shapes - reached == {S + "C", S + "D"}  # C is listed, but by a shape without a target
    assert S + "B" in reached and S + "B" not in listed


def test_runnable_adds_used_prefixes_path_and_focus():
    declares = {"era": ERA, "rdfs": "http://www.w3.org/2000/01/rdf-schema#", "skos": "http://example.org/skos#"}
    out = runnable("""
        PREFIX era-types: <http://data.europa.eu/949/concepts/op-types/>
        SELECT $this WHERE {
          $this $PATH ?v ; era:opType era-types:90 .  # where skos: is only in a comment
          OPTIONAL { $this rdfs:label "a: b" }
        }""", declares, ERA + "opName", [ERA + "OperationalPoint"])
    q = out["query"]
    assert "PREFIX era: <" in q and "PREFIX rdfs:" in q and "PREFIX skos:" not in q
    assert q.count("PREFIX era-types:") == 1
    assert "$PATH" not in q and f"<{ERA}opName> ?v" in q
    assert f"$this a <{ERA}OperationalPoint> ." in q
    assert query_form(q) == "select" and "undeclared_prefixes" not in out


def test_runnable_takes_a_sparql_target_and_reports_an_unknown_prefix():
    target = "PREFIX era: <http://data.europa.eu/949/>\nSELECT DISTINCT $this WHERE { $this a era:RunningTrack }"
    out = runnable("SELECT $this WHERE { FILTER NOT EXISTS { $this locn:x ?v } }", {"era": ERA},
                   target_select=target)
    assert out["query"].count("SELECT") == 2 and "PREFIX era:" in out["query"]
    assert out["undeclared_prefixes"] == ["locn"]


def class_answers(query):
    if "?field ?v ?via" in query:
        return rows({"field": "class", "v": ERA + "RunningTrack"}, {"field": "super", "v": ERA + "Track"})
    if "GROUP BY ?on ?p" in query and f"<{ERA}ETCS>" in query:
        return rows({"on": ERA + "ETCS", "p": ERA + "etcsLevelType", "rinf": "1.1.1.3.2.1"})
    if "GROUP BY ?on ?p" in query:
        return rows(
            {"on": ERA + "RunningTrack", "p": ERA + "etcs", "range": ERA + "ETCS"},
            {"on": ERA + "RunningTrack", "p": ERA + "cantDeficiency", "rinf": "1.1.1.1.4.2", "rcc": True},
            {"on": ERA + "Track", "p": ERA + "trackId"},
            {"on": ERA + "RunningTrack", "p": ERA + "old", "deprecated": True, "replacedBy": ERA + "new"})
    return rows(
        {"kind": "node", "cls": ERA + "RunningTrack", "shape": S + "RunningTrackShape", "extra": True},
        {"kind": "property", "cls": ERA + "Track", "path": ERA + "trackId", "shape": S + "TrackId",
         "min": 1, "max": 1},
        {"kind": "property", "cls": ERA + "RunningTrack", "path": ERA + "inCountry", "shape": S + "C", "max": 1},
        {"kind": "conditional", "cls": ERA + "RunningTrack", "path": ERA + "cantDeficiency", "shape": S + "Cant",
         "extra": S + "OfSectionOfLine"},
        {"kind": "rule", "cls": ERA + "RunningTrack", "path": ERA + "trackId", "shape": S + "Unique"})


async def test_class_profile():
    d = result(await server(class_answers).call_tool("class_profile", {"cls": "era:RunningTrack"}))
    p = {e["p"]: e for e in d["properties"]}
    assert set(p) == {"era:etcs", "era:cantDeficiency", "era:trackId"}
    assert p["era:trackId"] == {"p": "era:trackId", "card": "1..1", "sparql_rules": 1, "from": "era:Track"}
    assert p["era:cantDeficiency"]["conditional_shapes"] == ["OfSectionOfLine"]
    assert d["one_hop"] == [{"via": "era:etcs", "class": "era:ETCS",
                             "properties": [{"p": "era:etcsLevelType", "rinf": "1.1.1.3.2.1"}]}]
    assert d["shape_only"] == [{"p": "era:inCountry", "card": "0..1"}]
    assert d["deprecated_properties"] == {"count": 1, "included": False} and d["closed"]


async def test_class_profile_register_and_deprecated():
    s = server(class_answers)
    d = result(await s.call_tool("class_profile", {"cls": "RunningTrack", "register": "rcc"}))
    assert [e["p"] for e in d["properties"]] == ["era:cantDeficiency"] and "shape_only" not in d
    d = result(await s.call_tool("class_profile", {"cls": "RunningTrack", "include_deprecated": True}))
    assert next(e for e in d["properties"] if e["p"] == "era:old")["replaced_by"] == "era:new"


async def test_class_profile_gaps():
    s = server(lambda q: rows())
    d = result(await s.call_tool("class_profile", {"cls": "era:Nope"}))
    assert d["gap"] == "no_match"
    for bad in ({"register": "evr"}, {"env": "tst"}):
        d = result(await s.call_tool("class_profile", {"cls": "era:Track", **bad}))
        assert d["gap"] == "bad_request"


def shape_answers(query):
    if "?as ?super" in query:
        return rows({"as": "class"})
    if "sh:declare" in query:
        return rows({"prefix": "era", "namespace": ERA})
    if "SELECT ?k ?x ?p ?o" in query:
        ps = lambda x, p, o: {"k": "ps", "x": S + x, "p": p, "o": o}
        return rows(
            ps("Name", SH + "path", ERA + "opName"), ps("Name", SH + "minCount", 1),
            ps("Orphan", SH + "path", ERA + "uopid"), ps("Orphan", SH + "severity", SH + "Warning"),
            {"k": "list", "x": S + "Name", "o": S + "PointShape"},
            {"k": "list", "x": S + "Name", "o": S + "OtherShape"},
            {"k": "ns", "x": S + "PointShape", "p": SH + "targetClass", "o": ERA + "OperationalPoint"},
            {"k": "ns", "x": S + "PointShape", "p": SH + "property", "o": S + "Name"},
            {"k": "own", "x": S + "Rule", "o": S + "PointShape"},
            {"k": "c", "x": S + "Rule", "p": SH + "select", "o": "SELECT $this WHERE { $this era:uopid ?u }"},
            {"k": "c", "x": S + "Rule", "p": SH + "severity", "o": SH + "Warning"},
            {"k": "c", "x": S + "Rule", "p": SH + "message", "o": "no uopid"},
            {"k": "owner", "x": S + "PointShape", "p": SH + "targetClass", "o": ERA + "OperationalPoint"})
    return rows(edge(S + "PointShape", "targetClass", ERA + "OperationalPoint"),
                edge(S + "PointShape", "property", S + "Name"),
                edge(S + "Name", "path", ERA + "opName"), edge(S + "Orphan", "path", ERA + "uopid"))


async def test_shapes_groups_by_property_shape_and_flags_the_unapplied():
    s = server(shape_answers)
    d = result(await s.call_tool("shapes", {"target": "era:OperationalPoint"}))
    assert d["unapplied"] == ["era:shapes/Orphan"]
    first, second = d["property_shapes"]
    assert first["shape"] == "era:shapes/Orphan" and first["applied"] is False and first["severity"] == "Warning"
    assert second["node_shapes"] == ["OtherShape", "PointShape"] and second["checks"] == {"minCount": 1}
    rule, = d["sparql_constraints"]
    # SHACL reports the shape's severity, not the one written on the constraint
    assert rule["severity"] == "Violation" and rule["severity_written_on_constraint"] == "Warning"
    assert f"$this a <{ERA}OperationalPoint> ." in rule["query"] and "PREFIX era:" in rule["query"]
    assert d["graph_totals"] == {"property_shapes": 2, "not_listed_by_sh_property": 1, "unapplied": 1}


async def test_shapes_pages_and_leaves_queries_out():
    s = server(shape_answers)
    d = result(await s.call_tool("shapes", {"target": "era:OperationalPoint", "limit": 1, "queries": False}))
    assert d["truncated"] and d["next_offset"] == 1 and len(d["property_shapes"]) == 1
    assert "query" not in d["sparql_constraints"][0]


async def test_shapes_without_a_shape_is_a_gap():
    d = result(await server(lambda q: rows()).call_tool("shapes", {"target": "era:Nope"}))
    assert d["gap"] == "no_match"
