"""The change log records and what they build. Needs the ERA files in .sources/: `changelog_records.py fetch`.

    python3 -m pytest -q tests
"""
import argparse, collections, copy, json, pathlib, sys

import pytest, yaml, pyshacl
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDF, SKOS

HERE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "scripts"))
import build_changelog as b          # noqa: E402
import changelog_records as cr       # noqa: E402

SOURCES = HERE / ".sources"
pytestmark = pytest.mark.skipif(not (SOURCES / "ontology.ttl").exists(), reason="run `changelog_records.py fetch` first")
PROV = "http://www.w3.org/ns/prov#"
ADMS_STATUS = URIRef("http://www.w3.org/ns/adms#status")


@pytest.fixture(scope="session")
def era():
    findings = collections.defaultdict(list)
    findings["prefix conflicts"] = set()
    turtle = {f: SOURCES / f.replace("/", "__") for f in b.SOURCE_FILES if f.endswith(".ttl")}
    return b.Terms(turtle, findings), b.PriorOntologies(SOURCES, findings)


@pytest.fixture(scope="session")
def records():
    return cr.load_records(cr.DEFAULTS["records"])


def resolve(records, era):
    return cr.Resolver(records, *era, cr.context())


@pytest.fixture(scope="session")
def built(records, era):
    r = resolve(records, era)
    return r, cr.graph_of(r)


@pytest.fixture(scope="session")
def from_markdown():
    src = b.load_sources(SOURCES)
    return src, b.build(src, "2026-12-05")[0]


def core(g):
    """The change log without the provenance of the build that made it, which differs by design."""
    prov = {URIRef(str(b.GRAPH))} | set(g.subjects(RDF.type, URIRef(PROV + "Activity"))) | \
        set(g.subjects(RDF.type, URIRef(PROV + "SoftwareAgent"))) | set(g.subjects(URIRef(PROV + "wasGeneratedBy"), None))
    return {t for t in g if t[0] not in prov}


def replacements(g):
    """The triples that say which term replaces which: in the records only, CHANGELOG.md has no place for them."""
    nodes = set(g.subjects(RDF.type, b.CHG.TermReplacement))
    return {t for t in g if t[0] in nodes or t[2] in nodes}


def errors_of(records):
    return cr.validate(records, cr.context())[0]

# ------------------------------------------------------------------------------------------- the records


def test_the_records_are_valid(records, from_markdown):
    errors, _, ok = cr.validate(records, cr.context())
    assert errors == []
    src, _ = from_markdown
    assert len(ok) == len(records) == len(_parsed(src["changelog"])[0])    # one per release of CHANGELOG.md at the pin


def test_dates_stay_strings():
    assert yaml.load("issued: 2026-11-23\nreleased_at: 2026-11-23T18:31:21Z", Loader=cr.Loader) == \
        {"issued": "2026-11-23", "released_at": "2026-11-23T18:31:21Z"}


def test_the_controlled_values_are_the_concepts_of_the_vocabulary():
    schema = json.loads(cr.SCHEMA.read_text(encoding="utf-8"))["$defs"]["change"]["properties"]
    concepts = Graph().parse(HERE / "vocabulary" / "chg-concepts.ttl")
    for field, ns in (("type", b.CT), ("components", b.CP), ("areas", b.AR)):
        in_scheme = {str(c)[len(str(ns)):] for c in concepts.subjects(RDF.type, SKOS.Concept) if str(c).startswith(str(ns))}
        assert set(schema[field]["items"]["enum"]) == in_scheme, field


def test_every_controlled_value_maps_to_its_concept():
    # A value that is also a term of the context maps to that term, not to the concept: `xsd2rdf` is a component
    # and a prefix. The context redefines it within the scope of `components`; this keeps every value honest.
    ctx = cr.context()
    schema = json.loads(cr.SCHEMA.read_text(encoding="utf-8"))["$defs"]["change"]["properties"]
    for field, ns, prop in (("type", b.CT, b.CHG.changeType), ("components", b.CP, b.CHG.component), ("areas", b.AR, b.CHG.area)):
        for value in schema[field]["items"]["enum"]:
            doc = {"@context": ctx, "@id": "http://example.org/x", field: [value]}
            got = set(Graph().parse(data=json.dumps(doc), format="json-ld").objects(None, prop))
            assert got == {ns[value]}, (field, value, got)


