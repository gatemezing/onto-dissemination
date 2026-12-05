# ERADIS-KG query set

The SPARQL behind [era-eradis-explorer.html](../scripts/assets/era-eradis-explorer.html)
(deployed as `/eradis.html`). It searches two ERADIS registers, each laid out
like its ERADIS form, and links them to each other:

- the **EC declarations** of verification, conformity and suitability for use
  (`era:ECDeclaration`);
- the **NoBo certificates** they rest on (`era:CertificationLevelDocument`).
  `eradis.html#certificates` opens this register directly.

Endpoint: `https://graph.dev.data.test-era.europa.eu/repositories/ERADIS-KG`
(development server, open for anonymous reads; the production repository asks
for a login). Legal acts: `https://graph.dev.data.test-era.europa.eu/repositories/era-lex`.

| File | Runs against | What it does |
|---|---|---|
| `ecd-search.rq` | ERADIS-KG | one search from the form, with the field → property mapping in its header |
| `ecd-detail.rq` | ERADIS-KG | the full record of one declaration: versions, certificates, restrictions, derogations, signatories, technical file, published files |
| `cld-search.rq` | ERADIS-KG | one search from the certificate form, with the field → property mapping in its header |
| `cld-detail.rq` | ERADIS-KG | the full record of one certificate: versions, object of assessment, statements, conditions of use, published files, citing declarations |
| `snapshot-declarations.rq` | ERADIS-KG | snapshot part 1: one row per published declaration |
| `snapshot-links.rq` | ERADIS-KG | snapshot part 2: notified bodies, constituents, TSIs, directives, certificates |
| `snapshot-organisations.rq` | ERADIS-KG | snapshot part 3: organisation name, country, registration/VAT, NANDO code (declarations and certificates) |
| `snapshot-organisation-ids.rq` | ERADIS-KG | what links an organisation to OCR: all its names, the organisation code where ERADIS records one, its registration/VAT numbers |
| `ocr-bodies.rq` | OCR-KG (production) | every body of the Organisation Codes Register: code, name, acronym, country, VAT and registration numbers, revoked codes — to give organisations their [OCR code](#organisation-codes-from-ocr) |
| `snapshot-references.rq` | ERADIS-KG | snapshot part 4: the TSIs and directives declarations cite |
| `snapshot-versions.rq` | ERADIS-KG | snapshot part 5: versions per document |
| `snapshot-certificates.rq` | ERADIS-KG | certificate snapshot: one row per current certificate |
| `snapshot-certificate-links.rq` | ERADIS-KG | certificate snapshot: manufacturers, modules, recorded subsystem, the acts cited (four ways), constituents, earlier numbers, restrictions |
| `snapshot-certificate-versions.rq` | ERADIS-KG | certificate snapshot: every earlier version → its current version |
| `snapshot-lex.rq` | era-lex | ELI, English title, in-force status and `eli:changes` of every act cited |
| `snapshot-lex-ic.rq` | era-lex | name and TSI section of every interoperability constituent certificates cite |

`python3 scripts/build-eradis-snapshot.py` runs the snapshot queries (about a
minute), links the organisations to their [OCR code](#organisation-codes-from-ocr)
where that is beyond doubt, and writes two files:

- `scripts/assets/era-eradis-snapshot.json.gz`: 22,256 declarations plus the
  shared organisation, TSI and directive tables (~1.6 MB);
- `scripts/assets/era-eradis-certificates.json.gz`: 43,615 certificates and
  the 230 constituents they name (~3.3 MB), loaded only when the certificate
  tab is opened.

## Live and snapshot

The dev endpoint is open for anonymous reads and answers a page on any origin
(it returns the request's `Origin` in `Access-Control-Allow-Origin`; measured
2026-11-19 and 2026-12-05). It was not always so: until October 2026 it sent no CORS headers,
and from 2026-10-12 it asked for a login. The page therefore searches a
snapshot built by the same queries, generates the **same search as SPARQL**
for every submission, and runs it live on request: "Run live on ERADIS-KG"
sends it, and the full record of a declaration or certificate is always read
live. "Open in GraphDB workbench" opens the query pre-filled in the workbench
(`/sparql?repositoryId=ERADIS-KG&query=…`). When the endpoint fails, the page
says why and the snapshot still works.

"Run live" returns every match. It sends the match alone (bare URIs), then the
displayed fields for 1,000 documents at a time, 6 in flight, as TSV. Each
field is its own UNION branch, so multi-valued fields never multiply before
the GROUP BY - the cross product that made a single query take 88 s for 500
certificates. Organisation names are resolved through the snapshot's
organisation table, because some organisations carry several `foaf:name` or
NANDO codes; constituent names through its constituent table (they are in
era-lex, not ERADIS-KG). The snapshot holds **no signatory names** (personal
data) and no contact details, so the two signatory fields only work live.

**Checked 2026-12-05**, after ERA reloaded ERADIS-KG a second time (below): 8
declaration searches and 6 certificate searches return the same documents live
and from the snapshot, and the same values field by field - all 22,256
declarations (live in ~6 s) and all 43,615 certificates (~13 s) included. Live
rows leave out what the page takes from the snapshot or the full record: a
declaration's versions, certificates and full description, a certificate's
earlier numbers and citations.

**Every rebuild compares itself with the snapshot it replaces.**
`build-eradis-snapshot.py` warns about any field that lost more than a tenth of
its records (ERA reloads ERADIS-KG without notice, and a renamed property
empties a field without any error), and about an applicant/representative swap
(below).

## The reload found on 2026-12-05

Between 19 November and 5 December 2026 ERA reloaded ERADIS-KG again (13.2
million statements; the server also holds an `ERADIS-KG-Frozen` repository,
"frozen on 2026-11-09", which asks for a login). Declarations and certificates
kept their URIs and their counts (22,256 and 43,615), and every field the
explorer shows kept its values once the queries followed three changes:

- **Declaration → certificates**: `dct:requires` → an `era:CABEvidence` set
  (`…/ecd/cld-evidence/N`) → `rdfs:member`. `dct:relation` now leads only to the
  declaration's own files. The queries accept both.
- **A certificate's validity window**: `vpa:valid`, no longer `dct:valid` (the
  same `time:ProperInterval`). The queries accept both. Declarations now carry a
  `dct:valid` window of their own, which the explorer does not use.
- **The applicant and the authorised representative traded places.** A
  declaration with an authorised representative now records the representative
  as `dct:creator`, and the applicant as its `dct:contributor` in the `Applicant`
  role (declarations of verification) or the `Manufacturer` role (of conformity,
  of suitability for use). Without a representative, `dct:creator` is still the
  applicant. Each declaration has one `dct:creator` and at most one such
  contributor. Nothing in the graph's structure says which is which, so the rule
  was checked against the public ERADIS pages: on 25 declarations with two
  organisations (22 sampled at random), the old rule never matched ERADIS better,
  and wherever the two names can be told apart the ERADIS applicant is the
  contributor (e.g. id=39685, 41005, 49110). A few pages (39095, 46403) show no
  representative although the graph records a second organisation; the explorer
  shows it. With the new rule all 22,256 applicants and 22,201 representatives
  are the organisations of 19 November. The other 55 declarations used to name
  the applicant a second time as its own representative and now name it once.

Two changes need no code: module G is no longer cited by any certificate, and
one organisation lost its NANDO code.

**A check for the next swap.** The Document ID embeds the applicant's national
registration number. Where only one of the two organisations records that
number, it is the applicant on 93 declarations and the representative on 39:
the same 93/39 as on 19 November under the old rule, and 4/64 had the old rule
been kept on the new data. The build prints these two counts and warns when the
representative has more.

**A gap, before and after the reload**: some declarations name one organisation
where ERADIS shows two. ERADIS page 5845 gives STRABAG Infrastructure & Safety
Solutions as applicant and CRRC Zhuzhou as representative; ERADIS-KG has only
CRRC Zhuzhou, as `dct:creator`, and the explorer shows it as the applicant.

## Organisation codes from OCR

Under the applicant and the authorised representative of a declaration, and the
applicant of a certificate, the explorer shows the organisation's current code in
ERA's Organisation Codes Register, **OCR 0080** for instance. The code links to the
organisation's record in the [Organisation and location codes](../reference-codes/)
page (`reference-codes/#org=0080`), and its tooltip says why the two were linked.
The organisation pickers show the code too, and find an organisation by it. The CSV
gains `applicant_ocr_code` and `authorised_representative_ocr_code`.

ERADIS-KG and OCR-KG give the same company different IRIs, and neither links to the
other. So the link is made from evidence when the snapshot is built
([scripts/eradis_ocr_match.py](../scripts/eradis_ocr_match.py)). A code is shown
only when all of the following hold. Otherwise none is shown: never a guess.

1. **Evidence.** There are two kinds:
   - ERADIS-KG records the code on the organisation (`era:organisationCode`,
     79 organisations), and OCR-KG holds it. Either it is a body's code, or it is a
     code revoked from exactly one body, and then that body's current code is shown.
   - A national registration or VAT number (`gr:legalNumber`, `gr:vatID`) is the
     number of exactly **one** OCR body. Numbers are compared without spaces,
     punctuation or VAT country prefix, and must have at least six characters, five
     of them digits. A number two OCR codes share links neither (5 organisations,
     e.g. AB LTG Infra).
2. **Current code.** OCR-KG keeps one revocation per body. Some bodies have revoked
   their own code: 6 keep it as their `era:organisationCode`, e.g. P0EL, Siemens
   Mobility GmbH. Others record a revocation as `----` without saying which code went
   (7 bodies, among them ÖBB-Personenverkehr AG, 1181). Neither kind is linked.
3. **Same country.** The organisation's site country in ERADIS is the body's address
   country in OCR. 101 organisations have no country in ERADIS.
4. **The names agree.** Every name the ERADIS organisation carries (22 carry
   several) is tried, against both the OCR name and the OCR acronym. Legal forms and
   an ERADIS site in brackets are dropped first. Then either one name's words
   contain the other's, or the two share a distinctive word, one that is not a
   generic railway, business or country word in one of the main EU languages.
5. **One answer.** All the evidence that passes 2 to 4 names the same code.

The name test is needed: a shared number is not always the same company. German
register numbers, for one, are unique only per court. On 2026-12-05 the name test
rejected 30 candidates:

- shared numbers of plainly different companies: Bustec Infosysteme and voestalpine
  Track Solutions Königsborn; France Rail Industry and Saarstahl Rail; Locher Philip
  and FBT Fahrzeug- und Maschinenbau;
- an OCR body named only "railways" that holds INTERSYS's number (INTERSYS gets its
  own code, G8OD, which ERADIS records);
