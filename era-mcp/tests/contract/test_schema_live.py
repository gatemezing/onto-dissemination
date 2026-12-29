"""class_profile and shapes against ERA-Onto on PROD and UAT.

Run: ERA_LIVE=1 .venv/bin/pytest tests/contract
Measured on 2026-12-29 (both environments held ontology v4.0.2).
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
    settings = Settings(concurrency=2)
    return build(settings, Client(settings, environ={}))


def result(res):
    sc = getattr(res, "structured_content", None) or getattr(res, "structuredContent", None)
    d = sc if sc is not None else json.loads(res.content[0].text)
    return d.get("result", d)


async def test_operational_point_profile_fits_one_answer(server):
    res = await server.call_tool("class_profile", {"cls": "era:OperationalPoint"})
    assert len(res.content[0].text) < 30_000
    p = {e["p"]: e for e in result(res)["properties"]}
    assert p["era:uopid"]["rinf"] == "1.2.0.0.0.2"
    assert p["era:opType"]["scheme"] == "op-types/OperationalPointTypes"


async def test_running_track_profile_has_hops_and_fits(server):
    res = await server.call_tool("class_profile", {"cls": "era:RunningTrack"})
    assert len(res.content[0].text) < 80_000  # about 20,000 tokens
    d = result(res)
    assert {h["via"] for h in d["one_hop"]} == {"era:etcs", "era:contactLineSystem",
                                               "era:trainDetectionSystem", "era:tracksideHabd"}
    cant = next(e for e in d["properties"] if e["p"] == "era:cantDeficiency")
    assert cant["conditional_shapes"] == ["RunningTrackOfSectionOfLineShape"]


@pytest.mark.parametrize("env", ["prod", "uat"])
async def test_shapes_flags_the_unapplied(server, env):
    d = result(await server.call_tool("shapes", {"target": "era:shapes/PropertyShape/AirBrakeType", "env": env}))
    assert d["unapplied"] == ["era:shapes/PropertyShape/AirBrakeType"]
    assert d["property_shapes"][0]["applied"] is False
    assert d["graph_totals"]["unapplied"] >= 1


async def test_shapes_rebuilds_a_query_that_runs(server):
    d = result(await server.call_tool("shapes", {"target": "era:opName"}))
    assert not d.get("unapplied")
    query = next(c["query"] for c in d["sparql_constraints"] if c["constraint"].endswith("LangStringEnRequired"))
    run = result(await server.call_tool("sparql", {"query": query, "repository": "rinf-plus", "max_rows": 5}))
    assert "gap" not in run, run