@pytest.mark.parametrize("mutate, expected", [
    (lambda r: r["change_sets"][0]["changes"][0].update(type=["add"]), "is not one of"),
    (lambda r: r["change_sets"][0].update(revision="2026-13-01"), "is not a date"),
    (lambda r: r["change_sets"][0]["changes"].append(copy.deepcopy(r["change_sets"][0]["changes"][0])), "the same identifier"),
    (lambda r: r["change_sets"][0]["changes"][0].update(text="NOT BACKWARD COMPATIBLE - x"), "set breaking: true"),
    (lambda r: r["change_sets"][0]["changes"][0].update(reported_by="internal", fixed_in="xsd2rdf"), "as a list or as a table"),
    (lambda r: r["change_sets"][0]["changes"][0].update(terms=["foo:bar"]), "is not declared in mapping/context.jsonld"),
    (lambda r: r["change_sets"][0]["changes"][0].update(terms=["skos:Concept"]), "is not an ERA term"),
    (lambda r: r["change_sets"][0]["changes"][0].update(terms=["era:A"], replacements=[{"replaced": "era:A", "by": ["era:B"]}]),
     "era:B is not in terms"),
    (lambda r: r["change_sets"][0]["changes"][0].update(terms=["era:A"], replacements=[{"replaced": "era:A", "by": ["era:A"]}]),
     "replaces itself"),
    (lambda r: r["change_sets"][0]["changes"][0].update(terms=["era:A", "era:B", "era:C"], replacements=[
        {"replaced": "era:A", "by": ["era:B"]}, {"replaced": "era:A", "by": ["era:C"]}]), "is replaced twice"),
    (lambda r: r["change_sets"][0]["changes"][0].update(replacements=[{"replaced": "era:A"}]), "'by' is a required property"),
    (lambda r: r["change_sets"].append({"changes": [{"text": "x", "type": ["added"], "components": ["ontology"],
                                                     "areas": ["rinf"]}]}), "put it first"),
    (lambda r: r["change_sets"][0].update(rc=9), "is not one of the release candidates"),
    (lambda r: r.update(version="v3.2.9"), "is named"),
    (lambda r: r.update(color="blue"), "Additional properties are not allowed"),
])
def test_invalid_records_are_refused(records, mutate, expected):
    recs = [(f, copy.deepcopy(r)) for f, r in records]
    i = next(i for i, (f, r) in enumerate(recs) if r["version"] == "v3.2.0")   # sections and revisions, no rc
    mutate(recs[i][1])
    errors = errors_of(recs)
    assert any(expected in e for e in errors), errors


def test_only_the_newest_version_can_be_unreleased(records):
    recs = [(f, copy.deepcopy(r)) for f, r in records]
    for _, r in recs:
        if r["version"] in ("v3.3.4", "v4.0.0"):
            r.pop("issued")
    assert any("more than one version without a release date" in e for e in errors_of(recs))

# ------------------------------------------------------------------------------------------- what they build


def test_the_records_build_the_change_log_that_changelog_md_gives(built, from_markdown):
    """The YAML records lose nothing: the graph is the one the Markdown converter builds, triple for triple,
    plus the replacements, which the records add."""
    _, g = built
    _, g_md = from_markdown
    assert len(core(g)) > 3000
    assert core(g) - replacements(g) == core(g_md)


def _parsed(text):
    findings = collections.defaultdict(list)
    for k in ("revision heading formats", "revision heading colon"):
        findings[k] = collections.Counter()
    findings["unparsed headings"] = set()
    releases, sets = b.parse_changelog(text, findings)
    return ([(r["version"], r["date"], [(c["n"], c["date"]) for c in r["rcs"]], r["notes"]) for r in releases],
            [(s["version"], s["rc"], s["section"], s["date"], bool(s["heading"]),
              [(e["text"], e["table"]) for e in s["entries"]]) for s in sets])


def test_changelog_md_reads_back_as_it_was_written(records, from_markdown):
    """The generated CHANGELOG.md has every release, release candidate, section, revision and entry of the
    original, in its order: only the heading forms and the indentation are made regular."""
    src, _ = from_markdown
    assert _parsed(cr.markdown_of(records)) == _parsed(src["changelog"])


def test_changelog_md_is_a_drop_in_replacement(records, from_markdown):
    """The Markdown converter, run on the generated CHANGELOG.md, gives the same change log."""
    src, g_md = from_markdown
    g = b.build(dict(src, changelog=cr.markdown_of(records)), "2026-12-05")[0]
    assert core(g) == core(g_md)