- companies renamed since, where both registers hold the same company under two
  names: 20 DB Netz AG sites (now DB InfraGO, 0080), Kelox (now Satys) and LOTOS
  Kolej (now ORLEN Kolej). These get no code: rather none than a doubtful one.

**Figures** (ERADIS-KG and OCR-KG on 2026-12-05):

| | Linked | Of | Documents covered |
|---|---|---|---|
| All organisations of the snapshot | **232** | 3,581 | |
| Applicants of declarations | 155 | 874 | 3,348 of 21,716 declarations |
| Authorised representatives | 12 | 137 | 65 of 1,435 declarations |
| Applicants of certificates | 165 | 2,259 | 7,934 of 43,615 certificates |

The 232 links rest on three kinds of evidence:

- 72 on a code that ERADIS records;
- 3 on an earlier code that OCR has revoked from the body (e.g. Bayerische
  Regiobahn: ERADIS records QEQM, the current code is 5255);
- 157 on a shared number.

ÖBB-Produktion GmbH is linked by its number (5313), even though the code ERADIS
records for it, LXQE, is unknown to OCR.

The other organisations get no code:

- 3,299 have no evidence: ERADIS records neither a code nor a number for 2,748
  of them, and OCR knows none of the others' codes or numbers;
- 8 have a code or a number but no country;
- 30 fail the name test;
- 7 have no current code;
- 5 have a number shared by several OCR bodies.

