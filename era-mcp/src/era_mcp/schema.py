"""The schema tools: what a class carries (class_profile) and what SHACL checks (shapes).

Both read `graph/ontology` and `graph/shacl` of ERA-Onto on PROD or UAT. A property shape is
"applied" when SHACL can reach it from a shape that has a target: through sh:property, sh:node,
sh:qualifiedValueShape, sh:not or an sh:and / sh:or / sh:xone list. Shapes that only exist in the
graph are never run.
"""
from __future__ import annotations

import asyncio
import re
import textwrap
from typing import Any

from era_mcp.readonly import NotReadOnly, query_form
from era_mcp.sparql import Answer, Client, EndpointError
from era_mcp.tools import ERA, ONTOLOGY, SHACL_GRAPH, _split, _value, gap, iri, ref, unreachable, used_prefixes

SH = "http://www.w3.org/ns/shacl#"
SHORT = {
    ERA: "era:", SH: "sh:",
    "http://www.w3.org/2001/XMLSchema#": "xsd:",
    "http://www.w3.org/1999/02/22-rdf-syntax-ns#": "rdf:",
    "http://www.w3.org/2000/01/rdf-schema#": "rdfs:",
    "http://www.w3.org/2004/02/skos/core#": "skos:",
    "http://www.opengis.net/ont/geosparql#": "geo:",
    "http://www.w3.org/2002/07/owl#": "owl:",
}
ENVS = ("prod", "uat")
# Rule 2b of the era-graph skill: parameters asserted on an object the track points at, not on the track.
HOPS = ("etcs", "contactLineSystem", "trainDetectionSystem", "tracksideHabd")
PARAMETER_REGISTERS = ("rinf", "eratv", "d2", "rcc")
QUERY_BUDGET = 24000  # characters of rebuilt SPARQL in one shapes answer
MAX_ROWS = 60000
MAX_BYTES = 32_000_000  # shapes reads 6.1 MB of SPARQL JSON for era:OperationalPoint (29 December 2026)


def short(value: str) -> str:
    for ns, prefix in SHORT.items():
        if value.startswith(ns):
            return prefix + value[len(ns):]
    return value


def _local(value: str) -> str:
    return re.split(r"[#/]", value)[-1]


class Incomplete(RuntimeError):
    """A query the answer depends on was cut: better no answer than a wrong flag."""


# ---------------------------------------------------------------- reachability

def applied_shapes(edges: list[dict[str, Any]]) -> tuple[set[str], set[str], set[str]]:
    """(property shapes, those listed by sh:property, shapes SHACL reaches) from the edge rows."""
    follow: dict[str, list[str]] = {}
    roots, property_shapes, listed, off = set(), set(), set(), set()
    for r in edges:
        s, k = r["s"], _local(r["k"])
        if k == "path":
            property_shapes.add(s)
        elif k.startswith("target"):
            roots.add(s)
        elif k == "deactivated":
            off.add(s)
        else:
            follow.setdefault(s, []).append(r["o"])
            if k == "property":
                listed.add(r["o"])
    reached: set[str] = set()
    todo = list(roots)
    while todo:
        x = todo.pop()
        if x not in reached and x not in off:
            reached.add(x)
            todo.extend(follow.get(x, []))
    return property_shapes, listed, reached


EDGES = f"""SELECT ?s ?k ?o WHERE {{ GRAPH <{SHACL_GRAPH}> {{
  {{ VALUES ?k {{ sh:property sh:node sh:qualifiedValueShape sh:not }} ?s ?k ?o }}
  UNION {{ VALUES ?k {{ sh:and sh:or sh:xone }} ?s ?k ?list . ?list rdf:rest*/rdf:first ?o }}
  UNION {{ VALUES ?k {{ sh:targetClass sh:targetSubjectsOf sh:targetObjectsOf sh:targetNode sh:target }} ?s ?k ?o }}
  UNION {{ ?s sh:path ?o BIND(sh:path AS ?k) }}
  UNION {{ ?s sh:deactivated true BIND(sh:deactivated AS ?k) BIND(true AS ?o) }} }} }}"""


# ---------------------------------------------------------------- runnable SPARQL