def test_the_outputs_are_what_the_records_build(records, era):
    a = argparse.Namespace(**{k: v for k, v in cr.DEFAULTS.items() if k != "records"})
    _, _, out = cr.build_all(a, records, *era, b.PINNED_REF)
    for path, (kind, text) in out.items():
        current = path.read_text(encoding="utf-8")
        assert (cr.same_graph(current, text) if kind == "graph" else current == text), f"{path.name}: run `changelog_records.py build`"


@pytest.mark.parametrize("name, old, new, seen", [
    ("vocabulary", '"change set"@en', '"group of entries"@en', "group of entries"),
    ("concepts", 'skos:prefLabel "Fixed"@en', 'skos:prefLabel "Corrected"@en', "Corrected"),
    ("shapes", '"A replacement belongs to exactly one change."', '"One change for each replacement."', "One change for each replacement."),
])
def test_the_viewer_follows_the_vocabulary_the_concepts_and_the_shapes(tmp_path, name, old, new, seen):
    text = b.MODEL_FILES[name].read_text(encoding="utf-8")
    assert text.count(old) == 1
    changed = tmp_path / "changed.ttl"
    changed.write_text(text.replace(old, new), encoding="utf-8")
    before, after = b.model_of(), b.model_of({**b.MODEL_FILES, name: changed})
    assert seen in json.dumps(after) and seen not in json.dumps(before)


def test_the_viewer_model_is_complete():
    m = b.model_of()
    assert len(m["terms"]) == 20 and all(x["label"] and x["definition"] for x in m["terms"])
    schema = json.loads(cr.SCHEMA.read_text(encoding="utf-8"))["$defs"]["change"]["properties"]
    for key, field in (("types", "type"), ("areas", "areas"), ("components", "components")):
        assert [x["id"] for x in m[key]] == schema[field]["items"]["enum"]
        assert all(x["label"] and x["definition"] for x in m[key])
    assert all(r["shape"] for r in m["rules"])
    assert {r["severity"] for r in m["rules"]} == {"Violation", "Warning"} and not any("{" in r["message"] for r in m["rules"])


def test_the_build_is_deterministic(records, era):
    a, b2 = resolve(records, era), resolve(records, era)
    assert cr.turtle_of(cr.graph_of(a)) == cr.turtle_of(cr.graph_of(b2))
    assert cr.header_of(a) == cr.header_of(b2)
    assert cr.markdown_of(records) == cr.markdown_of(records)


def test_no_key_or_value_falls_outside_the_mapping(built):
    """JSON-LD resolves an unmapped type or value against @base: it would show up as an IRI under id/changelog/."""
    _, g = built
    assert {o for o in g.objects(None, RDF.type)} == {b.CHG.Change, b.CHG.ChangeSet, b.CHG.TermReplacement, b.PROV.Entity, b.ADMS.Asset,
                                                    b.PROV.Activity, b.PROV.SoftwareAgent}
    typed = set(g.subjects(RDF.type, None))
    stray = {x for t in g for x in (t[0], t[2]) if str(x).startswith(b.RECORDS) and x not in typed}
    assert stray == set()


def test_the_change_log_conforms_to_its_shapes(built):
    _, g = built
    shapes = Graph().parse(HERE / "shapes" / "changelog-shapes.ttl")
    _, report, _ = pyshacl.validate(g, shacl_graph=shapes, ont_graph=Graph().parse(HERE / "vocabulary" / "chg-concepts.ttl"),
                                    advanced=True, allow_warnings=True)
    sh = "http://www.w3.org/ns/shacl#"
    violations = list(report.subjects(URIRef(sh + "resultSeverity"), URIRef(sh + "Violation")))
    assert violations == []


def test_a_rename_says_which_term_replaces_which(built):
    resolver, g = built
    pairs = {(str(g.value(x, b.CHG.replacedTerm)), str(n)) for x in g.subjects(RDF.type, b.CHG.TermReplacement)
             for n in g.objects(x, b.CHG.replacingTerm)}
    # one entry renames both: each old name goes with its own new one
    for old, new in (("additionalVehicleConditions", "additionalVehicleCondition"),
                     ("additionalOtherVehicleConditions", "additionalOtherVehicleCondition")):
        assert {n for o, n in pairs if o == b.ERA + old} == {b.ERA + new}
    assert resolver.still_declared == []


