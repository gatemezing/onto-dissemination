"""The query rules as checks (design rule 1). Each finds a pattern that silently gives a wrong answer.

The rules come from the repository's era-graph skill, where each was measured on the live data.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from era_mcp.readonly import _strip


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    why: str
    verified: str  # when the behaviour was last measured


RULES = [
    Rule("R1", "Exclude deprecated properties",
         "37 of 331 RINF-indexed properties are retired and 9 countries still publish 17 of them: a query over "
         "?p era:rinfIndex counts them twice unless it filters FILTER NOT EXISTS { ?p owl:deprecated true }.",
         "2026-09-28"),
    Rule("R2c", "Make code labels optional",
         "Codes retired from their scheme have no skos:prefLabel: a required …/skos:prefLabel path drops "
         "~54,600 statements without an error. OPTIONAL the label and fall back to the code.",
         "2026-09-28"),
    Rule("R3", "Validity is per place, never per line",
         "A line-wide MAX over validity beginnings keeps 2 of 702 French sections. Key the newest window on "
         "the place (stretch, uopid, track), or filter on a date.",
         "2026-10-20"),
    Rule("GEO", "Positions are in WKT, not geo:lat/geo:long",
         "geo:lat/geo:long reach 187 Lithuanian points only; positions are era:netReference/geo:hasGeometry/"
         "geo:asWKT.", "2026-10-01"),
    Rule("VPA", "ERATV-KG's VPA namespace",
         "Since the December 2026 reload, ERATV-KG uses https://w3id.org/vpa# for properties and classes; "
         "a query in http://w3id.org/vpa# returns nothing there.", "2026-12-22"),
    Rule("LOCN", "The LOCN namespace differs per register",
         "ERATV-KG writes addresses in http://w3.org/ns/locn# (no www), as the ERA ontology mints them; "
         "OCR-KG uses the standard http://www.w3.org/ns/locn#. A query in the other one returns no address.",
         "2026-12-22"),
    Rule("R5", "Bind the predicate",
         "A triple pattern with a variable subject, predicate and object, with no VALUES on the predicate, "
         "scans the whole repository and usually times out (120 s).", "2026-09-28"),
    Rule("ERADIS", "Pin only the declaration to graph/eradis",
         "Organisation names live in eradis/organisation/graph: wrapping the whole query in "
         "GRAPH <…/graph/eradis> returns blank applicants.", "2026-10-01"),
]
BY_ID = {r.id: r for r in RULES}


def lint(query: str, repository: str | None = None) -> list[dict]:
    """Warnings for one query. An empty list means no known trap was found, not that the query is right."""
    q = _strip(query)
    found: list[tuple[str, str]] = []
    if re.search(r"era:rinfIndex|era:usedInRCCCalculations|949/rinfIndex>", q) and "deprecated" not in q:
        found.append(("R1", "the query selects properties by RINF index or RCC flag without excluding owl:deprecated ones"))
    if re.search(r"/\s*skos:prefLabel|/\s*<http://www\.w3\.org/2004/02/skos/core#prefLabel>", q):
        found.append(("R2c", "a property path ends in skos:prefLabel: retired codes will drop out"))
    if re.search(r"MAX\s*\(\s*\?\w+\s*\)", q, re.I) and re.search(r"hasBeginning", q) and re.search(r"lineNationalId|lineId|\?line\b", q):
        found.append(("R3", "a MAX over validity beginnings next to a line: check that the key is the place, not the line"))
    if re.search(r"\bgeo:(lat|long)\b|wgs84_pos#(lat|long)", q):
        found.append(("GEO", "geo:lat/geo:long: use era:netReference/geo:hasGeometry/geo:asWKT"))
    if "http://w3id.org/vpa#" in query and (repository or "").upper() == "ERATV-KG":
        found.append(("VPA", "http://w3id.org/vpa# on ERATV-KG: use https://w3id.org/vpa#"))
    repo = (repository or "").upper()
    if repo == "ERATV-KG" and "http://www.w3.org/ns/locn#" in query:
        found.append(("LOCN", "http://www.w3.org/ns/locn# on ERATV-KG: its addresses use http://w3.org/ns/locn#"))
    if repo == "OCR-KG" and "http://w3.org/ns/locn#" in query:
        found.append(("LOCN", "http://w3.org/ns/locn# on OCR-KG: its addresses use http://www.w3.org/ns/locn#"))
    for m in re.finditer(r"(\?\w+)\s+(\?\w+)\s+(\?\w+)\s*[.}]", q):
        p = m.group(2)
        if not re.search(r"VALUES\s+" + re.escape(p) + r"\b", q) and not re.search(r"VALUES\s*\([^)]*" + re.escape(p), q):
            found.append(("R5", f"the pattern {m.group(0).rstrip('.} ')} has an unbound predicate {p}"))
            break
    if re.search(r"GRAPH\s*<[^>]*graph/eradis>\s*\{", q) and re.search(r"foaf:name|org:hasSite|locn:", q):
        found.append(("ERADIS", "organisation names are not in graph/eradis: pin only the declaration"))
    return [{"rule": rid, "title": BY_ID[rid].title, "finding": text, "why": BY_ID[rid].why} for rid, text in found]
