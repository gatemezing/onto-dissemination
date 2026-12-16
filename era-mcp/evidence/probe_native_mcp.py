#!/usr/bin/env python3
"""Probe the MCP server that GraphDB already runs on ERA's endpoints, and measure what the proposal claims of it.

For each environment (PROD, UAT): the MCP handshake, the tools and prompts it lists, the repositories it serves,
and a few calls that show what a model gets from it: a station by autocomplete, a full-text search, the size of the
ontology schema, a 30,000-row answer (cut at 256,000 characters, with no error and no notice, when measured on
16 December 2026: compare its "lines" with 30,000), and a join across two repositories with SERVICE <repository:…>.
On PROD it also counts DB InfraGO's operational points three ways, the trap a generic SPARQL tool walks into.

Usage:  python3 era-mcp/evidence/probe_native_mcp.py      # writes era-mcp/evidence/native_mcp.json
Needs:  python3 (standard library only), network access; anonymous reads only.
"""
import json, pathlib, re, time, urllib.parse, urllib.request
from datetime import date, datetime, timezone

HERE = pathlib.Path(__file__).resolve().parent
HOSTS = {"prod": "graph.data.era.europa.eu", "uat": "graph.uat.data.test-era.europa.eu"}
UA = "era-mcp-probe/1.0"
PROTOCOL = "2025-06-18"


class Session:
    def __init__(self, host):
        self.url, self.sid, self.n = f"https://{host}/mcp", None, 0

    def rpc(self, method, params=None, notify=False):
        body = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        if not notify:
            self.n += 1
            body["id"] = self.n
        headers = {"User-Agent": UA, "Content-Type": "application/json",
                   "Accept": "application/json, text/event-stream", "MCP-Protocol-Version": PROTOCOL}
        if self.sid:
            headers["Mcp-Session-Id"] = self.sid
        req = urllib.request.Request(self.url, data=json.dumps(body).encode(), headers=headers)
        t = time.time()
        with urllib.request.urlopen(req, timeout=180) as r:
            self.sid = self.sid or r.headers.get("Mcp-Session-Id")
            raw = r.read().decode("utf-8")
        secs = round(time.time() - t, 2)
        if notify:
            return None, secs
        data = [l[5:] for l in raw.splitlines() if l.startswith("data:")]  # SSE or plain JSON
        msg = json.loads(data[-1] if data else raw)
        return msg.get("result", msg.get("error")), secs

    def tool(self, name, **args):
        res, secs = self.rpc("tools/call", {"name": name, "arguments": args})
        text = "".join(c.get("text", "") for c in res.get("content", []))
        try:  # most tools return a JSON-encoded string of TSV
            text = json.loads(text) if text.startswith('"') else text
        except ValueError:
            pass
        text = re.sub(r"<mailto:[^>]*>", "<mailto:(redacted)>", text)  # keep no contact addresses in the output
        # "lines" counts result rows for TSV answers (the header line has no newline before it)
        return {"seconds": secs, "is_error": res.get("isError"), "chars": len(text), "lines": text.count("\n"),
                "head": text[:400], "tail": text[-160:]}


