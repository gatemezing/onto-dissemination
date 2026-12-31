#!/usr/bin/env python3
"""Turn the ERA ontology CHANGELOG.md into a structured change log: RDF with PROV-O, DCAT 3, ADMS,
DCTERMS and the chg: vocabulary of this folder, plus the same records as JSON for the viewer.

Usage (from anywhere):
    python3 -I scripts/build_changelog.py --fetch     download the sources at the pinned tag, then report
    python3 -I scripts/build_changelog.py             report on the sources already in .sources/
    python3 -I scripts/build_changelog.py --data      also write data/changelog.ttl and the viewer from CHANGELOG.md

In this folder the YAML records (records/, scripts/changelog_records.py) are the source of data/ and of the
viewer, so by default this script writes only results/build-report.md. It is the path for a change log still
written as Markdown, and `changelog_records.py migrate` uses it to bootstrap the records.
Options:
    --data               write data/changelog.ttl and ontology-changes.html too (from CHANGELOG.md)
    --ref v4.0.0         the git ref of the ERA ontology repository to read (default: the tag in era-release.txt)
    --sources DIR        where the downloaded sources are kept (default: .sources/ in this folder)
    --date YYYY-MM-DD    the date recorded for this conversion (default: today), so a rerun is reproducible

Reads (all from gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology):
    CHANGELOG.md                      the text to structure
    ontology.ttl                      to resolve and describe the terms the entries name (labels, RINF/ERATV/EVR indexes)
    era-shapes.ttl, era-shacl/*.ttl   to resolve the shape names
    era-skos.ttl                      to resolve the concept and concept scheme names
    the GitLab releases API           for the publication time of each release

Writes:
    data/changelog.ttl                the change log graph (named graph proposed: http://data.europa.eu/949/graph/changelog)
    results/build-report.md           what the conversion found in the source: headings, dates, names it could not resolve
    ontology-changes.html             the viewer: the same records as JSON, between its changelog-data script tags

The classification of each entry (change type, component, application area) is derived by the rules in
classify_*() below, from the entry's words, its section heading and the annotations of the terms it names.
It is a bootstrap: the README proposes that authors state these values when they write an entry.
"""
import argparse, collections, datetime, hashlib, json, pathlib, re, sys, urllib.parse, urllib.request
import rdflib
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import OWL, RDF, RDFS, SKOS, XSD

HERE = pathlib.Path(__file__).resolve().parent.parent
DATA, RESULTS = HERE / "data", HERE / "results"
VIEWER = HERE / "ontology-changes.html"

PROJECT = "era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology"
GITLAB = f"https://gitlab.com/{PROJECT}"
API = "https://gitlab.com/api/v4/projects/" + urllib.parse.quote(PROJECT, safe="")
# The ERA release whose files the build reads (ontology, shapes, code lists). It is data, not code: one line in
# era-release.txt, which `changelog_records.py prod --update` moves when PROD serves a newer release.
RELEASE_FILE = HERE / "era-release.txt"
PINNED_REF = RELEASE_FILE.read_text(encoding="utf-8").strip()
SOURCE_FILES = ["CHANGELOG.md", "ontology.ttl", "era-shapes.ttl", "era-skos.ttl",
                "era-shacl/ERA-RINF-shapes.ttl", "era-shacl/ERA-ERATV-shapes.ttl",
                "era-shacl/ERA-EVR-shapes.ttl", "era-shacl/ERA-ERADIS-shapes.ttl"]

ERA = "http://data.europa.eu/949/"
CHG = Namespace("http://data.europa.eu/dy6/def/chg/")
CT = Namespace("http://data.europa.eu/dy6/id/concepts/change-types/")
RT = Namespace("http://data.europa.eu/dy6/id/concepts/release-types/")
CP = Namespace("http://data.europa.eu/dy6/id/concepts/changelog-components/")
AR = Namespace("http://data.europa.eu/dy6/id/concepts/application-areas/")
PROV = Namespace("http://www.w3.org/ns/prov#")
DCT = Namespace("http://purl.org/dc/terms/")
DCAT = Namespace("http://www.w3.org/ns/dcat#")
ADMS = Namespace("http://www.w3.org/ns/adms#")
SH = Namespace("http://www.w3.org/ns/shacl#")
VS = Namespace("http://www.w3.org/2003/06/sw-vocab-status/ns#")
ERAN = Namespace(ERA)
ONTOLOGY = URIRef(ERA)
GRAPH = URIRef(ERA + "graph/changelog")
RECORDS = ERA + "id/changelog/"          # change sets and changes, after ERA's 949/id/ pattern (era-metadata.ttl)

STANDARD_PREFIXES = {
    "rdf": str(RDF), "rdfs": str(RDFS), "owl": str(OWL), "xsd": str(XSD), "sh": str(SH), "skos": str(SKOS),
    "dct": str(DCT), "dcterms": str(DCT), "prov": str(PROV), "vs": str(VS), "time": "http://www.w3.org/2006/time#",
    "eli": "http://data.europa.eu/eli/ontology#", "locn": "http://www.w3.org/ns/locn#", "vpa": "https://w3id.org/vpa#",
    "geosparql": "http://www.opengis.net/ont/geosparql#", "unit": "http://qudt.org/vocab/unit/",
    "xsd2rdf": "https://w3id.org/xsd2rdf#", "era": ERA,
}

# ------------------------------------------------------------------------------------------- sources

def fetch(ref, dest):
    dest.mkdir(parents=True, exist_ok=True)
    for f in SOURCE_FILES:
        url = f"{GITLAB}/-/raw/{urllib.parse.quote(ref)}/{f}"
        print(f"  fetching {f}", file=sys.stderr)
        (dest / f.replace("/", "__")).write_bytes(urllib.request.urlopen(url, timeout=180).read())
    for name, url in (("releases.json", f"{API}/releases?per_page=100"),
                      ("commit.json", f"{API}/repository/commits/{urllib.parse.quote(ref, safe='')}")):
        (dest / name).write_bytes(urllib.request.urlopen(url, timeout=60).read())
    (dest / "ref.txt").write_text(ref + "\n")


