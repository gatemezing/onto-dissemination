"""RINF places: find_places and describe_place.

One row per real-world thing, in force on a date. The identity keys, measured on rinf-plus on 2026-12-29:

| Type | Key | Why |
|---|---|---|
| operational point | `era:uopid` | DB InfraGO republishes each point yearly: one uopid, two resources |
| section of line | (line LPS, start `era:uopid`, end `era:uopid`) | (start, end) alone merges parallel lines (FRA 13,540 -> 13,473); the triple equals ERA's own `era:canonicalURI` where it is published (it is not, in 8 countries) |
| tunnel | (country, `era:tunnelIdentification`) | one tunnel resource per track; "Gotthardtunnel" is a 318 m DEU tunnel and a 15 km CHE one |
| primary location | `era:primaryLocationCode` | the code carries its country; Lithuania mints up to 156 resources per code |
| line | (country, `era:lineId`, else the `@en` label) | Croatia and Norway publish no `era:lineId`; Czechia mints one LPS per section (95 for one line id) |

Validity (Rule 3): each resource is in force on a date when its window holds the date; resources with no window
are kept. The window is read per resource, never per line. Keys with no resource in force are reported apart.
Queries run in two phases (Rule 4): phase 1 finds the keys and one resource per key, phase 2 reads the fields of
those resources, pinned with VALUES and chunked by 250. Labels and names come from separate VALUES-bounded
queries (Rule 5).
"""
from __future__ import annotations

import asyncio
import re
import unicodedata
from typing import Any

from era_mcp.sparql import Answer, EndpointError
from era_mcp.tools import COUNTRY, ERA, ONTOLOGY, Tools, _value, gap, lit, on_date, ref, unreachable

TYPES = ("operational_point", "section", "tunnel", "primary_location", "line")
ALIASES = {
    "op": "operational_point", "operational point": "operational_point", "operationalpoint": "operational_point",
    "station": "operational_point", "point": "operational_point",
    "sol": "section", "section of line": "section", "sectionofline": "section", "section": "section",
    "tunnel": "tunnel", "pl": "primary_location", "primary location": "primary_location",
    "primarylocation": "primary_location", "line": "line", "lps": "line", "national line": "line",
    "linear positioning system": "line",
}
CHUNK = 250  # VALUES per phase-2 query (design rule 7)
IN_FLIGHT = 2  # phase-2 chunks in flight per call: gentler than the client's cap
WKT_FIND = 2000  # longest WKT returned whole by find_places; Austrian sections reach 302,588 characters
WKT_DESCRIBE = 20000
TIME = "(time:inXSDDate|time:inXSDDateTimeStamp|time:inXSDDateTime)"
HOPS = ("contactLineSystem", "etcs", "trainDetectionSystem", "tracksideHabd")  # Rule 2b sub-objects

# Identifier prefixes (uopid, primary location code) for places with no era:inCountry: Croatia's 582
# points, LIE and LTU primary locations. "EU" border points have none: their dataset graph decides.
ISO2 = {"AUT": "AT", "BEL": "BE", "BGR": "BG", "CHE": "CH", "CZE": "CZ", "DEU": "DE", "DNK": "DK", "ESP": "ES",
        "EST": "EE", "FIN": "FI", "FRA": "FR", "GRC": "GR", "HRV": "HR", "HUN": "HU", "IRL": "IE", "ITA": "IT",
        "LIE": "LI", "LTU": "LT", "LUX": "LU", "LVA": "LV", "NLD": "NL", "NOR": "NO", "POL": "PL", "PRT": "PT",
        "ROU": "RO", "SVK": "SK", "SVN": "SI", "SWE": "SE"}
ISO3 = {v: k for k, v in ISO2.items()}

# Structural predicates: shown in their own fields, not as parameters.
STRUCTURAL = {f"{ERA}{p}" for p in ("validity", "netReference", "hasPart", "isPartOf", "canonicalURI",
                                    "notApplicable", "notYetAvailable")} | {
    "http://www.w3.org/1999/02/22-rdf-syntax-ns#type", "http://www.w3.org/2000/01/rdf-schema#label"}


# ------------------------------------------------------------ names, accents ignored

_SPECIAL = {"ø": "o", "ł": "l", "đ": "d", "ð": "d", "ı": "i", "ħ": "h", "ŧ": "t", "ß": "ss", "æ": "ae",
            "œ": "oe", "þ": "th", "ŀ": "l"}


def fold(text: str) -> str:
    """Lower case, accents dropped: "Köln" -> "koln", "Łódź" -> "lodz", "Straße" -> "strasse"."""
    out = []
    for ch in unicodedata.normalize("NFKD", text.lower()):
        if unicodedata.combining(ch):
            continue
        out.append(_SPECIAL.get(ch, ch))
    return "".join(out)


def _letter_classes() -> dict[str, str]:
    variants: dict[str, set[str]] = {c: {c, c.upper()} for c in "abcdefghijklmnopqrstuvwxyz"}
    # Latin-1 and Latin Extended-A, plus Romanian's comma-below letters: every accented letter of the
    # European rail names in RINF, and a short enough class to keep the query readable.
    for cp in list(range(0xC0, 0x180)) + list(range(0x218, 0x21C)):
        ch = chr(cp)
        base = fold(ch)
        if len(base) == 1 and base in variants:
            variants[base].update({ch, ch.lower(), ch.upper()})
    return {k: "[" + "".join(sorted(c for c in v if len(c) == 1)) + "]" for k, v in variants.items()}


CLASSES = _letter_classes()
# German transliterations: "Koeln" finds Köln, "Zuerich" Zürich, "Strasse" Straße.
DIGRAPHS = {"ae": "äÄæÆ", "oe": "öÖøØœŒ", "ue": "üÜ", "ss": "ß"}
SEPARATOR = r"[^\p{L}\p{N}]+"


def name_pattern(text: str) -> str:
    """A regular expression (Java/XPath flavour) that finds `text` in a name whatever its accents.

    GraphDB's autocomplete and full-text indexes do not fold accents ("Koln" finds nothing, measured
    2026-12-29), so the user's text is folded here and each letter becomes the class of its accented forms:
    "KOLN" -> k[oòóôõöøō…]l[nñńņň…]. Runs of spaces and punctuation match any run of them.
    """
    t = fold(text.strip())[:100]
    t = re.sub(r"^[\W_]+|[\W_]+$", "", t)
    out, i = [], 0
    while i < len(t):
        pair = t[i:i + 2]
        if pair in DIGRAPHS:
            out.append(f"(?:{CLASSES[pair[0]]}{CLASSES[pair[1]]}|[{DIGRAPHS[pair]}])")
            i += 2
            continue
        ch = t[i]
        if ch in CLASSES:
            out.append(CLASSES[ch])
        elif ch.isalnum():
            out.append(re.escape(ch))
        else:
            if out and out[-1] == SEPARATOR:
                i += 1
                continue
            out.append(SEPARATOR)
        i += 1
    return "".join(out)


def regex(var: str, text: str) -> str:
    return f'REGEX(STR({var}), {lit(name_pattern(text))}, "i")'


# ------------------------------------------------------------ positions

_NUM = r"[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?"  # CZE and LTU sign every coordinate: POINT (+14.36 49.19)
_PAIR = re.compile(rf"({_NUM})\s+({_NUM})")
TRUNC = "#TRUNC#"


