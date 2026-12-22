#!/usr/bin/env python3
"""Download the documents SNCF Réseau (organisation code 0087) publishes in RINF, for the route compatibility check.

1. Asks ERA-Onto which properties have the range era:Document, with their label, RINF index and
   era:usedInRCCCalculations flag.
2. Asks rinf-plus for every era:Document of graph/0087: its label, era:documentUrl, the properties that
   point at it, and how many resources point at it in force on the day of the run (the window is on the
   resource, or on the track that holds the ETCS, train-detection or contact-line object).
   Also every web address SNCF Réseau writes as plain text in another property instead (RINF_ARMEMENT.xlsx
   in era:specificInformation, the tunnel-safety PDFs in era:nationalRollingStockFireCategory).
3. Downloads each document once, one at a time with a pause, into documents/rcc/ (pointed at by at least
   one property flagged for the RCC, or named as an input by an SNCF Réseau procedure: CITED) or
   documents/other/. A file already there is not fetched again; a file identical to one already saved
   becomes a hard link to it.
   A page that is not the document (an HTML challenge from a bot filter, an error) is recorded, not saved.
   A host that refuses three requests in a row (HTTP 403) is not asked again in that run, and --skip-host
   leaves a host out altogether: a refusal is reported, never worked around.
4. Writes manifest.csv (one row per document) and properties.csv (one row per property).

Standard library only. Usage: python3 rcc-sncf-reseau/scripts/fetch_documents.py [--day YYYY-MM-DD] [--no-download] [--skip-host HOST]
"""
import argparse, csv, datetime, email.message, hashlib, io, json, os, pathlib, re, sys, time, urllib.error, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
GRAPH = "https://graph.data.era.europa.eu/repositories/"
IM_GRAPH = "http://data.europa.eu/949/graph/0087"
AGENT = "Mozilla/5.0 (compatible; rinf-document-fetch/1.0; ERA RINF open data)"
PAUSE = {"www.sncf-reseau.com": 2.0}   # seconds between requests, per host; 0.5 elsewhere

PROPERTIES = """PREFIX era: <http://data.europa.eu/949/> PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX owl: <http://www.w3.org/2002/07/owl#>
SELECT ?p (SAMPLE(?l) AS ?label) (GROUP_CONCAT(DISTINCT ?ri; separator=" ") AS ?rinfIndex)
       (SAMPLE(?rcc) AS ?usedInRCC) (GROUP_CONCAT(DISTINCT ?d2; separator=" ") AS ?d2Index)
WHERE {
  ?p rdfs:range era:Document .
  FILTER NOT EXISTS { ?p owl:deprecated true }
  OPTIONAL { ?p rdfs:label ?l FILTER(LANGMATCHES(LANG(?l), "en")) }
  OPTIONAL { ?p era:rinfIndex ?ri } OPTIONAL { ?p era:usedInRCCCalculations ?rcc }
  OPTIONAL { ?p era:tsiOPEAppendixD2Index ?d2 }
}
GROUP BY ?p ORDER BY ?rinfIndex"""

DOCUMENTS = """PREFIX era: <http://data.europa.eu/949/> PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX time: <http://www.w3.org/2006/time#> PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
SELECT ?doc ?p (SAMPLE(?l) AS ?label) (SAMPLE(STR(?u)) AS ?url)
       (COUNT(DISTINCT ?s) AS ?referring) (COUNT(DISTINCT ?inForce) AS ?referringInForce)
       (GROUP_CONCAT(DISTINCT STRAFTER(STR(?t), "949/"); separator=" ") AS ?referringTypes)
WHERE {
  GRAPH <IM_GRAPH> {
    ?s ?p ?doc . ?doc a era:Document .
    OPTIONAL { ?doc rdfs:label ?l } OPTIONAL { ?doc era:documentUrl ?u } OPTIONAL { ?s a ?t }
    OPTIONAL { { ?s era:validity ?v } UNION { ?h era:etcs|era:trainDetectionSystem|era:contactLineSystem ?s . ?h era:validity ?v } }
    OPTIONAL { ?v time:hasBeginning/time:inXSDDate ?b } OPTIONAL { ?v time:hasEnd/time:inXSDDate ?e }
  }
  BIND(IF(!BOUND(?v) || ((!BOUND(?b) || ?b <= "DAY"^^xsd:date) && (!BOUND(?e) || ?e >= "DAY"^^xsd:date)), ?s, ?none) AS ?inForce)
}
GROUP BY ?doc ?p"""

