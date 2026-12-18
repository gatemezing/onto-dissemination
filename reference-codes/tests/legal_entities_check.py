#!/usr/bin/env python3
"""Live check of reference-codes/queries/organisation-legal-entities.rq against OCR-KG.

- One row per organisation code, as many as OCR-KG holds (counted apart), codes unique and in order.
- No value is lost: each column is filled for as many codes as hold the property (counted apart).
- Spot checks on three organisations, second codes of 4 letters or digits, a one-line address, and a parseable UTC timestamp in every row.
- Reports, without failing: codes with two values in a field, placeholders, and the days on which
  most records were last modified.

Standard library only. Usage: python3 reference-codes/tests/legal_entities_check.py [endpoint]
"""
import collections, csv, datetime, io, pathlib, re, sys, time, urllib.parse, urllib.request

ENDPOINT = sys.argv[1] if len(sys.argv) > 1 else "https://graph.data.era.europa.eu/repositories/OCR-KG"
QUERY = (pathlib.Path(__file__).resolve().parent.parent / "queries" / "organisation-legal-entities.rq").read_text()
COLUMNS = ["organisationCode", "secondCode", "legalEntityName", "acronym", "street", "postCode", "city", "countryCode", "country",
           "address", "vatNumber", "legalNumber", "lastModified"]
PREFIXES = """PREFIX dct: <http://purl.org/dc/terms/> PREFIX era: <http://data.europa.eu/949/>
PREFIX foaf: <http://xmlns.com/foaf/0.1/> PREFIX gr: <http://purl.org/goodrelations/v1#>
PREFIX locn: <http://www.w3.org/ns/locn#> PREFIX org: <http://www.w3.org/ns/org#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>"""
# column -> the codes that hold the property, counted on their own
HOLDERS = {
    "secondCode": "?b era:alternativeCode ?x",
    "legalEntityName": "?b foaf:name ?x",
    "acronym": "?b foaf:nick ?x",
    "street": "?b org:hasSite/org:siteAddress/locn:thoroughfare ?x",
    "postCode": "?b org:hasSite/org:siteAddress/locn:postCode ?x",
    "city": "?b org:hasSite/org:siteAddress/locn:postName ?x",
    "countryCode": "?b org:hasSite/org:siteAddress/locn:adminUnitL1 ?x",
    "address": "?b org:hasSite/org:siteAddress/locn:fullAddress ?x",
    "vatNumber": "?b gr:vatID ?x",
    "legalNumber": "?b gr:legalNumber ?x",
    "lastModified": "?b dct:modified ?x",
}
SPOT = {
    "0087": {"acronym": "SNCF Réseau", "secondCode": "", "countryCode": "FRA", "country": "France", "vatNumber": "FR73412280737", "legalNumber": "412280737"},
    "0010": {"legalEntityName": "VR-Yhtymä Oyj", "city": "Helsinki", "countryCode": "FIN", "vatNumber": "FI10035215"},
    "1181": {"secondCode": "1281"},
}
PLACEHOLDER = re.compile(r"^\s*(to ?be ?provided|not ?available|n/?a|-+|none|unknown)\s*$", re.I)

failures = []
def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        failures.append(what)


def sparql(query, accept):
    req = urllib.request.Request(ENDPOINT + "?infer=false", data=query.encode(), method="POST", headers={
        "Content-Type": "application/sparql-query", "Accept": accept, "User-Agent": "reference-codes-check/1.0"})
    with urllib.request.urlopen(req, timeout=150) as r:
        return r.read().decode("utf-8")


def count(pattern):
    q = f"{PREFIXES} SELECT (COUNT(DISTINCT ?c) AS ?n) WHERE {{ ?b a era:Body ; era:organisationCode ?c . {pattern} }}"
    return int(sparql(q, "text/csv").splitlines()[1])


def several(pattern):
    q = (f"{PREFIXES} SELECT ?c WHERE {{ ?b a era:Body ; era:organisationCode ?c . {pattern} }}"
         " GROUP BY ?c HAVING (COUNT(DISTINCT ?x) > 1) ORDER BY ?c")
    return sparql(q, "text/csv").splitlines()[1:]


def main():
    t0 = time.monotonic()
    text = sparql(QUERY, "text/csv")
    seconds = time.monotonic() - t0
    rows = list(csv.DictReader(io.StringIO(text)))
    header = next(csv.reader(io.StringIO(text)))
    check(header == COLUMNS, f"columns {header}")
    check(seconds < 30, f"answered in {seconds:.1f} s")

    codes = [r["organisationCode"] for r in rows]
    n_codes = count("")
    check(len(rows) == n_codes, f"{len(rows)} rows for {n_codes} organisation codes")
    check(len(set(codes)) == len(codes), "each code once")
    check(codes == sorted(codes), "rows in code order")
    check(all(re.fullmatch(r"[A-Z0-9]{4}", c) for c in codes), "every code is 4 letters or digits")
    second_codes = [r["secondCode"] for r in rows if r["secondCode"]]
    check(all(re.fullmatch(r"[A-Z0-9]{4}", c) for c in second_codes), f"every second code is 4 letters or digits ({len(second_codes)})")

    for col, pattern in HOLDERS.items():
        filled, holders = sum(1 for r in rows if r[col]), count(pattern)
        check(filled == holders, f"{col}: filled for {filled} codes, {holders} hold it")
    check(all(r["country"] for r in rows if r["countryCode"]), "every country code has an English name")
    check(not any("\n" in r["address"] or "\r" in r["address"] for r in rows), "addresses on one line")

    bad_dates = [r["organisationCode"] for r in rows if r["lastModified"]
                 and not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?(Z|[+-]\d\d:\d\d)", r["lastModified"])]
    check(not bad_dates, f"lastModified is an ISO 8601 timestamp with its offset ({len(bad_dates)} not)")

    by_code = {r["organisationCode"]: r for r in rows}
    for code, want in SPOT.items():
        got = {k: by_code.get(code, {}).get(k) for k in want}
        check(got == want, f"{code}: {got}")

    print("\nnotes (not failures)")
    # counted in the graph: a value can itself contain the query's " | " separator (3768's street does)
    multi = {col: several(pattern) for col, pattern in HOLDERS.items()}
    for col, cs in multi.items():
        if cs:
            print(f"  {col}: {len(cs)} codes with several values, joined by \" | \", e.g. {cs[:5]}")
    if not any(multi.values()):
        print("  no code has two values in any field")
    for col in ("acronym", "street", "postCode", "city", "vatNumber", "legalNumber"):
        ph = collections.Counter(r[col] for r in rows if PLACEHOLDER.match(r[col]))
        print(f"  {col}: {sum(ph.values())} placeholders {dict(ph.most_common(4))}")
    also = sorted(set(second_codes) & set(codes))
    print(f"  second codes that are also an organisation code of their own: {also}")
    days = collections.Counter(r["lastModified"][:10] for r in rows if r["lastModified"])
    top = days.most_common(2)
    print(f"  lastModified: {sum(n for _, n in top)} of {len(rows)} records on {[d for d, _ in top]} ({dict(top)});"
          f" {len(days)} distinct days, from {min(days)} to {max(days)}")
    print(f"  {len(text.encode()):,} bytes of CSV; checked {datetime.datetime.now(datetime.timezone.utc):%Y-%m-%d %H:%M} UTC")

    print(f"\n{len(failures)} failure(s)" if failures else "\nall checks pass")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
