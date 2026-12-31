"""The edits between two releases of the ERA ontology as operations of the OWL Change Ontology (OCH,
https://w3id.org/def/och), and the link from each change log entry to those that carry it out (chg:operation).

changelog_records.py calls operations() and writes data/och-operations.ttl. It is a file of its own on purpose: OCH's
properties are object properties, so its data makes classes and properties of the ontology individuals (punning). The
change log keeps them out of its logic; load this file only where the operations are needed.

What is compared: the classes and the object, datatype and annotation properties with an ERA IRI; their domain, range,
subclass, subproperty, inverse, equivalent and disjoint axioms with a named term; characteristics; and deprecation. Not
labels and notes (OCH has no operation for them), nor axioms with a class expression, nor ranges of annotation properties. Terms marked era:usedInTelematics that
a release adds as a bundle, without naming them in an entry, are left out and counted.

An entry is linked to an operation only when it says so. It changes the ontology, it is about the operation's term, and:
for a term added or removed, its type is one that adds or removes terms; for an axiom of a term that stays, its text names
the other term of the axiom, or the kind of axiom ("domain", "range", ...). It must be the only such entry of the release.
Otherwise there is no link: better a missing link than a wrong one.
"""
import collections, hashlib

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS

OCH = Namespace("https://w3id.org/def/och#")
CHG = Namespace("http://data.europa.eu/dy6/def/chg/")
DCAT_ = "http://www.w3.org/ns/dcat#"
ERA = "http://data.europa.eu/949/"
ONTOLOGY_COMPONENT = URIRef("http://data.europa.eu/dy6/id/concepts/changelog-components/ontology")
FIRST = "v3.3.4"      # the operations start after this release: before it, most edits have no entry (evaluated on v3.1.2 to v3.3.4)
KINDS = {OWL.Class: "Class", OWL.ObjectProperty: "ObjectProperty", OWL.DatatypeProperty: "DataProperty",
         OWL.AnnotationProperty: "Property"}
CHARACTERISTICS = {OWL[c]: OCH[c] for c in ("FunctionalProperty", "SymmetricProperty", "AsymmetricProperty", "ReflexiveProperty",
                                            "IrreflexiveProperty", "InverseFunctionalProperty", "TransitiveProperty")}
# predicate -> the names OCH gives to the operation, and to its source and target properties
RELATIONS = {RDFS.subClassOf: ("SubClass", "SubClass"), RDFS.subPropertyOf: ("SubPropertyOf", "SubProperty"),
             OWL.equivalentClass: ("EquivalentClass",) * 2, OWL.equivalentProperty: ("EquivalentProperty",) * 2,
             OWL.inverseOf: ("InverseProperty",) * 2, OWL.propertyDisjointWith: ("DisjointProperty",) * 2}


WORDS = {RDFS.domain: "domain", RDFS.range: "range", RDFS.subClassOf: "subclass", RDFS.subPropertyOf: "subpropert",
         OWL.inverseOf: "inverse", OWL.equivalentClass: "equivalent", OWL.equivalentProperty: "equivalent",
         OWL.propertyDisjointWith: "disjoint", "deprecated": "deprecat", "kind": "property"}
CT = "http://data.europa.eu/dy6/id/concepts/change-types/"
TERM_TYPES = {URIRef(CT + x) for x in ("added", "removed", "renamed", "moved")}


def local(x):
    return str(x).rsplit("/", 1)[-1].rsplit("#", 1)[-1]


def axioms(g, rename):
    """What the diff compares, as a set of (term, what, value); the terms renamed carry their new IRI."""
    out, kind = set(), {}
    new = lambda x: rename.get(x, x)
    for t, k in KINDS.items():
        for s in g.subjects(RDF.type, t):
            if str(s).startswith(ERA):
                kind.setdefault(new(s), k)
    for s in {s for t in KINDS for s in g.subjects(RDF.type, t) if str(s).startswith(ERA)}:
        for p, o in g.predicate_objects(s):
            if p == RDF.type and o in CHARACTERISTICS:
                out.add((new(s), "characteristic", CHARACTERISTICS[o]))
            elif p == OWL.deprecated and str(o).lower() in ("true", "1"):
                out.add((new(s), "deprecated", None))
            elif isinstance(o, URIRef) and (p in RELATIONS or p in (RDFS.domain, RDFS.range)):
                out.add((new(s), p, new(o)))
    return kind, out


def describe(kind, add, s, what, o):
    """One added or removed axiom -> the OCH class of the operation, and its property values."""
    verb, past, prep = ("Add", "added", "To") if add else ("Remove", "removed", "From")
    if what == "characteristic":
        return f"{verb}Characteristic", {f"{past}Characteristic": o, f"{past}Characteristic{prep}Property": s}
    if what == "deprecated":
        return ("DeprecateEntity", {"deprecatedEntity": s}) if add else ("RevokeDeprecate", {"undeprecatedElement": s})
    if what == RDFS.domain:
        return f"{verb}Domain", {f"{past}Domain": o, f"{past}Domain{prep}Property": s}
    if what == RDFS.range:
        data = kind.get(s) == "DataProperty"
        cls = f"{verb}Range" + {"DataProperty": "DataProperty", "ObjectProperty": "ObjectProperty"}.get(kind.get(s), "")
        return cls, {f"{past}{'Data' if data else 'Object'}Range": o, f"{past}Range{prep}Property": s}
    op, role = RELATIONS[what]
    return f"{verb}{op}", {f"source{verb}{role}": s, f"target{verb}{role}": o}


def says(log, entry, whole, what, other):
    """Does the entry tell of this operation? See the module's description."""
    if whole:
        return bool(TERM_TYPES & set(log.objects(entry, CHG.changeType)))
    text = str(log.value(entry, DCTERMS.description)).lower()
    return WORDS.get(what, "functional" if what == "characteristic" else "\0") in text or (other is not None and local(other).lower() in text)


