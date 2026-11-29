#!/usr/bin/env python3
"""Measure the ETCS data in the RINF knowledge graph against ERA Ontology v4.0.0.

Everything is counted on what is in force on the given day (default: today): a track whose validity
window has not begun, or has ended, is left out. DB InfraGO publishes next year's copy of its tracks
ahead, so without this the German figures double.

Writes data/rinf-etcs-quality.json, which the slides read. Needs rdflib (pip install rdflib) for the vocabularies.

Usage: python3 etcs-review/scripts/measure_rinf_etcs.py [--day 2026-11-29] [--skos path/to/era-skos.ttl]
  --skos: the v4.0.0 era-skos.ttl, to check coded values against (downloaded from GitLab when omitted).
"""
import argparse, collections, datetime, json, pathlib, re, sys, time, urllib.parse, urllib.request

RINF = "https://graph.data.era.europa.eu/repositories/rinf-plus"
OCR = "https://graph.data.era.europa.eu/repositories/OCR-KG"
SKOS_V4 = ("https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology"
           "/-/raw/v4.0.0/era-skos.ttl")
ERA = "http://data.europa.eu/949/"
LEVELS = {"20": "Level 1", "30": "Level 2", "80": "Level 3", "50": "Level 0", "60": "NTC", "70": "Under construction"}
# Codes still in the data that v4.0.0 no longer defines. In the v3.1.0 vocabulary (era-skos-ETCSLevels.ttl) both were
# already owl:deprecated: 10 was "N" (no ETCS), 40 the former Level 3, replaced by 80.
RETIRED_LEVELS = {"10": "N (no ETCS), retired", "40": "Level 3 (old code), retired"}
INSTALLED = ("20", "30", "80")
# v4.0.0, era-sh:ETCSNon70ShapeSPARQLViolation: each of these is required of an ETCS with level 1, 2 or 3,
# unless the manager declares it era:notYetAvailable.
REQUIRED = """etcsBaseline etcsInfillLineAccess etcsInfill hasEtcsNationalPacket44 etcsNationalPacket44Function
hasETCSRestrictionsConditions etcsRestrictionsConditionsDoc trainIntegrityOnBoardRequired etcsSystemCompatibility
etcsMVersion etcsTransmitsTrackConditions etcsTransmittedTrackConditions etcsImplementsLevelCrossingProcedure
reasonsEtcsRadioBlockCenterReject dNvroll qNvemrrls vNvallowovtrp vNvsupovtrp dNvovtrp tNvovtrp dNvpotrp tNvcontact
mNvcontact mNvderun qNvdriverAdhes qNvsbtsmperm nationalValuesBrakeModel""".split()
NATIONAL_VALUES = {"dNvroll", "qNvemrrls", "vNvallowovtrp", "vNvsupovtrp", "dNvovtrp", "tNvovtrp", "dNvpotrp", "tNvcontact",
                   "mNvcontact", "mNvderun", "qNvdriverAdhes", "qNvsbtsmperm", "nationalValuesBrakeModel"}
CODED = {"etcsLevelType": "etcs-levels", "etcsBaseline": "etcs-baselines", "etcsMVersion": "etcs-m-versions",
         "etcsSystemCompatibility": "etcs-system-compatibilities", "etcsInfill": "etcs-infills"}
DEPRECATED = ["idPhoneErtmsRadioBlockCenter", "etcsSystemFunctionalitiesNextFiveYears", "etcsNationalPacket44",
              "etcsOptionalFunctions", "ertmsErrorCorrectionsOnBoard", "etcsErrorCorrectionsOnboard"]


