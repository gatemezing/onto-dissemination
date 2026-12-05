# An index annotation: SKOS concept or string?

Two sample railway ontologies, compared with OWL 2 DL reasoners, RDFS entailment and SHACL.

**The question.** Each ontology term is annotated with the entry of a parameter index that it
implements. This is the pattern of `era:rinfIndex` in the ERA ontology. Should the value of that
annotation be:

- **A**: a SKOS concept, with an annotation property ranged on `skos:Concept`; or
- **B**: a string, with an annotation property ranged on `xsd:string`?

A third variant, **C**, is included only as evidence for the recommendation. It is A with `ex:index`
made an object property.

The sample uses the example namespace `https://example.org/rail/`. Its index numbers are illustrative,
not RINF numbers.

## Files

| File | What it is |
|---|---|
| `rail-index-skos.ttl` | **Ontology A.** `ex:index` is an `owl:AnnotationProperty` with `rdfs:range skos:Concept`. Imports the concept scheme. |
| `rail-index-string.ttl` | **Ontology B.** `ex:index` is an `owl:AnnotationProperty` with `rdfs:range xsd:string`. |
| `parameter-index.skos.ttl` | The index as a `skos:ConceptScheme`, imported by A and C. It has 6 concepts with notations, English and French labels and a hierarchy. Entry `1.4` is retired (`owl:deprecated`, `dct:isReplacedBy`). |
| `catalog-v001.xml` | Maps the import to the local file, for Protégé and ROBOT. |
| `rail-index-objectproperty.ttl` | Variant C (extra): A with `ex:index` as an `owl:ObjectProperty`. |
| `probes/*.ttl` | One deliberate mistake each. `a*`: index mistakes in A (and C). `b*`: index mistakes in B. `l*`: logical mistakes in the railway data, the same in A and B. |
| `shapes/index-skos.shacl.ttl` | SHACL rules for the index in A and C: an IRI of a `skos:Concept`, in the scheme, not deprecated, on ontology terms only. |
| `shapes/index-string.shacl.ttl` | SHACL rules for the index in B: an `xsd:string` that matches the index-number pattern and is in a copied list (`sh:in`), on ontology terms only. |
| `queries/cq1-section-1-*.rq` | One competency question, written for A and for B. |
| `scripts/compare.py` | Runs everything below and writes `results/` and the table in this README. |
| `scripts/pellet_check.py` | Pellet (through owlready2) on one case. |
| `results/results.md`, `results/raw/` | The generated results: profile reports, reasoner logs, explanations of inconsistencies. |

Both ontologies have the same 2 classes (`ex:Line`, `ex:OperationalPoint`, declared disjoint), the
same object property (`ex:hasOperationalPoint`, Line → OperationalPoint) and the same 2 data properties
(`ex:nationalLineId` → `xsd:string`; `ex:maximumSpeed` → `xsd:integer`, functional). Each term has a
label and a definition, and there are 4 individuals. Two of the individuals have no asserted type, so
the reasoner has something to realise. Apart from `ex:index` (its declaration, its values) and the
ontology header, A and B are identical triple for triple, and `compare.py` checks this. The difference
is one axiom and five values:

```turtle
# A                                          # B
ex:index a owl:AnnotationProperty ;          ex:index a owl:AnnotationProperty ;
    rdfs:range skos:Concept .                    rdfs:range xsd:string .
ex:maximumSpeed ex:index idx:1.2 .           ex:maximumSpeed ex:index "1.2" .

# the concept scheme imported by A
idx:1.2 a owl:NamedIndividual , skos:Concept ;
    skos:notation "1.2" ;
    skos:prefLabel "Maximum permitted speed"@en , "Vitesse maximale autorisée"@fr ;
    skos:inScheme idx: ;
    skos:broader idx:1 .
```

