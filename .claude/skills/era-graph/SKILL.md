---
name: era-graph
description: Query the ERA (European Union Agency for Railways) knowledge graph correctly and fast — RINF infrastructure data and the Organisation Codes Register. Use when writing SPARQL against graph.data.era.europa.eu, building on the ERA ontology, or working on the era-*.html tools in this repo, or reading or comparing ERA's SHACL shapes (PROD and UAT). Covers the publisher modelling differences that silently return zero rows, the validity rules that silently return duplicates, the query shapes that turn a timeout into a second, and where the PROD and UAT shapes live and how they differ.
---

# Querying the ERA knowledge graph

Everything here was measured against the live endpoint, not inferred from the
ontology. The ontology says what *may* be published; the data says what *is*.

## Endpoints

| Repository | Holds |
|---|---|
| `https://graph.data.era.europa.eu/repositories/rinf-plus` | RINF: lines, sections, operational points, tracks. The default. |
| `.../repositories/OCR-KG` | Organisation Codes Register: organisation **names**, roles, sites |
| `.../repositories/era-lex` | legal acts, ELI references |
| `.../repositories/ERA-Onto` | the ontology, its SKOS schemes (`graph/skos`) and the PROD SHACL shapes (`graph/shacl`) — see [ERA's SHACL shapes](#eras-shacl-shapes--prod-and-uat) |

Data is in **named graphs, one per infrastructure manager** (`graph/0080` = DB
InfraGO). 54 datasets, 27 countries. A line can appear in two graphs.

## Rule 1 — exclude deprecated properties, always

```sparql
FILTER NOT EXISTS { ?p owl:deprecated true }
```

37 of 331 RINF-indexed properties are retired, and 9 countries still publish
17 of them. Most have `dcterms:isReplacedBy` a live property under the same
index, so excluding them loses nothing — but *including* them double-counts.

## Rule 2 — five ways publishers differ

A query written against one publication style returns **nothing at all** for the
others, with no error. Check each before concluding "no data".E

| # | Variation | Majority | Exception |
|---|---|---|---|
| 1 | Line identity | `era:lineId` on the LPS (9,543 / 9,642) | HRV (55), NOR (32): identifier only in the English `rdfs:label` |
| 2 | Reaching operational points | `era:kmPost/era:hasLRS` on the line's LRS | HRV: none — but sections name them via `era:opStart`/`era:opEnd` |
| 3 | Linear referencing | `era:hasLrsCoordinate` present | HRV: net point references carry geometry only, **no position at all** |
| 4 | Part–whole link | both `era:isPartOf` and `era:hasPart` | Section → track, measured 2026-11-26: only `era:hasPart` in HRV (645 tracks), AUT (all 8 datasets; 6,450 tracks in `0081`), LTU (`1224`) and LUX (`0082`); GRC (`0073`) the other way: 2,390 by `era:isPartOf`, only 363 back by `era:hasPart` |
| 5 | Organisation URIs | `body/organisation/0087` | HRV also mints `…/0078_ORG`; NOR uses `…/organisations/0076` |

Consequences:

- **Key on the `era:LinearPositioningSystem` resource, not the line string.** A
  line identifier is unique only *within* a Member State. Resolve LPS URIs once,
  pin them with `VALUES` everywhere after.
- **LPS labels are language-tagged** (`en`, plus `hr`/`no`). Matching one as a
  plain literal never matches, and fails silently.
- **Query point reachability both ways.** Not just for Croatia: France's line
  `830000-1` goes from 327 to **603** points once section endpoints are included.
- **Make position `OPTIONAL`.** Report unpositioned places with `—` and sort them
  last rather than dropping them.
- **Join organisation names on `era:organisationCode`**, not the body URI. RINF
  has no names at all — all 660 `era:Body` there carry zero `foaf:name`. In
  OCR-KG, the code is always exactly 4 alphanumeric characters (the
  organisation URI itself ends in the code), and a lookup by common name must
  check `foaf:nick` as well as `foaf:name` — some organisations (e.g. Adif)
  are only findable by their short form, which OCR-KG models as `foaf:nick`
  and never repeats in `foaf:name`. 4,139 OCR-KG organisations carry a
  `foaf:nick`; searching only `foaf:name` silently misses all of them.
- **The direction check isn't limited to Track↔SectionOfLine.** Austria's
  tunnels reach their track via `era:hasPart` (reverse of every other
  country's `era:isPartOf`) — the same variation, one hop further up the
  part-whole chain (`era:Tunnel`→`era:Track`, not `era:Track`→
  `era:SectionOfLine`). A bidirectional path
  (`(era:isPartOf|^era:hasPart)*`) fixes the direction, but getting the
  direction right doesn't guarantee every reference resolves: a handful of
  Austrian tunnels still dead-end at a stub track URI with zero further
  properties. That's a genuine data gap, not a query bug — confirm with a
  targeted probe on the specific URI before assuming the query needs more
  work.
- **Positions and geometry come through `era:netReference/geo:hasGeometry/geo:asWKT`**
  (GeoSPARQL `geo:` = `http://www.opengis.net/ont/geosparql#`). Coverage
  measured 2026-10-01:
  - Operational points: 62,117 of 62,117.
  - Sections of line: 69,336 of 69,337; one Portuguese section has none.
  - The WGS84 `geo:location`/`geo:lat`/`geo:long` reaches **187 points, all
    Lithuanian**. A query on it shows empty position columns everywhere else,
    with no error: the Eurostat export did exactly this until 2026-10-02.
  - A direct `geo:hasGeometry` exists for AUT, PRT, LTU, HRV and NOR. Use it
    only as a fallback.

  The data is not always one plain point per resource:
  - 474 points have several geometries, up to 24 in Norway, including
    `GEOMETRYCOLLECTION`s, and 463 have more than one `POINT`. Pick one
    deterministically (`MIN`).
  - 2 Norwegian points have no `POINT` at all.
  - WKT is `POINT(lon lat)`: longitude first. CZE and LTU sign every
    coordinate (`POINT (+14.3659840 49.1908230)`): a number pattern without `+`
    drops both countries (the value explorer's map did, until 2026-11-26).
  - Norway also has points published only as a `GEOMETRYCOLLECTION` of
    `LINESTRING`s (102 of its 708 sections end at one): prefer a `POINT` when
    picking — `MIN(IF(STRSTARTS(STR(?w), "POINT"), STR(?w), CONCAT("~", STR(?w))))` —
    and fall back to the first vertex.
- **Probe the part-whole direction per country represented in the run, never
  once globally**, the moment a tool lets more than one line be picked at
  once. A single probe was safe when a run could only ever touch one line;
  once RCC and the route book both gained multi-line selection, a run mixing
  a Croatia line with any other country's would otherwise silently apply the
  wrong direction to Croatia's side of it.

## Rule 2b — some "along the line" parameters sit one hop further out

`?track era:isPartOf ?sol . ?track <prop> ?value` is the right join for most
RCC/RINF track-level parameters, but not all of them: **47 of 294 catalogued
parameters (16%) are not asserted on the track itself** — they're on a
sub-object the track points at instead. There are four such hops, found by
checking each parameter's real `rdfs:domain` against the live data rather than
assuming "along the line" always means "on the track":

| Sub-object | Reached via | Example parameter |
|---|---|---|
| `era:ContactLineSystem` | `?track era:contactLineSystem ?sub` | `era:umax2` (10 params) |
| ETCS equipment | `?track era:etcs ?sub` | `era:etcsLevelType` (26 params) |
| Train detection system | `?track era:trainDetectionSystem ?sub` | (6 params) |
| Trackside HABD | `?track era:tracksideHabd ?sub` | (5 params) |

The failure mode is silent and total: `?track <prop> ?value` inside an
`OPTIONAL` just never binds, so the parameter doesn't error — it quietly
shows "no data" for **every** section, including ones that plainly carry it
(discovered when `era:umax2` — 22,120 raw statements in the graph — showed
zero matches for any positioned section of the French network). A geometry
count that looks right (topology resolved, sections drawn) is not evidence
the *values* joined correctly; check the values landed too.

Where per-parameter shape is known ahead of time (era-route-book.html has a
small, curated set of D2 indices), emit only the one correct shape per
parameter. Where the parameter set is discovered live (era-rcc-parameters.html
picks whatever currently carries `era:usedInRCCCalculations`), union all four
hops plus the direct case — measured at +21% query time for +30% more (real,
previously-missing) rows on a 300-section chunk, nowhere near the endpoint's
120s limit. Don't add the sub-object hops to every query defensively, though:
adding a `UNION` per hop that never matches for a given property still costs
the query planner something, so only widen a specific query once you know
(from the catalogue, or from a live domain check) that it needs it.

## Rule 2c — coded values: labels live in one graph, and some codes have none

Coded parameters (`era:solNature`, `era:etcsLevelType`, `era:gsmRVersion`,
`era:energySupplySystem`, …) point at `skos:Concept`s under
`http://data.europa.eu/949/concepts/`. The official vocabulary sits in
`graph/rinf/skos` in rinf-plus, identical triple for triple to `graph/skos` in
ERA-Onto (70,705 triples; 148 schemes, 19,547 concepts). Each property names its
scheme with `era:inSkosConceptScheme` in the ontology. Every concept used by the
RINF data carries exactly one `@en` prefLabel, so a label join can't multiply rows.

**Some codes in active use have no label anywhere, and that's retirement, not a
gap to fill:** `gsmr-versions/10`–`40`, `etcs-levels/10` and `/40`,
`energy-supply-systems/90` and `/N` — ~54,600 statements across ~30 IM graphs
(measured 2026-09-28). The schemes dropped them (EnergySupplySystems revision
2025-02-28: "removed … others"), and ERA's own SHACL shapes in ERA-Onto
`graph/shacl` (`GsmRVersionSKOS`, `EtcsLevelTypeSKOS`,
`EnergySupplySystemSKOS`) flag every such value as "not one of the predefined
values". There is no official old→new mapping; don't invent one.

- **Never use a required `?x prop/skos:prefLabel ?l` path** for output — it
  silently blanks the retired codes. Fetch the concept, `OPTIONAL` the label,
  and fall back to the URI so the non-conformance stays visible.
- **Put the fallback in the aggregate, not in a `BIND`:**
  `GROUP_CONCAT(DISTINCT COALESCE(?xL, STR(?xC)))`. A `BIND` inside each
  `OPTIONAL` group makes GraphDB evaluate that group on its own — AUT 14.7 s vs
  6.7 s, DEU 40 s vs 26 s, identical output.
- `/eratv/` concepts share the same schemes but are vehicle-side values; the
  GSM-R and energy-supply shapes reject them on infrastructure too.
- `graph/0078` also carries prefLabels, for 8 `op-types` concepts. Nothing
  conflicts with the official graph today, but pin the lookup to
  `GRAPH <http://data.europa.eu/949/graph/rinf/skos>` if a publisher's own label
  must never win.

## Rule 3 — validity: newest window **per place**, never per line

Managers republish. Without a filter you mix current and superseded descriptions.
With the *wrong* filter you delete real data.

```sparql
OPTIONAL { ?x era:validity/time:hasBeginning/time:inXSDDate ?b }
OPTIONAL { { SELECT ?key (MAX(?bb) AS ?latest) WHERE { … } GROUP BY ?key } }
FILTER(!BOUND(?b) || !BOUND(?latest) || ?b = ?latest)
```

| Side | `?key` | Why |
|---|---|---|
| sections of line | the stretch — `(startPosition, endPosition)` | DEU republishes a stretch yearly (16,615 → 8,281 rows) |
| operational points | `era:uopid` | DEU repeats the station |
| tracks and sidings inside a point | the track itself — `era:trackId` / `era:sidingId` within the point — **never the point** | see below |

**A line-wide `MAX` is the trap.** It is right for Germany and catastrophic for
France, which dates each section by the day it *opened* — 25 beginnings across
702 sections, so a line-wide maximum keeps **2** and reports a tidy "132 rows"
that looks like successful deduplication and is 99.6 % data loss.

**A per-point `MAX` is the same trap one level down.** France does not repeat
tracks inside a point — in `graph/0087`, no (point, `era:trackId`) pair holds
two track resources — but it dates each track and siding by the day it opened,
and **2,013 French points** hold parts with different start dates. Keeping only
the point's newest window drops every older, still-current track there: at
`operationalPoint/dc106e9f97`, running tracks "D" and "Voie E de Villereversure"
(valid 2010-07-01 → 2382-01-01) vanish because siding "4" starts 2012-01-01
(measured 2026-10-20). The RCC and Route Book tools still apply the per-point
window (`era-rcc-parameters.html` ~L789, `era-route-book.html` ~L967) — a known
bug, not a pattern to copy.

Always keep resources with no validity (`!BOUND(?b)`): **ten countries publish no
dated validity at all** — SWE, ESP, IRL, EST, GRC, FIN, ROU, HRV, AUT, LUX.

**Validity "on a date" in a single query, as done for primary locations**
(measured 2026-11-28):
- Every `era:PrimaryLocation` has at most one `era:validity`.
- Bounds come as `time:inXSDDate`, `inXSDDateTimeStamp` (801 Austrian
  resources) or `inXSDDateTime`. Read all three with one path,
  `era:validity/time:hasBeginning/(time:inXSDDate|time:inXSDDateTimeStamp|time:inXSDDateTime)`,
  and compare `SUBSTR(STR(?b),1,10)` as a string.
- Some timestamps are local midnight written in UTC: `1999-12-31T22:00:00+00:00`
  means 2000-01-01. The string cut reads it one day early, which matters only
  on the boundary day itself.
- **Guard each comparison with `BOUND()`.** In
  `IF(?ve < "D", "ended", …)`, an unbound end makes the whole `IF` an error,
  the status stays unbound, and every open-ended window silently drops out.
- On 2027-01-01, strict "in force" drops 26 French, 57 Austrian and 2
  Luxembourg codes that have ended, and 19 Greek and 2 Austrian codes not yet
  valid.

**The republishing pattern isn't unique to sections of line.** The same
yearly-republish behaviour inflates the raw count of *any* resource type
Germany asserts per place — confirmed for `OperationalPoint` (28,344 raw URIs
in `graph/0080` alone vs 9,784 distinct by `era:uopid`) and `Siding`, with the
inflation present *within a single dataset graph*, before cross-dataset
duplication is even considered. **Dedup by the resource's real-world
identifier, not its URI**: `era:uopid` for operational points,
`era:tunnelIdentification` for tunnels. A plain `COUNT(DISTINCT ?uri)` is
unsafe for any resource type a publisher dates this way; grouping by identity
and taking `MAX`/`SAMPLE` per group is. era-ask.html's tunnel-length measure
is immune for exactly this reason — grouping by `tunnelIdentification` before
taking `MAX(length)` absorbs the duplication a raw-URI count would not.

**When the question is "what is published today", filter out what is not yet
valid instead** — `FILTER NOT EXISTS { ?s era:validity/time:hasBeginning/time:inXSDDate ?b
FILTER(?b > "<today>"^^xsd:date) }`. Measured 2026-11-26: the only not-yet-valid
resources are DB InfraGO's 2027 copy (130,337) and 549 in Greece; ended windows
are a few hundred (NOR, BEL, AUT, FRA). For `era:maximumPermittedSpeed` that
takes Germany from 36,441 tracks to the 18,215 in force, and 221 German
place/value pairs exist only in the 2027 copy. **ETCS, `ContactLineSystem` and
`TrainDetectionSystem` objects carry no validity** but are minted per track
(36,647 German ETCS objects, both windows), so read the referring track's
window. The value explorer does both (`inForce`, `inForceVia`).

**Use one of the ten no-validity countries above as a known-safe control**
when sanity-checking a new resource-count or aggregate query. Spain in
particular has come up clean for every resource type checked so far; a query
that looks right for Spain but comes back wildly inflated for Germany is
confirming the republish-duplication issue, not surfacing a new bug.

A "total line length per country" aggregate was attempted and abandoned this
session on exactly this trap: even after per-place validity dedup, Germany's
total stayed roughly 2× the real network size (most likely residual
cross-dataset 0080/1080 duplication that per-place dedup alone doesn't
catch). Getting it right needs the RCC/Route Book tools' full per-place
validity-window *and* cross-dataset dedup machinery — treat "total
length/count for a whole country" as a research task, not a same-day query.

## Rule 4 — the two-phase shape

One query asking for *places + properties + validity* exceeds the endpoint's
**120 s limit** (HTTP 503). Split it:

1. **Phase 1** — resolve the places (sections, points) with their positions and
   validity rule. Small, fast, no property joins.
2. **Phase 2** — pin those URIs with `VALUES` and fetch the properties. Chunk at
   ~250 URIs, run ≤ 6 in flight.

Measured, identical results:

| | Before | After |
|---|---|---|
| DEU `4000` RCC | 33 s | **3.6 s** |
| FRA `830000-1` RCC | 21 s | **6.6 s** |
| DEU `4000` route book (5 branches) | 64 s union / 30 s split | **1.9 s** |
| DEU `4000` operational points | HTTP 503 | seconds |

## Rule 5 — performance gotchas that cost real time

- **Bind the predicate set first.** Put the property lookup in a subquery so
  `?parameter` is bound before data is touched; an unbound-predicate scan is the
  usual cause of a slow query.
- **Never ask for both part–whole directions in a hot query.** In isolation a
  `UNION` is free (1.1 s vs 0.6 s); with the property join, label resolution and
  `GROUP_CONCAT` it goes **1.4 s → 57 s**. An alternation path
  (`era:hasPart|^era:isPartOf`) is the same. Probe the direction once with a
  `LIMIT 1` query, then emit one form. **Exception, measured 2026-11-26:** in a
  query for *one country and one parameter*, `?trk era:isPartOf|^era:hasPart ?sol`
  costs nothing noticeable (DEU 5.4 s vs 4.7 s, FRA 3.9 vs 4.0, AUT 0.8 vs 0.6),
  so the value explorer's map and full-data sheet use it rather than a probe.
- **Several multi-valued `OPTIONAL`s in one query multiply.** Rows per subject
  are the *product* of each `OPTIONAL`'s matches: three track parameters for
  Austria (~4.6 tracks a section) took 84 s as three `OPTIONAL`s, 3 s as one
  `UNION` whose branches each bind their own variable (rows add up), and ~1 s as
  separate queries in parallel. Five parameters for Germany: 50 s in one query,
  2.5 s topology + 20.8 s for the slowest value query when split.
- **Resolve labels in a separate `VALUES`-bounded query.** Inline
  `OPTIONAL { ?v skos:prefLabel ?l }` cost 12.1 s vs 2.6 s without; the separate
  lookup over the distinct URIs took 0.07 s.
- **`ORDER BY` on a variable that survives neither `SELECT` nor `GROUP BY` is
  silently ignored.** Group and project your sort keys.
- **`?p era:rinfIndex ?i . ?s ?p ?o` multiplies** by the number of indices a
  property has. Use a `SELECT DISTINCT ?p` subquery when counting statements.
- Parallel single-property queries beat one batched `VALUES ?prop` query — 1.1 s
  vs 12.1 s for five parameters across 27 countries.
- **Joining on `GRAPH ?g` against every graph's sections is slow inline.**
  `GRAPH ?dg { ?pl … } { SELECT DISTINCT ?dg ?country WHERE { GRAPH ?dg { ?sol a era:SectionOfLine ; era:inCountry ?sc } } }`
  cost 38 of 44 s, even though it touched only 17 resources. A `FILTER EXISTS`
  per country was no better (38 s for France alone). Two independent
  subqueries, one for the 17 resources and one for each graph's countries,
  joined afterwards, brought it to 10 s for every country.
- **Ask for `text/csv` when an answer is wide and sparse.** Every column of a
  JSON result row is a typed binding, even an empty `GROUP_CONCAT`. The
  48,752-row primary-location extract is 11.3 MB as CSV and about seven times
  that as JSON (Germany: 1.3 MB of values in 9.8 MB of JSON). SPARQL CSV is RFC
  4180: quoted fields hold commas, quotes and line breaks, and operational-point
  names do contain line breaks.
- **One aggregated row per key, without multiplying.** A `UNION` with one
  branch per field, each binding its own variable, then `GROUP BY` with
  `GROUP_CONCAT(DISTINCT …)` per field. The branches add rows instead of
  multiplying them. GraphDB skips unbound and erroring values inside
  `GROUP_CONCAT` and `MIN`. Keep one branch that always matches (`GRAPH ?g { ?pl a … }`)
  so no key drops out of the join. Every European primary location, one row
  per country and code, took 58–61 s this way.

## Rule 6 — the endpoint's own reliability is not guaranteed, and browsers hide why

Two failure modes are specific to this domain and worth checking for directly
rather than assuming a query bug:

- **CORS can silently regress.** `graph.data.era.europa.eu` sent no
  `Access-Control-Allow-Origin` at all for roughly two and a half weeks
  (broke sometime after 2026-08-17, confirmed fixed again by 2026-09-12) —
  GET, POST and the OPTIONS preflight all affected, `curl` unaffected (CORS is
  browser-enforced, not server-side access control), so every live-query tool
  here failed identically and simultaneously with no server-side change on
  our part. A browser deliberately gives JS no way to tell "CORS blocked
  this" apart from "there is no server to reach" or "something on the
  network ate the request" — `fetch()` throws the same generic `TypeError`
  either way. Diagnose with a follow-up probe instead of guessing from
  `err.message`: `fetch(originUrl, {mode:'no-cors', cache:'no-store'})`
  resolves (even though its body is unreadable) whenever the server is
  reachable at all, and rejects only on a genuine connectivity failure. Every
  live-query tool in this repo runs this probe before showing an error, and
  reports which of the two actually happened, with the raw `err.message`
  kept behind a details toggle rather than shown as the headline.
- **`graph.data.era.europa.eu/graphs-visualizations`** (the GraphDB Workbench
  visual-graph UI page — a different thing from the `/repositories/*` SPARQL
  endpoints above) **sends `X-Frame-Options: SAMEORIGIN`.** It cannot be
  embedded in an `<iframe>` from any other origin, confirmed with a real
  browser, not just headers read by `curl` — every modern browser enforces
  this, and there is no client-side workaround and no reliable way to detect
  the block from script (a blocked frame still fires a `load` event, so a
  load-timeout heuristic won't catch it either). `era-holobox-frame.html`
  tried this first and had to be rewritten to render its own bubble graph
  instead of embedding GraphDB's page.
- **`rinf.data.era.europa.eu/api/v1/sparql/rinf`** looks like a plausible
  alternative endpoint and is not one: its CORS policy is an explicit origin
  allowlist that rejects every origin but its own official app (confirmed via
  the OPTIONS preflight, which returns `400 Disallowed CORS origin`), and it
  only fronts the `rinf` dataset — no `OCR-KG`, `era-lex`, or ontology
  repository, so organisation-name resolution and similar joins have nowhere
  to go through it.
- **The GraphDB workbench opens a query from its address.**
  `https://graph.data.era.europa.eu/sparql?repositoryId=rinf-plus&infer=false&sameAs=false&query=…`
  opens the query in a new editor tab without running it. The server refuses a
  request whose headers pass 8 KB with HTTP 400, "Request header is too large",
  and it counts the address fully escaped: sending spaces as `+`, or leaving
  `:` and `/` unescaped, changed nothing. From Chromium, which adds about 640
  bytes of its own headers, the longest real query that opened had a fully
  escaped address of 7,902 characters. curl, with fewer headers, gets further,
  so test the limit in a browser. A query meant for such a link should be
  written tight, because every space costs 3 characters escaped.

## Trackside ETCS — ERA Ontology v4.0.0 and RINF

Measured 2026-11-29 on `rinf-plus`, in force that day (`etcs-review/` holds the scripts, data and slides):

- **Model.** `era:RunningTrack` (or `era:CommonCharacteristicsSubset`) points with `era:etcs` to one
  `era:ETCS` object, which carries the RINF 1.1.1.3.2.x / 1.2.1.1.1.x parameters. They moved there from the
  track in v3.1.8. They are: level, baseline, M_version, system compatibility, infill, packet 44, restrictions,
  train integrity, track conditions, level-crossing procedure, RBC reject reasons and the 13 SUBSET-026 national
  values (`dNvroll` … `nationalValuesBrakeModel`).
  - `etcsBaseline`, `etcsInfill` and `etcsSystemCompatibility` are the same IRIs on `era:VehicleType`.
  - `era:RadioBlockCenter` has nothing pointing to it; the data reaches the 10 RBCs through `era:isPartOf`.
- **The rule.** `era-sh:ETCSNon70ShapeSPARQLViolation`: an ETCS with level 1, 2 or 3 (concepts `/20`, `/30`,
  `/80`) must state 27 parameters, or declare each `era:notYetAvailable` (`notApplicable` does not count). Level
  70 ("under construction") gets the same checks as warnings. v4.0.0 made all of it Violation: the
  Article 7 grace period is over.
  - **Unsatisfiable as written.** Two of the 27, `etcsNationalPacket44Function` and `etcsRestrictionsConditionsDoc`,
    have `rdfs:domain era:Track` (or a subset), shapes on `era:Track` and no RINF index, yet the rule asks for
    them on the ETCS object.
  - It also asks for them where `hasEtcsNationalPacket44` or `hasETCSRestrictionsConditions` is false.
  - Result: 0 of 26,920 installed ETCS pass as written; read conditionally, 417; with `notApplicable` accepted,
    1,306.
- **Levels in force:**
  - 131,150 ETCS objects, of which 26,920 are installed: 22,765 L1, 4,155 L2, none L3.
  - 67,098 declare the level `notApplicable`, which is how managers say "no ETCS"; 17,023 have no level at all.
  - **13,483 still use `etcs-levels/10`** ("N", deprecated in v3.1, removed in v4.0.0), and 6 use `/40` (old L3).
  - MÁV uses "N" as a baseline and infill code.
- **The 1.1.1.3.2.12–16 block is empty** on 94 % of installed ETCS. National values are published for 505.
- **Count distinct objects:** a few ETCS objects sit in two Swiss datasets (SBB `0085` and the path allocator
  `3915`), so per-graph sums overcount.
- **`era:rbcID` became `xsd:integer` in v4.0.0;** all 10 RBC ids in RINF are strings.
- **Synthetic data:** RDFGraphGen in Pyodide was not deterministic across page loads. It draws `sh:in` values
  from Python sets of strings, and string hashing is randomised per process. Start Pyodide with
  `env: { PYTHONHASHSEED: '0' }`.

## Legal index annotations

Properties carry their position in the legislation. These are **independent
axes** — many-to-many in both directions, neither derivable from the other.

| Annotation | Meaning | Live count |
|---|---|---|
| `era:rinfIndex` | RINF parameter number | 294 properties |
| `era:tsiOPEAppendixD2Index` | TSI OPE Appendix D2 — the **Route Book** | 46 indices |
| `era:eratvIndex` | ERATV | 174 |
| `era:usedInRCCCalculations` | route compatibility check | 87 (4 retired) |

ERA publishes the D2 *index* but **no heading per index** — there is no label for
"3.2.3" anywhere. Name elements by their ontology labels and keep the number as
the legal cross-reference; do not invent regulation wording.

Five D2 elements can be filled by nobody today: `3.2.4`, `3.2.6`, `3.3.5`,
`3.3.6` (carried only by `era:SpecialArea`) and `3.4.7` (`era:RadioBlockCenter`)
— neither class has a single instance. That is a different fact from "this line
does not publish it", and worth reporting separately.

## Working style that paid off

- **Measure before claiming.** Several confident conclusions here were wrong —
  "nothing on a line points at an `era:Body`" (`era:infrastructureManager` is on
  every section), "Croatia publishes no line identifiers" (it does, as a label).
  Each was caught by running a query rather than reasoning further.
- **A count that looks like a clean deduplication deserves suspicion.** 67,281 →
  132 rows looked like a 510× win and was data loss.
- **Report the gap rather than papering over it.** `NationalRailwayLine_M604`
  plainly contains `M604`, but a label is not an identifier and the pattern
  differs per country. Query the property the ontology defines; when it is
  absent, say so in the UI.

## ERADIS-KG and era-lex — EC declarations and the acts they cite

On the dev server (`graph.dev.data.test-era.europa.eu`); production `ERADIS-KG`
answers 401. Dev access has flipped twice: anonymous until 2026-10-12, 401
until November 2026, and **open again on 2026-11-19** (`rest/security/free-access`
grants READ on ERADIS-KG, era-lex, OCR-KG, ERA-Onto, VKM-KG, rinf-plus). It
reflects the request's `Origin` in `Access-Control-Allow-Origin` (with
`Allow-Credentials: true`), preflight included, so a page on GitHub Pages reads
it directly. `era-eradis-explorer.html` searches a snapshot
(`scripts/build-eradis-snapshot.py`, ~1 min) and runs the same SPARQL live.
Probe `…/rest/security/free-access` before debugging a query.

**ERA reloaded ERADIS-KG in November 2026** and the certificate model changed
(declarations barely did). Before trusting an older query, check:
- certificates are `…/evidence/cld/N` (same `N`), no longer `…/cld-NoBoCert/N` — a
  `STRSTARTS` on the old prefix silently drops every declaration → certificate link;
- a declaration's restriction moved to `vpa:checkedCompliance/vpa:withRestriction`
  (`era:nonCodedRestrictions`); a certificate's text is `era:nonCodedRestrictions`, not `rdfs:comment`;
- `prov:wasAttributedTo` on a declaration now includes the submitting ERADIS
  account (`…/person/eradis-user/N`, with `foaf:accountName`, mbox, phone) as
  well as the signatories (`…/person/sig/…`): exclude `foaf:accountName` holders
  for signatories;
- `skos:note`s are `@en`: `REPLACE(?note, …)` keeps the tag, so compare `STR()`.

- **Pin only the declaration to its graph.** Declarations are in
  `graph/eradis` (the draft graph holds 979 unpublished submissions), but
  organisation names and addresses are in `eradis/organisation/graph`. Wrapping
  the whole query in `GRAPH <…/graph/eradis>` returns blank applicants and
  zero rows for a country filter, with no error.
- **Current version:** `FILTER NOT EXISTS { ?d dct:isReplacedBy ?n }`. Each
  amendment is a new resource sharing `dct:identifier`.
- **Roles:** applicant = `dct:creator`, authorised representative =
  `dct:contributor` in the Manufacturer role, notified body = `dct:contributor`
  in the NOBO role, always via `era:roleOf`. The applicant's registration number
  is inside the Document ID (`CC/registration/year/seq`).
- **No subsystem property on declarations.** Derive it from the TSIs cited (`eli:id_local`)
  resolved in **era-lex**, never from the ERADIS-KG labels alone: the
  most-cited amending regulations (2019/776, 2020/387, 2023/1695, …) have no
  title there.
  - In era-lex, the title is on `eli:is_realized_by` → ENG expression →
    `eli:title`, and it contains non-breaking spaces.
  - An amending act inherits the subsystem through `eli:changes`, only when its
    targets agree.
  - 2006/66, 2007/153, 2009/107, 2010/79 and 2012/88 exist only as
    `…(1)/oj` / `…(2)/oj`, where `(2)` is an EEA decision. ERADIS-KG's
    `owl:sameAs` points at a URI era-lex does not have.
- **NoBo certificates are `era:CertificationLevelDocument`**
  (`…/evidence/cld/N`, 48,117 of them; 43,615 current and published on 2026-11-19).
  - Roles: notified body = `dct:creator`, applicant = `dct:audience`,
    manufacturer = `dct:contributor`.
  - The certificate number is `dct:identifier`, never `rdfs:label`. Since the
    reload ~1,600 certificates carry two or three spellings (as typed, plus a
    cleaned copy): pick one, search all.
  - **Don't trust `era:state` for validity**: on 2026-11-19, 17,081 of the
    41,101 current certificates saying "inForce" were past their window (before
    the reload 42,088 said "amended"). Use the `dct:valid` window, with
    withdrawn and suspended as recorded.
  - **Subsystem is recorded** since the reload: `dct:subject` →
    `concepts/subsystems/…` (finer than Annex II: on-board/trackside CCS,
    wagons/locomotives), on 42,496 certificates.
  - **Acts: no `eli:id_local` any more.** Reduce each to year/number from four
    sources: `vpa:checkedCompliance/vpa:checkedRequirement` and `dct:subject`
    (`…/requirements/reg/2013/321[/2019-06-16]/WAG[/3]`), `dct:source`
    (`…/requirements/dir/2016/797` — slash form, unlike declarations' `dir-2016-797`),
    `dct:references` (`…/celex/32019R0776`), and `skos:note "Legislation reference
    not in era-lex: '2008/57/EC' (32008L0057)"` — the only trace of Directive
    2008/57 (7,539 certificates), 2019/774 and 2020/700.
  - **Constituents** are TSI subdivisions (`dct:subject …/reg/2013/321/WAG/3`)
    whose name is only in **era-lex** (`eli:title "Wheel"`); unplaced ones are
    blank nodes with `eli:title`.
  - `dct:issued` is single-valued since the reload (1,631 had several before).
  - Replacement chains are open: an old version can lack `dct:isReplacedBy`.
    Count a citation for every current `?c dct:replaces* ?cited`.
- **Query shape for "every match" (measured 2026-10-01):**
  - **Never chain multi-valued OPTIONALs with GROUP_CONCAT.** Dates ×
    manufacturers × modules × TSIs multiply before the GROUP BY: 88 s for the
    first 500 certificates, 112 s for all 43,471. Give each field its own
    `UNION` branch with its own variable, so the branches never join, then
    `GROUP BY` the document. Measured: 34 s as one query, and ~10 s split.
  - **Split it in two.** Phase 1 is the match alone, `SELECT DISTINCT ?doc` (all
    certificates in 1.6 s). Phase 2 is the fields, pinned with `VALUES`, 1,000
    per query (0.65 s each), 6 in flight.
  - **Ask for TSV** (`Accept: text/tab-separated-values`). It is a third the
    size of SPARQL JSON, and tabs and newlines inside literals are escaped, so
    splitting lines is safe.
  - **Organisations first.** A country or name filter as `FILTER EXISTS` on
    each document takes 19.2 s for two applicant countries. Resolving the
    organisations in a subquery and joining the documents to them takes 4.1 s.
    Put that join **before** any per-document `BIND`/`EXISTS`: placed after the
    certificate validity BIND it went past 90 s, and placed first it takes 1 s.
  - **`GROUP BY` on display columns splits documents.** One with two
    `rdfs:seeAlso` pages comes back twice (20,997 rows for 20,993). Group by
    the URI alone.
  - **Organisations have several `foaf:name` and NANDO codes**, so a live
    "first name" differs from the snapshot's `SAMPLE`. Return the organisation
    key and resolve it in the snapshot's organisation table.

## ERATV-KG (UAT) — authorised vehicle types

`https://graph.uat.data.test-era.europa.eu/repositories/ERATV-KG` answers
anonymous queries and reflects the request's `Origin` (measured 2026-11-19;
production and dev ERATV-KG answer 401). Data in `graph/eratv`, with the
ontology in `graph/ontology` (`era:eratvIndex` numbers 199 properties) and SKOS
in `graph/skos`. Send `infer=false`.

- **One `era:VehicleType` per Type ID and Member State**:
  `…/vehicleTypes/<dct:identifier>-<MS>`, 4,149 of them (3,533 Type IDs), plus
  322 stubs without `dct:identifier`. The suffix is ISO 3166 alpha-3, `EU`
  (authorised by ERA), `The%20Netherlands` or `Channel%20Tunnel%2A`.
  `era:authorisingMemberState` is missing for the Netherlands and for ERA, so
  read the Member State from the URI:
  `STRAFTER(STR(?vt), CONCAT(STR(?id), "-"))`.
- **The current authorisation is the record without `era:canonicalUri`.**
  `?case vpa:concerns ?vt ; vpa:constitutes ?auth`. The current record holds
  `vpa:status` (Active, ActiveExpired, Pending, …), the case's area of use and
  the comments. Its `-Hn` history records carry the EIN (`dct:identifier`),
  `era:canonicalUri` back to it, and `dct:replaces`. Nearly every type therefore
  has two authorisations without `dct:isReplacedBy`: don't use that to find the
  current one.
- **Namespaces as published**: the VPA properties are `http://w3id.org/vpa#`,
  its classes `https://w3id.org/vpa#`, and addresses use `http://w3.org/ns/locn#`.
  A query in the "right" namespace returns nothing.
- **Conformity with TSI** is the `rdfs:label` of the type's
  `era:configDependentParameter` sets (74 wordings), and the configuration's
  name is `era:forConfiguration/rdfs:label`. Ontology 4.0 also defines
  `era:hasVehicleTypeConfiguration` for that link; UAT uses only
  `era:forConfiguration` (measured 2026-11-25), so query both.
- **Configurations are minted per parameter set**
  (`…/vehicleTypes/configurations/<n>` = the set's number), 1 to 58 per type;
  2,726 have no label. A set shared by one Type ID's Member-State copies keeps
  its IRI, so those copies pair by IRI; two different types never share one, so
  compare them on the configuration label. Values sit both on the type ("all
  configurations": `maximumDesignSpeed` on 493 types) and on its sets (on
  15,916 sets).
- **Coded values use concept IRIs the official SKOS doesn't define**
  (`energy-supply-systems/rinf/AC10`, `train-detection/rinf/30`, …): 71 of the
  456 concepts used on types and sets have a `skos:prefLabel`, in
  `graph/skos` or in the v4.0.0 release alike. Seven properties used on types
  (`hasEddyCurrentBrakingFitted`, `hasEnergyMeterInstalled`, …) have no label
  in v4.0.0 or in `graph/ontology`.
- **ERATV+ (`graph.tst.data.test-era.europa.eu/repositories/ERATV-KG`) answers
  401** to anonymous queries, though it sends CORS headers (measured
  2026-11-25). Its layout, per the viewer's design: types in graphs under
  `https://data.europa.eu/949/graph/eratv/` (not `notes/`, `derived/`, `links/`),
  shared configurations in `http://data.europa.eu/949/graph/eratv/configuration/`.
- **Gaps — report them, don't fill them:**
  - no type has a type name (`rdfs:label`, which the ontology maps to ERATV 1.1);
  - the authorisation holders (`…/organisationRoles/<n>_Manufacturer`, 9,392)
    resolve nowhere: not in ERATV-KG, OCR-KG or ERADIS-KG;
  - the category and subcategory concepts have no `skos:prefLabel`, and only
    62 of the 421 coded values used on types have one;
  - some subcategory IRIs contain spaces: a TSV writer prints them as strings,
    and SPARQL can't write them between `<…>`, so compare `STR()`;
  - `era:PermissiblePayload` puts a type's line categories and masses on one
    resource as two unordered sets, so the pairing is lost, and some "line
    categories" are concepts of other schemes (`cld-modules/D`,
    `end-coupling-type/eratv/C`).
- `scripts/tests/eratv-live-parity.js` runs 23 searches in the page's matcher
  and as SPARQL, and checks the explorer's snapshot against live answers; rerun
  it after a data reload, and rebuild the snapshot
  (`node scripts/build-eratv-snapshot.js`) when it reports a difference.

## OCR-KG — the Organisation Codes Register, against the Reference Data Portal

Measured 2026-11-29, code by code against the "Download Organisation Codes"
workbook of teleref.era.europa.eu (5,666 codes in both):

- **Model.** `era:Body` (also `org:Organization`) with `era:organisationCode`,
  `foaf:name` (= `rdfs:label`), `foaf:nick` (the acronym, 4,213), and
  `era:alternativeCode` (the "second code", 146). Then:
  - `dcterms:issued` is the portal's **allocation date**. `created` is when
    the record was created, `modified` when it was last written. Don't read
    `modified` as "details changed": measured 2026-12-18, no record is older
    than 2026-08-13, and two bulk writes hold 5,600 of 5,706 records (2,061 on
    13 Aug, 3,539 on 18 Dec 2026). The register keeps no history of the details.
  - `org:hasSite/org:siteAddress` leads to a `locn:Address`: `thoroughfare`,
    `postCode`, `postName`, and `adminUnitL1` (an EU country IRI, labelled in
    `graph/countries`).
  - `locn:fullAddress` (street, post code and city, country, on separate
    lines) is on every address. 1,046 addresses are "To be provided" in all
    three fields, and 1,231 `gr:legalNumber`s are placeholders
    ("Tobeprovided", "notavailable", "-", "N/A"). `reference-codes/queries/`
    has the code → second code, name, acronym, address, VAT, legal number,
    modified query.
  - Websites sit at `foaf:homepage/foaf:page`, normalised to a full URL.
  - `gr:vatID` and `gr:legalNumber` are not in the portal.
  - Roles are `era:OrganisationRole`s (`era:roleOf` → body,
    `era:hasOrganisationRole` → a concept under `concepts/organisation-roles/`
    with an English `skos:prefLabel`). Each label has a single row, so the join
    cannot multiply.
- **Identical to the portal:** name, acronym, second code, street, zip code,
  city; allocation date for 5,665 (one `0001-01-01` placeholder).
- **Different:**
  - Domains of activity differ for 916 organisations: label wording ("National
    safety authority" against "National Safety Authority (NSA)") and roles on
    one side only.
- **Absent:**
  - e-mail and phone;
  - "code details" (organisation or RICS code). Do not derive it from a
    4-digit code: 2,022 mismatches.
- **13 role concepts have two English `skos:prefLabel`s** in `graph/skos`, which
  SKOS forbids (S14). The pairs are "Infrastructure Manager" and "Infrastructure
  Manager (IM)", "Vehicle Keeper" and "Railway Vehicle Keeper", "Railway
  Undertaking passenger" and "…operating passenger trains " (with a trailing
  space), and so on.
  - A `SAMPLE(?label)` then changes the wording from one read to the next.
  - Read them all and pick deterministically.
  - The portal uses one of each pair (`PORTAL_ROLE_WORDING` in
    `reference-codes/era-reference-codes-core.js`). Country labels have no
    duplicates.
- **Revocations: one per organisation.** `era:changeActivity` holds a single
  activity per body. 124 carry `era:revokedCode` and `prov:atTime`, against
  the portal's 230 revoked codes; the 111 in both have identical dates. Some
  "revoked codes" are `----` placeholders, so filter `^-+$`.
- **Whole register in one query:** `GROUP BY ?code` with `SAMPLE` per field
  and `GROUP_CONCAT` of the roles, 2 s, 1.2 MB as CSV.
- **RINF → OCR-KG join:** `era:infrastructureManager` →
  `era:organisationCode|era:roleOf/era:organisationCode`. SNCF Réseau (0087)
  manages 8,036 primary-location codes, ÖBB-Infrastruktur (0081) 2,573. No
  primary location names DB InfraGO (0080).
- **Primary locations without a name.** 24,796 of 48,855 codes have no
  `era:primaryLocationName`, and a label that is only the code; most are
  DB InfraGO's. The `era:opName` of an operational point with
  `era:primaryLocation` to the code names every one of them (Köln Hbf →
  DE15705). Show it as the point's name, not the location's. Some `opName`s
  are padded with runs of spaces.

## ERA's SHACL shapes — PROD and UAT

| Environment | Where | How a browser reads it |
|---|---|---|
| PROD | named graph `http://data.europa.eu/949/graph/shacl` in `ERA-Onto` (the same 7,569 triples are in `rinf-plus` as `graph/rinf/shacl`) | `CONSTRUCT { ?s ?p ?o } WHERE { GRAPH <…/graph/shacl> { ?s ?p ?o } }` with `Accept: text/turtle` (~1 MB). The server reflects the request's `Origin`. |
| UAT | `https://rinf.uat.data.test-era.europa.eu/era-vocabulary/era-shapes` | a plain Turtle file (~840 KB), `Access-Control-Allow-Origin: *`; no SPARQL |

Measured 2026-10-20: PROD has 76 node shapes, 393 property shapes and 211
SHACL-SPARQL constraints. UAT has 156 node shapes, 911 property shapes and 204
constraints, and also covers ERATV, EVR, CLD and ECM shapes.

How ERA writes its shapes:
- **Property shapes are named IRIs** (`era:shapes/LengthOfTunnel`), not blank
  nodes, and are **shared**: 168 of PROD's 393 are listed by more than one node
  shape (`sh:property`). Group by the property shape, not by its node shape.
- **SHACL-SPARQL constraints sit on the node shape** (`sh:sparql`, 330 links in
  PROD; only 7 on property shapes). Each names what it checks with ERA's own
  annotations: `era:affectedClass`, `era:affectedProperty`, `era:rinfIndex`,
  `era:scope`. To show a constraint next to its property, join on
  `era:affectedProperty` = the property shape's `sh:path`.
- **`sh:prefixes` points at the ontology IRI**, which carries 13 `sh:declare`s.
  Rebuild a runnable query from those declarations plus the `sh:select` text.
- **Node shapes link through `sh:class`**: a property shape's `sh:class X`
  points at whichever node shape has `sh:targetClass X` (101 such links in
  PROD). Several shapes can target the same class (`ContactLineSystemShape` and
  `ContactLineSystemShapeSPARQLWarning`).
- GraphDB's Turtle output groups triples by predicate across the file, so
  line-based grepping misleads; parse it (N3.js in the browser).

Comparing PROD with UAT:
- **Compare SPARQL constraints by query body and message, not full text.** 147
  of the PROD/UAT pairs differ only in their `PREFIX` lines. What remains is
  real: 20 query bodies and 4 messages changed; 64 constraints are only in PROD
  and 57 only in UAT.
- What UAT changes (2026-10-20):
  - **46 node shapes become `sh:closed`**, so data valid in PROD fails in UAT if
    it carries any unlisted property.
  - **42 `sh:pattern` regexes become numeric ranges**, e.g. `era:cantDeficiency`
    goes to `sh:minInclusive -999` / `sh:maxInclusive 999`.
  - **`ContactStripMaterialSKOS` drops its `skos:inScheme` membership check**
    and now flags only `/eratv/` concepts.
- `era-shacl-viewer.html` (`/shapes.html`) shows either environment, or a
  PROD → UAT comparison with statement and query line diffs, or an OWL gap
  analysis of the UAT release (see below).

UAT also has a SPARQL endpoint, `graph.uat.data.test-era.europa.eu/repositories/ERA-Onto`
(CORS: reflects the `Origin`), with the whole release candidate. Measured 2026-11-14:
- **`graph/ontology` is the `ontology.ttl` of the latest candidate tag** (`v4.0.0-rc.4`,
  27 Oct 2026), triple for triple apart from blank nodes. Its `owl:versionInfo` says
  `v4.0.0`, and its `owl:versionIRI` names a GitLab release that doesn't exist.
  The GitLab releases API is CORS-open, so a page can name the latest candidate itself.
- **`graph/shacl` is the union of that tag's RINF, ERATV, EVR, ERADIS and telematics
  shape files** (85,957 triples, ~6,250 property shapes). The `era-shapes` file above
  is the first four only. 617 property shapes are listed by no node shape, so SHACL
  never applies them.
- **`graph/ontology` holds every union domain twice** (776 properties, 22 ranges): a
  reload that didn't clear the graph. The copies are identical, so it means the same,
  but a naive count sees "two domains". Compare class expressions by structure.
- **`owl:deprecated false` exists** (`era:Certificate`, `era:state`): test the value,
  not the presence of the predicate.

What the OWL gap analysis found in rc.4 (2026-11-14; the page recomputes it live):
- **Functional super-properties with sub-properties.** `era:trackDataParameter` is an
  `owl:FunctionalProperty` and `era:cantDeficiency` and `era:hasBallast` are its
  sub-properties, so a track carrying both is inconsistent. HermiT confirms this on rc.4.
  36,890 PROD tracks carry both, and PROD v3.3.4 has the same axioms. The telematics
  groupers `era:companyCode`, `era:freeText`, `era:countryIdentISO` and
  `era:numberOfPassengerType` do the same, and their `rdfs:domain`s are inherited by
  every sub-property (151 shape conflicts).
- **Six `rdfs:subPropertyOf` links join an object to a datatype property** (e.g.
  `era:type` ⊑ `era:allocatedCompartmentTypeType`, range `xsd:int`).
- **The LOCN terms are minted in `http://w3.org/ns/locn#`, not `http://www.w3.org/ns/locn#`**,
  in both the ontology and the shapes.
- 37 shapes have a `sh:path` the ontology doesn't declare, 4 shapes target undeclared
  classes, and `era:dNvroll`'s `xsd:double` range carries `xsd:decimal` facets.

## The tools in this repo

Single-file HTML, no build step, deployed by `.github/workflows/pages.yml` to
<https://gatemezing.github.io/onto-dissemination/>. All query the endpoint live
from the browser and share a dependency-free XLSX writer.

| File | Page | Does |
|---|---|---|
| `era-graph-explorer-app.html` | `/` | bubble-graph "follow your nose" demo |
| `era-holobox-frame.html` | `/holobox.html` | the same bubble graph, natively rendered (no iframe — see Rule 6), in a single desktop view since commit `27ab948` (the 4-face pyramid layout was removed), with an Expand-to-next-bubble control |
| `era-ask.html` | `/ask.html` | plain-language or voice questions (EN/FR/DE/ES/IT): an in-browser open LLM (Qwen2.5-1.5B via WebLLM/WebGPU) fills a JSON-schema-constrained intent that selects hand-written SPARQL across `rinf-plus`, `OCR-KG` and `era-lex`; keyword matching without WebGPU; evaluated by `scripts/tests/ask_llm_eval.py` |
| `era-rdf-exporter.html` | `/exporter.html` | export any resource URI as RDF/XML |
| `era-rinf-value-explorer.html` | `/values.html` | distinct values per RINF parameter, per country, in force on the day of the run, plus a network map fetched per country (topology + one value query per parameter) that follows the parameter when you run again; tested by `scripts/tests/value-explorer.test.js` and, live, `value_explorer_check.py` |
| `era-rcc-parameters.html` | `/rcc.html` | route-compatibility parameters, multi-country/multi-line with "Select all", plus a network map |
| `era-route-book.html` | `/routebook.html` | TSI OPE Appendix D2 elements + coverage, multi-country/multi-line with "Select all", plus a network map |
| `era-eurostat-exporter.html` | `/eurostat.html` | the two Eurostat CSV extracts (sections + track parameters with point positions, TEN-T flags), "no data" for missing values; queries generated by `scripts/build-eurostat-queries.py` |
| `era-eradis-explorer.html` | `/eradis.html` | ERADIS-KG EC declarations and NoBo certificates with the ERADIS search forms, multi-country/multi-organisation pickers (nothing picked = all), over a snapshot, every search also as SPARQL and runnable live |
| `era-shacl-viewer.html` | `/shapes.html` | ERA's SHACL shapes as navigable node-shape cards: PROD (live), UAT (published file), a PROD → UAT comparison, or the OWL gap analysis of the UAT release (axioms vs shapes, immediate actions, Markdown/CSV export); also any SHACL file dropped in |
| `era-plc-extraction.html` | `/plc-extraction.html` | two tabs. **Countries on a date**: country facets with counts in force on a date, then one SPARQL query (shown, copyable, opens in the workbench) for any number of countries, one row per (country, code), strictly in force or undated. **One country, by national line**: one row per code, window in force on a date else the most recent ended one, optionally narrowed to the PLs referenced by the OPs on chosen lines. Country from `era:inCountry`, else the code prefix, else the dataset graph. `/op-rcc.html` redirects to it |
| `reference-codes/` | `/reference-codes/` | the Reference Data Portal's organisation-code and primary-location-code search and Excel download, live from OCR-KG and rinf-plus, as an embeddable custom element `<era-reference-codes>` (core: `era-reference-codes-core.js`) |
| `era-eratv-explorer.html` | `/eratv.html` | UAT ERATV-KG vehicle types: one column per configuration in ERATV numbering, a second type compared (≠ marks, "only differences", `?type=&compare=`), and the ERATV advanced-search fields; opens on a snapshot (`scripts/build-eratv-snapshot.js`), values live when ERATV-KG answers, every search also as SPARQL and checked live |

Verified query sets with measurements live in `scripts/assets/rcc/` and
`scripts/assets/routebook/`. `scripts/build-rinf-parameter-catalog.py` refreshes
the catalogue embedded in the value explorer nightly.