def wkt_value(var: str, cap: int) -> str:
    """A SPARQL expression: the WKT when it is at most `cap` characters, else its length, head and tail."""
    w = f"STR({var})"
    return (f"IF(STRLEN({w}) <= {cap}, {w}, CONCAT(\"{TRUNC}\", STR(STRLEN({w})), \"{TRUNC}\", "
            f"SUBSTR({w}, 1, 120), \"{TRUNC}\", SUBSTR({w}, STRLEN({w}) - 119)))")


def position(wkts: list[str]) -> dict[str, Any] | None:
    """One position from the WKTs of a place: a POINT preferred, then the shortest; signed coordinates read."""
    if not wkts:
        return None
    parsed = []
    for w in wkts:
        w = str(w)
        if w.startswith(TRUNC):
            _, chars, head, tail = w.split(TRUNC, 3)
            parsed.append({"wkt": None, "chars": int(chars), "head": head, "tail": tail})
        else:
            parsed.append({"wkt": w, "chars": len(w), "head": w, "tail": w})
    parsed.sort(key=lambda p: (not _kind(p["head"]).startswith("POINT"), p["chars"], p["head"]))
    p = parsed[0]
    kind = _kind(p["head"])
    out: dict[str, Any] = {"wkt": p["wkt"], "geometry": kind}
    first = _PAIR.search(p["head"].split("(", 1)[-1]) if "(" in p["head"] else None
    last = None
    for last in _PAIR.finditer(p["tail"]):
        pass
    if kind == "POINT" and first:
        out["lon"], out["lat"] = float(first.group(1)), float(first.group(2))
    else:
        if first:
            out["first"] = [float(first.group(1)), float(first.group(2))]
        if last:
            out["last"] = [float(last.group(1)), float(last.group(2))]
    if p["wkt"] is None:
        out["chars"] = p["chars"]
        out["note"] = f"WKT of {p['chars']} characters not returned; first and last vertices given"
    if len(wkts) > 1:
        out["geometries"] = len(wkts)
    return out


def _kind(head: str) -> str:
    m = re.match(r"\s*(?:<[^>]*>\s*)?([A-Za-z]+)", head)
    return m.group(1).upper() if m else "UNKNOWN"


# ------------------------------------------------------------ validity on a date

def window(d: str, r: str = "?r") -> tuple[str, str]:
    """The validity of resource `r` on day d: OPTIONALs (inside the GRAPH) and BINDs (after it).

    ?in is the resource when it is in force on d or undated, ?gin its graph; ?ended and ?future the ones left out.
    Each comparison is guarded with BOUND(), so an open-ended window is never an error (Rule 3).
    """
    opt = (f"OPTIONAL {{ {r} era:validity/time:hasBeginning/{TIME} ?vb }}\n"
           f"    OPTIONAL {{ {r} era:validity/time:hasEnd/{TIME} ?ve }}")
    binds = (f'BIND(BOUND(?vb) && SUBSTR(STR(?vb), 1, 10) > "{d}" AS ?isFuture)\n'
             f'  BIND(BOUND(?ve) && SUBSTR(STR(?ve), 1, 10) < "{d}" AS ?isEnded)\n'
             f"  BIND(IF(?isFuture || ?isEnded, ?unbound, STR({r})) AS ?in)\n"
             "  BIND(IF(?isFuture || ?isEnded, ?unbound, STR(?g)) AS ?gin)\n"
             f"  BIND(IF(?isEnded, STR({r}), ?unbound) AS ?ended) BIND(IF(?isFuture, STR({r}), ?unbound) AS ?future)")
    return opt, binds


COUNTS = ("(MIN(?in) AS ?res) (COUNT(DISTINCT ?in) AS ?nIn) (COUNT(DISTINCT ?ended) AS ?nEnded) "
          "(COUNT(DISTINCT ?future) AS ?nFuture) (MIN(STR(?r)) AS ?any) "
          '(GROUP_CONCAT(DISTINCT ?gin; separator=" ") AS ?graphs)')


def normalise_type(t: str | None) -> str | None:
    if t is None or not str(t).strip():
        return None
    k = re.sub(r"[_\-]+", " ", str(t).strip().lower())
    if k.replace(" ", "_") in TYPES:
        return k.replace(" ", "_")
    k2 = k.rstrip("s") if k.endswith("s") and k.rstrip("s") in ALIASES else k
    if k2 in ALIASES:
        return ALIASES[k2]
    raise ValueError(f"type is one of {', '.join(TYPES)}, not {t!r}")


def country_code(country: str | None) -> str | None:
    if not country:
        return None
    if not re.fullmatch(r"[A-Za-z]{3}", country.strip()):
        raise ValueError("country is an ISO 3166 alpha-3 code, e.g. FRA")
    return country.strip().upper()


def _ident(text: str) -> bool:
    """Shaped like an OP id or a primary location code: two letters, then letters or digits."""
    return bool(re.fullmatch(r"[A-Za-z]{2}[A-Za-z0-9]{1,10}", text))


def _short(iri: str) -> str:
    return str(iri).rsplit("/", 1)[-1]


# ------------------------------------------------------------ phase 1, per type

class Matcher:
    """One way of matching the text for one type: a label (for the answer) and the SPARQL it adds."""

    def __init__(self, how: str, clause: str = "", pre: str = "", order: str = ""):
        self.how, self.clause, self.pre, self.order = how, clause, pre, order


def _line_lps(t: str) -> str:
    """The LPS resources whose line identifier is `t`: era:lineId, or for publishers with none (HRV, NOR) the
    identifier as a whole token of the @en label ("M604" in "NationalRailwayLine_M604")."""
    token = r"(^|[^\p{L}\p{N}])" + re.escape(t) + r"([^\p{L}\p{N}]|$)"
    return f"""{{ SELECT DISTINCT ?lps WHERE {{
    {{ ?lps era:lineId ?lid FILTER(LCASE(STR(?lid)) = {lit(t.lower())}) }}
    UNION {{ ?lps a era:LinearPositioningSystem ; rdfs:label ?ll FILTER(LANGMATCHES(LANG(?ll), "en"))
            FILTER NOT EXISTS {{ ?lps era:lineId ?any0 }} FILTER(REGEX(STR(?ll), {lit(token)}, "i")) }} }} }}"""


def country_filter(c3: str | None, graphs: list[str], prefix_of: str | None = None, direct: str = "?c0") -> str:
    """In one country: era:inCountry, else the 2-letter prefix of the identifier (uopid, primary location code),
    else the dataset graph's country. Croatia's 582 points and many tunnels carry no era:inCountry (2026-12-29)."""
    if not c3:
        return ""
    C = f"<{COUNTRY}{c3}>"
    fallback = []
    if prefix_of:
        p2 = f"UCASE(SUBSTR(STR({prefix_of}), 1, 2))"
        known = ", ".join(f'"{x}"' for x in sorted(ISO3))
        if c3 in ISO2:
            fallback.append(f'{p2} = "{ISO2[c3]}"')
        if graphs:
            fallback.append(f"(!({p2} IN ({known})) && ?g IN ({', '.join(ref(g) for g in graphs)}))")
    elif graphs:
        fallback.append(f"?g IN ({', '.join(ref(g) for g in graphs)})")
    if not fallback:
        return f"FILTER({direct} = {C})"
    return f"FILTER({direct} = {C} || (!BOUND({direct}) && ({' || '.join(fallback)})))"


