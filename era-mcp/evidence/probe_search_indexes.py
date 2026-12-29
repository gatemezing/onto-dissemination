"""Which search indexes ERA's PROD GraphDB offers, and what they find: writes search_indexes.json.

Run from anywhere with Python 3.10+ (standard library only, anonymous reads):

    python3 era-mcp/evidence/probe_search_indexes.py

It asks each open repository for the status of GraphDB's autocomplete index and its full-text
connectors, runs the same lookups through SPARQL (`auto:query`, `onto:fts`), the REST autocomplete
call and GraphDB's MCP server (`autocomplete_iri_discovery_search`, `fts_search`), and re-measures how
that server cuts a large answer. Contact addresses (`mailto:` IRIs) are counted, never written.
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from probe_native_mcp import PROTOCOL, UA, Session  # noqa: E402

HOST = "graph.data.era.europa.eu"
REPOS = ["rinf-plus", "ERA-Onto", "OCR-KG", "era-lex"]
AUTO = "PREFIX auto: <http://www.ontotext.com/plugins/autocomplete#>\n"
FTS = "PREFIX onto: <http://www.ontotext.com/>\n"
CONNECTORS = ["lucene", "elasticsearch", "opensearch", "solr", "chatgpt-retrieval"]
MAILTO = re.compile(r"mailto:[^\s>\"'<]*")

# (repository, text): names with and without accents, an acronym, identifiers
LOOKUPS = [
    ("rinf-plus", "Köln Hbf"), ("rinf-plus", "Koln Hbf"), ("rinf-plus", "koeln"), ("rinf-plus", "830000"),
    ("ERA-Onto", "maximum permitted speed"), ("ERA-Onto", "1.1.1.1.2.5"),
    ("OCR-KG", "Adif"), ("OCR-KG", "Sncf Réseau"), ("OCR-KG", "sncf reseau"), ("OCR-KG", "ProRail"),
]
# (repository, onto:fts argument): untagged, then an English-tagged search
FTS_SEARCHES = [
    ("rinf-plus", '"tunnel"'), ("rinf-plus", '"Hbf"'), ("rinf-plus", '("Hbf" "en")'), ("rinf-plus", '"Köln"'),
    ("ERA-Onto", '"tunnel"'), ("ERA-Onto", '("speed" "en")'),
    ("OCR-KG", '"ProRail"'), ("OCR-KG", '"Réseau"'), ("era-lex", '("signalling" "en")'),
]


def sparql(repo: str, query: str) -> dict:
    data = urllib.parse.urlencode({"query": query, "infer": "false"}).encode()
    req = urllib.request.Request(f"https://{HOST}/repositories/{repo}", data=data,
                                 headers={"User-Agent": UA, "Accept": "text/tab-separated-values"})
    t = time.time()
    with urllib.request.urlopen(req, timeout=120) as r:
        text = r.read().decode("utf-8")
    rows = [line.split("\t") for line in text.splitlines()[1:]]
    return {"seconds": round(time.time() - t, 2), "rows": rows}


def summary(rows: list[list[str]], keep: int = 4) -> dict:
    """Row count, the first subjects (contact addresses replaced), and how many were mailto: IRIs."""
    firsts = [r[0] for r in rows]
    return {"rows": len(rows), "mailto_rows": sum(1 for f in firsts if f.startswith("<mailto:")),
            "first": [MAILTO.sub("mailto:(redacted)", f) for f in firsts[:keep]]}


def main() -> None:
    out: dict = {"measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "host": HOST,
                 "repositories": {}, "autocomplete_sparql": [], "autocomplete_rest": [], "fts_sparql": [],
                 "ocr_kg_contact_iris_in_data": {}, "mcp": {}}
    for repo in REPOS:
        info = {"autocomplete_status": [r[0] for r in sparql(repo, AUTO + "SELECT ?status WHERE "
                                                             "{ ?s <http://www.ontotext.com/plugins/autocomplete#status> ?status }")["rows"]]}
        for ns in CONNECTORS:
            q = f"SELECT ?c WHERE {{ ?c <http://www.ontotext.com/connectors/{ns}#listConnectors> ?d }}"
            info[f"{ns}_connectors"] = len(sparql(repo, q)["rows"])
        out["repositories"][repo] = info

    for repo, text in LOOKUPS:
        r = sparql(repo, AUTO + f'SELECT ?s WHERE {{ GRAPH ?g {{ ?s auto:query "{text}" }} }} LIMIT 5')
        out["autocomplete_sparql"].append({"repository": repo, "text": text, "seconds": r["seconds"], **summary(r["rows"])})
    for repo, text in LOOKUPS[:1] + LOOKUPS[4:5] + LOOKUPS[6:7]:
        url = f"https://{HOST}/rest/autocomplete/query?" + urllib.parse.urlencode({"q": text})
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json",
                                                   "X-GraphDB-Repository": repo})
        with urllib.request.urlopen(req, timeout=60) as resp:
            suggestions = json.loads(resp.read().decode("utf-8")).get("suggestions", [])
        out["autocomplete_rest"].append({"repository": repo, "text": text, "status": resp.status,
                                         "suggestions": len(suggestions)})
    for repo, arg in FTS_SEARCHES:
        r = sparql(repo, FTS + f"SELECT ?s WHERE {{ ?o onto:fts {arg} . ?s ?p ?o }} LIMIT 3")
        out["fts_sparql"].append({"repository": repo, "fts": arg, "seconds": r["seconds"], **summary(r["rows"], 2)})

    for name, q in [("as_object", 'SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o FILTER(isIRI(?o) && STRSTARTS(STR(?o), "mailto:")) }'),
                    ("as_subject", 'SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o FILTER(isIRI(?s) && STRSTARTS(STR(?s), "mailto:")) }')]:
        out["ocr_kg_contact_iris_in_data"][name] = int(sparql("OCR-KG", q)["rows"][0][0].split("^^")[0].strip('"'))

    s = Session(HOST)
    s.rpc("initialize", {"protocolVersion": PROTOCOL, "capabilities": {},
                         "clientInfo": {"name": "era-mcp-search-probe", "version": "0.1"}})
    s.rpc("notifications/initialized", notify=True)
    out["mcp"]["tools"] = sorted(t["name"] for t in s.rpc("tools/list")[0]["tools"])
    calls = out["mcp"]["calls"] = {}
    for repo, text in [("rinf-plus", "Köln Hbf"), ("ERA-Onto", "maximum permitted speed"), ("OCR-KG", "Adif")]:
        calls[f"autocomplete {repo} {text}"] = s.tool("autocomplete_iri_discovery_search", query=text, repositoryId=repo, limit=5)
    for repo, text in [("rinf-plus", "Köln"), ("ERA-Onto", "tunnel"), ("OCR-KG", "ProRail"), ("era-lex", "signalling")]:
        calls[f"fts {repo} {text}"] = s.tool("fts_search", query=text, repositoryId=repo, limit=5)
    for repo in REPOS:
        calls[f"similarity options {repo}"] = s.tool("get_similarity_options", repositoryId=repo)
    calls["select 30000 rows"] = s.tool("sparql_query", repositoryId="rinf-plus", query=(
        "PREFIX era: <http://data.europa.eu/949/>\n"
        "SELECT ?op ?id WHERE { ?op a era:OperationalPoint ; era:uopid ?id } LIMIT 30000"))
    for c in calls.values():  # keep sizes and a short, redacted head; the full answers are not needed
        c["head"] = MAILTO.sub("mailto:(redacted)", c["head"])[:240]
        c["tail"] = MAILTO.sub("mailto:(redacted)", c["tail"])[:120]

    path = HERE / "search_indexes.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {path.name}")


if __name__ == "__main__":
    main()
