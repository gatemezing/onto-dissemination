# Legal entity details for each organisation code

[`organisation-legal-entities.rq`](organisation-legal-entities.rq) answers, for every code of ERA's
Organisation Codes Register: its second code, the legal entity's name and acronym, its address, its VAT
number and national registration number, and when its record was last modified. It reads **OCR-KG**, ERA's public knowledge
graph of the register. There is one row per code: 5,706 rows on 18 December 2026, returned in about 2 s
as a 1 MB CSV file.

```sh
curl -s -H 'Accept: text/csv' -H 'Content-Type: application/sparql-query' \
  --data-binary @reference-codes/queries/organisation-legal-entities.rq \
  'https://graph.data.era.europa.eu/repositories/OCR-KG?infer=false' -o organisation-legal-entities.csv
```

To run it in the GraphDB workbench instead, choose the OCR-KG repository at
<https://graph.data.era.europa.eu/sparql>, paste the query, turn off inferred data, and download the
result as CSV.

## Columns

Fill counts as measured on 18 December 2026. The placeholders are text such as "To be provided" that the
register holds in place of a value.

| Column | OCR-KG | Codes with a value | Of which placeholders |
|---|---|---|---|
| `organisationCode` | `era:organisationCode` of the `era:Body` | 5,706 | — |
| `secondCode` | `era:alternativeCode`, the portal's "Second code" | 147 | — |
| `legalEntityName` | `foaf:name`, the portal's "Organisation Name" | 5,706 | — |
| `acronym` | `foaf:nick`, the portal's "Organisation Acronym" | 4,241 | 9 |
| `street`, `postCode`, `city` | `org:hasSite/org:siteAddress` → `locn:thoroughfare`, `locn:postCode`, `locn:postName` | 5,706, 5,706, 5,705 | 1,047 each |
| `countryCode`, `country` | `locn:adminUnitL1`, an EU country IRI, and its English `skos:prefLabel` | 5,706 | — |
| `address` | `locn:fullAddress`, the register's own composition, with its line breaks replaced by commas; it ends with the country | 5,706 | 1,046 |
| `vatNumber` | `gr:vatID` | 3,565 | 7 |
| `legalNumber` | `gr:legalNumber`, the national registration number | 5,706 | 1,231 |
| `lastModified` | `dcterms:modified`, in UTC; see below | 5,706 | — |

## Read with care

- **`lastModified` is when the record was last written, not when the organisation's details changed.**
  - No record is older than 13 August 2026.
  - Two bulk writes account for 5,600 of the 5,706 records: 2,061 between 14:14 and 14:46 UTC on 13 August
    2026, and 3,539 between 13:14 and 14:42 UTC on 18 December 2026.
  - The other 106 records are spread over 59 days, from 19 August to 18 December 2026.
  - So for nearly every code, the date only tells you when the record was last rewritten.
  - OCR-KG keeps no history of the organisation's details. The only other dated event is a revocation:
    `era:changeActivity/prov:atTime`, on 127 records.
  - The Reference Data Portal's workbook has no "last modified" column.
- **The VAT/tax number comes in two columns.** `vatNumber` is the VAT identifier: 2,666 of the 3,565
  start with a country prefix (`FR73412280737`). `legalNumber` is the national registration number,
  which in some countries is also the tax number: Spain's NIF `A06000871`, Finland's business ID
  `1003521-5`. The two are identical for 244 codes.
- **Placeholders are kept as published**, so a missing value stays visible as missing:
  - `legalNumber` (1,231): "Tobeprovided" (1,164), "notavailable" in three spellings (47), "-" (9),
    "N/A" or "NA" (9) and two "TOBEPROVIDED".
  - `vatNumber` (7): "n/a", "notavailable", "-" and "---".
  - `acronym` (9): "not available" (5), "---" (3) and "-".
  - Addresses: 1,046 hold "To be provided" for street, post code and city alike (the city sometimes in
    lower case). Code 4237 lacks only the street and post code, and 3878 only the city. Code `3ABB` has
    no city at all.
  - Filter these out downstream if you need clean values.
- **Several values in one field are joined with " | "**. No code has any today: every field is
  single-valued in OCR-KG. Note that the value itself can contain the separator: code 3768's street
  holds a " | " of its own. `tests/legal_entities_check.py` counts real multiple values in the graph
  rather than looking for the separator.
- **Rows are organisation codes only.** A second code appears in `secondCode`, on the row of the
  organisation that holds it, and has no row of its own, with one exception: 2179 is the second code of
  9AHR ("SŽ – Tovorni promet, d.o.o.") and also the organisation code of "Slovenske železnice - Tovorni
  promet, d.o.o.", so it appears in both places. Revoked codes are not included. To find an organisation
  by any of its codes, use the
  [reference-codes search](https://gatemezing.github.io/onto-dissemination/reference-codes/).

## Check

```sh
python3 reference-codes/tests/legal_entities_check.py
```

It runs the query against OCR-KG and checks that:
- there is one row per code, and the number of rows matches a separate count of the codes;
- each column is filled for exactly as many codes as hold the property;
- the addresses are on one line and the timestamps parse;
- every second code is 4 letters or digits;
- three spot checks hold, for SNCF Réseau (0087), VR-Yhtymä (0010) and the second code of 1181.

It then reports placeholders, multiple values, second codes that are also organisation codes, and the
days on which most records were last modified. It
needs only the Python standard library.

The query was also compared with the register query of the reference-codes page (`ORG_INDEX_QUERY` in
`era-reference-codes-core.js`): second code, name, acronym, street, post code, city, country, VAT and legal
number agree for all 5,706 codes.
