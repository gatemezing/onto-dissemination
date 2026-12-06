"""Checks the draft capacity terms against ERA Ontology v4.0.0-rc.4 and runs the SHACL profile on the example.

Usage: python validate.py <ontology.ttl> <era-skos.ttl> <era-telem-skos.ttl>   (all from the rc.4 commit)
  (pinned sources: commit ff594d55 of era-ontology on GitLab; SHA-256 in README.md)

1. the three draft files parse;
2. every era: term the drafts use is declared in rc.4 or in the draft;
3. no new term is already declared in rc.4 (no IRI collision);
4. the example conforms to the profile;
5. each negative case (one regulatory mistake) is rejected, for the expected reason;
6. each competency question returns the expected answer on the example.
OWL consistency with HermiT is checked separately by reason.py.
"""
import sys, copy
from pathlib import Path
import rdflib
from rdflib import URIRef, Literal, RDF, OWL, RDFS, Namespace, XSD
from pyshacl.helper.sparql_query_helper import SPARQLQueryHelper
# pyshacl rejects VALUES in SPARQL constraints under SHACL pre-binding rules; GraphDB accepts them (as for ERA's shapes).
SPARQLQueryHelper.check_invalid_sparql = lambda self, *a, **k: None
from pyshacl import validate

HERE = Path(__file__).parent
ERA = Namespace('http://data.europa.eu/949/'); EX = Namespace('https://example.org/capacity/')
SH = Namespace('http://www.w3.org/ns/shacl#'); SKOS = Namespace('http://www.w3.org/2004/02/skos/core#')
ROLE = Namespace('http://data.europa.eu/949/concepts/organisation-roles/')
C = lambda scheme, code: URIRef(f'http://data.europa.eu/949/concepts/{scheme}/{code}')

rc4 = rdflib.Graph()
for f in sys.argv[1:]:
    rc4.parse(f)
draft = rdflib.Graph(); draft.parse(HERE / 'era-capacity.ttl')
shapes = rdflib.Graph(); shapes.parse(HERE / 'era-capacity-shapes.ttl')
example = rdflib.Graph(); example.parse(HERE / 'example.ttl')
print(f'1. parsed: draft {len(draft)} triples, shapes {len(shapes)}, example {len(example)}')

DECL = (OWL.Class, OWL.ObjectProperty, OWL.DatatypeProperty, SKOS.Concept, SKOS.ConceptScheme, OWL.AnnotationProperty)
def declared(g):
    return {s for t in DECL for s in g.subjects(RDF.type, t) if isinstance(s, URIRef)}
new_terms = {t for t in declared(draft) if str(t).startswith(str(ERA))}
known = declared(rc4) | new_terms
used = {t for g in (draft, shapes, example) for trip in g for t in trip
        if isinstance(t, URIRef) and str(t).startswith(str(ERA)) and '/shapes/' not in str(t)
        and '/body/organisation/' not in str(t) and t != URIRef(str(ERA) + 'draft/capacity')}
undeclared = sorted(str(t) for t in used - known)
print(f'2. era: terms used: {len(used)}; undeclared in rc.4 and draft: {undeclared or "none"}')
collisions = sorted(str(t) for t in new_terms if (t, None, None) in rc4)
print(f'3. new terms: {len(new_terms)} (classes {len([t for t in new_terms if (t, RDF.type, OWL.Class) in draft])}, '
      f'properties {len([t for t in new_terms if (t, RDF.type, OWL.ObjectProperty) in draft or (t, RDF.type, OWL.DatatypeProperty) in draft])}); '
      f'already in rc.4: {collisions or "none"}')

def run(data):
    g = data + draft  # the draft's subClassOf axioms are needed for SHACL class targets
    conforms, rg, _ = validate(g, shacl_graph=shapes, inference='none', advanced=True, allow_warnings=True)
    msgs = sorted({str(m) for r in rg.subjects(RDF.type, SH.ValidationResult) for m in rg.objects(r, SH.resultMessage)})
    return conforms, msgs

ok, msgs = run(example)
print(f'4. example conforms: {ok}' + ('' if ok else '\n   ' + '\n   '.join(msgs)))

