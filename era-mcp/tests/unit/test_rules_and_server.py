"""The lint rules, and the server's tools on recorded answers (no network)."""
import json
from urllib.parse import unquote_plus

import httpx
import pytest

from era_mcp.config import Settings
from era_mcp.lint import RULES, lint
from era_mcp.server import build
from era_mcp.sparql import Client
from era_mcp.tools import iri, lit, used_prefixes


def rules(q, repo=None):
    return {w["rule"] for w in lint(q, repo)}


def test_each_rule_fires():
    assert "R1" in rules("SELECT ?p WHERE { ?p era:rinfIndex ?i }")
    assert "R1" not in rules("SELECT ?p WHERE { ?p era:rinfIndex ?i FILTER NOT EXISTS { ?p owl:deprecated true } }")
    assert "R2c" in rules("SELECT ?l WHERE { ?t era:energySupplySystem/skos:prefLabel ?l }")
    assert "R3" in rules("SELECT ?line (MAX(?b) AS ?m) WHERE { ?s era:lineNationalId ?line ; era:validity/time:hasBeginning/time:inXSDDate ?b } GROUP BY ?line")
    assert "GEO" in rules("SELECT ?lat WHERE { ?op geo:lat ?lat }")
    assert "VPA" in rules("PREFIX vpa: <http://w3id.org/vpa#> SELECT * WHERE { ?c vpa:concerns ?vt }", "ERATV-KG")
    assert "VPA" not in rules("PREFIX vpa: <http://w3id.org/vpa#> SELECT * WHERE { ?c vpa:concerns ?vt }", "rinf-plus")
    assert "LOCN" in rules("PREFIX locn: <http://www.w3.org/ns/locn#> SELECT * WHERE { ?a locn:postName ?n }", "ERATV-KG")
    assert "LOCN" not in rules("PREFIX locn: <http://www.w3.org/ns/locn#> SELECT * WHERE { ?a locn:postName ?n }", "OCR-KG")
    assert "R5" in rules("SELECT * WHERE { ?s ?p ?o . }")
    assert "R5" not in rules("SELECT * WHERE { VALUES ?p { era:uopid } ?s ?p ?o . }")
    assert "ERADIS" in rules("SELECT * WHERE { GRAPH <http://data.europa.eu/949/graph/eradis> { ?d dct:creator ?o . ?o foaf:name ?n } }")


def test_rules_see_past_a_hash_in_an_iri():
    # one line, as models write them: a '#' in an IRI is not a comment
    q = ("PREFIX owl: <http://www.w3.org/2002/07/owl#> PREFIX era: <http://data.europa.eu/949/> "
         "SELECT ?p WHERE { ?p era:rinfIndex ?i }")
    assert "R1" in rules(q)
    assert "R2c" in rules("SELECT ?l WHERE { ?t <http://data.europa.eu/949/x>/<http://www.w3.org/2004/02/skos/core#prefLabel> ?l }")
    assert "GEO" not in rules('SELECT ?x WHERE { ?x <http://example.org/p> "geo:lat" } # geo:long')


def test_rules_documented():
    assert {r.id for r in RULES} == {"R1", "R2", "R2b", "R2c", "R3", "R4", "GEO", "VPA", "LOCN", "R5", "ERADIS"}
    assert all(r.why and r.verified for r in RULES)


def test_literals_and_iris_are_escaped():
    assert lit('a"b\\c\nd') == '"a\\"b\\\\c\\nd"'
    assert iri("era:uopid") == "http://data.europa.eu/949/uopid"
    assert iri("uopid") == "http://data.europa.eu/949/uopid"
    with pytest.raises(ValueError):
        iri("x> } DROP ALL {")


def test_only_used_prefixes():
    p = used_prefixes("SELECT * WHERE { ?s era:uopid ?u ; rdfs:label ?l }")
    assert "PREFIX era:" in p and "PREFIX rdfs:" in p and "PREFIX rdf:" not in p and "PREFIX foaf:" not in p


def mock_server(handler):
    client = Client(Settings(), transport=httpx.MockTransport(handler), environ={})
    return build(Settings(), client)


def result(res):
    sc = getattr(res, "structured_content", None) or getattr(res, "structuredContent", None)
    d = sc if sc is not None else json.loads(res.content[0].text)
    return d.get("result", d)


async def test_tools_listed():
    s = build(Settings())
    names = {t.name for t in await s.list_tools()}
    assert names == {"find_terms", "describe_term", "class_profile", "shapes", "concepts", "organisation",
                     "operational_points", "vehicle_types", "registers", "sparql", "lint_sparql", "find_places",
                     "describe_place"}


async def test_closed_register_is_a_gap_not_an_error():
    s = mock_server(lambda r: httpx.Response(401))
    d = result(await s.call_tool("sparql", {"query": "ASK { ?s ?p ?o }", "repository": "EVR-KG", "env": "uat"}))
    assert d["gap"] == "not_reachable" and d["reason"] == "unauthorised"


async def test_update_is_refused_as_a_bad_request():
    s = mock_server(lambda r: pytest.fail("the endpoint must not be called"))
    d = result(await s.call_tool("sparql", {"query": "DROP ALL", "repository": "rinf-plus"}))
    assert d["gap"] == "bad_request"


