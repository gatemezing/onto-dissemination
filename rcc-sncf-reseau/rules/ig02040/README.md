# IG02040 as data

[IG02040](source.json) is SNCF Réseau's procedure for checking a vehicle's gauge against the "gauging items" of
its lines: version 02 of 15 November 2021, applicable from 1 December 2021. RINF gives it under 1.1.1.1.3.1.3 and
1.2.1.0.3.6 (`era:gaugingTransversalDocument`), as two documents with the same file.

The files here hold its decision steps, the nesting of the gauges and Annex A as CSV, transcribed from the PDF
(SHA-256 in `source.json`). The engine, [`scripts/ig02040.py`](../../scripts/ig02040.py), applies them to one
vehicle on one track, item by item. The tests, [`tests/test_ig02040.py`](../../tests/test_ig02040.py), check the
tables and the engine. IG02040 has no worked examples, so the test cases follow its figures and sections.

- **No rules invented.** Every row cites its section or figure. Where the document gives no order between two
  gauges, the engine says "manual".
- **Not a replacement.** The railway undertaking still makes the check (TSI OPE Appendix D1), and the studies the
  procedure asks for (EN 15273) are its own.

```sh
python3 -m unittest discover -s rcc-sncf-reseau/tests -v     # 20 tests for IG02040
python3 rcc-sncf-reseau/scripts/ig02040.py check '{"vehicle": {"gauging_profiles": ["G1", "GI2"], "exceeds_gmc": false}, "track": {"gauging_profiles": ["GB1", "FR-3.3", "GI2"], "check_locations": []}}'
python3 rcc-sncf-reseau/scripts/ig02040.py annex-a           # ERATV types (UAT) whose names match Annex A
```

## The procedure

There are four items, each checked on its own: high obstacles (§6, more than 400 mm above the running surface),
low obstacles (§7, up to 400 mm), track centres (§8) and platforms (§9). Figures 2 to 5 give the same steps for
each:

1. **The reference profile.** The vehicle's (ERATV 4.2.1) must be within the route's (RINF 1.1.1.1.3.1.1,
   1.2.1.0.3.4). If not, the vehicle is refused.
2. **Case 1: the vehicle's effective construction gauge (GEC) stays within its maximum construction gauge (GMC)
   when moving.** The profile comparison is then the only check.
3. **Case 2: the GEC exceeds the GMC.** Where the route has critical points for the item, a specific study must show
   clearance. The margin is 30 mm, or 10 mm at platforms. For track centres, the adjacent track holds a vehicle
   filling the line's limit verification gauge (GVL). Interference means refused.
4. **Annex A.** A vehicle in it is accepted. A vehicle not in it also needs a study against the line's GVL, on data
   SNCF Réseau sends on request ("point 2").

## Files

| File | From | What |
|---|---|---|
| `items.csv` | §6–§9, Figures 2–5 | the four items: scope, the study of case 2, its margin (30 or 10 mm), the RINF parameters that locate and describe the critical points, and which family of gauges the profile comparison reads |
| `flow.csv` | Figures 2–5, Cas n°1 and n°2 | the decision steps, the same for every item, with their outcomes |
| `profile_nesting.csv` | §6 (p. 6) | GC ⊃ GB1 ⊃ GB ⊃ GA ⊃ G1 "at the same speed and in the same conditions", and FR3.3 ⊃ G1, with ERA's gauging concepts |
| `low_gauges.csv` | §7 (p. 6) | the two low gauges of the network: "Classique" (GI1, GI2) and rolling motorways (GI3) |
| `annex_a.csv` | Annex A (p. 14) | the 19 entries, their series, and a pattern to find them in ERATV type names |
| `source.json` | | the document: version, RINF IRIs, URLs, SHA-256 |

Page numbers are the document's own, from its table of contents: PDF page = document page + 4.

[`proposals/d1-comparisons/acceptance.ttl`](../../proposals/d1-comparisons/acceptance.ttl) holds the same nesting as
`rcc:accepts`; a test checks that the two agree.

## Choices the document leaves open

- **Which gauges an item compares.** §7 names its own gauges, the low ones, so the low-obstacle item compares those.
  The other three items compare the other gauges, with §6's nesting. §6 puts high obstacles above 400 mm, and
  platforms are there too.
- **Classique and GI3.** §7 says Classique covers GI1 and GI2, and that rolling motorways are GI3. So a route in GI1
  or GI2 accepts a vehicle in GI1 or GI2. Between Classique and GI3 the document gives no order: "manual".
- **Gauges §6 doesn't relate** (FR3.3 and GA, or a gauge outside §6 such as G2) give "manual", not "not
  compatible". A vehicle whose gauge contains the route's (GB on a G1 route) is refused.
- **RINF's check locations don't say which item they concern.** A location on the track sends every item of a
  vehicle that exceeds its GMC to the study.
- **Annex A is the list of vehicles that exceed their GMC**, as its title says. So a vehicle in it is taken to be in
  case 2.
- **Annex A is matched on ERATV type names, which are free text.** A match is reported, to be confirmed, and decides
  nothing. On 28 December 2026 the patterns find 62 of the 439 French types, for 10 of the 19 entries (AGC 10,
  MI 79 1, Francilien 4, TER 2N NG 5, TGV 31, Velaro D 4, X TER 1, Z 8100 1, Z TER 4, BB 7200 2). The TGV pattern
  takes only the six variants the entry names (A, R, POS, Duplex, Dasye, 2N2), so TGV M and Thalys aren't matched,
  and nor is a TGV named only by its series number.

## What the document itself leaves unclear

- **Z 8100 is listed twice**, as "MI 79 (Z 8100)" and as "Z 8100".
- **Every page footer reads "IG0204 – Version 02 du 22-10-2021"**, while the cover and the identification sheet give
  version 02 of 15 November 2021. The identification sheet prints the date as "15-11-202121".
- **The RINF copy is marked "COPIE non tenue à jour du 20/05/2022"**: it isn't kept up to date.

## Inputs neither register holds

- **Whether the vehicle exceeds its GMC when moving.** ERATV has no such parameter, and it decides case 1 or 2.
- **Membership of Annex A**, except through the type name.
- **The studies themselves**: the swept envelopes (EN 15273), and for vehicles outside Annex A the line's GVL, which
  SNCF Réseau sends on request.
- **The critical points' descriptions.** RINF 1.1.1.1.3.1.3 and 1.2.1.0.3.6 point to IG02040 itself and to
  FOVEA.zip, whose detailed profiles can't be read (see the analysis).
