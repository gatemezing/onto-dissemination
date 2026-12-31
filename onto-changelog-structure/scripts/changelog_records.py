#!/usr/bin/env python3
"""The ERA ontology change log as YAML records, one file per release: the one source of changelog.ttl,
CHANGELOG.md, the ontology header annotations that link them, and the viewer. The viewer also shows the model: its
labels, terms and rules come from vocabulary/ and shapes/, so a change there needs a build too
(.github/workflows/changelog-rebuild.yml runs it on every branch).

    python3 -I scripts/changelog_records.py validate   the records: their structure (mapping/release.schema.json)
                                                        and the rules a schema cannot state
    python3 -I scripts/changelog_records.py build      write every output from the records
    python3 -I scripts/changelog_records.py check      exit 1 if an output is not what the records build (for CI)
    python3 -I scripts/changelog_records.py migrate    write records/ from CHANGELOG.md: the bootstrap, run once
    python3 -I scripts/changelog_records.py fetch      download the ERA files the build reads, at the tag in era-release.txt
    python3 -I scripts/changelog_records.py prod       which release PROD serves (ERA-Onto graph/ontology), against the records;
                                                        with --update, a newer one is recorded and the outputs rebuilt

How a record becomes RDF. The script resolves what a record leaves implicit: the IRIs, the chain of versions,
the labels, and whether each term it names is a class, a property or an annotation property. That gives a
JSON-LD document, and mapping/context.jsonld maps its keys to the vocabulary. The mapping is data: to change a
property, a concept scheme or a namespace, edit the context, not this script. CHANGELOG.md comes from the same
records through mapping/CHANGELOG.md.j2, the header annotations through mapping/ontology-header.ttl.j2.

Options of check:
    --since FILE        the change log published before (the base branch's or the last release's changelog.ttl):
                        a change set or change of a released version must keep its IRI
    --release vX.Y.Z    in a tag pipeline: that version is issued, and it is the newest
    --ontology FILE     an ontology.ttl whose header must link the change log of its version
Where things are (the defaults are this folder's; ERA's repository would pass its own paths):
    --records DIR  --ttl FILE  --md FILE  --header FILE|none  --viewer FILE|none
    --sources DIR       the ERA files, as `fetch` saves them (default .sources/)
    --repo DIR          or an ERA ontology checkout, read in place
Options of prod:
    --update            if PROD serves a release that has no record: fetch its files, add a record for each release of
                        its CHANGELOG.md that has none (the records already there are kept as they are), move
                        era-release.txt to it, and rebuild every output
    --endpoint URL      the SPARQL endpoint of ERA-Onto to read (default: PROD)
    --summary FILE      write what changed and what to review, in Markdown (the body of the pull request)
    --github-output FILE  append state=, prod_version=, records_version=, pinned=, updated= (GitHub Actions)
"""
import argparse, collections, datetime, hashlib, json, os, pathlib, re, shutil, sys, urllib.error, urllib.parse, urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))   # -I leaves the script's folder off the path
import build_changelog as b                                        # noqa: E402  (shared: Terms, typing, parsing)
import och_operations                                              # noqa: E402  (the edits between releases)

import jinja2, jsonschema, yaml                                    # noqa: E402
from rdflib import Graph, Namespace, URIRef                       # noqa: E402
from rdflib.namespace import OWL, RDF                              # noqa: E402

HERE = b.HERE
MAPPING = HERE / "mapping"
SCHEMA, CONTEXT = MAPPING / "release.schema.json", MAPPING / "context.jsonld"
DEFAULTS = {"records": HERE / "records", "ttl": HERE / "data" / "changelog.ttl", "md": HERE / "data" / "CHANGELOG.md",
            "header": HERE / "examples" / "ontology-header.ttl",
            "operations": HERE / "data" / "och-operations.ttl", "viewer": HERE / "ontology-changes.html"}

# Where ERA would publish each file of a version: in the ERA ontology repository, at the tag of the version.
# The header of ontology.ttl links the first one; the others are the provenance of the graph.
PUBLISHED_TTL = b.GITLAB + "/-/raw/{version}/changelog.ttl"
PUBLISHED_MD = b.GITLAB + "/-/blob/{version}/CHANGELOG.md"
PUBLISHED_RECORDS = b.GITLAB + "/-/tree/{version}/changelog"
PUBLISHED_RECORD = b.GITLAB + "/-/blob/{version}/changelog/{file}"
TOOL = "https://github.com/gatemezing/onto-dissemination/blob/main/onto-changelog-structure/scripts/changelog_records.py"
RECORDS_PAGE = "https://github.com/gatemezing/onto-dissemination/tree/main/onto-changelog-structure/records"
UNDER_DEVELOPMENT = "http://purl.org/adms/status/UnderDevelopment"
VANN = Namespace("http://purl.org/vocab/vann/")
TOOLING = {"telematics-pipeline", "xsd2rdf"}                      # as CQ5 counts "build tooling only"
BREAKING = re.compile(r"NOT BACKWARD COMPATIBLE|\*\*Breaking:\*\*")
MONTHS = "January February March April May June July August September October November December".split()

# ------------------------------------------------------------------------------------------- YAML

TIMESTAMP = "tag:yaml.org,2002:timestamp"


class Loader(yaml.SafeLoader):
    """Dates and times stay strings: the schema checks their form, the rules their meaning, and the mapping
    types them (xsd:date, xsd:dateTime). PyYAML would otherwise turn 2026-11-23 into a Python date."""


class Dumper(yaml.SafeDumper):
    """Writes the records the way people edit them: indented lists, long texts folded, short lists inline."""

    def increase_indent(self, flow=False, indentless=False):
        return super().increase_indent(flow, False)


for cls, base in ((Loader, yaml.SafeLoader), (Dumper, yaml.SafeDumper)):
    cls.yaml_implicit_resolvers = {k: [r for r in v if r[0] != TIMESTAMP] for k, v in base.yaml_implicit_resolvers.items()}


def _str(dumper, s):
    return dumper.represent_scalar("tag:yaml.org,2002:str", s, style=">" if len(s) > 72 and " " in s else None)


def _list(dumper, items):
    inline = all(isinstance(x, str) and re.fullmatch(r"[a-z0-9-]+", x) for x in items)
    return dumper.represent_sequence("tag:yaml.org,2002:seq", items, flow_style=inline)


Dumper.add_representer(str, _str)
Dumper.add_representer(list, _list)


def load_records(directory):
    """(path, record) for each records/*.yaml, oldest release first."""
    out = []
    for f in sorted(directory.glob("*.yaml")):
        out.append((f, yaml.load(f.read_text(encoding="utf-8"), Loader=Loader)))
    return sorted(out, key=lambda fr: b.semver_key(fr[1]["version"]) if isinstance(fr[1], dict) and re.fullmatch(
        r"v\d+\.\d+\.\d+", str(fr[1].get("version", ""))) else (0, 0, 0, 0))


def dump_record(record, comment):
    body = yaml.dump(record, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=110)
    return f"# yaml-language-server: $schema=../mapping/release.schema.json\n{comment}\n{body}"

# ------------------------------------------------------------------------------------------- the rules

def context():
    return json.loads(CONTEXT.read_text(encoding="utf-8"))["@context"]


def prefixes(ctx):
    return {k: v for k, v in ctx.items() if isinstance(v, str) and not k.startswith("@") and v.endswith(("/", "#"))}


