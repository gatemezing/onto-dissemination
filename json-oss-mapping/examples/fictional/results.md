# Validation of examples/fictional/oss-va.ttl (fictional data)

Run 2026-12-29 13:37 CET by tests/validate.py. ERA ontology: v4.0.2.

## 1. Parse

- PASS output parses: 190 triples, 42 subjects
- PASS vocabulary parses: 38 triples

| Class | Instances |
|---|---|
| `era:Activity` | 1 |
| `era:Body` | 5 |
| `era:OrganisationRole` | 7 |
| `era:Vehicle` | 3 |
| `era:VehicleAuthorisation` | 1 |
| `era:VehicleSet` | 1 |
| `era:VehicleType` | 1 |
| `era:VehicleTypeAuthorisationApplication` | 1 |
| `era:VehicleTypeAuthorisationCase` | 1 |
| `era:VehicleTypeAuthorisationCheck` | 1 |
| `era:VehicleTypeAuthorisationRestriction` | 1 |
| `locn:Address` | 6 |
| `org:Site` | 6 |
| `vpa:EvidenceDocument` | 7 |

## 2. Declared terms

- PASS every property is declared: 49 properties
- PASS every class is declared: 14 classes
- KNOWN locn:adminUnitL1 is a datatype property but has IRIs (declared terms): ERA ontology v4.0.2 declares locn:adminUnitL1 a datatype property, as LOCN does (a literal); ERA's AddressShape requires an IRI, and OCR-KG publishes country IRIs. The mapping follows the shape and OCR-KG.
- PASS object and datatype properties used as declared

## 3. Concepts

- PASS every cited concept is described: 23 concepts
- PASS every concept is in the scheme its property names

## 4. Coded restrictions

- PASS restriction values agree with the table

## 5. Identifiers

- PASS 12 digits and a valid check digit: 918069990011, 918069990029, 918069990037
- PASS authorisation IRIs end with a well-formed EIN: era:oss/authorisation/EU8120269999
- PASS organisations, roles, sites and addresses follow OCR-KG's IRI pattern: 1 body(ies) in OCR-KG, 5 under oss/

## 6. Personal data

- PASS no value that occurs only in a removed field
- PASS no e-mail address
- PASS no phone number

## 7. The invented data against ERA's registers

- PASS era:vehicleType/vt-11-999-0001-8-001-001 is not a vehicle type in ERATV-KG (UAT)
- PASS no invented body is an OCR-KG organisation (only ERA, the authorising entity, is)

## 8. SHACL

Data graph: output + vocabulary + the run's reference/*.ttl + ERA ontology + VPA (for rdfs:subClassOf in sh:class). pySHACL ignores sh:severity on SHACL-SPARQL constraints, so ERA's SPARQL warnings report as violations.

### ERA production shapes (ERA-Onto graph/shacl)

70203 shape triples, 8 s. Workarounds: 33 (dropped unparseable constraint n8028d9493d224d1da9e5795b997f6fd3b400: federated SERVICE query; dropped unparseable constraint n8028d9493d224d1da9e5795b997f6fd3b992: federated SERVICE query; dropped unparseable constraint n8028d9493d224d1da9e5795b997f6fd3b998: federated SERVICE query…).
- KNOWN era:shapes/ActivityTypeSKOS rejects rcs-activity-types/Submit (ERA production shapes (ERA-Onto graph/shacl): 1 result(s)): the rule accepts only concepts of concepts/activities/Activities, whose one concept is OCR's RevocationCodeActivity; ERA's scheme for requests, cases and scopes (rcs-activity-types: Submit, Approve, Reject, …) is rejected whole. The mapping keeps Submit.
- KNOWN era:shapes/VPAPermissionTypeSPARQL flags every application with a case type (ERA production shapes (ERA-Onto graph/shacl): 1 result(s)): its FILTER (!isLiteral(?t) || ?t != C2T || ?t != NEW) holds for every value, so any application whose case has a vpa:permissionType is a violation (marked "incomplete" in the shape). Same text in PROD and the ERATV application guide.
- PASS no other violation on output nodes (ERA production shapes (ERA-Onto graph/shacl))

### EVR application guide (UAT)

1321 shape triples, 3 s.
- PASS no other violation on output nodes (EVR application guide (UAT))

### ERATV application guide (UAT)

2510 shape triples, 2 s.
- KNOWN era:shapes/VPAPermissionTypeSPARQL flags every application with a case type (ERATV application guide (UAT): 1 result(s)): its FILTER (!isLiteral(?t) || ?t != C2T || ?t != NEW) holds for every value, so any application whose case has a vpa:permissionType is a violation (marked "incomplete" in the shape). Same text in PROD and the ERATV application guide.
- PASS no other violation on output nodes (ERATV application guide (UAT))

## 9. OWL

- KNOWN locn:adminUnitL1 is a datatype property but has IRIs (OWL input: 6 triples left out): ERA ontology v4.0.2 declares locn:adminUnitL1 a datatype property, as LOCN does (a literal); ERA's AddressShape requires an IRI, and OCR-KG publishes country IRIs. The mapping follows the shape and OCR-KG.
- PASS HermiT: ERA + VPA + vocabulary + output (without adminUnitL1) is consistent: 3 s
- PASS OWL 2 DL: the output and vocabulary add no profile violation: ERA + VPA alone: 32 violations; added: 0

**All checks pass.**
