# Proposal: give each route compatibility parameter its D1 comparison

**Status:** proposal to ERA, 22 December 2026. Nothing here is published by ERA.

Under TSI OPE Appendix D1, a railway undertaking checks a vehicle against a route by comparing the
vehicle's authorised values (ERATV) with the route's (RINF). The ERA ontology already says which
properties take part: 87 carry `era:usedInRCCCalculations` true, and each has its RINF index, its ERATV
index, or both. It doesn't say how the two sides are compared. Every route compatibility tool therefore
keeps its own hand-written list: "the vehicle's radius must be at most the route's", "the route's energy
supply must be among the vehicle's", and so on.

This proposal puts that knowledge in the data, so a tool needs no list of its own. It has three parts:
1. **two annotations on the existing properties**, in the ontology;
2. **one resource per comparison**, in a separate graph;
3. **the order of the codes and the code mappings** some comparisons need.

[`../../scripts/d1_compare.py`](../../scripts/d1_compare.py) applies the comparisons. It holds no list of
parameters, only the 12 operators.

## What the ontology has today

Measured on PROD `rinf-plus`, graph `graph/rinf/ontology`, on 22 December 2026:

| Annotation | Properties |
|---|---|
| `era:usedInRCCCalculations` true | 87 |
| `era:rinfIndex` | 331 |
| `era:eratvIndex` | 207 |
| `era:tsiOPEAppendixD2Index` (Route Book) | 70 |
| `era:tsiOPEAppendixD3Index` | 21 |
| a TSI OPE Appendix D1 index | none |
| how a vehicle value is compared with a route value | none |

16 of the RCC properties are the same IRI on both sides, so they carry both indices: `era:gaugingProfile`
(RINF 1.1.1.1.3.1.1, ERATV 4.2.1), `era:energySupplySystem` (1.1.1.2.2.1.2, 4.10.1), and so on. Others
pair two IRIs: `era:maximumPermittedSpeed` with `era:maximumDesignSpeed`,
`era:rollingStockFireCategory` with `era:fireSafetyCategory`.

## The proposal

### 1. In the ontology: two annotations

```turtle
rcc:tsiOPEAppendixD1Index a owl:AnnotationProperty .   # like era:tsiOPEAppendixD2Index
rcc:hasComparison         a owl:AnnotationProperty .   # property → the comparisons that read it

era:energySupplySystem rcc:hasComparison rcck:energy-supply-system .
era:maximumPermittedSpeed rcc:hasComparison rcck:maximum-speed .
era:maximumDesignSpeed rcc:hasComparison rcck:maximum-speed .
```

These are annotations, so the ontology stays in OWL 2 DL and its meaning doesn't change. A tool that
follows `era:usedInRCCCalculations` to a property can follow `rcc:hasComparison` to the rule.
[`ontology-annotations.ttl`](ontology-annotations.ttl) gives them for the 29 properties in the examples,
generated from the comparisons. `rcc:tsiOPEAppendixD1Index` is left empty: it should be filled from
Appendix D1's text (see [What ERA would decide](#what-era-would-decide)).

### 2. In a separate graph: one resource per comparison

```turtle
rcck:energy-supply-system a rcc:Comparison ;
    rdfs:label "Energy supply system"@en ;
    rcc:routeParameter era:energySupplySystem ;           # RINF 1.1.1.2.2.1.2
    rcc:routePath ( era:contactLineSystem era:energySupplySystem ) ;
    rcc:vehicleParameter era:energySupplySystem ;         # ERATV 4.10.1
    rcc:operator rccop:route-subset-of-vehicle ;          # route ⊆ vehicle
    rcc:satisfiedByVehicleValue <…/energy-supply-systems/eratv/autonomous> ;
    rcc:whenRouteMissing rccres:not-applicable .

rcck:eddy-current-brake a rcc:Comparison ;
    rcc:routeParameter era:eddyCurrentBraking ;           # RINF 1.1.1.1.6.2
    rcc:vehicleParameter era:hasEddyCurrentBrake ;        # ERATV 4.7.4.1.1
    rcc:operator rccop:outcome-table ;
    rcc:outcome [ rcc:routeValue ecb:50 ; rcc:result rccres:not-compatible ] ,          # not allowed
                [ rcc:routeValue ecb:20 ; rcc:result rccres:compatible-with-conditions ] , …
```

- **`rcc:routePath`** says how to reach the value from a track, as a SHACL property path. 47 of the 294
  catalogued RINF parameters sit one hop away from the track (on the contact line system, the ETCS, the train detection
  system). A query that looks for them on the track finds nothing and reports no error.