def change_id(text):
    """The default identifier of a change: as build_changelog.py has always minted it."""
    return hashlib.sha1(re.sub(r"\s+", " ", text).strip().encode()).hexdigest()[:8]


def set_path(s):
    if s.get("id"):
        return s["id"]
    parts = ([f"rc.{s['rc']}"] if s.get("rc") else []) + ([b.slug(s["section"])] if s.get("section") else []) + \
            ([s["revision"]] if s.get("revision") else [])
    return "/".join(parts) or "notes"


def _date(x):
    try:
        return datetime.date.fromisoformat(x)
    except ValueError:
        return None


def validate(records, ctx):
    """Errors that stop a build, and warnings. The schema first; the rules only on files the schema accepts."""
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema)
    errors, warnings, ok = [], [], []
    for f, r in records:
        where = f.name
        errs = sorted(validator.iter_errors(r), key=lambda e: list(map(str, e.absolute_path)))
        for e in errs:
            path = "".join(f"[{p}]" if isinstance(p, int) else f".{p}" for p in e.absolute_path).lstrip(".")
            errors.append(f"{where}: {path or 'the file'}: {e.message}")
        if not errs:
            ok.append((f, r))
    known = prefixes(ctx)
    seen = {}
    stable = sorted((r["version"] for _, r in ok), key=b.semver_key)
    for f, r in ok:
        v, where = r["version"], f.name
        if f.stem != v:
            errors.append(f"{where}: the file of {v} is named {v}.yaml")
        if v in seen:
            errors.append(f"{where}: {v} is also recorded in {seen[v]}")
        seen[v] = where
        for key in ("issued",):
            if r.get(key) and not _date(r[key]):
                errors.append(f"{where}: {key}: {r[key]} is not a date")
        rcs = r.get("release_candidates", [])
        ns = [c["rc"] for c in rcs]
        if ns != list(range(1, len(ns) + 1)):
            errors.append(f"{where}: release candidates are numbered 1, 2, 3... in order, not {ns}")
        days = [_date(c["issued"]) for c in rcs]
        if None in days:
            errors.append(f"{where}: a release candidate date is not a date")
        elif days != sorted(days) or len(set(days)) < len(days) and False:
            errors.append(f"{where}: release candidates are dated in their order")
        if r.get("issued") and days and None not in days and max(days) > _date(r["issued"]):
            errors.append(f"{where}: a release candidate is dated after the release ({r['issued']})")
        for x in r.get("incompatible_with", []):
            if x not in seen and x not in stable:
                errors.append(f"{where}: incompatible_with {x}: no such version in the records")
            elif b.semver_key(x) >= b.semver_key(v):
                errors.append(f"{where}: incompatible_with {x}: not an earlier version")
        # the change sets: in an order CHANGELOG.md can show, each with its own IRI
        paths, order = set(), []
        for i, s in enumerate(r.get("change_sets", [])):
            at = f"{where}: change_sets[{i}]"
            if s.get("rc") and s["rc"] not in ns:
                errors.append(f"{at}: rc {s['rc']} is not one of the release candidates {ns}")
            if s.get("revision") and not _date(s["revision"]):
                errors.append(f"{at}: revision {s['revision']} is not a date")
            p = set_path(s)
            if p in paths:
                errors.append(f"{at}: a second change set {v}/{p}: merge them, or give one an id")
            paths.add(p)
            order.append((s.get("rc"), s.get("section"), s.get("revision")))
            table = {"reported_by" in c for c in s["changes"]}
            if len(table) > 1:
                errors.append(f"{at}: some changes have reported_by and fixed_in and some do not: "
                              "CHANGELOG.md shows a change set as a list or as a table")
            ids = set()
            for j, c in enumerate(s["changes"]):
                cat = f"{at}.changes[{j}]"
                cid = c.get("id") or change_id(c["text"])
                if cid in ids:
                    errors.append(f"{cat}: the same identifier {cid} twice in one change set (the same text?): give one an id")
                ids.add(cid)
                if BREAKING.search(c["text"]) and not c.get("breaking"):
                    errors.append(f"{cat}: the text says NOT BACKWARD COMPATIBLE: set breaking: true")
                if True in table and "|" in c["text"]:
                    errors.append(f"{cat}: a table row cannot contain |")
                for key in ("terms", "mentions"):
                    for t in c.get(key, []):
                        pfx = t.split(":", 1)[0]
                        if pfx not in known:
                            errors.append(f"{cat}.{key}: {t}: the prefix {pfx} is not declared in mapping/context.jsonld")
                        elif key == "terms" and not (known[pfx] + t.split(":", 1)[1]).startswith(b.ERA):
                            errors.append(f"{cat}.terms: {t} is not an ERA term: put it in mentions")
                errors += [f"{cat}.replacements: {m}" for m in _replacement_problems(c)]
        errors += [f"{where}: {m}" for m in _order_problems(order)]
    unreleased = [r["version"] for _, r in ok if not r.get("issued")]
    if len(unreleased) > 1:
        errors.append(f"more than one version without a release date: {', '.join(unreleased)}")
    if unreleased and stable and unreleased[0] != stable[-1]:
        errors.append(f"{unreleased[0]} has no release date, but it is not the newest version ({stable[-1]})")
    issued = [(_date(r["issued"]), r["version"]) for _, r in ok if r.get("issued") and _date(r["issued"])]
    by_version = [v for _, v in sorted(issued, key=lambda dv: b.semver_key(dv[1]))]
    by_date = [v for _, v in sorted(issued)]
    if by_version != by_date:
        warnings.append("the release dates are not in the order of the version numbers")
    for f, r in ok:
        broken = [c for s in r.get("change_sets", []) for c in s["changes"]
                  if c.get("breaking") and not set(c["components"]) <= TOOLING]
        if broken and not r.get("incompatible_with"):
            warnings.append(f"{f.name}: {len(broken)} changes are not backward compatible, and incompatible_with is empty")
    return errors, warnings, ok

def _replacement_problems(c):
    """What the schema cannot state about which term replaces which."""
    out, terms, olds = [], c.get("terms", []), [r["replaced"] for r in c.get("replacements", [])]
    for r in c.get("replacements", []):
        if r["replaced"] in r["by"]:
            out.append(f"{r['replaced']} replaces itself")
        out += [f"{t} is not in terms: a replaced or replacing term is one the change is about"
                for t in [r["replaced"], *r["by"]] if t not in terms]
    out += [f"{t} is replaced twice: give one item with every term in by" for t in sorted({t for t in olds if olds.count(t) > 1})]
    return out


# The order of the change sets must be one that CHANGELOG.md can show and read back. Within a release: the change
# sets that no release candidate published first, then each release candidate, newest first; within each, the
# change sets without a section first, then each section in one run; within each, the undated ones first.
def _order_problems(order):
    out = []
    rcs = [k[0] for k in order if k[0] is not None]
    if rcs != sorted(rcs, reverse=True):
        out.append("the change sets of each release candidate come together, newest release candidate first")
    for level, what in ((0, "release candidate"), (1, "section"), (2, "revision")):
        groups = collections.defaultdict(list)
        for k in order:
            groups[k[:level]].append(k[level])
        for parent, values in groups.items():
            runs = [x for i, x in enumerate(values) if i == 0 or x != values[i - 1]]
            if len(runs) != len(set(runs)):
                out.append(f"the change sets of one {what} are not together: {[x for x in runs if runs.count(x) > 1][0]}")
            if None in runs and runs[0] is not None:
                out.append(f"a change set without {what} comes after one with a {what}: CHANGELOG.md would file it under that "
                           f"{what}; put it first")
    return out

