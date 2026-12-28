# The object of assessment: two modelling patterns for the ERA ontology

A proposal, 23 December 2026. It finds what the railway legislation means by "object of assessment", shows how the ERA ontology v4.0.2 and VPA v1.2 handle it today, and proposes two patterns. A reasoner and SHACL test both patterns. All example data in `examples/` is illustrative: its names, products and lines are invented.

## Summary

- **The law uses "object of assessment" as a field, not a defined term.** Implementing Regulation (EU) 2019/250 has an "Object of Assessment" field in two templates: the EC intermediate statement of verification (Annex IV) and the EC certificate (Annex V). The field names what one assessment examined: a constituent, a subsystem or a part of one, at some or all stages of verification. It must "enable unique identification and allow for traceability". The three EC declaration templates (Annexes I to III) identify their constituent or subsystem with the same footnote. The CSM on risk assessment, Regulation (EU) No 402/2013, says "system under assessment" for the same idea. ERA's clarification note 1209/186 uses "object of assessment" when a notified body checks that an assessment body's report covers what it assessed itself.
- **ISO/IEC 17000:2020 splits the notion in two.** Its "object of conformity assessment" (4.2) is the entity: "entity to which specified requirements apply". What part of it an attestation covers is the "scope of attestation" (7.4). The legal field holds both. Pattern A models the first, pattern B both.
- **The ERA ontology has no term for it.** ERADIS-KG keeps it as text: `dct:description` on each of the 43,645 current certificates, and ERA's UAT shape already calls that text the "Object of Assessment".
- **Nor does it have a class for a constituent as a product.** Its only constituent class is the TSI's specification of one, a `vpa:Requirement`. A product typed with it can't be the material object of a case: HermiT finds the merge with VPA inconsistent (Fig. 1).
- **Pattern A** treats the object of assessment as a role an existing entity plays; the reasoner infers it.
- **Pattern B** makes it an entity of its own, an assessment scope (`asmtb:AssessmentScope`). It is a `vpa:Scope` that says what was examined: which entity, which parts, which stages, which change.
- **Named generically, not "object".** In ISO's vocabulary the object is the entity, so pattern B's class is named after what it is, the delimitation: the assessment scope. The legal name stays as an alternative label (section 6.1). Pattern A's role class is `asmta:AssessedEntity`.
- **W3C Verifiable Credentials: reused for exchange, not in the ontology.** If ERA issues a certificate or declaration as a verifiable credential, its subject is the assessment scope, so its claims cover what was assessed and no more. Making `asmtb:assessmentScope` a sub-property of `cred:credentialSubject` would make every ERADIS document a verifiable credential; the tests show it (section 6.2).
- **Both are consistent** with the ERA ontology and VPA and are in OWL 2 DL. All 67 checks of `tests/run_reasoning.py` pass.
- **22 competency questions:** pattern B answers 20, and the other two each need one more term. Pattern A answers 12 fully and 2 in part. It answers the other 8 wrongly or not at all, because a stage, a part or a change has no node to hang on.
- **Recommendation: pattern B.** It is what the templates describe, a uniquely identified delimitation of what was assessed, and it plugs into VPA through `vpa:Scope` and `vpa:documentScope`. It answers "do these documents cover the same object of assessment?" with one join, where pattern A needs four nested negations. It keeps pattern A's role as an inferred class. On eleven weighted criteria it scores 85 out of 100 against pattern A's 50 (section 7.1).

## Contents

| Path | What |
|---|---|
| `patterns/common.ttl` | Terms both patterns use: the assessment, its link to the document, the assessed things, the stages of verification |
| `patterns/pattern-a-role.ttl` | Pattern A, the role |
| `patterns/pattern-b-reified.ttl` | Pattern B, the assessment scope (reified) |
| `examples/` | One illustrative scenario (entities, documents) and how each pattern records it; `current-model.ttl` is today's model; `pattern-b-vc.ttl` issues two of the documents as W3C verifiable credentials |
| `tests/run_reasoning.py` | Merges each case with the ERA ontology and VPA, reasons with HermiT, answers the competency questions with Jena, runs the SHACL shapes, checks the OWL 2 DL profile |
| `tests/shapes.ttl` | The "same object of assessment" rule of ERA 1209/186, as SHACL-SPARQL for each pattern |
| `tests/results.md` | The last run's results, written by the script |
| `migration/eradis-to-pattern-b.rq` | A sketch converting ERADIS-KG certificates to pattern B |
| `figures/` | The three diagrams below |

## 1. Method

- **NeOn methodology:**
  - reuse of non-ontological resources: the legal templates and their footnotes;
  - reuse of ontologies: the ERA ontology, VPA and PROV-O, and for exchange the W3C credentials vocabulary;
  - reuse of ontology design patterns.
- **eXtreme Design:** the competency questions below drive the content, and each pattern is tested against them.
- **Content patterns from ontologydesignpatterns.org:**
  - Participation and ObjectRole for pattern A;
  - Description and Situation, and Part-of, for pattern B;
  - the assessment is the reified relation of the W3C note on n-ary relations (use case 3).
- **OntoClean:** "object of assessment" is anti-rigid and relationally dependent. Nothing is an object of assessment by its nature, only while an assessment examines it. So it is a role. Things of different kinds play it (vehicle types, products, subsystems, quality management systems), which makes it a role mixin with no common superclass.
- **Testing:**
  - HermiT for consistency and classification;
  - SPARQL for the competency questions;
  - SHACL for the closed-world rule of ERA 1209/186, kept out of the OWL axioms on purpose.

### Competency questions

CQ1 to CQ7 come from the legal texts. CQ8 to CQ22 add:
- the EC declaration templates (2019/250, Annexes I to III);
- the fields ERADIS-KG records (issuer, state, replaced document, conditions of use);
- ISO/IEC 17000:2020.

The A and B columns say how each pattern answers, in the scenario of `examples/`. Every answer is a check in `tests/run_reasoning.py`, except where a pattern has nothing to query: CQ6 and CQ8 in pattern A, and CQ13 and CQ17 in both. The questions keep the legal term, "object of assessment"; pattern B answers them with its assessment scope.

