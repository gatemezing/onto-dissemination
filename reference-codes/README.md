# Organisation and location codes — `<era-reference-codes>`

ERA's reference data for the Telematics TSI, as one element you can drop into any web page:

- **Organisation codes.** Search by name, acronym, code, second code or revoked code, then filter by
  country or domain of activity. Download the whole register as Excel, in the layout of the Reference
  Data Portal ([teleref.era.europa.eu](https://teleref.era.europa.eu/)).
- **Primary location codes.** Search by name or code, then filter by country or by what is in force on
  a date. Each location shows the portal's fields, and the results download as Excel.

Everything is read live from ERA's public knowledge graphs on `graph.data.era.europa.eu`:
**OCR-KG** for the organisation codes, and **rinf-plus** (RINF) for the primary location codes. There
is no server of its own and no build step: the visitor's browser sends the SPARQL.

Published at <https://gatemezing.github.io/onto-dissemination/reference-codes/>.

## Put it in a page

```html
<script type="module" src="https://gatemezing.github.io/onto-dissemination/reference-codes/era-reference-codes.js"></script>
<era-reference-codes></era-reference-codes>
```

It is a standard custom element. Its markup and styles live in its shadow DOM, so it neither inherits
nor overrides the host page's CSS. It sizes itself to its container, not to the window, so it fits a
sidebar as well as a full page. Where a site does not allow scripts from elsewhere, frame the
standalone page instead: `…/reference-codes/?embed=1`, which also takes `&theme=dark`, `&tab=plc`
and `&header=1`.

| Attribute | Values | Effect |
|---|---|---|
| `tab` | `org` (default), `plc` | which tab opens first |
| `theme` | `light` (default), `dark`, `auto` | `auto` follows the system setting |
| `sync-url` | present or not | keeps the open record in the address (`#org=0087`, `#plc=AT01001`) for bookmarks and links; off by default, so the host's address is left alone |
| `no-header` | present or not | hides the element's own title |
| `page-size` | number, default 50 | results shown before "Show more" |
| `ocr-endpoint`, `rinf-endpoint` | SPARQL endpoint URL | another copy of OCR-KG or RINF, a test server for instance |

**Styling.** These CSS custom properties can be set on the element: `--erc-font`, `--erc-mono`,
`--erc-accent` (titles, codes, main button), `--erc-accent-2` (links, focus, hover), `--erc-bg`,
`--erc-surface`, `--erc-border`, `--erc-text`, `--erc-muted`, `--erc-mark`, `--erc-radius`,
`--erc-list-height` and `--erc-detail-height`. The frame, header and footer are exposed as `::part()`.

**Event.** `erc-select` bubbles out of the element when a record is opened, with
`event.detail = {kind: 'organisation' | 'location', code, name}`.

**Live examples:** [usage.html](https://gatemezing.github.io/onto-dissemination/reference-codes/usage.html).
Each example runs on the page, and the code beside it is exactly what runs:
1. the plain embed;
2. a code picker that fills a form field from the event;
3. your own font and colours, light or dark;
4. a narrow sidebar;
5. links to a record;
6. the data without the interface (infrastructure managers by country, as Excel);
7. a frame.

Elements on one page share their reads, so the register is fetched once however many there are.

**Files.**
- `era-reference-codes.js` — the element.
- `era-reference-codes-core.js` — the queries, the records, the search and the Excel writer. It has
  no DOM and no dependencies, so it can be reused without the element.
- `index.html` — the standalone page, with this guide.
- `usage.html` — the live examples.
- `queries/` — SPARQL to run on its own: the legal entity details of every organisation code (second
  code, name, acronym, address, VAT and registration number, last modified), with what each column means.

## How it behaves

- **Organisations.** The register (5,666 codes) is loaded once, in about 2 s, and searched in the
  browser.
  - Accents and case do not matter, and German spellings work: "oebb" finds ÖBB, "koeln" finds Köln.
  - An exact code ranks first, then names and acronyms that start with the query, then names whose
    words start with it. Among equals, the tighter match comes first.
  - A revoked code finds the organisation that held it.
- **Primary locations.** The location index (48,855 codes, about 14 s) is loaded the first time that
  tab opens. A complete code typed and entered opens at once, without waiting for it. A location's
  full record is read live when it is opened.
- **Cross-links.**
  - An organisation lists the primary locations RINF says it manages.
  - "Show all" filters the location tab to them.
  - A location's company opens in the organisation tab.
- **Keyboard.** ↓ moves from the search box into the results; ↑/↓, Home and End move through them;
  Enter opens; Esc returns to the search box. On a narrow container the detail replaces the list,
  with a "← Results" button.

## Where each field comes from

**Organisation codes** (OCR-KG, compared code by code with the portal's workbook on 2026-11-29)

| Portal column | OCR-KG | Agreement |
|---|---|---|
| Organisation Name | `foaf:name` | 5,666 / 5,666 identical |
| Organisation Acronym | `foaf:nick` | identical |
| Code / Second code | `era:organisationCode` / `era:alternativeCode` | identical |
| Code details | — | **not in OCR-KG**; it can't be derived either (a 4-digit code is not reliably a RICS code: 2,022 mismatches) |
| Allocation date | `dcterms:issued` | 5,665 identical; one `0001-01-01` placeholder is left empty |
| Address / Zipcode / City | `org:hasSite/org:siteAddress` → `locn:thoroughfare`, `locn:postCode`, `locn:postName` | identical |
| Country | `locn:adminUnitL1`, labelled from OCR-KG's country scheme | — |
| Email / Phone | — | **not in OCR-KG** |
| Website | `foaf:homepage/foaf:page` | normalised in OCR-KG (`www.x.al` → `http://www.x.al/`); missing where the portal holds "To be provided" |
| Revoked Codes | `era:changeActivity/era:revokedCode`, dated by `prov:atTime` | OCR-KG keeps **one revocation per organisation**: 111 of the workbook's 230 revoked codes, all dated alike; `----` placeholders are dropped |
| Domains of Activity | `era:OrganisationRole` (`era:roleOf`, `era:hasOrganisationRole`), labelled `skos:prefLabel` | differ for 916 organisations: wording ("National safety authority" against "National Safety Authority (NSA)") and some roles present on one side only. 13 role concepts have **two English `skos:prefLabel`s** in OCR-KG's `graph/skos` ("Infrastructure Manager" and "Infrastructure Manager (IM)"), which SKOS does not allow; the element uses the portal's wording of the two, so a label never changes between reads |
| *(added)* VAT number, Legal number, IRI | `gr:vatID`, `gr:legalNumber`, the body's IRI | not in the portal |

The Excel keeps the portal's sheet names (`DD-MM-YYYY__OrganisationCodes`, `RevokedCodes`) and its
15 columns in their order, so a sheet read by position keeps working. Columns OCR-KG lacks are left
empty, and the extra columns come after the 15. An **About** sheet records the source, the time of
retrieval, the gaps above and the SPARQL used. Dates are real Excel dates, the header row is frozen
and filtered, and the file is compressed (730 KB, against the portal's 790 KB).

**Primary location codes** (rinf-plus)

| Portal field | RINF |
|---|---|
| Country | `era:inCountry`; else the code's ISO prefix; else the country of the sections in the code's dataset graph (17 "EU…" codes) |
| Primary Location Code | `era:primaryLocationCode` |
| Start / End Validity | `era:validity` → `time:hasBeginning` / `time:hasEnd` (earliest beginning, latest end; each window is shown when there are several) |
| Company Name | `era:infrastructureManager` → organisation code → name from OCR-KG |
| Location Name | `era:primaryLocationName` (English first). Else the `rdfs:label` without the code. Else, for the 24,796 codes RINF names nowhere (most of DB InfraGO's), the `era:opName` of an operational point that points to the code, shown as such ("Location Name Source" in the Excel) |
| Location Name ASCII | derived here: accents dropped, special letters spelt out (ß → ss, Ł → L) |
| NUTS Code | `era:inNUTS3` |
| Container Handling, Handover Point, Freight Possible, Passenger Possible flags | `era:containerHandlingFlag`, `era:handoverPointFlag`, `era:freightFlag`, `era:passengerFlag` |
| Longitude, Latitude | `era:netReference/geo:hasGeometry/geo:asWKT`, else `geo:hasGeometry` (a `POINT` preferred) |
| Freight / Passenger Start and End Validity, FreeText, Add User, Add Date | **not in RINF** |
| *(added)* Company Code, Operational Points, Dataset, IRI | organisation code, `era:uopid` of the points with `era:primaryLocation`, named graph, resource IRIs |

The location Excel is limited to 2,000 results. For whole countries on a validity date, use the
[Primary Locations extractor](https://gatemezing.github.io/onto-dissemination/plc-extraction.html).

## Measured (2026-11-29)

| Query | Time | Size |
|---|---|---|
| Organisation register, one query, CSV | 2.0 s | 1.2 MB |
| Role and country labels | 1.0 s | — |
| Primary-location index, CSV | 14 s | 2.8 MB, 510 KB compressed |
| One location's record | 0.1 s | — |
| Primary locations of an organisation (SNCF Réseau, 8,036 codes) | 0.3–0.6 s | — |

The endpoint has gone silent for minutes at times. Every query has a time limit (60–180 s) after
which the page says so and offers to try again, rather than waiting for ever.

## Tests

```sh
npm install --no-save sparqljs@3.7.3 && node --test reference-codes/tests/core.test.mjs   # 13 tests, offline
python3 reference-codes/tests/live_check.py                                               # 42 checks, live, in Chromium
python3 reference-codes/tests/legal_entities_check.py                                     # 24 checks of queries/, live
```

The unit tests:
- parse every query and check that nothing but a code reaches one;
- read SPARQL CSV;
- check placeholders, search ranking, accents and German spellings, ASCII names and the validity rule;
- unzip both workbooks, checking every CRC, the portal's columns, dates, booleans and escaping.

The live check compares the page with independent SPARQL counts: every organisation code, every
revocation, every primary-location code, and SNCF Réseau's 8,036 locations. It also covers:
- the portal's sheets and columns in the downloaded Excel;
- search for codes, names, accents, German spellings and revoked codes;
- the cross-links, the keyboard and the shareable addresses;
- a labels query that always fails, which the Excel then records;
- the element inside a foreign page: its own accent colour, dark theme, a 420-pixel column, the event,
  the address left alone, and no horizontal scroll.