_NOT_CODE = re.compile(
    r'<[^<>"{}|^`\\\x00-\x20]*>|"""(?:[^\\]|\\.)*?"""|\'\'\'(?:[^\\]|\\.)*?\'\'\''
    r'|"(?:[^"\\\n\r]|\\.)*"|\'(?:[^\'\\\n\r]|\\.)*\'|#[^\n\r]*', re.S)
_PREFIX_LINE = re.compile(r"(?i)\bPREFIX\s+([\w.-]*):\s*<[^>]*>[ \t]*\n?")


def _mask(query: str) -> str:
    """The query with IRIs, strings and comments blanked, position for position."""
    return _NOT_CODE.sub(lambda m: " " * len(m.group(0)), query)


def _used(query: str) -> set[str]:
    return set(re.findall(r"(?<![\w.?$:-])([A-Za-z][\w.-]*):(?=[\w%])", _mask(query)))


def runnable(select: str, declares: dict[str, str], path: str | None = None,
             classes: list[str] | None = None, target_select: str | None = None) -> dict[str, Any]:
    """A constraint's sh:select as a query that runs: the declared PREFIXes it uses, $PATH replaced by
    the shape's path, and $this bound to the shape's targets (SHACL pre-binds it; a plain query does not).
    """
    text = textwrap.dedent(select.replace("\t", "    ")).strip()
    if path:
        text = text.replace("$PATH", f"<{path}>")
    focus = None
    if classes:
        names = sorted(classes)
        if len(names) == 1:
            focus = f"$this a <{names[0]}> ."
        else:
            focus = f"VALUES ?focusClass {{ {' '.join(f'<{c}>' for c in names)} }} $this a ?focusClass ."
    extra_prefixes = ""
    if not focus and target_select:
        target = textwrap.dedent(target_select.replace("\t", "    ")).strip()
        extra_prefixes = "".join(m.group(0).strip() + "\n" for m in _PREFIX_LINE.finditer(target))
        focus = "{ " + _PREFIX_LINE.sub("", target).strip() + "\n}"
    if focus:
        mask = _mask(text)
        where = re.search(r"(?i)\bWHERE\s*\{", mask) or re.search(r"\{", mask)
        if where:
            text = f"{text[:where.end()]}\n  {focus}{text[where.end():]}"
    own = {m.group(1) for m in _PREFIX_LINE.finditer(text)}
    header = ""
    for m in _PREFIX_LINE.finditer(extra_prefixes):
        if m.group(1) not in own:
            own.add(m.group(1))
            header += m.group(0)
    used = _used(header + text) - own
    header += "".join(f"PREFIX {p}: <{declares[p]}>\n" for p in sorted(used & set(declares)))
    out: dict[str, Any] = {"query": header + text}
    if used - set(declares):
        out["undeclared_prefixes"] = sorted(used - set(declares))
    try:
        query_form(out["query"])
    except NotReadOnly as e:
        out["does_not_parse"] = str(e)
    return out


# ---------------------------------------------------------------- tools

