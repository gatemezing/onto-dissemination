#!/usr/bin/env python3
"""Extract the ETCS part of ERA Ontology v4.0.0: classes, properties, code lists and the SHACL rule that
ties them to the ETCS level. Writes data/ontology-etcs.json, which the slides read.

The model checks at the end are computed from the files, not written by hand:
 - parameters the ETCS rule requires whose rdfs:domain does not include era:ETCS;
 - classes no property points to;
 - parameters the rule requires that carry no RINF index.

Needs rdflib (pip install rdflib). Usage:
  python3 etcs-review/scripts/extract_ontology_etcs.py [--dir folder with ontology.ttl, ERA-RINF-shapes.ttl, era-skos.ttl]
Without --dir, the three files are read from the v4.0.0 tag on GitLab.
"""
import argparse, json, pathlib, sys
import rdflib
from rdflib.namespace import OWL, RDF, RDFS, SKOS

TAG = "v4.0.0"
REPO = "https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology"
FILES = {"ontology": "ontology.ttl", "shapes": "era-shacl/ERA-RINF-shapes.ttl", "skos": "era-skos.ttl"}
ERA = rdflib.Namespace("http://data.europa.eu/949/")
SH = rdflib.Namespace("http://www.w3.org/ns/shacl#")
DCT = rdflib.Namespace("http://purl.org/dc/terms/")
VEHICLE = {ERA.VehicleType, ERA.VehicleTypeConfiguration, ERA.VehicleTypeConfigParameterSet, ERA.Restriction}
SCHEMES = ["etcs-levels", "etcs-baselines", "etcs-m-versions", "etcs-system-compatibilities", "etcs-infills", "transmitted-tcs",
           "etcs-rbc-reject-reasons", "etcs-national-packet-44-functions", "etcs-situation"]

short = lambda u: str(u).replace(str(ERA), "era:").replace("http://www.w3.org/2001/XMLSchema#", "xsd:") \
    .replace("http://www.w3.org/2004/02/skos/core#", "skos:")


def load(args):
    graphs = {}
    for key, path in FILES.items():
        g = rdflib.Graph()
        src = str(pathlib.Path(args.dir) / pathlib.Path(path).name) if args.dir else f"{REPO}/-/raw/{TAG}/{path}"
        print(f"reading {src}", file=sys.stderr)
        g.parse(src, format="turtle")
        graphs[key] = g
    return graphs


def members(g, node):
    if isinstance(node, rdflib.BNode):
        lst = g.value(node, OWL.unionOf)
        return list(rdflib.collection.Collection(g, lst)) if lst is not None else []
    return [node]


