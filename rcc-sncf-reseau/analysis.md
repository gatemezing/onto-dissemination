# Automating SNCF Réseau's route compatibility check from RINF, OCR and ERATV

Measured on 22 December 2026:
- RINF and OCR-KG on PROD (`graph.data.era.europa.eu`);
- ERATV-KG on UAT (`graph.uat.data.test-era.europa.eu`), the only ERATV-KG that answers anonymous queries.

RINF counts are of resources in force that day.

## 1. In short

- **About two thirds of the check can be computed from the three graphs today.**
  - **Route:** SNCF Réseau publishes 69 of the 79 RINF parameters flagged for the RCC, and the inputs its two
    procedures name: the Demaux group, the cant deficiency, the EN 15528 line category and the bridges to check.
  - **Vehicle:** ERATV-KG has, for most of the 439 types that can be authorised in France, the inputs the
    procedures take from ERATV: category, design speed, static axle loads, gauging, energy supply.
  - **Shared parameters:** 16 RCC parameters use the same IRI on both sides, so those comparisons need no mapping.
- **The rest needs three things the graphs don't give:**
  1. **SNCF Réseau's rules, written as data.** IG02038 and IG02042 are PDFs, and their decision tables (Demaux
     groups, locomotive classes, bridge classes AUTOM/VOIT/LOC/WAG 1–3) must be codified once, by hand, and
     re-checked at each new version.
  2. **Inputs that no graph holds:**
     - the track construction (rail profile, sleepers and their spacing), which SNCF Réseau publishes only as
       one workbook, `RINF_ARMEMENT.xlsx`, behind a bot filter;
     - the vehicle aggressivity indicator Bqst, which the procedure allows to be replaced by the axle load;
     - the number of axles, and the signalling diagrams of the bridges.
  3. **Documents that can be read.** 451 braking documents carry route-specific conditions. 104 of them are
     dangling references on ERA's service, and 345 are behind the bot filter.
- **A sensible first step is an "RCC pre-check".** For one vehicle type and one route on a date, it would give:
  - per track, a verdict: compatible, compatible at a reduced speed, not compatible, or to be checked by hand;
  - the reason and the data each verdict rests on;
  - the list of documents the railway undertaking must still read.

  It does not replace the check, which the railway undertaking remains responsible for under Appendix D1.

## 2. The procedure

Under TSI OPE Appendix D1 the railway undertaking checks a vehicle against a route using RINF on the
infrastructure side and the vehicle's authorisation (ERATV, or the technical file) on the vehicle side. SNCF
Réseau gives its procedures in RINF 1.1.1.1.2.4.4 (`era:compatibilityProcedureDocument`). It gives two.

### IG02038: compatibility with the track construction (v03, 11 January 2022)

For each vehicle and stretch of track the procedure:
1. **Classifies the vehicle:**
   - by type: locomotive, multiple unit, coach, wagon, maintenance vehicle;
   - by running category I, II or III, from the cant deficiency of its authorisation (I_adm), with
     130 ≤ I_adm < 150 mm for I, 150 ≤ I_adm < 165 mm for II, and 165 mm for III;
   - by load category C or D, from the axle load under normal payload (C ≤ 20 t < D ≤ 22.5 t);
   - for locomotives, by class, LOC420 … LOC620, from Bqst or, when Bqst is unknown, from the axle load in
     working order and the number of axles. Bqst also decides low against high aggressivity (≤ 156 kN at
     130 mm); without it, 20 t per axle decides.
2. **Classifies the track:**
   - LGV (high-speed line) or classic line;
   - for classic lines, the Demaux group (1, 2, 3 low/high, 4 low/high, 5). The group comes from RINF
     1.1.1.1.2.4.1, or is computed from the ratio I/v/L of the rail profile and sleeper spacing given under
     1.1.1.1.3.5.1;
   - Vignole or double-headed rail.
3. **Reads Table 6 and §8–10** for the case: compatible, compatible with a speed restriction, or not compatible.
4. **Computes the speed allowed by the cant deficiency** (RINF 1.1.1.1.4.2) and keeps the lower of that speed
   and the construction speed.

### IG02042: compatibility with railway bridges

1. **Classifies the vehicle** into AUTOM, VOIT, LOC or WAG, at level 1, 2 or 3. The procedure's §9 tables
   decide this from:
   - the vehicle type and the bogie type;
   - the static load of the most loaded axle in working order, under normal payload and under exceptional
     payload;
   - the axle positions.