In OWL 2 terms, A has `AnnotationPropertyRange(ex:index skos:Concept)` and B has
`AnnotationPropertyRange(ex:index xsd:string)`. The SKOS terms in the scheme are typed as in the SKOS
RDF schema: `skos:Concept` is a class, `skos:broader` and `skos:inScheme` are object properties,
`skos:notation` is a data property, and labels are annotation properties. The concepts are therefore
plain OWL individuals, and nothing is punned. The full SKOS RDF is not imported, because parts of it
(e.g. `skos:memberList`) are outside OWL 2 DL.

## How to rerun

You need Java 17 and the ROBOT 1.9.7 jar (`ROBOT_JAR`, default `~/robot/robot.jar`; it bundles HermiT
and JFact). You also need Python 3 with rdflib, owlrl and pyshacl. Pellet needs a Python with owlready2
(0.41 here, under macOS `/usr/bin/python3`; set `OWLREADY_PYTHON` to choose another).

```sh
python3 onto-annotation/scripts/compare.py       # every case, every tool, about 40 s
```

This writes `results/results.md` and `results/raw/`, rewrites the table below, and keeps the
merged cases in `build/` (git-ignored). To run single steps by hand, from `onto-annotation/` after
`compare.py` has built `build/`:

```sh
ROBOT=~/robot/robot.jar
java -jar $ROBOT validate-profile --profile DL --catalog catalog-v001.xml --input rail-index-skos.ttl
java -jar $ROBOT reason --reasoner hermit --catalog catalog-v001.xml --input rail-index-skos.ttl \
     --axiom-generators "SubClass ClassAssertion" --output build/A-inferred.ttl
java -jar $ROBOT reason --reasoner jfact --input build/B-b3-unknown-number.ttl --output build/B-b3-jfact.ttl
java -jar $ROBOT explain --reasoner hermit --input build/B-l2-functional-clash.ttl -M inconsistency \
     --explanation build/B-l2-explanation.md
/usr/bin/python3 scripts/pellet_check.py "$PWD/build/A-a2-unknown-concept.owl"
python3 -m pyshacl -s shapes/index-skos.shacl.ttl build/A-a2-unknown-concept.ttl
python3 -m pyshacl -s shapes/index-skos.shacl.ttl -i rdfs build/A-a2-unknown-concept.ttl
```

The two pyshacl commands exit with status 1, because the probe does not conform: the shapes report it.

## Results

The results below were measured on 2026-12-05. They are regenerated by `scripts/compare.py`; details
are in [results/results.md](results/results.md).

1. **All three ontologies are in OWL 2 DL as published**, with the import resolved through the
   catalog. **Every index mistake in A and B stays in OWL 2 DL.** The OWL 2 DL profile check does not
   constrain annotation values. A literal where a concept is meant (A1), an IRI where a string is meant
   (B1), and an `xsd:integer` under an `xsd:string` range (B4) are all syntactically valid.
2. **HermiT, JFact and Pellet agree in every case. None of them sees any index mistake** (A1–A5,
   B1–B5): every one leaves the ontology consistent and changes no inference. They draw no inference
   from the index values of A at all, because an annotation property range has no meaning under the
   OWL 2 Direct Semantics. A and B get the same realisation: `exd:line-4712` is a Line (by the domain of
   `ex:nationalLineId`) and `exd:op-north` is an OperationalPoint (by the range of
   `ex:hasOperationalPoint`).
3. **The same reasoners catch every logical mistake (L1–L3) in A and B alike**, with justifications
   in `results/raw/*-explanation.md`. These are: a line used as an operational point (disjointness via
   domain and range), two maximum speeds (functional property), and `"fast"` under an `xsd:integer`
   range. The choice of index modelling does not touch the ontology's logic.