**Checks** made with data the rule does not use:

- Where an organisation has both a recorded code and a shared number that pass the
  rule, the two name the same body in 15 of 15 cases.
- The address city agrees for 183 links. The other 49 are sites of the company
  (DB Energie in München against Frankfurt, Siemens Mobility sites), spellings
  (Bruxelles/Brussels, Warszawa/Warsaw) or another registered office.
- Two random samples of 15 links were compared side by side: names, countries,
  cities and numbers. All 30 are the same company.

The builder prints the figures (`OCR codes: … of … organisations`). It warns when
OCR-KG returns fewer than 5,000 codes, or when far fewer organisations are linked
than in the snapshot being replaced. Live results show the code for the
organisations the snapshot knows, matched by URI key. OCR-KG is read on production
(`https://graph.data.era.europa.eu/repositories/OCR-KG`, anonymous, 5,678 codes):
the dev copy holds only 152. The tests are
`python3 scripts/tests/eradis_ocr_match_test.py` (the rule, and the shipped
snapshot) and `python3 scripts/tests/eradis_ocr_check.py` (the page, in a browser).

## Scope

- **Published declarations only**: `GRAPH <http://data.europa.eu/949/graph/eradis>`.
  `…/eradis/ec-declaration/draft/graph` holds 979 unpublished submissions.
  `…/eradis/ec-declaration/confidential/graph` holds 5,844
  `era:ConfidentialInformation` documents (`…/ecd/confidential/N`); no
  declaration links to them, and nothing here reads that graph.