def sparql(endpoint, query, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(endpoint, data=query.encode(), method="POST", headers={
                "Content-Type": "application/sparql-query", "Accept": "application/sparql-results+json"})
            t0 = time.time()
            with urllib.request.urlopen(req, timeout=300) as r:
                rows = json.load(r)["results"]["bindings"]
            print(f"  {len(rows):>6} rows  {time.time() - t0:5.1f} s", file=sys.stderr)
            return [{k: v["value"] for k, v in b.items()} for b in rows]
        except Exception as e:   # the endpoint has gone silent for minutes at times
            print(f"  retry {i + 1}: {e}", file=sys.stderr)
            time.sleep(10)
    raise SystemExit("rinf-plus did not answer")


def in_force(var, day):
    d = f'"{day}"^^<http://www.w3.org/2001/XMLSchema#date>'
    return (f"FILTER NOT EXISTS {{ ?{var} era:validity/time:hasBeginning/time:inXSDDate ?{var}B FILTER(?{var}B > {d}) }}\n"
            f"  FILTER NOT EXISTS {{ ?{var} era:validity/time:hasEnd/time:inXSDDate ?{var}E FILTER(?{var}E < {d}) }}")


PREFIX = "PREFIX era: <http://data.europa.eu/949/>\nPREFIX time: <http://www.w3.org/2006/time#>\nPREFIX skos: <http://www.w3.org/2004/02/skos/core#>\n"
local = lambda iri, sep="/": iri.rsplit(sep, 1)[-1]


def summarise(out):
    """The figures the slides quote, derived from the measurement (no further queries)."""
    lv, req, rd = out["totals"]["etcsByLevel"], out["totals"]["required"], out["readings"]
    nothing = lambda p: req[p]["installed"] - req[p]["present"] - req[p]["notYetAvailable"]
    code_n = lambda prop, code: sum(v["n"] for v in out["codedValues"].get(prop, []) if v["code"] == code)
    de = next((d for d in out["datasets"] if d["dataset"] == "0080"), None)
    retired_by = collections.Counter()
    for d in out["datasets"]:
        if d["etcsByLevel"].get("10"):
            retired_by[d["country"]] += d["etcsByLevel"]["10"]
    combos = [c for c in out["baselineByMVersion"] if c["baseline"] in ("00", "10", "20") and c["mVersion"] not in ("—",) and c["mVersion"] >= "20"]
    return {
        "etcsInForce": sum(lv.values()), "installed": rd["installed"], "level1": lv.get("20", 0), "level2": lv.get("30", 0), "level3": lv.get("80", 0),
        "level0": lv.get("50", 0), "ntc": lv.get("60", 0), "retiredN": lv.get("10", 0), "retiredOldLevel3": lv.get("40", 0),
        "retiredNByCountry": dict(retired_by.most_common()), "levelNotApplicable": lv.get("not applicable", 0),
        "levelNotYetAvailable": lv.get("not yet available", 0), "noLevel": lv.get("no level", 0),
        "block12to16Nothing": nothing("etcsTransmitsTrackConditions"),
        "block12to16NothingPct": round(100 * nothing("etcsTransmitsTrackConditions") / max(1, rd["installed"])),
        "nationalValuesPresent": req["dNvroll"]["present"], "nationalValuesNotYetAvailable": req["dNvroll"]["notYetAvailable"],
        "restrictionsDocPresent": req["etcsRestrictionsConditionsDoc"]["present"], "packet44FunctionPresent": req["etcsNationalPacket44Function"]["present"],
        "rbcs": sum(r["rbcs"] for r in out["radioBlockCentres"]), "rbcIdsAsString": sum(r["ids"] for r in out["radioBlockCentres"] if r["idType"] == "string"),
        "rbcReferrers": sum(r["referrers"] for r in out["radioBlockCentres"]), "rbcDatasets": [r["dataset"] for r in out["radioBlockCentres"]],
        "baselineN": code_n("etcsBaseline", "N"), "infillN": code_n("etcsInfill", "N"),
        "b2WithSystemVersion2": sum(c["n"] for c in combos),
        "de": {"etcs": sum(de["etcsByLevel"].values()), "level1": de["etcsByLevel"].get("20", 0), "level2": de["etcsByLevel"].get("30", 0),
               "levelNotApplicable": de["etcsByLevel"].get("not applicable", 0), "installed": de["readings"].get("installed", 0),
               "passConditional": de["readings"].get("conditional", 0), "tracksInForce": de["tracksInForce"], "tracksWithEtcs": de["tracksWithEtcs"]} if de else {},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--day", default=datetime.date.today().isoformat())
    ap.add_argument("--skos")
    ap.add_argument("--out", default=str(pathlib.Path(__file__).resolve().parent.parent / "data" / "rinf-etcs-quality.json"))
    ap.add_argument("--resummarise", action="store_true", help="recompute the summary of an existing --out file, without querying")
    a = ap.parse_args()
    if a.resummarise:
        out = json.loads(pathlib.Path(a.out).read_text())
        out["summary"] = summarise(out)
        pathlib.Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False))
        print(json.dumps(out["summary"], indent=1), file=sys.stderr)
        return
    day = a.day
    q = {}   # every query, kept in the output so each figure can be rerun

    print("datasets and countries", file=sys.stderr)
    q["graphs"] = PREFIX + """SELECT ?g ?c (COUNT(DISTINCT ?s) AS ?n) WHERE { GRAPH ?g { ?s a era:SectionOfLine ; era:inCountry ?ci } BIND(STRAFTER(STR(?ci), "/country/") AS ?c) } GROUP BY ?g ?c"""
    graph_country = {}
    for r in sorted(sparql(RINF, q["graphs"]), key=lambda r: -int(r["n"])):
        graph_country.setdefault(local(r["g"]), r["c"])
    codes = sorted(graph_country)
    q["im_names"] = ("PREFIX era: <http://data.europa.eu/949/>\nPREFIX foaf: <http://xmlns.com/foaf/0.1/>\n"
                     "SELECT ?code (SAMPLE(?n) AS ?name) WHERE { VALUES ?code { " + " ".join(f'"{c}"' for c in codes) +
                     " } ?o era:organisationCode ?code ; foaf:name ?n } GROUP BY ?code")
    im_name = {r["code"]: r["name"] for r in sparql(OCR, q["im_names"])}

    print("tracks in force, and their ETCS objects", file=sys.stderr)
    q["tracks"] = PREFIX + f"""SELECT ?g (COUNT(DISTINCT ?t) AS ?tracks) (COUNT(DISTINCT ?tE) AS ?withEtcs) WHERE {{
  GRAPH ?g {{ ?t a era:RunningTrack }}
  {in_force("t", day)}
  OPTIONAL {{ ?t era:etcs ?e BIND(?t AS ?tE) }}
}} GROUP BY ?g"""
    tracks = {local(r["g"]): (int(r["tracks"]), int(r["withEtcs"])) for r in sparql(RINF, q["tracks"])}

    q["levels"] = PREFIX + f"""SELECT ?g ?cat (COUNT(DISTINCT ?e) AS ?n) WHERE {{
  GRAPH ?g {{ ?t era:etcs ?e }}
  {in_force("t", day)}
  OPTIONAL {{ ?e era:etcsLevelType ?lv }}
  BIND(IF(BOUND(?lv), STRAFTER(STR(?lv), "etcs-levels/"),
       IF(EXISTS {{ ?e era:notApplicable era:etcsLevelType }}, "not applicable",
       IF(EXISTS {{ ?e era:notYetAvailable era:etcsLevelType }}, "not yet available", "no level"))) AS ?cat)
}} GROUP BY ?g ?cat"""
    levels = collections.defaultdict(dict)
    for r in sparql(RINF, q["levels"]):
        levels[local(r["g"])][r["cat"]] = int(r["n"])
    # totals over distinct objects: one ETCS object can sit in two datasets (SBB's and the Swiss path allocator's)
    q["levels_total"] = q["levels"].replace("SELECT ?g ?cat", "SELECT ?cat").replace("GROUP BY ?g ?cat", "GROUP BY ?cat")
    levels_total = {r["cat"]: int(r["n"]) for r in sparql(RINF, q["levels_total"])}

    q["types"] = PREFIX + f"""SELECT ?g ?type (COUNT(DISTINCT ?e) AS ?n) WHERE {{
  GRAPH ?g {{ ?t era:etcs ?e }}
  {in_force("t", day)}
  FILTER NOT EXISTS {{ ?e a era:ETCS }}
  OPTIONAL {{ ?e a ?ty }} BIND(COALESCE(STR(?ty), "untyped") AS ?type)
}} GROUP BY ?g ?type"""
    untyped = [{"dataset": local(r["g"]), "type": r["type"], "n": int(r["n"])} for r in sparql(RINF, q["types"])]

    print("the v4.0.0 rule: 27 parameters required of an installed ETCS", file=sys.stderr)
    q["required"] = PREFIX + f"""SELECT ?g ?p (COUNT(DISTINCT ?e) AS ?installed) (COUNT(DISTINCT ?eHas) AS ?present)
  (COUNT(DISTINCT ?eNya) AS ?notYetAvailable) (COUNT(DISTINCT ?eNa) AS ?notApplicable) WHERE {{
  VALUES ?p {{ {" ".join("era:" + p for p in REQUIRED)} }}
  GRAPH ?g {{ ?t era:etcs ?e }}
  {in_force("t", day)}
  ?e era:etcsLevelType ?lv FILTER(?lv IN ({", ".join(f"<{ERA}concepts/etcs-levels/{c}>" for c in INSTALLED)}))
  OPTIONAL {{ ?e ?p ?v BIND(?e AS ?eHas) }}
  OPTIONAL {{ ?e era:notYetAvailable ?p BIND(?e AS ?eNya) }}
  OPTIONAL {{ ?e era:notApplicable ?p BIND(?e AS ?eNa) }}
}} GROUP BY ?g ?p"""
    required = collections.defaultdict(dict)
    for r in sparql(RINF, q["required"]):
        required[local(r["g"])][local(r["p"])] = {k: int(r[k]) for k in ("installed", "present", "notYetAvailable", "notApplicable")}
    q["required_total"] = q["required"].replace("SELECT ?g ?p", "SELECT ?p").replace("GROUP BY ?g ?p", "GROUP BY ?p")
    required_total = {local(r["p"]): {k: int(r[k]) for k in ("installed", "present", "notYetAvailable", "notApplicable")}
                      for r in sparql(RINF, q["required_total"])}
    # an installed ETCS that passes the rule: every required parameter present or declared not yet available
    q["passing"] = PREFIX + f"""SELECT ?g (COUNT(?e) AS ?installed) (SUM(?pass) AS ?passing) WHERE {{
  {{ SELECT DISTINCT ?g ?e WHERE {{
    GRAPH ?g {{ ?t era:etcs ?e }}
    {in_force("t", day)}
    ?e era:etcsLevelType ?lv FILTER(?lv IN ({", ".join(f"<{ERA}concepts/etcs-levels/{c}>" for c in INSTALLED)})) }} }}
  # fails when some required parameter has neither a value nor era:notYetAvailable
  BIND(IF(EXISTS {{ VALUES ?p {{ {" ".join("era:" + p for p in REQUIRED)} }}
      FILTER NOT EXISTS {{ ?e ?p ?anyValue }} FILTER NOT EXISTS {{ ?e era:notYetAvailable ?p }} }}, 0, 1) AS ?pass)
}} GROUP BY ?g"""
    passing = {local(r["g"]): (int(r["installed"]), int(r["passing"])) for r in sparql(RINF, q["passing"])}

    # The rule as written asks for the restrictions document, the packet 44 function and the transmitted
    # track conditions of every installed ETCS, even where the matching yes/no parameter says no. Read
    # conditionally, each is asked only where its flag is true. The readings below count both ways, then
    # with era:notApplicable accepted as an answer, then without the 13 national values.
    CONDITIONAL = {"etcsRestrictionsConditionsDoc": "hasETCSRestrictionsConditions",
                   "etcsNationalPacket44Function": "hasEtcsNationalPacket44",
                   "etcsTransmittedTrackConditions": "etcsTransmitsTrackConditions"}
    def missing(props, accept_na):
        vals = " ".join("era:" + p for p in props)
        na = " FILTER NOT EXISTS { ?e era:notApplicable ?p }" if accept_na else ""
        return f"EXISTS {{ VALUES ?p {{ {vals} }} FILTER NOT EXISTS {{ ?e ?p ?x }} FILTER NOT EXISTS {{ ?e era:notYetAvailable ?p }}{na} }}"
    def cond_missing(accept_na):
        parts = []
        for dep, flag in CONDITIONAL.items():
            na = f" && NOT EXISTS {{ ?e era:notApplicable era:{dep} }}" if accept_na else ""
            parts.append(f"(EXISTS {{ ?e era:{flag} true }} && NOT EXISTS {{ ?e era:{dep} ?x }} && NOT EXISTS {{ ?e era:notYetAvailable era:{dep} }}{na})")
        return " || ".join(parts)
    plain = [p for p in REQUIRED if p not in CONDITIONAL]
    no_nv = [p for p in plain if p not in NATIONAL_VALUES]
    q["readings"] = PREFIX + f"""SELECT ?g (COUNT(?e) AS ?installed) (SUM(?a) AS ?asWritten) (SUM(?b) AS ?conditional) (SUM(?c) AS ?conditionalNotApplicableAccepted)
  (SUM(?d) AS ?conditionalWithoutNationalValues) (SUM(?f1) AS ?restrictionsYes) (SUM(?f2) AS ?packet44Yes) (SUM(?f3) AS ?transmitsTrackConditionsYes) WHERE {{
  {{ SELECT DISTINCT ?g ?e WHERE {{
    GRAPH ?g {{ ?t era:etcs ?e }}
    {in_force("t", day)}
    ?e era:etcsLevelType ?lv FILTER(?lv IN ({", ".join(f"<{ERA}concepts/etcs-levels/{c}>" for c in INSTALLED)})) }} }}
  BIND(IF({missing(REQUIRED, False)}, 0, 1) AS ?a)
  BIND(IF({missing(plain, False)} || {cond_missing(False)}, 0, 1) AS ?b)
  BIND(IF({missing(plain, True)} || {cond_missing(True)}, 0, 1) AS ?c)
  BIND(IF({missing(no_nv, True)} || {cond_missing(True)}, 0, 1) AS ?d)
  BIND(IF(EXISTS {{ ?e era:hasETCSRestrictionsConditions true }}, 1, 0) AS ?f1)
  BIND(IF(EXISTS {{ ?e era:hasEtcsNationalPacket44 true }}, 1, 0) AS ?f2)
  BIND(IF(EXISTS {{ ?e era:etcsTransmitsTrackConditions true }}, 1, 0) AS ?f3)
}} GROUP BY ?g"""
    readings_by = {local(r.pop("g")): {k: int(v) for k, v in r.items()} for r in sparql(RINF, q["readings"])}
    q["readings_total"] = q["readings"].replace("SELECT ?g (COUNT", "SELECT (COUNT").replace("SELECT DISTINCT ?g ?e", "SELECT DISTINCT ?e").replace("}} GROUP BY ?g", "}}")
    readings = {k: int(v) for k, v in sparql(RINF, q["readings_total"])[0].items()}

    print("coded values against the v4.0.0 vocabularies", file=sys.stderr)
    q["values"] = PREFIX + f"""SELECT ?g ?p ?v (COUNT(DISTINCT ?e) AS ?n) WHERE {{
  VALUES ?p {{ {" ".join("era:" + p for p in CODED)} }}
  GRAPH ?g {{ ?t era:etcs ?e }}
  {in_force("t", day)}
  ?e ?p ?v
}} GROUP BY ?g ?p ?v"""
    values = sparql(RINF, q["values"])
    import rdflib
    from rdflib.namespace import RDF, SKOS
    vocab = rdflib.Graph()
    vocab.parse(a.skos if a.skos else SKOS_V4, format="turtle")
    concepts = {str(c) for c in vocab.subjects(RDF.type, SKOS.Concept)}
    labels = {}
    for c, l in vocab.subject_objects(SKOS.prefLabel):
        if getattr(l, "language", None) in ("en", None):
            labels.setdefault(str(c), str(l))
    coded = collections.defaultdict(lambda: collections.defaultdict(lambda: {"n": 0, "datasets": collections.Counter()}))
    for r in values:
        p, v, n, g = local(r["p"]), r["v"], int(r["n"]), local(r["g"])
        coded[p][v]["n"] += n
        coded[p][v]["datasets"][g] += n
    coded_out = {}
    for p, vs in coded.items():
        coded_out[p] = sorted(({"value": v, "code": v.split(f"/{CODED[p]}/")[-1], "label": labels.get(v, ""),
                                "inScheme": v in concepts, "vehicleSide": "/eratv/" in v, "n": d["n"],
                                "datasets": dict(d["datasets"].most_common())} for v, d in vs.items()), key=lambda x: -x["n"])

    q["baseline_mversion"] = PREFIX + f"""SELECT ?b ?m (COUNT(DISTINCT ?e) AS ?n) WHERE {{
  GRAPH ?g {{ ?t era:etcs ?e }}
  {in_force("t", day)}
  ?e era:etcsLevelType ?lv FILTER(?lv IN ({", ".join(f"<{ERA}concepts/etcs-levels/{c}>" for c in INSTALLED)}))
  OPTIONAL {{ ?e era:etcsBaseline ?b0 }} OPTIONAL {{ ?e era:etcsMVersion ?m0 }}
  BIND(COALESCE(STRAFTER(STR(?b0), "etcs-baselines/"), "—") AS ?b) BIND(COALESCE(STRAFTER(STR(?m0), "etcs-m-versions/"), "—") AS ?m)
}} GROUP BY ?b ?m"""
    crosstab = [{"baseline": r["b"], "mVersion": r["m"], "n": int(r["n"])} for r in sparql(RINF, q["baseline_mversion"])]

    print("deprecated properties, radio block centres", file=sys.stderr)
    q["deprecated"] = PREFIX + f"""SELECT ?g ?p (COUNT(*) AS ?n) WHERE {{
  VALUES ?p {{ {" ".join("era:" + p for p in DEPRECATED)} }}
  GRAPH ?g {{ ?s ?p ?o }}
}} GROUP BY ?g ?p"""
    deprecated = [{"dataset": local(r["g"]), "property": local(r["p"]), "n": int(r["n"])} for r in sparql(RINF, q["deprecated"])]
    q["rbc"] = PREFIX + """SELECT ?g (COUNT(DISTINCT ?r) AS ?rbcs) (COUNT(DISTINCT ?id) AS ?ids) (SAMPLE(DATATYPE(?id)) AS ?idType)
  (COUNT(DISTINCT ?ph) AS ?phones) (COUNT(DISTINCT ?in) AS ?referrers) (SAMPLE(?inP) AS ?referredBy) WHERE {
  GRAPH ?g { ?r a era:RadioBlockCenter }
  OPTIONAL { ?r era:rbcID ?id } OPTIONAL { ?r era:rbcPhone ?ph }
  OPTIONAL { ?in ?inP ?r }
} GROUP BY ?g"""
    rbc = [{"dataset": local(r["g"]), "rbcs": int(r["rbcs"]), "ids": int(r["ids"]), "idType": local(r.get("idType", ""), "#"),
            "phones": int(r["phones"]), "referrers": int(r["referrers"]), "referredBy": r.get("referredBy", "")} for r in sparql(RINF, q["rbc"])]
    q["rbc_on_tracks"] = PREFIX + """SELECT ?p (COUNT(*) AS ?n) (SAMPLE(DATATYPE(?o)) AS ?type) WHERE {
  VALUES ?p { era:rbcID era:rbcPhone era:idPhoneErtmsRadioBlockCenter } ?s ?p ?o FILTER NOT EXISTS { ?s a era:RadioBlockCenter } } GROUP BY ?p"""
    rbc_elsewhere = [{"property": local(r["p"]), "n": int(r["n"]), "type": local(r.get("type", ""), "#")} for r in sparql(RINF, q["rbc_on_tracks"])]

    datasets = []
    for g in sorted(set(levels) | set(tracks), key=lambda g: -sum(levels.get(g, {}).values())):
        lv = levels.get(g, {})
        if not lv:
            continue
        t, te = tracks.get(g, (0, 0))
        inst, ok = passing.get(g, (0, 0))
        datasets.append({"dataset": g, "manager": im_name.get(g, ""), "country": graph_country.get(g, ""), "tracksInForce": t,
                         "tracksWithEtcs": te, "etcsByLevel": lv, "installed": inst, "passingV4": ok, "readings": readings_by.get(g, {}),
                         "required": required.get(g, {})})
    out = {"measured": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "inForceOn": day,
           "endpoint": RINF, "ontology": "ERA Ontology v4.0.0 (2026-11-23)", "levels": LEVELS, "retiredLevels": RETIRED_LEVELS, "required": REQUIRED,
           "nationalValues": sorted(NATIONAL_VALUES), "readings": readings, "conditional": CONDITIONAL,
           "totals": {"etcsByLevel": levels_total, "required": required_total}, "datasets": datasets, "notTypedEtcs": untyped, "codedValues": coded_out,
           "baselineByMVersion": crosstab, "deprecated": deprecated, "radioBlockCentres": rbc, "rbcPropertiesElsewhere": rbc_elsewhere,
           "queries": q}
    out["summary"] = summarise(out)
    pathlib.Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(f"wrote {a.out}: {len(datasets)} datasets; ETCS objects in force by level {levels_total}; readings {readings}", file=sys.stderr)


if __name__ == "__main__":
    main()