def phase1(kind: str, text: str, c3: str | None, d: str, limit: int,
           graphs: list[str] | None = None) -> list[tuple[Matcher, str]]:
    """The phase-1 queries for one type, in the order they are tried: the first that finds something wins.

    graphs: the dataset graphs whose country is c3, for resources that say nothing else of their country."""
    t = text.strip()
    opt, binds = window(d)
    graphs = graphs or []
    out: list[tuple[Matcher, str]] = []
    if kind == "operational_point":
        ms = []
        if t and _ident(t):
            ms.append(Matcher("uopid", f"FILTER(?uopid = {lit(t.upper())})"))
        if t:
            ms.append(Matcher("name", f"?r era:opName ?nm . FILTER({regex('?nm', t)})",
                              order="STRLEN(?name) ?name"))
        if not t:
            ms.append(Matcher("country"))
        for m in ms:
            name = "(MIN(STR(?nm)) AS ?name)" if m.how == "name" else ""
            q = f"""SELECT ?uopid {COUNTS} {name} WHERE {{ GRAPH ?g {{
    ?r a era:OperationalPoint ; era:uopid ?uopid . {m.clause}
    {opt} }}
  OPTIONAL {{ ?r era:inCountry ?c0 }} {country_filter(c3, graphs, "?uopid")}
  {binds}
}} GROUP BY ?uopid ORDER BY (?nIn = 0) {m.order or "?uopid"} ?uopid LIMIT {limit + 1}"""
            out.append((m, q))
    elif kind == "section":
        ms = []
        if t:
            ms.append(Matcher("line identifier", pre=_line_lps(t)))
            if _ident(t):
                ms.append(Matcher("start or end uopid",
                                  pre=f"{{ SELECT DISTINCT ?mo WHERE {{ ?mo era:uopid {lit(t.upper())} }} }}",
                                  clause="?r era:opStart|era:opEnd ?mo ."))
            # The points first, then their sections: 0.6 s, where matching names across sections took 21 s.
            ms.append(Matcher("start or end name",
                              pre=f"{{ SELECT DISTINCT ?mo WHERE {{ ?mo a era:OperationalPoint ; era:opName ?nm . "
                                  f"FILTER({regex('?nm', t)}) }} }}",
                              clause="?r era:opStart|era:opEnd ?mo ."))
        else:
            ms.append(Matcher("country"))
        for m in ms:
            lead = m.pre + (f"\n  {m.clause}" if m.clause else "")
            q = f"""SELECT ?lps ?su ?eu {COUNTS} WHERE {{ {lead}
  GRAPH ?g {{ ?r a era:SectionOfLine ; era:nationalLine ?lps .
    {opt} }}
  ?r era:opStart/era:uopid ?su . ?r era:opEnd/era:uopid ?eu .
  OPTIONAL {{ ?r era:inCountry ?c0 }} {country_filter(c3, graphs)}
  {binds}
}} GROUP BY ?lps ?su ?eu ORDER BY (?nIn = 0) ?lps ?su ?eu LIMIT {limit + 1}"""
            out.append((m, q))
    elif kind == "tunnel":
        m = (Matcher("identification or name",
                     f"OPTIONAL {{ ?r rdfs:label ?nm }} FILTER({regex('?id', t)} || (BOUND(?nm) && {regex('?nm', t)}))",
                     order="STRLEN(STR(?id)) ?id")
             if t else Matcher("country"))
        # Country: era:inCountry, else the section or point the tunnel's track is part of, else the graph's.
        q = f"""SELECT ?c ?id {COUNTS} (SAMPLE(?cf) AS ?countryFrom) WHERE {{
  GRAPH ?g {{ ?r a era:Tunnel ; era:tunnelIdentification ?id . {m.clause}
    {opt} }}
  OPTIONAL {{ ?r era:inCountry ?c1 }}
  OPTIONAL {{ ?r (era:isPartOf|^era:hasPart)/(era:isPartOf|^era:hasPart)/era:inCountry ?c2 }}
  BIND(COALESCE(?c1, ?c2) AS ?c)
  BIND(IF(BOUND(?c1), "era:inCountry", IF(BOUND(?c2), "section or point of its track", ?unbound)) AS ?cf)
  {country_filter(c3, graphs, direct="?c")}
  {binds}
}} GROUP BY ?c ?id ORDER BY (?nIn = 0) {m.order or "?id"} ?c LIMIT {limit + 1}"""
        out.append((m, q))
    elif kind == "primary_location":
        ms = []
        if t and re.fullmatch(r"[A-Za-z]{2}[0-9]{2,8}", t):
            ms.append(Matcher("code", f"FILTER(?code = {lit(t.upper())})"))
        if t:
            ms.append(Matcher("name", f"?r era:primaryLocationName ?nm . FILTER({regex('?nm', t)})",
                              order="STRLEN(?name) ?name"))
        else:
            ms.append(Matcher("country"))
        for m in ms:
            name = "(MIN(STR(?nm)) AS ?name)" if m.how == "name" else ""
            q = f"""SELECT ?code {COUNTS} {name} (GROUP_CONCAT(DISTINCT STR(?c0); separator=" ") AS ?countries) WHERE {{
  GRAPH ?g {{ ?r a era:PrimaryLocation ; era:primaryLocationCode ?code . {m.clause}
    {opt} }}
  OPTIONAL {{ ?r era:inCountry ?c0 }} {country_filter(c3, graphs, "?code")}
  {binds}
}} GROUP BY ?code ORDER BY (?nIn = 0) {m.order or "?code"} ?code LIMIT {limit + 1}"""
            out.append((m, q))
    elif kind == "line":
        ms = []
        if t:
            ms.append(Matcher("line identifier", f"FILTER(LCASE(?line) = {lit(t.lower())})"))
            ms.append(Matcher("part of the identifier or label", f"FILTER({regex('?line', t)})",
                              order="STRLEN(?line) ?line"))
        else:
            ms.append(Matcher("country"))
        for m in ms:
            # LPSs carry no validity: every one is kept. Country from the LPS, else its sections, else the graph.
            q = f"""SELECT ?c ?line (SAMPLE(?src) AS ?source) (MIN(STR(?r)) AS ?res) (COUNT(DISTINCT ?r) AS ?nIn)
  (0 AS ?nEnded) (0 AS ?nFuture) (GROUP_CONCAT(DISTINCT STR(?g); separator=" ") AS ?graphs)
  (GROUP_CONCAT(DISTINCT STR(?r); separator=" ") AS ?all) (SAMPLE(?cf) AS ?countryFrom) WHERE {{
  GRAPH ?g {{ ?r a era:LinearPositioningSystem . OPTIONAL {{ ?r era:lineId ?lid }}
    OPTIONAL {{ ?r rdfs:label ?len FILTER(LANGMATCHES(LANG(?len), "en")) }} }}
  BIND(COALESCE(STR(?lid), STR(?len)) AS ?line) FILTER(BOUND(?line))
  BIND(IF(BOUND(?lid), "era:lineId", "rdfs:label") AS ?src) {m.clause}
  OPTIONAL {{ ?r era:inCountry ?c1 }} OPTIONAL {{ ?sol era:nationalLine ?r ; era:inCountry ?c2 }}
  BIND(COALESCE(?c1, ?c2) AS ?c)
  BIND(IF(BOUND(?c1), "era:inCountry", IF(BOUND(?c2), "its sections", ?unbound)) AS ?cf)
  {country_filter(c3, graphs, direct="?c")}
}} GROUP BY ?c ?line ORDER BY {m.order or "?line"} ?c LIMIT {limit + 1}"""
            out.append((m, q))
    return out


