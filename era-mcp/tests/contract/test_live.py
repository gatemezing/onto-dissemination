"""Known answers on the live registers. They break when a reload changes the data or the model.

Run: ERA_LIVE=1 .venv/bin/pytest tests/contract
Measured on 2026-12-22.
"""
import json
import os

import pytest

from era_mcp.config import Settings
from era_mcp.server import build
from era_mcp.sparql import Client

pytestmark = [pytest.mark.live,
              pytest.mark.skipif(os.environ.get("ERA_LIVE") != "1", reason="set ERA_LIVE=1 to query ERA's endpoints")]


@pytest.fixture
def server():
    # No credentials, whatever the shell holds: the EVR-KG check expects the anonymous answer.
    return build(Settings(), Client(Settings(), environ={}))


def result(res):
    sc = getattr(res, "structured_content", None) or getattr(res, "structuredContent", None)
    d = sc if sc is not None else json.loads(res.content[0].text)
    return d.get("result", d)


async def test_rinf_index_finds_maximum_permitted_speed(server):
    d = result(await server.call_tool("find_terms", {"text": "1.1.1.1.2.5"}))
    t = next(t for t in d["terms"] if t["term"].endswith("/maximumPermittedSpeed"))
    assert t["d2_index"] == ["3.1.4"] and t["used_in_rcc"]


async def test_sncf_reseau(server):
    d = result(await server.call_tool("organisation", {"code_or_name": "0087"}))
    o = d["organisations"][0]
    assert o["name"] == "Sncf Réseau" and "Infrastructure Manager" in o["roles"]


async def test_acronym_only_organisation(server):
    d = result(await server.call_tool("organisation", {"code_or_name": "adif"}))
    assert any(o["code"] == "0071" for o in d["organisations"])


async def test_koln_hbf_is_one_point_in_force(server):
    d = result(await server.call_tool("operational_points", {"text_or_uopid": "DE000KK"}))
    ops = d["operational_points"]
    assert len(ops) == 1 and ops[0]["name"] == "Köln Hbf"
    assert ops[0]["infrastructure_manager"][0]["code"] == "0080"


async def test_temperature_ranges(server):
    d = result(await server.call_tool("concepts", {"scheme_or_property": "era:temperatureRange"}))
    assert {c["label"] for c in d["concepts"]} == {"T1", "T2", "T3", "Tx"}


async def test_regiolis_types_in_france(server):
    d = result(await server.call_tool("vehicle_types", {"text": "regiolis", "member_state": "FRA"}))
    assert d["notice"].startswith("Answer from the UAT") and len(d["vehicle_types"]) >= 5


async def test_evr_kg_needs_credentials(server):
    d = result(await server.call_tool("sparql", {"query": "ASK { ?s ?p ?o }", "repository": "EVR-KG", "env": "uat"}))
    assert d["gap"] == "not_reachable" and d["reason"] == "unauthorised"
