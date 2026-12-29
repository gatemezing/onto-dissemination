"""Domain tools: each builds the queries the rules require, runs them, and shapes one answer.

Every answer carries `provenance` (the queries, where, when), and says which kind of gap it is when
it has nothing to return (design rule 4): no_match, not_published, no_label, not_reachable.
"""
from __future__ import annotations

import asyncio
import re
from datetime import date
from typing import Any

from era_mcp import auth, credentials
from era_mcp.sparql import Answer, Client, EndpointError

ERA = "http://data.europa.eu/949/"
ONTOLOGY = f"{ERA}graph/ontology"
SKOS_GRAPH = f"{ERA}graph/skos"
SHACL_GRAPH = f"{ERA}graph/shacl"
RINF_SKOS = f"{ERA}graph/rinf/skos"
COUNTRY = "http://publications.europa.eu/resource/authority/country/"
VPA = "https://w3id.org/vpa#"

PREFIXES = f"""PREFIX era: <{ERA}>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX owl: <http://www.w3.org/2002/07/owl#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX dct: <http://purl.org/dc/terms/>
PREFIX sh: <http://www.w3.org/ns/shacl#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
PREFIX time: <http://www.w3.org/2006/time#>
PREFIX geo: <http://www.opengis.net/ont/geosparql#>
PREFIX foaf: <http://xmlns.com/foaf/0.1/>
PREFIX org: <http://www.w3.org/ns/org#>
PREFIX locn: <http://www.w3.org/ns/locn#>
PREFIX gr: <http://purl.org/goodrelations/v1#>
PREFIX vpa: <{VPA}>
"""


def used_prefixes(query: str) -> str:
    """Only the PREFIX lines the query uses, so the provenance stays short and runnable."""
    lines = [l for l in PREFIXES.splitlines() if l]
    return "".join(l + "\n" for l in lines if re.search(r"(?<![\w:])" + l.split()[1].rstrip(":") + r":", query))


def lit(text: str) -> str:
    """A SPARQL string literal for user text."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r") + '"'


def iri(term: str) -> str:
    """Accept a full IRI, era:x or a bare local name; return the full IRI."""
    term = term.strip().strip("<>")
    if term.startswith(("http://", "https://")):
        return term
    if term.startswith("era:"):
        return ERA + term[4:]
    if re.fullmatch(r"[A-Za-z][\w.-]*", term):
        return ERA + term
    if term.startswith("concepts/"):
        return ERA + term
    raise ValueError(f"not an IRI or an era: name: {term!r}")


def ref(value: str) -> str:
    if not re.fullmatch(r"[^\s<>\"{}|\\^`]+", value):
        raise ValueError(f"not a usable IRI: {value!r}")
    return f"<{value}>"


def on_date(on: str | None) -> str:
    d = on or date.today().isoformat()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
        raise ValueError(f"dates are YYYY-MM-DD, not {on!r}")
    return d


def gap(kind: str, message: str, **extra: Any) -> dict[str, Any]:
    return {"gap": kind, "message": message, **extra}


def unreachable(e: EndpointError) -> dict[str, Any]:
    if e.kind == "bad_request":  # the endpoint answered: it refused the query (HTTP 400)
        return gap("bad_request", str(e))
    return gap("not_reachable", str(e), reason=e.kind)


def _value(v: Any) -> Any:
    return v["value"] if isinstance(v, dict) and "value" in v else v


def _split(v: Any) -> list[str]:
    v = _value(v)
    return [x for x in str(v).split(" | ") if x] if v not in (None, "") else []


class Tools:
    def __init__(self, client: Client):
        self.client = client

    async def run(self, env: str, repo: str, query: str, max_rows: int = 200) -> Answer:
        return await self.client.query(env, repo, used_prefixes(query) + query, max_rows=max_rows)

    # ------------------------------------------------------------ ontology

    async def find_terms(self, text: str, kind: str | None, include_deprecated: bool, env: str, limit: int) -> dict:
        kinds = {"class": "owl:Class", "property": "owl:ObjectProperty owl:DatatypeProperty",
                 "annotation": "owl:AnnotationProperty"}
        if kind and kind not in kinds:
            return gap("bad_request", f"kind is one of {', '.join(kinds)}")
        types = kinds[kind] if kind else " ".join(kinds.values())
        deprecated = "" if include_deprecated else "FILTER NOT EXISTS { ?term owl:deprecated true }"
        q = f"""SELECT ?term (SAMPLE(?t) AS ?kind) (SAMPLE(?l) AS ?label)
  (GROUP_CONCAT(DISTINCT STR(?ri); separator=" | ") AS ?rinfIndex)
  (GROUP_CONCAT(DISTINCT STR(?ei); separator=" | ") AS ?eratvIndex)
  (GROUP_CONCAT(DISTINCT STR(?d2); separator=" | ") AS ?d2Index)
  (SAMPLE(?rcc) AS ?usedInRCC) (SAMPLE(?dep) AS ?deprecated) (SAMPLE(?rep) AS ?replacedBy)
