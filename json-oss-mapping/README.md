# OSS vehicle authorisation applications in ERA ontology v4.0.2

An RML mapping of the One-Stop Shop (OSS) exports of vehicle authorisation applications to RDF. It uses ERA ontology
v4.0.2, VPA, and the IRIs ERA's own knowledge graphs already use. The output is Turtle. The output of the real OSS
exports is not published; [examples/fictional/oss-va.ttl](examples/fictional/oss-va.ttl) is the mapping's output for a
fictional application (section 1.1), and every example below comes from it. This README explains each property choice
(section 4), and the mapping file follows the same order.

| | |
|---|---|
| Input | two OSS exports: the application list (`VAApplicationsList`) and one application's details (`VAApplicationDetails`). The samples hold personal data and stay out of git (`jsonsampleformapping/` is ignored). |
| Mapping | [mapping/oss-va.rml.ttl](mapping/oss-va.rml.ttl): legacy RML with FnO functions, run by RMLMapper 8.1 |
| Extension | [vocabulary/oss.ttl](vocabulary/oss.ttl): one property and two concept schemes that v4.0.2 lacks, plus declarations of the DCTERMS and SKOS terms v4.0.2 uses without declaring them. A proposal, not published by ERA. |
| Fictional example | [examples/fictional/](examples/fictional/): an invented application in the exports' structure ([input](examples/fictional/input/)), its output (190 triples about 42 resources) and its validation |
| Output | real exports: `output/` (198 triples about 42 resources for the sample's one application), ignored by git and not published |
| Validation | both runs: no check fails, and 5 known defects on ERA's side are reported as KNOWN ([examples/fictional/results.md](examples/fictional/results.md)) |

Prefixes used below:

| Prefix | Namespace |
|---|---|
| `era:` | `http://data.europa.eu/949/` |
| `vpa:` | `https://w3id.org/vpa#` |
| `dct:` | `http://purl.org/dc/terms/` |
| `oss:` | `http://data.europa.eu/dy6/def/oss/` (the extension) |
| `oss-data:` | `http://data.europa.eu/949/oss/` (the IRIs this mapping mints) |

## 1. How to run

Requirements:
- Python 3 with rdflib and pyshacl;
- Java 21 (RMLMapper 8.1 needs class version 65);
- the RMLMapper 8.1 jar;
- for the OWL checks only, ROBOT.

```sh
cd json-oss-mapping
python3 -I scripts/refresh_lookups.py            # lookups from OCR-KG and ERA's SKOS (--offline: tables only)
export RMLMAPPER_JAR=/path/to/rmlmapper-8.1.0-r*-all.jar JAVA=/path/to/java21
sh scripts/run.sh                                # the real exports in jsonsampleformapping/ -> output/oss-va.ttl
python3 -I scripts/fetch_reference.py            # what the output cites, in output/reference/; --refresh-ontologies
                                                 # also refetches ERA ontology, VPA and the three shape files into .cache/
python3 -I tests/validate.py                     # writes output/results.md; --skip-shacl, --skip-owl
sh scripts/run_example.sh                        # the same three steps for the fictional example (section 1.1)
```

`output/` is ignored by git: the output of the real exports is not published. `RUN_DIR` sets another run folder;
`fetch_reference.py` and `validate.py` take it as `--run`.

`run.sh` runs three steps:
1. `prepare_input.py` copies each parent's key into its nested items, because RMLMapper's JSONPath has no parent
   step. It also deletes the personal data (section 5).
2. RMLMapper maps the prepared files.
3. rdflib writes the result with fixed prefixes, so runs diff cleanly.

Extra arguments go to `prepare_input.py`: `--list a.json b.json --details c.json`.

### 1.1 The fictional example

[examples/fictional/input/](examples/fictional/input/) has the structure of the two OSS exports, with invented values.
Only public codes are real: application and case types, countries, ERA's restriction codes, vehicle categories and
OSS's form codes. The data is invented:
- the organisations, with their VAT numbers, NANDO numbers 9901 and 9902, and addresses;
- the vehicle type `11-999-0001-8-001-001`;
- the vehicles `91 80 6999 001-1`, `002-9` and `003-7`, with valid check digits;
- the authorisation `EU8120269999`;
- the documents and the free texts.

The contact persons are fake as well (Jane Example, an `example.org` address), so the run also tests that they are
removed. Its area of use is three countries.

`scripts/run_example.sh` maps it into [examples/fictional/oss-va.ttl](examples/fictional/oss-va.ttl), fetches what it
cites into [examples/fictional/reference/](examples/fictional/reference/), and validates it with `--fictional`. That
option replaces the ERATV comparison (check 7) with two checks: ERATV-KG has no such type, and no invented
organisation resolves to an OCR-KG body. Only ERA, the authorising entity, is real.

## 2. What the mapping reuses

| What | Reused from | Why |
|---|---|---|
| Classes and properties | ERA ontology v4.0.2 and VPA, as loaded in ERA-Onto on 2026-12-28 | the target model |
| Coded values | ERA's SKOS (ERA-Onto `graph/skos`), the EU country and language tables | `era:inSkosConceptScheme` names the scheme of each coded property |
| Vehicle type IRIs | ERATV-KG (UAT): `era:vehicleType/vt-{type ID}` | the type the case concerns is ERATV's record. The application's copy of it equals ERATV-KG's (check 7). |
| Organisation IRIs | OCR-KG: a body OCR-KG has, found by VAT number, is `era:body/organisation/{code}`; its roles are `organisationRole/{code}/{role}`, next to OCR-KG's `organisationRole/{code}_{role}` | the register's own IRI, and its pattern for the rest (section 4.7) |
| Organisation codes | OCR-KG, joined on the VAT number | `era:organisationCode` is how RINF and ERADIS-KG find a body |
| ERA as a body | OCR-KG: `era:body/organisation/EUAR` | ERA is in the register |
| The shape of a case's conditions for use | ERATV-KG: case → `era:configDependentCondition` → check → `vpa:withRestriction` → restriction | as ERATV-KG publishes 5,137 cases |
| How applicants and assessors are named | ERADIS-KG: `dct:creator` and `dct:contributor` → an `era:OrganisationRole` | ERA's pattern for who submitted a document and who assessed it |

## 3. The model

```mermaid
flowchart LR
  App["era:VehicleTypeAuthorisationApplication<br/>(vpa:Request)"]
  Case["era:VehicleTypeAuthorisationCase<br/>(vpa:Case)"]
  Auth["era:VehicleAuthorisation<br/>(vpa:Permission)"]
  Sub["era:Activity<br/>Submit"]
  VT["era:VehicleType<br/>ERATV-KG IRI"]
  VS["era:VehicleSet"]
  V["era:Vehicle"]
  Chk["era:VehicleTypeAuthorisationCheck"]
  R["era:VehicleTypeAuthorisationRestriction"]
  Doc["vpa:EvidenceDocument"]
  Role["era:OrganisationRole<br/>Applicant, Holder, NOBO, DEBO, AB,<br/>AuthorisingEntity"]
  Body["era:Body"] --> Site["org:Site"] --> Addr["locn:Address"]

  App -- vpa:constitutedBy --> Case
  App -- vpa:requestFor --> Auth
  App -- era:changeActivity --> Sub
  App -- "dct:creator (Applicant)<br/>dct:contributor (NOBO, DEBO, AB)" --> Role
  Role -- "vpa:grants (AuthorisingEntity)" --> Auth
  Case -- vpa:concerns --> VT
  Case -- vpa:concerns --> VS -- rdfs:member --> V -- era:vehicleType --> VT
  Case -- era:configDependentCondition --> Chk -- vpa:withRestriction --> R
  Case -- "oss:declaredTypeAuthorisationHolder" --> Role
  Doc -- vpa:documentCase --> Case
  Role -- era:roleOf --> Body
```

The case of the fictional example, abridged:

```turtle
oss-data:case/00000000-0000-4000-8000-000000000032 a era:VehicleTypeAuthorisationCase ;
    vpa:permissionType <http://data.europa.eu/949/concepts/va-authcases/C2T> ;     # authorisation in conformity to type
    vpa:concerns era:vehicleType/vt-11-999-0001-8-001-001 ,                         # the type, named as ERATV-KG names types
                 oss-data:vehicleSet/00000000-0000-4000-8000-000000000032 ;          # the three vehicles
    era:areaOfUse <http://publications.europa.eu/resource/authority/country/DEU> ;  # … and two more countries
    era:configDependentCondition oss-data:case/00000000-0000-4000-8000-000000000032/check .

oss-data:case/00000000-0000-4000-8000-000000000032/check a era:VehicleTypeAuthorisationCheck ;
    vpa:withRestriction oss-data:case/00000000-0000-4000-8000-000000000032/restriction .

oss-data:case/00000000-0000-4000-8000-000000000032/restriction a era:VehicleTypeAuthorisationRestriction ;
    era:minimumHorizontalRadius 150 ;                                                # code 1.1
    era:gaugingProfile <http://data.europa.eu/949/concepts/gaugings/60> ;            # code 2.1, G2
    era:protectionLegacySystem <http://data.europa.eu/949/concepts/train-protection-legacy-systems/54> .  # 2.5.154 LZB

oss-data:authorisation/EU8120269999 a era:VehicleAuthorisation ;
    dct:identifier "EU8120269999" ;
    dct:issued "2026-03-02"^^xsd:date ;
    dct:type <http://data.europa.eu/949/concepts/permission-types/VAPOM> .

era:body/organisation/organisationRole/EUAR/AuthorisingEntity vpa:grants oss-data:authorisation/EU8120269999 .
```

## 4. Property decisions

Each table gives the OSS field, what the mapping writes, and why. "List" is the list export, "details" the details
export. A field missing here is either unmapped (section 5) or a key that only builds IRIs.

### 4.1 The application

Class: `era:VehicleTypeAuthorisationApplication`, a subclass of `vpa:Request`. Its definition covers both the vehicle
type authorisation and the vehicle authorisation for placing on the market, and an OSS application can be either. IRI:
`oss-data:application/{OSS GUID}`.

| OSS field | Written as | Why |
|---|---|---|
| list `applicationId` | `dct:identifier` "V-20260105-901" | The number OSS shows; v4.0.2 declares `dct:identifier` a datatype property. |
| list `projectName` | `dct:title` | The applicant's name for the project. It's a code (`EXL_E4_CCS_RETROFIT_01` in the fictional example), not a label for the application, so it's not `rdfs:label`. |
| list `applicationType` | `dct:type` → `oss-application-types/revisedConformity` | OSS's own code. ERA has no scheme of application types, so the extension defines one with `skos:broadMatch` to `va-authcases/C2T` (an assumption, section 6). The case carries the ERA concept (4.3). |
| list `applicationStatus` | `vpa:status` → `oss-application-statuses/decision` | `vpa:status` has the domain `vpa:Case ∪ vpa:Request` and is functional. OSS's "decision" doesn't say approved or rejected, so it isn't matched to ERA's `rcs-states`. |
| list `completenessAcknowledgement` | `dct:dateAccepted` (`xsd:dateTime`) | DCTERMS: "date of acceptance of the resource": the day OSS acknowledged the file complete. |
| list `modified` | `dct:modified` (`xsd:dateTime`) | |
| list `submission` | `era:changeActivity` → an `era:Activity` with `dct:type rcs-activity-types/Submit`, `dct:valid` (`xsd:dateTimeStamp`) and `rdfs:label@en` | This is ERA's activity model, with properties ERA's closed ActivityShape allows. The scheme is "Activity types for Requests, Cases and Scopes", which is right for an application. ERA's other scheme, `edp-activity-types`, is for "Evidence Documents and Permissions". ActivityShape rejects both (section 7.1). `dct:dateSubmitted` was the alternative: v4.0.2 doesn't declare it, and it has no type. |
| list `ein[]` | `vpa:requestFor` → the authorisation (4.2) | VPA: a Request is for a Permission. |
| details `isPreEngagement` | `era:isPreEngagementApplication` (`xsd:boolean`) | v4.0.2 defines it on this class. |
| details `docLang` | `dct:language` → EU language table (`ENG`) | The language of the application's documents. |
| details `variantsTypesList[]` | `vpa:constitutedBy` → each case | VPA's Request → Case link, as ERATV-KG has it. |
| details `applicantBody` | `dct:creator` → the body's Applicant role | This is how ERADIS-KG names the applicant of a declaration. Not `vpa:issues`, for three reasons. Its domain is `vpa:RequestingBody`, a subclass of `era:Body`, which is disjoint with `era:OrganisationRole`: issued from the role, the output is inconsistent (HermiT, section 7.3). Issued from the body, ERA's closed BodyShape rejects it. And ERATV-KG, ERADIS-KG and OCR-KG don't use it. |
| details `notifiedBodies[]`, `designatedBodies[]`, `assessmentBodies[]` | `dct:contributor` → the NOBO, DEBO or AB role | This is how ERADIS-KG names a declaration's notified body. |

### 4.2 The authorisation requested and granted

Class: from [mapping/tables/application-types.csv](mapping/tables/application-types.csv). For `revisedConformity` it is
`era:VehicleAuthorisation`, whose comment quotes definition (15), "the decision issued by the authorising entity …
of the vehicle". A vehicle type authorisation would be `era:VehicleTypeAuthorisation`, definition (16). The EIN's document type, `81`,
differs from a type authorisation's `80`.

IRI: `oss-data:authorisation/{EIN}`, minted by `prepare_input.py`; check 5 tests that each ends with a well-formed EIN.
An IRI from ERA's register of authorisations would replace it (section 6).

| OSS field | Written as | Why |
|---|---|---|
| list `applicationType` | `rdf:type`, and `dct:type` → `permission-types/VAPOM` | Joined on the table. `permission-types` is ERA's scheme of permission types: VAPOM is "Vehicle Authorisation for Placing on the Market". |
| list `ein[]` | `dct:identifier` | The European identification number. v4.0.2 declares `dct:identifier` a datatype property. |
| list `decisionDate` | `dct:issued` (`xsd:date`): the day, in UTC as OSS writes it | The decision is the authorisation's issue. |
| list `issuingAuthority` ("ERA") | `era:body/organisation/organisationRole/EUAR/AuthorisingEntity`, a role with `era:roleOf era:body/organisation/EUAR` and `era:hasOrganisationRole organisation-roles/AuthorisingEntity`, that `vpa:grants` the authorisation | VPA: `vpa:grants` goes from an `era:OrganisationRole` to a Permission. The role resolves to OCR-KG's record of ERA. ERA's shape for type authorisations names the authorising entity differently, as `dct:creator` with a string (EVR index 11.1), and no shape targets `era:VehicleAuthorisation`. |

No validity is written: OSS has no validity data.

### 4.3 The case

Class: `era:VehicleTypeAuthorisationCase`. Its definition covers the cases of Art. 14 of (EU) 2018/545, for a type or
for placing vehicles on the market. `era:VehicleAuthorisationCase` is the wrong choice: its label is "Vehicle APIS
Case", and its comment sends 2018/545 cases to the type authorisation case. One case per `variantsTypesList[]` entry; IRI
`oss-data:case/{OSS GUID}`.

| OSS field | Written as | Why |
|---|---|---|
| `authorisationType` | `vpa:permissionType` → `va-authcases/C2T`, "Authorisation in conformity to type" | Joined on `application-types.csv` (an assumption, section 6). VPA puts the case type on the case. |
| `typeId` | `vpa:concerns` → `era:vehicleType/vt-{typeId}` | The type is the case's scope, and `era:VehicleType` is a `vpa:Scope`. The IRI is ERATV-KG's current one. |
| `vehiclesToAuthorise[]` | `vpa:concerns` → one `era:VehicleSet`, whose `rdfs:member`s are the vehicles (4.5) | v4.0.2 defines `era:VehicleSet` as "a set of vehicles together forming the Scope of a registration/authorisation case". It requires a set to have at least one `era:Vehicle` member, in OWL and in ERA's VehicleSetShape. So the set is written from the vehicles, and a case without vehicles gets none. |
| `msMappings[].code` | `era:areaOfUse` → the EU country table | The range is the country authority table (`era:inSkosConceptScheme`); `el`/`gr` map to `GRC`. |
| `authorisationHolder` | `oss:declaredTypeAuthorisationHolder` → the body's Holder role | `era:vehicleTypeAuthorisationHolder` has the domain `era:VehicleTypeAuthorisation`. A case for placing vehicles on the market has no type authorisation of its own, only the holder the applicant declares, so the extension adds a property on the case. It is not a sub-property of ERA's: that would make the case a type authorisation by inference. |
| `referenceToExistingStr` | `rdfs:comment`, prefixed "Reference to existing authorisations, as declared by the applicant:" | Free text that mixes EINs, country codes and "see MappingTabelle"; parsing it would be a guess. |
| `agencyMappings[].values[].text` | `rdfs:comment` | The applicant's free-text answers in the evidence slots. |
| (the case itself) | `era:configDependentCondition` → `…/check`, an `era:VehicleTypeAuthorisationCheck` → `vpa:withRestriction` → `…/restriction`, an `era:VehicleTypeAuthorisationRestriction` | ERATV-KG's shape for a case's conditions for use. One check and one restriction per case, because OSS gives one set of conditions per case. |

### 4.4 Conditions for use

| OSS field | Written as | Why |
|---|---|---|
| `nonCodedRestrictions` | `era:nonCodedRestrictions` on the restriction | Its domain includes `era:Restriction`. |
| `codedRestrictions` | `rdfs:comment` on the restriction, verbatim | Kept whole: it is the applicant's summary, and not every code has a property (below). |
| `codedRestrictions`, one line per code | one property per code group, value from [mapping/tables/restriction-codes.csv](mapping/tables/restriction-codes.csv) | `prepare_input.py` splits the summary into codes. A property is used only where its domain includes `era:Restriction`, and only with a concept in the scheme that property names. |

The codes, as the fictional example has them (ERA list of harmonised and national restriction codes, V 1.15):

| Code | Value | Written as | Note |
|---|---|---|---|
| 1.1 Minimum curve radius | 150 | `era:minimumHorizontalRadius 150` | functional, `xsd:integer` |
| 2.1 Kinematic gauge | G2 | `era:gaugingProfile gaugings/60` ("G2") | as ERATV-KG encodes G2 |
| 2.2 Wheelset gauge | 2.2.4 Gauge 1435 | `era:wheelSetGauge nominal-track-gauges/30` ("1435") | as ERATV-KG |
| 2.4.1 | ETCS | `era:etcsEquipmentOnBoardLevel etcs-equipment-on-board-level/AnyCCS` | as ERATV-KG encodes 2.4.1. The code says ETCS, not which level. |
| 2.4.2, 2.4.3 | GSM-R voice, GSM-R for ETCS | not mapped | `era:gsmRVersion` and `era:gsmRRadioDataCommunication` don't have `era:Restriction` in their domain (section 7.2). They stay in the comment. |
| 2.5.1 Class B system | 2.5.154, 2.5.156 | `era:protectionLegacySystem train-protection-legacy-systems/54, /56` | Code 2.5.1NN is the concept with notation NN: LZB, PZB 90. The labels match OSS's wording. |
| 3.1.1 Climatic zone | T1 | `era:temperatureRange temperature-ranges/10` ("T1") | functional |

### 4.5 The vehicle type and the vehicles

| OSS field | Written as | Why |
|---|---|---|
| `typeId` | `era:VehicleType` `vt-{typeId}`, `dct:identifier` | as ERATV-KG (UAT) |
| `typeName` | `rdfs:label` | ERATV-KG's type name |
| `altTypeName` | `era:alternativeTypeName` | |
| `vehicleMainCategory` | `era:vehicleCategory` → `vehicle-types/1X` ("Traction Vehicles") | Joined on the concept's label in the scheme the property names. |
| `vehicleSubCategory` | `era:vehicleSubCategory` → `vehicle-types/Locomotive` | Same. |
| `vehiclesToAuthorise[]` with `vehicleIdentifier` "evn" | `era:Vehicle` `oss-data:vehicle/{EVN}` with `era:vehicleNumber` (12 digits, no spaces or dash) and `era:vehicleType` | Check 5 tests each number's check digit. The mapping mints the IRI: OSS doesn't say where a vehicle will be registered (section 6). |

The copy of the type the application holds matches ERATV-KG's record exactly (6 statements; check 7).

### 4.6 The evidence

| OSS field | Written as | Why |
|---|---|---|
| `agencyMappings[].values[]` with a file | `vpa:EvidenceDocument` `oss-data:document/{file GUID}` | VPA's class for a document supporting a case. |
| `document.fileTitle` | `rdfs:label` | The file name as uploaded. |
| `description` | `dct:description` | The slot's description of the file. One file sits in two slots, so it has two. |
| (the slot's case) | `vpa:documentCase` → the case | VPA: EvidenceDocument → Case. |

### 4.7 The organisations

An organisation is one `era:Body` however many roles it has: the applicant is also the holder. Its IRIs follow
OCR-KG's pattern, which for `body/organisation/0016` is:

| Resource | OCR-KG's pattern |
|---|---|
| body | `era:body/organisation/0016` |
| role | `era:body/organisation/organisationRole/0016_{role}`, the role concept's local name (`0080_IM`, `EUAR_EUBody`) |
| site | `era:body/organisation/site/0016` |
| address | `era:body/organisation/address/0016` |

`prepare_input.py` gives each body a code and a base:
- **A body OCR-KG has**, found by its VAT number (`mapping/lookups/organisations.csv`): its OCR-KG organisation code,
  under `era:body/organisation/`. The body is OCR-KG's resource. Its role is `organisationRole/{code}/{role}`:
  OCR-KG's own roles are `{code}_{role}`, and the slash keeps the roles this mapping mints apart from them. ERA's
  role here is `organisationRole/EUAR/AuthorisingEntity`.
- **Any other body**: a key under `era:body/organisation/oss/`. The key is the NANDO number for a notified body
  (`nb-9901`), else the VAT number (`vat-DE999000011`), else the OSS record's GUID (`guid-…`). OCR-KG's codes have 4
  characters, so `oss` can't be one. Its role is `oss/organisationRole/{key}/{role}`
  (`oss/organisationRole/nb-9901/NOBO`).
- **Sites and addresses are always under `oss/`**, keyed by the id of the OSS address record (lower case, no
  braces): `era:body/organisation/oss/site/{address id}` and `oss/address/{address id}`. They hold the address the
  application gives, which needn't be the register's: in the real sample, the company OCR-KG holds has another
  address there, and two different addresses in OSS (applicant and type holder). Written onto OCR-KG's
  `site/{code}`, they would give its one address three streets in a merged graph. In both samples every address
  record has its own id, and no id names two addresses. Without an id, or for an id that names two different
  addresses in one run (`prepare_input.py` warns), the key is the body's code instead, with `-2`, `-3` for its
  second and third different address.

The IRIs are built by `prepare_input.py` (fields `_body`, `_roleIRI`, `_siteIRI`, `_addressIRI`) because an RML template
would percent-encode the `/` and `:` of a base. Check 5 tests that every body, role, site and address follows this,
and that every body in OCR-KG's form is in OCR-KG.

| OSS field | Written as | Why |
|---|---|---|
| `legalDenomination` | `rdfs:label`, trimmed | ERA's closed BodyShape allows `rdfs:label` and `foaf:name`. One of them is enough. |
| `vatNumber` | `gr:vatID`, without spaces, in upper case; placeholders dropped | as OCR-KG |
| (from the VAT number) | `era:organisationCode` from OCR-KG, on a body OCR-KG has; it is also the last part of the body's IRI | `era:organisationCode` is how RINF and ERADIS-KG join on a body. VAT numbers that OCR-KG holds for more than one code are left out of the lookup. In the real sample, four of the five bodies aren't found (section 7.6). |
| `address` | `org:hasSite` → `org:Site` `oss/site/{address id}` (`rdfs:label` "Site of {name}, {city}") → `org:siteAddress` → `locn:Address` `oss/address/{address id}` (`locn:thoroughfare`, `locn:postCode`, `locn:postName`, `locn:adminUnitL1` → country IRI) | OCR-KG's model. SiteShape requires one string label and one address. OCR-KG labels sites "Site of {name}"; the city is added because a body can have two sites. `adminUnitL1` is a known conflict (section 7.1). |
| (the role) | `era:OrganisationRole` `{base}organisationRole/{code}/{role}`, with `era:roleOf` → the body and `era:hasOrganisationRole` → `organisation-roles/{Applicant, Holder, NOBO, DEBO, AB}` | ERA's role model, as in OCR-KG and ERADIS-KG. |
| notified body `bodyId` | `era:nandoCode` "NB 9901" on its NOBO role | `era:nandoCode` has the domain `era:OrganisationRole`, and it is on ERA's OrganisationRoleShape. |

## 5. What is not mapped

Removed by `prepare_input.py` before the mapping runs, so no later step can publish them:

| Fields | Why |
|---|---|
| details `contactPerson`, `financialContactPerson`; every body's `contactDetails` | personal data: names, e-mail addresses, phone numbers |
| every body's `additionalInfo` | free text that holds e-mail addresses |
| list `assessor`, `projectManager`, `assuror`, `decisionMaker` | the names of ERA staff |
| details `billingInformation` | billing, not authorisation data |

Check 6 confirms that no value found only in these fields appears in the output, and that the output contains no
e-mail address or phone number.

Kept in the prepared input but not mapped:

| Field | Why |
|---|---|
| list `applicationTypeId` ("VA"), `caseType` ("EOSS_VehicleAuthorisation"), `phase` | OSS's names for its own process |
| list `applicationTypeVariantVersion`, `subcategory`, `vehicleIdentifier`, `memberStates`, `legalDenomination`, `preEngaged` | repeat details fields that are mapped |
| list `isWholeEu` | false in the sample. When true, the area of use would be the whole EU, which is not handled (section 6). |
| list `cachedLastUpdate`; details `applicationVersion` | OSS cache time; the version of the OSS form |
| details `isApplicantTypeHolder` | follows from the data: the applicant and the holder are the same body |
| details `nationalRegNumber`, `preEngagementId`, `preEngagementOtherInformation`, `registrationEntityRecipients` | empty in the sample |
| `changeSummary`, `creationDate` | an OSS working note; when the entry was created |
| `eraTVDateOfRecord` | the date of the type's ERATV record: ERATV-KG's data, not the application's |
| `vehicleType` ("type") | says the entry is a type, which the class already says |
| `uiApplicableRules[]` | OSS codes for the applicable rules (`RULE_16_1`, `VA_APPLICABLE_RULES_16_1_LIST_72`, …), with no published code list to map them to |
| `msMappings[].networks[]`, `isBorderStation` | Free text per country ("AC 25kV-50Hz", "Border station AC 15kV-16,7Hz"). Mapping it to energy supply systems or to a border-station restriction would be a guess. |
| `agencyMappings[].requirement`, `visible` | the slot's number and display flag |
| bodies' `acronym`, `name` | ERA's closed BodyShape doesn't allow `foaf:nick`; `name` repeats `legalDenomination` |
| every `…Label` and `…Pdf` field | form labels, empty in the sample |

## 6. Assumptions

To confirm with ERA:

1. **`revisedConformity` means an authorisation in conformity to type** (`va-authcases/C2T`), against a revised type
   version, giving an `era:VehicleAuthorisation` of type VAPOM. The EIN's document type `81` supports it; OSS doesn't
   say so.
2. **IRIs under `http://data.europa.eu/949/oss/`** for what has no public IRI in an ERA graph: applications, cases,
   checks, restrictions, authorisations, documents, vehicles, vehicle sets. Organisations follow OCR-KG's pattern
   instead (section 4.7): bodies OCR-KG doesn't have, all sites and addresses, and their roles go under
   `http://data.europa.eu/949/body/organisation/oss/`, and roles of OCR-KG's bodies are minted in OCR-KG's own form
   (`organisationRole/{code}/Applicant`), which OCR-KG doesn't publish. ERA would have to allot these namespaces or
   say where these go.
3. **Authorisation and vehicle IRIs are minted.** The registers' own IRIs for them would replace these.
4. **One check and one restriction per case**, as ERATV-KG has them.
5. **Notified, designated and assessment bodies are `dct:contributor`s** of the application, as on ERADIS-KG's
   declarations.
6. **Code 2.4.1 (ETCS) is `AnyCCS`**, following how ERATV-KG encodes 2.4.1.
7. **The issue date is the decision's day in UTC.** It would differ for a decision taken between midnight and 01:00
   or 02:00 Brussels time.
8. **`isWholeEu` is not handled.** It is false in the sample.
9. **The authorising entity is ERA**, from `issuingAuthority` "ERA" or "agency" (`mapping/lookups/authorities.csv`).
   A national authority would need its OCR code in that table.
10. **An OSS address id identifies one address.** Sites and addresses take it as their key. Whether OSS keeps the
    same id for a company's address from one application to the next is not known: the sample has one application.
    The fallback numbering (no id, or an id reused for another address) follows the order a run meets a body's
    addresses, so it holds only within one run.

## 7. Findings

### 7.1 Known defects on ERA's side (reported as KNOWN by the tests)

The mapping can't satisfy both sides of these. The tests report each as KNOWN while it holds, and fail once it is gone,
so that the mapping is revisited when ERA fixes it.

| # | Defect | Effect | Mapping's choice |
|---|---|---|---|
| K1 | v4.0.2 declares `locn:adminUnitL1` a datatype property, as LOCN does, but ERA's AddressShape requires an IRI, and OCR-KG publishes country IRIs. | The OWL API reads the IRI values as annotations, which breaks the DL profile and makes HermiT fail with a cast error. | Follows the shape and OCR-KG. The OWL checks leave those 6 triples out and check the rest. |
| K2 | `era:shapes/ActivityTypeSKOS` accepts only `concepts/activities/Activities`, whose one concept is OCR's `RevocationCodeActivity`. | Every activity typed from ERA's own `rcs-activity-types` (Submit, Approve, Reject, …) or `edp-activity-types` is a violation. | Keeps `rcs-activity-types/Submit`. |
| K3 | `era:shapes/VPAPermissionTypeSPARQL` filters `!isLiteral(?t) ‖ ?t != C2T ‖ ?t != NEW`, which holds for every value. The shape itself says "incomplete". | Every application whose case has a `vpa:permissionType` is a violation. Same text in PROD and the ERATV application guide. | None possible. |

### 7.2 ERA ontology v4.0.2

- `era:VehicleTypeAuthorisationApplication` has the `rdfs:label` "Vehicle Type Authorisation Case", the case class's
  label.
- v4.0.2 doesn't declare `dct:valid`, `dct:type` and `dct:language`, though its shapes require `dct:valid` and
  `dct:type`; nor `skos:inScheme` or `skos:broadMatch`. The extension declares them, without `owl:imports`.
- `era:gsmRVersion` and `era:gsmRRadioDataCommunication` don't have `era:Restriction` in their domain. So restriction
  codes 2.4.2 and 2.4.3 have no property, though ERATV-KG uses both on restrictions.
- There is no scheme for application types or application statuses.

### 7.3 VPA

- The requester and the granter sit at different levels. `vpa:issues` has the domain `vpa:RequestingBody` (a
  subclass of `era:Body`), while `vpa:grants` has the domain `era:OrganisationRole`. With `era:Body` disjoint from
  `era:OrganisationRole`, an application issued from the Applicant role is inconsistent. HermiT's justification:
  `vpa:issues` domain RequestingBody, RequestingBody ⊑ Body, Body disjoint with OrganisationRole, and the role
  issues the application.
- `vpa:documentCase` is declared both an `owl:Class` and an `owl:ObjectProperty`.

### 7.4 ERA's shapes

- **BodyShape is closed** and allows 14 properties. Every one of OCR-KG's 5,706 bodies fails it, because each
  carries `dct:created`, `dct:issued`, `dct:modified` and `gr:legalNumber`; 4,838 also carry `foaf:homepage`, and 4,241
  `foaf:nick`. Measured on PROD, 2026-12-28.
- **pySHACL reports a closed-shape result with the node shape's message** ("Body URI … must follow the required
  pattern"). The path shows what the result is really about.

### 7.5 ERATV-KG (UAT)

- **VPA's directions are inverted.** A case points to the authorisation with `vpa:constitutes`, whose domain is a
  Case and range a Request; to the application it points with `vpa:supports`.
- **Restrictions don't always match OSS.** For the type in the real sample, ERATV-KG records the class B systems
  with `other-protection-control-warning` concepts, leaves out LZB (54), and records "Unknown … [2.5.154]-54". The
  same LZB label exists in `train-protection-legacy-systems`.
- **A GSM-R concept doesn't exist.** The restrictions use `era:gsmRVersion` with `AnyGSMRVoice`, which isn't in
  ERA's SKOS; the scheme has `gsmr-versions/eratv/AnyGSMRVersion`.

### 7.6 OCR-KG

- **In the real sample, four of the five bodies aren't found by their VAT number.** For three, OCR-KG has no such
  VAT number, not even as part of another; one of them has no country prefix. The fourth, a notified body, has no
  VAT number in OSS. The fictional example keeps these traits (`99900055` has no prefix; one notified body has
  "n/a").
- **48 VAT numbers are held by more than one organisation code.** They are left out of the lookup.

### 7.7 OSS data

- `issuingAuthority` is "ERA" in the list export and "agency" in the details export.
- A city name in the real sample is misspelt. Values are published as written.
- One file is attached to two slots with descriptions that differ only in case.
- `referenceToExistingStr` mixes EINs, country codes and a pointer to an attachment.

### 7.8 RMLMapper 8.1

- **`idlab-fn:lookup` caches its results by search string alone,** whatever the file and column. One key looked up in
  two tables gets the first table's answer twice. The mapping joins on CSV logical sources instead, and keeps the
  function only for VAT numbers and authority codes, whose search strings can't collide.
- **The W3C RML-FNML syntax fails** with a NullPointerException ("functionExecutor is null"). The mapping uses legacy
  RML and `fnml:functionValue`.
- **The JSONPath iterator parser rejects deep scans with a filter (`$..[?(…)]`) and `!=`.** `==` and `=~` work.
- **A function sees only the first value of a multi-valued reference.**
- **RML-LV (logical views) is not implemented.** Hence `prepare_input.py`.
- **The mapping needs an `@base`, and RMLMapper needs Java 21.**

## 8. Validation

`tests/validate.py` writes `results.md` into the run folder. Last runs, 2026-12-29, no check failing in either:
- **The fictional example** ([examples/fictional/results.md](examples/fictional/results.md)): 21 checks pass, 5 KNOWN
  (K1 twice, K2 once, K3 twice).
- **The real exports** (`output/results.md`, not published): 20 checks pass, with the same 5 KNOWN.

| # | Check | Real exports | Fictional example |
|---|---|---|---|
| 1 | The output and the vocabulary parse | 198 triples, 42 resources | 190 triples, 42 resources |
| 2 | Every class and property is declared in v4.0.2, VPA or the extension, and gets IRIs or literals as declared | 49 properties, 14 classes; K1 | the same |
| 3 | Every cited concept is described, in the scheme its property names | 29 concepts | 23 concepts |
| 4 | Each coded restriction agrees with the table | pass | pass |
| 5 | Vehicle numbers have a valid check digit; authorisation IRIs end with a well-formed EIN; organisations, roles, sites and addresses follow OCR-KG's pattern, and bodies in OCR-KG's form are in OCR-KG | pass: 2 bodies in OCR-KG (ERA and the applicant), 4 under `oss/` | pass: 1 in OCR-KG (ERA), 5 under `oss/` |
| 6 | No personal data | pass | pass |
| 7 | Real exports: the vehicle type equals ERATV-KG's record. Fictional: ERATV-KG has no such type, and no invented organisation is in OCR-KG | 6 statements | pass |
| 8 | SHACL: ERA's production shapes, and the EVR and ERATV application guides (public UAT files) | no other violation; K2, K3 | the same |
| 9 | OWL: HermiT finds ERA + VPA + extension + output consistent; the output adds no OWL 2 DL violation | consistent in 3 s; 32 violations, all in ERA + VPA alone; K1 | the same |

pySHACL needs workarounds to load ERA's shapes; `results.md` lists them. pySHACL also ignores `sh:severity`
on SPARQL constraints, but the two constraints behind K2 and K3 have none, so they are Violations in any engine.

Not checked:
- A second real application: the mapping has seen one, and the fictional example has the same structure.
- Any other RML engine.
- The shapes' federated (`SERVICE`) constraints: pySHACL can't parse them, so they are dropped.

## 9. Files

| Path | What |
|---|---|
| `mapping/oss-va.rml.ttl` | the RML mapping |
| `mapping/tables/application-types.csv`, `restriction-codes.csv` | the hand-written decision tables, with a source note per row |
| `mapping/lookups/*.csv` | the key → IRI tables the mapping joins on, written by `refresh_lookups.py` (countries, languages and authorities by hand) |
| `vocabulary/oss.ttl` | the extension |
| `scripts/prepare_input.py` | keys, authorisation IRIs, split coded restrictions, removal of personal data |
| `scripts/run.sh` | prepare, map, write `$RUN_DIR/oss-va.ttl` (default `output/`) |
| `scripts/run_example.sh` | run, fetch and validate the fictional example |
| `scripts/refresh_lookups.py` | the lookups, from OCR-KG and ERA's SKOS |
| `scripts/fetch_reference.py` | what a run's output cites (`{run}/reference/`), and the ontologies and shapes (`.cache/`) |
| `tests/validate.py` | the checks; it writes `{run}/results.md` |
| `examples/fictional/` | the fictional example: `input/`, `oss-va.ttl`, `reference/`, `results.md` |
| `output/` | the real exports' run: output, reference records and results; ignored by git, not published |
