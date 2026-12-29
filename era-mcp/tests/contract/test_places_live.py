"""find_places and describe_place against PROD rinf-plus. Known answers measured on 2026-12-29.

Run: ERA_LIVE=1 .venv/bin/pytest tests/contract/test_places_live.py
"""
import json
import os

import pytest

from era_mcp.config import Settings
from era_mcp.server import build
from era_mcp.sparql import Client

pytestmark = [pytest.mark.live,
              pytest.mark.skipif(os.environ.get("ERA_LIVE") != "1", reason="set ERA_LIVE=1 to query ERA's endpoints")]

MEASURED = "2026-12-29"


@pytest.fixture(scope="module")
def server():
    return build(Settings(), Client(Settings(), environ={}))


def result(res):
    sc = getattr(res, "structured_content", None) or getattr(res, "structuredContent", None)
    d = sc if sc is not None else json.loads(res.content[0].text)
    return d.get("result", d)


async def test_the_702_sections_of_french_line_830000_1(server):
    # 722 sections in force on 2026-12-29, 24 different beginnings: a line-wide newest window kept 2 of the 702
    # there were in October 2026 (era-graph Rule 3). One row per (line, start uopid, end uopid).
    d = result(await server.call_tool("find_places", {"text": "830000-1", "type": "section", "country": "FRA",
                                                      "on": MEASURED, "limit": 1000}))
    rows = d["places"]
    assert len(rows) >= 702 and not d["truncated"]
    keys = {(r["key"]["line"], r["key"]["start_uopid"], r["key"]["end_uopid"]) for r in rows}
    assert len(keys) == len(rows) and {r["line_id"] for r in rows} == {"830000-1"}
    assert len({(r["valid"] or {}).get("from") for r in rows}) >= 20
    assert all(r["infrastructure_manager"][0]["code"] == "0087" for r in rows[:20])


async def test_croatias_lines_have_their_identifier_only_in_the_label(server):
    d = result(await server.call_tool("find_places", {"type": "line", "country": "HRV", "limit": 200}))
    lines = d["places"]
    assert len(lines) >= 55  # 56 on 2026-12-29: L210 has no section and is HRV only by its dataset graph
    assert all(x["line_id_from"] == "rdfs:label" for x in lines)
    d = result(await server.call_tool("find_places", {"text": "M604", "type": "line"}))
    (m604,) = d["places"]
    assert m604["key"] == {"country": "HRV", "line_id": "NationalRailwayLine_M604"} and m604["sections"] >= 60
    # and its sections, by the identifier as a token of the label (63 on 2026-12-29)
    d = result(await server.call_tool("find_places", {"text": "M604", "type": "section", "limit": 200}))
    assert len(d["places"]) >= 60 and {s["line_id_from"] for s in d["places"]} == {"rdfs:label"}


async def test_accents_ignored_koln(server):
    d = result(await server.call_tool("find_places", {"text": "KOLN hbf", "type": "operational_point"}))
    kk = [p for p in d["places"] if p["key"]["uopid"] == "DE000KK"]
    assert len(kk) == 1 and kk[0]["name"] == "Köln Hbf" and kk[0]["position"]["geometry"] == "POINT"


async def test_croatian_points_found_by_country_with_no_era_incountry(server):
    d = result(await server.call_tool("find_places", {"text": "Zagreb", "type": "operational_point",
                                                      "country": "HRV", "limit": 50}))
    ids = {p["key"]["uopid"] for p in d["places"]}
    assert {"HR12922", "HR72301"} <= ids
    assert {p["country_from"] for p in d["places"]} == {"identifier prefix"}


async def test_two_gotthardtunnels(server):
    d = result(await server.call_tool("find_places", {"text": "Gotthardtunnel", "type": "tunnel"}))
    exact = {p["key"]["country"]: p for p in d["places"] if p["key"]["tunnel_id"] == "Gotthardtunnel"}
    assert set(exact) == {"CHE", "DEU"}
    assert exact["CHE"]["length_m"] > 10000 > exact["DEU"]["length_m"]  # 15 km and 318 m


async def test_describe_koln_hbf_and_its_2027_copy(server):
    d = result(await server.call_tool("describe_place", {"place": "DE000KK"}))
    assert d["type"] == "operational_point" and d["in_force"] and d["key"] == {"uopid": "DE000KK"}
    assert d["position"]["geometry"] == "POINT" and d["dataset"] == ["http://data.europa.eu/949/graph/0080"]
    assert any(p["property"].endswith("/opType") for p in d["parameters"])
    d = result(await server.call_tool("describe_place", {
        "place": "http://data.europa.eu/949/operationalPoint/2ca1bd0b91", "on": MEASURED}))
    assert d["status"] == "not yet valid" and d["in_force_instead"] == [
        "http://data.europa.eu/949/operationalPoint/6988c6bc3a"]


async def test_describe_a_french_track_reads_the_contact_line_system(server):
    d = result(await server.call_tool("describe_place", {"place": "http://data.europa.eu/949/track/534b3d8495"}))
    umax2 = [p for p in d["parameters"] if p["property"].endswith("/umax2")]
    assert umax2 and umax2[0]["via"] == "era:contactLineSystem"  # Rule 2b: one hop out, not on the track
    assert d["part_of"][0]["kind"] == "SectionOfLine"


async def test_describe_a_croatian_line_by_its_identifier(server):
    # HRV publishes no era:lineId: "M604" is a token of the label, as find_places matches it
    d = result(await server.call_tool("describe_place", {"place": "M604", "type": "line"}))
    assert "gap" not in d, d.get("message")
    assert d["type"] == "line" and "M604" in d["place"]