4. **RDFS entailment reads the annotation range that the DL reasoners ignore.** This is the RDF-Based
   Semantics that rule-based triple stores apply; here it is owlrl. In A it turns the typo `idx:1.9` (A2)
   and the class `ex:Line` (A3) into `skos:Concept`s, so the mistake is absorbed rather than flagged,
   and A3 puns a class as a concept. In B it types the IRI value `idx:1.2` as `xsd:string` (B1), which
   uses a datatype as a class. It also produces a triple with a literal subject (generalised RDF) for
   every string value.
5. **SHACL catches every index mistake, in both modellings**, but not in the same way:
   - **A:** one generic shape does it, and the code list stays data. The checks are `sh:class skos:Concept`
     plus `skos:inScheme` the index plus not `owl:deprecated`. With RDFS inference switched on,
     `sh:class` no longer fires for A2 and A3, because the range has made them concepts. Only the
     `skos:inScheme` check still catches them.
   - **B:** the pattern catches malformed values (B2) and the datatype check catches wrong datatypes and
     IRIs (B1, B4). A well-formed but non-existent number (B3) is caught only by `sh:in`, which is a copy
     of the index kept in the shape. A retired number can only be refused by deleting it from that copy.
6. **Variant C (object property).** The DL profile check rejects a literal value (C-a1: `ex:index`
   becomes both an object and an annotation property, which cannot be punned). The reasoners still run,
   and OWLAPI logs its attempt to repair the misuse. In all the other cases the reasoner turns the
   mistake into a fact: HermiT infers `idx:1.9 a skos:Concept` (C-a2) and `ex:Line a skos:Concept`
   (C-a3). Under the open-world assumption a typo is a new concept, not an error. Every annotated class
   and property is also an individual (punning).
7. **Competency question** ("which terms implement an entry under section 1?"). Both return the same
   four terms. A also returns each entry's name and follows the hierarchy (`skos:broader*`). B can only
   match the string's prefix.

