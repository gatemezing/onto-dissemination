"""OWL 2 DL consistency check with HermiT: ERA Ontology v4.0.0-rc.4 + the draft capacity terms + the example.

Usage: python reason.py <ontology.ttl from the rc.4 commit>      (needs owlready2 0.48, which bundles HermiT, and Java 17+)

Three runs:
  1. rc.4 + draft + example                        expected: consistent, no unsatisfiable class
  2. control: one individual is both a train path  expected: INCONSISTENT (the disjoint union of Art. 28(1) is in force)
     and a capacity specification
  3. control: the framework agreement grants a     expected: consistent. Art. 33(1) is a closed-world rule, checked by SHACL
     train path                                    (validate.py), not an OWL axiom.

HermiT accepts only the OWL 2 datatype map. In the copy it reasons on, datatypes outside it (xsd:date, xsd:time, xsd:gYear,
geo:wktLiteral) become rdfs:Literal in ranges and xsd:string on literals, and the xsd:decimal facets that rc.4 puts on the
xsd:double range of era:dNvroll are retyped as xsd:double. The check is structural: date arithmetic is SHACL's job.
The source files are never modified.
"""
import sys, time, tempfile
from collections import Counter
from pathlib import Path
import rdflib, owlready2 as o2
from rdflib import URIRef, Literal, RDF, RDFS, OWL, XSD
from rdflib.collection import Collection

HERE = Path(__file__).parent
ERA = 'http://data.europa.eu/949/'; EX = 'https://example.org/capacity/'
X = str(XSD)
OWL2_DATATYPES = {X + n for n in (
    'decimal integer nonNegativeInteger nonPositiveInteger positiveInteger negativeInteger long int short byte unsignedLong '
    'unsignedInt unsignedShort unsignedByte double float string normalizedString token language Name NCName NMTOKEN boolean '
    'hexBinary base64Binary anyURI dateTime dateTimeStamp').split()} | {
    str(OWL.real), str(OWL.rational), str(RDF.XMLLiteral), str(RDF.PlainLiteral), str(RDF.langString), str(RDFS.Literal)}
CLASS_POSITIONS = (RDFS.range, OWL.onDatatype, OWL.someValuesFrom, OWL.allValuesFrom, OWL.onDataRange)
TMP = Path(tempfile.mkdtemp(prefix='era-capacity-reason-'))


def foreign(iri):
    return str(iri) not in OWL2_DATATYPES and (str(iri).startswith(X) or str(iri).endswith('wktLiteral'))


def build(rc4, extra=()):
    g = rdflib.Graph()
    for f in (rc4, HERE / 'era-capacity.ttl', HERE / 'example.ttl'):
        g.parse(f)
    for t in extra:
        g.add(t)
    mapped = Counter()
    for s, p, o in list(g):
        if isinstance(o, Literal) and o.datatype and str(o.datatype) not in OWL2_DATATYPES:
            mapped[str(o.datatype)] += 1
            g.remove((s, p, o)); g.add((s, p, Literal(str(o), datatype=XSD.string)))
        elif isinstance(o, URIRef) and str(o) not in OWL2_DATATYPES and (
                (foreign(o) and (p in CLASS_POSITIONS or p == RDF.first))
                or (p == RDFS.range and (s, RDF.type, OWL.DatatypeProperty) in g)):
            mapped[str(o)] += 1
            g.remove((s, p, o)); g.add((s, p, RDFS.Literal))
    for d in list(g.subjects(RDF.type, RDFS.Datatype)):
        if isinstance(d, URIRef) and foreign(d):
            g.remove((d, RDF.type, RDFS.Datatype))
    for r, dt in list(g.subject_objects(OWL.onDatatype)):
        for lst in g.objects(r, OWL.withRestrictions):
            for facet in Collection(g, lst):
                for fp, fv in list(g.predicate_objects(facet)):
                    if isinstance(fv, Literal) and fv.datatype != dt:
                        mapped[f'facet value retyped to {dt}'] += 1
                        g.remove((facet, fp, fv)); g.add((facet, fp, Literal(str(fv), datatype=dt)))
    g.add((URIRef('urn:x-era-capacity:merged'), RDF.type, OWL.Ontology))  # owlready2 wants one ontology header
    out = TMP / 'merged.nt'
    g.serialize(out, format='nt')
    return out, len(g), mapped


def check(rc4, label, extra=(), expect_consistent=True):
    path, n, mapped = build(rc4, extra)
    if not extra:
        print('   mapped for HermiT:', dict(mapped))
    world = o2.World()
    onto = world.get_ontology(path.as_uri()).load(format='ntriples')
    t = time.time()
    try:
        with onto:
            o2.sync_reasoner_hermit(world, infer_property_values=False, debug=0)
        unsat = [c.iri for c in world.inconsistent_classes()]
        consistent = True
        verdict = f'consistent, unsatisfiable classes: {unsat or "none"}'
    except o2.OwlReadyInconsistentOntologyError:
        consistent, unsat, verdict = False, [], 'INCONSISTENT'
    ok = consistent == expect_consistent and not unsat
    print(f'   {"PASS" if ok else "FAIL"}  {label}: {n} triples, {verdict} ({time.time() - t:.0f}s)')
    return ok


if __name__ == '__main__':
    rc4 = sys.argv[1]
    results = [
        check(rc4, 'rc.4 + draft + example'),
        check(rc4, 'control: ex:path1 also typed era:CapacitySpecification',
              [(URIRef(EX + 'path1'), RDF.type, URIRef(ERA + 'CapacitySpecification'))], expect_consistent=False),
        check(rc4, 'control: ex:fa1 grants train path ex:path1 (SHACL rule, not OWL)',
              [(URIRef(EX + 'fa1'), URIRef(ERA + 'grantsCapacityRight'), URIRef(EX + 'path1'))]),
    ]
    sys.exit(0 if all(results) else 1)
