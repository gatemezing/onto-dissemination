#!/usr/bin/env python3
"""Fetch what the output refers to but does not describe, for validation (RUN/reference/), and the ontologies (.cache/).

RUN is the run folder (--run, default output; the fictional example: examples/fictional).

  reference/concepts.ttl   every concept and concept scheme the output or the vocabulary cites, from ERA-Onto
                           graph/skos (production): ERA's concepts, and the EU country and language tables
  reference/bodies.ttl     the OCR-KG records of the organisations the output cites by their register IRI (ERA)
  reference/eratv-types.ttl the ERATV-KG (UAT) record of each vehicle type the output cites: type, identifier,
                           name, alternative name, category, subcategory (to compare with the application's copy)
  .cache/era-ontology.ttl  ERA ontology as loaded in ERA-Onto graph/ontology (v4.0.2 on 2026-12-28)
  .cache/vpa.ttl           the VPA ontology
  .cache/prod-shacl.ttl    ERA's production shapes (ERA-Onto graph/shacl)
  .cache/evr-appGuide-shapes.ttl, .cache/eratv-appGuide-shapes.ttl
                           the EVR and ERATV application-guide shapes (UAT era-vocabulary files)

Without these, ERA's shapes report false violations: sh:class skos:Concept on concepts the data graph does not
type, sh:class era:Body on ERA's register record. Rerun after changing the mapping.

Usage: fetch_reference.py [--run DIR] [--refresh-ontologies]   (refreshes the ontologies and the shapes too)
"""
from __future__ import annotations

import argparse
import pathlib
import re
import urllib.parse
import urllib.request

import rdflib

HERE = pathlib.Path(__file__).resolve().parent.parent
CACHE = HERE / ".cache"
UA = "json-oss-mapping/0.1"
PROD = "https://graph.data.era.europa.eu/repositories/"
UAT = "https://graph.uat.data.test-era.europa.eu/repositories/"
VPA_URL = "https://linkedvocabs.org/onto/vpa/ontology.ttl"
GUIDE_SHAPES = {"evr-appGuide-shapes.ttl": "https://rinf.uat.data.test-era.europa.eu/era-vocabulary/evr-appGuide/shapes.ttl",
                "eratv-appGuide-shapes.ttl": "https://rinf.uat.data.test-era.europa.eu/era-vocabulary/eratv-appGuide/shapes.ttl"}
SKOS = rdflib.Namespace("http://www.w3.org/2004/02/skos/core#")
CONCEPT_ROOTS = ("http://data.europa.eu/949/concepts/", "http://publications.europa.eu/resource/authority/")