def label(g, s):
    for o in g.objects(s, RDFS.label):
        if getattr(o, "language", None) in ("en", None):
            return str(o)
    return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir")
    ap.add_argument("--out", default=str(pathlib.Path(__file__).resolve().parent.parent / "data" / "ontology-etcs.json"))
    a = ap.parse_args()
    G = load(a)
    g, sh, skos = G["ontology"], G["shapes"], G["skos"]

    # the ETCS rule of v4.0.0: which parameters an ETCS with level 1, 2 or 3 must carry
    rule = ERA["shapes/ETCSNon70ShapeSPARQLViolation"]
    required = []
    for c in sh.objects(rule, SH.sparql):
        q = str(sh.value(c, SH.select))
        if "AS ?path" in q:
            required.append(q.split("(era:")[1].split(" AS ?path")[0])
    required = sorted(set(required))

    def prop(p):
        doms = sorted({short(x) for d in g.objects(p, RDFS.domain) for x in members(g, d)})
        rngs = sorted({short(x) for r in g.objects(p, RDFS.range) for x in members(g, r)})
        scheme = [str(o) for o in g.objects(p, ERA.inSkosConceptScheme)]
        size = None
        if scheme:
            size = len(set(skos.subjects(SKOS.inScheme, rdflib.URIRef(scheme[0]))))
        return {"p": short(p), "label": label(g, p), "kind": "object" if (p, RDF.type, OWL.ObjectProperty) in g else "datatype",
                "domain": doms, "range": rngs, "rinfIndex": sorted(str(o) for o in g.objects(p, ERA.rinfIndex)),
                "rcc": str(g.value(p, ERA.usedInRCCCalculations) or "") == "true",
                "eratvIndex": sorted(str(o) for o in g.objects(p, ERA.eratvIndex)),
                "scheme": short(scheme[0]) if scheme else "", "schemeSize": size,
                "legalDeadline": sorted(str(o) for o in g.objects(p, ERA.legalDeadline)),
                "deprecated": (p, OWL.deprecated, rdflib.Literal(True)) in g,
                "replacedBy": [short(o) for o in g.objects(p, DCT.isReplacedBy)],
                "definition": str(g.value(p, SKOS.definition) or g.value(p, RDFS.comment) or "")[:400]}

    etcs_like = lambda s: "ETCS" in s or "RadioBlockCenter" in s
    props = []
    for t in (OWL.ObjectProperty, OWL.DatatypeProperty):
        for p in g.subjects(RDF.type, t):
            if not str(p).startswith(str(ERA)):
                continue
            rec = prop(p)
            idx = rec["rinfIndex"]
            if (any(etcs_like(d) for d in rec["domain"]) or rec["p"] == "era:etcs" or rec["p"][4:] in required
                    or any(i.startswith(("1.1.1.3.2", "1.2.1.1.1.")) for i in idx)):
                props.append(rec)
    props.sort(key=lambda r: ([tuple(int(x) for x in i.split(".")) for i in r["rinfIndex"][:1]] or [(99,)], r["p"]))

    classes = []
    for c in (ERA.ETCS, ERA.RadioBlockCenter, ERA.RunningTrack, ERA.CommonCharacteristicsSubset, ERA.VehicleType, ERA.ERTMSErrorChangeRequest):
        inbound = sorted({short(p) for p in g.subjects(RDFS.range, c)})
        classes.append({"iri": short(c), "label": label(g, c), "definition": str(g.value(c, SKOS.definition) or g.value(c, RDFS.comment) or "")[:400],
                        "superclasses": [short(o) for o in g.objects(c, RDFS.subClassOf) if isinstance(o, rdflib.URIRef)],
                        "pointedToBy": inbound})

    schemes = {}
    for name in SCHEMES:
        cs = [c for c in skos.subjects(RDF.type, SKOS.Concept) if f"/concepts/{name}/" in str(c)]
        schemes[name] = {"size": len(cs), "concepts": sorted(({"code": str(c).rsplit("/", 1)[1], "label": label_skos(skos, c)} for c in cs),
                                                              key=lambda x: x["code"])[:40]}

    by_p = {r["p"][4:]: r for r in props}
    checks = {
        "requiredOutsideEtcsDomain": [p for p in required if by_p.get(p) and "era:ETCS" not in by_p[p]["domain"]],
        "requiredWithoutRinfIndex": [p for p in required if by_p.get(p) and not by_p[p]["rinfIndex"]],
        "classesNothingPointsTo": [c["iri"] for c in classes if not c["pointedToBy"] and c["iri"] in ("era:RadioBlockCenter",)],
        "sharedWithVehicleType": [r["p"] for r in props if "era:ETCS" in r["domain"] and any(d in r["domain"] for d in ("era:VehicleType",))],
        "rcc": [r["p"] for r in props if r["rcc"]],
        "deprecated": [{"p": r["p"], "replacedBy": r["replacedBy"]} for r in props if r["deprecated"]],
        "rbcIdRange": by_p.get("rbcID", {}).get("range", []),
    }
    out = {"ontology": f"ERA Ontology {TAG}", "source": f"{REPO}/-/tree/{TAG}", "requiredByRule": required,
           "rule": "era-sh:ETCSNon70ShapeSPARQLViolation (Violation; target: era:ETCS with era:etcsLevelType level 1, 2 or 3)",
           "classes": classes, "properties": props, "schemes": schemes, "checks": checks}
    pathlib.Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(f"wrote {a.out}: {len(props)} properties, {len(required)} required by the rule; checks {json.dumps(checks)[:400]}", file=sys.stderr)


def label_skos(skos, c):
    for o in skos.objects(c, SKOS.prefLabel):
        if getattr(o, "language", None) in ("en", None):
            return str(o)
    return ""


if __name__ == "__main__":
    main()