def load_sources(src):
    missing = [f for f in SOURCE_FILES + ["releases.json", "commit.json", "ref.txt"]
               if not (src / f.replace("/", "__")).exists()]
    if missing:
        sys.exit(f"Missing sources in {src}: {', '.join(missing)}. Run with --fetch.")
    return {
        "changelog": (src / "CHANGELOG.md").read_text(encoding="utf-8"),
        "ref": (src / "ref.txt").read_text().strip(),
        "commit": json.loads((src / "commit.json").read_text()),
        "releases": json.loads((src / "releases.json").read_text()),
        "turtle": {f: src / f.replace("/", "__") for f in SOURCE_FILES if f.endswith(".ttl")},
        "dir": src,
    }

# ------------------------------------------------------------------------------------------- terms

class Terms:
    """The ERA terms of the release, to resolve the names the entries use and to describe them."""

    def __init__(self, turtle, findings):
        self.prefixes, self.info = dict(STANDARD_PREFIXES), {}
        self.by_local = collections.defaultdict(set)   # bare local name -> IRIs of ontology terms, shapes, schemes
        for f, path in turtle.items():                 # the prefixes the ERA files declare, first file wins
            for p, ns in re.findall(r"^@prefix\s+([A-Za-z][\w-]*):\s*<([^>]+)>", path.read_text(encoding="utf-8"), re.M):
                if p == "ns1":
                    continue
                if p in self.prefixes and self.prefixes[p] != ns:
                    findings["prefix conflicts"].add(f"{p}: {self.prefixes[p]} (kept) / {ns} in {f}")
                    continue
                self.prefixes.setdefault(p, ns)
        onto = Graph().parse(turtle["ontology.ttl"], format="turtle")
        self.onto = onto
        kinds = {OWL.Class: "class", OWL.ObjectProperty: "object property", OWL.DatatypeProperty: "datatype property",
                 OWL.AnnotationProperty: "annotation property", RDFS.Datatype: "datatype"}
        for t, kind in kinds.items():
            for s in onto.subjects(RDF.type, t):
                if isinstance(s, URIRef) and str(s).startswith(ERA) and str(s) != ERA:
                    self._add(s, kind, onto, label_props=(RDFS.label, SKOS.prefLabel))
        self.annotation_properties = {s for s, i in self.info.items() if i["kind"] == "annotation property"}
        for s, i in self.info.items():
            i["rinf"] = sorted({str(o) for o in onto.objects(URIRef(s), ERAN.rinfIndex)})
            i["eratv"] = sorted({str(o) for o in onto.objects(URIRef(s), ERAN.eratvIndex)})
            i["evr"] = sorted({str(o) for o in onto.objects(URIRef(s), ERAN.evrIndex)})
            i["created"] = min((str(o) for o in onto.objects(URIRef(s), DCT.created)), default=None)
            i["modified"] = sorted({str(o)[:10] for o in onto.objects(URIRef(s), DCT.modified)})
            i["deprecated"] = any(str(o).lower() == "true" for o in onto.objects(URIRef(s), OWL.deprecated))
            i["status"] = next((str(o) for o in onto.objects(URIRef(s), VS.term_status)), None)
        shapes = Graph()
        for f, path in turtle.items():
            if "shape" in f:
                shapes.parse(path, format="turtle")
        for t, kind in ((SH.NodeShape, "shape"), (SH.PropertyShape, "shape"), (SH.SPARQLConstraint, "SPARQL constraint"),
                        (SH.SPARQLTarget, "SPARQL target"), (SH.ConstraintComponent, "constraint component")):
            for s in shapes.subjects(RDF.type, t):
                if isinstance(s, URIRef) and str(s).startswith(ERA) and str(s) not in self.info:
                    self._add(s, kind, shapes, label_props=(RDFS.label, SH.name))
        # the register a shape belongs to, from the file that declares it
        self.area_of = collections.defaultdict(set)
        for f, path in turtle.items():
            if m := re.search(r"ERA-(RINF|ERATV|EVR|ERADIS)-shapes", f):
                for s in Graph().parse(path, format="turtle").subjects(RDF.type, None):
                    if isinstance(s, URIRef) and str(s).startswith(ERA):
                        self.area_of[str(s)].add(m[1].lower())
        skos = Graph().parse(turtle["era-skos.ttl"], format="turtle")
        for t, kind in ((SKOS.ConceptScheme, "concept scheme"), (SKOS.Collection, "collection"), (SKOS.Concept, "concept")):
            for s in skos.subjects(RDF.type, t):
                if isinstance(s, URIRef) and str(s) not in self.info:
                    self._add(s, kind, skos, label_props=(SKOS.prefLabel, RDFS.label), index=kind != "concept")
                    if kind == "concept":
                        self.info[str(s)]["deprecated"] = any(str(o).lower() == "true" for o in skos.objects(s, OWL.deprecated))

        # the registers a code list serves: those of the properties that take their values from it
        for prop, scheme in onto.subject_objects(ERAN.inSkosConceptScheme):
            info = self.info.get(str(prop), {})
            areas = {a for a, k in (("rinf", "rinf"), ("eratv", "eratv"), ("evr", "evr")) if info.get(k)}
            for x in [scheme] + list(skos.subjects(SKOS.inScheme, scheme)):
                self.area_of[str(x)] |= areas

    def _add(self, s, kind, g, label_props, index=True):
        label = None
        for p in label_props:
            labels = {o.language: str(o) for o in g.objects(s, p) if isinstance(o, Literal)}
            label = labels.get("en") or labels.get(None) or next(iter(labels.values()), None)
            if label:
                break
        self.info[str(s)] = {"kind": kind, "label": label}
        if index:
            local = re.split(r"[/#]", str(s))[-1]
            if local:
                self.by_local[local].add(str(s))

    def curie(self, iri):
        best = max(((p, ns) for p, ns in self.prefixes.items() if iri.startswith(ns) and p not in ("dcterms",)),
                   key=lambda pn: len(pn[1]), default=None)
        return f"{best[0]}:{iri[len(best[1]):]}" if best else iri

# ------------------------------------------------------------------------------------------- parsing

DATE_DMY, DATE_ISO = re.compile(r"(\d{2})-(\d{2})-(\d{4})"), re.compile(r"(\d{4})-(\d{2})-(\d{2})")
RELEASE = re.compile(r"^## \[(v\d+\.\d+\.\d+)\] - (\d{4}-\d{2}-\d{2})\s*$")
RC = re.compile(r"^### rc\.(\d+) - (\d{4}-\d{2}-\d{2})\s*$")
REVISION = re.compile(r"^(#{2,4}) Revision\s+([\d-]+)\s*(:?)\s*$")
SECTION = re.compile(r"^(#{3,4}) (RINF|ERATV|Telematics ontology|Telematics|xsd2rdf)\s*$")
BULLET = re.compile(r"^(\s*)- (.*)$")
NOTES_LINK = re.compile(r"^See notes \[here\]\((https?://[^)]+)\)")