# Web addresses written as text, not as an era:Document. ?doc is the address itself.
URLS = """PREFIX era: <http://data.europa.eu/949/> PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX time: <http://www.w3.org/2006/time#> PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
SELECT ?doc ?p (COUNT(DISTINCT ?s) AS ?referring) (COUNT(DISTINCT ?inForce) AS ?referringInForce)
       (GROUP_CONCAT(DISTINCT STRAFTER(STR(?t), "949/"); separator=" ") AS ?referringTypes)
WHERE {
  GRAPH <IM_GRAPH> {
    ?s ?p ?doc FILTER(isLiteral(?doc) && REGEX(STR(?doc), "^https?://", "i"))
    FILTER(?p NOT IN (rdfs:label, era:documentUrl))
    OPTIONAL { ?s a ?t } OPTIONAL { ?s era:validity ?v }
    OPTIONAL { ?v time:hasBeginning/time:inXSDDate ?b } OPTIONAL { ?v time:hasEnd/time:inXSDDate ?e }
  }
  BIND(IF(!BOUND(?v) || ((!BOUND(?b) || ?b <= "DAY"^^xsd:date) && (!BOUND(?e) || ?e >= "DAY"^^xsd:date)), ?s, ?none) AS ?inForce)
}
GROUP BY ?doc ?p"""

PROPERTY_INFO = """PREFIX era: <http://data.europa.eu/949/> PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT ?p (SAMPLE(?l) AS ?label) (GROUP_CONCAT(DISTINCT ?ri; separator=" ") AS ?rinfIndex)
       (SAMPLE(?rcc) AS ?usedInRCC) (GROUP_CONCAT(DISTINCT ?d2; separator=" ") AS ?d2Index)
WHERE { VALUES ?p { IRIS }
  OPTIONAL { ?p rdfs:label ?l FILTER(LANGMATCHES(LANG(?l), "en")) }
  OPTIONAL { ?p era:rinfIndex ?ri } OPTIONAL { ?p era:usedInRCCCalculations ?rcc }
  OPTIONAL { ?p era:tsiOPEAppendixD2Index ?d2 }
}
GROUP BY ?p"""

# Properties that the ontology does not flag for the RCC but that an SNCF Réseau RCC procedure names as an input.
CITED = {"specificInformation": "IG02038 sect. 8-11: rail profile, sleepers and spacing for the I/v/L ratio (Demaux group)"}


def sparql(repo, query):
    req = urllib.request.Request(GRAPH + repo + "?infer=false", data=query.encode(), method="POST", headers={
        "Content-Type": "application/sparql-query", "Accept": "text/csv", "User-Agent": AGENT})
    with urllib.request.urlopen(req, timeout=170) as r:
        return list(csv.DictReader(io.StringIO(r.read().decode("utf-8"))))


def local(iri):
    return iri.rsplit("/", 1)[-1]


def safe(name):
    name = re.sub(r"[^\w.\-]+", "_", name, flags=re.UNICODE).strip("._")
    return name[:90] or "document"


def filename_from(headers, url, label):
    cd = headers.get("Content-Disposition", "")
    if cd:
        msg = email.message.Message()
        msg["content-disposition"] = cd
        fn = msg.get_filename()
        if fn:
            return fn
    base = urllib.parse.unquote(pathlib.PurePosixPath(urllib.parse.urlparse(url).path).name)
    if base and base != "download" and "." in base:
        return base
    return label if "." in label else (label or "document")


