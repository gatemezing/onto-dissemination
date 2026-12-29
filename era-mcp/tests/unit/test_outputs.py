"""Typed output schemas (design rule 6), and answers that do not match them (no network)."""
import pytest
from mcp.server.mcpserver import MCPServer

from era_mcp import outputs
from era_mcp.config import Settings
from era_mcp.server import build, checked

TYPED = {"find_terms": "terms", "describe_term": "shapes", "concepts": "concepts", "class_profile": "properties",
         "shapes": "property_shapes", "organisation": "organisations", "operational_points": "operational_points",
         "vehicle_types": "vehicle_types", "registers": "registers", "sparql": "next_cursor",
         "lint_sparql": "read_only", "find_places": "places", "describe_place": "parameters"}


async def test_every_tool_lists_a_typed_output_schema():
    tools = {t.name: t for t in await build(Settings()).list_tools()}
    for name, field in TYPED.items():
        schema = tools[name].output_schema
        assert schema["type"] == "object" and schema.get("additionalProperties") is True, name
        props = schema["properties"]
        assert field in props and "gap" in props and "provenance" in props, name
        assert not schema.get("required"), name  # an answer is a result or a gap: nothing is required


async def test_the_sparql_schema_types_its_paging_fields():
    tool = next(t for t in await build(Settings()).list_tools() if t.name == "sparql")
    props = tool.output_schema["properties"]
    assert props["row_count"]["type"] == "integer" and props["truncated"]["type"] == "boolean"
    assert {"type": "null"} in props["next_cursor"]["anyOf"]


def test_values_may_be_one_or_several():
    out = {"organisations": [{"code": "0087", "name": ["Sncf Réseau", "LD4RAIL SNCF"], "address": None}],
           "truncated": False}
    assert outputs.conform(out, outputs.OrganisationOutput) == out


def test_a_mismatching_field_is_renamed_not_lost(caplog):
    out = {"operational_points": [{"uopid": "X", "type": "not a list"}], "truncated": False,
           "notes": ["kept"]}
    fixed = outputs.conform(dict(out), outputs.OperationalPointsOutput)
    assert "operational_points" not in fixed
    assert fixed["operational_points_unchecked"] == out["operational_points"]
    assert fixed["notes"][0] == "kept" and "operational_points_unchecked" in fixed["notes"][1]
    assert "does not match" in caplog.text


def test_a_gap_passes_every_schema():
    gap = {"gap": "not_reachable", "message": "…", "reason": "timeout", "provenance": {"environment": "prod"}}
    for name in dir(outputs):
        if name.endswith("Output"):
            assert outputs.conform(dict(gap), getattr(outputs, name)) == gap, name


async def test_a_tool_answer_that_breaks_its_schema_still_arrives():
    # Without the fallback the SDK refuses this answer and the call fails ("Error executing tool").
    server = MCPServer("t")

    @server.tool()
    @checked
    async def points() -> outputs.OperationalPointsOutput:
        return {"operational_points": [{"uopid": "X", "infrastructure_manager": 7}], "truncated": False}

    res = await server.call_tool("points", {})
    assert not getattr(res, "is_error", False)
    assert res.structured_content["operational_points_unchecked"][0]["uopid"] == "X"
    assert "operational_points_unchecked" in res.structured_content["notes"][0]


@pytest.mark.parametrize("bad", [{"truncated": "maybe"}, {"row_count": "many"}])
def test_structural_fields_are_checked(bad):
    fixed = outputs.conform(dict(bad), outputs.SparqlOutput)
    assert next(iter(bad)) + "_unchecked" in fixed