WHERE {{ GRAPH <{ONTOLOGY}> {{
  VALUES ?t {{ {types} }} VALUES ?q {{ {lit(text.strip().lower())} }}
  ?term a ?t . FILTER(STRSTARTS(STR(?term), "{ERA}"))
  OPTIONAL {{ ?term rdfs:label ?l FILTER(LANGMATCHES(LANG(?l), "en") || LANG(?l) = "") }}
  OPTIONAL {{ ?term era:rinfIndex ?ri }} OPTIONAL {{ ?term era:eratvIndex ?ei }}
  OPTIONAL {{ ?term era:tsiOPEAppendixD2Index ?d2 }} OPTIONAL {{ ?term era:usedInRCCCalculations ?rcc }}
  OPTIONAL {{ ?term owl:deprecated ?dep }} OPTIONAL {{ ?term dct:isReplacedBy ?rep }}
  FILTER(CONTAINS(LCASE(STR(?l)), ?q) || CONTAINS(LCASE(STRAFTER(STR(?term), "{ERA}")), ?q)
         || STR(?ri) = ?q || STR(?ei) = ?q || STR(?d2) = ?q)
  {deprecated}
}} }} GROUP BY ?term ORDER BY STRLEN(STR(?term)) ?term LIMIT {limit + 1}"""
        try:
            a = await self.run(env, "ERA-Onto", q, max_rows=limit)
        except EndpointError as e:
            return unreachable(e)
        terms = [{
            "term": r["term"], "kind": str(r.get("kind", "")).rsplit("#", 1)[-1], "label": _value(r.get("label")),
            "rinf_index": _split(r.get("rinfIndex")), "eratv_index": _split(r.get("eratvIndex")),
            "d2_index": _split(r.get("d2Index")), "used_in_rcc": r.get("usedInRCC") is True,
            "deprecated": r.get("deprecated") is True, "replaced_by": r.get("replacedBy"),
        } for r in a.rows]
        if not terms:
            return gap("no_match", f"no {kind or 'term'} matches {text!r} in {env} graph/ontology"
                       + ("" if include_deprecated else " (deprecated terms left out)"), provenance=a.provenance)
        return {"terms": terms, "truncated": a.truncated, "provenance": a.provenance}

    async def describe_term(self, term: str, env: str) -> dict:
        t = iri(term)
        q = f"""SELECT ?p ?o ?member ?ol WHERE {{ GRAPH <{ONTOLOGY}> {{
  {ref(t)} ?p ?o .
  OPTIONAL {{ ?o owl:unionOf/rdf:rest*/rdf:first ?member }}
  OPTIONAL {{ ?o rdfs:label ?ol FILTER(LANGMATCHES(LANG(?ol), "en")) }} }} }}"""
        shapes = f"""SELECT ?ps (SAMPLE(?msg) AS ?message) (SAMPLE(?sev) AS ?severity)
  (GROUP_CONCAT(DISTINCT STR(?ns); separator=" | ") AS ?nodeShapes) WHERE {{ GRAPH <{SHACL_GRAPH}> {{
  ?ps sh:path {ref(t)} . OPTIONAL {{ ?ns sh:property ?ps }} OPTIONAL {{ ?ps sh:message ?msg }}
  OPTIONAL {{ ?ps sh:severity ?sev }} }} }} GROUP BY ?ps"""
        try:
            a, s = await asyncio.gather(self.run(env, "ERA-Onto", q, 500), self.run(env, "ERA-Onto", shapes, 100))
        except EndpointError as e:
            return unreachable(e)
        if not a.rows:
            return gap("no_match", f"{t} is not in {env} graph/ontology", provenance=a.provenance)
        out: dict[str, Any] = {"term": t}
        names = {
            "type": "types", "label": "labels", "comment": "comments", "definition": "definitions",
            "domain": "domain", "range": "range", "subPropertyOf": "super_properties", "subClassOf": "super_classes",
            "rinfIndex": "rinf_index", "eratvIndex": "eratv_index", "tsiOPEAppendixD2Index": "d2_index",
            "usedInRCCCalculations": "used_in_rcc", "inSkosConceptScheme": "concept_scheme",
            "unitOfMeasure": "unit", "deprecated": "deprecated", "isReplacedBy": "replaced_by",
        }
        for r in a.rows:
            local = re.split(r"[#/]", r["p"])[-1]
            key = names.get(local)
            if key is None:
                continue
            o = r.get("member") or r["o"]
            if isinstance(o, str) and o.startswith("_:"):
                continue  # a class expression whose members are listed through ?member
            o = _value(o)
            bucket = out.setdefault(key, [])
            if o not in bucket:  # UAT holds every union domain twice
                bucket.append(o)
        for key in ("used_in_rcc", "deprecated"):
            if key in out:
                out[key] = any(v is True or v == "true" for v in out[key])
        out["shapes"] = [{"property_shape": r["ps"], "node_shapes": _split(r.get("nodeShapes")),
                          "severity": (r.get("severity") or "").rsplit("#", 1)[-1] or None,
                          "message": _value(r.get("message")),
                          "applied": bool(_split(r.get("nodeShapes")))} for r in s.rows]
        out["provenance"] = [a.provenance, s.provenance]
        return out

    async def concepts(self, scheme_or_property: str, env: str, lang: str, limit: int) -> dict:
        target = iri(scheme_or_property)
        scheme = target
        provenance = []
        if "/concepts/" not in target:
            try:
                a = await self.run(env, "ERA-Onto", f"SELECT ?s WHERE {{ GRAPH <{ONTOLOGY}> {{ {ref(target)} era:inSkosConceptScheme ?s }} }}", 5)
            except EndpointError as e:
                return unreachable(e)
            provenance.append(a.provenance)
            if not a.rows:
                return gap("not_published", f"{target} names no concept scheme (era:inSkosConceptScheme)", provenance=provenance)
            scheme = a.rows[0]["s"]
        if not re.fullmatch(r"[a-z]{2,3}", lang):
            return gap("bad_request", "lang is a two- or three-letter language code")
        q = f"""SELECT ?c (GROUP_CONCAT(DISTINCT STR(?l); separator=" | ") AS ?labels)
  (COUNT(DISTINCT ?l) AS ?n) (SAMPLE(?nt) AS ?notation) WHERE {{ GRAPH <{SKOS_GRAPH}> {{
  ?c skos:inScheme {ref(scheme)} .
  OPTIONAL {{ ?c skos:prefLabel ?l FILTER(LANGMATCHES(LANG(?l), {lit(lang)})) }}
  OPTIONAL {{ ?c skos:notation ?nt }} }} }} GROUP BY ?c ORDER BY ?c LIMIT {limit + 1}"""
        try:
            a = await self.run(env, "ERA-Onto", q, limit)
        except EndpointError as e:
            return unreachable(e)
        provenance.append(a.provenance)
        if not a.rows:
            return gap("no_match", f"no concept in {scheme} in {env} graph/skos", provenance=provenance)
        items = []
        for r in a.rows:
            labels = _split(r.get("labels"))
            item = {"concept": r["c"], "label": labels[0] if len(labels) == 1 else (labels or None),
                    "notation": _value(r.get("notation"))}
            if not labels:
                item["flag"] = f"no {lang} prefLabel"
            elif len(labels) > 1:
                item["flag"] = f"{len(labels)} {lang} prefLabels (SKOS allows one)"
            items.append(item)
        return {"scheme": scheme, "concepts": items, "truncated": a.truncated, "provenance": provenance}

    # ------------------------------------------------------------ organisations

    async def organisation(self, code_or_name: str, env: str, limit: int) -> dict:
        text = code_or_name.strip()
        # A 4-character text may be a code or a name ("ADIF" is only an acronym): match both.
        by_code = f"?code = {lit(text.upper())} || " if re.fullmatch(r"[A-Za-z0-9]{4}", text) else ""
        match = (f"OPTIONAL {{ ?b foaf:name|foaf:nick ?n }} "
                 f"FILTER({by_code}CONTAINS(LCASE(STR(?n)), {lit(text.lower())}))")
        phase1 = f"""SELECT DISTINCT ?code WHERE {{ ?b a era:Body ; era:organisationCode ?code . {match} }}