def variant(changes):
    g = copy.deepcopy(example)
    for op, s, p, o in changes:
        if op == '-':
            for t in list(g.triples((s, p, o))): g.remove(t)
        else:
            g.add((s, p, o))
    return g
CASES = {
    'framework agreement grants a train path (Art. 33(1))': ([('+', EX.fa1, ERA.grantsCapacityRight, EX.path1)], 'capacity specifications only'),
    'ad hoc allocation grants a capacity specification (Art. 36(1))': ([('+', EX.adhoc1, ERA.grantsCapacityRight, EX.spec1)], 'ad hoc process grants train paths only'),
    'authorisation applicant used as capacity applicant': ([('-', EX.shipperRole, ERA.hasOrganisationRole, None), ('+', EX.shipperRole, ERA.hasOrganisationRole, ROLE.Applicant)], 'authorisation applicant'),
    'non-RU applicant without appointed railway undertaking (Art. 8(1))': ([('-', EX.spec1, ERA.appointedRailwayUndertaking, None)], 'name the railway undertaking'),
    'capacity supply plan published at X-9 (Annex I §2)': ([('-', EX.csp2031, URIRef('http://purl.org/dc/terms/issued'), None), ('+', EX.csp2031, URIRef('http://purl.org/dc/terms/issued'), Literal('2030-03-10', datatype=XSD.date))], 'Annex I §2'),
    'major restriction labelled medium (Annex I §3)': ([('-', EX.tcr1, ERA.impactCategory, None), ('+', EX.tcr1, ERA.impactCategory, C('capacity-restriction-impacts', 'MEDIUM'))], 'Annex I §3'),
    'penalty of 12 EUR/km (Annex IV)': ([('-', EX.pen1, ERA.basePenaltyRate, None), ('+', EX.pen1, ERA.basePenaltyRate, Literal('12', datatype=XSD.decimal))], 'between 1 and 8 EUR/km'),
    'multi-network right with a single IM (Art. 5(12))': ([('-', EX.path3, ERA.grantedBy, None), ('+', EX.path3, ERA.grantedBy, URIRef('http://data.europa.eu/949/body/organisation/organisationRole/0087_IM'))], 'at least two infrastructure managers'),
    'model refines supply plan (inverted chain)': ([('+', EX.cm2031, ERA.refines, EX.csp2031)], 'previous one of the planning chain'),
    'framework agreement within one period (Art. 5(6))': ([('-', EX.fa1, ERA.agreementPeriod, None), ('+', EX.fa1, ERA.agreementPeriod, EX.shortPeriod),
        ('+', EX.shortPeriod, URIRef('http://www.w3.org/2006/time#hasBeginning'), EX.b), ('+', EX.b, URIRef('http://www.w3.org/2006/time#inXSDDate'), Literal('2030-12-14', datatype=XSD.date)),
        ('+', EX.shortPeriod, URIRef('http://www.w3.org/2006/time#hasEnd'), EX.e), ('+', EX.e, URIRef('http://www.w3.org/2006/time#inXSDDate'), Literal('2031-06-01', datatype=XSD.date))], 'more than one working timetable period'),
    'congestion declaration without element (Art. 23(3))': ([('-', EX.decl1, ERA.declaredElement, None)], 'element of railway infrastructure'),
}
print('5. negative cases:')
fails = 0
for name, (changes, expect) in CASES.items():
    ok, msgs = run(variant(changes))
    hit = any(expect in m for m in msgs)
    fails += ok or not hit
    print(f'   {"PASS" if (not ok and hit) else "FAIL"}  {name}' + ('' if hit else f'  (messages: {msgs})'))

