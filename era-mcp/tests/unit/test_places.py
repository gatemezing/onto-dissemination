"""find_places and describe_place on mocked answers (no network).

The recorded shapes come from rinf-plus on 2026-12-29: Köln Hbf's 2026 and 2027 copies, Croatia's points and
lines with no era:inCountry and no era:lineId, the French per-place window, a retired code, a Rule 2b hop.
"""
import json
import re
from urllib.parse import parse_qs

import httpx
import pytest

from era_mcp.config import Settings
from era_mcp.places import Trace, fold, name_pattern, phase1, position
from era_mcp.server import build
from era_mcp.sparql import Client

ERA = "http://data.europa.eu/949/"
C = "http://publications.europa.eu/resource/authority/country/"
G = ERA + "graph/"


def _term(v):
    if isinstance(v, dict):
        return {"type": "literal", "value": v["value"], "xml:lang": v["lang"]}
    if isinstance(v, bool):
        return {"type": "literal", "value": str(v).lower(), "datatype": "http://www.w3.org/2001/XMLSchema#boolean"}
    if isinstance(v, int):
        return {"type": "literal", "value": str(v), "datatype": "http://www.w3.org/2001/XMLSchema#integer"}
    if isinstance(v, str) and v.startswith(("http://", "https://")):
        return {"type": "uri", "value": v}
    return {"type": "literal", "value": str(v)}


def table(*rows):
    names = sorted({k for r in rows for k in r})
    return {"head": {"vars": names},
            "results": {"bindings": [{k: _term(v) for k, v in r.items() if v is not None} for r in rows]}}


def fields(r, *pairs):
    return [{"r": r, "field": f, "v": v} for f, v in pairs]


GRAPH_COUNTRIES = table({"g": G + "0078", "c": C + "HRV", "n": 583}, {"g": G + "0080", "c": C + "DEU", "n": 19233},
                        {"g": G + "0081", "c": C + "AUT", "n": 5340}, {"g": G + "0081", "c": C + "LIE", "n": 12},
                        {"g": G + "0087", "c": C + "FRA", "n": 11533})
EMPTY = table()


class Endpoint:
    """Answers each query by the first route whose marker it contains; records what was sent."""

    def __init__(self, routes):
        self.routes = routes
        self.sent = []

    def __call__(self, request):
        q = parse_qs(request.content.decode())["query"][0]
        repo = request.url.path.rsplit("/", 1)[-1]
        self.sent.append((repo, q))
        for marker, answer in self.routes:
            if marker in q or marker == repo:
                return httpx.Response(200, json=answer(q) if callable(answer) else answer)
        return httpx.Response(200, json=EMPTY)

    def queries(self, marker):
        return [q for _, q in self.sent if marker in q]


def server(routes):
    ep = Endpoint(routes)
    client = Client(Settings(), transport=httpx.MockTransport(ep), environ={})
    return build(Settings(), client), ep


def result(res):
    sc = getattr(res, "structured_content", None) or getattr(res, "structuredContent", None)
    d = sc if sc is not None else json.loads(res.content[0].text)
    return d.get("result", d)


def py(pattern):
    """The Java pattern in Python's re: \\p{L}\\p{N} is what [^\\W_] is in Python."""
    return re.compile(pattern.replace(r"[^\p{L}\p{N}]+", r"[\W_]+"), re.I)


# ------------------------------------------------------------ names

def test_accents_are_ignored_both_ways():
    assert fold("Köln Łódź Straße Øresund") == "koln lodz strasse oresund"
    assert py(name_pattern("KOLN")).search("Köln Hbf")
    assert py(name_pattern("koeln hbf")).search("Köln Hbf")  # German transliteration
    assert py(name_pattern("Zuerich HB")).search("Zürich HB")
    assert py(name_pattern("lodz")).search("Łódź Kaliska")
    assert py(name_pattern("strasse")).search("Museumstraße")
    assert py(name_pattern("Bucuresti")).search("București Nord")  # Romanian comma below
    assert py(name_pattern("St Denis")).search("St-Denis") and py(name_pattern("st.-denis")).search("St Denis")
    assert not py(name_pattern("KOLN")).search("Kiel")
    assert "\\p{L}" in name_pattern("a b") and "\\" not in name_pattern("abc")