2. **Reads the route:**
   - its EN 15528 line category (RINF 1.1.1.1.2.4). SNCF Réseau's lines are D4, and about 20 % are C4;
   - the bridges "en exception" by kilometre point (1.1.1.1.2.4.3).
3. **Applies the class's speed ceiling:** for example, AUTOM_2 runs at 200 km/h at most on bridges. It adds the
   extra restrictions for the bridges in exception, and for wagons the payload of the line category.
4. **Lists what the procedure itself sends to other documents:** the signalling diagrams at those bridges, and
   the braking "Renseignements Techniques" and EPSF rules of 1.1.1.3.11.3.

## 3. Where each input is

Coverage on the ERATV side counts the 439 types with an authorisation case for France, as authorising Member
State or in the area of use. A value counts whether it is on the type or on one of its parameter sets.

### Route (RINF, graph/0087, running tracks in force)

| Input | RINF | Property | Published |
|---|---|---|---|
| Demaux group | 1.1.1.1.2.4.1 | `era:nationalLoadCapability` (text) | 23,081 tracks: `5` 17,750, `4+` 2,206, `4-` 1,899, `voie locale` 742, `3-` 234, `2` 132, `3+` 105, `1` 13 |
| Cant deficiency | 1.1.1.1.4.2 | `era:cantDeficiency` | 22,517 tracks |
| Track construction (rail profile, sleepers) | 1.1.1.1.3.5.1 | `era:specificInformation` (text) | 23,676 tracks, all with the same address: `RINF_ARMEMENT.xlsx` |
| EN 15528 line category | 1.1.1.1.2.4 | `era:trackLoadCapability` → `era:loadCapabilityLineCategory` | D4 on 22,059 tracks, C4 on 1,590; every speed given is 0 |
| Bridges to check | 1.1.1.1.2.4.3 | `era:structureCheckLocation` (km) | 4,482 tracks, 3,675 positions |
| HSLM compliance | 1.1.1.1.2.4.2 | `era:highSpeedLoadModelCompliance` | 802 tracks, all `false` |
| LGV or classic | 1.1.1.1.2.2, 1.1.1.1.2.5 | `era:lineCategory` (P1/P2 are high-speed), `era:maximumPermittedSpeed` | both published; whether they match SNCF Réseau's own list of LGV is not checked |
| Procedure documents | 1.1.1.1.2.4.4 | `era:compatibilityProcedureDocument` | IG02038, IG02042: downloaded |

Of the 79 route-side RCC parameters, SNCF Réseau does not publish 10:
- `standardCombinedTransportContainers`, `standardCombinedTransportRollerUnits`;
- `hotAxleBoxDetectorDirection`;
- `currentLimitationRequired`;
- `frequencyBandsForDetection`, `maximumInterferenceCurrent`, `maximumInterferenceCurrentEvaluation`,
  `minVehicleImpedance`, `tdsMaximumMagneticField`;
- `minimumVerticalRadius`.

### Vehicle (ERATV-KG, UAT)

| Input | ERATV | Property | Types with a value (of 439) |
|---|---|---|---|
| Vehicle type | 1.4, 1.5 | `era:vehicleCategory`, `era:vehicleSubCategory` | 439 |
| Maximum design speed | 4.1.2.1 | `era:maximumDesignSpeed` | 420 |
| Cant deficiency of the authorisation (I_adm) | 4.6.4 | `era:vehicleTypeMaximumSpeedAndCantDeficiency` → `era:vehicleTypeMaximumCantDeficiency` | 235 (`era:assessedCantDeficiency`, 4.6.1: 130) |
| Static axle load: working order, normal, exceptional | 4.5.3.1–3 | `era:staticAxleLoadWorkingOrder`, `…NormalPayload`, `…ExceptionalPayload` | 383, 393, 338 |
| Axle spacing | 4.5.3.4 | `era:axleSpacingDistance` → `era:axleSpacingDistanceA/B/C` | 232 |
| Payload per EN 15528 category (wagons) | 4.5.1 | `era:permissiblePayloadForLineCategory` → category and mass | 84 |
| Number of axles, bogie type | — | `era:numberOfAxles`, `era:numberOfBogies` exist in the ontology | 0: not in ERATV-KG |
| Bqst | — | none | none |
| Gauging, minimum radius, energy supply, wheelset gauge, fire category | 4.x | the same IRIs as RINF | 426, 393, 351, 439, 335 |

