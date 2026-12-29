"""The ontology version, the release files and the published catalogue, live.

Run: ERA_LIVE=1 .venv/bin/pytest tests/contract
Measured on 2026-12-29: PROD, UAT and TST all say v4.0.2.
"""
import json
import os
import re

import pytest
from rdflib import OWL, Graph

from era_mcp.config import Settings
from era_mcp.releases import ReleaseFiles
from era_mcp.server import build
from era_mcp.sparql import Client

pytestmark = [pytest.mark.live,
              pytest.mark.skipif(os.environ.get("ERA_LIVE") != "1", reason="set ERA_LIVE=1 to query ERA's endpoints")]


def settings(tmp_path):
    return Settings(cache_dir=str(tmp_path), concurrency=2, timeout_s=60)


def releases(tmp_path, **kwargs):
    s = settings(tmp_path)
    return ReleaseFiles(s, Client(s, environ={}), **kwargs)


@pytest.mark.parametrize("env", ["prod", "uat"])
async def test_version(tmp_path, env):
    assert re.match(r"v\d+\.\d+", await releases(tmp_path).version(env))


async def test_answers_name_the_version(tmp_path):
    s = settings(tmp_path)
    server = build(s, Client(s, environ={}))
    res = await server.call_tool("find_terms", {"text": "1.1.1.1.2.5"})
    sc = getattr(res, "structured_content", None) or getattr(res, "structuredContent", None)
    d = sc if sc is not None else json.loads(res.content[0].text)
    assert re.match(r"v\d+\.\d+", d.get("result", d)["provenance"]["ontology_version"])


async def test_ontology_is_cached_and_parses(tmp_path):
    r = releases(tmp_path)
    text = await r.turtle("prod", "ontology")
    g = Graph().parse(data=text, format="turtle")
    version = await r.version("prod")
    assert str(next(g.objects(predicate=OWL.versionInfo))) == version
    cached = list((tmp_path / "prod" / version).glob("ontology-*.ttl"))
    assert len(cached) == 1
    assert int(cached[0].stem.split("-")[1]) == len(g)
    assert await r.turtle("prod", "ontology") == text


async def test_published_catalogue_and_queries(tmp_path):
    r = releases(tmp_path, use_checkout=False)
    c = await r.catalogue()
    assert c["source"].startswith("https://raw.githubusercontent.com/")
    speed = next(p for p in c["parameters"] if p["name"] == "maximumPermittedSpeed")
    assert "1.1.1.1.2.5" in speed["numbers"]
    assert "SELECT" in await r.query_text("routebook", "d2-catalogue")