# ------------------------------------------------------------ positions

def test_position_prefers_a_point_and_reads_signed_coordinates():
    p = position(["GEOMETRYCOLLECTION(LINESTRING(10 59, 11 60))", "POINT (+14.3659840 49.1908230)"])
    assert p["geometry"] == "POINT" and p["lon"] == 14.365984 and p["lat"] == 49.190823 and p["geometries"] == 2
    cut = position(["#TRUNC#302588#TRUNC#LINESTRING (16.490825 47.789052, 16.4906 47.79#TRUNC#5, 16.1 -47.25)"])
    assert cut["wkt"] is None and cut["chars"] == 302588
    assert cut["first"] == [16.490825, 47.789052] and cut["last"] == [16.1, -47.25]
    assert position([]) is None


# ------------------------------------------------------------ phase 1 shapes

def test_validity_is_read_per_resource_never_line_wide():
    (m, q), *_ = phase1("section", "830000-1", None, "2026-12-29", 1000)
    assert m.how == "line identifier"
    assert "GROUP BY ?lps ?su ?eu" in q and "MAX(" not in q  # the French trap (Rule 3)
    assert 'SUBSTR(STR(?vb), 1, 10) > "2026-12-29"' in q and "BOUND(?vb) &&" in q
    assert "inXSDDateTimeStamp" in q  # Austria's bounds


def test_section_names_find_the_points_first():
    q = phase1("section", "Kongsvinger", None, "2026-12-29", 20)[-1][1]
    assert q.index("?mo a era:OperationalPoint") < q.index("?r era:opStart|era:opEnd ?mo")


def test_tunnel_and_line_keys_carry_the_country():
    t = phase1("tunnel", "Gotthardtunnel", None, "2026-12-29", 20)[0][1]
    assert "GROUP BY ?c ?id" in t and "(era:isPartOf|^era:hasPart)/(era:isPartOf|^era:hasPart)/era:inCountry" in t
    line = phase1("line", "M604", None, "2026-12-29", 20)
    assert [m.how for m, _ in line] == ["line identifier", "part of the identifier or label"]
    assert "GROUP BY ?c ?line" in line[0][1] and 'IF(BOUND(?lid), "era:lineId", "rdfs:label")' in line[0][1]


# ------------------------------------------------------------ find_places

KK26, KK27 = ERA + "operationalPoint/6988c6bc3a", ERA + "operationalPoint/2ca1bd0b91"


async def test_one_row_per_uopid_with_the_copy_not_yet_valid_left_out():
    phase1_rows = table({"uopid": "DE000KK", "res": KK26, "any": KK26, "nIn": 1, "nEnded": 0, "nFuture": 1,
                         "graphs": G + "0080", "name": "Köln Hbf"})
    phase2_rows = table(*fields(KK26, ("name", {"value": "Köln Hbf", "lang": "en"}), ("type", ERA + "concepts/op-types/10"),
                                ("country", C + "DEU"), ("im_code", "0080"), ("wkt", "POINT(6.959379 50.942895)"),
                                ("valid_from", "2026-01-01"), ("valid_until", "2026-12-31"),
                                ("primary_location", "DE15705")))
    s, ep = server([("SELECT ?uopid", phase1_rows), ('BIND("primary_location" AS ?field)', phase2_rows),
                    ("graph/rinf/skos", table({"c": ERA + "concepts/op-types/10", "label": "station"})),
                    ("OCR-KG", table({"code": "0080", "name": "DB InfraGO Aktiengesellschaft"}))])
    d = result(await s.call_tool("find_places", {"text": "KOLN hbf", "type": "operational point", "on": "2026-12-29"}))
    (kk,) = d["places"]
    assert kk["key"] == {"uopid": "DE000KK"} and kk["name"] == "Köln Hbf" and kk["op_type"] == "station"
    assert kk["left_out"] == {"ended": 0, "not_yet_valid": 1} and kk["resources_in_force"] == 1
    assert kk["valid"] == {"from": "2026-01-01", "until": "2026-12-31"}
    assert kk["position"]["lon"] == 6.959379 and kk["country"] == ["DEU"] and kk["country_from"] == "era:inCountry"
    assert kk["infrastructure_manager"] == [{"code": "0080", "name": "DB InfraGO Aktiengesellschaft"}]
    (q,) = ep.queries("SELECT ?uopid")
    assert "REGEX(STR(?nm)" in q and "Ö" in q and "?uopid = " not in q  # "KOLN hbf" is a name, not an id shape
    assert all(p["environment"] == "prod" for p in d["provenance"])