- **Current version of each document**: `FILTER NOT EXISTS { ?d dct:isReplacedBy ?newer }`.
  Every amendment is a new resource sharing `dct:identifier`.
- **Published states**: in force, amended, revoked and suspended. Rejected
  declarations (9,841 current versions) are not part of the public register.
- **Organisation data lives in a separate graph**
  (`…/eradis/organisation/graph`). Pinning the whole query to the declaration
  graph silently returns no names and no countries. Only the declaration triple
  is pinned.

## Mapping the ERADIS form onto the graph

| Form field | ERADIS-KG |
|---|---|
| Document ID number | `dct:identifier` (`CC/registration/year/sequence`) |
| Applicant | the `dct:contributor` in the `Applicant` or `Manufacturer` role when the declaration has one, otherwise `dct:creator`; → `era:roleOf` (`dct:creator` before December 2026) |
| Applicant country | `org:hasSite/org:siteAddress/locn:adminUnitL1` of that organisation |
| Applicant national registration no. | embedded in the Document ID (zero-padded); `gr:legalNumber`/`gr:vatID` is recorded for only 383 of 903 applicants |
| Authorised representative | `dct:creator`, when the applicant is a `dct:contributor`; checked against ERADIS pages 39685, 41005 and 49110 (before December 2026: the `dct:contributor` in the `Manufacturer` role, checked against 13438 and 15513) |
| Type of subsystem | **not recorded on declarations**, derived as described below |
| Certificate of conformity ID | `dct:requires/rdfs:member` (`dct:relation/rdfs:member` before December 2026) → an `era:CertificationLevelDocument`, `dct:identifier`. Not `rdfs:label`, which most certificates lack. |
| To EC Directives / To TSIs | `dct:source` / `eli:id_local` |
| Signatories | `prov:wasAttributedTo` → `foaf:givenName` / `foaf:familyName`, leaving out the ERADIS account that submitted the declaration (see below) |
| Restrictions recorded | `vpa:checkedCompliance/vpa:withRestriction` → `era:nonCodedRestrictions` (directly `vpa:withRestriction` before the reload) |
| Date of issue | `dct:issued` (`xsd:date`) |