def probe(env, host):
    s = Session(host)
    init, _ = s.rpc("initialize", {"protocolVersion": PROTOCOL, "capabilities": {},
                                   "clientInfo": {"name": UA, "version": "1.0"}})
    s.rpc("notifications/initialized", notify=True)
    tools, _ = s.rpc("tools/list")
    prompts, _ = s.rpc("prompts/list")
    out = {"endpoint": s.url, "server": init.get("serverInfo"), "protocol": init.get("protocolVersion"),
           "session_id_issued": bool(s.sid),
           "tools": [{"name": t["name"], "arguments": list(t.get("inputSchema", {}).get("properties", {}))}
                     for t in tools["tools"]],
           "prompts": [p["name"] for p in prompts.get("prompts", [])],
           "repositories": json.loads(s.tool("get_repository_ids")["head"])}
    calls = out["calls"] = {}
    calls["similarity_options_rinf_plus"] = s.tool("get_similarity_options", repositoryId="rinf-plus")
    calls["autocomplete_koeln_hbf"] = s.tool("autocomplete_iri_discovery_search", query="Köln Hbf",
                                             repositoryId="rinf-plus", limit=5)
    calls["autocomplete_adif_ocr"] = s.tool("autocomplete_iri_discovery_search", query="Adif",
                                            repositoryId="OCR-KG", limit=3)
    calls["fts_koeln_rinf_plus"] = s.tool("fts_search", query="Köln", repositoryId="rinf-plus", limit=5)
    calls["fts_tunnel_era_onto"] = s.tool("fts_search", query="tunnel", repositoryId="ERA-Onto", limit=5)
    calls["fts_infrastructure_ocr"] = s.tool("fts_search", query="Infrastructure", repositoryId="OCR-KG", limit=5)
    calls["autocomplete_max_speed_onto"] = s.tool("autocomplete_iri_discovery_search",
                                                  query="maximum permitted speed", repositoryId="ERA-Onto", limit=5)
    calls["ontology_schema_graph_ontology"] = s.tool("ontology_schema", repositoryId="ERA-Onto",
                                                     ontologyGraph="http://data.europa.eu/949/graph/ontology")
    calls["select_30000_rows"] = s.tool("sparql_query", repositoryId="rinf-plus", query=(
        "PREFIX era: <http://data.europa.eu/949/> "
        "SELECT ?op ?id WHERE { ?op a era:OperationalPoint ; era:uopid ?id } LIMIT 30000"))
    calls["federation_rinf_to_ocr"] = s.tool("sparql_query", repositoryId="rinf-plus", query=(
        "PREFIX era: <http://data.europa.eu/949/> PREFIX foaf: <http://xmlns.com/foaf/0.1/> "
        "SELECT ?name WHERE { SERVICE <repository:OCR-KG> { ?b era:organisationCode \"0087\" ; foaf:name ?name } }"))
    return out


def deu_operational_points(today):
    """DB InfraGO's operational points: URIs, identifiers, identifiers in force today (SPARQL endpoint)."""
    q = f"""PREFIX era: <http://data.europa.eu/949/>
PREFIX time: <http://www.w3.org/2006/time#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
SELECT (COUNT(DISTINCT ?op) AS ?uris) (COUNT(DISTINCT ?id) AS ?uopids) (COUNT(DISTINCT ?idNow) AS ?uopidsInForce)
WHERE {{
  GRAPH <http://data.europa.eu/949/graph/0080> {{ ?op a era:OperationalPoint ; era:uopid ?id .
    OPTIONAL {{ ?op era:validity/time:hasBeginning/time:inXSDDate ?b }}
    OPTIONAL {{ ?op era:validity/time:hasEnd/time:inXSDDate ?e }} }}
  BIND(IF((!BOUND(?b) || ?b <= "{today}"^^xsd:date) && (!BOUND(?e) || ?e >= "{today}"^^xsd:date), ?id, ?unbound)
       AS ?idNow)
}}"""
    url = "https://graph.data.era.europa.eu/repositories/rinf-plus"
    data = urllib.parse.urlencode({"query": q, "infer": "false"}).encode()
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Accept": "text/csv"})
    with urllib.request.urlopen(req, timeout=180) as r:
        head, row = r.read().decode("utf-8").strip().splitlines()[:2]
    return {"endpoint": url, "query": q, "on": today, **{k: int(v) for k, v in zip(head.split(","), row.split(","))}}


if __name__ == "__main__":
    today = date.today().isoformat()
    result = {"measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "native_mcp": {env: probe(env, host) for env, host in HOSTS.items()},
              "deu_operational_points": deu_operational_points(today)}
    (HERE / "native_mcp.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    p = result["native_mcp"]["prod"]
    print("PROD:", p["server"], p["protocol"], "repos", p["repositories"], "tools", len(p["tools"]))
    print("UAT repos:", result["native_mcp"]["uat"]["repositories"])
    for k, v in p["calls"].items():
        print(f"  {k}: {v['chars']} chars, {v['lines']} lines, {v['seconds']} s")
    print("DEU operational points:", {k: result["deu_operational_points"][k]
                                      for k in ("uris", "uopids", "uopidsInForce")})