# ------------------------------------------------------------------------------------------- resolve

def versions_of(records):
    """Every release and release candidate, with the version before it and its release type: as build_changelog.py."""
    versions = {}
    for _, r in records:
        tag = r["version"]
        versions[tag] = {"tag": tag, "issued": r.get("issued"), "released_at": r.get("released_at"), "rc": None,
                         "final": tag, "notes": r.get("notes")}
        for c in r.get("release_candidates", []):
            t = f"{tag}-rc.{c['rc']}"
            versions[t] = {"tag": t, "issued": c["issued"], "released_at": c.get("released_at"), "rc": c["rc"],
                           "final": tag, "notes": None}
    stable = sorted((v for v in versions if "-rc." not in v), key=b.semver_key)
    for tag, v in versions.items():
        if v["rc"]:
            prev_rc = f"{v['final']}-rc.{v['rc'] - 1}"
            earlier = [s for s in stable if b.semver_key(s) < b.semver_key(v["final"])]
            v["prev"] = prev_rc if prev_rc in versions else (earlier[-1] if earlier else None)
        else:
            i = stable.index(tag)
            v["prev"] = stable[i - 1] if i else None
        m = re.match(r"v(\d+)\.(\d+)\.(\d+)", tag)
        v["type"] = "release-candidate" if v["rc"] else ("major" if m[2] == m[3] == "0" else "minor" if m[3] == "0" else "patch")
    return versions, stable


class Resolver:
    """Turns the records into the JSON-LD document that mapping/context.jsonld reads, and keeps what the other
    outputs need. Needs the ERA terms of the release (b.Terms) to type the terms the records name."""

    AFFECTED_KEY = {"affectedClass": "affected_class", "affectedProperty": "affected_property",
                    "affectedAnnotation": "affected_annotation", "affectedTerm": "affected_term"}

    def __init__(self, records, terms, prior, ctx):
        self.records, self.terms, self.prior, self.ctx = records, terms, prior, ctx
        self.prefixes = prefixes(ctx)
        self.versions, self.stable = versions_of(records)
        self.warnings, self.used_terms = [], set()
        self.still_declared = []            # replaced terms that the release read still declares
        self.nodes, self.sets, self.changes = [], [], []
        self.newest = self.stable[-1]
        self._resolve()

    def expand(self, curie):
        p, local = curie.split(":", 1)
        return self.prefixes[p] + local

    def version_iri(self, tag):
        return self.expand(f"release:{tag}")

    def _resolve(self):
        by_final = {r["version"]: r for _, r in self.records}
        for tag, v in sorted(self.versions.items(), key=lambda kv: b.semver_key(kv[0])):
            node = {"id": f"release:{tag}", "kind": ["Version", "Asset"], "label": f"ERA ontology {tag}", "version": tag,
                    "version_of": b.ERA, "release_type": v["type"]}
            if v["issued"]:
                node["issued"] = v["issued"]
            else:
                node["status"] = UNDER_DEVELOPMENT
            if v["released_at"]:
                node["released_at"] = v["released_at"]
            if v["prev"]:
                node["previous"] = f"release:{v['prev']}"
            if v["notes"]:
                node["version_notes"] = f"Release notes published on GitLab, not in CHANGELOG.md: {v['notes']}"
                node["see_also"] = v["notes"]
            if not v["rc"]:
                node["change_sets"] = [self._set(by_final[tag], s) for s in by_final[tag].get("change_sets", [])]
            self.nodes.append(node)
        self.nodes += self._provenance()

    def _set(self, r, s):
        tag = r["version"]
        rc_date = {c["rc"]: c["issued"] for c in r.get("release_candidates", [])}
        path = f"{tag}/{set_path(s)}"
        date = s.get("revision") or (rc_date.get(s["rc"]) if s.get("rc") else None)
        label = tag + (f" release candidate {s['rc']}" if s.get("rc") else "") + (f", {s['section']}" if s.get("section") else "") + \
            (f", revision of {s['revision']}" if s.get("revision") else (" release notes" if not s.get("rc") and not s.get("section") else ""))
        node = {"id": path, "kind": "ChangeSet", "label": label}
        if date:
            node["date"] = date
        if s.get("rc"):
            node["pre_released_in"] = f"release:{tag}-rc.{s['rc']}"
        set_index = len(self.sets)
        self.sets.append({"iri": self.expand_relative(path), "label": label, "version": tag,
                          "rc": f"{tag}-rc.{s['rc']}" if s.get("rc") else None, "section": s.get("section"), "date": date,
                          "heading": f"Revision {s['revision']}" if s.get("revision") else None})
        node["changes"] = [self._change(r, s, path, c, set_index) for c in s["changes"]]
        return node

    def expand_relative(self, path):
        return self.ctx["@base"] + path

    def _change(self, r, s, set_iri, c, set_index):
        path = f"{set_iri}/{c.get('id') or change_id(c['text'])}"
        node = {"id": path, "kind": "Change", "text": c["text"], "type": c["type"], "components": c["components"], "areas": c["areas"]}
        if c.get("breaking"):
            node["breaking"] = True
        prev_release = self.versions[r["version"]]["prev"]       # where a term this release removed last existed
        for t in c.get("terms", []):
            iri = self.expand(t)
            p = b.affected_property(self.terms.onto, iri)
            if p is None and iri not in self.terms.info:
                p = self.prior.affected_property(iri, prev_release)
                if not p:
                    self.warnings.append(f"{r['version']}: {t}: not in the ERA files read, nor a class or property of {prev_release}")
            node.setdefault(self.AFFECTED_KEY[p or "affectedTerm"], []).append(t)
        for x in c.get("replacements", []):
            # an IRI, not a blank node, so that two builds and two releases can be compared triple by triple
            node.setdefault("replacements", []).append({"id": f"{path}/replacement/{x['replaced'].replace(':', '/', 1)}",
                                                        "kind": "TermReplacement", "replaced": x["replaced"], "by": list(x["by"])})
            info = self.terms.info.get(self.expand(x["replaced"]))
            if info and not info.get("deprecated"):
                self.still_declared.append(f"{r['version']}: {x['replaced']}, replaced by {', '.join(x['by'])}")
        for key in ("mentions", "issues"):
            if c.get(key):
                node[key] = list(c[key])
        self.used_terms.update(self.expand(t) for t in c.get("terms", []) + c.get("mentions", []))
        self.changes.append({"iri": self.expand_relative(path), "set": set_index, "text": c["text"], "types": c["type"],
                             "components": c["components"], "areas": c["areas"], "breaking": bool(c.get("breaking")),
                             "terms": list(c.get("terms", [])), "mentions": list(c.get("mentions", [])),
                             "issues": list(c.get("issues", [])), "line": None,
                             **({"replacements": c["replacements"]} if c.get("replacements") else {})})
        return node

    def _provenance(self):
        n = self.newest
        records = [PUBLISHED_RECORD.format(version=n, file=f.name) for f, _ in self.records]
        build = f"build/{n}"
        used = records + [f"{b.GITLAB}/-/blob/{n}/{f}" for f in self.terms_files] + \
            [f"{b.GITLAB}/-/blob/{t}/ontology.ttl" for t in sorted(self.prior.used, key=b.semver_key)]
        return [
            {"id": str(b.GRAPH), "kind": "Entity", "title": "ERA ontology change log, structured",
             "summary": f"The change log of the ERA ontology up to {n}: change sets and changes with their dates, versions, "
                        "change types, affected terms and issues, built from the YAML records of each release. For the "
                        "releases up to v4.0.0, the records were bootstrapped from CHANGELOG.md, and the type, components, "
                        "areas and terms of each entry were derived by rule from its text.",
             "derived_from": records, "generated_by": build},
            {"id": build, "kind": "Activity", "label": f"Build of the ERA ontology change log at {n}, from its YAML records",
             "used": used, "associated_with": TOOL},
            {"id": TOOL, "kind": "SoftwareAgent"},
            {"id": PUBLISHED_MD.format(version=n), "kind": "Entity", "derived_from": records, "generated_by": build},
        ]

    terms_files = [f for f in b.SOURCE_FILES if f.endswith(".ttl")]

    def jsonld(self):
        return {"@context": self.ctx, "@graph": self.nodes}

