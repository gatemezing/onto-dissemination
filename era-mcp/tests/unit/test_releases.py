"""The ontology version, the release-file cache, the catalogue and the query resources (no network)."""
import json
import re
from urllib.parse import unquote_plus

import httpx
import pytest

from era_mcp.config import Settings
from era_mcp.releases import CATALOGUE, QUERY_SETS, ReleaseFiles, checkout_root, parse_catalogue, safe_name
from era_mcp.server import build
from era_mcp.sparql import Client

CATALOG_JS = """const META = {"endpoint":"https://example.org/rinf","snapshot":"2030-01-01","graphPrefix":"g/","datasets":1};
const COUNTRIES = [{"c":"FRA","l":"France","g":["0087"]}];
const DEPRECATED = {"parameters":[]};
const CATALOG = [{"u":"http://data.europa.eu/949/x","n":"x","i":["1.1"],"l":"X","k":"D","loc":"part","s":3}];
"""


def select(var, *values):
    return httpx.Response(200, json={"head": {"vars": [var]}, "results": {"bindings": [
        {var: {"type": "literal", "value": v}} for v in values]}})


class Endpoint:
    """A mocked ERA-Onto, with the queries it was sent."""

    def __init__(self, version="v9.9.9", size="1"):
        self.version, self.size, self.sent = version, size, []

    def __call__(self, request):
        q = unquote_plus(request.content.decode())
        self.sent.append(q)
        if "versionInfo" in q:
            return select("v", *([self.version] if self.version else []))
        if "COUNT(*)" in q:
            return select("n", self.size)
        if "CONSTRUCT" in q:
            return httpx.Response(200, text=f"<urn:s> <urn:p> {self.size} .\n")
        return select("x")

    def count(self, word):
        return sum(word in q for q in self.sent)


def files(tmp_path, endpoint, **kwargs):
    settings = Settings(cache_dir=str(tmp_path / "cache"))
    client = Client(settings, transport=httpx.MockTransport(endpoint), environ={})
    return ReleaseFiles(settings, client, **kwargs)


def server(tmp_path, endpoint):
    settings = Settings(cache_dir=str(tmp_path / "cache"))
    return build(settings, Client(settings, transport=httpx.MockTransport(endpoint), environ={}))


def result(res):
    sc = getattr(res, "structured_content", None) or getattr(res, "structuredContent", None)
    d = sc if sc is not None else json.loads(res.content[0].text)
    return d.get("result", d)


async def read(s, uri):
    return list(await s.read_resource(uri))[0].content


def test_cache_dir_setting():
    assert Settings.from_env({}).cache_dir == "~/.cache/era-mcp"
    assert Settings.from_env({"ERA_CACHE_DIR": "/x/y"}).cache_dir == "/x/y"


def test_safe_names():
    assert safe_name("../../etc/passwd") == "etc_passwd"
    assert safe_name("v4.0.2") == "v4.0.2"
    assert safe_name("..") == "unknown" and "/" not in safe_name("a/b | c")


async def test_version_is_read_once(tmp_path):
    e = Endpoint()
    f = files(tmp_path, e)
    assert [await f.version("prod"), await f.version("prod")] == ["v9.9.9", "v9.9.9"]
    assert e.count("versionInfo") == 1
    assert await f.version("nowhere") is None


async def test_every_answer_names_the_version(tmp_path):
    e = Endpoint()
    s = server(tmp_path, e)
    d = result(await s.call_tool("sparql", {"query": "SELECT ?x WHERE { ?x a ?c }", "repository": "rinf-plus"}))
    assert d["provenance"]["ontology_version"] == "v9.9.9"
    d = result(await s.call_tool("find_terms", {"text": "nothing", "env": "uat"}))
    assert d["gap"] == "no_match" and d["provenance"]["ontology_version"] == "v9.9.9"
    d = result(await s.call_tool("organisation", {"code_or_name": "none"}))
    assert d["provenance"]["ontology_version"] == "v9.9.9"
    d = result(await s.call_tool("registers", {}))
    assert d["provenance"]["ontology_versions"] == {"prod": "v9.9.9", "uat": "v9.9.9", "tst": "v9.9.9", "dev": "v9.9.9"}


async def test_refused_request_asks_nothing(tmp_path):
    s = server(tmp_path, lambda r: pytest.fail("the endpoint must not be called"))
    d = result(await s.call_tool("sparql", {"query": "DROP ALL", "repository": "rinf-plus", "env": "uat"}))
    assert d["gap"] == "bad_request" and d["provenance"] == {"environment": "uat", "ontology_version": None}
    assert list(d)[0] == "notice"


async def test_unreadable_version_does_not_cost_the_answer(tmp_path):
    def handler(request):
        return httpx.Response(400, text="no") if "versionInfo" in unquote_plus(request.content.decode()) else select("x", "1")

    d = result(await server(tmp_path, handler).call_tool(
        "sparql", {"query": "SELECT ?x WHERE { ?x a ?c }", "repository": "rinf-plus"}))
    assert d["row_count"] == 1 and d["provenance"]["ontology_version"] is None