async def test_a_name_shaped_like_an_id_is_searched_as_a_name():
    # "PARIS" looks like an OP id; when no point has that id it is searched as a name (this was
    # operational_points' behaviour, which find_places took over). An id is matched in upper case.
    op = ERA + "functionalInfrastructure/operationalPoints/x"
    rows = table({"uopid": "FR0000002153", "res": op, "nIn": 1, "nEnded": 0, "nFuture": 0,
                  "graphs": G + "0087", "name": "Paris-Nord"})
    s, ep = server([('?uopid = "PARIS"', EMPTY), ("SELECT ?uopid", rows),
                    ('BIND("primary_location" AS ?field)', table(*fields(op, ("name", "Paris-Nord"))))])
    d = result(await s.call_tool("find_places", {"text": "PARIS", "type": "operational_point"}))
    assert [p["name"] for p in d["places"]] == ["Paris-Nord"] and d["searched"][0]["matched_by"] == "name"
    by_id, by_name = ep.queries("SELECT ?uopid")
    assert '?uopid = "PARIS"' in by_id and "REGEX(STR(?nm)" in by_name
    ep.sent.clear()
    await s.call_tool("find_places", {"text": "de000kk", "type": "operational_point"})
    assert '?uopid = "DE000KK"' in ep.queries("SELECT ?uopid")[0]


async def test_croatian_points_have_no_country_so_the_uopid_prefix_says_it():
    rows = table({"uopid": "HR72301", "res": ERA + "functionalInfrastructure/operationalPoints/HR72301",
                  "nIn": 1, "nEnded": 0, "nFuture": 0, "graphs": G + "0078", "name": "Zagreb Resnik"})
    op = ERA + "functionalInfrastructure/operationalPoints/HR72301"
    s, ep = server([("GROUP BY ?g ?c", GRAPH_COUNTRIES), ('?uopid = "ZAGREB"', EMPTY), ("SELECT ?uopid", rows),
                    ('BIND("primary_location" AS ?field)',
                     table(*fields(op, ("name", {"value": "Zagreb Resnik", "lang": "en"}), ("wkt", "POINT(16.0679 45.8101)"))))])
    d = result(await s.call_tool("find_places", {"text": "Zagreb", "type": "operational_point", "country": "hrv"}))
    (z,) = d["places"]
    assert z["country"] == ["HRV"] and z["country_from"] == "identifier prefix"
    assert "validity" in z["not_published"]  # Croatia is one of the ten countries that publish none
    by_id, q = ep.queries("SELECT ?uopid")  # "Zagreb" is shaped like an OP id: tried as one, then as a name
    assert '?uopid = "ZAGREB"' in by_id and d["searched"][0]["matched_by"] == "name"
    assert f"?c0 = <{C}HRV>" in q and 'UCASE(SUBSTR(STR(?uopid), 1, 2)) = "HR"' in q
    assert f"<{G}0078>" in q  # the dataset graph is the last resort; HŽ's points name no country at all


async def test_tunnels_with_no_country_take_the_graphs():
    t = ERA + "functionalInfrastructure/tunnels/AT/0081/x"
    rows = table({"id": "Arlbergtunnel", "res": t, "nIn": 2, "nEnded": 0, "nFuture": 0, "graphs": G + "0081"})
    s, ep = server([("GROUP BY ?g ?c", GRAPH_COUNTRIES), ("SELECT ?c ?id", rows),
                    ('BIND("in_point" AS ?field)', table(*fields(t, ("name", "Arlbergtunnel"), ("length_m", 10648))))])
    d = result(await s.call_tool("find_places", {"text": "arlberg", "type": "tunnel"}))
    (a,) = d["places"]
    assert a["key"] == {"country": "AUT", "tunnel_id": "Arlbergtunnel"} and a["country_from"] == "dataset graph"
    assert a["resources_in_force"] == 2 and a["length_m"] == 10648  # one tunnel resource per track