def parse_date(text, findings, where):
    if m := DATE_ISO.fullmatch(text):
        findings["revision heading formats"]["YYYY-MM-DD"] += 1
        return f"{m[1]}-{m[2]}-{m[3]}"
    if m := DATE_DMY.fullmatch(text):
        findings["revision heading formats"]["DD-MM-YYYY"] += 1
        return f"{m[3]}-{m[2]}-{m[1]}"
    findings["unparsed headings"].add(f"{where}: {text}")
    return None


def parse_changelog(text, findings):
    """The releases, release candidates, change sets and entries, in the order of the file."""
    releases, sets = [], []
    rel = rc = section = None
    rev = None            # (date, heading) of the current revision
    cur_set = last_entry = None

    def current_set():
        nonlocal cur_set
        key = (rel["version"], rc["n"] if rc else None, section, rev[0] if rev else None)
        if cur_set is None or cur_set["key"] != key:
            cur_set = {"key": key, "version": rel["version"], "rc": rc["n"] if rc else None,
                       "rc_date": rc["date"] if rc else None, "section": section,
                       "date": rev[0] if rev else (rc["date"] if rc else None),
                       "heading": rev[1] if rev else None, "entries": []}
            sets.append(cur_set)
        return cur_set

    for n, line in enumerate(text.splitlines(), 1):
        if m := RELEASE.match(line):
            rel = {"version": m[1], "date": m[2], "rcs": [], "notes": None}
            releases.append(rel)
            rc = section = rev = None
            last_entry = None
            continue
        if rel is None:
            continue
        if m := RC.match(line):
            rc = {"n": int(m[1]), "date": m[2]}
            rel["rcs"].append(rc)
            section = rev = None
            continue
        if m := REVISION.match(line):
            level = len(m[1])
            if level == 2:
                findings["headings at the wrong level"].append(f"line {n}: `{line.strip()}` is a level-2 heading, like a release")
            findings["revision heading colon"]["with colon" if m[3] else "without colon"] += 1
            date = parse_date(m[2], findings, f"line {n}")
            rev = (date, line.lstrip("#").strip().rstrip(":"))
            if level == 3 and section and rel["version"] != "v3.2.0":
                section = None
            continue
        if m := SECTION.match(line):
            section, rev = m[2], None
            continue
        if line.startswith("#"):
            findings["unparsed headings"].add(f"line {n}: {line.strip()}")
            continue
        if m := NOTES_LINK.match(line.strip()):
            rel["notes"] = m[1]
            continue
        if m := BULLET.match(line):
            if m[1]:
                findings["indented entries"].append(f"line {n} ({rel['version']})")
            last_entry = {"text": m[2].strip(), "line": n, "table": None}
            current_set()["entries"].append(last_entry)
            continue
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if cells[0] in ("Change",) or set(cells[0]) <= {"-", " "}:
                continue
            last_entry = {"text": cells[0], "line": n, "table": {"reported": cells[1], "fixed_in": cells[2]}}
            current_set()["entries"].append(last_entry)
            continue
        if line.strip() and last_entry and line.startswith(" ") and not line.strip().startswith("---"):
            last_entry["text"] += " " + line.strip()          # continuation of the entry above
        elif not line.strip() or line.strip() == "---":
            last_entry = None if not line.strip() else last_entry
    return releases, sets

# ------------------------------------------------------------------------------------------- names in an entry

CURIE = re.compile(r"(?<![\w/#.:-])([A-Za-z][\w-]*):([A-Za-z0-9_][\w.\-]*)")
BARE = re.compile(r"(?<![\w:/#.-])([A-Za-z][A-Za-z0-9_]*)(?![\w:/-])")
CAMEL = re.compile(r"[a-z][A-Z]|^[A-Z][a-z]+[A-Z]")


def names_in(text, terms, findings):
    """(affected ERA terms, mentioned terms) named in an entry, as IRIs, in order of appearance."""
    found = []                                              # (iri, how)
    code = set(re.findall(r"`([^`]+)`", text))
    stripped = re.sub(r"\]\([^)]*\)", "]", text)          # not the link targets
    for m in CURIE.finditer(stripped):
        p, local = m[1], m[2].rstrip(".-")
        if p not in terms.prefixes:
            if p.lower() not in ("http", "https", "xs", "xml", "e"):
                findings["unknown prefixes"][p] += 1
            continue
        found.append((terms.prefixes[p] + local, "curie"))
    for m in BARE.finditer(stripped):
        tok = m[1]
        if not (tok in code or CAMEL.search(tok)) or tok not in terms.by_local:
            continue
        iris = terms.by_local[tok]
        if len(iris) > 1:
            before = stripped[max(0, m.start() - 40):m.start()].lower()
            want = ("concept scheme", "collection") if "scheme" in before or "collection" in before else \
                   ("shape", "SPARQL constraint") if "shape" in before or "constraint" in before else None
            core = [i for i in iris if (terms.info[i]["kind"] in want if want else i == ERA + tok)]
            if len(core) != 1:
                findings["ambiguous bare names"].add(f"{tok}: {', '.join(sorted(terms.curie(i) for i in iris))}")
                continue
            iris = core
        found.append((next(iter(iris)), "name"))
    seen, affected, mentions = set(), [], []
    for iri, _ in found:
        if iri in seen:
            continue
        seen.add(iri)
        if iri.startswith(ERA) and iri not in terms.annotation_properties:
            affected.append(iri)
        else:
            mentions.append(iri)
    if not affected:                    # an entry about an ERA annotation property itself
        affected = [i for i in mentions if i in terms.annotation_properties]
        mentions = [i for i in mentions if i not in affected]
    for iri in affected:
        if iri not in terms.info:
            findings["names not in the release"][terms.curie(iri)] += 1
    return affected, mentions


ISSUE_LINK = re.compile(r"\[(?:#?\d+|public)\]\((https://gitlab\.com/[^)\s]+/(?:issues|work_items)/\d+)\)")
ISSUE_BARE = re.compile(r"\((?:see )?issue (?:Gitlab )?#?\d+\)", re.I)


