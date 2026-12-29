#!/usr/bin/env python3
"""Validate RUN/oss-va.ttl and write RUN/results.md.

RUN is the run folder (--run): output (default, gitignored) or examples/fictional (the fictional example, with
--fictional). It must be the folder scripts/run.sh last prepared (build/inputs.json).

Checks, in order:
  1. parse          the output and the vocabulary parse as Turtle
  2. declared       every class and property the output uses is declared by ERA ontology v4.0.2, VPA or
                    vocabulary/oss.ttl, and object/datatype properties get IRIs/literals as declared
  3. concepts       every concept cited is described in ERA's SKOS (RUN/reference/concepts.ttl) or the vocabulary,
                    and sits in the scheme the property names with era:inSkosConceptScheme
  4. restrictions   each coded restriction in the output agrees with mapping/tables/restriction-codes.csv,
                    and class B codes 2.5.1NN with concept notation NN
  5. identifiers    every European vehicle number has 12 digits and a valid check digit (UIC leaflet 920-1),
                    every authorisation IRI ends with a well-formed EIN, its dct:identifier, and organisations,
                    roles, sites and addresses follow OCR-KG's IRI pattern (README, section 4.7): a body in OCR-KG's
                    form is in OCR-KG (RUN/reference/bodies.ttl), the others sit under body/organisation/oss/
  6. personal data  no value of the fields prepare_input.py removes, no e-mail address, no phone number
  7. ERATV          the application's copy of each vehicle type equals ERATV-KG's record (RUN/reference/eratv-types.ttl);
                    with --fictional: the invented type is not in ERATV-KG, and no invented body is in OCR-KG
  8. SHACL          pySHACL with ERA's production shapes and the EVR and ERATV application-guide shapes (UAT),
                    on the output + vocabulary + reference graphs + ontologies; only output nodes are reported
  9. OWL            ROBOT: HermiT consistency of ERA + VPA + vocabulary + output (adminUnitL1 left out: KNOWN), and the OWL 2 DL profile
                    against the same check on ERA + VPA alone (what the output adds)

Needs python3 with rdflib and pyshacl; Java and ROBOT (env ROBOT_JAR, default ~/robot/robot.jar) for step 9.
Run scripts/run.sh and scripts/fetch_reference.py first. Usage: validate.py [--run DIR] [--fictional] [--skip-shacl] [--skip-owl]
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import time

import rdflib
from rdflib import OWL, RDF, RDFS, XSD, Literal, URIRef
from rdflib.namespace import SH

HERE = pathlib.Path(__file__).resolve().parent.parent
# Defects on ERA's side that the mapping cannot satisfy both ways. Each is reported as KNOWN by the check that
# finds it; a check that no longer finds one fails, so that the mapping is revisited when ERA fixes it (README, section 7).
KNOWN = {
    "adminUnitL1": ("locn:adminUnitL1 is a datatype property but has IRIs",
                    "ERA ontology v4.0.2 declares locn:adminUnitL1 a datatype property, as LOCN does (a literal); ERA's "
                    "AddressShape requires an IRI, and OCR-KG publishes country IRIs. The mapping follows the shape and OCR-KG."),
    "activity-scheme": ("era:shapes/ActivityTypeSKOS rejects rcs-activity-types/Submit",
                        "the rule accepts only concepts of concepts/activities/Activities, whose one concept is OCR's "
                        "RevocationCodeActivity; ERA's scheme for requests, cases and scopes (rcs-activity-types: Submit, "
                        "Approve, Reject, …) is rejected whole. The mapping keeps Submit."),
    "application-rule": ("era:shapes/VPAPermissionTypeSPARQL flags every application with a case type",
                         "its FILTER (!isLiteral(?t) || ?t != C2T || ?t != NEW) holds for every value, so any "
                         "application whose case has a vpa:permissionType is a violation (marked \"incomplete\" in the shape). "
                         "Same text in PROD and the ERATV application guide."),
}
# SHACL-SPARQL constraints behind the known defects, by sh:sourceConstraint
ERA_SHAPES = "http://data.europa.eu/949/shapes/"
KNOWN_CONSTRAINTS = {URIRef(ERA_SHAPES + "ActivityTypeSKOS"): "activity-scheme",
                     URIRef(ERA_SHAPES + "VPAPermissionTypeSPARQL"): "application-rule"}
LOCN_ADMIN = URIRef("http://www.w3.org/ns/locn#adminUnitL1")
CACHE = HERE / ".cache"
RUN = HERE / "output"           # set from --run in main()
REF = RUN / "reference"
OUT = RUN / "oss-va.ttl"
VOCAB = HERE / "vocabulary" / "oss.ttl"
ROBOT = os.environ.get("ROBOT_JAR", str(pathlib.Path.home() / "robot" / "robot.jar"))
ERA = "http://data.europa.eu/949/"
SKOS = rdflib.Namespace("http://www.w3.org/2004/02/skos/core#")
SHAPES = [("ERA production shapes (ERA-Onto graph/shacl)", CACHE / "prod-shacl.ttl"),
          ("EVR application guide (UAT)", CACHE / "evr-appGuide-shapes.ttl"),
          ("ERATV application guide (UAT)", CACHE / "eratv-appGuide-shapes.ttl")]
PREFIXES = {ERA: "era:", "https://w3id.org/vpa#": "vpa:", "http://purl.org/dc/terms/": "dct:", "http://data.europa.eu/dy6/def/oss/": "oss:",
            "http://www.w3.org/ns/locn#": "locn:", "http://www.w3.org/ns/org#": "org:", "http://purl.org/goodrelations/v1#": "gr:",
            str(SKOS): "skos:", str(RDFS): "rdfs:", str(XSD): "xsd:", str(SH): "sh:", "http://data.europa.eu/949/oss/": "oss-data:"}


def short(x) -> str:
    x = str(x)
    for ns, p in PREFIXES.items():
        if x.startswith(ns):
            return p + x[len(ns):]
    return x


class Report:
    def __init__(self):
        self.lines, self.failed = [], 0

    def section(self, title):
        self.lines += ["", f"## {title}", ""]

    def check(self, name, ok, detail=""):
        self.failed += not ok
        self.lines.append(f"- {'PASS' if ok else 'FAIL'} {name}" + (f": {detail}" if detail else ""))
        print(("PASS " if ok else "FAIL ") + name + (f": {detail}" if detail else ""), flush=True)

    def known(self, key, found: bool, where=""):
        """A known ERA defect that this check expects to meet: KNOWN while found, FAIL once it is gone."""
        title, why = KNOWN[key]
        if found:
            self.lines.append(f"- KNOWN {title}{f' ({where})' if where else ''}: {why}")
            print(f"KNOWN {title}{f' ({where})' if where else ''}", flush=True)
        else:
            self.check(f"known defect still present: {title}{f' ({where})' if where else ''}", False,
                       "no longer found: revisit the mapping (README, section 7)")

    def text(self, line=""):
        self.lines.append(line)


def graph(*paths) -> rdflib.Graph:
    g = rdflib.Graph()
    for p in paths:
        g.parse(p, format="turtle")
    return g


def uic_check_digit(eleven: str) -> int:
    total = sum(sum(divmod(int(d) * (2 if i % 2 == 0 else 1), 10)) for i, d in enumerate(eleven))
    return (10 - total % 10) % 10


def strings(o, found: set[str]) -> set[str]:
    if isinstance(o, dict):
        for v in o.values():
            strings(v, found)
    elif isinstance(o, list):
        for v in o:
            strings(v, found)
    elif isinstance(o, str) and len(o.strip()) >= 4:
        found.add(o.strip())
    return found


def removed_values() -> set[str]:
    """The string values that occur only in the fields prepare_input.py removes: in the raw exports' removed
    fields (the files build/inputs.json names), and nowhere in the prepared input the mapping reads (a company's
    postcode in its billing address is also in its published address)."""
    sys.path.insert(0, str(HERE / "scripts"))
    import prepare_input as pi
    found: set[str] = set()

    def collect(o):
        strings(o, found)

    inputs = json.loads((HERE / "build" / "inputs.json").read_text(encoding="utf-8"))
    for f in inputs["list"]:
        for rec in json.loads((HERE / f).read_text(encoding="utf-8")).get("applicationListDTO") or []:
            for k in pi.LIST_DROP:
                collect(rec.get(k))
    apps = []
    for f in inputs["details"]:
        det = json.loads((HERE / f).read_text(encoding="utf-8"))
        apps += det if isinstance(det, list) else [det]
    for app in apps:
        for k in pi.DETAILS_DROP:
            collect(app.get(k))
        bodies = [app.get("applicantBody")] + [b for n in pi.BODY_LISTS for b in app.get(n) or []] + \
                 [v.get("authorisationHolder") for v in app.get("variantsTypesList") or []]
        for b in bodies:
            for k in pi.BODY_DROP:
                collect((b or {}).get(k))
    kept: set[str] = set()
    for f in ("applications-list.json", "applications-details.json"):
        strings(json.loads((HERE / "build" / f).read_text(encoding="utf-8")), kept)
    return found - kept


def prepare_shapes(shapes: rdflib.Graph) -> list[str]:
    """The pySHACL workarounds for ERA's shapes (memory: pyshacl-era-shapes; crd-kg/scripts/validate.py)."""
    from rdflib.plugins.sparql import prepareQuery
    std = {"era": ERA, "rdf": str(RDF), "rdfs": str(RDFS), "skos": str(SKOS), "xsd": str(XSD), "owl": str(OWL), "sh": str(SH),
           "geo": "http://www.opengis.net/ont/geosparql#", "time": "http://www.w3.org/2006/time#", "dct": "http://purl.org/dc/terms/",
           "foaf": "http://xmlns.com/foaf/0.1/", "vpa": "https://w3id.org/vpa#", "era-sh": ERA + "shapes/",
           "org": "http://www.w3.org/ns/org#", "locn": "http://www.w3.org/ns/locn#"}
    onto = URIRef(ERA)
    notes = []
    for d in list(shapes.subjects(SH.prefix, Literal("geosparql"))):
        for h in list(shapes.subjects(SH.declare, d)):
            shapes.remove((h, SH.declare, d))
    for pred in (SH.select, SH.ask):
        for c, q in list(shapes.subject_objects(pred)):
            if "geosparql:" in str(q):
                shapes.set((c, pred, Literal(str(q).replace("geosparql:", "geo:"))))
    for c in set(shapes.subjects(SH.select, None)) | set(shapes.subjects(SH.ask, None)):
        if shapes.value(c, SH.prefixes) is None:
            shapes.add((c, SH.prefixes, onto))
    for holder in set(shapes.objects(None, SH.prefixes)) | {onto}:
        have = {str(shapes.value(d, SH.prefix)) for d in shapes.objects(holder, SH.declare)}
        for pfx, ns in std.items():
            if pfx not in have:
                d = rdflib.BNode()
                shapes.add((holder, SH.declare, d)); shapes.add((d, SH.prefix, Literal(pfx)))
                shapes.add((d, SH.namespace, Literal(ns, datatype=XSD.anyURI)))
    for c, q in list(shapes.subject_objects(SH.select)):
        if re.search(r"SELECT\s+\$this\s+\$PATH\b", str(q)):
            shapes.set((c, SH.select, Literal(re.sub(r"(SELECT\s+\$this)\s+\$PATH\b", r"\1", str(q)))))
            notes.append(f"patched SELECT $this $PATH in {short(c)}")
    for c, q in list(shapes.subject_objects(SH.select)) + list(shapes.subject_objects(SH.ask)):
        pre = dict(std)
        for holder in shapes.objects(c, SH.prefixes):
            for d in shapes.objects(holder, SH.declare):
                px, nsv = shapes.value(d, SH.prefix), shapes.value(d, SH.namespace)
                if px is not None and nsv is not None and str(nsv).startswith("http"):
                    pre[str(px)] = str(nsv)
        try:
            if re.search(r"\bSERVICE\b", str(q), re.I):
                raise ValueError("federated SERVICE query")
            head = "".join(f"PREFIX {k}: <{v}>\n" for k, v in pre.items())
            prepareQuery(head + str(q).replace("$this", "?this").replace("$value", "?value").replace("$PATH", "?pathPlaceholder"))
        except Exception as e:
            notes.append(f"dropped unparseable constraint {short(c)}: {str(e).splitlines()[0][:100]}")
            for owner in list(shapes.subjects(SH.sparql, c)):
                shapes.remove((owner, SH.sparql, c))
    return notes


