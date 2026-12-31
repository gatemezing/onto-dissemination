"""CQ10 to CQ15 against the YAML records: each answer is computed a second time, without SPARQL. Needs the ERA files in
.sources/: `changelog_records.py fetch`.

    python3 -m pytest -q tests/test_queries.py
"""
import pathlib, re, sys

import pytest
from rdflib import Graph

HERE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "scripts"))
import build_changelog as b          # noqa: E402
import changelog_records as cr       # noqa: E402

SOURCES = [HERE / ".sources" / f for f in ("ontology.ttl", "era-shapes.ttl", "era-skos.ttl")]
needs_sources = pytest.mark.skipif(not SOURCES[0].exists(), reason="run `changelog_records.py fetch` first")
PREFIXES = cr.prefixes(cr.context())


def iri(curie):
    p, local = curie.split(":", 1)
    return PREFIXES[p] + local


@pytest.fixture(scope="module")
def graph():
    g = Graph()
    for f in [HERE / "data/changelog.ttl", HERE / "vocabulary/chg.ttl", HERE / "vocabulary/chg-concepts.ttl", *SOURCES]:
        g.parse(f, format="turtle")
    return g


def ask(g, n, **swap):
    q = next((HERE / "queries").glob(f"cq{n}-*.rq")).read_text(encoding="utf-8")
    for old, new in swap.values():
        assert q.count(old) == 1
        q = q.replace(old, new)
    return [{str(k): str(v) for k, v in r.asdict().items()} for r in g.query(q)]


def changes(after=None):
    """(version, change set, change) of the releases after a version."""
    return [(r["version"], s, c) for _, r in cr.load_records(cr.DEFAULTS["records"])
            if after is None or b.semver_key(r["version"]) > b.semver_key(after)
            for s in r.get("change_sets", []) for c in s["changes"]]


def test_every_query_is_run_by_check_and_listed_in_the_readme():
    names = sorted((f.stem for f in (HERE / "queries").glob("*.rq")), key=lambda n: int(re.match(r"cq(\d+)-", n)[1]))
    assert [int(re.match(r"cq(\d+)-", n)[1]) for n in names] == list(range(1, 16))
    check, readme = ((HERE / f).read_text(encoding="utf-8") for f in ("scripts/check.py", "README.md"))
    for n in names:
        assert f'("{n}"' in check and f"(queries/{n}.rq)" in readme, n


@needs_sources
def test_cq4_lists_a_replaced_term_whatever_the_change_type(graph):
    gone = " ".join(r["termsGone"] for r in ask(graph, 4))
    assert "shapes/IsPrimaryLocationOfExactlyOneOP" in gone          # an entry typed as changed, not as renamed


@needs_sources
def test_cq10_gives_the_replacements_of_the_records(graph):
    want = {(v, iri(x["replaced"]), iri(n)) for v, _, c in changes("v3.3.4") for x in c.get("replacements", []) for n in x["by"]}
    rows = ask(graph, 10)
    assert want and {(r["release"], r["old"], r["new"]) for r in rows} == want
    assert all(r["current"] == r["new"] for r in rows)


@needs_sources
def test_cq10_follows_a_term_renamed_twice(graph):
    g = Graph()
    for t in graph:
        g.add(t)
    # the old name of era:TSI, renamed from a still older one
    older = """@prefix chg: <http://data.europa.eu/dy6/def/chg/> . @prefix era: <http://data.europa.eu/949/> .
        <urn:r> a chg:TermReplacement ; chg:replacedTerm era:OldestName ; chg:replacingTerm era:TechnicalSpecForInteroperability ."""
    g.parse(data=older, format="turtle")
    change = next(g.subjects(b.CHG.replacement, None))
    from rdflib import URIRef
    g.add((change, b.CHG.replacement, URIRef("urn:r")))
    row = next(r for r in ask(g, 10) if r["old"].endswith("OldestName"))
    assert row["new"].endswith("/TechnicalSpecForInteroperability") and row["current"].endswith("/TSI")


@needs_sources
def test_cq11_says_what_to_do_with_each_term(graph):
    rows = ask(graph, 11)
    got = {r["term"].rsplit("/", 1)[1]: (r["action"], r["useInstead"].rsplit("/", 1)[-1], r["changedIn"]) for r in rows}
    assert len(rows) == len(got) == 7                                 # one row for each term asked about
    assert got["TechnicalSpecForInteroperability"] == ("replace", "TSI", "v4.0.0")
    assert got["additionalVehicleConditions"] == ("replace", "additionalVehicleCondition", "v4.0.0")
    assert got["TractionVehicleShape"] == ("find another", "", "v4.0.0")
    assert got["letterMarking"][0] == "deprecated"
    assert got["passesThroughTunnel"][0] == "deprecated" and got["passesThroughTunnel"][1]    # dct:isReplacedBy
    assert got["cantDeficiency"] == ("review", "", "v4.0.0")
    assert got["gradient"] == ("nothing recorded", "", "")


@needs_sources
@pytest.mark.parametrize("since", ["v4.0.0", "v3.3.4", "v3.1.0"])
def test_cq12_cq13_cq14_find_every_shape_code_list_and_issue(graph, since):
    swap = {} if since == "v4.0.0" else {"since": ('"v4.0.0"', f'"{since}"')}
    recs = changes(since)
    terms = {(v, iri(t)) for v, _, c in recs for t in c.get("terms", [])}
    assert {(r["release"], b.ERA + r["shape"]) for r in ask(graph, 12, **swap)} == {(v, t) for v, t in terms if "/shapes/" in t}
    base = b.ERA + "concepts/"
    rows = ask(graph, 13, **swap)
    assert {(r["release"], f"{base}{r['list']}/{n}") for r in rows for n in r["names"].split()} == \
        {(v, t) for v, t in terms if t.startswith(base)}
    count = {}
    for v, _, c in recs:
        for i in c.get("issues", []):
            count[v, i] = count.get((v, i), 0) + 1
    assert {(r["release"], r["issue"]): int(r["changes"]) for r in ask(graph, 14, **swap)} == count


@needs_sources
@pytest.mark.parametrize("n", [1, 4, 5])
def test_cq15_gives_the_changes_of_one_release_candidate(graph, n):
    swap = {} if n == 5 else {"rc": ('"v4.0.0-rc.5"', f'"v4.0.0-rc.{n}"')}
    want = sorted(c["text"] for v, s, c in changes() if v == "v4.0.0" and s.get("rc") == n and not set(c["components"]) <= cr.TOOLING)
    rows = ask(graph, 15, **swap)
    assert want and sorted(r["text"] for r in rows) == want
    assert {(r["after"], r["finalRelease"]) for r in rows} == {("v3.3.4" if n == 1 else f"v4.0.0-rc.{n - 1}", "v4.0.0")}