# ------------------------------------------------------------------------------------------- outputs

def graph_of(resolver):
    parsed = Graph().parse(data=json.dumps(resolver.jsonld()), format="json-ld")
    g = Graph()
    for p, ns in (("chg", b.CHG), ("chgct", b.CT), ("chgrt", b.RT), ("chgcp", b.CP), ("chgar", b.AR), ("prov", b.PROV),
                  ("dct", b.DCT), ("dcat", b.DCAT), ("adms", b.ADMS), ("owl", OWL), ("rdfs", b.RDFS), ("xsd", b.XSD),
                  ("era", b.ERAN), ("era-sh", Namespace(b.ERA + "shapes/")), ("eracl", Namespace(b.RECORDS)),
                  ("release", Namespace(resolver.prefixes["release"]))):
        g.bind(p, ns)
    for t in parsed:
        g.add(t)
    return g


def turtle_of(g):
    body = g.serialize(format="turtle")
    body = body.decode() if isinstance(body, bytes) else body
    return ("# ERA ontology change log, structured - GENERATED by scripts/changelog_records.py from the YAML records in\n"
            "# records/, through mapping/context.jsonld. Do not edit: edit the records and rebuild. Vocabulary:\n"
            "# vocabulary/chg.ttl and vocabulary/chg-concepts.ttl. Proposed named graph: http://data.europa.eu/949/graph/changelog\n\n"
            + body)


def _env():
    return jinja2.Environment(loader=jinja2.FileSystemLoader(MAPPING), trim_blocks=True, lstrip_blocks=True,
                              keep_trailing_newline=True, undefined=jinja2.StrictUndefined, autoescape=False)


def markdown_model(records):
    releases = []
    for _, r in sorted(records, key=lambda fr: b.semver_key(fr[1]["version"]), reverse=True):
        rcs = {c["rc"]: c["issued"] for c in r.get("release_candidates", [])}
        sets = r.get("change_sets", [])
        with_rc = {s["rc"] for s in sets if s.get("rc")}
        # a release candidate with no entry of its own still has its heading, and its date
        ordered = [s for s in sets if not s.get("rc")]
        for n in sorted(rcs, reverse=True):
            ordered += [s for s in sets if s.get("rc") == n] if n in with_rc else [{"rc": n, "changes": []}]
        blocks, prev = [], (None, None, None)
        for s in ordered:
            key = (s.get("rc"), s.get("section"), s.get("revision"))
            heads, depth = [], 3
            if key[0] is not None:
                if key[0] != prev[0]:
                    heads.append(f"### rc.{key[0]} - {rcs[key[0]]}")
                depth = 4
            if key[1] is not None:
                if key[:2] != prev[:2]:
                    heads.append("#" * depth + f" {key[1]}")
                depth += 1
            if key[2] is not None and key != prev:
                heads.append("#" * depth + f" Revision {key[2]}")
            prev = key
            blocks.append({"headings": heads, "table": any("reported_by" in c for c in s["changes"]),
                           "changes": [{"text": md_text(c), "reported_by": c.get("reported_by"), "fixed_in": c.get("fixed_in")}
                                       for c in s["changes"]]})
        releases.append({"version": r["version"], "date": r.get("issued") or "Unreleased", "notes": r.get("notes"), "blocks": blocks})
    return {"releases": releases}


def md_text(c):
    """The entry as CHANGELOG.md shows it: a change declared not backward compatible says so in front."""
    t = c["text"]
    return t if not c.get("breaking") or BREAKING.search(t) else "NOT BACKWARD COMPATIBLE - " + t


def markdown_of(records):
    return _env().get_template("CHANGELOG.md.j2").render(**markdown_model(records))


def human_date(d):
    d = datetime.date.fromisoformat(d)
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def header_of(resolver):
    """The header annotations of the newest released version."""
    released = [t for t in resolver.stable if resolver.versions[t]["issued"]]
    v = released[-1]
    info = resolver.versions[v]
    r = next(r for _, r in resolver.records if r["version"] == v)
    changes = [c for s in r.get("change_sets", []) for c in s["changes"]]
    tooling = [c for c in changes if set(c["components"]) <= TOOLING]
    breaking = [c for c in changes if c.get("breaking") and c not in tooling]
    rcs = [c["rc"] for c in r.get("release_candidates", [])]
    first_in_rc = sum(1 for s in r.get("change_sets", []) if s.get("rc") for _ in s["changes"])
    notes = f"{v} ({human_date(info['issued'])})" + (f", after {info['prev']}" if info["prev"] else "") + \
        f": {len(changes)} change log entries"
    if rcs and first_in_rc == len(changes):
        notes += f", all first published in release candidates rc.{rcs[0]} to rc.{rcs[-1]}"
    elif first_in_rc:
        notes += f", {first_in_rc} first published in a release candidate"
    if tooling:
        notes += f", {len(tooling)} of them about the build tooling only"
    notes += f"; {len(breaking) or 'none'} declared not backward compatible."
    return _env().get_template("ontology-header.ttl.j2").render(
        v=v, version_iri=resolver.version_iri(v), prior_iri=resolver.version_iri(info["prev"]) if info["prev"] else None,
        ttl=PUBLISHED_TTL.format(version=v), md=PUBLISHED_MD.format(version=v), records=PUBLISHED_RECORDS.format(version=v),
        graph=str(b.GRAPH), incompatible=[{"version": x, "iri": resolver.version_iri(x)} for x in r.get("incompatible_with", [])],
        notes=notes, issued=info["issued"])


def payload_of(resolver, ref):
    """The viewer's data, as build_changelog.py builds it from CHANGELOG.md."""
    out_terms = {}
    for i in sorted(resolver.used_terms):
        info = resolver.terms.info.get(i)
        c = resolver.terms.curie(i)
        out_terms[c] = ({"iri": i, **{k: v for k, v in info.items() if v not in (None, [], False)}, "inRelease": True} if info
                        else {"iri": i, "inRelease": False, "era": i.startswith(b.ERA)})
    vs = resolver.versions
    newest_issued = max((v["issued"] for v in vs.values() if v["issued"]), default=None)
    return {
        "generated": None,
        "source": {"ref": ref, "commit": None, "committed": newest_issued, "changelog": RECORDS_PAGE,
                   "name": "the change log records", "repository": b.GITLAB},
        "versions": sorted(({"tag": t, "iri": resolver.version_iri(t), "date": v["issued"], "releasedAt": v["released_at"],
                             "type": v["type"], "prev": v["prev"], "final": v["final"], "notes": v["notes"]}
                            for t, v in vs.items()), key=lambda v: b.semver_key(v["tag"]), reverse=True),
        "sets": resolver.sets, "changes": resolver.changes, "terms": out_terms, "model": b.model_of(),
    }