- **`rcc:whenRouteMissing` and `rcc:whenVehicleMissing`** say what a missing value means: nothing to
  check (no contact line), or check by hand (the default).
- **`rcc:noRequirement`** lists route codes that mean there is nothing to check, such as "None" for
  the legacy radio.
- **`rcc:satisfiedByVehicleValue`** lists vehicle codes that meet any route value, such as autonomous
  traction, or the rail inclination "All".

[`comparisons.ttl`](comparisons.ttl) has 23 examples. [`shapes.ttl`](shapes.ttl) keeps them well formed
(one operator, one parameter per side, outcomes only for the outcome table, a route path ending at the
route parameter).

### 3. The order of the codes, and code mappings

Some codes nest: a route cleared for gauge GB1 accepts a vehicle built to G1. `rcc:accepts` says so,
listed closed under transitivity, so a tool needs no reasoner:

```turtle
g:30  rcc:accepts g:70, g:20, g:10, g:40 .   # GC accepts GB1, GB, GA, G1
g:120 rcc:accepts g:40 .                     # FR-3.3 accepts G1
t:30  rcc:accepts t:10 .                     # T3 (−25 to +45 °C) covers T1 (−25 to +40 °C)
fire:10 rcc:accepts fire:eratv\/A, fire:eratv\/B .   # "Requires Cat. A": Cat. A or B
lc:90 rcc:accepts lc:10, lc:20, … lc:80 .   # D4 accepts the EN 15528 categories below it

tds:eratv\/axle-counters skos:exactMatch tds:20 .   # ERATV's "axle counters" = ERA's "wheel detector"
```

[`acceptance.ttl`](acceptance.ttl) has the gauges (from IG02040 §6 and §7, also codified in
[`../../rules/ig02040/`](../../rules/ig02040/)), the temperature ranges (from the
codes' own altLabels), the fire categories, the EN 15528 line categories (by axle load and mass per
metre), and two mappings. Codes compared only among themselves, such as the profiles for low obstacles,
are a `skos:Collection` named by `rcc:dimension`.

**The mapping matters:** ERATV-KG gives axle counters its own code, while RINF uses ERA's "wheel
detector", whose hidden label is `CCSTMS_axleCounter_0`. Without the mapping, every vehicle that
declares axle counters fails on every track with wheel detectors.

## The 12 operators

| Operator | Reads | Example |
|---|---|---|
| vehicle ≤ route | numbers | minimum horizontal radius, minimum contact wire height, max current at standstill |
| vehicle ≥ route | numbers | maximum contact wire height |
| route ⊆ vehicle | codes | energy supply, track gauge, train detection, class B systems, ETCS system compatibility, rail inclination |
| vehicle ⊆ route | codes | contact strip material |
| route ∩ vehicle ≠ ∅ | codes | legacy radio |
| route accepts vehicle | ordered codes | gauging, fire category |
| vehicle accepts route | ordered codes | temperature range |
| route ⇒ vehicle | booleans | GSM-R group 555 |
| outcome table | a boolean and codes | eddy-current brakes |
| sets an operating limit | numbers | maximum speed, cant deficiency |
| lookup | a value per route value | payload per line category |
| document | documents, structured values | vehicle impedance |

The results are those of the IG02037 engine, plus two: compatible, compatible with conditions, check by
hand, not compatible, nothing to check, and operating limit.

## The 23 example comparisons