def issues_in(entry, findings):
    text = entry["text"] + " " + (entry["table"]["reported"] if entry["table"] else "")
    urls = list(dict.fromkeys(ISSUE_LINK.findall(text)))
    for m in ISSUE_BARE.findall(entry["text"]):
        findings["issue references without a link"].append(f"line {entry['line']}: {m}")
    return urls

# ------------------------------------------------------------------------------------------- classification

VERBS = {
    "added": "added", "add": "added", "introduced": "added", "introduce": "added", "created": "added",
    "declared": "added", "integrated": "added", "completed": "added",
    "changed": "changed", "change": "changed", "modified": "changed", "updated": "changed", "update": "changed",
    "relaxed": "changed", "narrowed": "changed", "widened": "changed", "made": "changed", "enforced": "changed",
    "enforce": "changed", "replaced": "changed", "adjusted": "changed", "adapted": "changed", "aligned": "changed",
    "clarified": "changed", "clarify": "changed", "harmonized": "changed", "restricted": "changed",
    "demoted": "changed", "typed": "changed", "regenerated": "changed", "merged": "changed", "linked": "changed",
    "enhanced": "changed", "shifted": "changed", "converted": "changed", "specifically": "changed",
    "display": "changed", "adopted": "changed", "relabelled": "changed", "more": "changed", "marked": "changed",
    "renamed": "renamed", "rename": "renamed", "moved": "moved", "move": "moved",
    "deprecated": "deprecated", "deprecate": "deprecated",
    "removed": "removed", "remove": "removed", "deleted": "removed", "dropped": "removed", "deactivated": "removed",
    "fixed": "fixed", "fix": "fixed", "corrected": "fixed", "minor": "fixed",
}
LATER_VERB = re.compile(r"(?:;|,? and|\.) (added|declared|renamed|moved|made|removed|deprecated|replaced|changed|fixed|corrected|updated|marked)\b")


def classify_types(entry):
    text = re.sub(r"^NOT BACKWARD COMPATIBLE\s*-\s*", "", entry["text"])
    text = re.sub(r"^\*\*[^*]+\*\*\s*", "", text)
    low = text.lower()
    types = []
    if entry["table"]:
        if re.search(r"\b(removed|dropped|left out)\b", low): types.append("removed")
        elif re.search(r"\brenamed\b", low): types.append("renamed")
        elif re.search(r"\b(are|is) (marked )?deprecated\b|deprecated terms are marked", low): types.append("deprecated")
        elif re.search(r"\b(no longer|resolved|repaired|corrected|fixed)\b|\bnow\b", low): types.append("fixed")
        elif re.search(r"\b(added|new|introduced|gets?|becomes?|are generated|includes?)\b", low): types.append("added")
        else: types.append("changed")
        return types
    first = re.sub(r"[`*]", "", low).split()
    first_word = re.sub(r"[^a-z]", "", first[0]) if first else ""
    if first_word == "marked" and "owl:deprecated" in low:
        types.append("deprecated")
    elif first_word in VERBS:
        types.append(VERBS[first_word])
    elif re.search(r"\bfix", " ".join(first[:2])):
        types.append("fixed")
    else:
        types.append("changed")                       # "X now targets ...", "X is no longer mandatory"
    for v in LATER_VERB.findall(low):
        t = "deprecated" if v == "marked" and "owl:deprecated" in low else VERBS.get(v, "changed")
        if t not in types:
            types.append(t)
    return types


def classify_components(entry, section, affected, terms):
    low = entry["text"].lower()
    comps = []
    def add(c):
        if c not in comps: comps.append(c)
    if entry["table"]:     # the tool that made the change, then what it changed in the bundle, if the row says
        add("xsd2rdf" if "xsd2rdf" in entry["table"]["fixed_in"] else "telematics-pipeline")
        if section == "xsd2rdf":    # the converter's own change list: changes to the tool, not to the ontology
            return comps
    kinds = {terms.info.get(i, {}).get("kind") for i in affected}
    if any("/shapes/" in i for i in affected) or re.search(r"\bshacl\b|\bshapes?\b|\bsh:|constraint|validat|violation|severity|\bwarnings?\b", low):
        add("shapes")
    if kinds & {"concept", "concept scheme", "collection"} or any("/concepts/" in i for i in affected) \
            or re.search(r"concept scheme|\bskos\b(?!:)|skos scheme|\bconcepts?\b|skos:collection", low):
        add("concept-schemes")
    if kinds & {"class", "object property", "datatype property", "annotation property", "datatype"} \
            and re.search(r"range|domain|subclassof|subpropertyof|functionalproperty|owl:|rdfs:|\bclass|propert|annotation|label|definition|scope note|deprecat|datatype|inverse|unit of measure|term status|term_status", low):
        add("ontology")
    if "ontology" not in comps and re.search(r"\bclass(es)?\b|\bpropert(y|ies)\b|\baxioms?\b|\bontology\b|owl:|rdfs:(domain|range|subclassof|subpropertyof)", low) \
            and not re.search(r"concept scheme|\bshapes?\b", low):
        add("ontology")
    if re.search(r"application guide", low): add("application-guides")
    if re.search(r"countries\.ttl|languages\.ttl|reference data|era-lex|authority table|legal references", low): add("reference-data")
    if re.search(r"owl:priorversion|owl:versionuri|owl:versioniri|version number|metadata version|prior version", low): add("release-metadata")
    if not comps:
        add("ontology")
    return comps


TOOLING = {"telematics-pipeline", "xsd2rdf"}


AREA_WORDS = [   # words in the entry or in the local names of its terms that tie it to one register
    ("evr", r"vehicleregistration|vehicle registration|keeper|\bevn\b|registeringcountr"),
    ("eratv", r"vehicletype|vehicle type|authorisingcountr"),
    ("rinf", r"primarylocation|operationalpoint|sectionofline|runningtrack|\bsiding|platformedge|tunnel|netelement|netrelation|"
             r"netpointreference|topologicalcoordinate|linearpositioning|linereference|contactline|subsidiarylocation|"
             r"infrastructuremanager|partoftent|nuts3"),
]
RINF_INDEX = re.compile(r"\b1\.[12]\.\d+\.\d+(?:\.\d+)+\b")