def test_a_split_builds_and_a_term_still_in_use_is_reported(records, era):
    last = cr.newest_released(records)
    tag = next_patch(last)
    terms = ["era:direction", "era:travelDirection", "era:tripDirection"]
    nxt = {"version": tag, "change_sets": [{"changes": [
        {"text": "Split `era:direction`.", "type": ["renamed"], "components": ["ontology"], "areas": ["telematics"], "terms": terms,
         "replacements": [{"replaced": terms[0], "by": terms[1:]}]}]}]}
    recs = records + [(cr.DEFAULTS["records"] / f"{tag}.yaml", nxt)]
    assert errors_of(recs) == []
    r = resolve(recs, era)
    g = cr.graph_of(r)
    x = g.value(None, b.CHG.replacedTerm, URIRef(b.ERA + "direction"))
    assert set(g.objects(x, b.CHG.replacingTerm)) == {URIRef(b.ERA + "travelDirection"), URIRef(b.ERA + "tripDirection")}
    assert r.still_declared == [f"{tag}: era:direction, replaced by era:travelDirection, era:tripDirection"]

# ------------------------------------------------------------------------------------------- the header link


def test_the_header_links_the_turtle_file_of_its_version(built, records):
    resolver, _ = built
    header = Graph().parse(cr.DEFAULTS["header"])
    ttl = URIRef(cr.PUBLISHED_TTL.format(version=cr.newest_released(records)))
    assert (URIRef(b.ERA), cr.VANN.changes, ttl) in header
    assert cr.ontology_problems(header, resolver) == []


def test_the_published_header_does_not_link_it_yet(built, era):
    resolver, _ = built
    problems = cr.ontology_problems(era[0].onto, resolver)    # ontology.ttl at the pinned tag, as ERA published it
    assert len(problems) == 1 and "does not link its change log" in problems[0]

# ------------------------------------------------------------------------------------------- the next release


def next_patch(version):
    major, minor, patch = (int(x) for x in version[1:].split("."))
    return f"v{major}.{minor}.{patch + 1}"


def test_a_release_being_prepared(records, era):
    """Between two releases the records hold the next version without a date: it builds, it conforms, and it is
    not taken for a release."""
    last = cr.newest_released(records)
    tag = next_patch(last)
    nxt = {"version": tag, "change_sets": [{"revision": "2026-12-04", "changes": [
        {"text": "Fixed the range of `era:rbcID`.", "type": ["fixed"], "components": ["ontology"], "areas": ["rinf"],
         "terms": ["era:rbcID"]}]}]}
    recs = records + [(cr.DEFAULTS["records"] / f"{tag}.yaml", nxt)]
    assert errors_of(recs) == []
    r = resolve(recs, era)
    g = cr.graph_of(r)
    v = URIRef(r.version_iri(tag))
    assert (v, ADMS_STATUS, URIRef(cr.UNDER_DEVELOPMENT)) in g and (v, b.DCT.issued, None) not in g
    assert (v, b.DCAT.previousVersion, URIRef(r.version_iri(last))) in g
    shapes = Graph().parse(HERE / "shapes" / "changelog-shapes.ttl")
    conforms, report, text = pyshacl.validate(g, shacl_graph=shapes, advanced=True, allow_warnings=True)
    assert not list(report.subjects(URIRef("http://www.w3.org/ns/shacl#resultSeverity"),
                                    URIRef("http://www.w3.org/ns/shacl#Violation"))), text
    md = cr.markdown_of(recs)
    assert f"## [{tag}] - Unreleased\n\n### Revision 2026-12-04\n\n- Fixed the range of `era:rbcID`.\n" in md
    assert f'"{last}"' in cr.header_of(r)                   # the header is the newest release's
    assert cr.release_problems(r, tag) == [f"{tag}: the record has no release date (issued)"]
    assert cr.release_problems(r, last) == [f"{last}: not the newest version in the records ({tag})"]


def test_a_breaking_change_says_so_in_changelog_md():
    c = {"text": "Narrowed the range of `era:x`.", "breaking": True}
    assert cr.md_text(c) == "NOT BACKWARD COMPATIBLE - Narrowed the range of `era:x`."
    assert cr.md_text({"text": "NOT BACKWARD COMPATIBLE - y", "breaking": True}) == "NOT BACKWARD COMPATIBLE - y"

# ------------------------------------------------------------------------------------------- IRIs stay