**Signatories and accounts.** Since the November 2026 reload every published
declaration is also attributed to the ERADIS account that submitted it
(`…/person/eradis-user/N`, 1,343 people, with `foaf:accountName`, `foaf:mbox`
and often `foaf:phone`). The signatories are separate resources
(`…/person/sig/…`, on 16,900 declarations), and only 3,854 of those carry the
submitter's name. The signatory search and the full record therefore leave out
any person with a `foaf:accountName`.

## "Type of subsystem" of a declaration, derived through era-lex

ERADIS shows the subsystem on its pages ("Control command and signalling"), but
ERADIS-KG records none for declarations. The explorer derives it from the TSIs a
declaration cites (`eli:id_local`), resolving each act in **era-lex**:

1. **Find the ELI.** ERADIS-KG names acts `…/949/legislation/requirements/reg_impl-2019-776`.
   For 15 of the 71 acts it records an `owl:sameAs` ELI; the rest are built from
   the key. The key's type is not always right: `dir-402-2013` is Implementing
   Regulation 402/2013, and `dir-2015-1136` is Implementing Regulation 2015/1136.
   All 71 resolve.
2. **Pick the right one of a numbered pair.** 2006/66, 2007/153, 2009/107, 2010/79
   and 2012/88 exist in era-lex only as `…/dec/YYYY/N(1)/oj` and `(2)/oj`.
   The `(2)` is an EEA Joint Committee decision (`eli:based_on` treaty/EEA),
   so the `(1)` is used. ERADIS-KG's `owl:sameAs` points at the unsuffixed URI,
   which does not exist in era-lex.
3. **Base TSI: read the subsystem from its title.** The English title is on
   `eli:is_realized_by` → the ENG expression → `eli:title`. The titles contain
   non-breaking spaces, which are normalised before matching.
4. **Amending or correcting act: follow `eli:changes`.** The act takes the
   subsystem of the acts it changes, when they all belong to one subsystem.
   - 2012/696 → 2012/88 → CCS;
   - 2019/774 → 1304/2014 → rolling stock;
   - 2020/420 (a German-language correction of 2016/919) → CCS.

   An act that amends several subsystems gets none (2019/776, 2020/387,
   2023/1694, 2018/868). When the acts changed are not TSIs, the act's own title
   decides: 2012/757 is the OPE TSI and also amends Decision 2007/756.
5. **Map onto Directive (EU) 2016/797 Annex II.** The locomotive, wagon and noise
   TSIs are all rolling stock. The PRM and tunnel-safety TSIs span several
   subsystems and name none; they stay searchable through "To TSIs".

Result (2026-11-19): 16,954 declarations with one subsystem, 1,073 with
several (mostly whole-train declarations of verification citing both
rolling-stock and CCS on-board TSIs), and 4,229 with none.

## NoBo certificates (`era:CertificationLevelDocument`)

The certificate form follows the ERADIS certificate page: general information,
TSIs and constituents, applicant, manufacturer, NoBo, dates. The field mapping
is in the header of `cld-search.rq`.

ERA reloaded the certificates in November 2026, and their model changed:

- **URIs**: `…/evidence/cld/N`, no longer `…/evidence/cld/cld-NoBoCert/N`. The
  number `N` is the same certificate (checked on 40 samples), and is still the
  ERADIS page id.
- **Subsystem is recorded**: `dct:subject` → `concepts/subsystems/…`
  (42,496 certificates), in a finer scheme than Annex II: on-board and
  trackside CCS, freight wagons and locomotives/passenger stock. The explorer
  maps it onto the Annex II subsystems; a certificate can record several (PRM
  certificates name infrastructure and rolling stock). It is no longer derived.