def viewer_of(html, payload):
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    new, n = re.subn(r'(<script id="changelog-data" type="application/json">)(.*?)(</script>)',
                     lambda m: m[1] + data + m[3], html, count=1, flags=re.S)
    if n != 1:
        sys.exit('the viewer has no <script id="changelog-data"> element to fill')
    return new

# ------------------------------------------------------------------------------------------- the ERA files

def era_files(a):
    if a.repo:
        turtle = {f: a.repo / f for f in b.SOURCE_FILES if f.endswith(".ttl")}
        ref = None
    else:
        src = a.sources
        turtle = {f: src / f.replace("/", "__") for f in b.SOURCE_FILES if f.endswith(".ttl")}
        ref = (src / "ref.txt").read_text().strip() if (src / "ref.txt").exists() else None
        if ref and ref != b.PINNED_REF:
            sys.exit(f"The ERA files in {src} are at {ref}, but era-release.txt names {b.PINNED_REF}: run `changelog_records.py fetch`.")
    missing = [str(p) for p in turtle.values() if not p.exists()]
    if missing:
        sys.exit("Missing ERA files: " + ", ".join(missing) + ". Run `changelog_records.py fetch`, or pass --repo.")
    findings = collections.defaultdict(list)
    findings["prefix conflicts"] = set()
    print("Reading the terms of the release ...", file=sys.stderr)
    return b.Terms(turtle, findings), b.PriorOntologies(a.sources, findings), ref


OPERATIONS_HEAD = ("# The edits between releases of the ERA ontology, as operations of the OWL Change Ontology (https://w3id.org/def/och), and the\n"
                   "# change log entries they carry out (chg:operation). GENERATED by scripts/changelog_records.py from the ontology files\n"
                   "# and changelog.ttl: do not edit. How, and what is left out: scripts/och_operations.py.\n\n")


def build_all(a, records, terms, prior, ref):
    ctx = context()
    resolver = Resolver(records, terms, prior, ctx)
    g = graph_of(resolver)
    out = {a.ttl: ("graph", turtle_of(g)), a.md: ("text", markdown_of(records))}
    if a.header:
        out[a.header] = ("text", header_of(resolver))
    if a.operations:
        ontology_of = lambda tag: terms.onto if tag == b.PINNED_REF else prior.graph(tag)
        ops, _ = och_operations.operations(g, ontology_of, b.PINNED_REF, b.semver_key)
        out[a.operations] = ("graph", OPERATIONS_HEAD + och_operations.turtle(ops))
    if a.viewer:
        out[a.viewer] = ("text", viewer_of(a.viewer.read_text(encoding="utf-8"), payload_of(resolver, ref or resolver.newest)))
    return resolver, g, out


def same_graph(a_text, b_text):
    return set(Graph().parse(data=a_text, format="turtle")) == set(Graph().parse(data=b_text, format="turtle"))

# ------------------------------------------------------------------------------------------- commands

def cmd_validate(a, quiet=False):
    records = load_records(a.records)
    if not records:
        sys.exit(f"No records in {a.records}")
    errors, warnings, ok = validate(records, context())
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    for e in errors:
        print(f"error: {e}", file=sys.stderr)
    if errors:
        sys.exit(f"{len(errors)} errors in the records")
    if not quiet:
        n = sum(len(s["changes"]) for _, r in records for s in r.get("change_sets", []))
        print(f"{len(records)} release records, {n} changes: valid")
    return records


def cmd_build(a):
    records = cmd_validate(a, quiet=True)
    terms, prior, ref = era_files(a)
    resolver, g, out = build_all(a, records, terms, prior, ref)
    for path, (_, text) in out.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    _report_typing(resolver)
    print(f"{len(resolver.versions)} versions, {len(resolver.sets)} change sets, {len(resolver.changes)} changes, {len(g)} triples -> "
          + ", ".join(str(_shown(p)) for p in out))
    return resolver, g


def _report_typing(resolver):
    if resolver.warnings:
        print(f"warning: {len(resolver.warnings)} terms named in the records are not in the release (removed, renamed or misspelt):",
              file=sys.stderr)
        for w in sorted(set(resolver.warnings)):
            print(f"  {w}", file=sys.stderr)
    if resolver.still_declared:
        print("warning: replaced terms that the release still declares, not deprecated: a rename of one use of a term, or a term "
              "that came back, is not a replacement", file=sys.stderr)
        for w in resolver.still_declared:
            print(f"  {w}", file=sys.stderr)


def cmd_check(a):
    records = cmd_validate(a, quiet=True)
    terms, prior, ref = era_files(a)
    resolver, g, out = build_all(a, records, terms, prior, ref)
    _report_typing(resolver)
    problems = []
    for path, (kind, text) in out.items():
        current = path.read_text(encoding="utf-8") if path.exists() else None
        if current is None or not (same_graph(current, text) if kind == "graph" else current == text):
            problems.append(f"{path.name} is not what the records build: run `changelog_records.py build` and commit it")
    if a.since:
        problems += since_problems(Graph().parse(a.since, format="turtle"), g)
    if a.release:
        problems += release_problems(resolver, a.release)
    if a.ontology:
        problems += ontology_problems(Graph().parse(a.ontology, format="turtle"), resolver)
    for p in problems:
        print(f"error: {p}", file=sys.stderr)
    if problems:
        sys.exit(1)
    print(f"up to date: {', '.join(p.name for p in out)}" + (", and the checks asked for pass" if a.since or a.release or a.ontology else ""))


def since_problems(old, new):
    """A change set or change that a released version published keeps its IRI."""
    out = []
    released = {v for v in old.subjects(b.DCAT.version, None) if (v, b.DCT.issued, None) in old}
    for kind, version_of in ((b.CHG.ChangeSet, lambda x: old.value(x, b.CHG.releasedIn)),
                             (b.CHG.Change, lambda x: old.value(old.value(x, b.DCT.isPartOf), b.CHG.releasedIn))):
        for x in sorted(old.subjects(RDF.type, kind)):
            if version_of(x) in released and (x, RDF.type, kind) not in new:
                local = str(x).rsplit("/", 1)[1]
                was = str(old.value(x, b.DCT.description) or old.value(x, b.RDFS.label) or "")[:90]
                out.append(f"{x} was published in {str(version_of(x)).rsplit('/', 1)[1]} and is gone. If the record was edited, "
                           f"give it `id: {local}`; if it moved, move it back. It was: {was}")
    return out


def release_problems(resolver, tag):
    v = resolver.versions.get(tag)
    if not v or v["rc"]:
        return [f"{tag}: no record of this release"]
    out = [] if v["issued"] else [f"{tag}: the record has no release date (issued)"]
    if tag != resolver.stable[-1]:
        out.append(f"{tag}: not the newest version in the records ({resolver.stable[-1]})")
    return out