Two findings about ERATV:
- **The payload of each line category is now on its own resource,** one category and one mass each, so the
  pairing that the old model lost is back.
- **The categories use two schemes:**
  - 4,451 payloads use `load-capability-line-categories/*`, the RINF scheme, labelled (`/90` = D4, `/60` = C4);
  - 1,227 use `line-category/*` (`C`, `D`, `D5`, `a12` …), which has no labels and is not the scheme that
    RINF's load capability uses. Those can't be compared with RINF without a mapping.

### Parameters with the same IRI on both sides

16 RCC parameters are on RINF tracks and on ERATV types with the same IRI:
- `temperatureRange`, `gaugingProfile`, `minimumHorizontalRadius`, `wheelSetGauge`, `railInclination`;
- `energySupplySystem`, `maxCurrentStandstillPantograph`, `maximumContactWireHeight`, `minimumContactWireHeight`,
  `contactStripMaterial`;
- `etcsSystemCompatibility`, `usesGroup555`, `minVehicleImpedance`, `protectionLegacySystem`, `legacyRadioSystem`,
  `trainDetectionSystemType`.

Since the ERATV-KG reload, the coded ones mostly use the official concepts. Of SNCF Réseau's resources, ERATV
also uses the value of:
- **all of them** for energy supply (18,487), legacy radio (23,677), rail inclination, temperature range,
  Group 555 and wheelset gauge;
- **most of them** for:
  - gauging profile, 76,713 of 92,810;
  - legacy protection, 32,305 of 32,378;
- **part of them** for:
  - contact strip material, 18,487 of 36,974;
  - ETCS system compatibility, 75 of 273;
  - train detection type, 47,354 of 71,031. `train-detection/20` never occurs in ERATV.

These counts span all validity windows.

### Organisations (OCR-KG)

- **Infrastructure manager:** RINF's `era:infrastructureManager` resolves to OCR code 0087, which gives SNCF
  Réseau's legal name, address and VAT number (query `reference-codes/queries/organisation-legal-entities.rq`).
- **Authorisation holders:**
  - **ERATV-KG's 1,083 organisations carry ERATV's own identifiers.** None links to OCR-KG. Only 34 of the
    identifiers equal an OCR code, and that is by coincidence.
  - **So the graphs can't say which railway undertaking or keeper holds a type, or check that against OCR's
    roles.**
  - The `vpa:status` of the French authorisations is empty, so whether an authorisation is in force can't be
    read either.

## 4. What can be automated

