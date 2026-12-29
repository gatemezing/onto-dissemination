"""The query rules as checks (design rule 1). Each finds a pattern that silently gives a wrong answer.

The rules come from the repository's era-graph skill, where each was measured on the live data.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from rdflib.namespace import RDF
from rdflib.plugins.sparql.parserutils import CompValue
from rdflib.term import Literal, URIRef, Variable

from era_mcp.readonly import NotReadOnly, _nodes, _parse, _strip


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
    Rule("R2", "Publishers differ",
         "Infrastructure managers publish in different ways: HRV and NOR name lines only in rdfs:label, LPS "
         "labels are language-tagged, HRV reaches points only from sections, several publish one direction of "
         "the part-whole link, and body URIs vary. A query written for one style returns nothing for another.",
         "2026-11-26"),
    Rule("R2b", "Some track parameters sit one hop out",
         "Contact line, ETCS, train detection and hot axle box parameters are on a sub-object of the track "
         "(era:contactLineSystem, era:etcs, era:trainDetectionSystem, era:tracksideHabd). Asked of the track "
         "itself they never bind, and every place shows no data.", "2026-12-29"),
    Rule("R2c", "Make code labels optional",
         "Codes retired from their scheme have no skos:prefLabel: a required …/skos:prefLabel path drops "
         "~54,600 statements without an error. OPTIONAL the label and fall back to the code.",
         "2026-09-28"),
    Rule("R3", "Validity is per place, never per line",
         "A line-wide MAX over validity beginnings keeps 2 of 702 French sections. Key the newest window on "
         "the place (stretch, uopid, track), or filter on a date.",
         "2026-10-20"),
    Rule("R4", "Places first, properties second",
         "One query for places, several track parameters and validity exceeds the endpoint's 120 s limit "
         "(HTTP 503). Resolve the places and validity first, then fetch properties with VALUES on their URIs, "
         "about 250 at a time.", "2026-08-23"),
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


ERA = "http://data.europa.eu/949/"
_NS = {
    "era": ERA,
    "rdf": str(RDF),
    "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
    "geo": "http://www.opengis.net/ont/geosparql#",
    "foaf": "http://xmlns.com/foaf/0.1/",
    "org": "http://www.w3.org/ns/org#",
}


def _e(*names: str) -> frozenset[URIRef]:
    return frozenset(URIRef(ERA + n) for n in names)


# R2b: properties whose rdfs:domain is a sub-object of the track. Read from ERA-Onto,
# graph http://data.europa.eu/949/graph/ontology, infer=false, on 2026-12-29 (deprecated ones included).
# Left out: maxCurrentStandstillPantograph, whose domain also has era:Siding. Ten of them were checked on
# rinf-plus the same day: no era:RunningTrack states one directly.
_HOPS: dict[str, frozenset[URIRef]] = {
    "contactLineSystem": _e(
        "conditionalRegenerativeBrake", "conditionsAppliedRegenerativeBraking", "contactLineSystemType",
        "currentLimitationRequired", "energySupplySystem", "energySupplySystemTSICompliant",
        "maxTrainCurrent", "maximumContactWireHeight", "minimumContactWireHeight", "umax2"),
    "etcs": _e(
        "dNvovtrp", "dNvpotrp", "dNvroll", "etcsBaseline", "etcsImplementsLevelCrossingProcedure",
        "etcsInfill", "etcsInfillLineAccess", "etcsLevelType", "etcsMVersion", "etcsNationalPacket44Function",
        "etcsRestrictionsConditionsDoc", "etcsSystemCompatibility", "etcsTransmitsTrackConditions",
        "etcsTransmittedTrackConditions", "hasETCSRestrictionsConditions", "hasEtcsNationalPacket44",
        "mNvcontact", "mNvderun", "nationalValuesBrakeModel", "qNvdriverAdhes", "qNvemrrls", "qNvsbtsmperm",
        "reasonsEtcsRadioBlockCenterReject", "tNvcontact", "tNvovtrp", "trainIntegrityOnBoardRequired",
        "vNvallowovtrp", "vNvsupovtrp"),
    "trainDetectionSystem": _e(
        "flangeLubeRules", "frenchTrainDetectionSystemLimitation", "frequencyBandsForDetection",
        "maxDistEndTrainFirstAxle", "maxImpedanceWheelset", "maxSandingOutput", "maximumInterferenceCurrent",
        "maximumInterferenceCurrentEvaluation", "minVehicleImpedance", "requiredSandingOverride",
        "tdsFrenchTrainDetectionSystemLimitation", "tdsMaximumMagneticField", "tdsMinAxleLoadVehicleCategory",
        "trainDetectionSystemSpecificCheck", "trainDetectionSystemSpecificCheckDocument",
        "trainDetectionSystemType", "tsiCompliantCompositeBrakeBlocks", "tsiCompliantFerromagneticWheel",
        "tsiCompliantMaxDistConsecutiveAxles", "tsiCompliantMaxImpedanceWheelset",
        "tsiCompliantMetalConstruction", "tsiCompliantMetalFreeSpace", "tsiCompliantRSTShuntImpedance",
        "tsiCompliantSandCharacteristics", "tsiCompliantSanding", "tsiCompliantShuntDevices"),
    "tracksideHabd": _e(
        "hotAxleBoxDetectorDirection", "hotAxleBoxDetectorGeneration", "hotAxleBoxDetectorIdentification",
        "hotAxleBoxDetectorLocation", "hotAxleBoxDetectorTSICompliant"),
}
_HOP_OF = {prop: URIRef(ERA + link) for link, props in _HOPS.items() for prop in props}
_LINKS = frozenset(_HOP_OF.values())
# of those, the ones era:CommonCharacteristicsSubset may state itself
_ON_SUBSET = frozenset(p for p, link in _HOP_OF.items() if link == URIRef(ERA + "etcs")
                       and str(p).removeprefix(ERA) not in (
                           "etcsBaseline", "etcsInfill", "etcsLevelType", "etcsMVersion", "etcsSystemCompatibility",
                           "etcsTransmitsTrackConditions", "etcsTransmittedTrackConditions",
                           "reasonsEtcsRadioBlockCenterReject"))

_TYPE = RDF.type
_LABEL = URIRef(_NS["rdfs"] + "label")
_PART_OF, _HAS_PART = URIRef(ERA + "isPartOf"), URIRef(ERA + "hasPart")
_SOL, _OP, _LPS = URIRef(ERA + "SectionOfLine"), URIRef(ERA + "OperationalPoint"), URIRef(ERA + "LinearPositioningSystem")
_TRACKS = _e("RunningTrack", "Track", "Siding")
_NAMES = frozenset({URIRef(_NS["foaf"] + "name"), URIRef(_NS["foaf"] + "nick"), URIRef(_NS["org"] + "hasSite")})
# predicates of a track that are not parameters, for R4
_STRUCTURE = frozenset({_TYPE, _LABEL, _PART_OF, _HAS_PART}) | _LINKS | _e(
    "validity", "trackId", "sidingId", "trackDirection", "netReference", "inCountry", "notYetAvailable",
    "notApplicable")


class _Query:
    """The parse tree of one query, with its triple patterns expanded to IRIs.

    A triple is (subject, path, object, service). A path is a list of alternatives, each a list of steps;
    a step is (frozenset of (iri, inverse), repeated). A variable predicate is kept as the Variable.
    """

    def __init__(self, tree):
        self.form = tree[1].name
        self.tree = tree
        self.prefixes = dict(_NS)
        for n in _nodes(tree[0]):
            if n.name == "PrefixDecl":
                self.prefixes[dict.get(n, "prefix") or ""] = str(dict.get(n, "iri"))
        inside = {}  # id of a TriplesBlock -> the SERVICE it is in
        for n in _nodes(tree):
            if n.name == "ServiceGraphPattern":
                for b in _nodes(dict.get(n, "graph")):
                    inside[id(b)] = str(self.term(dict.get(n, "term")))
        self.triples = []
        self.values: dict[Variable, set] = {}
        for n in _nodes(tree):
            if n.name == "TriplesBlock":
                self.triples += [(*t, inside.get(id(n))) for t in self.block(n)]
            elif n.name in ("InlineData", "ValuesClause", "InlineDataOneVar"):
                for var, terms in self.inline(n):
                    self.values.setdefault(var, set()).update(terms)

    def term(self, t):
        if isinstance(t, CompValue):
            if t.name == "pname":
                prefix, local = dict.get(t, "prefix") or "", dict.get(t, "localname") or ""
                ns = self.prefixes.get(prefix)
                return URIRef(ns + local) if ns is not None else URIRef(f"{prefix}:{local}")
            if t.name == "literal":
                datatype = dict.get(t, "datatype")
                return Literal(str(dict.get(t, "string")), lang=dict.get(t, "lang"),
                               datatype=self.term(datatype) if datatype is not None else None)
        return t

    def steps(self, path, inverse=False) -> frozenset:
        """Every (iri, inverse) a path element can follow."""
        if isinstance(path, CompValue):
            if path.name == "PathEltOrInverse":
                return self.steps(dict.get(path, "part"), not inverse)
            if path.name in ("PathAlternative", "PathSequence", "PathElt"):
                part = dict.get(path, "part")
                parts = [part] if isinstance(part, (CompValue, URIRef)) else part
                return frozenset().union(*(self.steps(x, inverse) for x in parts))
            if path.name != "pname":
                return frozenset()  # a negated property set
        return frozenset({(self.term(path), inverse)})

    def path(self, p):
        if isinstance(p, Variable):
            return p
        if not (isinstance(p, CompValue) and p.name == "PathAlternative"):
            return [[(frozenset({(self.term(p), False)}), False)]]
        return [[(self.steps(elt), "mod" in _inner(elt)) for elt in dict.get(seq, "part")]
                for seq in dict.get(p, "part")]

    def block(self, node):
        for flat in dict.get(node, "triples"):
            for i in range(0, len(flat) - 2, 3):
                yield self.term(flat[i]), self.path(flat[i + 1]), self.term(flat[i + 2])

    def inline(self, node):
        names, rows = dict.get(node, "var"), dict.get(node, "value")
        if names is None or rows is None:
            return
        if isinstance(names, Variable):
            names = [names]
        rows = [rows] if isinstance(rows, (CompValue, URIRef, Literal, str)) else list(rows)
        for i, var in enumerate(names):
            if len(names) == 1:
                yield var, [self.term(r) for r in rows]
            else:
                yield var, [self.term(r[i]) for r in rows]

    def pairs(self):
        """(subject, predicate IRI, object) of the plain one-step patterns, inverses turned round."""
        for s, p, o, _ in self.triples:
            if isinstance(p, list):
                for seq in p:
                    if len(seq) == 1 and not seq[0][1]:
                        for iri, inverse in seq[0][0]:
                            yield (o, iri, s) if inverse else (s, iri, o)

    def used(self) -> set:
        """Every predicate IRI, wherever it is in a path."""
        return {iri for _, p, _, _ in self.triples if isinstance(p, list)
                for seq in p for step, _ in seq for iri, _ in step}

    def typed(self, *classes) -> set:
        wanted = set(classes)
        return {s for s, p, o in self.pairs()
                if p == _TYPE and (o in wanted or (isinstance(o, Variable) and self.values.get(o, set()) & wanted))}


def _inner(elt) -> CompValue:
    """The PathElt of a path step, which holds its * + ? modifier."""
    return dict.get(elt, "part") if elt.name == "PathEltOrInverse" else elt


def _expr(e):
    """An expression without the single-child wrappers of the grammar."""
    while isinstance(e, CompValue) and e.name not in ("literal", "pname") and set(e.keys()) == {"expr"}:
        e = dict.get(e, "expr")
    return e


def _compared(q: _Query):
    """(variable, constant) for every ?v = constant, ?v IN (…) and VALUES ?v."""
    for var, terms in q.values.items():
        for t in terms:
            yield var, t
    for n in _nodes(q.tree):
        if n.name == "RelationalExpression" and dict.get(n, "op") in ("=", "IN"):
            a, b = _expr(dict.get(n, "expr")), dict.get(n, "other")
            others = list(b) if isinstance(b, (list, tuple)) or type(b).__name__ == "ParseResults" else [b]
            for other in others:
                x, y = a, _expr(other)
                if isinstance(y, Variable):
                    x, y = y, x
                if isinstance(x, Variable):
                    yield x, q.term(y)


def _plain(t) -> bool:
    return isinstance(t, Literal) and not t.language and t.datatype in (None, URIRef("http://www.w3.org/2001/XMLSchema#string"))


def _pinned(q: _Query) -> bool:
    """Whether the query names one country, one dataset graph or one line."""
    for n in _nodes(q.tree):
        if n.name == "GraphGraphPattern" and re.search(r"/graph/\d{4}$", str(q.term(dict.get(n, "term")))):
            return True
    for s, p, o in q.pairs():
        if p == URIRef(ERA + "inCountry") or p == URIRef(ERA + "lineNationalId"):
            if isinstance(o, URIRef) or len(q.values.get(o, ())) == 1:
                return True
        if p == URIRef(ERA + "lineId") and (isinstance(o, Literal) or len(q.values.get(o, ())) == 1):
            return True
    return False


def _publishers(q: _Query) -> list[str]:
    """R2. Geometry, the fifth thing that differs, is the GEO rule."""
    found = []
    used = q.used()
    pairs = list(q.pairs())

    lps = q.typed(_LPS)
    lps |= {s for s, p, _ in pairs if p == URIRef(ERA + "lineId")}
    lps |= {o for _, p, o in pairs if p == URIRef(ERA + "hasLRS")}
    labels = [o for s, p, o in pairs if p == _LABEL and s in lps]
    compared = list(_compared(q))
    if any(_plain(o) for o in labels) or any(v in labels and _plain(t) for v, t in compared):
        found.append("an rdfs:label of a linear positioning system is matched as a plain literal: the labels "
                     "are language-tagged (\"…\"@en), so it never matches")

    countries = {URIRef(f"http://publications.europa.eu/resource/authority/country/{c}") for c in ("HRV", "NOR")}
    named = {o for _, p, o in pairs if p == URIRef(ERA + "inCountry")}
    if URIRef(ERA + "lineId") in used and _LABEL not in used and (
            named & countries or any(v in named and t in countries for v, t in compared)):
        found.append("era:lineId for HRV or NOR: their lines are identified only in the English rdfs:label")

    if (URIRef(ERA + "hasLRS") in used and URIRef(ERA + "lineId") in used
            and not used & _e("opStart", "opEnd")):
        found.append("points are reached from a line by era:hasLRS only: also follow the sections' era:opStart "
                     "and era:opEnd (HRV has no other way, and French lines gain points)")

    directions = used & {_PART_OF, _HAS_PART}
    if len(directions) == 1 and q.form != "AskQuery" and not _pinned(q):
        sections = q.typed(_SOL) | {s for s, p, _ in pairs if p in _e("opStart", "opEnd")}
        for s, p, o in pairs:
            whole, part = (o, s) if p == _PART_OF else (s, o)
            if p in directions and whole in sections and not (
                    isinstance(whole, URIRef) or whole in q.values or part in q.values):
                other = "era:hasPart" if p == _PART_OF else "era:isPartOf"
                found.append(f"sections and tracks are joined by one direction only, across countries: some "
                             f"managers publish only {other}. Probe the direction for each country")
                break

    if any(service in ("repository:OCR-KG", "repository:rinf-plus") for *_, service in q.triples):
        inside = {t for s, _, o, service in q.triples if service for t in (s, o) if isinstance(t, Variable)}
        outside = {t for s, _, o, service in q.triples if not service for t in (s, o) if isinstance(t, Variable)}
        bodies = {s for s, p, _ in pairs if p in _NAMES}
        if inside & outside & bodies:
            found.append("rinf-plus and OCR-KG are joined on the body URI, which some managers mint differently: "
                         "join on era:organisationCode")
    return found


def _one_hop_out(q: _Query) -> list[str]:
    """R2b: a property of a sub-object asked of the track itself."""
    subsets = q.typed(URIRef(ERA + "CommonCharacteristicsSubset"))
    tracks = q.typed(*_TRACKS)
    sub_objects = set()
    for s, p, o in q.pairs():
        if p in _e("trackId", "sidingId", "trackDirection", "isPartOf"):
            tracks.add(s)
        if p == _HAS_PART:
            tracks.add(o)
    for s, p, o, _ in q.triples:
        if isinstance(p, list):
            for seq in p:
                if {iri for step, _ in seq for iri, _ in step} & _LINKS:
                    sub_objects.add(o)
    tracks -= sub_objects

    wrong, reached = set(), set()
    for s, p, _, _ in q.triples:
        if isinstance(p, Variable):
            if s in tracks and not q.used() & _LINKS:
                wrong |= {t for t in q.values.get(p, ()) if t in _HOP_OF}
            continue
        for seq in p:
            on_track, hopped = s in tracks, False
            for step, _ in seq:
                for iri, inverse in step:
                    if iri in _HOP_OF and not inverse:
                        if hopped:
                            reached.add(iri)
                        elif on_track and not (s in subsets and iri in _ON_SUBSET):
                            wrong.add(iri)
                hopped = bool({i for i, _ in step} & _LINKS)
                on_track = any((i == _HAS_PART and not inv) or (i == _PART_OF and inv) for i, inv in step)
    # the same property also read after its hop is a deliberate union of both
    for s, p, _, _ in q.triples:
        if s in sub_objects and isinstance(p, list):
            reached |= {i for seq in p for step, _ in seq[:1] for i, _ in step}
    return [f"era:{str(prop).removeprefix(ERA)} is asked of the track: it is on a sub-object, reached by "
            f"era:{str(_HOP_OF[prop]).removeprefix(ERA)}" for prop in sorted(wrong - reached)]


def _two_phases(q: _Query) -> str | None:
    """R4: unpinned places, two or more track parameters and validity, all in one query."""
    if q.form not in ("SelectQuery", "ConstructQuery") or URIRef(ERA + "validity") not in q.used():
        return None
    places = {s for s in q.typed(_SOL, _OP) if isinstance(s, Variable) and s not in q.values}
    parts = set()
    for s, p, o, _ in q.triples:
        if isinstance(p, list):
            for seq in p:
                if len(seq) == 1:
                    for iri, inverse in seq[0][0]:
                        whole, part = (o, s) if (iri == _PART_OF) != inverse else (s, o)
                        if iri in (_PART_OF, _HAS_PART) and whole in places and part not in q.values:
                            parts.add(part)
    holders = parts | {o for s, p, o in q.pairs() if s in parts and p in _LINKS}
    parameters = set()
    for s, p, _, _ in q.triples:
        if s not in holders:
            continue
        if isinstance(p, Variable):
            parameters |= set(q.values.get(p, ()))
        else:
            for seq in p:
                steps = [iri for step, _ in seq for iri, _ in step if iri not in _LINKS]
                if steps and steps[0] not in _STRUCTURE:
                    parameters.add(steps[0])
    if len(parameters) < 2:
        return None
    return (f"places, {len(parameters)} track parameters and validity in one query: resolve the places first, "
            "then fetch the parameters with VALUES on their URIs")


def _unbound_scan(q: _Query) -> str | None:
    """R5: the first ?s ?p ?o whose ?p nothing has bound before it.

    VALUES and subqueries bind for their whole group, wherever they stand; a triple pattern or a BIND only
    for what follows it. OPTIONAL, MINUS and EXISTS bind nothing outside themselves.
    """
    hit: list[str] = []

    def projected(sub) -> set:
        projection = dict.get(sub, "projection")
        if projection is None:  # SELECT *
            return {t for t in _variables(sub)}
        return {dict.get(v, "var") or dict.get(v, "evar") for v in projection}

    def walk(node, bound: set) -> set:
        """The variables bound after node, given those bound before it."""
        if isinstance(node, CompValue):
            name = node.name
            if name == "TriplesBlock":
                for s, p, o in q.block(node):
                    if (not hit and isinstance(p, Variable) and isinstance(s, Variable)
                            and isinstance(o, Variable) and p not in bound):
                        hit.append(f"the pattern ?{s} ?{p} ?{o} has an unbound predicate ?{p}")
                    bound = bound | {t for t in (s, p, o) if isinstance(t, Variable)}
                return bound
            if name in ("InlineData", "ValuesClause", "InlineDataOneVar"):
                return bound | {var for var, _ in q.inline(node)}
            if name == "Bind":
                walk(dict.get(node, "expr"), bound)
                return bound | {dict.get(node, "var")}
            if name in ("OptionalGraphPattern", "Builtin_EXISTS", "Builtin_NOTEXISTS"):
                walk(dict.get(node, "graph"), bound)
                return bound
            if name == "MinusGraphPattern":
                walk(dict.get(node, "graph"), set())
                return bound
            if name == "GroupOrUnionGraphPattern":
                out = bound
                for branch in dict.get(node, "graph"):
                    out = out | walk(branch, bound)
                return out
            if name == "SubSelect" or name.endswith("Query"):
                first = set() if name == "SubSelect" else bound
                if dict.get(node, "valuesClause") is not None:
                    first = walk(dict.get(node, "valuesClause"), first)
                after = walk(dict.get(node, "where"), first)
                for key in ("having", "projection"):  # they see what the pattern binds
                    walk(dict.get(node, key), after)
                return bound | projected(node)
            if "part" in node and name.endswith(("GroupGraphPatternSub", "Patten")):
                parts = list(dict.get(node, "part"))
                for part in parts:  # VALUES and subqueries first: the group is joined with them
                    if part.name == "InlineData":
                        bound = walk(part, bound)
                    elif part.name == "GroupOrUnionGraphPattern":
                        branches = dict.get(part, "graph")
                        if len(branches) == 1 and branches[0].name == "SubSelect":
                            bound = bound | projected(branches[0])
                filters = [p for p in parts if p.name == "Filter"]
                for part in parts:
                    if part.name != "Filter":
                        bound = walk(part, bound)
                for part in filters:  # a filter sees the whole group
                    walk(part, bound)
                return bound
            for value in dict.values(node):
                bound = walk(value, bound)
            return bound
        if isinstance(node, (list, tuple)) or type(node).__name__ == "ParseResults":
            for value in node:
                bound = walk(value, bound)
        return bound

    walk(q.tree[1], set())
    return hit[0] if hit else None


def _variables(node):
    """Every variable in the patterns under node."""
    stack = [node]
    while stack:
        n = stack.pop()
        if isinstance(n, Variable):
            yield n
        elif isinstance(n, CompValue):
            stack.extend(dict.values(n))
        elif isinstance(n, (list, tuple)) or type(n).__name__ == "ParseResults":
            stack.extend(n)


def _from_tree(query: str) -> list[tuple[str, str]]:
    """The rules read from the parse tree. None for a text the parser refuses."""
    try:
        q = _Query(_parse(query))
    except NotReadOnly:
        return []
    found = [("R2", text) for text in _publishers(q)]
    found += [("R2b", text) for text in _one_hop_out(q)]
    two = _two_phases(q)
    scan = _unbound_scan(q)
    return found + ([("R4", two)] if two else []) + ([("R5", scan)] if scan else [])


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
    found += _from_tree(query)
    if re.search(r"GRAPH\s*<[^>]*graph/eradis>\s*\{", q) and re.search(r"foaf:name|org:hasSite|locn:", q):
        found.append(("ERADIS", "organisation names are not in graph/eradis: pin only the declaration"))
    return [{"rule": rid, "title": BY_ID[rid].title, "finding": text, "why": BY_ID[rid].why} for rid, text in found]