def robot(*args) -> subprocess.CompletedProcess:
    return subprocess.run(["java", "-Xmx6g", "-jar", ROBOT, *args], capture_output=True, text=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--run", default="output", help="run folder, relative to json-oss-mapping/")
    ap.add_argument("--fictional", action="store_true", help="the run's data is invented: check it matches no register record")
    ap.add_argument("--skip-shacl", action="store_true")
    ap.add_argument("--skip-owl", action="store_true")
    args = ap.parse_args()
    global RUN, REF, OUT
    RUN = HERE / args.run
    REF, OUT = RUN / "reference", RUN / "oss-va.ttl"
    prepared = json.loads((HERE / "build" / "inputs.json").read_text(encoding="utf-8"))["run"]
    if prepared != args.run:
        sys.exit(f"build/ holds the input prepared for {prepared}, not {args.run}: run scripts/run.sh for {args.run} first")
    rep = Report()
    rep.text(f"# Validation of {args.run}/oss-va.ttl" + (" (fictional data)" if args.fictional else ""))
    rep.text("")
    rep.text(f"Run {time.strftime('%Y-%m-%d %H:%M %Z')} by tests/validate.py. ERA ontology: "
             f"{', '.join(sorted(str(o) for o in graph(CACHE / 'era-ontology.ttl').objects(URIRef(ERA), OWL.versionInfo)))}.")

    # 1 ---------------------------------------------------------------------------------------------
    rep.section("1. Parse")
    out, vocab = graph(OUT), graph(VOCAB)
    rep.check("output parses", True, f"{len(out)} triples, {len(set(out.subjects()))} subjects")
    rep.check("vocabulary parses", True, f"{len(vocab)} triples")
    counts = collections.Counter(short(o) for o in out.objects(None, RDF.type))
    rep.text("")
    rep.text("| Class | Instances |")
    rep.text("|---|---|")
    for c, n in sorted(counts.items()):
        rep.text(f"| `{c}` | {n} |")

    # 2 ---------------------------------------------------------------------------------------------
    rep.section("2. Declared terms")
    onto = graph(CACHE / "era-ontology.ttl", CACHE / "vpa.ttl", VOCAB)
    kinds = {OWL.ObjectProperty: "object", OWL.DatatypeProperty: "datatype", OWL.AnnotationProperty: "annotation"}
    undeclared, misuse = [], []
    for p in sorted(set(out.predicates()) - {RDF.type}):
        declared = {kinds[t] for t in onto.objects(p, RDF.type) if t in kinds}
        if not declared:
            undeclared.append(short(p))
            continue
        objs = list(out.objects(None, p))
        if declared == {"object"} and any(isinstance(o, Literal) for o in objs):
            misuse.append(f"{short(p)} is an object property but has literals")
        if declared == {"datatype"} and any(not isinstance(o, Literal) for o in objs):
            misuse.append(f"{short(p)} is a datatype property but has IRIs")
    classes = sorted({c for c in out.objects(None, RDF.type)} - {c for c in out.objects(None, RDF.type) if (c, RDF.type, OWL.Class) in onto})
    rep.check("every property is declared", not undeclared, ", ".join(undeclared) or f"{len(set(out.predicates())) - 1} properties")
    rep.check("every class is declared", not classes, ", ".join(short(c) for c in classes) or f"{len(counts)} classes")
    admin = KNOWN["adminUnitL1"][0]
    rep.known("adminUnitL1", admin in misuse, "declared terms")
    rep.check("object and datatype properties used as declared", not [m for m in misuse if m != admin],
              "; ".join(m for m in misuse if m != admin))

    # 3 ---------------------------------------------------------------------------------------------
    rep.section("3. Concepts")
    concepts = graph(REF / "concepts.ttl") + vocab
    roots = ("http://data.europa.eu/949/concepts/", "http://publications.europa.eu/resource/authority/", "http://data.europa.eu/dy6/id/concepts/")
    cited = {(p, o) for p, o in out.predicate_objects() if isinstance(o, URIRef) and str(o).startswith(roots)}
    unknown = sorted({short(o) for _, o in cited if (o, RDF.type, SKOS.Concept) not in concepts})
    rep.check("every cited concept is described", not unknown, ", ".join(unknown) or f"{len({o for _, o in cited})} concepts")
    wrong_scheme = []
    for p, o in sorted(cited):
        for scheme in onto.objects(p, URIRef(ERA + "inSkosConceptScheme")):
            if (o, SKOS.inScheme, scheme) not in concepts:
                wrong_scheme.append(f"{short(p)} {short(o)} not in {short(scheme)}")
    rep.check("every concept is in the scheme its property names", not wrong_scheme, "; ".join(wrong_scheme))

    # 4 ---------------------------------------------------------------------------------------------
    rep.section("4. Coded restrictions")
    with (HERE / "mapping" / "tables" / "restriction-codes.csv").open(encoding="utf-8") as f:
        table = {(URIRef(r["property"]), URIRef(r["concept"])) for r in csv.DictReader(f)}
    prot = URIRef(ERA + "protectionLegacySystem")
    restriction = URIRef(ERA + "VehicleTypeAuthorisationRestriction")
    bad = []
    for r in out.subjects(RDF.type, restriction):
        for p, o in out.predicate_objects(r):
            if not isinstance(o, URIRef) or p == RDF.type:
                continue
            if p == prot:
                if not re.fullmatch(r".*/train-protection-legacy-systems/\d{2}", str(o)):
                    bad.append(f"{short(p)} {short(o)}")
            elif (p, o) not in table:
                bad.append(f"{short(p)} {short(o)}")
    rep.check("restriction values agree with the table", not bad, "; ".join(bad))

    # 5 ---------------------------------------------------------------------------------------------
    rep.section("5. Identifiers")
    evns = [str(o) for o in out.objects(None, URIRef(ERA + "vehicleNumber"))]
    wrong = [e for e in evns if not re.fullmatch(r"\d{12}", e) or uic_check_digit(e[:11]) != int(e[11])]
    rep.check("12 digits and a valid check digit", not wrong and bool(evns), ", ".join(wrong) or ", ".join(sorted(evns)))
    # an authorisation's IRI ends with its EIN (README, section 4.2)
    auths = sorted(out.subjects(URIRef("http://purl.org/dc/terms/issued"), None))
    bad_iri = []
    for a in auths:
        ein = str(out.value(a, URIRef("http://purl.org/dc/terms/identifier")))
        if str(a) != f"{ERA}oss/authorisation/{ein}" or not re.fullmatch(r"[A-Z]{2}\d{10}", ein):
            bad_iri.append(f"{short(a)} (EIN {ein})")
    rep.check("authorisation IRIs end with a well-formed EIN", bool(auths) and not bad_iri,
              "; ".join(bad_iri) or ", ".join(short(a) for a in auths))
    # organisations, roles, sites and addresses in OCR-KG's pattern (README, section 4.7)
    org, oss_org = ERA + "body/organisation/", ERA + "body/organisation/oss/"
    known = graph(REF / "bodies.ttl")
    bad, registered, minted = [], [], []
    for b in sorted(set(out.subjects(RDF.type, URIRef(ERA + "Body"))) | set(out.objects(None, URIRef(ERA + "roleOf")))):
        sb = str(b)
        if sb.startswith(oss_org) and re.fullmatch(r"(nb|vat|guid)-[A-Za-z0-9-]+", sb[len(oss_org):]):
            minted.append(b)
        elif re.fullmatch(r"[A-Za-z0-9]{4}", sb[len(org):]) and sb.startswith(org):
            registered.append(b)
            if (b, RDF.type, URIRef(ERA + "Body")) not in known:
                bad.append(f"{short(b)} is not in OCR-KG")
            code = out.value(b, URIRef(ERA + "organisationCode"))
            if code is not None and str(code) != sb[len(org):]:
                bad.append(f"{short(b)} has era:organisationCode {code}")
        else:
            bad.append(f"{short(b)}: not an OCR-KG or oss/ body IRI")
    for r in sorted(out.subjects(URIRef(ERA + "roleOf"), None)):
        b, c = str(out.value(r, URIRef(ERA + "roleOf"))), out.value(r, URIRef(ERA + "hasOrganisationRole"))
        base, code = (oss_org, b[len(oss_org):]) if b.startswith(oss_org) else (org, b[len(org):])
        if c is None or str(r) != f"{base}organisationRole/{code}/{str(c).rsplit('/', 1)[-1]}":
            bad.append(f"role {short(r)} does not match its body {short(URIRef(b))} and role concept")
    guid = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
    site_owner: dict[str, str] = {}
    for b in sorted(set(registered) | set(minted)):
        code = str(b).rsplit("/", 1)[-1]
        for site in out.objects(b, URIRef("http://www.w3.org/ns/org#hasSite")):
            # oss/site/{OSS address id}, or the fallback oss/site/{code}[-n]; the address has the same key
            m = re.fullmatch(re.escape(f"{oss_org}site/") + rf"({guid}|{re.escape(code)}(?:-\d+)?)", str(site))
            addr = out.value(site, URIRef("http://www.w3.org/ns/org#siteAddress"))
            if not m or str(addr) != f"{oss_org}address/{m.group(1)}":
                bad.append(f"site {short(site)} or its address {short(addr) if addr else '-'} does not match {short(b)}")
            if site_owner.setdefault(str(site), str(b)) != str(b):
                bad.append(f"site {short(site)} belongs to two bodies")
    rep.check("organisations, roles, sites and addresses follow OCR-KG's IRI pattern", not bad and bool(registered or minted),
              "; ".join(bad) or f"{len(registered)} body(ies) in OCR-KG, {len(minted)} under oss/")

    # 6 ---------------------------------------------------------------------------------------------
    rep.section("6. Personal data")
    text = OUT.read_text(encoding="utf-8")
    leaked = sorted(v for v in removed_values() if v in text)
    rep.check("no value that occurs only in a removed field", not leaked, f"{len(leaked)} found" if leaked else "")
    rep.check("no e-mail address", not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text))
    rep.check("no phone number", not re.search(r"(?<![\w/.-])\+?\d{2,4}[ /-]?\(?\d{2,5}\)?[ /-]\d{3,}[ /-]?\d*(?![\w/-])", text))

    # 7 ---------------------------------------------------------------------------------------------
    eratv = graph(REF / "eratv-types.ttl")
    types = sorted(out.subjects(RDF.type, URIRef(ERA + "VehicleType")))
    if args.fictional:
        rep.section("7. The invented data against ERA's registers")
        for t in types:
            rep.check(f"{short(t)} is not a vehicle type in ERATV-KG (UAT)", not list(eratv.predicate_objects(t)))
        real = sorted({short(o) for o in out.objects(None, URIRef(ERA + "roleOf"))
                       if not str(o).startswith(ERA + "body/organisation/oss/") and not str(o).endswith("/EUAR")})
        rep.check("no invented body is an OCR-KG organisation (only ERA, the authorising entity, is)", not real, ", ".join(real))
    else:
        rep.section("7. The vehicle type against ERATV-KG")
        for t in types:
            mine = {(p, o) for p, o in out.predicate_objects(t)}
            theirs = {(p, o) for p, o in eratv.predicate_objects(t)}
            diff = sorted(f"{short(p)} {o}" for p, o in mine ^ theirs)
            rep.check(f"{short(t)} as ERATV-KG (UAT) has it", bool(theirs) and not diff, "; ".join(diff) or f"{len(mine)} statements")

    # 8 ---------------------------------------------------------------------------------------------
    if not args.skip_shacl:
        from pyshacl import validate
        from pyshacl.helper.sparql_query_helper import SPARQLQueryHelper
        SPARQLQueryHelper.check_invalid_sparql = lambda self, *a, **k: None
        rep.section("8. SHACL")
        rep.text("Data graph: output + vocabulary + the run's reference/*.ttl + ERA ontology + VPA (for rdfs:subClassOf in sh:class). "
                 "pySHACL ignores sh:severity on SHACL-SPARQL constraints, so ERA's SPARQL warnings report as violations.")
        data = graph(OUT, VOCAB, REF / "concepts.ttl", REF / "bodies.ttl", REF / "eratv-types.ttl",
                     CACHE / "era-ontology.ttl", CACHE / "vpa.ttl")
        nodes = set(out.subjects())
        for name, path in SHAPES:
            shapes = graph(path)
            notes = prepare_shapes(shapes)
            started = time.monotonic()
            conforms, results, _ = validate(data, shacl_graph=shapes, inference="none", advanced=True,
                                            allow_warnings=True, abort_on_first=False)
            agg, known = collections.Counter(), collections.Counter()
            expected = {k for c, k in KNOWN_CONSTRAINTS.items() if (None, SH.sparql, c) in shapes}
            for res in results.subjects(RDF.type, SH.ValidationResult):
                focus = results.value(res, SH.focusNode)
                if focus not in nodes:
                    continue
                if results.value(res, SH.sourceConstraint) in KNOWN_CONSTRAINTS:
                    known[KNOWN_CONSTRAINTS[results.value(res, SH.sourceConstraint)]] += 1
                    continue
                src = results.value(res, SH.sourceShape)
                sev = short(results.value(res, SH.resultSeverity))
                path_ = results.value(res, SH.resultPath)
                msg = str(results.value(res, SH.resultMessage) or "")[:160].replace("\n", " ").replace("|", "/")
                cls = next((short(c) for c in out.objects(focus, RDF.type)), "?")
                agg[(sev, cls, short(path_) if path_ else "", short(src) if not isinstance(src, rdflib.BNode) else "_", msg)] += 1
            rep.text("")
            rep.text(f"### {name}")
            rep.text("")
            rep.text(f"{len(shapes)} shape triples, {time.monotonic() - started:.0f} s." + (f" Workarounds: {len(notes)} ({'; '.join(notes[:3])}{'…' if len(notes) > 3 else ''})." if notes else ""))
            for key in sorted(expected):
                rep.known(key, bool(known[key]), f"{name}: {known[key]} result(s)")
            rep.check(f"no other violation on output nodes ({name})", not any(k[0] == "sh:Violation" for k in agg),
                      f"{sum(n for k, n in agg.items() if k[0] == 'sh:Violation')} violations, {sum(n for k, n in agg.items() if k[0] != 'sh:Violation')} other results" if agg else "")
            if agg:
                rep.text("")
                rep.text("| Severity | Focus class | Path | Shape | Message | Results |")
                rep.text("|---|---|---|---|---|---|")
                for (sev, cls, p, src, msg), n in sorted(agg.items()):
                    rep.text(f"| {sev} | `{cls}` | `{p}` | `{src}` | {msg} | {n} |")

    # 9 ---------------------------------------------------------------------------------------------
    if not args.skip_owl:
        rep.section("9. OWL")
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="oss-owl-"))
        base, full = tmp / "base.owl", tmp / "full.owl"
        # OWL API reads an IRI-valued locn:adminUnitL1 (a datatype property) as an annotation assertion: a punning
        # error for the profile and a cast error in HermiT. Leave those triples out, so the rest is still checked.
        owl_out = graph(OUT)
        dropped = list(owl_out.triples((None, LOCN_ADMIN, None)))
        for t in dropped:
            owl_out.remove(t)
        owl_out.serialize(tmp / "output-for-owl.ttl", format="turtle")
        rep.known("adminUnitL1", bool(dropped), f"OWL input: {len(dropped)} triples left out")
        for target, files in ((base, [CACHE / "era-ontology.ttl", CACHE / "vpa.ttl"]),
                              (full, [CACHE / "era-ontology.ttl", CACHE / "vpa.ttl", VOCAB, tmp / "output-for-owl.ttl"])):
            r = robot("merge", *[a for f in files for a in ("--input", str(f))], "--output", str(target))
            if r.returncode:
                rep.check(f"ROBOT merge {target.name}", False, r.stderr[-300:])
                break
        else:
            started = time.monotonic()
            r = robot("reason", "--input", str(full), "--reasoner", "hermit", "--output", str(tmp / "reasoned.owl"))
            rep.check("HermiT: ERA + VPA + vocabulary + output (without adminUnitL1) is consistent", r.returncode == 0,
                      f"{time.monotonic() - started:.0f} s" if r.returncode == 0 else (r.stdout + r.stderr)[-400:])
            profile = {}
            for name, f in (("base", base), ("full", full)):
                rp = robot("validate-profile", "--input", str(f), "--profile", "DL", "--output", str(tmp / f"{name}-profile.txt"))
                lines = (tmp / f"{name}-profile.txt").read_text(encoding="utf-8").splitlines() if (tmp / f"{name}-profile.txt").exists() else []
                # blank-node ids differ between the two merges: ERA's own header (foaf:name on _:genidN) must compare equal
                profile[name] = {re.sub(r"_:genid[\w-]+", "_:b", l).strip() for l in lines
                                 if l.strip() and not l.startswith("OWL 2 DL Profile Report")}
            added = sorted(profile["full"] - profile["base"])
            rep.check("OWL 2 DL: the output and vocabulary add no profile violation", not added,
                      f"ERA + VPA alone: {len(profile['base'])} violations; added: {len(added)}")
            for line in added[:20]:
                rep.text(f"  - {line[:300]}")

    rep.text("")
    rep.text(f"**{'All checks pass' if not rep.failed else f'{rep.failed} check(s) fail'}.**")
    (RUN / "results.md").write_text("\n".join(rep.lines) + "\n", encoding="utf-8")
    print(f"{rep.failed} failed -> {args.run}/results.md")
    return 1 if rep.failed else 0


if __name__ == "__main__":
    sys.exit(main())
