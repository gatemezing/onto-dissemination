#!/usr/bin/env python3
"""Check the proposed D1 comparisons against ERA's published ontology and code lists.

Reads PROD rinf-plus (graph/rinf/ontology and graph/rinf/skos). Checks that:
- every route and vehicle property exists and is not deprecated;
- every route property has a RINF index, and every vehicle property an ERATV index;
- the route properties are flagged era:usedInRCCCalculations;
- every code in acceptance.ttl and comparisons.ttl is in ERA's SKOS, apart from the
  vehicle codes ERATV-KG mints itself (listed below).

Run: python3 rcc-sncf-reseau/tests/d1_live_check.py
"""
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import rdflib

FOLDER = Path(__file__).resolve().parent.parent / "proposals" / "d1-comparisons"
RCC = rdflib.Namespace("http://data.europa.eu/dy6/def/rcc/")
ENDPOINT = "https://graph.data.era.europa.eu/repositories/rinf-plus"
ERA = "http://data.europa.eu/949/"
# Codes ERATV-KG uses that ERA's SKOS does not define (measured 2026-12-22).
ERATV_ONLY = {ERA + "concepts/rolling-stock-fire/eratv/A", ERA + "concepts/rolling-stock-fire/eratv/B"}


def sparql(query):
    data = urllib.parse.urlencode({"query": query, "infer": "false"}).encode()
    req = urllib.request.Request(ENDPOINT, data=data, headers={
        "Accept": "application/sparql-results+json", "User-Agent": "rcc-d1-check/0.1"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)["results"]["bindings"]


def main():
    g = rdflib.Graph()
    for f in ("comparisons.ttl", "acceptance.ttl"):
        g.parse(FOLDER / f)
    route = {str(o) for o in g.objects(None, RCC.routeParameter)}
    vehicle = {str(o) for o in g.objects(None, RCC.vehicleParameter)}
    codes = {str(x) for t in g for x in (t[0], t[2])
             if isinstance(x, rdflib.URIRef) and str(x).startswith(ERA + "concepts/")}

    props = " ".join(f"<{p}>" for p in route | vehicle)
    rows = sparql(f"""PREFIX era: <{ERA}> PREFIX owl: <http://www.w3.org/2002/07/owl#>
      SELECT ?p (SAMPLE(?ri) AS ?rinf) (SAMPLE(?ei) AS ?eratv) (SAMPLE(?rcc) AS ?flag) (SAMPLE(?dep) AS ?deprecated)
      WHERE {{ VALUES ?p {{ {props} }} GRAPH <{ERA}graph/rinf/ontology> {{ ?p a ?t
        OPTIONAL {{ ?p era:rinfIndex ?ri }} OPTIONAL {{ ?p era:eratvIndex ?ei }}
        OPTIONAL {{ ?p era:usedInRCCCalculations ?rcc }} OPTIONAL {{ ?p owl:deprecated ?dep }} }} }} GROUP BY ?p""")
    found = {r["p"]["value"]: r for r in rows}
    failures = []
    for p in sorted(route | vehicle):
        r = found.get(p)
        if not r:
            failures.append(f"{p}: not in the ontology")
            continue
        if r.get("deprecated", {}).get("value") == "true":
            failures.append(f"{p}: deprecated")
        if p in route and "rinf" not in r:
            failures.append(f"{p}: route property without a RINF index")
        if p in route and r.get("flag", {}).get("value") != "true":
            failures.append(f"{p}: route property not flagged usedInRCCCalculations")
        if p in vehicle and "eratv" not in r:
            failures.append(f"{p}: vehicle property without an ERATV index")

    values = " ".join(f"<{c}>" for c in sorted(codes))
    known = {r["c"]["value"] for r in sparql(
        f"SELECT ?c WHERE {{ VALUES ?c {{ {values} }} GRAPH <{ERA}graph/rinf/skos> {{ ?c ?p ?o }} }} GROUP BY ?c")}
    for c in sorted(codes - known - ERATV_ONLY):
        failures.append(f"{c}: not in ERA's SKOS")

    print(f"{len(route | vehicle)} properties, {len(codes)} codes checked")
    for f in failures:
        print("FAIL", f)
    print("all checks pass" if not failures else f"{len(failures)} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