def test_a_published_change_keeps_its_iri(records, era, built):
    _, published = built
    recs = [(f, copy.deepcopy(r)) for f, r in records]
    r = next(r for _, r in recs if r["version"] == "v3.3.3")
    c = r["change_sets"][0]["changes"][0]
    old_id = cr.change_id(c["text"])
    c["text"] = c["text"].replace("Removed", "Removed the")        # a typo fixed after the release
    problems = cr.since_problems(published, cr.graph_of(resolve(recs, era)))
    assert len(problems) == 1 and f"give it `id: {old_id}`" in problems[0]
    c["id"] = old_id
    assert cr.since_problems(published, cr.graph_of(resolve(recs, era))) == []

# ------------------------------------------------------------------------------------------- a release in PROD


def _answer(*rows):
    return {"results": {"bindings": [{k: {"type": "literal" if k == "info" else "uri", "value": v} for k, v in r.items()}
                                     for r in rows]}}


def test_the_release_prod_serves_is_read_from_its_header():
    iri = str(b.version_iri("v4.0.1"))
    got = cr.prod_release_of(_answer({"info": "v4.0.1", "iri": iri, "prior": str(b.version_iri("v4.0.0"))}))
    assert got == {"version": "v4.0.1", "version_iri": iri, "prior_version": str(b.version_iri("v4.0.0"))}
    for rows, expected in [
        ([], "0 owl:versionInfo values"),
        ([{"info": "v4.0.1", "iri": iri}, {"info": "v4.0.0", "iri": iri}], "2 owl:versionInfo values"),
        ([{"info": "4.0.1", "iri": iri}], "not a release tag"),
        ([{"info": "v4.0.0", "iri": str(b.version_iri("v4.0.0-rc.4"))}], "but owl:versionIRI is"),   # UAT, 14 Nov 2026
        ([{"info": "v4.0.1"}], "owl:versionIRI is missing"),
    ]:
        with pytest.raises(ValueError, match=expected):
            cr.prod_release_of(_answer(*rows))


def test_what_a_release_in_prod_means_for_the_records(records):
    last = cr.newest_released(records)
    assert cr.prod_state(last, records) == "up to date"
    assert cr.prod_state(next_patch(last), records) == "new"
    prepared = records + [(cr.DEFAULTS["records"] / f"{next_patch(last)}.yaml", {"version": next_patch(last)})]
    assert cr.prod_state(next_patch(last), prepared) == "in preparation"
    assert cr.newest_released(prepared) == last


def test_an_update_adds_only_the_releases_without_a_record(records, from_markdown):
    """What `prod --update` adds when the newest release has no record: that release alone, with the entries of
    CHANGELOG.md, valid with the others. The records already there are not touched."""
    src, _ = from_markdown
    migrated, _ = cr.migrated_records(src)
    last = cr.newest_released(records)
    before = [(f, r) for f, r in records if r["version"] != last]
    added = cr.missing_records(migrated, before)
    assert [v for v, _ in added] == [last]
    texts = lambda r: [c["text"] for s in r.get("change_sets", []) for c in s["changes"]]
    assert texts(added[0][1]) == texts(dict(records)[cr.DEFAULTS["records"] / f"{last}.yaml"])
    assert errors_of(before + [(cr.DEFAULTS["records"] / f"{last}.yaml", added[0][1])]) == []
    assert cr.missing_records(migrated, records) == []
    assert cr.entry_differences({r["version"]: r for _, r in records}, migrated) == []


def test_new_prefixes_come_from_the_release_and_never_capture_a_value():
    ctx = cr.context()
    rec = {"version": "v9.0.0", "change_sets": [{"changes": [
        {"text": "x", "terms": ["era-new:A", "era:rbcID", "rinf:B", "era-none:C"], "mentions": ["xsd:string"]}]}]}
    add, problems = cr.new_prefixes([("v9.0.0", rec)], ctx, {"era-new": "http://data.europa.eu/949/concepts/new/",
                                                            "rinf": "http://data.europa.eu/949/rinf/"})
    assert add == {"era-new": "http://data.europa.eu/949/concepts/new/"}
    assert any(p.startswith("rinf: also a controlled value") for p in problems)      # it would capture the area rinf
    assert any(p.startswith("era-none: used in the new entries, declared neither") for p in problems)
    text = cr.CONTEXT.read_text(encoding="utf-8")
    assert cr.context_with(text, {}) == text
    out = cr.context_with(text, add)
    assert json.loads(out)["@context"]["era-new"] == add["era-new"]
    assert [l for l in out.splitlines() if l not in text.splitlines()] == ['    "era-new": "http://data.europa.eu/949/concepts/new/",']