| | Question | Where it comes from | A | B |
|---|---|---|---|---|
| | **The object of assessment** | | | |
| CQ1 | What object of assessment does a certificate, statement or report cover? | 2019/250, Annexes IV and V | yes | yes |
| CQ2 | Which documents cover the same object of assessment as a given assessment body's report? | ERA 1209/186, Table 2, (4) and (e) | only with four nested negations | yes, one join |
| CQ3 | Which entities are, or have been, an object of assessment? | ISO/IEC 17000:2020, 4.2 | yes | yes |
| CQ8 | How is an object of assessment identified: by which description, and which serial, project or drawing numbers or stretch of line? | 2019/250, Annexes I to V, footnotes: "unique identification and allow for traceability" | no: no node to carry it | yes |
| CQ9 | Which documents cover an entity, as a whole or through one of its parts? | 2019/250, footnotes ("traceability"); 2016/797, Article 15(7) | yes | yes |
| CQ10 | Which products have been certified as a given constituent, as a TSI specifies it? | 2016/797, Article 2(7); 2019/250, Annex V | yes | yes |
| | **Documents over time** | | | |
| CQ11 | Which documents, current or replaced, have covered the same object of assessment? | 2019/250, Annexes II and III ("Reference to former EC declaration"); ERADIS `dct:replaces` | yes | yes |
| CQ12 | Which documents on an object of assessment are in force? | ISO/IEC 17000:2020, 8.1 to 8.3; ERADIS `era:state` | yes | yes |
| CQ13 | Which part of a document's object of assessment is suspended or withdrawn? | ISO/IEC 17000:2020, 8.2: "for all or part of the specified scope of attestation" | no | not yet: one term (see section 8) |
| | **Parts, stages and changes** | | | |
| CQ4 | Which stages of verification does a document cover? | 2016/797, Annex IV, 2.2.3 | yes | yes |
| CQ5 | Which documents' objects are part of a certificate's object? | 2016/797, Annex IV, 2.3.2: the notified body takes the intermediate statements into account | yes | yes |
| CQ6 | Which objects are limited to some stages, or to some parts? | 2016/797, Annex IV, 2.2.1 | no: no node to classify | yes |
| CQ7 | For a change, which part was changed? | 2016/797, Annex IV, 2.3.3 | ambiguous | yes |
| CQ14 | Which parts of a subsystem have not been assessed on their own? | 2016/797, Article 15(7) and Annex IV, 2.2.1 | yes | yes |
| CQ15 | Which stages of verification of a part have no document limited to them? | 2016/797, Article 15(6) and Annex IV, 2.2.3 | yes | yes |
| CQ16 | Which documents cover the whole of a vehicle type, and which only a change to it? | 2016/797, Annex IV, 2.3.3; 2019/250, Annex III ("The changed part of the subsystem") | no: both cover the type | yes |
| CQ17 | For a change, which interfaces to the unchanged parts does the assessment cover? | 2016/797, Annex IV, 2.3.3: "and their interfaces to the unchanged parts" | no | not yet: one term (see section 8) |
| | **Relations between documents** | | | |
| CQ18 | Which documents take into account a document whose object of assessment is neither theirs nor a part of it? | 2016/797, Annex IV, 2.3.2; ERA 1209/186, Table 2, (4) | wrong: misses I2 | yes |
| CQ19 | Does an EC declaration cover the same object as the certificates it is in accordance with? | 2019/250, Annex II, fields 3 and 6 | yes | yes |
| | **Requirements, bodies and conditions** | | | |
| CQ20 | Which objects of assessment were assessed against a given TSI, for instance to see what a revision affects? | 2019/250, "Assessment Requirements"; ISO/IEC 17000:2020, 5.1 | in part: entities, not stages | yes |
| CQ21 | Who issued each document on an object of assessment, and in which role: notified body, assessment body or applicant? | 2019/250, Annex II, field 5; ISO/IEC 17000:2020, 4.3 and 4.5 | yes | yes |
| CQ22 | Which conditions of use and other restrictions are relevant to an object of assessment, from its documents and those of its parts? | 2019/250, Annexes I and II ("conditions of use and other restrictions"); ERA 1209/186, Table 2, (f) | wrong for an object limited to a stage | yes |

## 2. What the legal texts say