def ontology_problems(onto, resolver):
    o = URIRef(b.ERA)
    info = [str(x) for x in onto.objects(o, OWL.versionInfo)]
    if len(info) != 1:
        return [f"the ontology header has {len(info)} owl:versionInfo values; expected one"]
    v = info[0]
    out = []
    if v not in resolver.versions:
        return [f"the ontology is {v}, which has no record"]
    if (o, OWL.versionIRI, URIRef(resolver.version_iri(v))) not in onto:
        out.append(f"the ontology header's owl:versionIRI is not {resolver.version_iri(v)}")
    ttl = URIRef(PUBLISHED_TTL.format(version=v))
    if (o, VANN.changes, ttl) not in onto:
        out.append(f"the ontology header does not link its change log: add  vann:changes <{ttl}>")
    return out


def cmd_fetch(a):
    b.fetch(b.PINNED_REF, a.sources)
    print(f"ERA files at {b.PINNED_REF} (era-release.txt) -> {a.sources}")


MIGRATED = ("# The change log of the ERA ontology {version}: the source of CHANGELOG.md and changelog.ttl.\n"
            "# Migrated from CHANGELOG.md by `changelog_records.py migrate`: the type, components, areas and terms\n"
            "# of each entry were derived by rule from its text (scripts/build_changelog.py). Review them here.")
FROM_PROD = ("# The change log of the ERA ontology {version}: the source of CHANGELOG.md and changelog.ttl.\n"
             "# Added by `changelog_records.py prod --update` on {date}, when PROD served {prod}: migrated from\n"
             "# CHANGELOG.md at that tag. The type, components, areas and terms of each entry were derived by rule\n"
             "# from its text (scripts/build_changelog.py). Review them here.")


def migrated_records(src):
    """CHANGELOG.md -> one record per release, in the order of the file, each entry with what build_changelog.py
    derives from it. Returns ([(version, record)], the number of entries)."""
    g, payload, findings, stats, header = b.build(src, datetime.date.today().isoformat())
    parse_findings = collections.defaultdict(list)
    for k in ("revision heading formats", "revision heading colon"):
        parse_findings[k] = collections.Counter()
    parse_findings["unparsed headings"] = set()
    releases, sets = b.parse_changelog(src["changelog"], parse_findings)
    entries = [e for s in sets for e in s["entries"]]
    assert len(entries) == len(payload["changes"]), "the parse and the build disagree"
    versions = {v["tag"]: v for v in payload["versions"]}
    by_version = collections.defaultdict(list)
    for e, c in zip(entries, payload["changes"]):
        s = payload["sets"][c["set"]]
        change = {"text": c["text"], "type": c["types"], "components": c["components"], "areas": c["areas"]}
        if c["breaking"]:
            change["breaking"] = True
        for key in ("terms", "mentions", "issues"):
            if c[key]:
                change[key] = list(dict.fromkeys(c[key]))
        if e["table"]:
            change["reported_by"], change["fixed_in"] = e["table"]["reported"], e["table"]["fixed_in"]
        rc = int(s["rc"].rsplit(".", 1)[1]) if s["rc"] else None      # the viewer's records name it by tag
        key = (rc, s["section"], s["date"] if s["heading"] else None)
        sets_of = by_version[s["version"]]
        if not sets_of or sets_of[-1][0] != key:
            sets_of.append((key, []))
        sets_of[-1][1].append(change)
    stable = sorted((r["version"] for r in releases), key=b.semver_key)
    out = []
    for rel in releases:
        v = versions[rel["version"]]
        rec = {"version": rel["version"], "issued": rel["date"]}
        if v["releasedAt"]:
            rec["released_at"] = v["releasedAt"].replace(".000", "")
        if rel["notes"]:
            rec["notes"] = rel["notes"]
        all_changes = [c for _, cs in by_version[rel["version"]] for c in cs]
        if re.fullmatch(r"v\d+\.0\.0", rel["version"]) and any(c.get("breaking") and not set(c["components"]) <= TOOLING for c in all_changes):
            i = stable.index(rel["version"])
            if i:
                rec["incompatible_with"] = [stable[i - 1]]   # a major release that declares breaking changes
        if rel["rcs"]:
            rec["release_candidates"] = []
            for rc in sorted(rel["rcs"], key=lambda x: x["n"]):
                c = {"rc": rc["n"], "issued": rc["date"]}
                at = versions[f"{rel['version']}-rc.{rc['n']}"]["releasedAt"]
                if at:
                    c["released_at"] = at.replace(".000", "")
                rec["release_candidates"].append(c)
        if by_version[rel["version"]]:
            rec["change_sets"] = []
            for (rc, section, revision), cs in by_version[rel["version"]]:
                s = {}
                if rc:
                    s["rc"] = rc
                if section:
                    s["section"] = section
                if revision:
                    s["revision"] = revision
                s["changes"] = cs
                rec["change_sets"].append(s)
        out.append((rel["version"], rec))
    return out, len(entries)


def write_record(path, rec, comment):
    text = dump_record(rec, comment)
    if yaml.load(text, Loader=Loader) != rec:
        sys.exit(f"{rec['version']}: the YAML does not read back as written")
    path.write_text(text, encoding="utf-8")


def _shown(p):
    return p.relative_to(HERE) if p.is_relative_to(HERE) else p


def cmd_migrate(a):
    """CHANGELOG.md -> records/: every release, the entries with what build_changelog.py derives from them."""
    recs, n = migrated_records(b.load_sources(a.sources))
    a.records.mkdir(exist_ok=True)
    for version, rec in recs:
        write_record(a.records / f"{version}.yaml", rec, MIGRATED.format(version=version))
    print(f"{len(recs)} release records, {n} changes -> {_shown(a.records)}")

# ------------------------------------------------------------------------------------------- a new release in PROD

PROD_ENDPOINT = "https://graph.data.era.europa.eu/repositories/ERA-Onto"
PROD_GRAPH = b.ERA + "graph/ontology"
PROD_QUERY = f"""PREFIX owl: <http://www.w3.org/2002/07/owl#>
SELECT ?info ?iri ?prior WHERE {{ GRAPH <{PROD_GRAPH}> {{
  <{b.ERA}> owl:versionInfo ?info .
  OPTIONAL {{ <{b.ERA}> owl:versionIRI ?iri }}
  OPTIONAL {{ <{b.ERA}> owl:priorVersion ?prior }} }} }}"""
RELEASE_TAG = re.compile(r"v\d+\.\d+\.\d+")


def prod_release_of(answer):
    """The release a SPARQL JSON answer to PROD_QUERY names. The header must name one release, the same in
    owl:versionInfo and in owl:versionIRI: UAT's header once said v4.0.0 while it served rc.4, so both are read."""
    rows = answer["results"]["bindings"]
    infos = sorted({r["info"]["value"] for r in rows})
    iris = sorted({r["iri"]["value"] for r in rows if "iri" in r})
    priors = sorted({r["prior"]["value"] for r in rows if "prior" in r})
    if len(infos) != 1:
        raise ValueError(f"the ontology header has {len(infos)} owl:versionInfo values ({', '.join(infos) or 'none'}); expected one")
    v = infos[0]
    if not RELEASE_TAG.fullmatch(v):
        raise ValueError(f"owl:versionInfo is {v!r}, not a release tag vX.Y.Z")
    if iris != [str(b.version_iri(v))]:
        raise ValueError(f"owl:versionInfo says {v}, but owl:versionIRI is {', '.join(iris) or 'missing'}")
    return {"version": v, "version_iri": iris[0], "prior_version": priors[0] if len(priors) == 1 else None}