async def test_croatian_lines_are_read_from_their_label():
    lps = ERA + "NationalRailwayLine_M604"
    rows = table({"c": C + "HRV", "line": "NationalRailwayLine_M604", "source": "rdfs:label", "res": lps,
                  "all": lps, "nIn": 1, "nEnded": 0, "nFuture": 0, "graphs": G + "0078", "countryFrom": "its sections"})
    s, ep = server([("GROUP BY ?g ?c", GRAPH_COUNTRIES), ("SELECT ?c ?line", rows),
                    ('("sections" AS ?field)', table({"r": lps, "field": "sections", "v": 63})),
                    ("SELECT ?r ?field ?v", table(*fields(lps, ("label", {"value": "NationalRailwayLine_M604", "lang": "en"}),
                                                          ("label", {"value": "NationalRailwayLine_M604", "lang": "hr"}))))])
    d = result(await s.call_tool("find_places", {"text": "M604", "type": "line", "country": "HRV"}))
    (line,) = d["places"]
    assert line["key"] == {"country": "HRV", "line_id": "NationalRailwayLine_M604"}
    assert line["line_id_from"] == "rdfs:label" and line["sections"] == 63 and line["labels"] == ["NationalRailwayLine_M604"]
    # the count of sections in force is its own query: as a sub-select of the field query it took 70 s
    (count,) = ep.queries('("sections" AS ?field)')
    assert "VALUES ?r" in count and "FILTER(BOUND(?in))" in count and 'BIND("label"' not in count


async def test_sections_of_a_french_line_keep_every_window_in_force():
    lps = ERA + "linearPositioningSystem/24f66cc1fb"
    keys = [(f"FR{i:010d}", f"FR{i + 1:010d}", ERA + f"sectionOfLine/s{i}") for i in range(3)]
    rows = table(*({"lps": lps, "su": a, "eu": b, "res": r, "nIn": 1, "nEnded": 0, "nFuture": 0, "graphs": G + "0087"}
                   for a, b, r in keys))
    begins = ["1800-01-01", "2004-03-01", "2025-10-31"]  # the per-place windows a line-wide MAX would drop
    p2 = table(*(x for (a, b, r), vb in zip(keys, begins)
                 for x in fields(r, ("line_id", "830000-1"), ("valid_from", vb), ("country", C + "FRA"),
                                 ("wkt", "#TRUNC#9000#TRUNC#LINESTRING (4.81 46.29, 4.8 46.3#TRUNC#, 4.7 46.4)"))))
    s, ep = server([("SELECT ?lps ?su ?eu", rows), ('BIND("start_name" AS ?field)', p2)])
    d = result(await s.call_tool("find_places", {"text": "830000-1", "type": "section", "limit": 1000}))
    assert len(d["places"]) == 3 and {p["valid"]["from"] for p in d["places"]} == set(begins)
    s0 = d["places"][0]
    assert s0["key"] == {"line": lps, "start_uopid": "FR0000000000", "end_uopid": "FR0000000001"}
    assert s0["position"]["first"] == [4.81, 46.29] and s0["position"]["last"] == [4.7, 46.4]
    assert d["searched"] == [{"type": "section", "matched_by": "line identifier", "keys": 3}]


async def test_phase_two_is_chunked_by_250():
    rows = table(*({"uopid": f"DE{i:05d}", "res": ERA + f"operationalPoint/{i}", "nIn": 1, "nEnded": 0, "nFuture": 0}
                   for i in range(600)))
    s, ep = server([("SELECT ?uopid", rows)])
    d = result(await s.call_tool("find_places", {"text": "", "type": "op", "country": "DEU", "limit": 1000}))
    assert len(d["places"]) == 600
    chunks = ep.queries('BIND("primary_location" AS ?field)')
    assert [q.count("<http://data.europa.eu/949/operationalPoint/") for q in chunks] == [250, 250, 100]


async def test_a_match_with_nothing_in_force_is_said_so():
    rows = table({"uopid": "DE0NEW1", "any": ERA + "operationalPoint/n", "nIn": 0, "nEnded": 0, "nFuture": 1})
    s, _ = server([("SELECT ?uopid", rows)])
    d = result(await s.call_tool("find_places", {"text": "DE0NEW1", "type": "operational_point", "on": "2026-12-29"}))
    assert d["gap"] == "no_match" and "not yet valid" in str(d["not_in_force"]) and "not_in_force" in d["message"]


