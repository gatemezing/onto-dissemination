# RU finder: freight, passenger or shunting for each organisation

`organisation-roles.csv` gives, for each organisation of `Active Accounts 04-12-2026 16-08-26.xlsx` (ERA's
organisation code register, 959 active accounts), whether it operates **freight**, **passenger** or **shunting**
services. An organisation can have several roles.

## Where the answer comes from

The answer comes from the strongest source found for the organisation (column `basis`):

1. **Safety certificate**: the railway undertaking's single safety certificate in force, from
   [ERADIS](https://eradis.era.europa.eu/safety_docs/scert/default.aspx). Directive (EU) 2016/798 and
   Implementing Regulation (EU) 2018/763 make the type of operations part of the certificate, per country:
   passengers, goods, shunting only, other. A railway undertaking may operate only what its certificate covers.
2. **Licence**: its licence in force, from [ERADIS](https://eradis.era.europa.eu/safety_docs/licences/default.aspx)
   (Directive 2012/34/EU): passenger, freight, traction only. A licence says nothing about shunting.
3. **OCR register (declared role)**: the roles the organisation declared in ERA's organisation code register
   ([OCR-KG](https://graph.data.era.europa.eu/repositories/OCR-KG)): RU-1/RU-2 passenger, RU-3/RU-4 freight,
   RU-7 shunting, RU-6 traction only. Self-declared, so the weakest source.

The other sources stay in their own columns, so disagreements are visible (`notes`).

`none found`: no certificate, licence or declared operating role (209). Freight, passenger and shunting are
left empty for them, not "No". By the roles they declared in OCR-KG: 118 are keepers, owners, ECMs or
manufacturers, 48 infrastructure managers, 5 are outside the EU and have no certificate or licence in ERADIS
(East Japan Railway, London North Eastern Railway, and three Swiss bodies: BLS Netz, Clerconnect, TRAVYS), and 38 others
(25 of them declare only the generic railway-undertaking role: branches, holdings, companies without a certificate or
licence in force).

## Result (6 December 2026)

| | organisations |
|---|---|
| answer from a safety certificate | 589 |
| answer from a licence only | 115 |
| answer from the OCR register only | 46 |
| none found | 209 |
| **Freight** | 602 |
| **Passenger** | 276 |
| **Shunting** | 15 |

Combinations: freight only 453, passenger only 129, freight and passenger 146, shunting only 12, freight and
shunting 2, all three 1; 7 hold a certificate for "other" operations only.

ERADIS publishes only certificates and licences in force: an organisation whose certificate expired is answered
from its licence or its declared roles, or not at all.

## How organisations are matched to ERADIS

ERADIS does not carry ERA's organisation codes, so each organisation is matched, in this order, by:

- **VAT number**: OCR-KG (`gr:vatID`) against the VAT number on the certificate or licence;
- **national registration number**: OCR-KG (`gr:legalNumber`) against the certificate or licence, same country;
- **name**, with the legal form removed (GmbH, s.r.o., sp. z o.o., S.A., ...), in a compatible country;
- **similar name**: fuzzy score of at least 93; the 24 candidates between 82 and 93 were reviewed by hand, and the
  decisions are in `scripts/overrides.csv` (3 accepted; plus 3 identifier matches rejected).

Two guards against shared identifiers: a certificate whose holder is another organisation of the list goes to that
organisation only (sister companies), and a VAT match with an unrelated name is dropped when the registration numbers
differ (a German VAT group: LoConnect GmbH and STRABAG Rail Transportation GmbH share a VAT number). A match whose
ERADIS name differs from the organisation's name is explained in `notes`, e.g. `in ERADIS as "evb Logistik GmbH"
(same VAT and registration number)` for a renamed company.

## Columns

| Column | Content |
|---|---|
| `code`, `code_type`, `alternative_code` | the organisation code (or RICS code) from the register |
| `organisation_name`, `acronym`, `country` | from the register |
| `freight`, `passenger`, `shunting` | Yes / No, from the source in `basis`; empty when nothing was found |
| `roles` | the same as one list, e.g. `Freight;Passenger` |
| `basis` | safety certificate, licence, OCR register (declared role), or none found |
| `other_operations` | `Other` (certificate) or `Traction only` (licence), when present |
| `safety_certificate_operations` | the certificate's types of operation per country, as ERADIS lists them |
| `safety_certificates` | European identification numbers of the certificates |
| `licence_services`, `licences` | the licence's types of service; issuing country and licence number |
| `ocr_declared_roles` | RU-1 ... RU-7 roles declared in the register |
| `matched_by` | VAT, registration number, name, similar name (score), name (reviewed) |
| `eradis_names` | the holder names in ERADIS |
| `notes` | disagreements between sources, identifier matches to check |

## Personal data

- The e-mail column of the export is not copied: some addresses are personal. The export itself is not in the
  repository (`.gitignore`); put it in this folder to rebuild.
- One organisation is registered under a person's own name (a sole trader: an academic title and no legal form, the
  rule of the ESWC paper's evidence). Its row is kept for the counts, but its name, code, acronym and document
  numbers are withheld (`natural person (withheld)`).
- `eradis_details.py` reads the certificate and licence pages, which carry contact persons, phones and e-mails; it
  keeps only the holder's name, VAT and registration numbers and the types of operation. The downloaded data stays
  in `.cache/`, which is not committed.

## Rebuild

```sh
mkdir -p .cache
python3 scripts/eradis_scert.py .cache 2          # single safety certificates in force  -> .cache/scert-2.json
python3 scripts/eradis_licences.py .cache         # licences in force                    -> .cache/licences.json
python3 scripts/eradis_details.py .cache          # VAT and registration numbers only    -> .cache/details.jsonl
curl -s -H 'Accept: text/csv' --data-urlencode query@scripts/ocr-kg.rq \
  https://graph.data.era.europa.eu/repositories/OCR-KG > .cache/ocr-kg.csv
python3 scripts/build_roles.py "Active Accounts 04-12-2026 16-08-26.xlsx" .cache organisation-roles.csv --review review.csv
```

## Related: how many RUs, and the Scandinavian–Mediterranean corridor

`queries/` answers two related questions from the same sources (6 December 2026). Europe has 2,306 railway
undertakings declared in the organisation code register, but 1,124 holders of a safety certificate in force. The
graph cannot say which RUs run on the Scandinavian–Mediterranean corridor: RINF tags its tracks but names no RU.
551 certificate holders cover at least one of its countries. See [`queries/README.md`](queries/README.md).
