#!/usr/bin/env python3
"""Apply the proposed TSI OPE Appendix D1 comparisons to one vehicle and one track.

The comparisons are data, in proposals/d1-comparisons/: this script holds no list of
parameters, only the operators. Each comparison names a route property, a vehicle
property and an operator; the script reads the values and gives one result per
comparison, with the values it compared.

Usage:
  d1_compare.py example                      # the worked example measured on 2026-12-22
  d1_compare.py live <vehicle type IRI> <track IRI> [--set N] [--save FILE]

`live` reads the vehicle from UAT ERATV-KG and the track from PROD rinf-plus.
Needs rdflib (the comparisons are Turtle).
"""
import argparse
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import rdflib
from rdflib.collection import Collection
from rdflib.namespace import RDF, RDFS, SKOS

HERE = Path(__file__).resolve().parent
PROPOSAL = HERE.parent / "proposals" / "d1-comparisons"
EXAMPLE = PROPOSAL / "worked-example.json"

RCC = rdflib.Namespace("http://data.europa.eu/dy6/def/rcc/")
OP = "http://data.europa.eu/dy6/id/concepts/rcc-comparison-operators/"
RES = "http://data.europa.eu/dy6/id/concepts/rcc-results/"
ERA = "http://data.europa.eu/949/"

RINF = "https://graph.data.era.europa.eu/repositories/rinf-plus"
ERATV = "https://graph.uat.data.test-era.europa.eu/repositories/ERATV-KG"

# Worst last: the overall verdict is the worst result of any comparison.
ORDER = ["compatible", "not_applicable", "limit", "compatible_with_conditions", "manual", "not_compatible"]


def short(iri):
    return iri.replace(ERA + "concepts/", "").replace(ERA, "era:") if isinstance(iri, str) else iri


class Rules:
    """The comparisons, the acceptance order and the code mappings."""

    def __init__(self, folder=PROPOSAL):
        self.g = rdflib.Graph()
        for name in ("vocabulary.ttl", "comparisons.ttl", "acceptance.ttl"):
            self.g.parse(folder / name, format="turtle")
        g = self.g
        self.accepts = {(str(a), str(b)) for a, b in g.subject_objects(RCC.accepts)}
        self.ordered = {x for pair in self.accepts for x in pair}
        self.same = {}
        for a, b in g.subject_objects(SKOS.exactMatch):
            self.same[str(a)] = str(b)
        self.comparisons = [self._load(c) for c in sorted(g.subjects(RDF.type, RCC.Comparison))]

    def _load(self, c):
        g = self.g
        one = lambda p: next((str(o) for o in g.objects(c, p)), None)
        path = next(g.objects(c, RCC.routePath), None)
        route_path = [str(p) for p in Collection(g, path)] if path is not None else [one(RCC.routeParameter)]
        notation = lambda iri: str(g.value(rdflib.URIRef(iri), SKOS.notation)) if iri else None
        return {
            "id": str(c).rsplit("/", 1)[-1],
            "label": str(g.value(c, RDFS.label)),
            "route": one(RCC.routeParameter),
            "route_path": route_path,
            "vehicle": one(RCC.vehicleParameter),
            "operator": one(RCC.operator).replace(OP, ""),
            "dimensions": [{str(m) for m in g.objects(d, SKOS.member)} for d in g.objects(c, RCC.dimension)],
            "no_requirement": {str(o) for o in g.objects(c, RCC.noRequirement)},
            "satisfied_by": {str(o) for o in g.objects(c, RCC.satisfiedByVehicleValue)},
            "outcomes": {str(g.value(o, RCC.routeValue)): notation(str(g.value(o, RCC.result)))
                         for o in g.objects(c, RCC.outcome)},
            "when_route_missing": notation(one(RCC.whenRouteMissing)) or "manual",
            "when_vehicle_missing": notation(one(RCC.whenVehicleMissing)) or "manual",
        }

    def canon(self, v):
        return self.same.get(v, v) if isinstance(v, str) else v

    def accepts_value(self, a, b):
        a, b = self.canon(a), self.canon(b)
        return a == b or (a, b) in self.accepts or (a, b) in {(self.canon(x), self.canon(y)) for x, y in self.accepts}