| Comparison | Route (RINF) | Vehicle (ERATV) | Operator |
|---|---|---|---|
| Minimum horizontal radius | `minimumHorizontalRadius` 1.1.1.1.3.7 | same, 4.8.4 | vehicle ≤ route |
| Maximum contact wire height | `maximumContactWireHeight` 1.1.1.2.2.5 | same, 4.10.5 | vehicle ≥ route |
| Minimum contact wire height | `minimumContactWireHeight` 1.1.1.2.2.6 | same, 4.10.5 | vehicle ≤ route |
| Max current at standstill | `maxCurrentStandstillPantograph` 1.1.1.2.2.3 | same, 4.10.4 | vehicle ≤ route |
| Nominal track gauge | `wheelSetGauge` 1.1.1.1.4.1 | same, 4.1.3 | route ⊆ vehicle |
| Energy supply system | `energySupplySystem` 1.1.1.2.2.1.2 | same, 4.10.1 | route ⊆ vehicle |
| Contact strip material | `contactStripMaterial` 1.1.1.2.3.4 | same, 4.10.10 | vehicle ⊆ route |
| Rail inclination | `railInclination` 1.1.1.1.4.3 | same, 4.6.5 | route ⊆ vehicle |
| Train detection system type | `trainDetectionSystemType` 1.1.1.3.7.1.1 | same, 4.14.1 | route ⊆ vehicle |
| Train protection legacy system | `protectionLegacySystem` 1.1.1.3.5.3 | same, 4.13.1.5 | route ⊆ vehicle |
| Legacy radio | `legacyRadioSystem` 1.1.1.3.6.1 | same, 4.13.2.3 | route ∩ vehicle ≠ ∅ |
| ETCS system compatibility | `etcsSystemCompatibility` 1.1.1.3.2.9 | same, 4.13.1.8 | route ⊆ vehicle |
| GSM-R group 555 | `usesGroup555` 1.1.1.3.3.4 | same, 4.13.2.12 | route ⇒ vehicle |
| Gauging | `gaugingProfile` 1.1.1.1.3.1.1 | same, 4.2.1 | route accepts vehicle |
| Temperature range | `temperatureRange` 1.1.1.1.2.6 | same, 4.3.1 | vehicle accepts route |
| Fire category | `rollingStockFireCategory` 1.1.1.1.8.10 | `fireSafetyCategory` 4.4.1 | route accepts vehicle |
| Vertical radius, crest | `minimumVerticalRadius` 1.2.2.0.3.3 | `minimumConvexVerticalRadius` 4.8.5 | vehicle ≤ route |
| Vertical radius, hollow | `minimumVerticalRadius` 1.2.2.0.3.3 | `minimumConcaveVerticalRadius` 4.8.6 | vehicle ≤ route |
| Eddy-current brakes | `eddyCurrentBraking` 1.1.1.1.6.2 | `hasEddyCurrentBrake` 4.7.4.1.1 | outcome table |
| Maximum speed | `maximumPermittedSpeed` 1.1.1.1.2.5 | `maximumDesignSpeed` 4.1.2.1 | operating limit |
| Cant deficiency | `cantDeficiency` 1.1.1.1.4.2 | `vehicleTypeMaximumCantDeficiency` 4.6.4 | operating limit |
| Load capability | `trackLoadCapability` 1.1.1.1.2.4 | `permissiblePayloadForLineCategory` 4.5.1 | lookup |
| Vehicle impedance | `minVehicleImpedance` 1.1.1.3.4.2.2 | same, 4.14.2.17 | document |

Where a property has a second RINF index, at operational points or on sidings, the table gives the first.

## Worked example: a Régiolis on an SNCF Réseau track

Vehicle type `vt-13-271-0001-0-001-001` "B84800 - REGIOLIS 4 caisses" (UAT ERATV-KG, first parameter set),
on track `track/ea240dfd8a` "Voie 2" of the section "Faisceau Garages Impair - Le Quesnoy" (PROD RINF,
SNCF Réseau, in force on 22 December 2026). The values are in [`worked-example.json`](worked-example.json).

| Comparison | Route | Vehicle | Result |
|---|---|---|---|
| Gauging | GB1, FR-3.3, GI2 | G1 | compatible: GB1 accepts G1; the vehicle states no low-obstacle profile |
| Energy supply | AC 25 kV 50 Hz | AC 25 kV, DC 1.5 kV (FR), autonomous | compatible |
| Contact wire height | 5.0–6.2 m | 4.5–6.63 m | compatible |
| Contact strip | impregnated carbon, plain carbon | plain carbon | compatible |
| Horizontal radius | 99,999 m | 96 m | compatible |
| Track gauge, rail inclination | 1435, 1/20 | 1435, 1/20 | compatible |
| Temperature range | T1 | T3 | compatible: T3 covers T1 |
| Class B protection | KVB, Crocodile | Crocodile, KVB | compatible |
| Legacy radio, group 555, ETCS, eddy-current brakes | None, false, no ETCS, not allowed | None, true, ESC-FR-01/22, no brake | nothing to check |
| Fire category, vertical radius | not read on a running track (tunnels, sidings) | Cat. A, 500 m | nothing to check |
| Maximum speed | 140 km/h | 160 km/h | operating limit: 140 km/h |
| Train detection | track circuit, wheel detector, loop | track circuit, axle counters | **not compatible: the vehicle doesn't declare loops** |
| Cant deficiency | 0 mm | not published | check by hand |
| Max current at standstill | not published (25 kV line) | not in this configuration | check by hand |
| Load capability, impedance | | | check by hand: no rule reads them yet |

Run it with `python3 rcc-sncf-reseau/scripts/d1_compare.py example`, or on any pair with
`d1_compare.py live <vehicle type IRI> <track IRI>`.