async def test_find_terms_shapes_rows_and_reports_no_match():
    rows = {"head": {"vars": ["term", "kind", "label", "rinfIndex", "eratvIndex", "d2Index", "usedInRCC"]},
            "results": {"bindings": [{
                "term": {"type": "uri", "value": "http://data.europa.eu/949/maximumPermittedSpeed"},
                "kind": {"type": "uri", "value": "http://www.w3.org/2002/07/owl#DatatypeProperty"},
                "label": {"type": "literal", "value": "Maximum permitted speed", "xml:lang": "en"},
                "rinfIndex": {"type": "literal", "value": "1.1.1.1.2.5"},
                "d2Index": {"type": "literal", "value": "3.1.4"},
                "usedInRCC": {"type": "literal", "value": "true", "datatype": "http://www.w3.org/2001/XMLSchema#boolean"}}]}}
    s = mock_server(lambda r: httpx.Response(200, json=rows))
    d = result(await s.call_tool("find_terms", {"text": "1.1.1.1.2.5"}))
    t = d["terms"][0]
    assert t["label"] == "Maximum permitted speed" and t["rinf_index"] == ["1.1.1.1.2.5"] and t["used_in_rcc"]
    empty = {"head": {"vars": ["term"]}, "results": {"bindings": []}}
    s = mock_server(lambda r: httpx.Response(200, json=empty))
    d = result(await s.call_tool("find_terms", {"text": "nothing like this"}))
    assert d["gap"] == "no_match" and "provenance" in d


async def test_test_environment_answers_say_so():
    body = {"head": {"vars": ["x"]}, "results": {"bindings": []}}
    s = mock_server(lambda r: httpx.Response(200, json=body))
    d = result(await s.call_tool("sparql", {"query": "SELECT ?x WHERE { ?x a ?c }", "repository": "VKM-KG", "env": "uat"}))
    assert list(d)[0] == "notice" and "UAT" in d["notice"]
    for tool, args in [("find_terms", {"text": "speed"}), ("concepts", {"scheme_or_property": "concepts/x/Y"}),
                       ("describe_term", {"term": "era:x"}), ("organisation", {"code_or_name": "0087"})]:
        d = result(await s.call_tool(tool, {**args, "env": "tst"}))
        assert list(d)[0] == "notice" and "TST" in d["notice"], tool
    d = result(await s.call_tool("find_terms", {"text": "speed"}))
    assert "notice" not in d


async def test_malformed_query_is_a_bad_request():
    s = mock_server(lambda r: httpx.Response(400, text="MALFORMED QUERY: QName 'x:y' uses an undefined prefix"))
    d = result(await s.call_tool("sparql", {"query": "SELECT ?s WHERE { ?s x:y ?o }", "repository": "rinf-plus"}))
    assert d["gap"] == "bad_request" and "undefined prefix" in d["message"]


async def test_max_rows_defaults_to_the_setting():
    sent = []

    def handler(request):
        sent.append(request.content.decode())
        return httpx.Response(200, json={"head": {"vars": ["x"]}, "results": {"bindings": []}})

    settings = Settings(max_rows=10)
    s = build(settings, Client(settings, transport=httpx.MockTransport(handler), environ={}))
    await s.call_tool("sparql", {"query": "SELECT ?x WHERE { ?x a ?c }", "repository": "rinf-plus"})
    assert "LIMIT+11" in sent[0]


async def test_operational_point_name_shaped_like_an_id():
    # "PARIS" looks like an OP id; when no OP has that id it is searched as a name
    op = "http://data.europa.eu/949/functionalInfrastructure/operationalPoints/x"
    sent = []

    def handler(request):
        q = unquote_plus(request.content.decode())
        sent.append(q)
        if "?uopid = " in q:
            return httpx.Response(200, json={"head": {"vars": ["uopid", "point"]}, "results": {"bindings": []}})
        if 'CONTAINS(LCASE(STR(?nm)), "paris")' in q:
            return httpx.Response(200, json={"head": {"vars": ["uopid", "point"]}, "results": {"bindings": [
                {"uopid": {"type": "literal", "value": "FR0000002153"}, "point": {"type": "uri", "value": op}}]}})
        if "VALUES ?op" in q:
            return httpx.Response(200, json={"head": {"vars": ["op", "g", "field", "v"]}, "results": {"bindings": [
                {"op": {"type": "uri", "value": op}, "g": {"type": "uri", "value": "http://data.europa.eu/949/graph/0087"},
                 "field": {"type": "literal", "value": "name"}, "v": {"type": "literal", "value": "Paris-Nord"}}]}})
        return httpx.Response(200, json={"head": {"vars": []}, "results": {"bindings": []}})

    s = mock_server(handler)
    d = result(await s.call_tool("operational_points", {"text_or_uopid": "PARIS"}))
    assert d["operational_points"][0]["name"] == "Paris-Nord"
    assert '?uopid = "PARIS"' in sent[0] and len(d["provenance"]) >= 3
    sent.clear()
    await s.call_tool("operational_points", {"text_or_uopid": "de000kk"})
    assert '?uopid = "DE000KK"' in sent[0]