async def test_release_graph_is_cached_by_environment_and_version(tmp_path):
    e = Endpoint()
    f = files(tmp_path, e)
    first = await f.graph("prod", "ontology")
    path = tmp_path / "cache" / "prod" / "v9.9.9" / "ontology-1.ttl"
    assert path.read_text() == first
    assert await f.graph("prod", "ontology") == first and e.count("CONSTRUCT") == 1
    # a load of another size under the same version replaces the file
    e.size = "2"
    assert await f.graph("prod", "ontology") != first and e.count("CONSTRUCT") == 2
    assert [p.name for p in path.parent.iterdir()] == ["ontology-2.ttl"]
    text = await f.turtle("uat", "shacl")
    assert text.startswith("# Answer from the UAT") and "version v9.9.9" in text
    assert (tmp_path / "cache" / "uat" / "v9.9.9" / "shacl-2.ttl").is_file()


async def test_no_version_no_cache_and_only_release_graphs(tmp_path):
    e = Endpoint(version=None)
    f = files(tmp_path, e)
    await f.graph("prod", "skos")
    assert not (tmp_path / "cache").exists()
    with pytest.raises(ValueError):
        await f.graph("prod", "rinf/0080")
    with pytest.raises(ValueError):
        await f.graph("../x", "ontology")


async def test_a_version_from_the_endpoint_cannot_leave_the_cache(tmp_path):
    f = files(tmp_path, Endpoint(version="../../../escape"))
    await f.graph("prod", "ontology")
    written = [p for p in tmp_path.rglob("*.ttl")]
    assert len(written) == 1 and written[0].parent.parent == tmp_path / "cache" / "prod"


def test_parse_catalogue():
    c = parse_catalogue("<script>\n" + CATALOG_JS + "</script>")
    assert c["snapshot"] == "2030-01-01" and c["parameters"][0]["numbers"] == ["1.1"]
    assert c["parameters"][0]["hop"] == "part" and c["countries"][0]["country"] == "FRA"
    with pytest.raises(ValueError):
        parse_catalogue("<html></html>")


async def test_catalogue_and_queries_from_the_checkout(tmp_path):
    s = server(tmp_path, lambda r: pytest.fail("no network from a checkout"))
    c = json.loads(await read(s, "era://catalogue/rinf-parameters"))
    assert c["source"] == f"checkout: {CATALOGUE}" and len(c["parameters"]) > 200
    index = json.loads(await read(s, "era://queries"))["sets"]
    assert set(index) == {"rcc", "routebook"} and index["rcc"]["measured_on"]
    assert "SELECT" in await read(s, "era://queries/rcc/sections-for-line")
    assert "Measured" in await read(s, "era://queries/routebook/README")


async def test_the_readme_tables_list_every_query(tmp_path):
    index = (await files(tmp_path, Endpoint()).query_index())["sets"]
    for name, folder in QUERY_SETS.items():
        assert {q["name"] for q in index[name]["queries"]} == {p.stem for p in (checkout_root() / folder).glob("*.rq")}


async def test_installed_outside_the_repository(tmp_path):
    asked = []

    def web(request):
        url = str(request.url)
        asked.append(url)
        if url.endswith("catalog.generated.js"):
            return httpx.Response(200, text=CATALOG_JS)
        if url.endswith("rcc/README.md") or url.endswith("routebook/README.md"):
            return httpx.Response(200, text="| `a-query.rq` | does | **1 s** |\n")
        if url.endswith("rcc/a-query.rq"):
            return httpx.Response(200, text="ASK {}")
        return httpx.Response(404)

    f = files(tmp_path, Endpoint(), transport=httpx.MockTransport(web), use_checkout=False)
    c = await f.catalogue()
    assert c["source"].startswith("https://raw.githubusercontent.com/") and c["snapshot"] == "2030-01-01"
    await f.catalogue()
    assert len(asked) == 1  # fetched once
    assert await f.query_text("rcc", "a-query.rq") == "ASK {}"
    for bad in ("../secret", "other"):
        with pytest.raises(ValueError):
            await f.query_text("rcc", bad)
    with pytest.raises(ValueError):
        await f.query_text("..", "a-query")
    assert not any("secret" in u or "other" in u for u in asked)


async def test_catalogue_falls_back_to_the_published_page(tmp_path):
    def web(request):
        if "github.io" in str(request.url):
            return httpx.Response(200, text="<script>\n" + CATALOG_JS + "</script>")
        return httpx.Response(404)

    f = files(tmp_path, Endpoint(), transport=httpx.MockTransport(web), use_checkout=False)
    assert "github.io" in (await f.catalogue())["source"]
