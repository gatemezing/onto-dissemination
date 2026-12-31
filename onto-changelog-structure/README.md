# A queryable change log for the ERA ontology

**Proposal.** Record the ERA ontology's change log as linked data: each release and release candidate as a
dated version, each revision as a change set, and each change log entry as a PROV-O activity with its
type, the terms it affects, the issues behind it and the register it concerns. Then link it from the
ontology header, so that "what changed between two dates?" and "what changed since v4.0.0?" become
SPARQL queries instead of reading Markdown. Write each entry once, as a YAML record, and build both
`CHANGELOG.md` and the Turtle from the records.

The records were migrated from the real `CHANGELOG.md` of the ERA ontology at `v4.0.0`: 23 versions,
70 change sets, 378 changes. With v4.0.1 and v4.0.2, recorded since, they hold 25 versions, 72 change sets and 402
changes. Everything else here is built from them. This is a proposal: the vocabulary names ERA as its publisher, but
ERA has not published any of it yet, and the new IRIs do not resolve.

| | |
|---|---|
| The model | [vocabulary/chg.ttl](vocabulary/chg.ttl) (20 new terms, everything else reused), [vocabulary/chg-concepts.ttl](vocabulary/chg-concepts.ttl) (4 concept schemes) |
| The source | [records/](records/): one YAML file per release. Structure: [mapping/release.schema.json](mapping/release.schema.json) |
| The data | [data/changelog.ttl](data/changelog.ttl) and [data/CHANGELOG.md](data/CHANGELOG.md), built from the records by [scripts/changelog_records.py](scripts/changelog_records.py) through the mapping [mapping/context.jsonld](mapping/context.jsonld) |
| The exact edits | [data/och-operations.ttl](data/och-operations.ttl): the edits to OWL terms since v3.3.4, as operations of the OWL Change Ontology, linked from the entries ([below](#the-exact-edits-linked-from-the-entries)) |
| The link from `ontology.ttl` | [examples/ontology-header.ttl](examples/ontology-header.ttl): `vann:changes` to the Turtle file of the version, built from the records |
| On every change | [.github/workflows/changelog-records.yml](../.github/workflows/changelog-records.yml) here, [examples/gitlab-ci.yml](examples/gitlab-ci.yml) for ERA's repository; tests in [tests/](tests/) |
| On a change of the vocabulary, concepts, shapes, records or mapping | [.github/workflows/changelog-rebuild.yml](../.github/workflows/changelog-rebuild.yml): the outputs, the viewer among them, are rebuilt and committed to the branch ([below](#the-viewer-for-railway-experts)) |
| On a new release in PROD | [.github/workflows/changelog-prod-release.yml](../.github/workflows/changelog-prod-release.yml): every day, a pull request with the record of a release that PROD serves and the records lack ([below](#when-a-release-reaches-prod)) |
| Validation | [shapes/changelog-shapes.ttl](shapes/changelog-shapes.ttl), probes in [shapes/probes-invalid.ttl](shapes/probes-invalid.ttl) |
| Competency questions | [queries/](queries/) (CQ1 to CQ15), answers in [results/](results/) |
| For railway experts | [ontology-changes.html](ontology-changes.html), a viewer for GitHub Pages: [live](https://gatemezing.github.io/onto-dissemination/ontology-changes.html) once merged |

## What is there today

- `CHANGELOG.md` is free text: release headings `## [vX.Y.Z] - date`, release candidates `### rc.N - date`,
  and 56 revision headings in two date formats (47 `DD-MM-YYYY`, 9 `YYYY-MM-DD`), 23 with a colon and 33
  without, one at the wrong level. Issues are links in some entries, plain text in others.
- The ontology header carries one `skos:changeNote` of **49,005 characters** (the text of the rc.5 entries)
  and **117 `dcterms:modified` values**, one per past revision since 2024-04-18.
- Terms carry `dcterms:created` and `dcterms:modified`, and a few have `skos:changeNote`.

None of it can answer, without reading, the questions people ask of a release:

| | Competency question | Query |
|---|---|---|
| CQ1 | What changed between two dates? | [cq1](queries/cq1-changes-between-dates.rq) |
| CQ2 | What has changed since release vX.Y.Z? | [cq2](queries/cq2-changes-since-version.rq) |
| CQ3 | What is the history of term X? | [cq3](queries/cq3-term-history.rq) |
| CQ4 | Which changes since a release can break my data, shapes or queries? | [cq4](queries/cq4-breaking-changes.rq) |
| CQ5 | How much changed in each release, and of what kind? | [cq5](queries/cq5-summary-per-release.rq) |
| CQ6 | Which RINF parameters changed since a release, and how? | [cq6](queries/cq6-rinf-parameters-changed.rq) |
| CQ7 | Do the term annotations (`dcterms:modified`) agree with the change log? | [cq7](queries/cq7-documentation-gaps.rq) |
| CQ8 | In which release did a term appear, and what has happened to it since? | [cq8](queries/cq8-release-that-introduced.rq) |
| CQ9 | Which classes and which properties changed since a release, and how? | [cq9](queries/cq9-classes-and-properties-changed.rq) |
| CQ10 | Which terms were renamed or split since a release, and what replaces each? | [cq10](queries/cq10-term-replacements.rq) |
| CQ11 | Of the terms my data and queries use, which must I replace, and which should I review? | [cq11](queries/cq11-my-terms-to-migrate.rq) |
| CQ12 | Which validation rules (SHACL shapes) changed since a release? | [cq12](queries/cq12-shapes-changed.rq) |
| CQ13 | Which code lists changed since a release, and which values? | [cq13](queries/cq13-code-lists-changed.rq) |
| CQ14 | Which issues are behind the changes since a release, and what did each lead to? | [cq14](queries/cq14-issues-resolved.rq) |
| CQ15 | What is new in a release candidate, compared with the version before it? | [cq15](queries/cq15-new-in-release-candidate.rq) |

## The model

![The chg: vocabulary on one change log entry: the change, its change set and versions, its type, area and component, the ERA terms it affects, and which name replaces which](illustration/chg-model.svg)

For slides: [SVG](illustration/chg-model.svg), [PNG, 3200 × 1800](illustration/chg-model.png).

```mermaid
flowchart LR
  O["era: (the ontology)"]
  V4["v4.0.0<br/>prov:Entity, adms:Asset<br/>dct:issued 2026-11-23"]
  V3["v3.3.4"]
  RC["v4.0.0-rc.2<br/>dct:issued 2026-10-07"]
  S["change set<br/>chg:ChangeSet ⊑ prov:Activity<br/>dct:date 2026-10-07"]
  C["change<br/>chg:Change ⊑ prov:Activity<br/>dct:description (original text)"]
  T["era:cantDeficiency"]
  K["chgct:changed<br/>chgar:rinf<br/>chgcp:shapes"]
  I["issue 899"]
  V4 -- dct:isVersionOf --> O
  RC -- dct:isVersionOf --> O
  V4 -- dcat:previousVersion --> V3
  S -- chg:releasedIn --> V4
  S -- chg:preReleasedIn --> RC
  C -- dct:isPartOf --> S
  C -- chg:affectedProperty --> T
  C -- "chg:changeType, chg:area, chg:component" --> K
  C -- chg:issue --> I
  C2["another change"] -- chg:replacement --> R["chg:TermReplacement"]
  R -- chg:replacedTerm --> OLD["era:TechnicalSpecForInteroperability"]
  R -- chg:replacingTerm --> NEW["era:TSI"]
```

One entry of the rc.2 change log, as generated (the version records are shared by all entries):

```turtle
<http://data.europa.eu/949/id/changelog/v4.0.0/rc.2/26e9dd6f> a chg:Change ;
    dct:isPartOf <http://data.europa.eu/949/id/changelog/v4.0.0/rc.2> ;
    dct:description "NOT BACKWARD COMPATIBLE - narrowed the accepted range of `era:cantDeficiency` from -9999..9999 to -999..999 mm, ... See issue [899](...)."@en ;
    chg:changeType chgct:changed ;
    chg:breakingChange true ;
    chg:affectedProperty era:cantDeficiency ;         # a datatype property; a class: chg:affectedClass
    chg:area chgar:rinf ;
    chg:component chgcp:ontology , chgcp:shapes ;
    chg:issue <https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/899> .

<http://data.europa.eu/949/id/changelog/v4.0.0/rc.2> a chg:ChangeSet ;
    rdfs:label "v4.0.0 release candidate 2"@en ;
    dct:date "2026-10-07"^^xsd:date ;                 # when the edits were made
    chg:preReleasedIn release:v4.0.0-rc.2 ;           # first published here ...
    chg:releasedIn release:v4.0.0 .                   # ... and released here

release:v4.0.0 a prov:Entity , adms:Asset ;           # release: = the owl:versionIRI pattern of ontology.ttl
    rdfs:label "ERA ontology v4.0.0"@en ;
    dcat:version "v4.0.0" ;
    dct:isVersionOf era: ;
    dct:issued "2026-11-23"^^xsd:date ;               # the date of the change log
    prov:generatedAtTime "2026-11-23T18:31:21.619Z"^^xsd:dateTime ;   # the GitLab release
    dcat:previousVersion release:v3.3.4 ;             # dcat:previousVersion ⊑ prov:wasRevisionOf
    chg:releaseType chgrt:major .
```

### Reuse first

| Need | Term | From |
|---|---|---|
| A version of the ontology | `prov:Entity`, `adms:Asset` | PROV-O; ADMS, the EU vocabulary for semantic assets |
| Its number, the version before it, what it is a version of | `dcat:version`, `dcat:previousVersion`, `dct:isVersionOf` | DCAT 3 (`dcat:previousVersion` is a sub-property of `prov:wasRevisionOf`) |
| When it was released | `dct:issued` (date of the change log), `prov:generatedAtTime` (GitLab release time) | DCTERMS, PROV-O |
| A summary for people | `adms:versionNotes` | ADMS |
| What happened, when | `prov:Activity`, `dct:date` | PROV-O, DCTERMS |
| The original text, the grouping | `dct:description`, `dct:isPartOf` | DCTERMS |
| Controlled values | `skos:Concept` in four schemes | SKOS |
| Where the change log is, from the ontology | `prov:has_provenance`, `prov:has_query_service` | PROV-AQ, in the PROV namespace (annotation properties in the header) |
| A release that breaks the one before | `owl:incompatibleWith` | OWL 2 |

### The 20 new terms, and why each is needed

| Term | Kind | Why no standard term fits |
|---|---|---|
| `chg:ChangeSet` ⊑ `prov:Activity` | class | A dated revision or release candidate: PROV has activities, not their kinds |
| `chg:Change` ⊑ `prov:Activity` | class | One change log entry; disjoint with `chg:ChangeSet` |
| `chg:releasedIn` ⊑ `prov:influenced` | object property, functional | Not `prov:generated`: in PROV an entity has one generation, and a release gathers many change sets |
| `chg:preReleasedIn` ⊑ `prov:influenced` | object property, functional | The release candidate that first published the change |
| `chg:releaseType` | object property | major, minor, patch, release candidate |
| `chg:changeType` | object property | added, changed (renamed, moved), deprecated, removed, fixed: Keep a Changelog's categories, as SKOS concepts |
| `chg:component` | object property | ontology, SHACL shapes, code lists, reference data, application guides, release metadata, tooling |
| `chg:area` | object property | RINF, ERATV, EVR, ERADIS, telematics, legislation, organisations, OCR (organisation codes, locations and addresses, `locn:`), general |
| `chg:breakingChange` | datatype property, functional | Declared not backward compatible. Open world: absent means "not declared" |
| `chg:affectedTerm` | annotation property | The ERA term the change is about, when it is neither a class nor a property: a SHACL shape, a concept or concept scheme, a datatype, or a name no release declares |
| `chg:affectedClass` ⊑ `chg:affectedTerm` | annotation property | The ERA class (`owl:Class`) the change is about |
| `chg:affectedProperty` ⊑ `chg:affectedTerm` | annotation property | The ERA object or datatype property the change is about |
| `chg:affectedAnnotation` ⊑ `chg:affectedTerm` | annotation property | The ERA annotation property the change is about (`era:rinfIndex`, `era:usedInTelematics`) |
| `chg:mentions` ⊑ `dct:references` | annotation property | Terms of other vocabularies (`xsd:decimal`, `sh:maxCount`) and ERA annotation properties (`era:rinfIndex`) the entry only refers to |
| `chg:issue` ⊑ `rdfs:seeAlso` | annotation property | The issue or work item, public or internal |
| `chg:operation` | object property | From the change to an edit that carries it out, an `och:OntologicalChange`. OCH has no property from an entry to its operations |
| `chg:TermReplacement` | class | One old term and the term or terms that replace it. `dct:isReplacedBy` needs the old term to be still declared, and does not say which change replaced it |
| `chg:replacement` | object property | From the change to each replacement: one entry can rename several terms |
| `chg:replacedTerm` | annotation property | The old term |
| `chg:replacingTerm` | annotation property | The new term; several for a split |

A replacement is for a term that is retired. The v4.0.0 telematics entry that renames `scope`, `faxNumber` and
`letterMarking` and splits `direction` has none: `era:scope`, `era:faxNumber` and `era:direction` are still terms of the
ERA core, and only their use in telematics got a new name.

Each term states the vocabulary that defines it (`rdfs:isDefinedBy <http://data.europa.eu/dy6/def/chg/>`)
and the day it was added (`dct:created`): 5 December 2026 for the first fifteen, 31 December 2026 for the four on
replacements and for `chg:operation`. A term added later takes the date of its addition; `tests/test_vocabulary.py` checks that none is missing.

A change states each term it is about once, with the most specific of the four properties: `chg:affectedClass`
for an `owl:Class`, `chg:affectedProperty` for an `owl:ObjectProperty` or `owl:DatatypeProperty`,
`chg:affectedAnnotation` for an `owl:AnnotationProperty`, and `chg:affectedTerm` for anything else. The type is the one the ontology of the release declares. A term
the release no longer defines (removed or renamed) takes the type it had in the release before the change,
where it last existed: the build reads that release's `ontology.ttl` (cached in `.sources/history/`, and
recorded with `prov:used` on the conversion activity). In v4.0.0 that types four terms, among them the renamed
class `era:TechnicalSpecForInteroperability`; typos and names that were never declared stay on
`chg:affectedTerm`. An entry that only uses an annotation property to describe another term ("the RINF index
of X") names X, and the annotation property goes in `chg:mentions`; `chg:affectedAnnotation` is for a change
to the annotation property itself. Today: 95 uses of `chg:affectedClass`, 234 of `chg:affectedProperty`, 8 of
`chg:affectedAnnotation` (7 terms, among them `era:rinfIndex` and `era:usedInTelematics`), 145 of
`chg:affectedTerm`.

`era:affectedClass` and `era:affectedProperty` are something else: annotations of the ERA ontology on SHACL shapes, which name
what a shape validates. The scope notes of the two `chg:` properties say so.

To ask for every affected term, whatever its kind, query the four:
`?change chg:affectedTerm|chg:affectedClass|chg:affectedProperty|chg:affectedAnnotation ?term` (CQ3, CQ4, CQ6,
CQ8, CQ11, CQ14), or load the vocabulary and use RDFS entailment (the three are sub-properties of `chg:affectedTerm`). To ask
for classes or properties only, use one of them and skip the join with the ontology (CQ7, CQ9).

The four are annotation properties on purpose. Their values are classes, properties, shapes and
concepts. An object property would make `era:SectionOfLine` an individual (punning) wherever the change
log and the ontology are loaded together. For the same reason "the value is an `owl:Class`" cannot be an OWL
axiom: SHACL checks that each is an ERA IRI stated on one property only (`sh:disjoint`), and
`scripts/check.py` checks each against the ontology of its release. It is close to `dct:subject`, but it is not declared its
sub-property, because the ERA ontology declares `dct:subject` an object property. The reused DCTERMS and
SKOS properties are declared as the ERA ontology declares them (`dct:description` and `skos:notation` as
datatype properties), so the two load together without a property being declared two ways.

### The exact edits, linked from the entries

An entry says what changed and why, in words. The [OWL Change Ontology](https://w3id.org/def/och) (OCH) says which axiom was added
or removed. `chg:operation` links the two:

```turtle
<…/changelog/v4.0.0/rc.1/7ca3b2fc> chg:operation <…/v4.0.0/operations/8de6aefb> , <…/v4.0.0/operations/c0ea3a53> .
<…/v4.0.0/operations/8de6aefb> a och:RemoveRangeDataProperty ; och:removedDataRange xsd:string ; och:removedRangeFromProperty era:rbcID .
<…/v4.0.0/operations/c0ea3a53> a och:AddRangeDataProperty ; och:addedDataRange xsd:integer ; och:addedRangeToProperty era:rbcID .
```

The build computes the operations by comparing the ontology files of consecutive releases ([scripts/och_operations.py](scripts/och_operations.py)).
Nobody writes them by hand. Since v3.3.4 there are 138, and 97 of them are linked from 20 entries:

| Release | Operations | Linked | Entries |
|---|---|---|---|
| v4.0.0 | 127 | 87 | 16 |
| v4.0.1 | 11 | 10 | 4 |
| v4.0.2 | 0 | 0 | 0 |

- **A link needs evidence.** The entry changes the ontology, is about the term, and says so: its type is added, removed, renamed or
  moved, or its text names the kind of axiom or the other term. If two entries qualify, neither gets the link.
- **The 41 operations without a link** are edits that no entry tells of clearly. They are a list to review before a release.
- **Left out:** the 3,283 terms of the v4.0.0 telematics bundle that no entry names, labels and notes, and axioms with a class expression.
- **A file and a graph of their own**, for example `949/graph/changelog-operations`. OCH's properties are object properties, so its data
  makes ERA's classes and properties individuals, and OCH itself is outside the OWL 2 DL profile. `changelog.ttl` avoids both, and does not contain the links.

### IRIs

| What | IRI | Note |
|---|---|---|
| Vocabulary | `http://data.europa.eu/dy6/def/chg/` | dy6, ERA's namespace for non-regulated extensions |
| Concepts | `http://data.europa.eu/dy6/id/concepts/{change-types,release-types,changelog-components,application-areas}/…` | ERA's concept IRI pattern |
| Versions | `https://gitlab.com/…/era-ontology/-/releases/v4.0.0`, `…/v4.0.0-rc.2` | **Kept as they are**: the `owl:versionIRI` pattern of `ontology.ttl`, so the header, GitLab and the change log name a version with one IRI |
| Change sets | `http://data.europa.eu/949/id/changelog/v4.0.0/rc.2`, `…/v3.3.0/2026-05-18`, `…/v3.2.0/rinf/2026-03-17`, `…/v3.3.4/notes` | ERA's `949/id/` pattern for metadata (`949/id/dataset/`, `949/id/graph/` in `era-metadata.ttl`) |
| Changes | change set IRI + `/` + the first 8 hex digits of the SHA-1 of the entry's text | Stable when entries are reordered or added; an edited entry is a new record |
| The graph | `http://data.europa.eu/949/graph/changelog` | Next to `graph/ontology`, `graph/shacl` and `graph/skos` on ERA-Onto |

Two versions have no GitLab release, so their version IRI does not resolve: `v4.0.0-rc.1` and `v4.0.0-rc.2`.
A version IRI should resolve to that version; GitLab release pages are not persistent IRIs. ERA could
mint `http://data.europa.eu/949/4.0.0` and redirect it, keeping the GitLab pages as `rdfs:seeAlso`.

### Two dates per change

A change is **made** on the date of its revision or release candidate (`dct:date` of its change set) and
**published** on the date of the first version that ships it (`dct:issued` of the release candidate,
else of the release). "Between two dates" can mean either. CQ1 selects on the publication date and
returns both, and the viewer lets you choose. When an entry has no revision date (the release notes of
v3.3.4, for instance), the date it was made is unknown and is not invented: the queries fall back on the
release date with `COALESCE`.

Dates are `xsd:date` in DCTERMS properties, declared as annotation properties. `prov:startedAtTime` and
`prov:endedAtTime` need an `xsd:dateTime` the change log does not have.

## One source for `CHANGELOG.md` and `changelog.ttl`: the YAML records

The converter (below) derives the type, areas and terms of an entry from its words, and gets some of them wrong.
The record should state them, once. Here each release is one YAML file in [records/](records/), and the rest is
built from the records:

```mermaid
flowchart LR
  S["mapping/release.schema.json<br/>the structure"] -. checks .-> Y["records/v4.0.0.yaml<br/>one file per release"]
  Y --> T["scripts/changelog_records.py"]
  C["mapping/context.jsonld<br/>the mapping to RDF"] --> T
  O["ontology.ttl, shapes, SKOS<br/>to type the terms"] --> T
  T --> TTL["changelog.ttl"]
  T --> MD["CHANGELOG.md"]
  T --> H["the header annotations<br/>examples/ontology-header.ttl"]
  T --> V["the viewer"]
```

### The structure

[mapping/release.schema.json](mapping/release.schema.json) fixes it (JSON Schema 2020-12). An editor with
YAML support completes and checks a record from it, through the first line of the file. Here is a release in
preparation, invented for the example:

```yaml
# yaml-language-server: $schema=../mapping/release.schema.json
version: v4.0.1                    # the git tag; the file is records/v4.0.1.yaml
issued: 2026-12-15                 # leave it out until the release: CHANGELOG.md then says "Unreleased"
released_at: 2026-12-15T10:00:00Z  # optional: when the GitLab release was published
incompatible_with: [v4.0.0]        # optional: owl:incompatibleWith in the header
release_candidates:                # optional, in order
  - rc: 1
    issued: 2026-12-08
change_sets:                       # newest first, as CHANGELOG.md lists them
  - rc: 1                          # optional: first published in rc.1
    section: RINF                  # optional: a heading for a register or a tool
    revision: 2026-12-04           # optional: when the edits were made
    changes:
      - text: >-                   # the entry as CHANGELOG.md shows it: one paragraph of Markdown
          Narrowed the accepted range of `era:rbcID`. See issue
          [912](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/912).
        type: [changed]            # added, changed, renamed, moved, deprecated, removed, fixed
        components: [ontology, shapes]   # also concept-schemes, reference-data, application-guides, release-metadata,
                                         # tooling, telematics-pipeline, xsd2rdf
        areas: [rinf]              # rinf, eratv, evr, eradis, telematics, legislation, organisations, ocr, general
        breaking: true             # optional: CHANGELOG.md puts "NOT BACKWARD COMPATIBLE - " in front
        terms: [era:rbcID]         # the ERA terms it changes, as CURIEs
        # replacements:            # optional: which term replaces which, for a term the change retires
        #   - replaced: era:oldName        # the old term, and in `by` the new one, or several for a split;
        #     by: [era:newName]            # each is also in `terms`
        mentions: [xsd:string]     # optional: terms it only refers to
        issues:
          - https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/912
        # reported_by, fixed_in: optional, for the change tables of the tooling sections
```

The rest is computed, so that the record holds only what an author knows:

| From the record | The build computes |
|---|---|
| `version`, `rc` | the version IRIs (the `owl:versionIRI` pattern), `dcat:previousVersion`, the release type (major, minor, patch, release candidate), the labels |
| `rc`, `section`, `revision` | the IRI of the change set (`v4.0.0/rc.2`, `v3.2.0/rinf/2026-03-17`, `v3.3.0/2026-05-18`), and its `dct:date`: the revision, else the date of the release candidate |
| `text` | the IRI of the change: the first 8 hex digits of the SHA-1 of the text, as before |
| `terms` | `chg:affectedClass`, `chg:affectedProperty`, `chg:affectedAnnotation` or `chg:affectedTerm`, from what `ontology.ttl` declares (for a removed term, the release before it) |
| `replacements` | one `chg:TermReplacement` for each, at `{change}/replacement/{prefix}/{old name}` |
| no `issued` | `adms:status <http://purl.org/adms/status/UnderDevelopment>` on the version. The shapes accept a version with a date or with this status, not both |

The 378 migrated entries need no identifier: the computed ones are the IRIs published so far. A published IRI
must not change, though. When the text of a released entry is corrected, its record gets `id:` with the old
identifier, and `check --since` names it. The same goes for a change set (`id: rinf/2026-03-17`).

### The mapping

[mapping/context.jsonld](mapping/context.jsonld) is a JSON-LD 1.1 context. It says what each key means in RDF:
- `text` is `dct:description` in English;
- `type`, `components` and `areas` take their values in the concept schemes;
- `revision` and `issued` are `xsd:date`;
- `changes` is the inverse of `dct:isPartOf`.

The script resolves a record into a JSON-LD document: the IRIs, the version chain, the type of each term. rdflib
then reads that document with the context. So the mapping is data. A namespace decision (open question 1) is a
line of the context, not a change to the code.

One trap, tested: a value that is also a term of the context maps to that term. `xsd2rdf` is both a component
and a prefix, so the context redefines it within `components`.

[mapping/CHANGELOG.md.j2](mapping/CHANGELOG.md.j2) writes the Markdown, in the layout ERA's file has today.
[mapping/ontology-header.ttl.j2](mapping/ontology-header.ttl.j2) writes the header annotations.

### The tool, and when it runs

```bash
python3 -I scripts/changelog_records.py validate   # the schema, then the rules a schema cannot state
python3 -I scripts/changelog_records.py build      # data/changelog.ttl, data/CHANGELOG.md, data/och-operations.ttl, examples/ontology-header.ttl, the viewer
python3 -I scripts/changelog_records.py check      # exit 1 if one of them is not what the records build
```

`validate` checks these rules beyond the schema:
- each file is named after its version;
- release candidates are numbered 1, 2, 3, and dated in order, before the release;
- the change sets come in an order that `CHANGELOG.md` can show and read back;
- a change set is either a table or a list;
- `breaking: true` is set wherever the text says NOT BACKWARD COMPATIBLE;
- every prefix is declared in the context;
- `terms` holds ERA terms only, and other vocabularies go in `mentions`;
- the terms in `replacements` are also in `terms`, no term replaces itself, and none is replaced twice in one entry;
- only the newest version may have no date.

A term that no release declares is a warning. There are 22 today: removed shapes, and the typos listed under
"What the conversion found". So is a replaced term that the release still declares and does not mark deprecated.

On every change to this folder, [the workflow](../.github/workflows/changelog-records.yml) runs `check`:
1. the records are valid;
2. every output is what they build: the graph is compared as triples (so rdflib's formatting does not matter),
   and the other files byte for byte;
3. on a pull request, `--since` the base branch's `changelog.ttl`: no released change set or change loses its IRI;
4. the 61 tests in [tests/](tests/) run.

For a release tag, two more checks:
- `--release vX.Y.Z`: the record has its date, and it is the newest;
- `--ontology ontology.ttl`: the header links the change log of its version.

On ERA's `ontology.ttl` v4.0.0 as published, `--ontology` gives:
`the ontology header does not link its change log: add vann:changes <…/-/raw/v4.0.0/changelog.ttl>`.

[examples/gitlab-ci.yml](examples/gitlab-ci.yml) does the same in ERA's repository, with the records in
`changelog/`. It adds a manual job that loads `changelog.ttl` of the tag into `graph/changelog` on ERA-Onto.
Its commands were run on a copy of that layout: they build the same two files as this folder.

### When a release reaches PROD

[A second workflow](../.github/workflows/changelog-prod-release.yml) runs every day. It reads which release PROD
serves from the header of `graph/ontology` on ERA-Onto: `owl:versionInfo` and `owl:versionIRI`, which must name the
same release (UAT's header once said v4.0.0 while it served rc.4). When that release has no record, the workflow
prepares the update and opens a pull request:

1. `changelog_records.py prod --update` fetches the files of the release from GitLab. If the tag has no files, it
   stops there and changes nothing.
2. It adds a record for each release of that tag's `CHANGELOG.md` that has none, migrated as `migrate` does. The
   records already there are kept as they are, reviewed or not, so no published IRI moves.
3. It declares in `mapping/context.jsonld` the prefixes the new entries use, with the namespaces the release's
   files declare. A prefix named like a controlled value (`rinf`, `shapes`, …) would capture that value (the trap
   above), so the update stops and asks for a hand edit. Everything is validated before a file is written.
4. It moves [era-release.txt](era-release.txt) to the release, so the build types the terms against its ontology,
   shapes and code lists, and it rebuilds every output. `check` and `build` refuse ERA files in `.sources/` that are
   not the release `era-release.txt` names.
5. The workflow runs the checks of the first one (`check --since` the `changelog.ttl` of `main`, then the tests),
   pushes the branch `changelog/prod-<version>` and opens the pull request. Its body says what changed and what to
   review:
   - the classification of the new entries, derived by rule;
   - the terms they name that the release does not declare;
   - the entries typed as renamed, whose `replacements` are to be added by hand;
   - the prefixes added;
   - any entry of an earlier release that ERA changed in its file (reported, not applied).

Nothing reaches `main` without review. While the pull request is open, the next runs do nothing; once it is merged,
PROD and the records agree. `scripts/check.py` needs Java and ROBOT, so the reviewer runs it before merging.

```bash
python3 -I scripts/changelog_records.py prod            # which release PROD serves, against the records
python3 -I scripts/changelog_records.py prod --update   # record it and rebuild: what the workflow runs
```

**Run on 16 December 2026.** PROD served v4.0.1, released on GitLab that morning, and the records stopped at v4.0.0.
On a copy of this folder, the update:
- added `records/v4.0.1.yaml` with its 23 entries;
- declared 11 prefixes, among them `era-mf:`, `era-pub-act:` and `era-sh-eratv:`;
- built 24 versions, 401 changes and 4,038 triples, with no published IRI lost.

The result passed the 34 tests, `check.py` (10 of 10, the OWL 2 DL profile, HermiT and Openllet included) and the
viewer check (16 of 16). A second run found nothing to do. The workflow opens that pull request on its first run.

A workflow can open a pull request only if "Allow GitHub Actions to create and approve pull requests" is on
(Settings > Actions > General). Otherwise, it pushes the branch and opens an issue with the link that opens the
pull request.

### Nothing lost

`changelog_records.py migrate` wrote the 18 records from `CHANGELOG.md` at v4.0.0. In each record, the type,
components, areas and terms are still the ones derived by rule, to be reviewed. The tests show that nothing was
lost:
- **The same graph.** The records build the graph the Markdown converter builds: 3,679 triples, the same.
  Only the provenance of the build differs, and the replacements, which were added to the records by hand.
- **A drop-in `CHANGELOG.md`.** The generated file reads back with every release, release candidate, section,
  revision and entry, in order, and the converter turns it into the same graph again. Only the form is made
  regular: one revision heading form (`### Revision 2026-05-18`), list items for the six indented v3.1.1
  entries, and minimal tables.
- **The same answers.** CQ1 to CQ9 give the same results as before.

## How `ontology.ttl` links to it

See [examples/ontology-header.ttl](examples/ontology-header.ttl). In short:

```turtle
<http://data.europa.eu/949/> a owl:Ontology ;
    owl:versionIRI   <https://gitlab.com/…/era-ontology/-/releases/v4.0.0> ;   # unchanged
    owl:priorVersion <https://gitlab.com/…/era-ontology/-/releases/v3.3.4> ;   # unchanged
    vann:changes        <https://gitlab.com/…/era-ontology/-/raw/v4.0.0/changelog.ttl> ;   # NEW: the change log, as Turtle
    prov:has_provenance <https://gitlab.com/…/era-ontology/-/raw/v4.0.0/changelog.ttl> ;   # NEW: the same, for PROV-AQ clients
    prov:has_query_service <https://graph.data.era.europa.eu/repositories/ERA-Onto> ;      # NEW: where to query it
    rdfs:seeAlso <https://gitlab.com/…/era-ontology/-/blob/v4.0.0/CHANGELOG.md> ;           # the same records, for people
    owl:incompatibleWith <https://gitlab.com/…/era-ontology/-/releases/v3.3.4> ;   # NEW: incompatible_with of the record
    adms:versionNotes "v4.0.0 (23 November 2026), after v3.3.4: 204 change log entries, …"@en ;   # NEW: computed from the records
    dcterms:modified "2026-11-23"^^xsd:date .   # REPLACES 117 values; the 49,005-character skos:changeNote goes

<https://gitlab.com/…/era-ontology/-/raw/v4.0.0/changelog.ttl>                    # NEW: what the linked file is
    dcterms:format <http://publications.europa.eu/resource/authority/file-type/RDF_TURTLE> ;
    dcterms:conformsTo <http://data.europa.eu/dy6/def/chg/> ;
    dcterms:source <https://gitlab.com/…/era-ontology/-/tree/v4.0.0/changelog> .
```

- **The link is the Turtle file of the version, by `vann:changes`.** VANN defines it as "a reference to a
  resource that describes changes between this version of a vocabulary and the previous". That is the relation,
  from the vocabulary made to annotate vocabularies. The file of v4.0.0 holds every version up to v4.0.0.
- **The IRI is the file at the release tag.** It cannot change after the release, and it resolves to the file
  that `ontology.ttl` was released with. GitLab serves raw files as `text/plain`, so the header states the format.
  The same file is what ERA-Onto loads as `graph/changelog`, which `prov:has_query_service` points to. A
  persistent IRI that redirects to it would be better still (open question 3).
- **`prov:has_provenance` (PROV-AQ) points to the same file**, for clients that follow provenance links.
  PROV-AQ adds `prov:has_provenance` and `prov:has_query_service` to the PROV namespace, and W3C's
  [`prov.ttl`](https://www.w3.org/ns/prov.ttl) declares them `owl:ObjectProperty`. An ontology header holds
  annotations only, so the header declares them as annotation properties. It stays in OWL 2 DL as long as W3C's
  `prov.ttl` or `prov-aq.ttl` is not loaded with it; PROV-O (`prov-o.ttl`) does not declare them.
- **`check --ontology` verifies the link at each release tag.**

- **Linked, not imported.** With `owl:imports`, a reasoner would load about 380 activities as individuals,
  the change log's terms would enter the ontology's signature, and every release would import its own
  history. The change log is metadata about the ontology, so it is linked, with annotation properties
  (`vann:changes`, PROV-AQ's `prov:has_provenance`). The header stays in OWL 2 DL (checked below).
- **The version IRIs are the join.** The change log's version records use the header's `owl:versionIRI`
  values, so `owl:priorVersion` in the header and `dcat:previousVersion` in the change log say the same.
- **Terms keep `dcterms:created` and `dcterms:modified`.** A term's history is a query (CQ3), not a new
  annotation on each term. CQ7 checks that the two agree.
- **The change log graph goes next to the others on ERA-Onto** (PROD already serves `graph/ontology`,
  `graph/shacl` and `graph/skos` there, with v4.0.0). Its default graph is the union, so the queries need no
  `GRAPH` clause.

## Answers and validation

`python3 scripts/check.py` writes this section (run on 2026-12-31, sources at tag `v4.0.2`):

<!-- results -->
| Check | Result |
|---|---|
| Turtle syntax of 7 files | pass |
| SHACL: the change log has no violation | pass |
| SHACL: the change log with its OCH operations has no violation | pass |
| SHACL: all 21 invalid probes are reported | pass |
| Affected terms: chg:affectedClass, chg:affectedProperty, chg:affectedAnnotation by the type the ontology declares | pass (95 affectedClass, 234 affectedProperty, 8 affectedAnnotation, 145 affectedTerm; 4 terms typed from the release before) |
| OWL 2 DL profile: vocabulary + concepts | pass |
| OWL 2 DL profile: vocabulary + concepts + change log | pass |
| OWL 2 DL profile: the proposed ontology header | pass |
| OWL 2 DL profile: the change log and header add no violation to the ERA ontology v4.0.2 | pass (ERA v4.0.2 alone: 3731 violations; with the change log: 3722) |
| HermiT: vocabulary + concepts + change log are consistent | pass |
| Openllet: vocabulary + concepts + change log are consistent | pass |

SHACL warnings on the change log: 3 (in `results/shacl-warnings.txt`):

- `v3.1.3/2025-06-16`: Dated 2025-06-16, on or before v3.1.2 (2025-06-27), the release before v3.1.3: the edits would be in v3.1.2.
- `v4.0.0-rc.1`: No publication time: there is no GitLab release for this version, so its version IRI does not resolve.
- `v4.0.0-rc.2`: No publication time: there is no GitLab release for this version, so its version IRI does not resolve.

| Competency question | Parameters | Rows | CSV |
|---|---|---|---|
| CQ1 changes between dates | published 1 Oct to 30 Nov 2026 | 181 | [cq1-changes-between-dates.csv](results/cq1-changes-between-dates.csv) |
| CQ2 changes since version | since v4.0.0 | 24 | [cq2-changes-since-version.csv](results/cq2-changes-since-version.csv) |
| CQ2 changes since version | since v3.3.4 | 65 | [cq2-changes-since-version-v3.3.4.csv](results/cq2-changes-since-version-v3.3.4.csv) |
| CQ3 term history | era:rbcID | 3 | [cq3-term-history.csv](results/cq3-term-history.csv) |
| CQ4 breaking changes | since v3.3.4 | 8 | [cq4-breaking-changes.csv](results/cq4-breaking-changes.csv) |
| CQ5 summary per release | every release | 19 | [cq5-summary-per-release.csv](results/cq5-summary-per-release.csv) |
| CQ6 rinf parameters changed | since v3.3.4 | 79 | [cq6-rinf-parameters-changed.csv](results/cq6-rinf-parameters-changed.csv) |
| CQ7 documentation gaps | changes made 1 Sep to 30 Nov 2026 | 26 | [cq7-documentation-gaps.csv](results/cq7-documentation-gaps.csv) |
| CQ8 release that introduced | era:CaseApplicability | 1 | [cq8-release-that-introduced.csv](results/cq8-release-that-introduced.csv) |
| CQ9 classes and properties changed | since v3.3.4 | 14 | [cq9-classes-and-properties-changed.csv](results/cq9-classes-and-properties-changed.csv) |
| CQ10 term replacements | since v3.3.4 | 5 | [cq10-term-replacements.csv](results/cq10-term-replacements.csv) |
| CQ11 my terms to migrate | 7 terms, since v3.3.4 | 7 | [cq11-my-terms-to-migrate.csv](results/cq11-my-terms-to-migrate.csv) |
| CQ12 shapes changed | since v4.0.0 | 11 | [cq12-shapes-changed.csv](results/cq12-shapes-changed.csv) |
| CQ13 code lists changed | since v4.0.0 | 18 | [cq13-code-lists-changed.csv](results/cq13-code-lists-changed.csv) |
| CQ14 issues resolved | since v4.0.0 | 22 | [cq14-issues-resolved.csv](results/cq14-issues-resolved.csv) |
| CQ15 new in release candidate | v4.0.0-rc.5 | 55 | [cq15-new-in-release-candidate.csv](results/cq15-new-in-release-candidate.csv) |

In v4.0.2 (CQ5): 1 changes, 0 of them to the build tooling only; 0 declared not backward compatible; 0 added, 1 changed (with renamed and moved), 0 deprecated, 0 removed, 0 fixed; 0 first published in a release candidate.
Since v3.3.4, 2 changes declared not backward compatible are outside the build tooling (CQ4); CQ4 adds 6 renames and removals of terms that v4.0.2 no longer defines.
Since v4.0.0 (CQ2): 24 rows (v4.0.1, v4.0.2). Since v3.3.4: 3 releases (v4.0.0, v4.0.1, v4.0.2), 228 changes (CQ2 counts a change once per area and type, CQ5 once).
Since v3.3.4, by kind (CQ9; one term can have several change types): classes: 19 added, 17 changed, 6 removed, 5 renamed, 4 fixed, 2 moved; object and datatype properties: 50 changed, 32 added, 17 renamed, 11 removed, 7 fixed, 7 moved; annotation properties: 2 added, 1 changed.
<!-- /results -->

## What the conversion found in `CHANGELOG.md`

The full list is in [results/build-report.md](results/build-report.md). The points worth fixing at the source:

- **Dates.** Two formats in revision headings; nine releases dated one to four days before their GitLab
  release (v3.2.1: 27 March in the change log, 31 March on GitLab); `### Revision 2025-06-16` under v3.1.3
  dates edits before v3.1.2 was released (SHACL warning). It is the same heading as in v3.1.2, so
  probably a copy or a typo.
- **The tag `v4.0.0` points to commit `58258078`**, while the GitLab release names `7ac6de18` ("Release
  v4.0.0"), 40 minutes later. `CHANGELOG.md` and `ontology.ttl` are identical in both.
- **Names.** 22 ERA names in entries are not in v4.0.0. Most are history (removed or renamed:
  `era:orientation`, `era:TechnicalSpecForInteroperability`, the `*FutureRequired` shapes), but some are
  typos in the change log: `era:leagalDeadline`, `era:TopologicalCoordinates` (the class is singular),
  `era:minCount` (which is the very typo the entry says it fixed in a shape).
- **Issues.** Two references have no link ("(issue 205)", "(see issue Gitlab #165)"); 97 entries link one.
- **Markdown.** Six v3.1.1 entries are indented four spaces, so they render as code, not as a list.

## How the entries were classified, and how well

The change type, the component and the area of each entry are **derived** by
[build_changelog.py](scripts/build_changelog.py):

- the change type from its first verb (and later verbs after `;` or `and`);
- the component and the area from its words (link targets excluded) and its section heading (RINF, ERATV,
  Telematics, xsd2rdf);
- also from the terms it names: the file a shape comes from, the RINF, ERATV or EVR index of a property, and
  the properties that use a code list.

The terms are resolved against the v4.0.0 ontology, shapes and concept schemes: `era:…` CURIEs, and bare
names such as `HasPartTrackOP` or `ETCSEquipmentLevels` when they match exactly one term.

An audit of 30 random entries, read by hand:

| | Right | Notes |
|---|---|---|
| Change type | 28 / 30 | Two telematics pipeline rows ("a shared term is deprecated only on…" is a change, not a deprecation) |
| Component | 29 / 30 | One incomplete (`era:state` changed with its shapes: shapes found, ontology missed) |
| Area | 25 / 30 right, 0 wrong | Five fell back to "general" where a register applies (`era:offsetFromOrigin` is RINF) |

So the bootstrap is good enough to browse and to count. It is not good enough to be the record. The
original text is always kept, and the target is that authors state these values when they write an entry
(see below).

## Migration path for ERA

1. **Now, no change to how the change log is written.** Run the converter on each release, load
   `changelog.ttl` into ERA-Onto as `graph/changelog`, and add the header annotations. No existing IRI
   changes; everything added to `ontology.ttl` is an annotation.
2. **Next, light conventions in `CHANGELOG.md`.** One heading form, `### Revision YYYY-MM-DD`; the change
   type as the first word; terms in backticks as CURIEs; issues as links; `NOT BACKWARD COMPATIBLE -` kept as
   is; and an optional `Areas: RINF, EVR` tail.
3. **Then, the YAML records as the source.** This step is built and tested here (see "One source", above):
   - review the migrated classification once;
   - move `records/`, `mapping/` and the tool into the repository;
   - let CI keep `CHANGELOG.md`, `changelog.ttl` and the header link in step with the records.

   No IRI changes: the records rebuild the IRIs published today. Step 2 is then needed only for as long as the
   change log stays in Markdown.

### Alternatives considered

- **A vocabulary already in LOV.** [lov-review.md](lov-review.md) compares `chg:` with the five closest. The nearest, the OWL Change
  Ontology, describes edits to OWL terms, and `chg:operation` links to it: 231 of the 402 entries here concern shapes, code lists or tooling only.
- **Keep `skos:changeNote` and `skos:historyNote` on the header and the terms** (today's practice). They are
  readable, but not queryable by date, version, type or term, and a 49,005-character note is not read.
- **Import the change log into the ontology.** Rejected: see "Linked, not imported".
- **Change types as subclasses of `chg:Change`** (as the DOAP change-set vocabulary does). Rejected for SKOS
  concepts: a new type is a new concept, not a change to the vocabulary, and `skos:broader*` gives
  "changed, renamed or moved" in one query. [onto-annotation/](../onto-annotation/) compares the two modellings.
- **Each change `prov:generated` the version.** Wrong in PROV: an entity has a single generation.
  `chg:releasedIn` is a sub-property of `prov:influenced` instead.
- **The records in Turtle, or `CHANGELOG.md` with stricter conventions as the source.** Turtle is the output,
  and it is harder to write by hand than a list. Markdown cannot hold the type, areas and terms without
  becoming a format of its own. YAML is the smallest step from what authors write today, and a schema can check
  it in the editor.
- **An RML or YARRRML mapping from the YAML.** It can state the same mapping, but it needs an engine (RMLMapper
  or Morph-KGC). It also needs functions for what a mapping cannot do here: typing a term against the ontology,
  and chaining the versions. A JSON-LD context does the mapping with rdflib, which the tools already use.
- **Triple-level diffs between releases** (computed by comparing two versions). These are precise and
  complete, but they carry no intent, issue or breaking flag. They complement this proposal: the edits to OWL terms
  are computed as OCH operations and linked from the entries.

### Open questions for ERA

1. Namespace of the vocabulary: dy6 (proposed, as non-regulated metadata) or 949?
2. IRIs of the records under `949/id/changelog/`, and of the graph `949/graph/changelog`?
3. Persistent version IRIs (`949/4.0.0`) instead of GitLab release pages, and GitLab releases for rc.1 and rc.2?
   And a persistent IRI for the change log file of each version, redirecting to the file at its tag?
4. Who curates the type, area and affected terms of an entry: the author of the change, or the release manager?

## The viewer for railway experts

[ontology-changes.html](ontology-changes.html) is one self-contained page, with no external code. It shows:

- the period: by release ("in v4.0.0", "since v3.3.0") or by date, made or published, and release candidates
  as releases if wanted;
- a headline sentence, tiles by change type, and a timeline of the releases;
- filters by register or domain (RINF, ERATV, EVR, ERADIS, telematics…) and by what a change touches (OWL,
  SHACL, SKOS…);
- a search by parameter name, RINF, ERATV or EVR index, or term.

Each change keeps its original wording, with its terms shown by label and index. A click on a term opens its
whole history. A renamed or split term shows what replaces it, on the change and in its history. Changes that only touch the build tooling (telematics pipeline, xsd2rdf: 85 of the 204 in
v4.0.0) are hidden unless asked for. Links carry the state (`#from=v3.3.4&to=v4.0.0&area=rinf`), and the
changes shown can be downloaded as CSV.

A panel at the end shows the model: the terms of the vocabulary, the controlled values and the validation rules. The
page has no label of its own for them: the build reads [vocabulary/chg.ttl](vocabulary/chg.ttl),
[vocabulary/chg-concepts.ttl](vocabulary/chg-concepts.ttl) and
[shapes/changelog-shapes.ttl](shapes/changelog-shapes.ttl).

**It follows the model by itself.** A push to a branch that changes the vocabulary, the concepts, the shapes, the records
or the mapping starts [changelog-rebuild.yml](../.github/workflows/changelog-rebuild.yml). It rebuilds the outputs,
commits them to that branch and runs the checks on the new commit. It never pushes to `main`: there, a stale output
fails the check. Merging the branch publishes the page. A new release of ERA's own ontology, shapes and code lists comes in
through the daily workflow (see "When a release reaches PROD").

It is published with the other tools by [.github/workflows/pages.yml](../.github/workflows/pages.yml), as
`ontology-changes.html`. `python3 scripts/viewer_check.py` tests it in a headless browser.

## Run it

```bash
pip install -r requirements.txt                   # rdflib, pyshacl, PyYAML, jsonschema, Jinja2, pytest (the tested versions)
python3 -I scripts/changelog_records.py fetch     # the ERA files at the tag in era-release.txt into .sources/: ontology, shapes, code lists
python3 -I scripts/changelog_records.py build     # records/ -> data/changelog.ttl, data/CHANGELOG.md, examples/ontology-header.ttl,
                                                  # data/och-operations.ttl, the viewer
python3 -I scripts/changelog_records.py check     # the same, comparing instead of writing (what CI runs)
python3 -I scripts/changelog_records.py prod      # which release PROD serves; --update records a new one (see above)
python3 -m pytest -q tests                        # the 61 tests
python3 scripts/check.py                          # syntax, SHACL, OWL 2 DL profile, HermiT, Openllet, the CQs -> results/, this README
python3 scripts/viewer_check.py                   # the viewer in a headless browser
```

From `CHANGELOG.md`, the path while the change log is still written in Markdown:

```bash
python3 -I scripts/build_changelog.py             # what the conversion finds -> results/build-report.md (--data: data/ and the viewer too)
python3 -I scripts/changelog_records.py migrate   # CHANGELOG.md -> records/: the bootstrap, run once
```

`scripts/check.py` also needs Java 17+, [ROBOT](https://robot.obolibrary.org/) (`ROBOT_JAR`, default
`~/robot/robot.jar`) and, for the second reasoner, Maven: it resolves [Openllet](https://github.com/Galigator/openllet)
2.6.5 from [scripts/openllet/pom.xml](scripts/openllet/pom.xml) once and keeps the classpath in `.sources/`. Without
Maven, set `OPENLLET_CP` to a classpath that holds `openllet-cli`. The viewer check needs Playwright.
`build_changelog.py --ref` reads another tag or branch.