def classify_areas(entry, section, affected, terms):
    low, text = entry["text"].lower(), entry["text"]
    areas = []
    def add(a):
        if a not in areas: areas.append(a)
    if section == "RINF": add("rinf")
    if section == "ERATV": add("eratv")
    if section in ("Telematics", "Telematics ontology", "xsd2rdf") or entry["table"]: add("telematics")
    if re.search(r"\brinf\b", low) or RINF_INDEX.search(text): add("rinf")
    if re.search(r"\beratv\b", low): add("eratv")
    if re.search(r"\bevr\b", low): add("evr")
    if re.search(r"eradis|ec declaration|certification ?level|evidence document|\bedp|\bcld", low): add("eradis")
    if re.search(r"\b(taf|tap|osdm|netex|telematic)", low): add("telematics")
    if re.search(r"era-lex|\btsis?\b|interoperability constituent|legal (act|reference)|directive|\beli\b", low): add("legislation")
    if re.search(r"organisation|orgroles|era:body\b|risc code|revocation", low): add("organisations")
    # the organisation codes register, and the addresses and locations it models with the ISA Locations vocabulary
    if re.search(r"\blocn:|locations vocabulary|\bocr\b|ocr-kg|organisation codes? register", low): add("ocr")
    names = (low + " " + " ".join(re.split(r"[/#]", i)[-1] for i in affected)).lower()
    for area, words in AREA_WORDS:
        if re.search(words, names): add(area)
    for i in affected:
        for a in sorted(terms.area_of.get(i, ())): add(a)
        info = terms.info.get(i, {})
        if info.get("rinf"): add("rinf")
        if info.get("eratv") or "/eratv/" in i: add("eratv")
        if info.get("evr") or "/evr/" in i: add("evr")
    if not areas:
        add("general")
    return areas

# ------------------------------------------------------------------------------------------- affected terms

AFFECTED = ((OWL.Class, "affectedClass"), (OWL.ObjectProperty, "affectedProperty"), (OWL.DatatypeProperty, "affectedProperty"),
            (OWL.AnnotationProperty, "affectedAnnotation"))


def affected_property(onto, iri):
    """chg:affectedClass for an owl:Class, chg:affectedProperty for an object or datatype property, chg:affectedAnnotation
    for an annotation property; None for any other term (a shape, a concept, a datatype) and for a name the ontology
    does not declare."""
    found = {p for t, p in AFFECTED if (URIRef(iri), RDF.type, t) in onto}
    return found.pop() if len(found) == 1 else None


class PriorOntologies:
    """ontology.ttl of earlier releases, to type a term that the release no longer defines from the release before
    the change, where it last existed. Fetched once into SOURCES/history/{tag}/: a release tag does not move."""

    def __init__(self, sources, findings):
        self.dir, self.findings, self.graphs, self.used = sources / "history", findings, {}, set()

    def graph(self, tag):
        if tag not in self.graphs:
            path = self.dir / tag / "ontology.ttl"
            if not path.exists():
                try:
                    print(f"  fetching ontology.ttl at {tag}", file=sys.stderr)
                    body = urllib.request.urlopen(f"{GITLAB}/-/raw/{urllib.parse.quote(tag)}/ontology.ttl", timeout=180).read()
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(body)
                except OSError as e:          # urllib's errors are OSErrors: offline, or no such file at the tag
                    self.findings["prior ontologies not available"].append(f"{tag}: {e}")
            self.graphs[tag] = Graph().parse(path, format="turtle") if path.exists() else None
        return self.graphs[tag]

    def affected_property(self, iri, tag):
        g = self.graph(tag) if tag else None
        p = affected_property(g, iri) if g is not None else None
        if p:
            self.used.add(tag)
        return p

# ------------------------------------------------------------------------------------------- IRIs

def version_iri(tag):
    return URIRef(f"{GITLAB}/-/releases/{tag}")   # the pattern of owl:versionIRI in ontology.ttl, kept as it is


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def set_iri(s):
    parts = [s["version"]] + ([f"rc.{s['rc']}"] if s["rc"] else []) + ([slug(s["section"])] if s["section"] else [])
    if s["heading"]:
        parts.append(s["date"] or slug(s["heading"]))
    elif not s["rc"] and not s["section"]:
        parts.append("notes")
    return URIRef(RECORDS + "/".join(parts))


def semver_key(v):
    m = re.match(r"v(\d+)\.(\d+)\.(\d+)(?:-rc\.(\d+))?", v)
    return (int(m[1]), int(m[2]), int(m[3]), int(m[4]) if m[4] else 10**6)

# ------------------------------------------------------------------------------------------- build