def operations(log, ontology_of, newest, key):
    """The graph of the operations of every release after FIRST up to newest, and the counts of each release.
    ontology_of(tag) gives the ontology of a release, or None."""
    g, report = Graph(), {}
    for p, ns in (("och", OCH), ("chg", CHG), ("era", Namespace(ERA)), ("dct", DCTERMS), ("owl", OWL)):
        g.bind(p, ns)
    tags = {str(v): s for s, v in log.subject_objects(URIRef(DCAT_ + "version")) if "-rc." not in str(v)}
    for tag in sorted((t for t in tags if key(FIRST) < key(t) <= key(newest)), key=key):
        rel, prev = tags[tag], log.value(tags[tag], URIRef(DCAT_ + "previousVersion"))
        before, after = ontology_of(str(log.value(prev, URIRef(DCAT_ + "version")))), ontology_of(tag)
        if before is None or after is None:
            continue
        entries = [c for s in log.subjects(CHG.releasedIn, rel) for c in log.subjects(DCTERMS.isPartOf, s)]
        about = {c: {o for p in ("affectedClass", "affectedProperty", "affectedAnnotation") for o in log.objects(c, CHG[p])}
                 for c in entries if (c, CHG.component, ONTOLOGY_COMPONENT) in log}
        named = set().union(*about.values()) if about else set()
        renames = {}
        for c in entries:
            for r in log.objects(c, CHG.replacement):
                old, new = log.value(r, CHG.replacedTerm), list(log.objects(r, CHG.replacingTerm))
                if len(new) == 1 and any((old, RDF.type, k) in before for k in KINDS) and any((new[0], RDF.type, k) in after for k in KINDS):
                    renames[old] = (new[0], c)
        k0, a0 = axioms(before, {o: n for o, (n, _) in renames.items()})
        k1, a1 = axioms(after, {})
        bundle = {t for t in k1.keys() - k0.keys() if t not in named and any("usedInTelematics" in str(p) for p in after.predicates(t))}
        switched = {t for t in k0.keys() & k1.keys() if k0[t] != k1[t]}      # a datatype property made an object property
        found = [("RenameEntity", {"outdatedEntityName": o, "renamedEntityName": n}, n, "renamed", None, c) for o, (n, c) in renames.items()]
        for add, ts, kind in ((True, (k1.keys() - k0.keys() - bundle) | switched, k1), (False, (k0.keys() - k1.keys()) | switched, k0)):
            verb, past = ("Add", "added") if add else ("Remove", "removed")
            found += [(f"{verb}{kind[t]}", {f"{past}{kind[t]}": t}, t, "kind" if t in switched else "term", None, None) for t in ts]
        for add, axs, kind in ((True, a1 - a0, k1), (False, a0 - a1, k0)):
            found += [(*describe(kind, add, s, w, o), s, w, o, None) for s, w, o in axs
                      if s not in bundle and not (w == RDFS.range and kind.get(s) == "Property")]
        base = URIRef(f"{ERA}id/changelog/{tag}/operations")
        g.add((base, RDF.type, OCH.Changelog))
        g.add((base, RDFS.label, Literal(f"Edits to the ERA ontology from {log.value(prev, URIRef(DCAT_ + 'version'))} to {tag}", lang="en")))
        g.add((base, OCH.prevVersion, prev))
        g.add((base, OCH.newVersion, rel))
        n = collections.Counter(bundle=len(bundle))
        for cls, props, term, what, other, entry in found:
            text = cls + "|" + "|".join(f"{p}={v}" for p, v in sorted(props.items()))
            op = URIRef(f"{base}/{hashlib.sha1(text.encode()).hexdigest()[:8]}")
            assert (op, RDF.type, None) not in g, text
            g.add((op, RDF.type, OCH[cls]))
            g.add((op, OCH.fromChangelog, base))
            for p, v in props.items():
                g.add((op, OCH[p], v))
            n["operations"] += 1
            if entry is None:
                whole = what == "term" or term not in k0 or term not in k1      # the term itself comes or goes, with its axioms
                c = [c for c, ts in about.items() if term in ts and says(log, c, whole, what, other)]
                entry = c[0] if len(c) == 1 else None
            if entry is not None:
                g.add((entry, CHG.operation, op))
                n["linked"] += 1
        n["entries"] = len({s for s, o in g.subject_objects(CHG.operation) if str(o).startswith(str(base) + "/")})
        report[tag] = dict(n)
    return g, report


def turtle(g):
    text = g.serialize(format="turtle")
    return text.decode() if isinstance(text, bytes) else text


if __name__ == "__main__":      # a look at the result, without writing it
    import pathlib, sys
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import build_changelog as b
    here = pathlib.Path(__file__).resolve().parent.parent
    log = Graph().parse(here / "data" / "changelog.ttl")
    prior = b.PriorOntologies(here / ".sources", collections.defaultdict(list))
    now = Graph().parse(here / ".sources" / "ontology.ttl")
    g, report = operations(log, lambda t: now if t == b.PINNED_REF else prior.graph(t), b.PINNED_REF, b.semver_key)
    short = lambda x: str(x).replace(ERA, "era:").rsplit("#", 1)[-1]
    for c in sorted({s for s in g.subjects(CHG.operation)}):
        print("\n*", str(c).split("changelog/")[1], str(log.value(c, DCTERMS.description))[:420])
        for o in sorted(g.objects(c, CHG.operation)):
            print("    ", short(g.value(o, RDF.type)), {short(p): short(v) for p, v in g.predicate_objects(o) if p not in (RDF.type, OCH.fromChangelog)})
    for tag, n in report.items():
        print(tag, n)