ORDER BY ?code LIMIT {limit + 1}"""
        try:
            a = await self.run(env, "OCR-KG", phase1, limit)
        except EndpointError as e:
            return unreachable(e)
        if not a.rows:
            return gap("no_match", f"no organisation code or name (foaf:name, foaf:nick) matches {text!r}",
                       provenance=a.provenance)
        codes = " ".join(lit(r["code"]) for r in a.rows)
        # One UNION branch per field, so the fields add rows instead of multiplying them (Rule 5).
        phase2 = f"""SELECT ?code ?field ?v WHERE {{ VALUES ?code {{ {codes} }} ?b era:organisationCode ?code .
  {{ ?b foaf:name ?v BIND("name" AS ?field) }} UNION {{ ?b foaf:nick ?v BIND("acronym" AS ?field) }}
  UNION {{ ?b era:alternativeCode ?v BIND("second_code" AS ?field) }}
  UNION {{ ?b dct:issued ?v BIND("allocated" AS ?field) }}
  UNION {{ ?b gr:vatID ?v BIND("vat" AS ?field) }} UNION {{ ?b gr:legalNumber ?v BIND("legal_number" AS ?field) }}
  UNION {{ ?b org:hasSite/org:siteAddress/locn:fullAddress ?v BIND("address" AS ?field) }}
  UNION {{ ?r era:roleOf ?b ; era:hasOrganisationRole ?rc . ?rc skos:prefLabel ?v
          FILTER(LANGMATCHES(LANG(?v), "en")) BIND(STR(?rc) AS ?role) BIND(CONCAT("role ", ?role) AS ?field) }}
  UNION {{ ?b era:changeActivity ?act . ?act era:revokedCode ?v BIND("revoked_code" AS ?field) }}
}}"""
        try:
            b = await self.run(env, "OCR-KG", phase2, 5000)
        except EndpointError as e:
            return unreachable(e)
        orgs: dict[str, dict[str, Any]] = {r["code"]: {"code": r["code"]} for r in a.rows}
        roles: dict[str, dict[str, list[str]]] = {}
        for r in b.rows:
            o, field, v = orgs[r["code"]], r["field"], _value(r["v"])
            if field.startswith("role "):
                roles.setdefault(r["code"], {}).setdefault(field[5:], []).append(re.sub(r"\s+", " ", str(v)).strip())
                continue
            if field == "address":
                v = re.sub(r"\s*[\r\n]+\s*", ", ", str(v))
            o.setdefault(field, [])
            if v not in o[field]:
                o[field].append(v)
        for code, by_role in roles.items():
            # 13 role concepts have two English prefLabels: pick one deterministically.
            orgs[code]["roles"] = sorted(min(labels) for labels in by_role.values())
        for o in orgs.values():
            for k, v in list(o.items()):
                if isinstance(v, list) and k != "roles" and len(v) == 1:
                    o[k] = v[0]
        return {"organisations": list(orgs.values()), "truncated": a.truncated,
                "provenance": [a.provenance, b.provenance]}

    # ------------------------------------------------------------ RINF

    async def operational_points(self, text: str, country: str | None, on: str | None, limit: int) -> dict:
        d = on_date(on)
        t = text.strip()
        # A text shaped like an OP id ("DE000KK", "de000kk") is tried as one first; when no OP has that id,
        # it is a name ("PARIS", "Basel"), so the name search follows.
        matches = [f"?op era:opName ?nm . FILTER(CONTAINS(LCASE(STR(?nm)), {lit(t.lower())}))"]
        if re.fullmatch(r"[A-Za-z]{2}[A-Za-z0-9]{1,10}", t):
            matches.insert(0, f"FILTER(?uopid = {lit(t.upper())})")
        c = ""
        if country:
            if not re.fullmatch(r"[A-Za-z]{3}", country):
                return gap("bad_request", "country is an ISO 3166 alpha-3 code, e.g. FRA")
            c = f"?op era:inCountry <{COUNTRY}{country.upper()}> ."
        window = f"""OPTIONAL {{ ?op era:validity/time:hasBeginning/(time:inXSDDate|time:inXSDDateTimeStamp|time:inXSDDateTime) ?vb }}
  OPTIONAL {{ ?op era:validity/time:hasEnd/(time:inXSDDate|time:inXSDDateTimeStamp|time:inXSDDateTime) ?ve }}
  FILTER((!BOUND(?vb) || SUBSTR(STR(?vb), 1, 10) <= "{d}") && (!BOUND(?ve) || SUBSTR(STR(?ve), 1, 10) >= "{d}"))"""
        # Phase 1: the matching points in force, one row per uopid (Rules 3 and 4).
        tried = []
        for match in matches:
            phase1 = f"""SELECT ?uopid (SAMPLE(?op) AS ?point) WHERE {{ GRAPH ?g {{
  ?op a era:OperationalPoint ; era:uopid ?uopid . {match} {c}
  {window} }} }} GROUP BY ?uopid ORDER BY ?uopid LIMIT {limit + 1}"""
            try:
                a = await self.run("prod", "rinf-plus", phase1, limit)
            except EndpointError as e:
                return unreachable(e)
            tried.append(a.provenance)
            if a.rows:
                break
        if not a.rows:
            return gap("no_match", f"no operational point in force on {d} matches {t!r}"
                       + (" as an OP id or a name" if len(matches) > 1 else "")
                       + (f" in {country.upper()}" if country else ""), provenance=a.provenance)
        points = " ".join(ref(r["point"]) for r in a.rows)
        phase2 = f"""SELECT ?op ?g ?field ?v WHERE {{ VALUES ?op {{ {points} }} GRAPH ?g {{
  {{ ?op era:opName ?v BIND("name" AS ?field) }}
  UNION {{ ?op era:opType ?v BIND("type" AS ?field) }}
  UNION {{ ?op era:inCountry ?v BIND("country" AS ?field) }}
  UNION {{ ?op (era:infrastructureManager|era:primaryLocation/era:infrastructureManager)/(era:organisationCode|era:roleOf/era:organisationCode) ?v BIND("im_code" AS ?field) }}
  UNION {{ ?op era:netReference/geo:hasGeometry/geo:asWKT ?v BIND("wkt" AS ?field) }} }} }}"""
        try:
            b = await self.run("prod", "rinf-plus", phase2, 5000)
        except EndpointError as e:
            return unreachable(e)
        rows: dict[str, dict[str, Any]] = {r["point"]: {"uopid": r["uopid"], "iri": r["point"]} for r in a.rows}
        types, codes = set(), set()
        for r in b.rows:
            o, f, v = rows[r["op"]], r["field"], _value(r["v"])
            o.setdefault("dataset", [])
            if r.get("g") and r["g"] not in o["dataset"]:
                o["dataset"].append(r["g"])
            if f == "name":
                v = re.sub(r"\s{2,}", " ", str(v)).strip()  # some opNames are padded with runs of spaces
            o.setdefault(f, [])
            if v not in o[f]:
                o[f].append(v)
            if f == "type":
                types.add(v)
            if f == "im_code":
                codes.add(v)
        for o in rows.values():
            wkts = sorted(o.pop("wkt", []), key=lambda w: (not str(w).startswith("POINT"), str(w)))
            o["position"] = wkts[0] if wkts else None  # a POINT preferred; None reported, never dropped
            o["country"] = [str(x).rsplit("/", 1)[-1] for x in o.get("country", [])]
        labels, names, extra = await self._labels_and_names(types, codes)
        for o in rows.values():
            o["type"] = [labels.get(x, x) for x in o.get("type", [])]
            o["infrastructure_manager"] = [{"code": c, "name": names.get(c)} for c in o.pop("im_code", [])]
            for k in ("name", "dataset"):
                if len(o.get(k, [])) == 1:
                    o[k] = o[k][0]
            missing = [k for k in ("name", "type", "position", "infrastructure_manager") if not o.get(k)]
            if missing:
                o["not_published"] = missing  # a gap is an answer (design rule 4)
        return {"on": d, "operational_points": list(rows.values()), "truncated": a.truncated,
                "provenance": [*tried, b.provenance, *extra]}

    async def _labels_and_names(self, concepts: set[str], codes: set[str]):
        provenance = []
        labels, names = {}, {}
        jobs = []
        if concepts:
            vals = " ".join(ref(c) for c in sorted(concepts))
            jobs.append(("labels", self.run("prod", "rinf-plus", f"""SELECT ?c (MIN(STR(?l)) AS ?label) WHERE {{
  VALUES ?c {{ {vals} }} GRAPH <{RINF_SKOS}> {{ ?c skos:prefLabel ?l FILTER(LANGMATCHES(LANG(?l), "en")) }} }} GROUP BY ?c""", 1000)))
        if codes:
            vals = " ".join(lit(c) for c in sorted(codes))
            jobs.append(("names", self.run("prod", "OCR-KG", f"""SELECT ?code (MIN(STR(?n)) AS ?name) WHERE {{
  VALUES ?code {{ {vals} }} ?b era:organisationCode ?code ; foaf:name ?n }} GROUP BY ?code""", 1000)))
        results = await asyncio.gather(*(j for _, j in jobs), return_exceptions=True)
        for (kind, _), res in zip(jobs, results):
            if isinstance(res, EndpointError):
                provenance.append({"failed": kind, "reason": str(res)})
                continue
            if isinstance(res, Exception):
                raise res
            provenance.append(res.provenance)
            for r in res.rows:
                if kind == "labels":
                    labels[r["c"]] = r["label"]
                else:
                    names[r["code"]] = r["name"]
        return labels, names, provenance

    # ------------------------------------------------------------ ERATV (UAT)

    async def vehicle_types(self, text: str, member_state: str | None, limit: int) -> dict:
        t = text.strip()
        ms = ""
        if member_state:
            if not re.fullmatch(r"[A-Za-z]{3}", member_state):
                return gap("bad_request", "member_state is an ISO 3166 alpha-3 code, e.g. FRA")
            ms = f"""FILTER EXISTS {{ GRAPH ?g2 {{ ?case vpa:concerns ?vt .
      {{ ?case era:authorisingMemberState <{COUNTRY}{member_state.upper()}> }} UNION {{ ?case era:areaOfUse <{COUNTRY}{member_state.upper()}> }} }} }}"""
        phase1 = f"""SELECT DISTINCT ?vt WHERE {{ GRAPH ?g {{ ?vt a era:VehicleType .
  OPTIONAL {{ ?vt rdfs:label ?l }} OPTIONAL {{ ?vt era:alternativeTypeName ?alt }}
  FILTER(CONTAINS(LCASE(STR(?l)), {lit(t.lower())}) || CONTAINS(LCASE(STR(?alt)), {lit(t.lower())})
         || CONTAINS(STR(?vt), {lit(t)})) }} {ms} }} ORDER BY ?vt LIMIT {limit + 1}"""
        try:
            a = await self.run("uat", "ERATV-KG", phase1, limit)
        except EndpointError as e:
            return unreachable(e)
        if not a.rows:
            return gap("no_match", f"no vehicle type name or number matches {t!r}"
                       + (f" with an authorisation case in {member_state.upper()}" if member_state else ""),
                       notice="Answer from the UAT test environment, not production.", provenance=a.provenance)
        vts = " ".join(ref(r["vt"]) for r in a.rows)
        phase2 = f"""SELECT ?vt ?field ?v WHERE {{ VALUES ?vt {{ {vts} }}
  {{ GRAPH ?g {{ ?vt rdfs:label ?v }} BIND("name" AS ?field) }}
  UNION {{ GRAPH ?g {{ ?vt era:alternativeTypeName ?v }} BIND("alternative_name" AS ?field) }}
  UNION {{ GRAPH ?g {{ ?vt era:configDependentParameter ?v }} BIND("parameter_set" AS ?field) }}
  UNION {{ GRAPH ?g {{ ?case vpa:concerns ?vt ; era:authorisingMemberState ?v }} BIND("authorising_member_state" AS ?field) }}
  UNION {{ GRAPH ?g {{ ?case vpa:concerns ?vt ; era:areaOfUse ?v }} BIND("area_of_use" AS ?field) }} }}"""
        try:
            b = await self.run("uat", "ERATV-KG", phase2, 10000)
        except EndpointError as e:
            return unreachable(e)
        rows: dict[str, dict[str, Any]] = {r["vt"]: {"vehicle_type": r["vt"]} for r in a.rows}
        for r in b.rows:
            o, f, v = rows[r["vt"]], r["field"], _value(r["v"])
            if f in ("authorising_member_state", "area_of_use"):
                v = str(v).rsplit("/", 1)[-1]
            o.setdefault(f, [])
            if v not in o[f]:
                o[f].append(v)
        for o in rows.values():
            o["parameter_sets"] = len(o.pop("parameter_set", []))
            if len(o.get("name", [])) == 1:
                o["name"] = o["name"][0]
            for k in ("authorising_member_state", "area_of_use"):
                o[k] = sorted(o.get(k, []))
        return {"notice": "Answer from the UAT test environment, not production.",
                "vehicle_types": list(rows.values()), "truncated": a.truncated,
                "provenance": [a.provenance, b.provenance]}

    # ------------------------------------------------------------ registers

    async def registers(self, env: str | None, probe: bool) -> dict:
        s = self.client.settings
        regs = [r for r in s.registers if env is None or r.env == env.lower()]
        out = []
        for r in regs:
            item: dict[str, Any] = {"environment": r.env, "repository": r.repository, "title": r.title,
                                    "endpoint": s.endpoint(r), "access": "credentials" if r.closed else "anonymous"}
            if r.closed:
                try:
                    cred = s.credential(r)
                except auth.NotAuthorised:  # over HTTP, without a token that allows it: say nothing more
                    item["credentials"] = f"needs a bearer token with the scope {s.auth_scope!r}"
                except credentials.CredentialError as e:
                    item["credentials"] = f"misconfigured: {e}"
                else:
                    if cred:
                        item["credentials"] = f"configured ({cred.describe()['source']})"
                    elif s.transport != "stdio" and not s.allow_shared_credentials:
                        item["credentials"] = "off over HTTP (set ERA_AUTH_ISSUER, or ERA_ALLOW_SHARED_CREDENTIALS=1)"
                    else:
                        item["credentials"] = "not configured"
            out.append(item)
        if probe:
            async def ask(item):
                try:
                    a = await self.client.query(item["environment"], item["repository"], "ASK { ?s ?p ?o }")
                    item["probe"] = {"answers": True, "elapsed_s": a.provenance["elapsed_s"]}
                except EndpointError as e:
                    item["probe"] = {"answers": False, "reason": e.kind, "message": str(e)}
                except credentials.CredentialError as e:
                    item["probe"] = {"answers": False, "reason": "misconfigured", "message": str(e)}
            await asyncio.gather(*(ask(i) for i in out))
        return {"registers": out}