def build(src, conversion_date):
    findings = collections.defaultdict(list)
    for k in ("revision heading formats", "revision heading colon", "unknown prefixes", "names not in the release"):
        findings[k] = collections.Counter()
    for k in ("prefix conflicts", "unparsed headings", "ambiguous bare names", "terms typed from the release before"):
        findings[k] = set()
    print("Reading the terms of the release ...", file=sys.stderr)
    terms = Terms(src["turtle"], findings)
    prior = PriorOntologies(src["dir"], findings)
    releases, sets = parse_changelog(src["changelog"], findings)
    sha = src["commit"]["id"]
    gitlab_release = {r["tag_name"]: r for r in src["releases"]}
    rel_commit = (gitlab_release.get(src["ref"]) or {}).get("commit", {}).get("id")
    if rel_commit and rel_commit != sha:
        findings["tag and release commits"].append(
            f"`{src['ref']}`: the tag points to commit `{sha[:8]}`, the GitLab release to `{rel_commit[:8]}`. "
            "The sources were read at the tag.")

    g = Graph()
    for p, ns in (("chg", CHG), ("chgct", CT), ("chgrt", RT), ("chgcp", CP), ("chgar", AR), ("prov", PROV),
                  ("dct", DCT), ("dcat", DCAT), ("adms", ADMS), ("owl", OWL), ("rdfs", RDFS), ("xsd", XSD),
                  ("era", ERAN), ("era-sh", Namespace(ERA + "shapes/")), ("eracl", Namespace(RECORDS)),
                  ("release", Namespace(f"{GITLAB}/-/releases/"))):
        g.bind(p, ns)

    # versions: every release and release candidate, chained with dcat:previousVersion
    versions = {}
    for rel in releases:
        versions[rel["version"]] = {"tag": rel["version"], "date": rel["date"], "rc": None, "final": rel["version"], "notes": rel["notes"]}
        for rc in rel["rcs"]:
            tag = f"{rel['version']}-rc.{rc['n']}"
            versions[tag] = {"tag": tag, "date": rc["date"], "rc": rc["n"], "final": rel["version"], "notes": None}
    stable = sorted((v for v in versions if "-rc." not in v), key=semver_key)
    for tag, v in versions.items():
        if v["rc"]:
            prev_rc = f"{v['final']}-rc.{v['rc'] - 1}"
            earlier = [s for s in stable if semver_key(s) < semver_key(v["final"])]
            v["prev"] = prev_rc if prev_rc in versions else (earlier[-1] if earlier else None)
        else:
            i = stable.index(tag)
            v["prev"] = stable[i - 1] if i else None
        m = re.match(r"v(\d+)\.(\d+)\.(\d+)", tag)
        v["type"] = "release-candidate" if v["rc"] else ("major" if m[2] == m[3] == "0" else "minor" if m[3] == "0" else "patch")
        gl = gitlab_release.get(tag)
        v["released_at"] = gl["released_at"] if gl else None
        if not gl:
            findings["versions without a GitLab release"].append(tag)
        elif gl["released_at"][:10] != v["date"]:
            findings["release dates that differ from GitLab"].append(
                f"{tag}: change log {v['date']}, GitLab release {gl['released_at'][:10]}")
        iri = version_iri(tag)
        g.add((iri, RDF.type, PROV.Entity)); g.add((iri, RDF.type, ADMS.Asset))
        g.add((iri, RDFS.label, Literal(f"ERA ontology {tag}", lang="en")))
        g.add((iri, DCAT.version, Literal(tag)))
        g.add((iri, DCT.isVersionOf, ONTOLOGY))
        g.add((iri, DCT.issued, Literal(v["date"], datatype=XSD.date)))
        g.add((iri, CHG.releaseType, RT[v["type"]]))
        if v["released_at"]:
            g.add((iri, PROV.generatedAtTime, Literal(v["released_at"].replace(".000", ""), datatype=XSD.dateTime)))
        if v["prev"]:
            g.add((iri, DCAT.previousVersion, version_iri(v["prev"])))
        if v["notes"]:
            g.add((iri, ADMS.versionNotes, Literal(f"Release notes published on GitLab, not in CHANGELOG.md: {v['notes']}", lang="en")))
            g.add((iri, RDFS.seeAlso, URIRef(v["notes"])))

    # change sets and changes
    out_sets, out_changes, used_terms = [], [], set()
    stats = collections.Counter()
    for s in sets:
        siri = set_iri(s)
        prev_release = versions[s["version"]]["prev"]      # where a term this release removed last existed
        label = f"{s['version']}" + (f" release candidate {s['rc']}" if s["rc"] else "") + \
                (f", {s['section']}" if s["section"] else "") + \
                (f", revision of {s['date']}" if s["heading"] else (" release notes" if not s["rc"] and not s["section"] else ""))
        g.add((siri, RDF.type, CHG.ChangeSet))
        g.add((siri, RDFS.label, Literal(label, lang="en")))
        if s["date"]:
            g.add((siri, DCT.date, Literal(s["date"], datatype=XSD.date)))
        g.add((siri, CHG.releasedIn, version_iri(s["version"])))
        if s["rc"]:
            g.add((siri, CHG.preReleasedIn, version_iri(f"{s['version']}-rc.{s['rc']}")))
        set_index = len(out_sets)
        out_sets.append({"iri": str(siri), "label": label, "version": s["version"],
                         "rc": f"{s['version']}-rc.{s['rc']}" if s["rc"] else None,
                         "section": s["section"], "date": s["date"], "heading": s["heading"]})
        seen_hash = set()
        for e in s["entries"]:
            text = e["text"]
            h = hashlib.sha1(re.sub(r"\s+", " ", text).strip().encode()).hexdigest()[:8]
            while h in seen_hash:
                findings["repeated entries"].append(f"line {e['line']}: {text[:80]}")
                h = hashlib.sha1((h + "x").encode()).hexdigest()[:8]
            seen_hash.add(h)
            ciri = URIRef(f"{siri}/{h}")
            affected, mentions = names_in(text, terms, findings)
            issues = issues_in(e, findings)
            words = dict(e, text=re.sub(r"\]\([^)]*\)", "]", text))   # the words, not the link targets (URLs say era-ontology, rinf)
            types = classify_types(words)
            comps = classify_components(words, s["section"], affected, terms)
            areas = classify_areas(words, s["section"], affected, terms)
            breaking = bool(re.search(r"NOT BACKWARD COMPATIBLE|\*\*Breaking:\*\*", text))
            g.add((ciri, RDF.type, CHG.Change))
            g.add((ciri, DCT.isPartOf, siri))
            g.add((ciri, DCT.description, Literal(text, lang="en")))
            for t in types: g.add((ciri, CHG.changeType, CT[t]))
            for c in comps: g.add((ciri, CHG.component, CP[c]))
            for a in areas: g.add((ciri, CHG.area, AR[a]))
            if breaking: g.add((ciri, CHG.breakingChange, Literal(True)))
            # the most specific property: a class, an object or datatype property, an annotation property, else any other
            # term. The type is the
            # release's; a term the release no longer defines takes the type it had in the release before.
            for i in affected:
                p = affected_property(terms.onto, i)
                if p is None and i not in terms.info:
                    p = prior.affected_property(i, prev_release)
                    if p:
                        findings["terms typed from the release before"].add(f"`{terms.curie(i)}`: chg:{p}, from {prev_release}")
                p = p or "affectedTerm"
                g.add((ciri, CHG[p], URIRef(i)))
                stats[p] += 1
            for i in mentions: g.add((ciri, CHG.mentions, URIRef(i)))
            for u in issues: g.add((ciri, CHG.issue, URIRef(u)))
            used_terms.update(affected); used_terms.update(mentions)
            stats["changes"] += 1; stats["with terms"] += bool(affected); stats["with issues"] += bool(issues)
            out_changes.append({"iri": str(ciri), "set": set_index, "text": text, "types": types,
                                "components": comps, "areas": areas, "breaking": breaking,
                                "terms": [terms.curie(i) for i in affected], "mentions": [terms.curie(i) for i in mentions],
                                "issues": issues, "line": e["line"]})

    # the change log graph itself: what it was derived from, and how
    changelog_src = URIRef(f"{GITLAB}/-/blob/{sha}/CHANGELOG.md")
    conv = URIRef(f"{RECORDS}conversion/{conversion_date}-{sha[:8]}")
    g.add((GRAPH, RDF.type, PROV.Entity))
    g.add((GRAPH, DCT.title, Literal("ERA ontology change log, structured", lang="en")))
    g.add((GRAPH, DCT.description, Literal(
        f"The entries of CHANGELOG.md of the ERA ontology at {src['ref']}, as change sets and changes with their dates, "
        "versions, change types, affected terms and issues. Change types, components and application areas were derived "
        "automatically from the text of each entry.", lang="en")))
    g.add((GRAPH, PROV.wasDerivedFrom, changelog_src))
    g.add((GRAPH, PROV.wasGeneratedBy, conv))
    g.add((conv, RDF.type, PROV.Activity))
    g.add((conv, RDFS.label, Literal(f"Conversion of CHANGELOG.md at {src['ref']} to RDF", lang="en")))
    g.add((conv, DCT.date, Literal(conversion_date, datatype=XSD.date)))
    for f in ["CHANGELOG.md"] + list(src["turtle"]):
        g.add((conv, PROV.used, URIRef(f"{GITLAB}/-/blob/{sha}/{f}")))
    for tag in sorted(prior.used, key=semver_key):      # the earlier ontologies that typed removed terms
        g.add((conv, PROV.used, URIRef(f"{GITLAB}/-/blob/{tag}/ontology.ttl")))
    script = URIRef("https://github.com/gatemezing/onto-dissemination/blob/main/onto-changelog-structure/scripts/build_changelog.py")
    g.add((conv, PROV.wasAssociatedWith, script))
    g.add((script, RDF.type, PROV.SoftwareAgent))

    # term descriptions for the viewer
    out_terms = {}
    for i in sorted(used_terms):
        info = terms.info.get(i)
        c = terms.curie(i)
        if info:
            out_terms[c] = {"iri": i, **{k: v for k, v in info.items() if v not in (None, [], False)}, "inRelease": True}
        else:
            out_terms[c] = {"iri": i, "inRelease": False, "era": i.startswith(ERA)}

    header = ontology_header_facts(terms.onto)
    payload = {
        "generated": conversion_date,
        "source": {"ref": src["ref"], "commit": sha, "committed": src["commit"]["committed_date"][:10],
                   "changelog": str(changelog_src), "repository": GITLAB},
        "versions": sorted(({"tag": t, "iri": str(version_iri(t)), "date": v["date"], "releasedAt": v["released_at"],
                             "type": v["type"], "prev": v["prev"], "final": v["final"], "notes": v["notes"]}
                            for t, v in versions.items()), key=lambda v: semver_key(v["tag"]), reverse=True),
        "sets": out_sets, "changes": out_changes, "terms": out_terms, "model": model_of(),
    }
    return g, payload, findings, stats, header