<!-- results:start -->
| Case | Mistake tested | OWL 2 DL profile | HermiT | JFact | Pellet | RDFS entailment adds | SHACL | SHACL + RDFS inference |
|---|---|---|---|---|---|---|---|---|
| `A-base` | the ontology as published | in OWL 2 DL | consistent | consistent | consistent | nothing | conforms | conforms |
| `A-a1-literal-value` | a string where a concept is expected | in OWL 2 DL | consistent | consistent | consistent | 1 literal-subject triple (literal a skos:Concept) | **flagged**: Class ("1.2"); Node ("1.2"); NodeKind ("1.2") | **flagged**: Class ("1.2"); Node ("1.2"); NodeKind ("1.2") |
| `A-a2-unknown-concept` | a concept IRI that is not in the scheme (typo: 1.9) | in OWL 2 DL | consistent | consistent | consistent | idx:1.9 a skos:Concept | **flagged**: Class (idx:1.9); Node (idx:1.9) | **flagged**: Node (idx:1.9) |
| `A-a3-class-as-value` | a class IRI where a concept is expected | in OWL 2 DL | consistent | consistent | consistent | ex:Line a skos:Concept | **flagged**: Class (ex:Line); Node (ex:Line) | **flagged**: Node (ex:Line) |
| `A-a4-deprecated-concept` | a retired index entry (idx:1.4 is owl:deprecated) | in OWL 2 DL | consistent | consistent | consistent | nothing | **flagged**: Node (idx:1.4) | **flagged**: Node (idx:1.4) |
| `A-a5-index-on-instance` | the index used on instance data instead of an ontology term | in OWL 2 DL | consistent | consistent | consistent | nothing | **flagged**: Or (exd:line-4711) | **flagged**: Or (exd:line-4711) |
| `A-l1-disjoint-clash` | a line used as an operational point (domain/range + disjointness) | in OWL 2 DL | **inconsistent** | **inconsistent** | **inconsistent** | nothing | conforms | conforms |
| `A-l2-functional-clash` | a second maximum speed (functional data property) | in OWL 2 DL | **inconsistent** | **inconsistent** | **inconsistent** | nothing | conforms | conforms |
| `A-l3-datatype-clash` | a string where the data property range is xsd:integer | in OWL 2 DL | **inconsistent** | **inconsistent** | **inconsistent** | nothing | conforms | conforms |
| `B-base` | the ontology as published | in OWL 2 DL | consistent | consistent | consistent | 5 literal-subject triples (literal a xsd:string) | conforms | conforms |
| `B-b1-iri-value` | an IRI where a string is expected | in OWL 2 DL | consistent | consistent | consistent | idx:1.2 a xsd:string; 5 literal-subject triples (literal a xsd:string) | **flagged**: Datatype (idx:1.2); In (idx:1.2); Pattern (idx:1.2) | **flagged**: Datatype (idx:1.2); In (idx:1.2); Pattern (idx:1.2) |
| `B-b2-malformed-number` | a malformed index number | in OWL 2 DL | consistent | consistent | consistent | 6 literal-subject triples (literal a xsd:string) | **flagged**: In ("1..2"); Pattern ("1..2") | **flagged**: In ("1..2"); Pattern ("1..2") |
| `B-b3-unknown-number` | a well-formed number that is not in the index (typo: 1.9) | in OWL 2 DL | consistent | consistent | consistent | 6 literal-subject triples (literal a xsd:string) | **flagged**: In ("1.9") | **flagged**: In ("1.9") |
| `B-b4-wrong-datatype` | a literal of another datatype (xsd:integer) | in OWL 2 DL | consistent | consistent | consistent | 6 literal-subject triples (literal a xsd:string) | **flagged**: Datatype ("12"); In ("12") | **flagged**: Datatype ("12"); In ("12") |
| `B-b5-index-on-instance` | the index used on instance data instead of an ontology term | in OWL 2 DL | consistent | consistent | consistent | 5 literal-subject triples (literal a xsd:string) | **flagged**: Or (exd:line-4711) | **flagged**: Or (exd:line-4711) |
| `B-l1-disjoint-clash` | a line used as an operational point (domain/range + disjointness) | in OWL 2 DL | **inconsistent** | **inconsistent** | **inconsistent** | 5 literal-subject triples (literal a xsd:string) | conforms | conforms |
| `B-l2-functional-clash` | a second maximum speed (functional data property) | in OWL 2 DL | **inconsistent** | **inconsistent** | **inconsistent** | 5 literal-subject triples (literal a xsd:string) | conforms | conforms |
| `B-l3-datatype-clash` | a string where the data property range is xsd:integer | in OWL 2 DL | **inconsistent** | **inconsistent** | **inconsistent** | 5 literal-subject triples (literal a xsd:string) | conforms | conforms |
| `C-base` | the ontology as published | in OWL 2 DL | consistent | consistent | consistent | nothing | conforms | conforms |
| `C-a1-literal-value` | a string where a concept is expected | **not DL**: Cannot pun between properties: `ex:index` | consistent | consistent | consistent | 1 literal-subject triple (literal a skos:Concept) | **flagged**: Class ("1.2"); Node ("1.2"); NodeKind ("1.2") | **flagged**: Class ("1.2"); Node ("1.2"); NodeKind ("1.2") |
| `C-a2-unknown-concept` | a concept IRI that is not in the scheme (typo: 1.9) | in OWL 2 DL | consistent | consistent | consistent | idx:1.9 a skos:Concept | **flagged**: Class (idx:1.9); Node (idx:1.9) | **flagged**: Node (idx:1.9) |
| `C-a3-class-as-value` | a class IRI where a concept is expected | in OWL 2 DL | consistent | consistent | consistent | ex:Line a skos:Concept | **flagged**: Class (ex:Line); Node (ex:Line) | **flagged**: Node (ex:Line) |
| `C-a4-deprecated-concept` | a retired index entry (idx:1.4 is owl:deprecated) | in OWL 2 DL | consistent | consistent | consistent | nothing | **flagged**: Node (idx:1.4) | **flagged**: Node (idx:1.4) |
| `C-a5-index-on-instance` | the index used on instance data instead of an ontology term | in OWL 2 DL | consistent | consistent | consistent | nothing | **flagged**: Or (exd:line-4711) | **flagged**: Or (exd:line-4711) |
<!-- results:end -->