def evaluate_one(rules, c, route, vehicle):
    """One comparison. route and vehicle map property IRIs to lists of values."""
    R = route.get(c["route"], [])
    V = vehicle.get(c["vehicle"], [])
    out = {"comparison": c["id"], "label": c["label"], "operator": c["operator"],
           "route": [short(x) for x in R], "vehicle": [short(x) for x in V]}

    def done(result, why):
        out.update(result=result, why=why)
        return out

    op = c["operator"]
    if op in ("document", "lookup"):
        return done("manual", "no rule reads this value yet")
    if R and all(r in c["no_requirement"] for r in R):
        return done("not_applicable", "the route states no requirement")
    if op == "route-true-requires-vehicle-true":
        if not R:
            return done(c["when_route_missing"], "the route does not publish it")
        if not any(r is True for r in R):
            return done("not_applicable", "the route does not require it")
        if not V:
            return done(c["when_vehicle_missing"], "the vehicle does not publish it")
        return done("compatible" if any(v is True for v in V) else "not_compatible", "route requires it")
    if op == "outcome-table":
        if not V:
            return done(c["when_vehicle_missing"], "the vehicle does not publish it")
        if not any(v is True for v in V):
            return done("not_applicable", "the vehicle is not fitted with it")
        if not R:
            return done(c["when_route_missing"], "the route does not publish it")
        results = [c["outcomes"].get(r, "manual") for r in R]
        return done(max(results, key=ORDER.index), "read from the outcome table")
    if not R:
        return done(c["when_route_missing"], "the route does not publish it")
    if not V:
        return done(c["when_vehicle_missing"], "the vehicle does not publish it")
    if op == "limits-operation":
        nums = [x for x in R + V if isinstance(x, (int, float))]
        return done("limit", f"lower of the two: {min(nums):g}" if nums else "operating limit")
    if op in ("vehicle-le-route", "vehicle-ge-route"):
        bad = [(v, r) for v in V for r in R
               if not (v <= r if op == "vehicle-le-route" else v >= r)]
        sign = "≤" if op == "vehicle-le-route" else "≥"
        return done("not_compatible" if bad else "compatible",
                    f"not {bad[0][0]:g} {sign} {bad[0][1]:g}" if bad else f"vehicle {sign} route")
    canon_v = {rules.canon(v) for v in V}
    canon_r = {rules.canon(r) for r in R}
    out = done(*coded(rules, c, op, R, V, canon_r, canon_v))
    if out["result"] != "compatible" and c["satisfied_by"] & set(V):
        return done("compatible", "the vehicle's " + ", ".join(short(x) for x in c["satisfied_by"] & set(V))
                    + " meets any route value")
    return out


def coded(rules, c, op, R, V, canon_r, canon_v):
    """The operators on codes: (result, why)."""
    done = lambda result, why: (result, why)
    if op == "route-subset-of-vehicle":
        missing = [r for r in R if rules.canon(r) not in canon_v]
        return done("not_compatible" if missing else "compatible",
                    "the vehicle lacks " + ", ".join(short(m) for m in missing) if missing
                    else "every route value is among the vehicle's")
    if op == "vehicle-subset-of-route":
        missing = [v for v in V if rules.canon(v) not in canon_r]
        return done("not_compatible" if missing else "compatible",
                    "the route does not permit " + ", ".join(short(m) for m in missing) if missing
                    else "every vehicle value is permitted")
    if op == "intersects":
        return done("compatible" if canon_r & canon_v else "not_compatible",
                    "a value in common" if canon_r & canon_v else "no value in common")
    if op == "route-accepts-vehicle":
        dims = c["dimensions"] or [set(R) | set(V)]
        checked = 0
        for d in dims:
            Vd, Rd = [v for v in V if v in d], [r for r in R if r in d]
            if not Vd:
                continue
            checked += 1
            if not Rd:
                return done("manual", "the route gives no value to compare with " + ", ".join(map(short, Vd)))
            if not any(rules.accepts_value(r, v) for r in Rd for v in Vd):
                known = all(rules.canon(x) in {rules.canon(o) for o in rules.ordered} for x in Rd + Vd)
                return done("not_compatible" if known else "manual",
                            "no route value accepts " + ", ".join(map(short, Vd)) if known
                            else "the order of these codes is not known")
        if not checked:
            return done("manual", "the vehicle's codes are in no ordered dimension")
        return done("compatible", "a route value accepts the vehicle's")
    if op == "vehicle-accepts-route":
        for r in R:
            if not any(rules.accepts_value(v, r) for v in V):
                known = all(rules.canon(x) in {rules.canon(o) for o in rules.ordered} or x == r for x in V + [r])
                return done("not_compatible" if known else "manual",
                            f"no vehicle value covers {short(r)}")
        return done("compatible", "the vehicle's value covers the route's")
    return done("manual", f"operator {op} not implemented")