def key_of(kind: str, r: dict[str, Any]) -> dict[str, Any]:
    if kind == "operational_point":
        return {"uopid": r["uopid"]}
    if kind == "section":
        return {"line": r["lps"], "start_uopid": r["su"], "end_uopid": r["eu"]}
    if kind == "tunnel":
        return {"country": _short(r["c"]) if r.get("c") else None, "tunnel_id": r["id"]}
    if kind == "primary_location":
        return {"code": r["code"]}
    return {"country": _short(r["c"]) if r.get("c") else None, "line_id": r["line"]}


# ------------------------------------------------------------ phase 2, per type

def phase2(kind: str, iris: list[str], cap: int) -> str:
    vals = " ".join(ref(i) for i in iris)
    w = f"BIND({wkt_value('?w', cap)} AS ?v)"
    common = f"""{{ ?r era:netReference/geo:hasGeometry/geo:asWKT ?w BIND("wkt" AS ?field) {w} }}
  UNION {{ ?r era:validity/time:hasBeginning/{TIME} ?v BIND("valid_from" AS ?field) }}
  UNION {{ ?r era:validity/time:hasEnd/{TIME} ?v BIND("valid_until" AS ?field) }}
  UNION {{ ?r era:inCountry ?v BIND("country" AS ?field) }}"""
    im = ("UNION {{ ?r {path}/(era:organisationCode|era:roleOf/era:organisationCode) ?v "
          'BIND("im_code" AS ?field) }}')
    if kind == "operational_point":
        body = f"""{{ ?r era:opName ?v BIND("name" AS ?field) }}
  UNION {{ ?r era:opType ?v BIND("type" AS ?field) }}
  UNION {{ ?r era:primaryLocation/era:primaryLocationCode ?v BIND("primary_location" AS ?field) }}
  {im.format(path="(era:infrastructureManager|era:primaryLocation/era:infrastructureManager)")}
  UNION {common}"""
    elif kind == "section":
        body = f"""{{ ?r rdfs:label ?v BIND("label" AS ?field) }}
  UNION {{ ?r era:nationalLine/era:lineId ?v BIND("line_id" AS ?field) }}
  UNION {{ ?r era:nationalLine/rdfs:label ?v FILTER(LANGMATCHES(LANG(?v), "en")) BIND("line_label" AS ?field) }}
  UNION {{ ?r era:opStart/era:opName ?v BIND("start_name" AS ?field) }}
  UNION {{ ?r era:opEnd/era:opName ?v BIND("end_name" AS ?field) }}
  UNION {{ ?r era:lengthOfSectionOfLine ?v BIND("length_km" AS ?field) }}
  UNION {{ ?r era:solNature ?v BIND("nature" AS ?field) }}
  UNION {{ ?r era:canonicalURI ?v BIND("canonical_uri" AS ?field) }}
  {im.format(path="era:infrastructureManager")}
  UNION {common}"""
    elif kind == "tunnel":
        body = f"""{{ ?r rdfs:label ?v BIND("name" AS ?field) }}
  UNION {{ ?r era:lengthOfTunnel ?v BIND("length_m" AS ?field) }}
  UNION {{ ?r (era:isPartOf|^era:hasPart)/(era:isPartOf|^era:hasPart)/era:nationalLine/era:lineId ?v
          BIND("line_id" AS ?field) }}
  UNION {{ ?r (era:isPartOf|^era:hasPart)/(era:isPartOf|^era:hasPart)/era:opName ?v BIND("in_point" AS ?field) }}
  UNION {{ ?r geo:hasGeometry/geo:asWKT ?w BIND("wkt" AS ?field) {w} }}
  {im.format(path="era:infrastructureManager")}
  UNION {common}"""
    elif kind == "primary_location":
        body = f"""{{ ?r era:primaryLocationName ?v BIND("name" AS ?field) }}
  UNION {{ ?op era:primaryLocation ?r ; era:uopid ?v BIND("uopid" AS ?field) }}
  UNION {{ ?r geo:hasGeometry/geo:asWKT ?w BIND("wkt" AS ?field) {w} }}
  {im.format(path="(era:infrastructureManager|^era:primaryLocation/era:infrastructureManager)")}
  UNION {common}"""
    else:  # line: its labels (the section count is its own query: as a sub-select here it took 70 s)
        body = f"""{{ ?r rdfs:label ?v BIND("label" AS ?field) }}
  UNION {common}"""
    return f"SELECT ?r ?field ?v WHERE {{ VALUES ?r {{ {vals} }}\n  {body} }}"


def line_sections(iris: list[str], d: str) -> str:
    """Per LPS, its sections in force on d, one per (start, end): DB InfraGO's yearly copies counted once."""
    opt, binds = window(d, "?s")
    return f"""SELECT ?r (COUNT(DISTINCT ?k) AS ?v) ("sections" AS ?field) WHERE {{
  VALUES ?r {{ {" ".join(ref(i) for i in iris)} }}
  GRAPH ?g {{ ?s a era:SectionOfLine ; era:nationalLine ?r .
    {opt} }}
  ?s era:opStart/era:uopid ?su . ?s era:opEnd/era:uopid ?eu .
  {binds}
  FILTER(BOUND(?in)) BIND(CONCAT(?su, "|", ?eu) AS ?k)
}} GROUP BY ?r"""


def _chunks(items: list[str], n: int = CHUNK) -> list[list[str]]:
    return [items[i:i + n] for i in range(0, len(items), n)]


def _clean(v: Any) -> Any:
    v = _value(v)
    return re.sub(r"\s{2,}", " ", v).strip() if isinstance(v, str) else v  # some names are padded with spaces


def _one(values: list[Any]) -> Any:
    return values[0] if len(values) == 1 else (values or None)


# ------------------------------------------------------------ the tools

class Trace(list):
    """The provenance of one call (one entry per query), and the notes the client attached to its answers."""

    def __init__(self):
        super().__init__()
        self.notes: list[str] = []
        self.cut = False

    def add(self, a: Answer) -> None:
        self.append(a.provenance)
        for n in getattr(a, "notes", None) or []:  # the client's byte cap says when it cut an answer
            if n not in self.notes:
                self.notes.append(n)
        self.cut = self.cut or a.truncated

    def close(self, out: dict) -> dict:
        if self.notes:
            out["notes"] = list(self.notes)
        out["provenance"] = list(self)
        return out



def _same_ident(kind: str, own: str, ident: str) -> bool:
    """Whether a place's own identifier is `ident`. A line whose key is its @en label (HRV and NOR publish no
    era:lineId) has it as a whole token of that label, as find_places matched it: "M604" in
    "NationalRailwayLine_M604"."""
    own, ident = own.lower(), ident.lower()
    return own == ident or (kind == "line" and ident in re.split(r"[\W_]+", own))