# ---- 6. competency questions: each must be answerable on the example, with the expected answer
PFX = '''PREFIX era: <http://data.europa.eu/949/>  PREFIX ex: <https://example.org/capacity/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>  PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX role: <http://data.europa.eu/949/concepts/organisation-roles/>
PREFIX am: <http://data.europa.eu/949/concepts/capacity-allocation-methods/>
PREFIX imp: <http://data.europa.eu/949/concepts/capacity-restriction-impacts/>
PREFIX us: <http://data.europa.eu/949/concepts/capacity-utilisation-statuses/>
PREFIX os: <http://data.europa.eu/949/concepts/capacity-object-statuses/>
PREFIX st: <http://data.europa.eu/949/concepts/rail-transport-service-types/>
'''
CQS = [
    ('CQ1 Which capacity rights does an applicant hold for a timetable period, in which form, from which IM, run by which RU?',
     '''SELECT ?right ?form ?im ?ru WHERE { VALUES ?form { era:CapacitySpecification era:TrainPath }
          ?right era:capacityRightHolder ex:shipperRole ; a ?form ; era:grantedBy ?im ; era:forWorkingTimetablePeriod ex:wtt2031 .
          OPTIONAL { ?right era:appointedRailwayUndertaking ?ru } }''', 2),
    ('CQ2 Which train paths were prepared from capacity specifications granted by a framework agreement?',
     'SELECT ?fa ?spec ?path WHERE { ?fa a era:FrameworkAgreement ; era:grantsCapacityRight ?spec . ?spec era:convertedInto ?path }', 1),
    ('CQ3 Which pre-planned capacity objects of the supply plan are available for freight, with how many paths?',
     '''SELECT ?obj ?n WHERE { ex:csp2031 era:includesCapacityObject ?obj .
          ?obj era:capacityObjectStatus os:AVAILABLE ; era:transportServiceType st:FRE ; era:numberOfPaths ?n }''', 2),
    ('CQ4 Which sections carry a major-impact capacity restriction, why, and what alternative capacity is offered?',
     '''SELECT ?r ?section ?work ?alt ?paths WHERE { ?r a era:CapacityRestriction ; era:impactCategory imp:MAJOR ; era:restricts ?section .
          OPTIONAL { ?r era:causedByWork ?work } OPTIONAL { ?r era:alternativeCapacity ?alt . ?alt era:numberOfPaths ?paths } }''', 1),
    ('CQ5 Which register sections of line lie inside infrastructure declared congested, and for which time periods?',
     '''SELECT ?decl ?sol ?when WHERE { ?decl era:utilisationStatus us:CONGESTED ; era:declaredElement ?el ; era:declaredTimePeriod/rdfs:label ?when .
          ?el era:comprisesInfrastructure ?sol . ?sol a era:SectionOfLine }''', 1),
    ('CQ6 For each multi-network capacity right, how many IMs are involved and who is the single point of contact?',
     '''SELECT ?mn ?spoc (COUNT(DISTINCT ?im) AS ?ims) WHERE { ?mn a era:MultiNetworkCapacityRight ; era:singlePointOfContact ?spoc ;
          era:comprisesCapacityRight/era:grantedBy ?im } GROUP BY ?mn ?spoc HAVING (COUNT(DISTINCT ?im) = 2)''', 1),
    ('CQ7 Which TAF messages carried the request behind an ad hoc allocation, and what did the allocation grant?',
     'SELECT ?alloc ?msg ?right WHERE { ?alloc era:allocationMethod am:AH ; era:inResponseTo/era:conveyedBy ?msg ; era:grantsCapacityRight ?right }', 1),
    ('CQ8 What base penalty is due for changes initiated by an IM (rate x affected path length)?',
     '''SELECT ?chg ?amount WHERE { ?pen era:penaltyFor ?chg ; era:basePenaltyRate ?rate ; era:affectedPathLength ?km .
          ?chg era:initiatedBy/era:hasOrganisationRole role:IM . BIND(?rate * ?km AS ?amount) FILTER(?amount = 819.0) }''', 1),
    ('CQ9 Which planning deliverables does each deliverable refine, directly or not (strategy <- model <- supply plan)?',
     'SELECT ?d ?base WHERE { ?d era:refines+ ?base }', 3),
    ('CQ10 Which TAF process types does each capacity allocation method correspond to?',
     'SELECT ?m ?pt WHERE { ?m skos:inScheme am:CapacityAllocationMethods ; skos:closeMatch ?pt }', 4),
]
print('6. competency questions:')
kb = example + draft
for q, sparql, expected in CQS:
    n = len(list(kb.query(PFX + sparql)))
    fails += n != expected
    print(f'   {"PASS" if n == expected else "FAIL"}  {q}  ({n} rows, expected {expected})')
sys.exit(1 if fails or undeclared or collisions else 0)