def looks_like_html(data, ctype):
    head = data[:600].lstrip().lower()
    return "text/html" in ctype or head.startswith(b"<!doctype html") or head.startswith(b"<html")


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "*/*"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), e.read() or b""
    except Exception as e:  # network error, timeout
        return None, {}, str(e).encode()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--day", default=datetime.date.today().isoformat(), help="the day the resources must be in force")
    ap.add_argument("--no-download", action="store_true")
    ap.add_argument("--skip-host", action="append", default=[], help="do not request documents from this host")
    args = ap.parse_args()

    props = {r["p"]: r for r in sparql("ERA-Onto", PROPERTIES)}
    rows = sparql("rinf-plus", DOCUMENTS.replace("IM_GRAPH", IM_GRAPH).replace("DAY", args.day))
    docs = {}
    for r in rows:
        d = docs.setdefault(r["doc"], {"doc": r["doc"], "label": r["label"], "url": r["url"], "props": [],
                                        "referring": 0, "referringInForce": 0, "types": set()})
        d["props"].append(r["p"])
        d["referring"] = max(d["referring"], int(r["referring"]))
        d["referringInForce"] = max(d["referringInForce"], int(r["referringInForce"]))
        d["types"].update(r["referringTypes"].split())
    text_props = set()
    for r in sparql("rinf-plus", URLS.replace("IM_GRAPH", IM_GRAPH).replace("DAY", args.day)):
        d = docs.setdefault(r["doc"], {"doc": r["doc"], "label": r["doc"].rsplit("/", 1)[-1], "url": r["doc"],
                                        "props": [], "referring": 0, "referringInForce": 0, "types": set(), "text": True})
        d["props"].append(r["p"]); text_props.add(r["p"])
        d["referring"] += int(r["referring"]); d["referringInForce"] += int(r["referringInForce"])
        d["types"].update(r["referringTypes"].split())
    if text_props:
        iris = " ".join(f"<{p}>" for p in sorted(text_props))
        props.update({r["p"]: dict(r, text=True) for r in sparql("ERA-Onto", PROPERTY_INFO.replace("IRIS", iris))})

    def key(d):  # file prefix: the Document's id, or a short hash of a text address
        return "url-" + hashlib.sha1(d["doc"].encode()).hexdigest()[:10] if d.get("text") else local(d["doc"])

    seen = {}  # sha256 -> path already saved this run, so identical files are hard-linked
    manifest, last, refused = [], {}, {}
    for n, d in enumerate(sorted(docs.values(), key=lambda d: d["doc"]), 1):
        flagged = any(props.get(p, {}).get("usedInRCC") == "true" for p in d["props"])
        cited = [CITED[local(p)] for p in d["props"] if local(p) in CITED]
        rcc = flagged or bool(cited)
        folder = ROOT / "documents" / ("rcc" if rcc else "other")
        folder.mkdir(parents=True, exist_ok=True)
        existing = sorted(folder.glob(key(d) + "__*"))
        status, path, ctype, size, digest = "not downloaded", "", "", "", ""
        if existing:
            p = existing[0]
            status, path, size = "ok (kept)", str(p.relative_to(ROOT)), p.stat().st_size
            digest = hashlib.sha256(p.read_bytes()).hexdigest()
            seen.setdefault(digest, p)
        elif not args.no_download and d["url"] and (urllib.parse.urlparse(d["url"]).netloc in args.skip_host
                                                    or refused.get(urllib.parse.urlparse(d["url"]).netloc, 0) >= 3):
            status = "not requested: the host refuses automated downloads (HTTP 403)"
        elif not args.no_download and d["url"]:
            host = urllib.parse.urlparse(d["url"]).netloc
            wait = PAUSE.get(host, 0.5) - (time.monotonic() - last.get(host, 0))
            if wait > 0:
                time.sleep(wait)
            code, headers, data = fetch(d["url"])
            last[host] = time.monotonic()
            ctype = headers.get("Content-Type", "")
            refused[host] = refused.get(host, 0) + 1 if code == 403 else 0
            if code == 200 and data and not looks_like_html(data, ctype):
                name = key(d) + "__" + safe(filename_from(headers, d["url"], d["label"]))
                p = folder / name
                digest = hashlib.sha256(data).hexdigest()
                if digest in seen:
                    os.link(seen[digest], p)
                else:
                    p.write_bytes(data); seen[digest] = p
                status, path, size = "ok", str(p.relative_to(ROOT)), len(data)
            elif code == 200:
                status = "refused: an HTML page instead of the document (bot filter or error page)"
            elif code is None:
                status = "network error: " + data.decode(errors="replace")[:80]
            else:
                status = f"HTTP {code}"
            print(f"[{n}/{len(docs)}] {status:10.40} {d['url']}", flush=True)
        manifest.append({
            "document": d["doc"], "label": d["label"], "url": d["url"],
            "properties": " ".join(local(p) for p in sorted(d["props"])),
            "rinf_index": " ".join(sorted({props.get(p, {}).get("rinfIndex", "") for p in d["props"]} - {""})),
            "published_as": "text address" if d.get("text") else "era:Document",
            "used_in_rcc": "yes" if flagged else ("cited by procedure" if cited else "no"),
            "cited_as": " ; ".join(cited),
            "referring_resources": d["referring"], "referring_in_force": d["referringInForce"],
            "referring_types": " ".join(sorted(d["types"])),
            "status": status, "file": path, "bytes": size, "sha256": digest, "content_type": ctype,
        })

    with open(ROOT / "manifest.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(manifest[0]))
        w.writeheader(); w.writerows(manifest)
    used = {p for d in docs.values() for p in d["props"]}
    with open(ROOT / "properties.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["property", "label", "rinf_index", "used_in_rcc", "d2_index", "range", "sncf_documents"])
        for p, r in props.items():
            w.writerow([local(p), r["label"], r["rinfIndex"], "yes" if r["usedInRCC"] == "true" else "no", r["d2Index"],
                        "text address" if r.get("text") else "era:Document",
                        sum(1 for d in docs.values() if p in d["props"])])
    ok = sum(1 for m in manifest if m["status"].startswith("ok"))
    print(f"\n{len(manifest)} documents, {ok} downloaded; {len(used)} of {len(props)} properties used by SNCF Réseau;"
          f" in force on {args.day}")


if __name__ == "__main__":
    main()