**What the example shows:**
- **Most of the check is mechanical once the operator is data.** 10 of the 23 comparisons give a
  definite "compatible", and 7 more "nothing to check".
- **The one failure comes from the data, and needs a person.** The track declares "Loop" detection, and
  the vehicle type doesn't. The rule is right. Whether a garage track at Le Quesnoy really has loop
  detection is for SNCF Réseau to confirm.
- **Without the axle-counter mapping there would be a second failure.**
- **Placeholders pass silently.** The track's radius of 99,999 m, and its cant deficiency of 0, look like
  "not applicable" written as numbers. A comparison can't tell them from real values.

## Reused terms, and OWL 2 DL

No file uses `owl:imports`. Each declares the external terms it uses: `vocabulary.ttl` the SKOS and DCTERMS
terms and `vs:term_status`; `comparisons.ttl` and `acceptance.ttl` the SKOS and DCTERMS terms they use;
`ontology-annotations.ttl` the annotation property `rcc:hasComparison`. The `rcc:` terms are declared in
`vocabulary.ttl`. Where the ERA ontology v4.0.2 declares a term (`skos:notation` and `dct:description` as datatype
properties, `skos:Concept` as a class), the declaration is the same, so merging adds no clash.

Checked with ROBOT (`validate-profile --profile DL`), each set loaded as one graph: `vocabulary.ttl` alone,
`ontology-annotations.ttl` alone, the vocabulary with `comparisons.ttl` or with `acceptance.ttl`, and all four files
are in OWL 2 DL. Merged into the ERA ontology v4.0.2 they add no violation to the ten the ontology has on its own
(`rdf:List`, `rdf:Bag`, `rdfs:member`, `owl:versionIRI`).

## Why the rules are data and not OWL axioms

A comparison is a rule a tool applies to one vehicle and one route, under the closed-world assumption:
a missing value means "check by hand", not "unknown". OWL can't say that, and axioms such as
`owl:propertyChainAxiom` would change what the ontology means for every user. So:
- the ontology only gains annotations;
- the comparisons, the code order and the mappings are data in their own graph;
- SHACL checks that the data is well formed, and could check a vehicle against a route once the two are
  in one graph.

## What ERA would decide

- **Confirm each operator against Appendix D1's text.** The operators here follow from what each
  parameter means, and for gauging from SNCF Réseau's IG02040 §6. EUR-Lex wouldn't serve the text of
  Regulation (EU) 2023/1693 when this was written, so no row was checked against it, and
  `rcc:tsiOPEAppendixD1Index` is still to fill.
- **Namespace.** The terms use the `dy6` pattern for non-regulated extensions. The D1 index belongs next
  to the D2 and D3 indices in the core.
- **Configurations.** The vehicle values are the type's plus one parameter set's. Whether a type is
  compatible when one configuration is, or only when all are, is for Appendix D1 and the operator to say.
- **Class B systems with ETCS.** Whether a vehicle with ETCS needs a track's class B systems when the
  track also has ETCS is left out.
- **Structured values.** Vehicle impedance and payload per line category need numbers per frequency,
  and payloads paired with their categories. ERATV-KG publishes the categories and masses as two
  unordered sets.
- **Codes ERATV-KG mints.** The fire categories `eratv/A` and `eratv/B` are not in ERA's SKOS. The
  published codes are `eratv/10` and `eratv/20`, mapped here with `skos:exactMatch`.

## Files

| File | What |
|---|---|
| [`vocabulary.ttl`](vocabulary.ttl) | the terms, the 12 operators and the 6 results |
| [`comparisons.ttl`](comparisons.ttl) | the 23 example comparisons |
| [`acceptance.ttl`](acceptance.ttl) | the code order and the code mappings |
| [`ontology-annotations.ttl`](ontology-annotations.ttl) | `rcc:hasComparison` on the 29 ERA properties, generated |
| [`shapes.ttl`](shapes.ttl) | SHACL for the comparison data |
| [`worked-example.json`](worked-example.json) | the Régiolis and Le Quesnoy values, as measured |
| [`../../scripts/d1_compare.py`](../../scripts/d1_compare.py) | applies the comparisons (needs rdflib) |
| [`../../tests/test_d1_comparisons.py`](../../tests/test_d1_comparisons.py) | 19 tests: SHACL on the examples and on malformed comparisons, the declarations of reused terms, the order, each operator, the worked example |
| [`../../tests/d1_live_check.py`](../../tests/d1_live_check.py) | checks every property and code against ERA's published ontology and SKOS |
