#!/usr/bin/env python3
"""Build the lookup files the RML mapping reads, in mapping/lookups/.

The mapping reads each file as a CSV logical source and joins on its first column (key) to get the second
(value). It does not use idlab-fn:lookup for these: RMLMapper 8.1 caches that function's results by search
string alone, whatever the file and column, so one key looked up in two tables gets the first answer twice.

From ERA's knowledge graph (production; skipped with --offline):
  organisations.csv          VAT number -> organisation code, OCR-KG
  vehicle-categories.csv     ERATV category label -> concept, ERA-Onto graph/skos
  vehicle-subcategories.csv  ERATV subcategory label -> concept, ERA-Onto graph/skos
  class B rows of the restriction lookups: code 2.5.1NN -> train-protection-legacy-systems concept
                             with notation NN (the scheme era:protectionLegacySystem names)

Split from the hand-written tables in mapping/tables/ (see the README, sections 4.2 to 4.4):
  application-types.csv  -> case-types.csv, permission-classes.csv, permission-types.csv
  restriction-codes.csv  -> restriction-values.csv (code -> concept; the property is chosen per code group in
                            the mapping, and tests/validate.py checks it against the table's property column)

countries.csv, languages.csv and authorities.csv are written by hand in mapping/lookups/.

A VAT number held by more than one organisation code in OCR-KG is left out, so that the lookup never
picks one of several bodies; so are placeholders such as "N/A". VAT numbers are compared with spaces
removed and in upper case.

Usage: refresh_lookups.py [--offline]
"""
from __future__ import annotations

import argparse
import csv
import io
import pathlib
import re
import urllib.parse
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent.parent
OUT = HERE / "mapping" / "lookups"
TABLES = HERE / "mapping" / "tables"
OCR = "https://graph.data.era.europa.eu/repositories/OCR-KG"
ONTO = "https://graph.data.era.europa.eu/repositories/ERA-Onto"
UA = "json-oss-mapping/0.1"
CLASS_B = "http://data.europa.eu/949/concepts/train-protection-legacy-systems/TrainProtectionLegacySystems"
PROTECTION = "http://data.europa.eu/949/protectionLegacySystem"

ORGS = """PREFIX era: <http://data.europa.eu/949/> PREFIX gr: <http://purl.org/goodrelations/v1#>
SELECT DISTINCT ?vat ?code WHERE { ?b a era:Body ; gr:vatID ?vat ; era:organisationCode ?code }"""

CONCEPTS = """PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
SELECT DISTINCT ?label ?c WHERE { GRAPH <http://data.europa.eu/949/graph/skos> {
  ?c skos:inScheme <%s> ; skos:prefLabel ?label } } ORDER BY ?label"""

NOTATIONS = """PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
SELECT DISTINCT ?n ?c WHERE { GRAPH <http://data.europa.eu/949/graph/skos> {
  ?c skos:inScheme <%s> ; skos:notation ?n FILTER(REGEX(STR(?n), "^[0-9]{2}$")) } } ORDER BY ?n""" % CLASS_B


def select(endpoint: str, query: str) -> list[dict]:
    data = urllib.parse.urlencode({"query": query, "infer": "false"}).encode()
    req = urllib.request.Request(endpoint, data=data, headers={"Accept": "text/csv", "User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        return list(csv.DictReader(io.StringIO(r.read().decode("utf-8"))))


def write(name: str, header: tuple[str, str], rows) -> None:
    keys = [k for k, _ in rows]
    dupes = sorted({k for k in keys if keys.count(k) > 1})
    if dupes:
        raise SystemExit(f"{name}: keys with several values: {dupes}")
    path = OUT / name
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)
    print(f"{path.relative_to(HERE)}: {len(rows)} rows")


def table(name: str) -> list[dict]:
    with (TABLES / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--offline", action="store_true", help="only split the hand-written tables; keep the "
                    "register-derived files and the class B rows as they are")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    types = table("application-types.csv")
    for name, col in (("case-types.csv", "caseType"), ("permission-classes.csv", "permissionClass"),
                      ("permission-types.csv", "permissionType")):
        write(name, ("applicationType", col), sorted((r["applicationType"], r[col]) for r in types))

    codes = [(r["key"], r["property"], r["concept"]) for r in table("restriction-codes.csv")]
    hand = {k for k, _, _ in codes}
    if args.offline:
        old = OUT / "restriction-values.csv"
        if old.exists():
            with old.open(encoding="utf-8") as f:
                codes += [(r["key"], PROTECTION, r["concept"]) for r in csv.DictReader(f)
                          if r["key"].startswith("2.5.1") and r["key"] not in hand]
    else:
        codes += [(f"2.5.1{r['n']}", PROTECTION, r["c"]) for r in select(ONTO, NOTATIONS) if f"2.5.1{r['n']}" not in hand]
        orgs: dict[str, set[str]] = {}
        for row in select(OCR, ORGS):
            vat = re.sub(r"\s", "", row["vat"]).upper()
            if len(re.sub(r"[^A-Z0-9]", "", vat)) < 6 or vat in {"N/A", "NA", "TOBEPROVIDED", "NOTAVAILABLE"}:
                continue
            orgs.setdefault(vat, set()).add(row["code"])
        unique = sorted((v, next(iter(c))) for v, c in orgs.items() if len(c) == 1)
        print(f"OCR-KG: {len(orgs)} VAT numbers, {len(orgs) - len(unique)} shared by several codes and left out")
        write("organisations.csv", ("vat", "organisationCode"), unique)
        for name, scheme in (("vehicle-categories.csv", "http://data.europa.eu/949/concepts/vehicle-types/Categories"),
                             ("vehicle-subcategories.csv", "http://data.europa.eu/949/concepts/vehicle-types/SubCategories")):
            write(name, ("label", "concept"), sorted({(r["label"], r["c"]) for r in select(ONTO, CONCEPTS % scheme)}))
    write("restriction-values.csv", ("key", "concept"), sorted((k, c) for k, _, c in codes))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