async def test_bad_arguments_are_bad_requests():
    s, ep = server([])
    for args in ({"text": "x", "type": "station platform"}, {"text": ""}, {"text": "x", "country": "FR"},
                 {"text": "---"}, {"text": "x", "on": "29/12/2026"}):
        d = result(await s.call_tool("find_places", args))
        assert d["gap"] == "bad_request", args
    assert ep.sent == []


def test_notes_from_the_byte_cap_are_kept():
    class A:
        provenance = {"query": "SELECT"}
        notes = ["The answer passed 4,000,000 bytes (ERA_MAX_BYTES) and was cut"]
        truncated = True

    t = Trace()
    t.add(A())
    t.add(A())
    out = t.close({})
    assert out["notes"] == A.notes and len(out["provenance"]) == 2 and t.cut


# ------------------------------------------------------------ describe_place

TRACK = ERA + "track/534b3d8495"
CLS = ERA + "contactLineSystem/x"


def describe_routes(valid_from="2018-11-18"):
    facts = table({"field": "type", "v": ERA + "RunningTrack"}, {"field": "dataset", "v": G + "0087"},
                  {"field": "valid_from", "v": valid_from}, {"field": "valid_until", "v": "2382-01-01"},
                  {"field": "im_code", "v": "0087"}, {"field": "label", "v": {"value": "Voie V1", "lang": "en"}})
    params = table(
        {"p": ERA + "gsmRVersion", "o": ERA + "concepts/gsmr-versions/10"},  # retired: no label
        {"p": ERA + "trackId", "o": "V1"},
        {"p": ERA + "oldProperty", "o": "42"},  # deprecated (Rule 1)
        {"p": ERA + "notApplicable", "o": ERA + "hasBallast"},
        {"p": "http://www.w3.org/1999/02/22-rdf-syntax-ns#type", "o": ERA + "RunningTrack"},
        {"via": ERA + "contactLineSystem", "p": ERA + "umax2", "o": 0},  # Rule 2b
        {"via": ERA + "contactLineSystem", "p": ERA + "energySupplySystem", "o": ERA + "concepts/energy-supply-systems/DC40"},
        {"via": ERA + "contactLineSystem", "p": "http://www.w3.org/1999/02/22-rdf-syntax-ns#type", "o": ERA + "ContactLineSystem"},
        {"via": ERA + "contactLineSystem", "p": ERA + "notApplicable", "o": ERA + "conditionsAppliedRegenerativeBraking"})
    parts = table({"part": ERA + "platformEdge/a", "kind": ERA + "PlatformEdge", "id": "Quai A", "from": "1800-01-01"},
                  {"part": ERA + "platformEdge/b", "kind": ERA + "PlatformEdge", "id": "Quai B", "from": "1990-01-01",
                   "until": "2020-12-31"})
    terms = table({"p": ERA + "gsmRVersion", "label": {"value": "GSM-R version", "lang": "en"}, "rinf": "1.1.1.3.3.1"},
                  {"p": ERA + "oldProperty", "label": "Old", "deprecated": True, "replacedBy": ERA + "newProperty"},
                  {"p": ERA + "umax2", "label": {"value": "Umax2 for the French network", "lang": "en"}, "rinf": "1.1.1.2.2.1.3"},
                  {"p": ERA + "hasBallast", "label": {"value": "Existence of ballast", "lang": "en"}})
    return [('BIND("pl_code" AS ?field)', facts), ("SELECT ?via ?p ?o", params), ("SELECT ?part", parts),
            ("SELECT ?whole", table({"whole": ERA + "sectionOfLine/ef4cb19257", "kind": ERA + "SectionOfLine"})),
            ("?replacedBy", terms),
            ("graph/rinf/skos", table({"c": ERA + "concepts/energy-supply-systems/DC40", "label": "DC 1.5kV"})),
            ("OCR-KG", table({"code": "0087", "name": "Sncf Réseau"}))]