def construct(endpoint: str, query: str) -> rdflib.Graph:
    data = urllib.parse.urlencode({"query": query, "infer": "false"}).encode()
    req = urllib.request.Request(endpoint, data=data, headers={"Accept": "text/turtle", "User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        g = rdflib.Graph()
        g.parse(data=r.read(), format="turtle")
        return g


def values(iris) -> str:
    return " ".join(f"<{i}>" for i in sorted(iris))


def save(g: rdflib.Graph, path: pathlib.Path, note: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"# {note}\n# Fetched by scripts/fetch_reference.py; do not edit.\n" + g.serialize(format="turtle"), encoding="utf-8")
    print(f"{path.relative_to(HERE)}: {len(g)} triples")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--refresh-ontologies", action="store_true")
    ap.add_argument("--run", default="output", help="run folder, relative to json-oss-mapping/")
    args = ap.parse_args()
    run = HERE / args.run
    ref = run / "reference"

    CACHE.mkdir(exist_ok=True)
    onto = CACHE / "era-ontology.ttl"
    if args.refresh_ontologies or not onto.exists():
        g = construct(PROD + "ERA-Onto", "CONSTRUCT { ?s ?p ?o } WHERE { GRAPH <http://data.europa.eu/949/graph/ontology> { ?s ?p ?o } }")
        onto.write_text(g.serialize(format="turtle"), encoding="utf-8")
        print(f"{onto.relative_to(HERE)}: {len(g)} triples")
    vpa = CACHE / "vpa.ttl"
    if args.refresh_ontologies or not vpa.exists():
        with urllib.request.urlopen(urllib.request.Request(VPA_URL, headers={"User-Agent": UA}), timeout=60) as r:
            vpa.write_bytes(r.read())
        print(f"{vpa.relative_to(HERE)} fetched")
    shacl = CACHE / "prod-shacl.ttl"
    if args.refresh_ontologies or not shacl.exists():
        g = construct(PROD + "ERA-Onto", "CONSTRUCT { ?s ?p ?o } WHERE { GRAPH <http://data.europa.eu/949/graph/shacl> { ?s ?p ?o } }")
        shacl.write_text(g.serialize(format="turtle"), encoding="utf-8")
        print(f"{shacl.relative_to(HERE)}: {len(g)} triples")
    for name, url in GUIDE_SHAPES.items():
        if args.refresh_ontologies or not (CACHE / name).exists():
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
                body = r.read()
            rdflib.Graph().parse(data=body, format="turtle")   # refuse to cache a file that is not Turtle
            (CACHE / name).write_bytes(body)
            print(f"{(CACHE / name).relative_to(HERE)} fetched")

    data = rdflib.Graph()
    data.parse(run / "oss-va.ttl")
    data.parse(HERE / "vocabulary" / "oss.ttl")
    cited = {o for o in data.objects() if isinstance(o, rdflib.URIRef) and str(o).startswith(CONCEPT_ROOTS)}
    q = f"""PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
CONSTRUCT {{ ?c a ?t ; skos:inScheme ?s ; skos:prefLabel ?l ; skos:notation ?n . ?s a skos:ConceptScheme ; skos:prefLabel ?sl }}
WHERE {{ GRAPH <http://data.europa.eu/949/graph/skos> {{ VALUES ?c {{ {values(cited)} }}
  ?c a ?t . OPTIONAL {{ ?c skos:inScheme ?s OPTIONAL {{ ?s skos:prefLabel ?sl FILTER(lang(?sl) = "en") }} }}
  OPTIONAL {{ ?c skos:prefLabel ?l FILTER(lang(?l) = "en" || lang(?l) = "") }} OPTIONAL {{ ?c skos:notation ?n }} }} }}"""
    concepts = construct(PROD + "ERA-Onto", q)
    missing = sorted(str(c) for c in cited if (c, None, None) not in concepts)
    save(concepts, ref / "concepts.ttl", f"{len(cited)} concepts cited by {args.run}/oss-va.ttl or vocabulary/oss.ttl, from ERA-Onto graph/skos (production)."
         + (f" Not found there: {', '.join(missing)}" if missing else ""))

    # OCR-KG's bodies, in its own IRI form (body/organisation/{4-character code}); not the body/organisation/oss/ ones
    org = re.compile(r"http://data\.europa\.eu/949/body/organisation/[A-Za-z0-9]{4}")
    bodies = {t for t in set(data.subjects()) | set(data.objects()) if isinstance(t, rdflib.URIRef) and org.fullmatch(str(t))}
    q = f"""PREFIX era: <http://data.europa.eu/949/> PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
CONSTRUCT {{ ?b a era:Body ; rdfs:label ?l ; era:organisationCode ?c }}
WHERE {{ VALUES ?b {{ {values(bodies)} }} ?b a era:Body ; era:organisationCode ?c . OPTIONAL {{ ?b rdfs:label ?l }} }}"""
    save(construct(PROD + "OCR-KG", q), ref / "bodies.ttl", "OCR-KG (production) records of the organisations the output cites by register IRI.")

    types = set(data.subjects(rdflib.RDF.type, rdflib.URIRef("http://data.europa.eu/949/VehicleType")))
    q = f"""PREFIX era: <http://data.europa.eu/949/> PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#> PREFIX dct: <http://purl.org/dc/terms/>
CONSTRUCT {{ ?t a era:VehicleType ; dct:identifier ?id ; rdfs:label ?l ; era:alternativeTypeName ?a ; era:vehicleCategory ?c ; era:vehicleSubCategory ?s }}
WHERE {{ VALUES ?t {{ {values(types)} }} ?t a era:VehicleType .
  OPTIONAL {{ ?t dct:identifier ?id }} OPTIONAL {{ ?t rdfs:label ?l }} OPTIONAL {{ ?t era:alternativeTypeName ?a }}
  OPTIONAL {{ ?t era:vehicleCategory ?c }} OPTIONAL {{ ?t era:vehicleSubCategory ?s }} }}"""
    save(construct(UAT + "ERATV-KG", q), ref / "eratv-types.ttl", "ERATV-KG (UAT) records of the vehicle types the output cites.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
