# Change log vocabularies in LOV, compared with `chg:`

Is there already a vocabulary for this in [Linked Open Vocabularies](https://lov.linkeddata.es/)? Searched on
31 December 2026.

**In short.** No vocabulary found covers a change log entry as its authors write it. The closest is the OWL Change
Ontology (OCH), which describes edits to OWL terms. It fits next to `chg:`, not in place of it: 231 of the 402 entries of
the ERA change log do not touch the OWL ontology at all, but its SHACL shapes, code lists or tooling.

## What the search returns

[`Changelog`](https://lov.linkeddata.es/dataset/terms?q=Changelog) gives four terms from three vocabularies:

| Term | Definition (shortened) | About ontologies? |
|---|---|---|
| `och:Changelog` | "The set of change operations between ontology versions" | **Yes** |
| `och:fromChangelog` | A given change belongs to a change log | **Yes** |
| `rains:ChangeLog` | A log of deviations from a design specification, or from a recommendation of an AI system | No: accountability of AI systems |
| `pko:changelogDescription` | Text on the updates of a procedure since its previous version | No: versions of procedures |

A vocabulary may not use the word, so we also searched for *change log, changeset, change set, change note, ontology change,
release notes, renamed, replaced by, deprecated, version, revision, breaking change* and *affected*. This adds:

| Vocabulary | What it is for |
|---|---|
| `cs:` [Changeset](http://purl.org/vocab/changeset/schema) (Talis, 2009) | The triples added to and removed from the description of one resource |
| `dsn:` [DSNotify Eventsets](http://purl.org/dsnotify/vocab/eventset/) (2014) | Resources created, updated, moved or removed in a data set |
| `cwrc:` [CWRC](http://sparql.cwrc.ca/ontologies/cwrc) (2018) | One class, `cwrc:ChangeSet`, for changes to that ontology, with `cwrc:affectedEntity` |
| `lh:` [LegalHTML](https://w3id.org/legalhtml/ov) (2023) | Amendments to legal texts |

Left out: `tsnc:` (changes of statistical territories), `dady:` (how often a data set changes), `skos:changeNote` (free text), and
`prov:`, `pav:`, `dct:isReplacedBy` and `owl:deprecated`, which say something of versions or terms but do not describe a change. `chg:` builds
on PROV-O and DCMI Terms. No search term about breaking changes returned a relevant result.

## Comparison

"–" means that the vocabulary has no term of its own for it; a general one, such as `dct:description`, could be added.

| | `chg:` (this proposal) | `och:` | `cs:` | `dsn:` | `cwrc:` | `lh:` |
|---|---|---|---|---|---|---|
| One record is | a change log entry | one edit to an OWL entity | a delta of one resource | an event on a resource | a set of ontology edits | an amendment |
| Groups changes | `ChangeSet` | `Changelog`, `ChangeSet` | – (a chain, `precedingChangeSet`) | `Eventset` | `ChangeSet` | `ChangeSet` |
| Original text | `dct:description`, required | – | `changeReason` | `hasReason` (a link) | – | – |
| Kind of change | 7 SKOS concepts | one class per operation (add, remove, rename, deprecate, by kind of term) | `addition`, `removal` | create, update, move, remove | – | textual, force, efficacy |
| Affected terms | `affectedTerm` and 3 sub-properties | a property per operation | `subjectOfChange` | `targetResource` (a literal) | `affectedEntity` | – |
| Old name to new name | `TermReplacement` | `RenameEntity` | – | `MoveEvent` | – | `replacedContent` (text) |
| One term split into several | yes | – | – | – | – | – |
| Exact axiom edited (domain, range, hierarchy…) | through `operation`, which links to OCH | **yes** | **yes, as triples** | link only | – | – |
| SHACL shapes, code lists, tooling | `component` | – | any resource | any resource | – | – |
| Versions before and after | `releasedIn`, `dcat:previousVersion` | `prevVersion`, `newVersion` | – | source and target data sets | – | – |
| Release candidates | `preReleasedIn` | – | – | – | – | – |
| Breaking change | `breakingChange` | – | – | – | – | – |
| Issue | `issue` | – | – | – | – | – |
| Register or domain concerned | `area` | – | – | – | – | – |
| Validation shapes | published with it | none found in LOV's file | none found | none found | none found | none found |
| Used by a tool | viewer and queries here | [OntoRipple](https://github.com/oeg-upm/OntoRipple) updates RML mappings and SHACL shapes | not checked | not checked | not checked | not checked |
| Version in LOV | not in LOV | 2.0.0 (2024) | 2009 | 2014 | 0.99.80 (2018) | 2023 |

`rains:` and `pko:` are not in the table: they match the word and not the subject.

## OCH in detail

**What it does better.** It states the exact edit: `och:AddDomain`, `och:RemoveSubClass`, `och:RenameEntity`, over 61 classes and 71 properties.
A program can apply that, and OntoRipple does. `chg:` has no terms for it, so since version 0.3.0 `chg:operation` links an entry to its OCH operations.

**What it cannot say of ERA's change log.**
- *Scope.* Its operations cover classes, properties and individuals. Of the 402 entries, 231 (57%) have no OWL part; 63 of them concern
  SHACL shapes only.
- *The entry.* One ERA entry can add a class, rename another and give the reason and issue. In OCH this is several operations, and
  nothing of its own holds the text, the issue, the candidate or whether the change is breaking.
- *OWL 2 DL.* The copy in LOV is outside the profile (ROBOT): properties have `owl:Class` or `rdfs:Resource` as range, which the profile
  reserves. They are also object properties, so the ERA classes they point to become individuals. `chg:` uses annotation properties for this reason.

## What we recommend

Points 2 to 4 are applied in `chg:` 0.3.0.

1. **Keep `chg:`** for the entry, and do not present it as the first vocabulary with a "change log": OCH has one.
2. **Link the two levels.** The build computes OCH operations from the diff of two releases, and `chg:operation` points from a `chg:Change` to
   those that carry it out ([data/och-operations.ttl](data/och-operations.ttl)). Operations without a link show the edits that no entry tells of clearly.
3. **Document close terms, without equivalence.** A `chg:TermReplacement` with one replacing term is close to `och:RenameEntity`
   (`chg:replacedTerm` ~ `och:outdatedEntityName`, `chg:replacingTerm` ~ `och:renamedEntityName`).
   `chg:ChangeSet`, `och:ChangeSet` and `cs:ChangeSet` share a name only: an activity, a data set and a delta of triples.
4. **Beware of two ERA names.** `era:affectedClass` and `era:affectedProperty` already exist, as annotations on SHACL shapes that name
   what the shape validates. `chg:affectedClass` and `chg:affectedProperty` mean something else. Their scope notes say so.
5. **Submit `chg:` to LOV** once its IRIs resolve.

## Limits

LOV's search matches names and labels, and only lists vocabularies submitted to it. [KGCL](https://doi.org/10.1093/database/baae133), a change
language for ontologies and knowledge graphs, did not come up in these searches. The comparison reads the definitions in the files that LOV holds, and OCH, the only close
match, is the only one checked against the ERA change log.