def ontology_header_facts(onto):
    o = ONTOLOGY
    notes = [str(n) for n in onto.objects(o, SKOS.changeNote)]
    prior = list(onto.objects(o, OWL.priorVersion))
    return {"versionIRI": [str(x) for x in onto.objects(o, OWL.versionIRI)],
            "priorVersion": [(str(x), "IRI" if isinstance(x, URIRef) else f"literal {x.datatype}") for x in prior],
            "versionInfo": [str(x) for x in onto.objects(o, OWL.versionInfo)],
            "modified": sorted(str(x)[:10] for x in onto.objects(o, DCT.modified)),
            "changeNoteChars": [len(n) for n in notes]}

# ------------------------------------------------------------------------------------------- the model, for the viewer

MODEL_FILES = {"vocabulary": HERE / "vocabulary" / "chg.ttl", "concepts": HERE / "vocabulary" / "chg-concepts.ttl",
               "shapes": HERE / "shapes" / "changelog-shapes.ttl", "schema": HERE / "mapping" / "release.schema.json"}


def model_of(files=MODEL_FILES):
    """What the viewer shows of the model itself: the terms of the vocabulary, the controlled values with their labels,
    and the rules of the shapes. Read from the files, so that a change to one of them changes the viewer."""
    sh = Namespace("http://www.w3.org/ns/shacl#")
    voc, con, shp = (Graph().parse(files[k], format="turtle") for k in ("vocabulary", "concepts", "shapes"))
    schema = json.loads(files["schema"].read_text(encoding="utf-8"))["$defs"]["change"]["properties"]

    def text(g, s, p):
        return next(iter(sorted(str(o) for o in g.objects(s, p))), "")

    kinds = ((OWL.Class, "class"), (OWL.ObjectProperty, "object property"), (OWL.DatatypeProperty, "datatype property"),
             (OWL.AnnotationProperty, "annotation property"))
    terms = [{"name": "chg:" + str(s)[len(str(CHG)):], "iri": str(s), "kind": kind, "label": text(voc, s, RDFS.label),
              "definition": text(voc, s, SKOS.definition)}
             for t, kind in kinds for s in sorted(voc.subjects(RDF.type, t)) if str(s).startswith(str(CHG))]

    def values(ns, order=()):
        found = {str(s)[len(str(ns)):]: s for s in con.subjects(RDF.type, SKOS.Concept) if str(s).startswith(str(ns))}
        ids = [i for i in order if i in found] + sorted(set(found) - set(order))      # the order of the records' schema
        return [{"id": i, "label": text(con, found[i], SKOS.prefLabel), "notation": text(con, found[i], SKOS.notation),
                 "definition": text(con, found[i], SKOS.definition)} for i in ids]

    rules = []
    for shape in sorted(shp.subjects(RDF.type, sh.NodeShape)):
        level = shp.value(shape, sh.severity) or sh.Violation
        for node in [shape, *shp.objects(shape, sh.property), *shp.objects(shape, sh.sparql)]:
            for m in shp.objects(node, sh.message):
                rules.append({"shape": text(shp, shape, RDFS.label), "message": re.sub(r"\{[?$](\w+)\}", r"[\1]", str(m)),
                              "severity": str(shp.value(node, sh.severity) or level).split("#")[-1]})
    onto = URIRef(str(CHG))
    return {"iri": str(onto), "version": text(voc, onto, OWL.versionInfo), "terms": terms,
            "types": values(CT, schema["type"]["items"]["enum"]), "areas": values(AR, schema["areas"]["items"]["enum"]),
            "components": values(CP, schema["components"]["items"]["enum"]), "release_types": values(RT),
            "rules": sorted(rules, key=lambda r: (r["shape"], r["severity"], r["message"]))}

