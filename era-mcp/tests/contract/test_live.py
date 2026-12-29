"""Known answers on the live registers. They break when a reload changes the data or the model.

Run: ERA_LIVE=1 .venv/bin/pytest tests/contract
Nightly: .github/workflows/era-mcp-contract.yml, which opens an issue when a test fails.
Measured on 2026-12-22; DB InfraGO's count, describe_term, the OCR-KG join and ERADIS-KG on 2026-12-29.
"""
import json
import os
from datetime import date

import pytest

from era_mcp.config import Settings
from era_mcp.server import build
from era_mcp.sparql import Client
from era_mcp.tools import used_prefixes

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


async def rows(server, query, repository, env="prod"):
    """The rows of one query through the `sparql` tool, failing with the gap it reports."""
    d = result(await server.call_tool("sparql", {"query": used_prefixes(query) + query,
                                                 "repository": repository, "env": env}))
    assert "gap" not in d, f"{env}/{repository} did not answer: {d.get('message')}"
    return d["rows"]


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
    d = result(await server.call_tool("find_places", {"text": "DE000KK", "type": "operational_point"}))
    ops = d["places"]
    assert len(ops) == 1 and ops[0]["name"] == "Köln Hbf" and d["searched"][0]["matched_by"] == "uopid"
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


async def test_db_infrago_operational_points_in_force(server):
    # 9,635 distinct era:uopid in force, measured on 2026-12-16 (evidence/native_mcp.json) and again on
    # 2026-12-29; the same query gives 9,651 for any day of 2027.
    today = date.today().isoformat()
    bounds = "(time:inXSDDate|time:inXSDDateTimeStamp|time:inXSDDateTime)"
    query = f"""SELECT (COUNT(DISTINCT ?id) AS ?n) WHERE {{
  GRAPH <http://data.europa.eu/949/graph/0080> {{ ?op a era:OperationalPoint ; era:uopid ?id .
    OPTIONAL {{ ?op era:validity/time:hasBeginning/{bounds} ?b }}
    OPTIONAL {{ ?op era:validity/time:hasEnd/{bounds} ?e }} }}
  FILTER((!BOUND(?b) || SUBSTR(STR(?b), 1, 10) <= "{today}") && (!BOUND(?e) || SUBSTR(STR(?e), 1, 10) >= "{today}"))
}}"""
    n = (await rows(server, query, "rinf-plus"))[0]["n"]
    assert abs(n - 9635) <= 9635 * 0.02, (
        f"DB InfraGO (graph/0080) has {n} operational points in force on {today}, expected 9,635 within 2 %")


async def test_describe_maximum_permitted_speed(server):
    d = result(await server.call_tool("describe_term", {"term": "era:maximumPermittedSpeed"}))
    assert "gap" not in d, f"describe_term did not answer for era:maximumPermittedSpeed: {d.get('message')}"
    assert d.get("rinf_index") == ["1.1.1.1.2.5"], f"RINF index changed: {d.get('rinf_index')}"
    assert d.get("d2_index") == ["3.1.4"], f"TSI OPE Appendix D2 index changed: {d.get('d2_index')}"
    assert d.get("used_in_rcc") is True, f"no longer flagged as used in RCC: {d.get('used_in_rcc')}"


async def test_federated_join_rinf_to_ocr_kg(server):
    # The infrastructure manager of Köln Hbf in RINF, named by the Organisation Codes Register.
    query = """SELECT DISTINCT ?code ?name WHERE {
  { SELECT DISTINCT ?code WHERE { GRAPH <http://data.europa.eu/949/graph/0080> {
      ?op a era:OperationalPoint ; era:uopid "DE000KK" ;
          (era:infrastructureManager|era:primaryLocation/era:infrastructureManager)/(era:organisationCode|era:roleOf/era:organisationCode) ?code } } }
  SERVICE <repository:OCR-KG> { ?b era:organisationCode ?code ; foaf:name ?name }
}"""
    found = await rows(server, query, "rinf-plus")
    assert any(r["code"] == "0080" and "InfraGO" in str(r["name"]) for r in found), (
        f"the join of RINF's infrastructure manager of DE000KK with OCR-KG no longer gives 0080 DB InfraGO: {found}")


# UAT ERADIS-KG, because PROD ERADIS-KG refuses anonymous reads. Only the published graph is read
# (graph/eradis, not the drafts) and only counts are asked for. On 2026-12-29 it held 44,280 EC
# declarations and 48,117 NoBo certificates; the ranges leave room for growth, not for a lost or a
# doubled load.
@pytest.mark.parametrize(("cls", "low", "high"), [("ECDeclaration", 40_000, 60_000),
                                                  ("CertificationLevelDocument", 44_000, 65_000)])
async def test_eradis_document_counts(server, cls, low, high):
    query = f"""SELECT (COUNT(DISTINCT ?d) AS ?n) WHERE {{
  GRAPH <http://data.europa.eu/949/graph/eradis> {{ ?d a era:{cls} }} }}"""
    n = (await rows(server, query, "ERADIS-KG", "uat"))[0]["n"]
    assert low <= n <= high, f"UAT ERADIS-KG holds {n} era:{cls}, expected {low} to {high}"


async def test_eradis_certificate_iris(server):
    # The reload of November 2026 moved certificates from .../cld-NoBoCert/N to .../evidence/cld/N.
    query = """SELECT (COUNT(DISTINCT ?d) AS ?n) WHERE {
  GRAPH <http://data.europa.eu/949/graph/eradis> { ?d a era:CertificationLevelDocument
    FILTER(!STRSTARTS(STR(?d), "http://data.europa.eu/949/evidence/cld/")) } }"""
    n = (await rows(server, query, "ERADIS-KG", "uat"))[0]["n"]
    assert n == 0, f"{n} certificates on UAT ERADIS-KG are not under .../949/evidence/cld/: the IRI scheme changed"