- **Acts are no longer `eli:id_local`.** A certificate cites an act four ways,
  and the explorer reduces each to the act's year and number:
  - the TSI part checked: `vpa:checkedCompliance/vpa:checkedRequirement` →
    `…/requirements/reg/2013/321/WAG`, or a consolidated version
    `…/reg/2014/1302/2019-06-16/LOCPAS` (42,496 certificates);
  - `dct:source` → `…/requirements/dir/2016/797`, the directive, and on some
    certificates TSI regulations too (`reg/2014/1304`, `reg_impl/2023/1694`);
  - `dct:references` → `…/celex/32019R0776`, the amending acts (25,197);
  - **a note**, when the act is not in era-lex: `skos:note "Legislation
    reference not in era-lex: '2008/57/EC' (32008L0057)"` (12,398
    certificates). Directive 2008/57/EC (7,539 certificates), 2019/774 and
    Directive 2020/700 are only recorded this way, so the explorer reads the
    CELEX number out of the note.

  Every certificate keeps the TSIs it had before the reload; 10,048 gain one,
  the TSI of the constituent they name. 2025/675 and 2025/2064 are cited but
  not in era-lex.
- **Constituents are TSI subdivisions**: `dct:subject` →
  `…/requirements/reg/2013/321/WAG/3`. ERADIS-KG has no name for it; era-lex
  does (`eli:title "Wheel"`, `eli:number "5.3.3"`), and all 230 cited resolve.
  Where the loader could not place a constituent in a TSI it left a blank node
  with `eli:title` (885 certificates). 10,119 certificates name a constituent.
- **Restrictions**: `vpa:checkedCompliance/vpa:withRestriction/era:nonCodedRestrictions`
  (24,605 certificates; `rdfs:comment` before).
- **Numbers**: ~1,600 certificates now carry two or three spellings in
  `dct:identifier` - the number as typed (`N°3017/6/SD/…`, `1960_1_SB_…`,
  three numbers run together) plus a cleaned copy. The explorer shows one: a
  spelling that contains another whole goes, then plain ASCII without spaces,
  the NoBo/type/module/year structure, most slashes, shortest. All spellings
  stay searchable.
- **Published files**: `era:hasDocumentFile/era:documentUrl` (the certificate
  PDF on ERADIS), shown in the full record.
- 7 current certificates have no number and 50 no version number; 8,581
  record version 0.

Unchanged rules:

- **Scope.** The current version of each certificate in `graph/eradis`
  (43,615). Only unpublished drafts are dropped, i.e. certificates whose only
  state is "draft". 297 certificates are "submitted".
- **Validity is derived.** The recorded state is no guide: on 2026-12-05,
  17,338 of the 41,101 current certificates recorded as "inForce" were past the
  end of their validity window (before the November reload, 42,088 said
  "amended"). The explorer uses withdrawn and suspended as recorded, and
  otherwise the validity window (`vpa:valid`, `dct:valid` before December 2026;
  `time:hasBeginning` / `time:hasEnd`) against today's date. On 2026-12-05 this
  gives 24,259 valid today, 17,983 expired, 713 suspended, 656 withdrawn and 4
  not yet valid. The SPARQL computes the same
  value with `NOW()`.
- **Dates of issue.** Each certificate records one `dct:issued` since the
  reload (1,631 recorded several before, sometimes the validity end). The
  explorer still picks the latest that is neither the validity end nor in the
  future, and the date filter matches any recorded date.
- **Versions and citations.** 1,785 of 34,102 declaration → certificate links
  point at an older version of the certificate. The replacement chains are not
  always closed, so a citation counts for every current certificate whose
  `dct:replaces*` chain reaches the cited version, exactly as in the SPARQL;
  1,725 citations reach two current certificates. 17,112 certificates are cited
  by at least one published declaration. The two registers link both ways.
- **Modules.** `dct:conformsTo` also points at Decision 2010/713 (the modules
  decision itself) on 4,844 certificates; it is not offered as a module.

## Data observations

- `dct:type` (ECDoV / ECDoC / ECDoSU) and the `evidence-document-states`
  concepts carry `skos:prefLabel`s since the reload ("EC declarations of
  verification of subsystems", "In force"); the explorer keeps its own shorter
  labels.
- Two acts certificates cite, 2025/675 and 2025/2064, are not in era-lex, so
  they have no title.
- Country codes: one applicant address uses `…/country/BH`, which is not an
  ISO 3166 alpha-3 code.