| Text | What it says |
|---|---|
| [Implementing Regulation (EU) 2019/250, Annexes I](https://www.legislation.gov.uk/eur/2019/250/annex/I/adopted), [II](https://www.legislation.gov.uk/eur/2019/250/annex/II/adopted) and [III](https://www.legislation.gov.uk/eur/2019/250/annex/III/adopted): the EC declarations | The declarations have no field called "Object of Assessment", but each names its object with a placeholder and the same footnote (2): "[Name/short description of interoperability constituent, unique identification of the interoperability constituent]" (Annex I) or "[Name/short description of the subsystem, unique identification of the subsystem]" (Annexes II and III); "The description of the subsystem shall enable unique identification and allow for traceability". Annex III has its own field, "The changed part of the subsystem:". Each lists the bodies that assessed it ("Notified Body", "Designated Body", "Assessment body [Risk assessment]" in Annexes II and III), the "certificate(s) and or report(s)" it is in accordance with, and "The following conditions of use and other restrictions apply". None has a validity field. |
| [Implementing Regulation (EU) 2019/250, Annex IV](https://www.legislation.gov.uk/eur/2019/250/annex/IV/adopted): EC intermediate statement of verification | Field "Object of Assessment(2):", with the placeholder "[Unique Identification of the subsystem or of the part of the subsystem: identification of whole or of the part of the subsystem, and stages of verification in accordance with point 2.2.3 of Annex IV to Directive (EU) 2016/797]". Footnote (2): "The description of the subsystem or part of the subsystem shall enable unique identification and allow for traceability." The next fields are "Applicant, where applicable also Manufacturer and Manufacturing locations:", "Assessment Requirements:" and "Module(s) applied:". |
| [Implementing Regulation (EU) 2019/250, Annex V](https://www.legislation.gov.uk/eur/2019/250/annex/V/adopted): EC certificate | Field "Object of Assessment(3):", with "[Unique Identification of the Interoperability Constituent or of the Subsystem]". Footnote (3): "The description of the interoperability constituent or the subsystem shall enable unique identification and allow for traceability." |
| [2019/250, Article 2](https://www.legislation.gov.uk/eur/2019/250/article/2) | Defines the declarations and certificates, not "object of assessment". |
| [Directive (EU) 2016/797, Article 2](https://www.legislation.gov.uk/eudr/2016/797/article/2) | (41) conformity assessment: "the process demonstrating whether specified requirements relating to a product, process, service, subsystem, person or body have been fulfilled". Also (5) subsystems, (7) interoperability constituents, (26) type and (42) conformity assessment body. |
| [Directive (EU) 2016/797, Annex IV](https://www.legislation.gov.uk/eudr/2016/797/annex/IV) | 2.2.1: verification may be done for parts of a subsystem, or be limited to some stages. 2.2.3: the stages are (a) overall design, (b) production and (c) final testing. 2.3.2: the notified body takes intermediate statements into account. 2.3.3: for a change, the assessment "shall relate only to the parts of the subsystem that are changed and their interfaces to the unchanged parts". |
| [Directive (EU) 2016/797, Article 15](https://www.legislation.gov.uk/eudr/2016/797/article/15) | (6) "The notified body may issue intermediate statement verifications to cover certain stages of the verification procedure". (7) The notified body may issue certificates of verification "for one or more subsystems or certain parts" of them. |
| [Regulation (EU) No 402/2013, Article 3](https://www.legislation.gov.uk/eur/2013/402/article/3/adopted) | (25) "'system' means any part of the railway system which is subjected to a change", technical, operational or organisational. (12) "'safety assessment report' means the document containing the conclusions of the assessment performed by an assessment body on the system under assessment". |
| [402/2013, Article 6](https://www.legislation.gov.uk/eur/2013/402/article/6) and [Annex III](https://www.legislation.gov.uk/eur/2013/402/annex/III) | The independent assessment by an assessment body, and what its report contains. |
| [Regulation (EU) 2018/545, Article 2](https://www.legislation.gov.uk/eur/2018/545/article/2) | (13) variant and (14) version: options for the configuration of a vehicle type, which a change to a type may concern. |
| [ERA 1209/186, Clarification note on the acceptance by a NoBo of the results of an independent assessment by an AsBo](https://www.era.europa.eu/system/files/2022-10/ERA1209-186%20Clarification%20Note%20on%20the%20acceptance%20by%20a%20NoBo%20of%20the%20results%20of%20an%20independent%20assessment%20carried%20out%20by%20an%20AsBo.pdf), Table 2 | (4) "the scope of the AsBo safety assessment report covers the same object of assessment as the one in the scope of the NoBo assessment". (e) "verify whether the applicant's Declaration covers the same object of assessment as the one in the scope of the NoBo assessment". (f) derive "all conditions and limits of use relevant for the object of assessment". |
| [ERA Technical document, Requirements for NoBos, v2.0](https://www.era.europa.eu/system/files/2022-12/Technical%20Document%20Requirements%20for%20NoBos%20ver%202.0.pdf) | "Each scope of assessment refers to a structural subsystem and all interoperability constituents related to it." Here "scope of assessment" means the competence a body is notified for: a different notion, which the patterns don't model. |

So the legal field holds more than the product or subsystem itself. It is the delimitation of what one assessment examined: the entity, the parts and the stages, uniquely identified, plus for a change the changed parts and their interfaces.

### ISO/IEC 17000:2020, the conformity assessment vocabulary

ISO/IEC 17000:2020 (second edition) names the two halves of the legal field separately. Its object of conformity assessment is the entity. What an attestation covers of it is the scope of attestation. The 2020 edition added the term "object of conformity assessment"; the 2004 edition didn't have it. Definitions quoted from the publisher's preview:

| Clause | Term and definition | In the proposal |
|---|---|---|
| 4.1 | **conformity assessment:** "demonstration that specified requirements (5.1) are fulfilled". Note 4: it "does not include a definition of 'conformity'", nor does it address compliance. | `asmt:Assessment` now follows it. Directive 2016/797, Art. 2(41) lists the kinds of object in its own definition, which `asmt:ConformityAssessment` keeps; ISO moves that list to 4.2. |
| 4.2 | **object of conformity assessment, object:** "entity to which specified requirements (5.1) apply". Example: "Product, process, service, system, installation, project, data, design, material, claim, person, body or organization, or any combination thereof." | Pattern A's role `asmta:AssessedEntity`; pattern B's `asmtb:isAbout` and its inferred `asmtb:AssessedEntity`. The breadth of the example is why neither puts a range on the property: a trackside project, a design or a quality management system can each be the object. |
| 4.3, 4.5 | **first-party** activity: performed by the one "that provides or that is the object"; **third-party:** by one "independent of the provider of the object … and has no user interest in the object". | The applicant's EC declaration is first-party, the notified body's and assessment body's documents third-party (CQ21). |
| 5.1 | **specified requirement:** "need or expectation that is stated". | `asmt:assessmentRequirement`, `vpa:Requirement`. |
| 6.4 | **audit**, Note 2: "Examples of objects for an audit are management systems, processes, products and services." | `asmt:QualityManagementSystem` as an object (modules CD, CH1 and others). |
| 6.6 | **verification:** "confirmation of truthfulness through the provision of objective evidence that specified requirements (5.1) have been fulfilled", applied to claims. | Not the Directive's "EC verification" of a subsystem (Art. 15), which is a whole conformity assessment procedure. The two senses are easy to confuse. |
| 7.3 | **attestation:** "issue of a statement, based on a decision (7.2), that fulfilment of specified requirements (5.1) has been demonstrated". Note 1: the statement is "referred to in this document as a 'statement of conformity'". | Certificates and declarations, each a `vpa:EvidenceDocument`. |
| 7.4 | **scope of attestation:** "range or characteristics of objects of conformity assessment (4.2) covered by attestation (7.3)". | Pattern B's `asmtb:AssessmentScope`, the delimitation: `asmtb:includesPart`, `asmtb:changedPart`, `asmtb:atStage`. Its name follows this term (section 6.1). Pattern A has no place for it. |
| 7.5, 7.6 | **declaration:** "first-party attestation"; **certification:** "third-party attestation … related to an object of conformity assessment". | `era:ECDeclaration`; `era:CertificationLevelDocument`. |
| 8.2, 8.3 | **suspension:** "temporary restriction of the statement of conformity by the body that issued the statement, for all or part of the specified scope of attestation (7.4)"; **withdrawal:** "revocation of the statement of conformity by the body that issued the statement". | ERADIS records suspension and withdrawal on the whole document (`era:state`). A partial suspension needs an addressable part of the scope (CQ13). |

What changes in the proposal:
- **Pattern B is ISO's object plus ISO's scope of attestation, named after the scope.** `asmtb:AssessmentScope` is the delimitation; ISO's object (4.2) is the value of its `asmtb:isAbout`. The legal field's name, which ERADIS and ERA's shapes show users, stays as a `skos:altLabel`. A mapping to ISO goes through `asmtb:isAbout` for 4.2, never `owl:equivalentClass`.
- **Pattern A's role is exactly ISO's 4.2.** That is to its credit, but ISO also needs 7.4 and 8.2, and pattern A has no node for either.
- **An EC declaration documents an assessment too:** the applicant's own decision, a first-party activity (4.3, 7.5). The definition of `asmt:Assessment`, which said "a competent body examines", now follows 4.1. That lets a declaration state what it covers the same way a certificate does, in both patterns (CQ19, CQ21).

## 3. Where the ERA ontology stands

**What exists** (ERA ontology v4.0.2 on PROD, VPA v1.2):
- `era:CertificationLevelDocument`, `era:ECDeclaration` and `era:CABCertificate` are each a `vpa:EvidenceDocument`.
- `era:CABAssessmentCheck` is a `vpa:Compliance`: VPA defines it as the result of checking one requirement. A certificate in ERADIS-KG has one or more of them (281 for 200 certificates sampled), so they are finer than the object of assessment, which the whole document shares.
- Vehicles, vehicle types, series and sets are each a `vpa:Scope`. The three vehicle cases are each a `vpa:Case`.
- `era:InteroperabilityConstituent` is a `vpa:Requirement` and an `eli:LegalResourceSubdivision`. Its scope note, added on 23 October 2026, says it "stands for the definition of the constituent in a TSI (a section, table row or list item of its annex), not for the physical component".
- VPA makes `Case`, `Evidence`, `EvidenceDocument`, `Permission`, `Request`, `Requirement`, `Restriction` and `Scope` pairwise disjoint. `vpa:concerns` goes from a case to a scope, and `vpa:documentScope` from an evidence document to a scope.
- There is no SKOS scheme for the stages of verification.

**What ERADIS-KG records** (UAT, measured 23 December 2026, of 43,645 current certificates):
- **The object of assessment, as text:** in `dct:description` on every certificate. ERA's UAT shape `CertificationLevelDocumentShape` requires exactly one, with the message "Human-readable Object of Assessment of the CLD MUST be present". Examples: "Folding step DO-2010", "6-achsiger Containertragwagen Sggmrs 714 / 715, Umbau der Bremsanlage von GG- auf K-Bremssohlen" (a change), "GyLök CSLK1 ETCS L2".
- **Its identification, as text:** in `saref4inma:hasSerialNumber`, which the ERA ontology doesn't declare, on 3,245 certificates. It holds:
  - serial numbers ("S/N: 065, 066, 067, 068, 069, 070");
  - project or document numbers ("PRJ11100296145-1/V01");
  - drawing numbers;
  - a stretch of line ("Gyoma (excl.) – Békéscsaba (incl.), Hungary, line 120, approx. hm 504+50 – hm 915+50");
  - electrical ratings.

  All of these delimit the object, not the certificate.
- **Elsewhere:** 365 validity statements ("This certificate is valid for the Object of Assessment as mentioned above…"). `dct:subject` gives the kind of subsystem.
- **What CQ11, CQ12, CQ19, CQ21 and CQ22 use** (all 48,117 certificates, current or not, and the 45,259 EC declarations):
  - the issuer, `dct:creator`, an `era:OrganisationRole`: the notified body (`organisation-roles/NOBO`) on every certificate, the manufacturer or applicant on a declaration;
  - the state, `era:state`: 44,108 in force, 1,591 suspended, 1,108 amended, 975 withdrawn, all for a whole document;
  - the document replaced, `dct:replaces`;
  - conditions of use, 48,154 `era:CABRestriction`, under a certificate's `era:CABAssessmentCheck` through `vpa:withRestriction`;
  - a declaration's object, as text in `dct:description`, and its certificates, through `dct:requires` to an `era:CABEvidence` whose `rdfs:member` are certificates (33,579 declarations, 21,460 certificates).
- **Not the object of assessment:** `era:CertificationScope` (24,064). It is the scope of a case for an accreditation, a recognition, an ECM certificate or a safety certificate (`vpa:permissionType`), the other notion of the NoBo technical document.
- **Not recorded:** which entity, which part or which stage the object covers.

**Findings:**

| | Finding | Why it matters |
|---|---|---|
| **MAJOR** | No class for an interoperability constituent as a product. `era:InteroperabilityConstituent` is the TSI's specification of one: its axioms (a requirement, a legal-text subdivision), its scope note, and its use in ERADIS-KG and the UAT shapes (`dct:subject` points at a TSI clause) all agree. | The object of an EC certificate under Annex V is often a constituent product, and nothing can type it. A product typed with the only constituent class becomes a `vpa:Requirement`, so it can't be the material object of a case: HermiT finds the merge inconsistent, with a five-axiom justification (Fig. 1). `common.ttl` proposes `asmt:InteroperabilityConstituentProduct`, disjoint with `vpa:Requirement`, linked to the specification by `asmt:specifiedBy`. |
| MINOR | `era:InteroperabilityConstituent`'s `skos:definition` contradicts its scope note. It quotes Directive Art. 2(7), "any elementary component, group of components, subassembly or complete assembly of equipment…", which is the physical component the scope note excludes. | A reader who follows the definition, as Fig. 1 does, makes the data inconsistent. Say in the definition that it is the TSI's specification, and keep the Directive's text as a source. |
| **MAJOR** | No term for the object of assessment. ERADIS-KG has only text, in two properties. | ERA 1209/186's check, "the same object of assessment", can't be run on the data (CQ2), nor can any of CQ1 and CQ3 to CQ7. |
| MINOR | `era:VehicleType` (and `Vehicle`, `VehicleSeries`, `VehicleSet`) ⊑ `vpa:Scope`. Scope is a role; vehicle type is a rigid kind. | OntoClean forbids a rigid class under an anti-rigid one. Every vehicle type becomes a Scope, even one never in a case (Regio-Y in the tests). It isn't inconsistent and it is relied on, so leave it, but don't extend it to constituents or subsystems. |
| MINOR | No SKOS scheme for the stages of verification (2016/797, Annex IV, 2.2.3). | Needed by CQ4 and CQ6. `common.ttl` proposes one, `stage:VerificationStages`. |
| MINOR | `saref4inma:hasSerialNumber` is used but not declared, and holds more than serial numbers. | Pattern B gives the text a home: the assessment scope's `dct:identifier`. |
| MINOR | VPA types `vpa:documentScope` as a class as well as an object property. ERA has its own unrelated `era:documentScope`, a telematics property ranging over SKOS concepts. | Punning between a class and an object property is legal in OWL 2 DL, but it looks like a slip in VPA. The two IRIs share a label, so they are easy to confuse. |
| MINOR | Telematics properties use `xsd:duration`, which is outside the OWL 2 datatype map. | HermiT can reason over the merge, but explaining an inconsistency fails on the whole ontology. The test script explains on a module. |
| MINOR | The merge of ERA and VPA has 3,753 OWL 2 DL profile violations, 3,696 of them undeclared annotation properties. | Outside this work. Each pattern is checked for DL on its own. |
| MINOR | 3,015 certificates that ERADIS-KG marks as replaced (`dct:isReplacedBy`) are still in force (`era:state`), against 261 amended, 880 suspended and 319 withdrawn. | CQ12 trusts the state. Either both documents are meant to be valid, or the state of the replaced one was not updated; the data can't tell which. Ask ERA. |
| MINOR | `era:CertificationScope` and `era:CertificationCase` are used in ERADIS-KG (24,064 each) but not declared in the ERA ontology v4.0.2. | They type the cases a body is accredited, recognised or certified in. A reader looking for the object of assessment may take them for it; a definition would say they are not. |

![Today: a constituent as the material object of a case is inconsistent](figures/current-clash.svg)

*Figure 1. The current model, with the pantograph typed by ERA's only constituent class, as its definition invites and its scope note forbids. VPA's range axiom makes the pantograph a `vpa:Scope`; ERA's subclass axiom makes it a `vpa:Requirement`; VPA makes the two disjoint.*

## 4. Terms both patterns use (`patterns/common.ttl`)

- `asmt:Assessment` ⊑ `prov:Activity`, defined after ISO/IEC 17000:2020, 4.1. It covers the bodies' third-party assessments and the applicant's first-party decision behind an EC declaration. It has two sub-classes:
  - `asmt:ConformityAssessment`, defined by Directive Art. 2(41);
  - `asmt:SafetyAssessment`, as in 402/2013.
- `asmt:documentsAssessment` links a document (certificate, statement, report or EC declaration) to the assessment whose result it records. It is not `prov:wasGeneratedBy`, which ERADIS-KG already uses for the submission activity.
- `asmt:appliedModule` and `asmt:assessmentRequirement` hold the template's "Module(s) applied" and "Assessment Requirements".
- `asmt:reliesOn` links a document to one whose results it takes into account: an intermediate statement, an assessment body's report, or the certificates a declaration is "in accordance with".
- The things assessed:
  - `asmt:InteroperabilityConstituentProduct`, with `asmt:specifiedBy` linking it to the TSI's `era:InteroperabilityConstituent`;
  - `asmt:Subsystem`, with `asmt:subsystemKind` from ERA's `concepts/subsystems/Subsystems`;
  - `asmt:QualityManagementSystem`;
  - `asmt:partOf`, transitive.
- The stages: `stage:design` (a), `stage:production` (b) and `stage:final-testing` (c).

The namespaces are under `http://data.europa.eu/dy6/`, the non-regulated extension space, until ERA decides where the terms belong.

No file uses `owl:imports`. Each file declares every external class and property it reuses (from the ERA ontology, VPA, PROV-O, SKOS and DCTERMS), the way the ERA ontology reuses VPA. The tests merge the external ontologies when they reason.

## 5. Pattern A: the object of assessment as a role

An assessment names the entity it examines (`asmta:hasObjectOfAssessment`) and the stage it covers (`asmta:atStage`). Anything examined by an assessment is inferred to be an `asmta:AssessedEntity`, a defined class that is never asserted. A property chain gives the object a document covers.

```turtle
asmta:AssessedEntity owl:equivalentClass
    [ owl:onProperty asmta:isObjectOfAssessmentIn ; owl:someValuesFrom asmt:Assessment ] .
asmta:coversObject owl:propertyChainAxiom ( asmt:documentsAssessment asmta:hasObjectOfAssessment ) .

ex:i1 asmt:documentsAssessment ex:as-i1 .
ex:as-i1 asmta:hasObjectOfAssessment ex:ccs-line-a-protection ; asmta:atStage stage:design .
# inferred: ex:ccs-line-a-protection a asmta:AssessedEntity . ex:i1 asmta:coversObject ex:ccs-line-a-protection .
```

![Pattern A](figures/pattern-a.svg)

*Figure 2. Pattern A. R1, I1 and I2 meet at the same entity; only the stages on their assessments tell them apart.*

**Pros:**
- Small: five terms, and no new individuals. The assessed entity is linked directly, so an ERATV vehicle type or a product with an IRI can be used as it is.
- Faithful to OntoClean: the role is inferred, never asserted, and stops when no assessment examines the entity (CQ3).
- No clash with VPA: the property has no range and isn't under `vpa:concerns`, so even a product typed `era:InteroperabilityConstituent`, against its scope note, stays consistent.
- Its role is exactly ISO/IEC 17000:2020's object of conformity assessment (4.2), word for word.

**Cons:**
- What the law calls the object of assessment isn't a thing here. Its parts sit on the entity and its stages on the assessment, so "the same object" is not a join.
  - The query that compares entities gives I2 and I3 as covering the same object as R1. Both are wrong: they cover other stages of the same part.
  - The right query compares entities and stages both ways: four nested negations. The SHACL shape grows from 4 lines to 15, with four `UNION` branches, each repeating the join.
- There is nowhere to put the "unique identification" the templates require, nor ERADIS's description and identification texts, except on the document.
- A part can only be assessed once it exists as an entity linked by `asmt:partOf`, and ERADIS has none.
- A change is ambiguous (CQ7): the vehicle type and the changed brake unit are both objects, and nothing says which one changed. Nor can it tell the type's first certificate from the change's (CQ16): both cover the type.
- What is true of one stage leaks into the others, because the stages share one entity:
  - CQ18, the general rule of 2.3.2, misses I2;
  - CQ22 gives the design of part 1 the production batch condition of I2.
- ISO needs more than its 4.2. Pattern A has no node for the scope of attestation (7.4), so it can't state a suspension of part of it (8.2, CQ13), nor carry an identification (CQ8).
- It can't reach VPA's `vpa:Scope` or `vpa:documentScope` without making every assessed entity a Scope: the OntoClean problem, and the clash of Fig. 1 for constituents.

## 6. Pattern B: the object of assessment as an entity, the assessment scope

Each "Object of Assessment" field becomes one `asmtb:AssessmentScope`, a `vpa:Scope`. It says:
- which entity it is about (`asmtb:isAbout`);
- which parts it is limited to (`asmtb:includesPart`, and `asmtb:changedPart` for a change);
- which stages it covers (`asmtb:atStage`; none means all);
- which larger scope it is part of (`asmtb:partOfScope`, transitive).

An assessment has exactly one scope (`asmtb:assesses`, functional). A document's scope (`asmtb:assessmentScope`) is inferred through a property chain, or asserted when a document records no assessment. It is a sub-property of `vpa:documentScope`, so VPA's own queries find it. The entity's role comes back as an inferred class, `asmtb:AssessedEntity`, and the reasoner classifies scopes limited to stages or to parts (`asmtb:StageLimitedScope`, `asmtb:PartLimitedScope`).

```turtle
asmtb:AssessmentScope rdfs:subClassOf vpa:Scope .
asmtb:assessmentScope rdfs:subPropertyOf vpa:documentScope ;
    owl:propertyChainAxiom ( asmt:documentsAssessment asmtb:assesses ) .

ex:scope-protection-design a asmtb:AssessmentScope ;
    asmtb:isAbout ex:ccs-line-a ; asmtb:includesPart ex:ccs-line-a-protection ;
    asmtb:atStage stage:design ; asmtb:partOfScope ex:scope-protection ;
    dct:description "Line A trackside CCS subsystem, part 1: train protection; stage (a) overall design" .
ex:as-i1 asmtb:assesses ex:scope-protection-design .
ex:r1 asmtb:assessmentScope ex:scope-protection-design .   # the assessment body's report, stated directly
# inferred: ex:i1 asmtb:assessmentScope ex:scope-protection-design ; vpa:documentScope ex:scope-protection-design .

ex:scope-c4 a asmtb:AssessmentScope ; asmtb:isAbout ex:vt-regio-x ; asmtb:changedPart ex:bcu-2 ;
    dct:description "Regio-X: replacement of brake control unit BCU-1 by BCU-2, and its interfaces" .
```

![Pattern B](figures/pattern-b.svg)

*Figure 3. Pattern B on the same documents. R1 and I1 share one assessment scope; I2 has its own; both are part of the final certificate's.*

**Pros:**
- **It is what the templates describe:** one field, one uniquely identified scope that can be traced. ERADIS's description and identification texts move onto it unchanged.
- **Connected to VPA:** it is a `vpa:Scope`, reached through `vpa:documentScope`, without touching ERA's existing axioms.
- **Simple checks:** "the same object of assessment" is one join (CQ2), and the ERA 1209/186 shape is 4 lines.
- **Explicit parts, stages and changes:** the reasoner classifies them (CQ6), and a change says which part changed (CQ7).
- **The tree of statements:** the intermediate statements under a certificate follow from the transitive `partOfScope` (CQ5), with no property path.
- **The role is kept:** `asmtb:AssessedEntity` gives the same answer as pattern A's role (CQ3).
- **Matches ISO/IEC 17000:2020:** `isAbout` is the object of conformity assessment (4.2), the parts, stages and change are the scope of attestation (7.4). A partial suspension (8.2) has a sub-scope to point at (CQ13), once there is a term for it.
- **Over time and across documents:** a renewal shares the scope's IRI (CQ11), and an EC declaration states the same scope as its certificate (CQ19). Conditions of use stay with the stage they belong to (CQ22).
- **A precise subject for a verifiable credential:** a credential on I1 is about the design of part 1, not the whole subsystem (section 6.2).
- **Migration is mechanical:** for the fields ERADIS-KG has, see section 9.

**Cons:**
- **More data:** one scope per document, 43,645 of them, plus an assessment node if ERA wants one. The example needs 46 triples where pattern A needs 15.
- **A name close to others:** "assessment scope" is near the scope a body is notified, accredited or recognised for, which the NoBo technical document also calls a scope and ERADIS-KG types `era:CertificationScope`. The scope note says it is not that one (section 6.1).
- **Shared IRIs:** CQ2 works only if the notified body's statement and the assessment body's report point to the same scope IRI. Someone has to mint it once, the applicant or ERADIS, and the others must reuse it. That is a change to the ERADIS process, not only to the data.
- **Silent merges:** OWL has no unique name assumption. If one assessment names two scope IRIs, the functional property makes them `owl:sameAs` instead of raising an error, so a SHACL `sh:maxCount 1` is needed.
- **No functional `assessmentScope`:** OWL 2 DL allows a functional property only if it is simple, and a property with a chain axiom is not. One scope per document is likewise a SHACL rule.
- **Text still to read:** `isAbout`, `includesPart` and `atStage` need the entity's IRI and the stage. ERADIS has only text, so those links come from reading it, by hand or with tools.

### 6.1 Why "assessment scope", not "object"

The class is what one assessment covers: an entity, delimited by parts, stages and a change. The legal field calls it the "object of assessment", but ISO/IEC 17000:2020 gives "object" to the entity alone (4.2), which is the value of `asmtb:isAbout`. So the class is named after what it is, and the legal name is an alternative label, the one users search for.

| Candidate | From | Verdict |
|---|---|---|
| **Assessment scope** | `vpa:Scope`, which the class specialises; the "scope" of ISO 7.4 | **Chosen.** Generic: an assessment body's report, an intermediate statement, a certificate and a declaration each have one. It names the delimitation, not the entity. |
| Object of assessment | 2019/250, Annexes IV and V | ISO's object is the entity. Kept as `skos:altLabel`. |
| Scope of attestation | ISO/IEC 17000:2020, 7.4 | Belongs to attestations. The class belongs to every assessment, whether or not its document is an attestation in ISO's sense. Cited in the scope note. |
| Credential subject | W3C VC Data Model 2.0 | A role in a credential, not a class: the vocabulary has no such class, and `cred:credentialSubject` has the domain `cred:VerifiableCredential` (section 6.2). |
| Subject | VC 2.0: "A thing about which claims are made" | Too broad, and ERADIS-KG already uses `dct:subject` for the kind of subsystem. |
| Target of evaluation | ISO/IEC 15408 (Common Criteria) | Specific to IT security evaluation. |
| System under assessment | Regulation (EU) No 402/2013 | Specific to the CSM on risk assessment. Kept as `skos:altLabel`. |

The name's risk is the scope a body is notified, accredited or recognised for, which ERADIS-KG types `era:CertificationScope`. The class's scope note says it is not that scope.

Pattern A's class is now `asmta:AssessedEntity`, with "object of assessment" and "object of conformity assessment" as alternative labels. Its properties (`hasObjectOfAssessment`, `isObjectOfAssessmentIn`, `coversObject`) keep "object": they point at the entity, ISO's object in the sense of 4.2.

Both pattern files are now version 0.2. The names changed and the axioms didn't:

| Version 0.1 | Version 0.2 |
|---|---|
| `asmtb:ObjectOfAssessment` | `asmtb:AssessmentScope` |
| `asmtb:objectOfAssessment` | `asmtb:assessmentScope` |
| `asmtb:partOfObject` | `asmtb:partOfScope` |
| `asmtb:StagedObjectOfAssessment` | `asmtb:StageLimitedScope` |
| `asmtb:PartialObjectOfAssessment` | `asmtb:PartLimitedScope` |
| `asmta:ObjectOfAssessment` | `asmta:AssessedEntity` |

### 6.2 Reusing the W3C Verifiable Credentials vocabulary

The Verifiable Credentials Data Model 2.0 (W3C Recommendation, 15 May 2025) defines these terms:
- **claim:** "An assertion made about a subject".
- **subject:** "A thing about which claims are made".
- **credential:** "A set of one or more claims made by an issuer".
- **verifiable credential:** a credential whose authorship can be cryptographically verified.

A certificate or a declaration is such a set of claims: a body states that what it assessed fulfils requirements. The question is what the claims are about.

**The subject is the assessment scope.** Suppose the subject were the entity, as pattern A would have it. Then a credential on I1 would make claims about the whole line A subsystem, though I1 only covers the design of its part 1. With pattern B, the subject is the assessment scope. The claims about it are pattern B's own triples:
- what it is about, its parts and stages;
- its description and identifier;
- the assessment that has it as scope, with the module and requirements.

No new term is needed.

The vocabulary, term by term (`https://www.w3.org/2018/credentials#`, read on 23 December 2026):

| Term | Declared as | Use with pattern B |
|---|---|---|
| `cred:credentialSubject` | object property, domain `cred:VerifiableCredential`, no range | The credential's link to the assessment scope. Not a super-property of `asmtb:assessmentScope`: see below. |
| `cred:issuer` | object property, domain `cred:VerifiableCredential` | The body (`era:Body`) that signs: the applicant for a declaration (first party), the notified body for a certificate (third party). Its role stays the document's `dct:creator`. |
| `cred:evidence` | object property, domain `cred:VerifiableCredential`, range `cred:CredentialEvidence` | The documents relied on (`asmt:reliesOn`). They are inferred to be `cred:CredentialEvidence`, which nothing contradicts. |
| `cred:credentialStatus` | object property, domain `cred:VerifiableCredential`, range `cred:CredentialStatus` | A Bitstring Status List entry, for suspension and revocation (see below). |
| `cred:validFrom`, `cred:validUntil` | datatype properties, range `xsd:dateTime`, no domain | The credential's validity. ERADIS's `dct:valid` stays on the document. |
| `cred:termsOfUse` | object property, domain credential or presentation | Not used. Its values are "terms of use policies" for the credential, such as a trust framework policy. The conditions of use of what was assessed are claims (`vpa:withRestriction`). |
| a claim or credential class | none | Nothing to reuse. In RDF, a claim is a triple in the credential's graph, so there is nothing to reify. |

**Not as ontology axioms.** Every property that ties a credential to its content has the domain `cred:VerifiableCredential`. Suppose `asmtb:assessmentScope` were a sub-property of `cred:credentialSubject`. Every ERADIS document would become a verifiable credential, a claim of cryptographic verifiability that a register entry doesn't meet. The tests add that axiom: HermiT finds the merge consistent and infers all 11 documents of the scenario to be verifiable credentials. It is an overcommitment, not an inconsistency, so only a test like this shows it. The credential is therefore a resource of its own, a format of the ERADIS document (`dct:isFormatOf`).

**A status is the whole credential's.** Bitstring Status List v1.0 (W3C Recommendation, 15 May 2025) defines two status purposes that matter here:
- **revocation:** "Used to cancel the validity of a verifiable credential. This status is not reversible."
- **suspension:** "Used to temporarily prevent the acceptance of a verifiable credential. This status is reversible."

Both apply to the whole credential. ISO's suspension can be "for all or part of the specified scope of attestation" (8.2). With credentials, a partial suspension takes two steps:
1. issue a new credential whose subject is the part kept, a scope `partOfScope` the old one;
2. suspend the old credential.

That is CQ13 again, from the exchange side, and it needs pattern B's sub-scopes.

**Tested** with `examples/pattern-b-vc.ttl`, which issues two documents of the scenario as credentials:
- the statement I1: third party, the notified body; evidence R1; a suspension status entry;
- the declaration D1: first party, the applicant; evidence C2.

With ERA, VPA and pattern B:
- the merge is consistent and in OWL 2 DL;
- each credential's subject is the assessment scope of its document;
- I1's credential delimits the design of part 1;
- no document is inferred to be a credential.

Not tested: JSON-LD with the VC 2.0 context, a proof, a verifier, and a credential type for each kind of document, which ERA would define.

**UN/CEFACT's UNTP Digital Conformity Credential** (vocabulary v0.6.1) has conformity attestations and assessments. Its `assessedProduct` is "The list of products that are the object of this conformity assessment": pattern A's view, with the entity as the object. Its `scope` is "The scheme(s) under which this conformity assessment is issued", not a delimitation. Its vocabulary pages give no domains or ranges, its specification page answered 404, and it is published under `test.uncefact.org`. So it is not reused here.

## 7. Comparison and test results

| | Pattern A: role | Pattern B: entity |
|---|---|---|
| Matches the legal notion | the entity, not its delimitation | the delimitation: entity, parts, stages, change |
| ISO/IEC 17000:2020 | the object of conformity assessment (4.2) | the object (4.2, `isAbout`) and the scope of attestation (7.4, the class) |
| Class name | `asmta:AssessedEntity` | `asmtb:AssessmentScope`; the legal name as an alternative label |
| Competency questions answered (of 22) | 12, and 2 in part | 20; CQ13 and CQ17 need one term each |
| New terms | 5 | 13 |
| Triples for the example | 15 | 46 |
| Place for ERADIS's description and identification | none | `dct:description`, `dct:identifier` |
| VPA | not connected (and can't be, safely) | `vpa:Scope`, `vpa:documentScope` |
| CQ2, the same object (ERA 1209/186) | four nested negations; the simple query is wrong | one join |
| SHACL shape for CQ2 | 15 lines, 4 `UNION` branches | 4 lines |
| CQ5, parts of a certificate's object | through `asmt:partOf` between entities | through transitive `partOfScope`, inferred |
| CQ7, the changed part | ambiguous | `changedPart` |
| CQ16, whole type or change | can't tell | whole, part or change, from the scope |
| CQ18, the general "same or part" rule | misses I2 | flags I2 |
| CQ22, conditions of use for a stage | the other stages' too | that stage's only |
| Subject of a W3C verifiable credential | the whole entity: claims beyond what was assessed | the assessment scope: what was assessed (tested) |
| Consistency with ERA v4.0.2 and VPA (HermiT) | yes, 4.9 s | yes, 5.1 s |
| OWL 2 DL | yes | yes |

Results of `python3 tests/run_reasoning.py`, 23 December 2026: 67 of 67 checks pass (full list in [tests/results.md](tests/results.md)). In short:
- The current model is inconsistent once a constituent is the material object of a case. HermiT's justification is five axioms (Fig. 1).
- Both patterns are consistent with ERA v4.0.2 and VPA v1.2, and are in OWL 2 DL.
- Pattern A answers CQ2 right only with the stage-aware query (I1). The simple query gives I1, I2 and I3.
- Pattern B answers CQ2 with I1, through one join.
- Both shapes flag C2 (the whole subsystem relying on a report on one part at one stage) and I2 (production relying on a design report), in pySHACL and again in Jena. Pattern A's shape that compares entities only misses I2.
- Of CQ8 to CQ22, both patterns answer CQ9 to CQ12, CQ14, CQ15, CQ19 and CQ21 alike.
- Where they differ, pattern A:
  - has nothing to identify (CQ8);
  - can't tell a whole type from a change (CQ16);
  - misses I2 under the general rule (CQ18);
  - names the entities assessed against a TSI, but not which stages (CQ20);
  - lets I2's production condition reach the design of part 1 (CQ22).
- CQ13 (partial suspension) and CQ17 (interfaces of a change) have no test: neither pattern has the term.
- Two documents issued as W3C verifiable credentials on pattern B: consistent, in OWL 2 DL, each credential's subject its document's assessment scope. With `asmtb:assessmentScope` under `cred:credentialSubject`, all 11 documents are inferred to be credentials (section 6.2).

### 7.1 Scores

Each criterion is scored 0 to 5 and weighted; the weights add up to 100. The weights are a judgement of what matters to ERA. The scores rest on the tests and the competency questions above.

| Criterion | Weight | A | B | Evidence |
|---|---|---|---|---|
| Matches the legal notion (2019/250 field and footnotes) | 15 | 2 | 5 | A models the entity only. B models what the field delimits: the entity, its parts, its stages and a change, uniquely identified. |
| Competency questions answered (of 22) | 20 | 3 | 4.5 | A answers 12 fully and 2 in part; B answers 20. The score is 5 × the share answered. |
| No silent wrong answers | 15 | 2 | 4 | A gives plausible wrong answers on CQ2 (the simple query), CQ18 and CQ22. B's risk: two scope IRIs on one assessment merge as `owl:sameAs` without an error, so it needs a SHACL `sh:maxCount`. |
| Simple queries and shapes | 10 | 2 | 5 | "Same object" (CQ2) is one join in B and four nested negations in A. The ERA 1209/186 shape is 4 lines in B and 15 in A. |
| Fits VPA and the ERA ontology | 10 | 1 | 5 | B is a `vpa:Scope`, reached through `vpa:documentScope`. A can't connect to VPA without making every assessed entity a Scope. |
| Matches ISO/IEC 17000:2020 | 5 | 3 | 4 | A matches 4.2 exactly but has no place for 7.4 or 8.2. B covers 4.2 through `isAbout` and 7.4 with its class, named after it. A partial suspension (8.2) still needs a term (CQ13). |
| Conceptually sound (OntoClean) | 5 | 5 | 4 | A's role is inferred and never asserted. B keeps that role as an inferred class (`asmtb:AssessedEntity`), and the scope itself is a descriptive entity. |
| Small | 5 | 5 | 3 | A has 5 terms and needs 15 triples for the example. B has 13 terms and needs 46, plus one scope for each of ERADIS's 43,645 certificates. |
| Migration from ERADIS-KG | 5 | 2 | 3 | B moves ERADIS's description and identification texts onto the scope unchanged. In both patterns, links to entities, parts and stages still have to be read from text. |
| Operations and governance | 5 | 4 | 2 | B needs shared scope IRIs: someone must mint each one, and later documents must reuse it. That is a change to the ERADIS process. |
| Room to grow (CQ13, CQ17) | 5 | 1 | 4 | B can add each missing question with one term that points at a sub-scope. A has no node to attach either to. |
| **Total** | **100** | **50** | **85** | |

With no weights at all, B still averages 3.95 out of 5 and A 2.7.

Not scored: the W3C verifiable credentials check (section 6.2). There, B gives a credential a subject that matches what was assessed, and A doesn't.

**What would change the result:** A wins on three criteria: small size, governance and OntoClean. It comes out ahead only if those three carry more than about 60% of the weight together. That would fit a lightweight index of which entities were assessed, and nothing more. It doesn't fit:
- the check of ERA 1209/186 that two documents cover "the same object of assessment" (CQ2, CQ18);
- the "unique identification" that 2019/250 requires (CQ8);
- a partial suspension of a scope, under ISO/IEC 17000 (CQ13).

**Caveats:**
- **The questions may favour B.** They come from the legal texts, but the author chose them, and several were picked because they separate parts and stages. On 8 of the 15 questions added last (CQ8 to CQ22), the two patterns tie.
- **The scenario is small and invented:** 11 documents. B's costs, data volume and minting shared IRIs, show at ERADIS scale, not in the tests. The weights on size and governance may understate them.
- **Room to grow is untested:** CQ13 and CQ17 have no test, so B's score there is an expectation, not a result.

## 8. Recommendation

1. **Adopt pattern B.** The minimum is `asmtb:AssessmentScope`, `asmtb:assessmentScope`, `isAbout`, `includesPart`, `changedPart`, `atStage` and `partOfScope`. The assessment node is optional: the report R1 in the example links to its scope directly. Keep the node if ERA wants a PROV activity to carry the module and requirements per assessment.
2. **Keep `dct:description` on the certificate,** because ERA's shape requires it. Copy it to the scope rather than move it, until the shapes follow.
3. **Add a class for an interoperability constituent as a product,** and align the `skos:definition` of `era:InteroperabilityConstituent` with its scope note.
4. **Publish a SKOS scheme for the stages of verification,** under ERA's `concepts/`.
5. **Write the closed-world rules as SHACL, not OWL:** one scope per document, one per assessment, and the same scope on both sides of `asmt:reliesOn` when one side is an assessment body's report. The third is in `tests/shapes.ttl`. The first two, each a `sh:maxCount 1`, are not written yet.
6. **Decide who mints an assessment scope's IRI in ERADIS,** and how a later statement or report refers to it. A renewal and a declaration reuse it (CQ11, CQ19).
7. **Align with ISO/IEC 17000:2020 term by term, not as a whole.** Name the class after what it is, the assessment scope, and keep the legal name as its alternative label. Its `isAbout` values are ISO's objects of conformity assessment (4.2), its parts, stages and change ISO's scope of attestation (7.4). Don't declare the class equivalent to either: 7.4 belongs to attestations only.
8. **Design the two terms CQ13 and CQ17 need before adopting the pattern.** Neither is designed or tested here.
   - **CQ13:** a suspension or withdrawal of part of a document's scope (ISO 8.2). It would point at a sub-scope (`partOfScope` the document's). `era:state` can't carry it: its domain is a certificate, certification-level document, declaration or `prov:Activity`, so the scope would be inferred to be one of those.
   - **CQ17:** the interfaces to the unchanged parts that a change covers (2016/797, Annex IV, 2.3.3). This could be a sub-property of `asmtb:covers`, next to `changedPart`.
9. **If ERA issues certificates or declarations as W3C verifiable credentials, follow section 6.2:**
   - the assessment scope is the credential subject;
   - the body is the issuer;
   - the documents relied on are the evidence;
   - Bitstring Status List entries carry suspension and revocation, of whole credentials.

   Keep the `cred:` terms out of the ontology's axioms: no sub-property or equivalence with pattern B. Define a credential type for each kind of document.

## 9. Migrating ERADIS-KG

[migration/eradis-to-pattern-b.rq](migration/eradis-to-pattern-b.rq) is a CONSTRUCT, so it writes nothing. For each current certificate it creates an assessment and an assessment scope. The scope takes the certificate's `dct:description`, its ERADIS identification (`saref4inma:hasSerialNumber`) as `dct:identifier`, and its kind of subsystem (`dct:subject` under `concepts/subsystems/`). The assessment takes the modules (`dct:conformsTo`) and the requirements checked (`vpa:checkedCompliance/vpa:checkedRequirement`).

It was run on 5 UAT certificates on 23 December 2026: 54 triples, 5 assessment scopes. HermiT finds the result consistent with ERA, VPA and pattern B, and infers each scope to be a `vpa:Scope` and each certificate's `vpa:documentScope`.

Five of the triples declare the object properties the output uses. Without them, ROBOT reads `asmtb:assessmentScope` in the output file as an annotation, and HermiT infers no `vpa:documentScope`; an earlier version of the query had that gap. The minted IRIs (`…/evidence/cld/N/assessment-scope`) are only an example.

What it can't do: link the scope to the entity it is about, its parts or its stages. ERADIS-KG has these only as text.

## 10. Open issues and what was not checked

- **Legal texts:** the quotes from 2019/250 and 402/2013 were checked against legislation.gov.uk's "as adopted by the EU" pages. The current pages there carry UK amendments, which don't change these passages. EUR-Lex refused automated access, so the texts weren't checked there. For 2019/250, Annexes I to III, legislation.gov.uk also has a version revised on 16 June 2020, which was not read.
- **ISO/IEC 17000:2020:** the definitions are quoted from the publisher's preview on iTeh Standards, which has clauses 1 to 8.3. The NIST OSAC lexicon reproduces 4.2 with ISO's permission, and agrees. Not read: 8.4 (expiry), 8.5 (restoration), clause 9 and Annex A (the functional approach).
- **CQ13 and CQ17:** not tested. Neither pattern has the term they need (section 8).
- **ERA 1209/186 and the NoBo technical document:** read from ERA's PDFs.
- **ERADIS-KG figures:** come from UAT. Production ERADIS-KG answers 401.
- **Migration:** tested on 5 certificates, not the 43,645.
- **ERA's shapes:** the patterns were not run against ERA's full UAT shape set. The certificate shapes are not `sh:closed`, so new properties don't break them.
- **W3C Verifiable Credentials:**
  - The credentials vocabulary's Turtle (`https://www.w3.org/2018/credentials/`) doesn't parse in rdflib: line 316 has `jwt:...`, which is not a valid local name. It was read with that line removed.
  - The status list vocabulary's Turtle answered 404, so its terms are typed as the VC 2.0 JSON-LD context types them.
  - The example is Turtle only: no JSON-LD, proof or verifier was tried.
- **UNTP Digital Conformity Credential:** its specification page answered 404, so which class its credential subject is remains unconfirmed.
- **Reuse alternatives not tested:** `dpv` or `odrl` for the role, and ELI for linking the requirements.
- **Example data:** the names, products and lines in `examples/` are invented.

## Running the tests

Needs Python 3 with rdflib and pyshacl, Java 17 or later, and ROBOT (`ROBOT_JAR`, default `~/robot/robot.jar`).

```sh
python3 tests/run_reasoning.py      # about a minute; writes tests/results.md
```

Where the ontologies come from:
- **ERA ontology:** read from `ERA_ONTOLOGY`, else `.cache/era-ontology.ttl`, else fetched from production (ERA-Onto, `graph/ontology`).
- **VPA:** read from `VPA_ONTOLOGY`, else `.cache/vpa.ttl`, else fetched from linkedvocabs.org.
- `.cache/` is not committed.

## Sources

- Commission Implementing Regulation (EU) 2019/250, [Annex I](https://www.legislation.gov.uk/eur/2019/250/annex/I/adopted), [Annex II](https://www.legislation.gov.uk/eur/2019/250/annex/II/adopted), [Annex III](https://www.legislation.gov.uk/eur/2019/250/annex/III/adopted), [Annex IV](https://www.legislation.gov.uk/eur/2019/250/annex/IV/adopted), [Annex V](https://www.legislation.gov.uk/eur/2019/250/annex/V/adopted), [Article 2](https://www.legislation.gov.uk/eur/2019/250/article/2); ELI <http://data.europa.eu/eli/reg_impl/2019/250/oj>
- ISO/IEC 17000:2020, Conformity assessment — Vocabulary and general principles: [ISO catalogue](https://www.iso.org/standard/73029.html); [preview on iTeh Standards](https://cdn.standards.iteh.ai/samples/73029/556cac53548d4c9581fb39d11bddbe3d/ISO-IEC-17000-2020.pdf); 4.2 in the [NIST OSAC lexicon](https://www.nist.gov/glossary-term/47941)
- Directive (EU) 2016/797, [Article 2](https://www.legislation.gov.uk/eudr/2016/797/article/2), [Article 15](https://www.legislation.gov.uk/eudr/2016/797/article/15), [Annex IV](https://www.legislation.gov.uk/eudr/2016/797/annex/IV)
- Commission Implementing Regulation (EU) No 402/2013, [Article 3](https://www.legislation.gov.uk/eur/2013/402/article/3/adopted), [Article 6](https://www.legislation.gov.uk/eur/2013/402/article/6), [Annex III](https://www.legislation.gov.uk/eur/2013/402/annex/III)
- Commission Implementing Regulation (EU) 2018/545, [Article 2](https://www.legislation.gov.uk/eur/2018/545/article/2)
- ERA, [Clarification note ERA 1209/186 on the acceptance by a NoBo of the results of an independent assessment carried out by an AsBo](https://www.era.europa.eu/system/files/2022-10/ERA1209-186%20Clarification%20Note%20on%20the%20acceptance%20by%20a%20NoBo%20of%20the%20results%20of%20an%20independent%20assessment%20carried%20out%20by%20an%20AsBo.pdf)
- ERA, [Technical document: Requirements for NoBos, v2.0](https://www.era.europa.eu/system/files/2022-12/Technical%20Document%20Requirements%20for%20NoBos%20ver%202.0.pdf)
- [VPA ontology v1.2](https://linkedvocabs.org/onto/vpa/ontology.ttl)
- ERA ontology v4.0.2: `graph/ontology` in `https://graph.data.era.europa.eu/repositories/ERA-Onto`; UAT shapes in `graph/shacl` of `https://graph.uat.data.test-era.europa.eu/repositories/ERA-Onto`
- ERADIS-KG (UAT): `https://graph.uat.data.test-era.europa.eu/repositories/ERADIS-KG`
- W3C, [Verifiable Credentials Data Model v2.0](https://www.w3.org/TR/vc-data-model-2.0/), Recommendation, 15 May 2025; the [credentials vocabulary](https://www.w3.org/2018/credentials/) and the [JSON-LD context v2](https://www.w3.org/ns/credentials/v2)
- W3C, [Bitstring Status List v1.0](https://www.w3.org/TR/vc-bitstring-status-list/), Recommendation, 15 May 2025
- UN/CEFACT, [UNTP Digital Conformity Credential vocabulary](https://test.uncefact.org/vocabulary/untp/dcc), v0.6.1
- Content ontology design patterns Participation, ObjectRole, Description and Situation, and Part-of, in the [ODP portal](http://ontologydesignpatterns.org); W3C, [Defining N-ary Relations on the Semantic Web](https://www.w3.org/TR/swbp-n-aryRelations/)