class Places:
    def __init__(self, tools: Tools):
        self.tools = tools
        self._gc: dict[str, str] | None = None  # dataset graph -> country, read once

    async def _run(self, query: str, max_rows: int, repo: str = "rinf-plus") -> Answer:
        return await self.tools.run("prod", repo, query, max_rows=max_rows)

    async def _gather(self, jobs: list) -> list[Answer]:
        """Run phase-2 chunks with at most IN_FLIGHT in flight."""
        sem = asyncio.Semaphore(IN_FLIGHT)

        async def one(job):
            async with sem:
                return await job

        return await asyncio.gather(*(one(j) for j in jobs))

    # -------------------------------------------------------- find_places

    async def find_places(self, text: str, type: str | None, country: str | None, on: str | None,
                          limit: int) -> dict:
        d = on_date(on)
        kind = normalise_type(type)
        c3 = country_code(country)
        text = (text or "").strip()
        if not text and not c3:
            return gap("bad_request", "give a name or an identifier, or a country to list its places")
        if text and not re.search(r"\w", fold(text)):
            return gap("bad_request", f"{text!r} has no letter or digit to search for")
        kinds = [kind] if kind else list(TYPES)
        provenance = Trace()
        graphs: list[str] = []
        if c3:  # for places that name no country of their own
            graphs = sorted(g for g, c in (await self._graph_countries(provenance)).items() if c == c3)
        places: list[dict] = []
        not_in_force: list[dict] = []
        searched: list[dict] = []
        truncated = False
        for k in kinds:
            found = await self._find_one(k, text, c3, d, limit, graphs, provenance)
            if isinstance(found, dict):
                return provenance.close(found)
            how, rows, cut = found
            searched.append({"type": k, "matched_by": how, "keys": len(rows)})
            truncated = truncated or cut
            if rows:
                details = await self._details(k, [r for r in rows if r["nIn"]], WKT_FIND, d, provenance)
                if isinstance(details, dict):
                    return provenance.close(details)
                places.extend(details)
                for r in rows:
                    if not r["nIn"]:
                        not_in_force.append({"type": k, "key": key_of(k, r), "iri": r.get("any"),
                                             "status": "not yet valid" if r["nFuture"] else "ended",
                                             "ended": r["nEnded"], "not_yet_valid": r["nFuture"]})
        await self._fill_countries(places, provenance)
        await self._names(places, provenance)
        out: dict[str, Any] = {"on": d, "places": places}
        if not_in_force:
            out["not_in_force"] = not_in_force  # matches with no resource in force on the date
        out["searched"] = searched
        out["truncated"] = truncated or provenance.cut
        if not places:
            what = (kind.replace("_", " ") if kind else "place") + (f" in {c3}" if c3 else "")
            msg = f"no {what} in force on {d} matches {text!r}" if text else f"no {what} in force on {d}"
            if not_in_force:
                msg += f"; {len(not_in_force)} match but are ended or not yet valid then (see not_in_force)"
            return provenance.close(gap("no_match", msg, **{k: v for k, v in out.items() if k != "places"}))
        return provenance.close(out)

    async def _find_one(self, kind: str, text: str, c3: str | None, d: str, limit: int, graphs: list[str],
                        provenance: Trace):
        how = None
        rows: list[dict] = []
        cut = False
        for m, q in phase1(kind, text, c3, d, limit, graphs):
            try:
                a = await self._run(q, limit)
            except EndpointError as e:
                return unreachable(e)
            provenance.add(a)
            how, rows, cut = m.how, a.rows, a.truncated
            if rows:
                break
        for r in rows:
            for f in ("nIn", "nEnded", "nFuture"):
                r[f] = int(r.get(f) or 0)
        return how, rows, cut

    async def _details(self, kind: str, rows: list[dict], cap: int, d: str, provenance: Trace) -> list[dict] | dict:
        """Phase 2: the fields of one resource per key, chunked by 250, then shaped into one row per key."""
        if not rows:
            return []
        if kind == "line":  # a line's key spans every LPS that carries its identifier (Czechia: 95)
            iris = sorted({i for r in rows for i in str(r.get("all") or r["res"]).split()})
        else:
            iris = [r["res"] for r in rows]
        jobs = [self._run(phase2(kind, c, cap), 20 * len(c) + 100) for c in _chunks(iris)]
        if kind == "line":
            jobs += [self._run(line_sections(c, d), len(c) + 10) for c in _chunks(iris)]
        try:
            answers = await self._gather(jobs)
        except EndpointError as e:
            return unreachable(e)
        fields: dict[str, dict[str, list]] = {}
        for a in answers:
            provenance.add(a)
            for b in a.rows:
                bucket = fields.setdefault(b["r"], {}).setdefault(b["field"], [])
                v = _clean(b.get("v"))
                if v not in bucket:
                    bucket.append(v)
        return [self._shape(kind, r, fields) for r in rows]

    def _shape(self, kind: str, r: dict, fields: dict[str, dict[str, list]]) -> dict:
        f = fields.get(r["res"], {})
        row: dict[str, Any] = {"type": kind, "key": key_of(kind, r), "iri": r["res"]}
        if kind == "operational_point":
            row["name"] = _one(f.get("name", []))
            row["op_type"] = f.get("type", [])
            row["primary_location"] = _one(f.get("primary_location", []))
        elif kind == "section":
            row["label"] = _one(f.get("label", []))
            row["line_id"] = _one(f.get("line_id", [])) or _one(f.get("line_label", []))
            if not f.get("line_id") and f.get("line_label"):
                row["line_id_from"] = "rdfs:label"  # Croatia and Norway publish no era:lineId (Rule 2)
            row["start"] = {"uopid": r["su"], "name": _one(f.get("start_name", []))}
            row["end"] = {"uopid": r["eu"], "name": _one(f.get("end_name", []))}
            row["length_km"] = _one(f.get("length_km", []))
            row["nature"] = f.get("nature", [])
            if f.get("canonical_uri"):
                row["canonical_uri"] = _one(f["canonical_uri"])
        elif kind == "tunnel":
            row["name"] = _one(f.get("name", []))
            row["length_m"] = _one(f.get("length_m", []))
            row["line_id"] = _one(sorted(f.get("line_id", [])))
            row["in_point"] = _one(sorted(f.get("in_point", [])))
        elif kind == "primary_location":
            row["name"] = _one(f.get("name", []))
            row["uopids"] = sorted(f.get("uopid", []))
        else:
            lps = str(r.get("all") or r["res"]).split()
            row["line_id_from"] = r.get("source")
            row["lps"] = lps if len(lps) <= 10 else lps[:10]
            if len(lps) > 10:
                row["lps_count"] = len(lps)
            labels = []
            sections = 0
            for i in lps:
                for lab in fields.get(i, {}).get("label", []):
                    if lab not in labels:
                        labels.append(lab)
                sections += sum(int(n) for n in fields.get(i, {}).get("sections", []))
            row["labels"] = labels
            row["sections"] = sections  # in force on the date, one per (start, end): line_sections()
            f = {k: v for i in lps for k, v in fields.get(i, {}).items() if k in ("wkt",)}
        row["country"], src = self._country(kind, r, f)
        if src:
            row["country_from"] = src  # era:inCountry, else the identifier's prefix, else the dataset graph
        if kind != "line":
            vf, vu = f.get("valid_from", []), f.get("valid_until", [])
            row["valid"] = ({"from": str(vf[0])[:10] if vf else None, "until": str(vu[0])[:10] if vu else None}
                            if vf or vu else None)
        row["position"] = position(f.get("wkt", []))
        row["dataset"] = sorted(str(r.get("graphs") or "").split())
        row["resources_in_force"] = r["nIn"]
        if r["nEnded"] or r["nFuture"]:
            row["left_out"] = {"ended": r["nEnded"], "not_yet_valid": r["nFuture"]}
        row["_im"] = f.get("im_code", [])
        return row

    @staticmethod
    def _country(kind: str, r: dict, f: dict[str, list]) -> tuple[list[str], str | None]:
        """A place's country: era:inCountry, else the 2-letter prefix of its identifier; the dataset graph's
        country is filled in afterwards (_fill_countries) for what is left."""
        if kind in ("tunnel", "line"):
            return ([_short(r["c"])], r.get("countryFrom") or "era:inCountry") if r.get("c") else ([], None)
        direct = {_short(c) for c in f.get("country", [])} | {_short(c) for c in str(r.get("countries") or "").split()}
        if direct:
            return sorted(direct), "era:inCountry"
        ident = r.get("uopid") if kind == "operational_point" else r.get("code") if kind == "primary_location" else None
        p2 = str(ident or "")[:2].upper()
        if p2 in ISO3:
            return [ISO3[p2]], "identifier prefix"
        return [], None

    async def _graph_countries(self, provenance: Trace) -> dict[str, str]:
        """Each dataset graph's country: the one most of its points and sections name (1.0 s, 101 graphs,
        measured 2026-12-29). Read once per process; HŽ's graph/0078 is HRV only through its sections."""
        if self._gc is not None:
            return self._gc
        q = """SELECT ?g ?c (COUNT(DISTINCT ?x) AS ?n) WHERE {
  { GRAPH ?g { ?x a era:OperationalPoint ; era:inCountry ?c } } UNION { GRAPH ?g { ?x a era:SectionOfLine ; era:inCountry ?c } }
} GROUP BY ?g ?c"""
        try:
            a = await self._run(q, 2000)
        except EndpointError as e:
            provenance.append({"failed": "graph countries", "reason": str(e)})
            return {}
        provenance.add(a)
        best: dict[str, tuple[int, str]] = {}
        for b in a.rows:
            n = int(b.get("n") or 0)
            if b["g"] not in best or n > best[b["g"]][0]:
                best[b["g"]] = (n, _short(b["c"]))
        self._gc = {g: c for g, (_, c) in best.items()}
        return self._gc

    async def _fill_countries(self, rows: list[dict], provenance: Trace) -> None:
        if not any(not r.get("country") for r in rows):
            return
        gc = await self._graph_countries(provenance)
        for r in rows:
            if r.get("country"):
                continue
            cs = sorted({gc[g] for g in r.get("dataset", []) if g in gc})
            if cs:
                r["country"], r["country_from"] = cs, "dataset graph"
                if r["type"] in ("tunnel", "line") and r["key"].get("country") is None and len(cs) == 1:
                    r["key"]["country"] = cs[0]

    async def _names(self, rows: list[dict], provenance: Trace) -> None:
        """OCR names for the managers, labels for the coded values: separate VALUES-bounded queries (Rule 5)."""
        concepts = {c for r in rows for k in ("op_type", "nature") for c in r.get(k, [])}
        codes = {c for r in rows for c in r.get("_im", [])}
        labels, names, extra = await self.tools._labels_and_names(concepts, codes)
        provenance.extend(extra)
        for r in rows:
            for k in ("op_type", "nature"):
                if k in r:
                    r[k] = _one([labels.get(c, c) for c in r[k]])
            r["infrastructure_manager"] = [{"code": c, "name": names.get(c)} for c in sorted(r.pop("_im", []))]
            want = {"operational_point": ("name", "op_type", "position", "infrastructure_manager"),
                    "section": ("line_id", "length_km", "position", "infrastructure_manager"),
                    "tunnel": ("length_m", "position"),
                    "primary_location": ("name", "position"),
                    "line": ("labels",)}[r["type"]]
            missing = [k for k in want if not r.get(k)]
            if r["type"] != "line" and r.get("valid") is None:
                missing.append("validity")
            if missing:
                r["not_published"] = missing  # a gap is an answer (design rule 4)

    # -------------------------------------------------------- describe_place

    async def describe_place(self, place: str, type: str | None, on: str | None) -> dict:
        d = on_date(on)
        p = (place or "").strip().strip("<>")
        if not p:
            return gap("bad_request", "give a place IRI (from find_places) or an identifier")
        provenance = Trace()
        if not p.startswith(("http://", "https://")):
            found = await self._resolve(p, type, d, provenance)
            if "gap" in found:
                return provenance.close(found)
            p = found["iri"]
        r = ref(p)
        facts_q = f"""SELECT ?field ?v WHERE {{
  {{ {r} era:netReference/geo:hasGeometry/geo:asWKT ?w BIND("wkt" AS ?field) BIND({wkt_value('?w', WKT_DESCRIBE)} AS ?v) }}
  UNION {{ {r} geo:hasGeometry/geo:asWKT ?w BIND("wkt_direct" AS ?field) BIND({wkt_value('?w', WKT_DESCRIBE)} AS ?v) }}
  UNION {{ {r} era:validity/time:hasBeginning/{TIME} ?v BIND("valid_from" AS ?field) }}
  UNION {{ {r} era:validity/time:hasEnd/{TIME} ?v BIND("valid_until" AS ?field) }}
  UNION {{ {r} (era:infrastructureManager|era:primaryLocation/era:infrastructureManager)/(era:organisationCode|era:roleOf/era:organisationCode) ?v BIND("im_code" AS ?field) }}
  UNION {{ {r} rdf:type ?v BIND("type" AS ?field) }}
  UNION {{ GRAPH ?v {{ {r} a ?t }} BIND("dataset" AS ?field) }}
  UNION {{ {r} rdfs:label ?v BIND("label" AS ?field) }}
  UNION {{ {r} era:uopid ?v BIND("uopid" AS ?field) }}
  UNION {{ {r} era:opStart/era:uopid ?v BIND("start_uopid" AS ?field) }}
  UNION {{ {r} era:opEnd/era:uopid ?v BIND("end_uopid" AS ?field) }}
  UNION {{ {r} era:nationalLine ?v BIND("lps" AS ?field) }}
  UNION {{ {r} era:nationalLine/era:lineId ?v BIND("line_id" AS ?field) }}
  UNION {{ {r} era:lineId ?v BIND("line_id" AS ?field) }}
  UNION {{ {r} era:tunnelIdentification ?v BIND("tunnel_id" AS ?field) }}
  UNION {{ {r} era:primaryLocationCode ?v BIND("pl_code" AS ?field) }}
  UNION {{ {r} era:canonicalURI ?v BIND("canonical_uri" AS ?field) }}
}}"""
        # Every statement on the place, and on its Rule 2b sub-objects (one hop out, for tracks).
        hops = " ".join(f"era:{h}" for h in HOPS)
        params_q = f"""SELECT ?via ?p ?o WHERE {{
  {{ {r} ?p ?o }}
  UNION {{ VALUES ?via {{ {hops} }} {r} ?via ?sub . ?sub ?p ?o }} }}"""
        # Parts, each with its own window: never the point's newest window (the French trap, Rule 3).
        parts_q = f"""SELECT ?part (SAMPLE(?k) AS ?kind) (SAMPLE(?pid) AS ?id) (SAMPLE(?pl) AS ?label)
  (MIN(?vb) AS ?from) (MAX(?ve) AS ?until) WHERE {{
  {{ {r} era:hasPart ?part }} UNION {{ ?part era:isPartOf {r} }}
  ?part a ?k . FILTER(?k IN (era:RunningTrack, era:Siding, era:Track, era:Tunnel, era:PlatformEdge))
  OPTIONAL {{ ?part era:trackId|era:sidingId|era:tunnelIdentification|era:platformId ?pid }}
  OPTIONAL {{ ?part rdfs:label ?pl }}
  OPTIONAL {{ ?part era:validity/time:hasBeginning/{TIME} ?vb }}
  OPTIONAL {{ ?part era:validity/time:hasEnd/{TIME} ?ve }}
}} GROUP BY ?part ORDER BY ?kind ?id"""
        whole_q = f"""SELECT ?whole (SAMPLE(?k) AS ?kind) (SAMPLE(?wl) AS ?label) WHERE {{
  {{ {r} era:isPartOf ?whole }} UNION {{ ?whole era:hasPart {r} }}
  OPTIONAL {{ ?whole a ?k FILTER(?k IN (era:SectionOfLine, era:OperationalPoint, era:RunningTrack, era:Siding,
                                        era:Track, era:Tunnel)) }}
  OPTIONAL {{ ?whole rdfs:label ?wl }} }} GROUP BY ?whole"""
        try:
            facts, params = await self._gather([self._run(facts_q, 2000), self._run(params_q, 3000)])
            parts, whole = await self._gather([self._run(parts_q, 2000), self._run(whole_q, 200)])
        except EndpointError as e:
            return provenance.close(unreachable(e))
        for a in (facts, params, parts, whole):
            provenance.add(a)
        f: dict[str, list] = {}
        for b in facts.rows:
            bucket = f.setdefault(b["field"], [])
            v = _clean(b.get("v"))
            if v not in bucket:
                bucket.append(v)
        if not f.get("type") and not params.rows:
            return provenance.close(gap("no_match", f"{p} is not in rinf-plus"))
        kind = self._kind_of(f.get("type", []))
        out: dict[str, Any] = {"on": d, "place": p, "type": kind,
                               "classes": sorted(_short(t) for t in f.get("type", [])),
                               "dataset": sorted(f.get("dataset", [])), "label": _one(f.get("label", []))}
        key = self._key_from_facts(kind, f)
        if key:
            out["key"] = key
        vf, vu = f.get("valid_from", []), f.get("valid_until", [])
        out["valid"] = {"from": str(vf[0])[:10] if vf else None, "until": str(vu[0])[:10] if vu else None} \
            if vf or vu else None
        status = self._status(out["valid"], d)
        out["in_force"] = status == "in force"
        if status != "in force":
            out["status"] = status
            instead = await self._in_force_instead(kind, key, p, d, provenance)
            if instead:
                out["in_force_instead"] = instead
        out["position"] = position(f.get("wkt", [])) or position(f.get("wkt_direct", []))
        if out["position"] and not f.get("wkt"):
            out["position"]["via"] = "geo:hasGeometry"  # not era:netReference: a fallback (Rule 2)

        # Parameters, deprecated ones left out (Rule 1), coded values labelled or flagged (Rule 2c).
        by_prop: dict[tuple[str | None, str], list] = {}
        declared: dict[str, list[tuple[str | None, str]]] = {"notApplicable": [], "notYetAvailable": []}
        for b in params.rows:
            via, pp, v = b.get("via"), b["p"], b["o"]
            local = pp[len(ERA):] if pp.startswith(ERA) else None
            if local in declared:  # era:notApplicable / era:notYetAvailable name a property, not a value
                if (via, str(v)) not in declared[local]:
                    declared[local].append((via, str(v)))
                continue
            if pp in STRUCTURAL:
                continue
            if v not in by_prop.setdefault((via, pp), []):
                by_prop[(via, pp)].append(v)
        props = {pp for _, pp in by_prop} | {x for pairs in declared.values() for _, x in pairs}
        concepts = {v for vs in by_prop.values() for v in vs if isinstance(v, str) and "/concepts/" in v}
        terms, labels, names, extra = await self._labels(props, concepts, set(f.get("im_code", [])))
        provenance.extend(extra)
        parameters, deprecated = [], []
        for (via, pp), vs in sorted(by_prop.items(), key=lambda kv: (kv[0][0] or "", kv[0][1])):
            term = terms.get(pp, {})
            item: dict[str, Any] = {"property": pp, "label": term.get("label")}
            if term.get("rinf_index"):
                item["rinf_index"] = term["rinf_index"]
            if via:
                item["via"] = f"era:{_short(via)}"  # Rule 2b: on a sub-object of the track
            item["values"] = [self._value(v, labels) for v in vs]
            if term.get("deprecated"):
                item["replaced_by"] = term.get("replaced_by")
                deprecated.append(item)
            else:
                parameters.append(item)
        out["parameters"] = parameters
        if deprecated:
            out["deprecated_left_out"] = deprecated  # Rule 1: counted with them, values would double
        for local, name in (("notApplicable", "declared_not_applicable"), ("notYetAvailable", "declared_not_yet_available")):
            if declared[local]:
                out[name] = [{"property": x, "label": terms.get(x, {}).get("label"),
                              **({"via": f"era:{_short(via)}"} if via else {})}
                             for via, x in sorted(declared[local], key=lambda t: (t[0] or "", t[1]))]
        out["infrastructure_manager"] = [{"code": c, "name": names.get(c)} for c in sorted(f.get("im_code", []))]

        # Tracks, sidings, tunnels and platforms: each kept when its own window holds the date.
        kept, left = [], {"ended": 0, "not_yet_valid": 0}
        for b in parts.rows:
            v = {"from": str(b["from"])[:10] if b.get("from") else None,
                 "until": str(b["until"])[:10] if b.get("until") else None}
            s = self._status(v if b.get("from") or b.get("until") else None, d)
            if s == "ended":
                left["ended"] += 1
                continue
            if s == "not yet valid":
                left["not_yet_valid"] += 1
                continue
            kept.append({"iri": b["part"], "kind": _short(b.get("kind") or ""), "id": _clean(b.get("id")),
                         "label": _clean(b.get("label")), "valid": v if b.get("from") or b.get("until") else None})
        out["parts"] = kept
        if left["ended"] or left["not_yet_valid"]:
            out["parts_left_out"] = left
        if parts.truncated:
            out["parts_truncated"] = True
        if whole.rows:
            out["part_of"] = [{"iri": b["whole"], "kind": _short(b.get("kind") or ""), "label": _clean(b.get("label"))}
                              for b in whole.rows]
        out["truncated"] = params.truncated
        missing = [k for k in ("position", "valid") if not out.get(k)]
        if missing:
            out["not_published"] = missing
        return provenance.close(out)

    async def _resolve(self, ident: str, type: str | None, d: str, provenance: Trace) -> dict:
        """The one place whose own identifier is `ident`: uopid, primary location code, tunnel identification or
        line identifier, tried in that order. A section has no identifier of its own: describe it by its IRI."""
        own = {"operational_point": "uopid", "primary_location": "code", "tunnel": "tunnel_id", "line": "line_id"}
        kind = normalise_type(type)
        if kind == "section":
            return gap("bad_request", "a section of line has no identifier of its own: give its IRI (find_places "
                                      "lists them by line, by start or end point, or by name)")
        last: dict = {}
        for k in [kind] if kind else list(own):
            found = await self.find_places(ident, k, None, d, 5)
            provenance.extend(found.get("provenance", []))
            if found.get("gap") not in (None, "no_match"):
                return {k2: v for k2, v in found.items() if k2 != "provenance"}
            exact = [x for x in found.get("places", []) if _same_ident(k, str(x["key"].get(own[k], "")), ident)]
            if len(exact) == 1:
                return exact[0]
            if len(exact) > 1:
                return gap("ambiguous", f"{len(exact)} places of type {k} have the identifier {ident!r} on {d}: "
                                        "describe one by its IRI",
                           candidates=[{"type": x["type"], "key": x["key"], "iri": x["iri"],
                                        "name": x.get("name") or x.get("line_id")} for x in exact])
            last = found
        msg = f"no place in force on {d} has the identifier {ident!r}"
        extra = {"not_in_force": last["not_in_force"]} if last.get("not_in_force") else {}
        return gap("no_match", msg + " (uopid, primary location code, tunnel identification or line identifier); "
                   "find_places searches names", **extra)

    @staticmethod
    def _kind_of(types: list[str]) -> str | None:
        local = {_short(t) for t in types}
        for cls, kind in (("OperationalPoint", "operational_point"), ("SectionOfLine", "section"),
                          ("Tunnel", "tunnel"), ("PrimaryLocation", "primary_location"),
                          ("LinearPositioningSystem", "line")):
            if cls in local:
                return kind
        return None

    @staticmethod
    def _key_from_facts(kind: str | None, f: dict[str, list]) -> dict[str, Any] | None:
        first = lambda k: f[k][0] if f.get(k) else None  # noqa: E731
        if kind == "operational_point" and f.get("uopid"):
            return {"uopid": first("uopid")}
        if kind == "section" and f.get("start_uopid") and f.get("end_uopid") and f.get("lps"):
            return {"line": first("lps"), "line_id": first("line_id"),
                    "start_uopid": first("start_uopid"), "end_uopid": first("end_uopid")}
        if kind == "tunnel" and f.get("tunnel_id"):
            return {"tunnel_id": first("tunnel_id")}
        if kind == "primary_location" and f.get("pl_code"):
            return {"code": first("pl_code")}
        if kind == "line":
            return {"line_id": first("line_id") or first("label")}
        return None

    @staticmethod
    def _status(valid: dict | None, d: str) -> str:
        if not valid:
            return "in force"  # no validity published: kept (design rule 2)
        if valid.get("from") and valid["from"] > d:
            return "not yet valid"
        if valid.get("until") and valid["until"] < d:
            return "ended"
        return "in force"

    async def _in_force_instead(self, kind: str | None, key: dict | None, p: str, d: str,
                                provenance: Trace):
        """The resources with the same identity key that are in force on d (DB InfraGO's yearly copies)."""
        if not key or kind not in ("operational_point", "section", "tunnel", "primary_location"):
            return None
        opt, binds = window(d)
        if kind == "operational_point":
            body = f"?r a era:OperationalPoint ; era:uopid {lit(key['uopid'])} ."
            post = ""
        elif kind == "section":
            body = f"?r a era:SectionOfLine ; era:nationalLine {ref(key['line'])} ."
            post = (f"?r era:opStart/era:uopid {lit(key['start_uopid'])} . "
                    f"?r era:opEnd/era:uopid {lit(key['end_uopid'])} .")
        elif kind == "tunnel":
            body = f"?r a era:Tunnel ; era:tunnelIdentification {lit(key['tunnel_id'])} ."
            post = ""
        else:
            body = f"?r a era:PrimaryLocation ; era:primaryLocationCode {lit(key['code'])} ."
            post = ""
        q = f"""SELECT DISTINCT ?in WHERE {{ GRAPH ?g {{ {body}
    {opt} }} {post}
  {binds} FILTER(BOUND(?in)) }} ORDER BY ?in LIMIT 21"""
        try:
            a = await self._run(q, 20)
        except EndpointError as e:
            provenance.append({"failed": "in_force_instead", "reason": str(e)})
            return None
        provenance.add(a)
        return [x["in"] for x in a.rows if x["in"] != p] or None

    async def _labels(self, props: set[str], concepts: set[str], codes: set[str]):
        """Property labels and RINF indices (ERA-Onto), concept labels (graph/rinf/skos), manager names (OCR)."""
        terms: dict[str, dict] = {}
        labels, names, extra = await self.tools._labels_and_names(concepts, codes)
        if props:
            vals = " ".join(ref(x) for x in sorted(props))
            q = f"""SELECT ?p (SAMPLE(?l) AS ?label) (GROUP_CONCAT(DISTINCT STR(?ri); separator=" | ") AS ?rinf)
  (SAMPLE(?dep) AS ?deprecated) (SAMPLE(?rep) AS ?replacedBy) WHERE {{ VALUES ?p {{ {vals} }}
  GRAPH <{ONTOLOGY}> {{ OPTIONAL {{ ?p rdfs:label ?l FILTER(LANGMATCHES(LANG(?l), "en")) }}
    OPTIONAL {{ ?p era:rinfIndex ?ri }} OPTIONAL {{ ?p owl:deprecated ?dep }} OPTIONAL {{ ?p dct:isReplacedBy ?rep }} }}
}} GROUP BY ?p"""
            try:
                a = await self._run(q, len(props) + 10, repo="ERA-Onto")
            except EndpointError as e:
                extra.append({"failed": "property labels", "reason": str(e)})
            else:
                extra.append(a.provenance)
                for b in a.rows:
                    terms[b["p"]] = {"label": _value(b.get("label")),
                                     "rinf_index": [x for x in str(b.get("rinf") or "").split(" | ") if x],
                                     "deprecated": b.get("deprecated") in (True, "true"),
                                     "replaced_by": b.get("replacedBy")}
        return terms, labels, names, extra

    @staticmethod
    def _value(v: Any, labels: dict[str, str]) -> Any:
        if isinstance(v, str) and "/concepts/" in v:
            if v in labels:
                return {"code": v, "label": labels[v]}
            # Rule 2c: a code with no label in graph/rinf/skos is retired from its scheme; show it, flagged.
            return {"code": v, "label": None, "flag": "retired code: no label in graph/rinf/skos"}
        if isinstance(v, str) and v.startswith("http://publications.europa.eu/resource/authority/"):
            return {"iri": v, "label": _short(v)}
        return v