## Verdict

This section is design judgement, based on the results above.

**For a DL reasoner the two modellings are the same ontology.** Annotations are outside the logic:
the profile check, HermiT, JFact and Pellet cannot tell A from B, and cannot validate either index.
So the choice is not a reasoning choice. It is about what the index is as *data*: its identity, its
governance, its validation and the queries over it.

**A, an annotation property whose values are SKOS concepts, is the better model whenever the index is a
governed code list**, as the numbering of a regulation's annex is:

- each entry has an IRI that can be dereferenced and cited;
- it has labels in several languages, a definition and a hierarchy (`skos:broader`);
- it has a lifecycle (`owl:deprecated`, `dct:isReplacedBy`) and mappings to other numberings
  (`skos:exactMatch`);
- it is validated against the scheme by one generic SHACL shape, without copying the list.

Nothing of B is lost: the string is `skos:notation`, and `?term ex:index/skos:notation "1.2"` still
works.

**B is acceptable only for a sort key or a free reference** with no lifecycle, hierarchy or labels. It
is simpler (no import, no scheme to publish), but it has four costs:

- validating it duplicates the list into the shapes;
- hierarchy becomes string arithmetic (`STRSTARTS(?i, "1.1")` also matches `"1.10"`);
- the entry's name lives somewhere else;
- renumbering means editing every term.

**Keep the index an annotation property; do not make it an object property (C).** The link from a term
to its index entry is metadata about the vocabulary, not a statement about railways. As an object
property it:

- puns every annotated class and property as an individual;
- puts the link into every reasoning task;
- gains nothing a reasoner can check: a typo becomes an inferred concept.

The one thing C adds, refusing literal values at the profile level, SHACL already covers. Choose C only
if a reasoner really has to classify *terms* by their index, which is metamodelling with its own costs.

**Validation belongs in SHACL, run on the asserted graph.** Treat `rdfs:range` on an annotation
property as documentation. It is harmless to DL reasoners and shown by Protégé and documentation
generators. Under RDFS entailment, though, it is redundant for correct values and hides wrong ones.
Keep it only if validation runs before entailment, or if the shapes test something that entailment
cannot fake (`skos:inScheme` here). If the store materialises RDFS over the ontology graph, drop it
and state the expected value in `skos:definition` and in the shape.

**Two practical points for a real index:**

- **Concept IRIs.** IRIs built from the number (`idx:1.2`) are readable but tie identity to the
  numbering. If the regulation renumbers, the IRI either lies or changes. Where the numbering can change,
  use stable opaque IRIs and keep the number in `skos:notation`.
- **Migrating from B to A.** Changing the range of a published annotation property from string to IRI
  breaks every consumer that reads it as a literal. Mint a new property for the concept-valued index.
  Mint one concept per distinct string, keeping the string as `skos:notation`. Deprecate the string
  property (`owl:deprecated true`, `dct:isReplacedBy`) for at least one release rather than retyping it.

## Limits of this comparison

- Pellet is the one bundled with owlready2 0.41. ROBOT is 1.9.7, with its bundled HermiT and JFact.
  ELK and Whelk, which ROBOT also bundles, were not run: they implement OWL 2 EL, and this comparison
  is about full OWL 2 DL reasoners.
- The RDFS column is owlrl's RDFS closure, not any particular triple store's rule set. A store that
  cannot hold literal subjects will not keep those triples, but it will keep the IRI-typed ones (A2, A3,
  B1).
- SHACL ran with pyshacl 0.20.0. The data graph for A and C is the ontology merged with the concept
  scheme, so that the concepts' types, schemes and deprecation flags are present.