| Step | Automatic today | Needs a one-off codification | Stays manual |
|---|---|---|---|
| The route's tracks in force on a date, with their parameters | yes, with RINF's validity rules (window per track; ETCS, train-detection and contact-line objects read their track's window) | | |
| The 16 shared parameters | yes: equality or inclusion of coded values, comparison of numbers (radius, wire heights, current) | the comparison operator per parameter, from Appendix D1 (≤, ≥, ∈) | the 1,227 payloads in the other scheme, until mapped |
| IG02038 vehicle classification | category I/II/III from I_adm (235 types); load category C/D from the axle load (393); locomotive aggressivity from the axle load when Bqst is unknown | the class limits of Annex 3 (LOC420 … LOC620) | Bqst, where known: in test reports, not in ERATV |
| IG02038 track classification | Demaux group from 1.1.1.1.2.4.1 (23,081 tracks) | LGV or classic, by line category and speed | the I/v/L ratio and the rail type: only in `RINF_ARMEMENT.xlsx` |
| IG02038 verdict and speed | | Table 6 and §8–10 as a decision table; the cant-deficiency speed rule | |
| IG02042 classification | the vehicle type and axle loads | the §9 tables | the bogie type and number of axles: not in ERATV-KG |
| IG02042 route | D4/C4 (23,649 tracks) and the 3,675 bridge positions | the class speed ceilings and the extra restrictions at bridges in exception | the signalling diagrams ("Doc Explore") |
| Wagons: payload per line category | yes, for the 84 types that publish it in the RINF scheme | | |
| Documents to read | yes: per track, the documents that apply, with their status | | the 451 braking documents are free text |

Everything in the "codification" column is a table taken from a dated PDF. It has to carry the document's
version and SHA-256 (in `manifest.csv`) and be checked again when SNCF Réseau publishes a new version.

## 5. A pre-check, step by step

Input: an ERATV type (`vt-<EIN>`) and, optionally, one of its configurations; a route as a list of sections of
line; a date.

1. **Vehicle.**
   - Read the type and its parameter sets from ERATV-KG.
   - Check that it has a case for France, as authorising Member State or in the area of use.
   - Report the values that are missing: on 439 types, I_adm is missing for 204 and axle spacing for 207.
2. **Route.** Read the tracks of each section in force on the date, in two phases (resolve the tracks, then
   their parameters in chunks), with the sub-object hops. These are the patterns the repo's RCC tool already
   uses.
3. **Generic D1 checks:** one rule per shared parameter. It gives "compatible", "not compatible", or "not
   decidable" when a value is missing, and names the side and the parameter.
4. **SNCF Réseau's rules:**
   - IG02038 and IG02042 as decision tables, in CSV or RDF, each row citing the section of the document it
     comes from;
   - run by a small engine, in Python or as SPARQL with `VALUES` tables.

   Where an input is missing, the rule gives "to be checked by hand" and names the input: the track
   construction, Bqst, the bogie type.
5. **Documents:** for each track, the IM documents that apply: braking, gauging, train detection, eddy-current
   and magnetic brakes. Each is listed as available, dangling (HTTP 404) or to be fetched by hand.
6. **Output:**
   - one row per track and rule, with the verdict, the speed limit if any, the values used and their sources;
   - a summary per section;
   - as CSV for people, and as RDF with PROV-O for traceability: which graph, which day, which version of
     each document.

Using the repo's existing work:
- the RCC tool's queries, in `scripts/assets/rcc/`;
- RINF's validity rules;
- the ERATV explorer's type and configuration reading.

The pre-check can also be offered as one tool of the proposed ERA MCP server (`era-mcp/`), so an assistant can
run it and show the queries behind each verdict.

## 6. What would make more of it automatic

**SNCF Réseau:**
- **Publish the track construction as RINF data, or the workbook as an `era:Document`.** The workbook is
  written as text in `era:specificInformation`, so RINF can't say it is a document, and it is behind the bot
  filter.
- **Publish the tunnel-safety PDFs as an `era:Document`.** They are given as text in
  `era:nationalRollingStockFireCategory`, where a fire category is expected.
- **Give the load-capability speed.** Every value is 0.
- **Make the documents on www.sncf-reseau.com downloadable** by scripts (348 of them), or deposit them in
  RINF's document service.

**ERA, RINF:**
- **Fix or remove the 119 references whose file is gone** (HTTP 404), 106 of them for the RCC.

**ERA, ERATV:**
- **Publish ERATV-KG on PROD.** It is only on UAT, and its model changed twice in December.
- **Publish the number of axles and the bogie type**, which the ontology already defines.
- **Map the 1,227 payloads in `line-category/*`** onto the load-capability categories.
- **Fill `vpa:status`.**
- **Link authorisation holders to OCR codes.**

**ERA, ontology:**
- **Flag the vehicle-side inputs with `era:usedInRCCCalculations`.** That covers design speed, axle loads,
  cant deficiency, axle spacing and payload. They carry an ERATV index, but not the flag, so a tool that
  follows the flag misses them.
- **Give each RCC parameter its D1 comparison** (vehicle ≤ route, value ∈ set …) as an annotation, so the
  generic checks need no hand-written list.

## 7. Limits of this analysis

- **I read IG02038 in full** and IG02042's §7. I did not codify any table, so the coverage figures say which
  inputs exist, not that a verdict was computed.
- **I didn't read the downloaded gauging (IG02040, FOVEA), train-detection (IG02037) and braking documents**
  beyond their titles.
- **ERATV-KG is UAT data** and may change before it reaches production.
- **Coverage counts a value as present, not as usable.** Over all ERATV-KG resources, the units are mixed:
  - **Static axle loads are mostly in kg:** 3,550 working-order values are over 1,000. About 20 per state are
    under 100, so in tonnes or 0.
  - **Some axle loads are not plausible:** up to 194,100, which looks like a total mass.
  - **Axle spacings are mostly in metres:** 3,321 are under 100, and about 110 per distance are over 1,000,
    so in millimetres.
  - **11 cant deficiencies are over 1,000 mm.**

  A pre-check has to normalise the units and flag implausible values before applying a rule.