def prod_release(endpoint=PROD_ENDPOINT):
    """The release that ERA-Onto serves in graph/ontology, read from its header."""
    data = urllib.parse.urlencode({"query": PROD_QUERY, "infer": "false"}).encode()
    req = urllib.request.Request(endpoint, data=data, headers={"Accept": "application/sparql-results+json",
                                                                "User-Agent": "era-changelog-records/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        out = prod_release_of(json.load(r))
    out.update(endpoint=endpoint, graph=PROD_GRAPH,
               read_at=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"))
    return out


def newest_released(records):
    released = [r["version"] for _, r in records if r.get("issued")]
    return max(released, key=b.semver_key) if released else None


def prod_state(version, records):
    """What a release seen in PROD means for the records: "up to date"; "in preparation", when its record has no
    date yet (finish it by hand); or "new", when it has no record (`prod --update` adds it)."""
    rec = next((r for _, r in records if r["version"] == version), None)
    if rec is None:
        return "new"
    return "up to date" if rec.get("issued") else "in preparation"


def missing_records(migrated, records):
    """The migrated releases that have no record yet. A record already there is kept as it is: it may have been
    reviewed, and a released change keeps its IRI."""
    have = {r["version"] for _, r in records}
    return [(v, rec) for v, rec in migrated if v not in have]


def entry_differences(have, migrated):
    """The releases already recorded whose entries differ in CHANGELOG.md at the new tag: ERA corrected them there.
    The records are not changed (a reviewed record wins); the pull request lists them."""
    out = []
    for version, rec in migrated:
        if version in have:
            ours = collections.Counter(c["text"] for s in have[version].get("change_sets", []) for c in s["changes"])
            theirs = collections.Counter(c["text"] for s in rec.get("change_sets", []) for c in s["changes"])
            if ours != theirs:
                out.append((version, sum((theirs - ours).values()), sum((ours - theirs).values())))
    return out


CURIE_PREFIX = re.compile(r"^([A-Za-z][\w-]*):")
PREFIX_LINE = re.compile(r'^    "([^"]+)": "([^"]+)",?$')


def controlled_values():
    """Every value of the schema's enums: a prefix with one of these names would capture it (README: one trap, tested)."""
    out, todo = set(), [json.loads(SCHEMA.read_text(encoding="utf-8"))]
    while todo:
        x = todo.pop()
        if isinstance(x, dict):
            out.update(v for v in x.get("enum", []) if isinstance(v, str))
            todo.extend(x.values())
        elif isinstance(x, list):
            todo.extend(x)
    return out


def new_prefixes(added, ctx, declared):
    """The prefixes the new records use that mapping/context.jsonld does not declare, with the namespace the release's
    files declare for each. Returns ({prefix: namespace}, [problems])."""
    have, used = prefixes(ctx), set()
    for _, rec in added:
        for s_ in rec.get("change_sets", []):
            for c in s_["changes"]:
                used.update(m[1] for t in c.get("terms", []) + c.get("mentions", []) if (m := CURIE_PREFIX.match(t)))
    out, problems, reserved = {}, [], controlled_values()
    for p in sorted(used - set(have) - {k for k in ctx if not isinstance(ctx[k], str)}):
        if p in ctx:
            continue
        if p not in declared:
            problems.append(f"{p}: used in the new entries, declared neither in mapping/context.jsonld nor in the release's files")
        elif p in reserved:
            problems.append(f"{p}: also a controlled value of the records; declare it by hand, scoped as `xsd2rdf` is")
        else:
            out[p] = declared[p]
    return out, problems


def context_with(text, add):
    """mapping/context.jsonld with the prefixes `add` inserted in its alphabetical block of prefixes, the rest kept as
    written."""
    lines = text.split("\n")
    block = [i for i, l in enumerate(lines) if PREFIX_LINE.match(l)]
    end = block[-1]
    start = end
    while start - 1 in block:
        start -= 1
    entries = dict(PREFIX_LINE.match(l).groups() for l in lines[start:end + 1])
    entries.update(add)
    body = [f'    "{p}": "{ns}",' for p, ns in sorted(entries.items())]
    body[-1] = body[-1].rstrip(",")
    out = "\n".join(lines[:start] + body + lines[end + 1:])
    json.loads(out)                                   # still JSON
    return out


def update_to(a, prod, records):
    """Record the release PROD serves. Fetches its files into .sources/ (a missing tag stops here, with nothing
    changed), adds a record for each release of its CHANGELOG.md that has none, moves era-release.txt to it and
    rebuilds every output. Returns the Markdown that says what changed and what to review."""
    tag, before = prod["version"], b.PINNED_REF
    old_ttl = a.ttl.read_text(encoding="utf-8") if a.ttl.exists() else None
    tmp = a.sources / ".incoming"                # inside .sources/, which git ignores
    shutil.rmtree(tmp, ignore_errors=True)
    try:
        b.fetch(tag, tmp)
    except OSError as e:                         # urllib's errors: no such file at the tag (HTTPError), or no answer
        shutil.rmtree(tmp, ignore_errors=True)
        what = (f"has no {str(e.filename).rsplit('/', 1)[-1]} at that tag ({e.code})" if isinstance(e, urllib.error.HTTPError)
                else f"did not answer ({e})")
        sys.exit(f"PROD serves {tag}, but GitLab {what}: nothing was changed")
    for f in tmp.iterdir():                       # history/ (earlier ontologies) stays: a release tag does not move
        os.replace(f, a.sources / f.name)
    tmp.rmdir()
    src = b.load_sources(a.sources)
    migrated, _ = migrated_records(src)
    if tag not in dict(migrated):
        sys.exit(f"CHANGELOG.md at {tag} has no `## [{tag}] - date` section: nothing was recorded")
    have = {r["version"]: r for _, r in records}
    today = datetime.date.today().isoformat()
    added = missing_records(migrated, records)
    findings = collections.defaultdict(list)
    findings["prefix conflicts"] = set()
    add, problems = new_prefixes(added, context(), b.Terms(src["turtle"], findings).prefixes)
    ctx = dict(context(), **add)
    errors, _, _ = validate(records + [(a.records / f"{v}.yaml", rec) for v, rec in added], ctx)
    if problems or errors:
        for p in problems + errors:
            print(f"error: {p}", file=sys.stderr)
        sys.exit(f"{tag}: {len(problems) + len(errors)} problems in the new records: nothing was recorded. .sources/ now holds the "
                 f"{tag} files and era-release.txt still names {before}: `changelog_records.py fetch` goes back")
    if add:
        CONTEXT.write_text(context_with(CONTEXT.read_text(encoding="utf-8"), add), encoding="utf-8")
    for v, rec in added:
        write_record(a.records / f"{v}.yaml", rec, FROM_PROD.format(version=v, date=today, prod=tag))
    b.RELEASE_FILE.write_text(tag + "\n", encoding="utf-8")
    b.PINNED_REF = tag
    resolver, g = cmd_build(a)
    lost = since_problems(Graph().parse(data=old_ttl, format="turtle"), g) if old_ttl else []

    gitlab = {r["tag_name"]: r for r in src["releases"]}.get(tag) or {}
    tag_commit, release_commit = src["commit"].get("id", ""), (gitlab.get("commit") or {}).get("id", "")
    L = [f"## ERA ontology {tag} is in PROD", "",
         f"ERA-Onto `graph/ontology` on PROD names `owl:versionInfo \"{tag}\"` and `owl:versionIRI <{prod['version_iri']}>` "
         f"(read {prod['read_at']} from {prod['endpoint']})."
         + (f" GitLab released {tag} at {gitlab['released_at']}." if gitlab.get("released_at") else f" GitLab has no release for {tag}."),
         "", "This update:", ""]
    for v, rec in added:
        changes = [c for s in rec.get("change_sets", []) for c in s["changes"]]
        types = collections.Counter(t for c in changes for t in c["type"])
        areas = collections.Counter(x for c in changes for x in c["areas"])
        L.append(f"- adds `records/{v}.yaml`, issued {rec['issued']}: {len(changes)} entries "
                 f"({', '.join(f'{n} {t}' for t, n in types.most_common())}; areas: {', '.join(f'{x} {n}' for x, n in areas.most_common())})"
                 + (f", {sum(1 for c in changes if c.get('breaking'))} declared not backward compatible" if any(c.get("breaking") for c in changes) else "")
                 + ";")
    if add:
        L.append(f"- declares {len(add)} prefixes in `mapping/context.jsonld` that the new entries use, with the namespaces "
                 f"the {tag} files declare: " + ", ".join(f"`{p}:` <{ns}>" for p, ns in add.items()) + ";")
    L += [f"- moves `era-release.txt` from {before} to {tag}: the build now types the terms against the {tag} ontology, shapes and code lists;",
          "- rebuilds `data/changelog.ttl`, `data/CHANGELOG.md`, `examples/ontology-header.ttl` and `ontology-changes.html` "
          f"({len(resolver.versions)} versions, {len(resolver.changes)} changes, {len(g)} triples).", "",
          "## To review before merging", "",
          "- **The classification.** The type, components, areas and terms of each new entry were derived by rule from its "
          "text, as for the migrated records (the README's audit of 30 entries: type 28, component 29, area 25 right). "
          "Correct them in the record, then run `changelog_records.py build`."]
    named = sorted({w for w in resolver.warnings if any(w.startswith(f"{v}: ") for v, _ in added)})
    if named:
        L.append(f"- **{len(named)} terms named in the new entries are not in the {tag} files** (removed, renamed or misspelt):")
        L += [f"  - {w}" for w in named]
    renames = [(v, c["text"]) for v, rec in added for s in rec.get("change_sets", []) for c in s["changes"]
               if "renamed" in c["type"] and not c.get("replacements")]
    if renames:
        L.append(f"- **{len(renames)} new entries are typed as renamed, without `replacements`.** The words of an entry do not say safely "
                 "which term replaces which: add it to the record by hand, where a term was retired:")
        L += [f"  - {v}: {text[:120]}" for v, text in renames]
    diffs = entry_differences(have, migrated)
    if diffs:
        L.append("- **Releases already recorded differ in `CHANGELOG.md` at the new tag.** The records were not changed:")
        L += [f"  - {v}: {n_new} entries only in ERA's file, {n_old} only in the record" for v, n_new, n_old in diffs]
    else:
        L.append(f"- The entries of the releases already recorded are the same in `CHANGELOG.md` at {tag}.")
    if tag_commit and release_commit and tag_commit != release_commit:
        L.append(f"- The tag {tag} points to `{tag_commit[:8]}`, the GitLab release to `{release_commit[:8]}`: the files were read at the tag.")
    L.append("- **Not run here:** `scripts/check.py` (OWL 2 DL profile, HermiT, Openllet, the competency questions and the README's "
             "results) needs Java and ROBOT. Run it by hand, and commit `results/` and the README.")
    L += ["", "## Checks", "",
          f"- No change set or change published before loses its IRI: {'pass' if not lost else 'FAIL'}."]
    L += [f"  - {p}" for p in lost]
    if lost:
        sys.stdout.write("\n".join(L) + "\n")
        sys.exit(f"{len(lost)} published IRIs would be lost")
    return "\n".join(L) + "\n"


def cmd_prod(a):
    records = cmd_validate(a, quiet=True)
    try:
        prod = prod_release(a.endpoint)
    except (OSError, ValueError, KeyError) as e:
        sys.exit(f"could not read the release that {a.endpoint} serves: {e}")
    state, newest = prod_state(prod["version"], records), newest_released(records)
    print(f"{a.endpoint} serves {prod['version']}; the newest release in the records is {newest}; "
          f"the build reads {b.PINNED_REF}: {state}")
    if state == "in preparation":
        print(f"  records/{prod['version']}.yaml has no release date: add `issued`, and check it against CHANGELOG.md at that tag")
    elif state == "up to date" and b.PINNED_REF != prod["version"]:
        print(f"  warning: era-release.txt names {b.PINNED_REF}, not {prod['version']}: the build reads another release's files")
    outputs = {"state": state, "prod_version": prod["version"], "records_version": newest or "", "pinned": b.PINNED_REF,
               "updated": "false"}
    if state == "new" and a.update:
        summary = update_to(a, prod, records)
        outputs.update(updated="true", pinned=b.PINNED_REF)
        if a.summary:
            a.summary.write_text(summary, encoding="utf-8")
            print(f"  what changed and what to review -> {_shown(a.summary)}")
    elif state == "new":
        print("  run with --update to record it")
    if a.github_output:
        with a.github_output.open("a", encoding="utf-8") as fh:
            fh.writelines(f"{k}={v}\n" for k, v in outputs.items())


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("command", choices=["validate", "build", "check", "migrate", "fetch", "prod"])
    ap.add_argument("--records", type=pathlib.Path, default=DEFAULTS["records"])
    ap.add_argument("--ttl", type=pathlib.Path, default=DEFAULTS["ttl"])
    ap.add_argument("--md", type=pathlib.Path, default=DEFAULTS["md"])
    ap.add_argument("--header", default=str(DEFAULTS["header"]))
    ap.add_argument("--viewer", default=str(DEFAULTS["viewer"]))
    ap.add_argument("--operations", default=str(DEFAULTS["operations"]))
    ap.add_argument("--sources", type=pathlib.Path, default=HERE / ".sources")
    ap.add_argument("--repo", type=pathlib.Path)
    ap.add_argument("--since", type=pathlib.Path)
    ap.add_argument("--release")
    ap.add_argument("--ontology", type=pathlib.Path)
    ap.add_argument("--update", action="store_true")
    ap.add_argument("--endpoint", default=PROD_ENDPOINT)
    ap.add_argument("--summary", type=pathlib.Path)
    ap.add_argument("--github-output", type=pathlib.Path)
    a = ap.parse_args(argv)
    a.viewer = None if a.viewer == "none" else pathlib.Path(a.viewer)
    a.header = None if a.header == "none" else pathlib.Path(a.header)
    a.operations = None if a.operations == "none" else pathlib.Path(a.operations)
    {"validate": cmd_validate, "build": cmd_build, "check": cmd_check, "migrate": cmd_migrate, "fetch": cmd_fetch,
     "prod": cmd_prod}[a.command](a)


if __name__ == "__main__":
    main()