def evaluate(rules, route, vehicle):
    checks = [evaluate_one(rules, c, route, vehicle) for c in rules.comparisons]
    return {"verdict": max((c["result"] for c in checks), key=ORDER.index), "checks": checks}


def configuration(vehicle_doc, set_name=None):
    """Type values plus one parameter set's values (the first set if none named)."""
    sets = vehicle_doc.get("sets", {})
    name = set_name or (sorted(sets, key=lambda s: int(s.rsplit("-", 1)[-1]))[0] if sets else None)
    values = {k: list(v) for k, v in vehicle_doc.get("type", {}).items()}
    for k, v in sets.get(name, {}).items():
        values.setdefault(k, [])
        values[k] += [x for x in v if x not in values[k]]
    return name, values


# ---------------------------------------------------------------- live reading

def sparql(endpoint, query):
    data = urllib.parse.urlencode({"query": query, "infer": "false"}).encode()
    req = urllib.request.Request(endpoint, data=data, headers={
        "Accept": "application/sparql-results+json", "User-Agent": "rcc-d1-compare/0.1"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)["results"]["bindings"]


def value(b):
    if b["type"] == "uri":
        return b["value"]
    dt = b.get("datatype", "")
    if dt.endswith("#boolean"):
        return b["value"] == "true"
    if any(dt.endswith(x) for x in ("#integer", "#int", "#decimal", "#double", "#float")):
        return float(b["value"])
    return b["value"]


def read_track(rules, track):
    branches = []
    for c in rules.comparisons:
        path = "/".join(f"<{p}>" for p in c["route_path"])
        branches.append(f'{{ <{track}> {path} ?o BIND(<{c["route"]}> AS ?p) }}')
    q = "SELECT DISTINCT ?p ?o WHERE { GRAPH ?g { " + " UNION ".join(branches) + " } }"
    out = {}
    for b in sparql(RINF, q):
        out.setdefault(b["p"]["value"], [])
        v = value(b["o"])
        if v not in out[b["p"]["value"]]:
            out[b["p"]["value"]].append(v)
    return out


def read_vehicle(rules, vt):
    props = " ".join(f"<{p}>" for p in sorted({c["vehicle"] for c in rules.comparisons}))
    q = f"""SELECT DISTINCT ?set ?p ?o WHERE {{ VALUES ?p {{ {props} }} GRAPH ?g {{
      {{ <{vt}> ?p ?o }} UNION {{ <{vt}> <{ERA}configDependentParameter> ?set . ?set ?p ?o }} }} }}"""
    doc = {"type": {}, "sets": {}}
    for b in sparql(ERATV, q):
        where = doc["sets"].setdefault(b["set"]["value"], {}) if "set" in b else doc["type"]
        where.setdefault(b["p"]["value"], [])
        v = value(b["o"])
        if v not in where[b["p"]["value"]]:
            where[b["p"]["value"]].append(v)
    return doc


def report(result, title):
    print(title)
    print(f"verdict: {result['verdict']}")
    for c in result["checks"]:
        print(f"  {c['result']:27} {c['label']:45} {c['why']}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("example")
    live = sub.add_parser("live")
    live.add_argument("vehicle")
    live.add_argument("track")
    live.add_argument("--set", help="parameter set IRI (default: the first)")
    live.add_argument("--save", help="write the values read to this JSON file")
    args = ap.parse_args(argv)
    rules = Rules()
    if args.cmd == "example":
        doc = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    else:
        doc = {"vehicle": {"iri": args.vehicle, **read_vehicle(rules, args.vehicle)},
               "track": {"iri": args.track, "values": read_track(rules, args.track)}}
        if args.save:
            Path(args.save).write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    name, values = configuration(doc["vehicle"], getattr(args, "set", None) or doc.get("set"))
    result = evaluate(rules, doc["track"]["values"], values)
    report(result, f"vehicle {short(doc['vehicle']['iri'])} (set {short(name)}) on track {short(doc['track']['iri'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