async def test_describe_place_labels_flags_and_hops():
    s, ep = server(describe_routes())
    d = result(await s.call_tool("describe_place", {"place": TRACK, "on": "2026-12-29"}))
    assert d["in_force"] and d["dataset"] == [G + "0087"] and d["valid"] == {"from": "2018-11-18", "until": "2382-01-01"}
    by = {(p.get("via"), p["property"].rsplit("/", 1)[-1]): p for p in d["parameters"]}
    gsmr = by[(None, "gsmRVersion")]
    assert gsmr["rinf_index"] == ["1.1.1.3.3.1"] and gsmr["values"][0]["label"] is None and "retired" in gsmr["values"][0]["flag"]
    assert by[("era:contactLineSystem", "umax2")]["values"] == [0]
    assert by[("era:contactLineSystem", "energySupplySystem")]["values"] == [
        {"code": ERA + "concepts/energy-supply-systems/DC40", "label": "DC 1.5kV"}]
    assert (None, "oldProperty") not in by and d["deprecated_left_out"][0]["replaced_by"] == ERA + "newProperty"
    assert all(k[1] not in ("type", "notApplicable") for k in by)
    assert d["declared_not_applicable"] == [
        {"property": ERA + "hasBallast", "label": "Existence of ballast"},
        {"property": ERA + "conditionsAppliedRegenerativeBraking", "label": None, "via": "era:contactLineSystem"}]
    # each part by its own window: the platform that ended in 2020 is left out, the one from 1800 kept
    assert [p["id"] for p in d["parts"]] == ["Quai A"] and d["parts_left_out"] == {"ended": 1, "not_yet_valid": 0}
    assert d["part_of"][0]["kind"] == "SectionOfLine"
    assert d["infrastructure_manager"] == [{"code": "0087", "name": "Sncf Réseau"}]
    assert d["position"] is None and "position" in d["not_published"]
    (labels,) = ep.queries("?replacedBy")
    assert "VALUES ?p" in labels and "graph/ontology" in labels  # labels in their own VALUES query (Rule 5)
    assert ("ERA-Onto", labels) in ep.sent


async def test_describe_a_copy_not_yet_valid_points_to_the_one_in_force():
    facts = table({"field": "type", "v": ERA + "OperationalPoint"}, {"field": "uopid", "v": "DE000KK"},
                  {"field": "valid_from", "v": "2027-01-01"}, {"field": "dataset", "v": G + "0080"})
    s, ep = server([('BIND("pl_code" AS ?field)', facts), ("SELECT DISTINCT ?in", table({"in": KK26}))])
    d = result(await s.call_tool("describe_place", {"place": KK27, "on": "2026-12-29"}))
    assert d["in_force"] is False and d["status"] == "not yet valid" and d["in_force_instead"] == [KK26]
    assert d["key"] == {"uopid": "DE000KK"}
    (q,) = ep.queries("SELECT DISTINCT ?in")
    assert 'era:uopid "DE000KK"' in q


async def test_describe_by_identifier_and_ambiguity():
    rows = table({"c": C + "CHE", "id": "Gotthardtunnel", "res": ERA + "tunnel/a", "nIn": 22, "nEnded": 0, "nFuture": 0},
                 {"c": C + "DEU", "id": "Gotthardtunnel", "res": ERA + "tunnel/b", "nIn": 2, "nEnded": 0, "nFuture": 2})
    s, _ = server([("SELECT ?c ?id", rows)])
    d = result(await s.call_tool("describe_place", {"place": "Gotthardtunnel", "type": "tunnel"}))
    assert d["gap"] == "ambiguous" and {c["key"]["country"] for c in d["candidates"]} == {"CHE", "DEU"}
    d = result(await s.call_tool("describe_place", {"place": "x", "type": "section"}))
    assert d["gap"] == "bad_request" and "IRI" in d["message"]


async def test_describe_an_unknown_iri():
    s, _ = server([])
    d = result(await s.call_tool("describe_place", {"place": ERA + "operationalPoint/none"}))
    assert d["gap"] == "no_match"


def test_type_names():
    from era_mcp.places import normalise_type
    assert [normalise_type(t) for t in ("Operational points", "SoL", "primary-location", "LPS", "tunnels", None)] == [
        "operational_point", "section", "primary_location", "line", "tunnel", None]
    with pytest.raises(ValueError):
        normalise_type("platform")