class Schema:
    def __init__(self, client: Client):
        self.client = client

    async def run(self, env: str, query: str) -> Answer:
        a = await self.client.query(env, "ERA-Onto", used_prefixes(query) + query, max_rows=MAX_ROWS,
                                    max_bytes=MAX_BYTES)
        if a.truncated:
            raise Incomplete(f"the answer of ERA-Onto was cut at {MAX_ROWS:,} rows or {MAX_BYTES:,} bytes")
        return a

    # ------------------------------------------------------------ class_profile

    async def class_profile(self, cls: str, register: str | None, include_deprecated: bool, env: str) -> dict:
        if env not in ENVS:
            return gap("bad_request", f"env is one of {', '.join(ENVS)}")
        if register and register.lower() not in PARAMETER_REGISTERS:
            return gap("bad_request", f"register is one of {', '.join(PARAMETER_REGISTERS)}")
        register = register.lower() if register else None
        target = iri(cls)
        try:
            return await self._class_profile(target, register, include_deprecated, env)
        except EndpointError as e:
            return unreachable(e)
        except Incomplete as e:
            return gap("not_reachable", str(e), reason="truncated")

    async def _class_profile(self, target: str, register: str | None, include_deprecated: bool, env: str) -> dict:
        t = ref(target)
        hops = " ".join(f"era:{h}" for h in HOPS)
        head = await self.run(env, f"""SELECT ?field ?v ?via WHERE {{ GRAPH <{ONTOLOGY}> {{
  {{ {t} a owl:Class BIND("class" AS ?field) BIND({t} AS ?v) }}
  UNION {{ {t} rdfs:subClassOf+ ?v FILTER(isIRI(?v) && ?v != {t}) BIND("super" AS ?field) }}
  UNION {{ {t} rdfs:label ?v FILTER(LANGMATCHES(LANG(?v), "en") || LANG(?v) = "") BIND("label" AS ?field) }}
  UNION {{ {t} rdfs:comment|skos:definition ?v FILTER(LANGMATCHES(LANG(?v), "en") || LANG(?v) = "") BIND("definition" AS ?field) }}
  UNION {{ {t} owl:deprecated true BIND("deprecated" AS ?field) BIND(true AS ?v) }}
  UNION {{ VALUES ?via {{ {hops} }} ?via rdfs:range {t} ; rdfs:domain ?d .
          OPTIONAL {{ ?d owl:unionOf/rdf:rest*/rdf:first ?m }} BIND(COALESCE(?m, ?d) AS ?v) FILTER(isIRI(?v))
          BIND("reached" AS ?field) }} }} }}""")
        fields: dict[str, list] = {}
        reached: dict[str, set[str]] = {}
        for r in head.rows:
            if r["field"] == "reached":
                reached.setdefault(short(r["via"]), set()).add(short(r["v"]))
            else:
                fields.setdefault(r["field"], []).append(_value(r["v"]))
        if "class" not in fields:
            return gap("no_match", f"{target} is not a class in {env} graph/ontology", provenance=head.provenance)
        supers = sorted(set(fields.get("super", [])))
        props = await self.run(env, self._properties_query([target, *supers]))
        provenance = [head.provenance, props.provenance]

        hop_classes: dict[str, str] = {}  # range class -> the hop property
        for r in props.rows:
            name = r["p"].removeprefix(ERA)
            if name in HOPS and r.get("deprecated") is not True:
                for c in _split(r.get("range")):
                    hop_classes[c] = short(r["p"])
        wanted = " ".join(ref(c) for c in sorted({target, *supers, *hop_classes}))
        cards_q = f"""SELECT ?kind ?cls ?path ?shape ?min ?max ?severity ?extra WHERE {{ GRAPH <{SHACL_GRAPH}> {{
  VALUES ?cls {{ {wanted} }}
  {{ ?ns sh:targetClass ?cls ; sh:property ?shape . ?shape sh:path ?path FILTER(isIRI(?path))
     BIND("property" AS ?kind)
     OPTIONAL {{ ?shape sh:minCount ?min }} OPTIONAL {{ ?shape sh:maxCount ?max }}
     OPTIONAL {{ ?shape sh:severity ?severity }} }}
  UNION {{ ?ns sh:target ?tg ; sh:property ?shape . ?shape era:affectedClass ?cls ; sh:path ?path FILTER(isIRI(?path))
     BIND("conditional" AS ?kind) BIND(?ns AS ?extra)
     OPTIONAL {{ ?shape sh:minCount ?min }} OPTIONAL {{ ?shape sh:maxCount ?max }}
     OPTIONAL {{ ?shape sh:severity ?severity }} }}
  UNION {{ ?owner sh:sparql ?shape . ?shape era:affectedClass ?cls ; era:affectedProperty ?path BIND("rule" AS ?kind) }}
  UNION {{ ?shape sh:targetClass ?cls BIND("node" AS ?kind) OPTIONAL {{ ?shape sh:closed ?extra }} }} }} }}"""
        jobs = [self.run(env, cards_q)]
        if hop_classes:
            jobs.append(self.run(env, self._properties_query(sorted(hop_classes))))
        answers = await asyncio.gather(*jobs)
        provenance += [a.provenance for a in answers]
        cards, hop_rows = answers[0], answers[1].rows if hop_classes else []

        counts: dict[tuple[str, str], dict[str, list]] = {}  # (class, path) -> condition -> [min, max]
        rules: dict[tuple[str, str], set[str]] = {}
        nodes: dict[str, bool] = {}
        conditional: dict[tuple[str, str], set[str]] = {}  # (class, path) -> SPARQL-targeted node shapes
        for r in cards.rows:
            kind, c = r["kind"], r["cls"]
            if kind == "node":
                if c == target or c in supers:
                    nodes[short(r["shape"])] = nodes.get(short(r["shape"]), False) or r.get("extra") is True
                continue
            key = (c, r["path"])
            if kind == "rule":
                rules.setdefault(key, set()).add(r["shape"])
                continue
            severity = _local(r.get("severity") or "Violation")
            condition = "" if severity == "Violation" else severity
            if kind == "conditional":
                conditional.setdefault(key, set()).add(_local(r["extra"]))
                condition = " ".join(filter(None, [condition, "only for " + _local(r["extra"])]))
            lo, hi = r.get("min"), r.get("max")
            if lo is None and hi is None:
                continue
            card = counts.setdefault(key, {}).setdefault(condition, [0, None])
            card[0] = max(card[0], lo or 0)
            if hi is not None:
                card[1] = hi if card[1] is None else min(card[1], hi)

        def entries(rows: list[dict], classes: list[str]) -> tuple[list[dict], int, set[str]]:
            by_property: dict[str, dict] = {}
            for r in rows:
                if r["on"] in classes:
                    by_property.setdefault(r["p"], []).append(r)
            out, deprecated, seen = [], 0, set()
            for p, hits in sorted(by_property.items()):
                seen.add(p)
                r = hits[0]
                if r.get("deprecated") is True:
                    deprecated += 1
                    if not include_deprecated:
                        continue
                e: dict[str, Any] = {"p": short(p)}
                label = _value(r.get("label"))
                if label:
                    e["label"] = label
                ranges = sorted({short(x) for h in hits for x in _split(h.get("range"))})
                if ranges:
                    e["range"] = ranges[0] if len(ranges) == 1 else ranges
                if r.get("scheme"):
                    e["scheme"] = r["scheme"].removeprefix(ERA + "concepts/")
                for key, column in (("rinf", "rinf"), ("eratv", "eratv"), ("d2", "d2")):
                    values = sorted(_split(r.get(column)))
                    if values:
                        e[key] = values[0] if len(values) == 1 else values
                if r.get("rcc") is True:
                    e["rcc"] = True
                if register and register not in e:
                    continue
                found: dict[str, list] = {}
                for c in classes:
                    for condition, (lo, hi) in counts.get((c, p), {}).items():
                        card = found.setdefault(condition, [0, None])
                        card[0] = max(card[0], lo)
                        if hi is not None:
                            card[1] = hi if card[1] is None else min(card[1], hi)
                if found:
                    e["card"] = "; ".join(f"{lo}..{'*' if hi is None else hi}" + (f" ({c})" if c else "")
                                          for c, (lo, hi) in sorted(found.items()))
                targeted = set().union(*(conditional.get((c, p), set()) for c in classes))
                if targeted:
                    e["conditional_shapes"] = sorted(targeted)
                n = len(set().union(*(rules.get((c, p), set()) for c in classes)))
                if n:
                    e["sparql_rules"] = n
                own = {h["on"] for h in hits}
                if classes[0] not in own:
                    e["from"] = short(sorted(own)[0])
                if r.get("deprecated") is True:
                    e["deprecated"] = True
                    if r.get("replacedBy"):
                        e["replaced_by"] = short(r["replacedBy"])
                out.append(e)
            return out, deprecated, seen

        properties, deprecated, declared = entries(props.rows, [target, *supers])
        one_hop = []
        for c, via in sorted(hop_classes.items(), key=lambda x: x[1]):
            sub, dep, _ = entries(hop_rows, [c])
            deprecated += dep
            one_hop.append({"via": via, "class": short(c), "properties": sub})
        # Paths the class's shapes constrain although the ontology gives them no such domain.
        shape_only = []
        for p in sorted({p for (c, p) in counts if c == target or c in supers} - declared):
            found = {cond: card for c in [target, *supers] for cond, card in counts.get((c, p), {}).items()}
            shape_only.append({"p": short(p), "card": "; ".join(
                f"{lo}..{'*' if hi is None else hi}" + (f" ({cond})" if cond else "")
                for cond, (lo, hi) in sorted(found.items()))})

        out: dict[str, Any] = {"class": short(target), "iri": target}
        if fields.get("label"):
            out["label"] = sorted(fields["label"])[0]
        if fields.get("definition"):
            out["definition"] = sorted(fields["definition"])[0]
        if fields.get("deprecated"):
            out["deprecated"] = True
        out["superclasses"] = [short(s) for s in supers]
        if reached:
            out["one_hop_from"] = [{"via": v, "on": sorted(c)} for v, c in sorted(reached.items())]
        out["node_shapes"] = sorted(n.rsplit("/", 1)[-1] for n in nodes)
        out["closed"] = any(nodes.values())
        out["properties"] = properties
        if one_hop:
            out["one_hop"] = one_hop
        if shape_only and not register:
            out["shape_only"] = shape_only
        out["deprecated_properties"] = {"count": deprecated, "included": include_deprecated}
        out["reading"] = ("p: property; scheme: under era:concepts/; rinf, eratv, d2: register numbers; card: "
                          "min..max in the shapes (Violation unless said), absent when no shape counts it; "
                          "from: inherited; sparql_rules: SPARQL constraints naming it; conditional_shapes: shapes that "
                          "check it only on the instances a SPARQL target selects (see shapes).")
        if register:
            out["register_filter"] = register
        out["provenance"] = provenance
        return out

    def _properties_query(self, classes: list[str]) -> str:
        values = " ".join(ref(c) for c in classes)
        return f"""SELECT ?on ?p (SAMPLE(?l) AS ?label) (GROUP_CONCAT(DISTINCT STR(?rm); separator=" | ") AS ?range)
  (SAMPLE(?s) AS ?scheme) (GROUP_CONCAT(DISTINCT STR(?ri); separator=" | ") AS ?rinf)
  (GROUP_CONCAT(DISTINCT STR(?ei); separator=" | ") AS ?eratv) (GROUP_CONCAT(DISTINCT STR(?di); separator=" | ") AS ?d2)
  (SAMPLE(?u) AS ?rcc) (MAX(?dep) AS ?deprecated) (SAMPLE(?rep) AS ?replacedBy) WHERE {{ GRAPH <{ONTOLOGY}> {{
  VALUES ?on {{ {values} }}
  {{ ?p rdfs:domain ?on }} UNION {{ ?p rdfs:domain/owl:unionOf/rdf:rest*/rdf:first ?on }}
  OPTIONAL {{ ?p rdfs:label ?l FILTER(LANGMATCHES(LANG(?l), "en") || LANG(?l) = "") }}
  OPTIONAL {{ ?p rdfs:range ?r OPTIONAL {{ ?r owl:unionOf/rdf:rest*/rdf:first ?m }} OPTIONAL {{ ?r owl:onDatatype ?dt }}
             BIND(COALESCE(?m, ?dt, ?r) AS ?rm) FILTER(isIRI(?rm)) }}
  OPTIONAL {{ ?p era:inSkosConceptScheme ?s }} OPTIONAL {{ ?p era:rinfIndex ?ri }} OPTIONAL {{ ?p era:eratvIndex ?ei }}
  OPTIONAL {{ ?p era:tsiOPEAppendixD2Index ?di }} OPTIONAL {{ ?p era:usedInRCCCalculations ?u }}
  OPTIONAL {{ ?p owl:deprecated ?dep }} OPTIONAL {{ ?p dct:isReplacedBy ?rep }} }} }} GROUP BY ?on ?p"""

    # ------------------------------------------------------------ shapes

    async def shapes(self, target: str, env: str, queries: bool, offset: int, limit: int) -> dict:
        if env not in ENVS:
            return gap("bad_request", f"env is one of {', '.join(ENVS)}")
        t = iri(target)
        try:
            return await self._shapes(t, env, queries, max(0, offset), limit)
        except EndpointError as e:
            return unreachable(e)
        except Incomplete as e:
            return gap("not_reachable", str(e), reason="truncated")

    async def _shapes(self, target: str, env: str, queries: bool, offset: int, limit: int) -> dict:
        t = ref(target)
        kinds = await self.run(env, f"""SELECT DISTINCT ?as ?super WHERE {{
  {{ GRAPH <{SHACL_GRAPH}> {{
    {{ {t} sh:path|sh:targetClass|sh:target|sh:property|sh:sparql|sh:select ?x BIND("shape" AS ?as) }}
    UNION {{ ?x sh:targetClass {t} BIND("class" AS ?as) }}
    UNION {{ ?x era:affectedClass {t} BIND("class" AS ?as) }}
    UNION {{ ?x sh:path {t} BIND("property" AS ?as) }}
    UNION {{ ?x era:affectedProperty {t} BIND("property" AS ?as) }} }} }}
  UNION {{ GRAPH <{ONTOLOGY}> {{ {t} rdfs:subClassOf+ ?sup FILTER(isIRI(?sup) && ?sup != {t}) }}
          GRAPH <{SHACL_GRAPH}> {{ ?super sh:targetClass ?sup }} BIND("inherited" AS ?as) }} }}""")
        found = {r["as"] for r in kinds.rows}
        kind = next((k for k in ("shape", "class", "property") if k in found), None)
        inherited = sorted({r["super"] for r in kinds.rows if r["as"] == "inherited"})
        if kind is None:
            return gap("no_match", f"no shape in {env} graph/shacl is, targets or checks {target}"
                       + (f"; its superclasses have {', '.join(map(short, inherited))}" if inherited else ""),
                       provenance=kinds.provenance)

        details, edges = await asyncio.gather(self.run(env, self._details_query(kind, t)), self.run(env, EDGES))
        declares_a = await self.run(env, f"""SELECT DISTINCT ?prefix ?namespace WHERE {{ GRAPH <{SHACL_GRAPH}> {{
  ?o sh:declare ?d . ?d sh:prefix ?prefix ; sh:namespace ?namespace }} }}""")
        declares = {str(_value(r["prefix"])): str(_value(r["namespace"])) for r in declares_a.rows}
        property_shapes, listed, reached = applied_shapes(edges.rows)

        data: dict[str, dict[str, dict[str, list]]] = {k: {} for k in ("ps", "ns", "c", "owner")}
        listing: dict[str, set[str]] = {}
        owners: dict[str, set[str]] = {}
        for r in details.rows:
            k, x, p, o = r["k"], r["x"], r.get("p"), r["o"]
            if k == "list":
                listing.setdefault(x, set()).add(o)
            elif k == "own":
                owners.setdefault(x, set()).add(o)
            else:
                values = data[k].setdefault(x, {}).setdefault(p, [])
                o = _value(o) if not (isinstance(o, dict) and o.get("lang") not in (None, "en")) else None
                if o is not None and o not in values:
                    values.append(o)

        def one(d: dict, name: str, default: Any = None) -> Any:
            values = d.get(SH + name) or d.get(ERA + name)
            return values[0] if values else default

        def name(shape: str) -> str:
            return "(blank node)" if shape.startswith("_:") else short(shape)

        def severity(d: dict) -> str:
            return _local(one(d, "severity", "Violation"))

        # Property shapes, one row each, however many node shapes list them; unapplied ones first.
        rows = []
        for shape, d in data["ps"].items():
            if SH + "path" not in d:
                continue
            path = one(d, "path")
            row: dict[str, Any] = {"shape": name(shape),
                                   "path": "(property path expression)" if path.startswith("_:") else short(path),
                                   "severity": severity(d), "applied": shape in reached}
            checks = {}
            for key in ("minCount", "maxCount", "datatype", "class", "nodeKind", "pattern", "minInclusive",
                        "maxInclusive", "minExclusive", "maxExclusive", "minLength", "maxLength", "uniqueLang",
                        "hasValue"):
                v = one(d, key)
                if v is not None:
                    checks[key] = short(v) if isinstance(v, str) else v
            other = sorted(k for k in ("in", "or", "and", "xone", "not", "node", "qualifiedValueShape") if SH + k in d)
            if other:
                checks["also"] = other
            row["checks"] = checks
            message = one(d, "message")
            if message:
                row["message"] = message
            row["node_shapes"] = sorted(name(n).rsplit("/", 1)[-1] for n in listing.get(shape, []))
            if shape in reached and shape not in listed:
                row["reached_without_sh_property"] = True
            rows.append((row["applied"], str(path), shape, row))
        rows.sort(key=lambda r: r[:3])
        unapplied = [name(s) if not s.startswith("_:") else f"(blank node on {short(p)})"
                     for applied, p, s, _ in rows if not applied]

        nodes = []
        for shape, d in sorted(data["ns"].items()):
            if SH + "path" in d:
                continue
            node: dict[str, Any] = {"shape": name(shape), "severity": severity(d), "applied": shape in reached,
                                    "target_classes": sorted(map(short, d.get(SH + "targetClass", []))),
                                    "property_shapes": len(d.get(SH + "property", [])),
                                    "sparql_constraints": len(d.get(SH + "sparql", []))}
            if SH + "target" in d:
                node["sparql_target"] = True
            if one(d, "closed") is True:
                node["closed"] = True
            nodes.append(node)

        constraints = []
        for c, d in data["c"].items():
            # one entry per constraint and severity; $PATH constraints are one per path
            hosts = sorted(owners.get(c, []))
            groups: dict[tuple, list[str]] = {}
            select = one(d, "select")
            for h in hosts:
                info = data["owner"].get(h, {})
                path = one(info, "path") if select and "$PATH" in select else None
                groups.setdefault((severity(info), path), []).append(h)
            for (sev, path), shapes_of in sorted(groups.items(), key=str):
                constraints.append((c, d, sev, path, shapes_of))
        constraints.sort(key=lambda x: (str(sorted((x[1].get(ERA + "affectedProperty") or [""]))), x[0], str(x[3])))

        budget = QUERY_BUDGET
        sparql = []
        for c, d, sev, path, hosts in constraints[offset:offset + limit]:
            entry: dict[str, Any] = {"constraint": name(c), "on": [name(h).rsplit("/", 1)[-1] for h in hosts],
                                     "severity": sev}
            declared = one(d, "severity")
            if declared and _local(declared) != sev:
                entry["severity_written_on_constraint"] = _local(declared)  # SHACL reports the shape's
            affected = sorted(map(short, d.get(ERA + "affectedProperty", [])))
            if affected:
                entry["properties"] = affected
            if path:
                entry["path"] = short(path)
            message = one(d, "message") or next((one(data["owner"].get(h, {}), "message") for h in hosts), None)
            if message:
                entry["message"] = message
            select = one(d, "select")
            if queries and select:
                classes = sorted({c for h in hosts for c in data["owner"].get(h, {}).get(SH + "targetClass", [])})
                if kind == "class" and target in classes:
                    classes = [target]
                target_select = next((s for h in hosts for s in data["owner"].get(h, {}).get(SH + "target", [])), None)
                built = runnable(select, declares, path, classes, target_select)
                if len(built["query"]) <= budget:
                    budget -= len(built["query"])
                    entry.update(built)
                    if not classes and not target_select:
                        entry["unbound_focus"] = True  # no target known: $this ranges over everything
                else:
                    entry["query_omitted"] = "answer size: ask for this shape alone, or page with offset"
            sparql.append(entry)

        out: dict[str, Any] = {"target": short(target), "kind": kind}
        if kind == "shape" and not rows and not nodes and not sparql:
            return gap("no_match", f"{target} is in {env} graph/shacl but is no node, property or constraint shape "
                       "this tool reads", provenance=kinds.provenance)
        out["counts"] = {"property_shapes": len(rows), "unapplied": len(unapplied), "node_shapes": len(nodes),
                         "sparql_constraints": len(constraints)}
        if unapplied:
            out["unapplied"] = unapplied[:100]
            out["unapplied_note"] = ("No shape with a target reaches these, so SHACL never applies them: "
                                     "data that breaks them passes validation.")
        if nodes:
            out["node_shapes"] = nodes
        if inherited:
            out["inherited_node_shapes"] = [short(s) for s in inherited]
        out["property_shapes"] = [r[3] for r in rows[offset:offset + limit]]
        out["sparql_constraints"] = sparql
        if queries and sparql:
            out["query_note"] = ("Queries are rebuilt from sh:declare and sh:select with $this bound to the "
                                 "targets; each row returned is a violation. Run them on a data repository "
                                 "(rinf-plus, ERATV-KG, ...), and add a LIMIT.")
        more = offset + limit < max(len(rows), len(constraints))
        out["truncated"] = more
        if more:
            out["next_offset"] = offset + limit
        out["graph_totals"] = {
            "property_shapes": len(property_shapes),
            "not_listed_by_sh_property": len(property_shapes - listed),
            "unapplied": len(property_shapes - reached),
        }
        out["provenance"] = [kinds.provenance, details.provenance, edges.provenance, declares_a.provenance]
        return out

    def _details_query(self, kind: str, t: str) -> str:
        """The triples of the selected property shapes (?k ps), node shapes (ns) and constraints (c), who
        lists and owns them. One query, so blank node labels agree across its rows."""
        if kind == "class":
            ns = (f"{{ ?x sh:targetClass {t} }} UNION "
                  f"{{ ?x sh:target ?tg ; sh:sparql|sh:property ?y . ?y era:affectedClass {t} }}")
            ps = f"""{{ SELECT DISTINCT ?shape WHERE {{ GRAPH <{SHACL_GRAPH}> {{
    {{ ?n sh:targetClass {t} ; sh:property ?shape }}
    UNION {{ ?n sh:target ?tg ; sh:sparql|sh:property ?y . ?y era:affectedClass {t} . ?n sh:property ?shape }}
    UNION {{ ?shape era:affectedClass {t} ; sh:path ?any }} }} }} }}"""
            own = f"""{{ SELECT DISTINCT ?own ?c WHERE {{ GRAPH <{SHACL_GRAPH}> {{
    {{ ?own sh:targetClass {t} ; sh:sparql ?c }}
    UNION {{ ?own sh:target ?tg ; sh:sparql ?c . ?c era:affectedClass {t} }}
    UNION {{ ?n sh:targetClass {t} ; sh:property ?own . ?own sh:sparql ?c }}
    UNION {{ ?own era:affectedClass {t} ; sh:path ?any ; sh:sparql ?c }} }} }} }}"""
        elif kind == "property":
            ns = None
            ps = f"""{{ SELECT DISTINCT ?shape WHERE {{ GRAPH <{SHACL_GRAPH}> {{ ?shape sh:path {t} }} }} }}"""
            own = f"""{{ SELECT DISTINCT ?own ?c WHERE {{ GRAPH <{SHACL_GRAPH}> {{
    {{ ?c era:affectedProperty {t} . ?own sh:sparql ?c }} UNION {{ ?own sh:path {t} ; sh:sparql ?c }} }} }} }}"""
        else:
            ns = f"VALUES ?x {{ {t} }} FILTER NOT EXISTS {{ ?x sh:path ?any }} FILTER NOT EXISTS {{ ?x sh:select ?q }}"
            ps = f"""{{ SELECT DISTINCT ?shape WHERE {{ GRAPH <{SHACL_GRAPH}> {{
    {{ {t} sh:property ?shape }} UNION {{ VALUES ?shape {{ {t} }} ?shape sh:path ?any }} }} }} }}"""
            own = f"""{{ SELECT DISTINCT ?own ?c WHERE {{ GRAPH <{SHACL_GRAPH}> {{
    {{ VALUES ?own {{ {t} }} ?own sh:sparql ?c }} UNION {{ {t} sh:property ?own . ?own sh:sparql ?c }}
    UNION {{ VALUES ?c {{ {t} }} ?own sh:sparql ?c }} }} }} }}"""
        branches = [
            f'{ps} ?shape ?p ?o BIND(?shape AS ?x) BIND("ps" AS ?k)',
            f'{ps} ?o sh:property ?shape BIND(?shape AS ?x) BIND("list" AS ?k)',
            f'{own} BIND(?c AS ?x) BIND(?own AS ?o) BIND("own" AS ?k)',
            f'{own} ?c ?p ?o BIND(?c AS ?x) BIND("c" AS ?k)',
            f'''{own} {{ VALUES ?p {{ sh:severity sh:targetClass sh:path sh:message }} ?own ?p ?o }}
    UNION {{ ?n sh:property ?own ; sh:targetClass ?o BIND(sh:targetClass AS ?p) }}
    UNION {{ ?own sh:target/sh:select ?o BIND(sh:target AS ?p) }}
    UNION {{ ?n sh:property ?own ; sh:target/sh:select ?o BIND(sh:target AS ?p) }}
    BIND(?own AS ?x) BIND("owner" AS ?k)''',
        ]
        if ns:
            branches.append(f'{{ SELECT DISTINCT ?x WHERE {{ GRAPH <{SHACL_GRAPH}> {{ {ns} }} }} }} ?x ?p ?o BIND("ns" AS ?k)')
        union = "\n  UNION ".join(f"{{ {b} }}" for b in branches)
        return f"SELECT ?k ?x ?p ?o WHERE {{ GRAPH <{SHACL_GRAPH}> {{\n  {union} }} }}"