# ------------------------------------------------------------------------------------------- outputs

def write_turtle(g):
    DATA.mkdir(exist_ok=True)
    body = g.serialize(format="turtle")
    body = body.decode() if isinstance(body, bytes) else body
    head = ("# ERA ontology change log, structured - GENERATED by scripts/build_changelog.py from CHANGELOG.md.\n"
            "# Do not edit by hand: rerun the script. Vocabulary: vocabulary/chg.ttl and vocabulary/chg-concepts.ttl.\n"
            "# Proposed named graph: http://data.europa.eu/949/graph/changelog\n\n")
    (DATA / "changelog.ttl").write_text(head + body, encoding="utf-8")


def write_viewer(payload):
    html = VIEWER.read_text(encoding="utf-8")
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    new, n = re.subn(r'(<script id="changelog-data" type="application/json">)(.*?)(</script>)',
                     lambda m: m[1] + data + m[3], html, count=1, flags=re.S)
    if n != 1:
        sys.exit(f"{VIEWER.name}: no <script id=\"changelog-data\"> element to fill")
    VIEWER.write_text(new, encoding="utf-8")


def write_report(payload, findings, stats, header):
    RESULTS.mkdir(exist_ok=True)
    s = payload["source"]
    L = [f"# Build report", "",
         f"Generated by `scripts/build_changelog.py` on {payload['generated']} from CHANGELOG.md at "
         f"`{s['ref']}` (commit `{s['commit'][:8]}`, {s['committed']}).", "",
         "## Counts", "",
         f"- {len(payload['versions'])} versions ({sum(v['type'] == 'release-candidate' for v in payload['versions'])} release candidates), "
         f"{len(payload['sets'])} change sets, {stats['changes']} changes.",
         f"- {stats['with terms']} changes name at least one ERA term; {stats['with issues']} link at least one issue.",
         f"- Affected terms, by the most specific property: {stats['affectedClass']} `chg:affectedClass` (classes), "
         f"{stats['affectedProperty']} `chg:affectedProperty` (object and datatype properties), {stats['affectedAnnotation']} "
         f"`chg:affectedAnnotation` (annotation properties), {stats['affectedTerm']} `chg:affectedTerm` (shapes, concepts and "
         "concept schemes, and names that no release declares).",
         f"- {len(payload['terms'])} distinct terms named, {sum(1 for t in payload['terms'].values() if not t['inRelease'] and t.get('era'))} "
         f"of them ERA terms that are not in {s['ref']} (removed, renamed or misspelt).", "",
         "## The ontology header today", "",
         f"- `owl:versionIRI` {', '.join(header['versionIRI'])}",
         f"- `owl:priorVersion` {', '.join(f'{x} ({k})' for x, k in header['priorVersion'])}",
         f"- `owl:versionInfo` {', '.join(header['versionInfo'])}",
         f"- {len(header['modified'])} `dcterms:modified` values on the ontology IRI, from {header['modified'][0] if header['modified'] else '-'} "
         f"to {header['modified'][-1] if header['modified'] else '-'}",
         f"- `skos:changeNote` on the ontology IRI: {', '.join(f'{n:,} characters' for n in header['changeNoteChars']) or 'none'}", "",
         "## What the conversion found in CHANGELOG.md", ""]
    def section(title, items, note=""):
        if not items:
            return
        L.append(f"### {title}" + (f" ({len(items)})" if not isinstance(items, collections.Counter) else ""))
        L.append("")
        if note:
            L.extend([note, ""])
        if isinstance(items, collections.Counter):
            L.extend(f"- `{k}` × {v}" for k, v in items.most_common())
        else:
            L.extend(f"- {x}" for x in sorted(items) if x)
        L.append("")
    section("Tag and release commits", findings["tag and release commits"])
    section("Revision heading date formats", findings["revision heading formats"],
            "Two date formats in the revision headings; a structured record has one (xsd:date).")
    section("Revision headings with and without a colon", findings["revision heading colon"])
    section("Headings at the wrong level", findings["headings at the wrong level"])
    section("Unparsed headings", findings["unparsed headings"])
    section("Indented entries", findings["indented entries"],
            "Entries indented four spaces: Markdown renders them as a code block, not as a list.")
    section("Release dates that differ from GitLab", findings["release dates that differ from GitLab"],
            "The change log date is kept as `dct:issued`; the GitLab release time as `prov:generatedAtTime`.")
    section("Versions without a GitLab release", findings["versions without a GitLab release"],
            "Their version IRI follows the pattern of the others but does not resolve.")
    section("Issue references without a link", findings["issue references without a link"])
    section("Terms typed from the release before", findings["terms typed from the release before"],
            f"Not in {s['ref']} (removed or renamed): typed as a class or a property (data, object or annotation) from ontology.ttl of the release before "
            "the change, where they last existed.")
    section("Earlier ontologies not available", findings["prior ontologies not available"])
    section("ERA names that are not in the release", findings["names not in the release"],
            f"Named in an entry with a known prefix but declared nowhere in {s['ref']}: removed or renamed since (expected for history), or misspelt.")
    section("Unknown prefixes", findings["unknown prefixes"])
    section("Ambiguous bare names", findings["ambiguous bare names"])
    section("Prefix conflicts between the ERA files", findings["prefix conflicts"])
    section("Repeated entries in one change set", findings["repeated entries"])
    (RESULTS / "build-report.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--ref", default=PINNED_REF)
    ap.add_argument("--sources", type=pathlib.Path, default=HERE / ".sources")
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    ap.add_argument("--data", action="store_true", help="also write data/changelog.ttl and the viewer from CHANGELOG.md")
    a = ap.parse_args()
    if a.fetch:
        fetch(a.ref, a.sources)
    src = load_sources(a.sources)
    g, payload, findings, stats, header = build(src, a.date)
    if a.data:
        write_turtle(g)
        write_viewer(payload)
    write_report(payload, findings, stats, header)
    print(f"{len(payload['versions'])} versions, {len(payload['sets'])} change sets, {stats['changes']} changes, "
          f"{len(g)} triples -> " + (f"data/changelog.ttl, {VIEWER.name}, " if a.data else "") + "results/build-report.md")


if __name__ == "__main__":
    main()
