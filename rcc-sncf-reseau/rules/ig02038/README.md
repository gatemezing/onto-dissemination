# IG02038 as data

[IG02038](source.json) is SNCF Réseau's procedure for checking that a vehicle is compatible with the track
construction (*armement de voie*): version 03 of 11 January 2022, applicable from 25 January 2022. RINF names it
under 1.1.1.1.2.4.4 (`era:compatibilityProcedureDocument`) on 23,676 running tracks.

The files here hold its tables as CSV, transcribed cell by cell from the PDF (SHA-256 in `source.json`).
[`scripts/ig02038.py`](../../scripts/ig02038.py) applies them to one vehicle on one stretch of track, and
[`tests/test_ig02038.py`](../../tests/test_ig02038.py) checks the tables and the engine against every worked
example in the document.

- **No rules invented:** every row cites its table or section. Where the document leaves a choice open, the
  engine's choice is stated below and checked against the examples.
- **Not a replacement:** the railway undertaking still makes the check (TSI OPE Appendix D1). The engine does not
  know the RT (*Renseignements Techniques*): where the procedure reads a speed from the RT, the result says so.

```sh
python3 -m unittest discover -s rcc-sncf-reseau/tests -v     # 21 tests
python3 rcc-sncf-reseau/scripts/ig02038.py examples          # the worked examples of §11
python3 rcc-sncf-reseau/scripts/ig02038.py check '{"vehicle": {"type": "wagon", "axle_mass_t": 22.5, "max_speed_kmh": 120, "iadm_mm": 130}, "track": {"rinf_group": "1", "rinf_line_load": "C4", "radius_m": 0}}'
```

## Files

| File | Table in IG02038 | What |
|---|---|---|
| `demaux_groups.csv` | Table 2 | Demaux group from the ratio I/v/L (mm²), with the value RINF 1.1.1.1.2.4.1 uses for it (`3-` = 3 bas …) |
| `sleeper_spacing.csv` | Table 1 | sleeper spacing L from the laying (LRS, BN-JC, BN-JA): `L = 1000 / (N − k / B)` |
| `rail_profiles.csv` | Annex 1 | 49 Vignole and 12 double-headed (DC) profiles: I/v at half wear (cm³) and linear mass (kg/m), with every name the document gives a profile |
| `running_categories.csv` | §6.3, Table 3 | categories I, II and III from the cant deficiency of the authorisation (I_adm); the operating limits of Table 3, which the document gives "for information" |
| `lgv_cat3_cant_limits.csv` | Table 4 | operating limits for category III on high-speed lines (LGV) above 220 km/h; not used by the engine |
| `load_categories.csv` | Table 5 | load C (≤ 20 t per axle) and D (≤ 22.5 t), in MND |
| `line_load_aptitude.csv` | §6.6, §8.5 | the RINF 1.1.1.1.2.4 categories SNCF Réseau publishes (D4, C4) and the loads they accept |
| `loco_classes.csv` | Annex 3 (Table 35), §6.5, §6.7 | locomotive classes LOC4_17 … LOC6_21: axle mass, reference Bqst at 130 and 150 mm, aggressivity |
| `loco_conditions.csv` | Tables 7–10 | locomotives on Demaux groups 1 to 4 bas, one row per cell: Vmax, limits (speed, I max, small radius), hauled only at 30 km/h, forbidden, or Table 36/37 |
| `complementary_conditions.csv` | Tables 36–37 (Annexes 4–5) | the extra conditions those cells refer to, in the order to read them |
| `lgv_axle_mass.csv` | Table 11 | on an LGV above 220 km/h, the largest axle mass in MND for each speed |
| `overview.csv` | Table 6 | the summary matrix: vehicle type × line class → compatible, conditional, not compatible |
| `composition_codes.csv` | Annex 2 (Table 34) | the composition codes of each running category |
| `parameters.csv` | §6.2–§10 | single values: Bqst thresholds, axle-mass limits, 220 km/h, 11.8, 30 km/h |
| `examples.json` | §6.3, §6.4, §11 | the document's worked examples, with their inputs and results: the test cases |
| `inputs.csv` | | where each input comes from in RINF and ERATV-KG, and which ones neither holds |
| `vehicle_types.csv` | | ERATV's vehicle subcategories mapped to the procedure's five vehicle types; most mappings are marked "assumed" |

Conventions:
- Decimal commas are written as points.
- Merged cells are repeated on each row they cover.
- Page numbers are the document's own; PDF page = document page + 6. The annexes have no page numbers.

## How the engine reads the procedure

1. **Classify the vehicle.**
   - Running category from I_adm (§6.3).
   - Load category from the axle mass in MND, for wagons and track maintenance vehicles (Table 5).
   - Locomotive class and aggressivity, from Bqst when it is known, otherwise from the axle mass in MNO rounded up
     to the next class (§6.4, §6.5, Table 35).
2. **Classify the track.**
   - The Demaux group as RINF gives it.
   - When the profile, laying and sleeper count are known, also the ratio I/v/L (Table 1, Annex 1, Table 2).
     If RINF and the ratio disagree, RINF is used and the result says so.
3. **Load D.** A wagon or track maintenance vehicle in load D needs a line apt to load D. The line's RINF
   category must accept D, on every line class (Table 6).
4. **Apply the line class.**
   - **LGV (§10):** above 220 km/h, Table 11 caps the speed by axle mass. Above every mass in the table, the cap
     is 220 km/h.
   - **Demaux groups 4 haut and 5 (§9):** no restriction.
   - **Groups 1 to 4 bas (§8):** for a locomotive, the cell of Table 7, 8, 9 or 10. A "see Table 36/37" cell
     reads that table's rows from the top and takes the first whose conditions the track meets (§11.1.4,
     *déclasser*). A row whose tonnage condition can't be checked is skipped. Other vehicles have no
     restriction.
5. **Speed and I max.**
   - I max is the least of I_adm and the Demaux limits.
   - In a curve, the line's operating limit (RINF 1.1.1.1.4.2) also applies. The speed is then
     `V = √(R / 11.8 × (I max + dp))` (§6.2).
   - The speed reported is the least of that, the authorised speed and the table's limits. It is never above
     the RT speed for the vehicle's category or composition code.

Verdicts:
- `compatible`
- `compatible_with_restrictions`: a table or §10 limits the speed or the cant deficiency;
- `hauled_only`: "en véhicule à 30 km/h";
- `not_compatible`
- `manual`: an input is missing, or the case is outside the tables. The result lists what is missing.

Two choices the document leaves open:
- **The ratio is rounded to the nearest mm²** before the tables. The only worked value, 134.4 → 134 in example 1,
  fits rounding and truncation alike.
- **The speed from the cant deficiency is rounded down to 5 km/h.** The document reads that speed from the RT, and
  its four examples that give it are what the formula gives rounded down to 5 km/h: 80, 205, 210 and 205 km/h.

## The worked examples

| Example | Vehicle | Result | Document |
|---|---|---|---|
| 1 | locomotive LOC4_18 (low), group 1, Vignole | restricted, 40 km/h, I max 70 mm (Table 36, row 2) | 40 km/h, 70 mm |
| 2 | locomotive LOC4_20 (low), group 5, curve R 365 m | compatible, 80 km/h | 80 km/h |
| 3 | locomotive LOC6_21 (high, Bqst 165 kN), group 2, DC | not compatible (Table 10) | not admitted |
| 4 | multiple unit, category II, group 5, R 2,169 m | compatible, 205 km/h | 205 km/h |
| 5 | multiple unit, category III, same track | compatible, 210 km/h | 210 km/h |
| 6 | coach, category II, same track | compatible, 200 km/h (authorised speed) | 200 km/h |
| 7 | wagon in load C, group 5, D4 | compatible, at most 120 km/h | 80 km/h for an MA80 train, from the RT |
| 8 | wagon in load D, group 3 haut, D4 | compatible, at most 120 km/h | 40 km/h, from the RT |
| 9 | wagon in load D, C4 line | not compatible | forbidden |
| 10 | track maintenance vehicle in load D, D4 | compatible, at most 100 km/h | 80 km/h, from the RT |
| 11 | multiple unit, category III, LGV, 19.5 t per axle | restricted, 270 km/h (Table 11) | 270 km/h |

In examples 7, 8 and 10 the document takes the speed from the RT of a real line. The engine can only give the
vehicle's authorised speed as the upper bound.

## What the document itself leaves unclear

- **Group 1 starts at two different ratios.** Table 2 starts it at 100 mm², Tables 7 to 10 at 120 mm². Between
  100 and 119 mm² no table applies, and the engine answers `manual`.
- **Table 37's last row reads "141 à 178".** Everywhere else group 2 ends at 179 mm².
- **Table 36's caption says "I/v/L < 271 mm²".** Its rows are reached only from group 1 (120 to 140 mm²).
- **Example 9 cites §9.4,** the section for groups 4 haut and 5, for a wagon on a group 1 line. The rule (load D
  needs a line apt to D) is the same in §8.5.
- **Table 32 is captioned "automoteur A 1111"** for the vehicle A 3333 of example 11.
- **No outcome is given when no row of Table 36 or 37 is met.** The engine answers `manual`; it does not answer
  forbidden.

## Inputs neither register holds

See `inputs.csv`. In short:
- **From RINF:** the Demaux group, the line's cant deficiency and the load category (D4 or C4).
- **Track construction:** the rail profile, laying, sleeper count, bar length and monthly freight tonnage are only
  in the workbook `RINF_ARMEMENT.xlsx` that RINF 1.1.1.1.3.5.1 points to. Curve radius and prescribed cant are
  not in RINF per curve.
- **From ERATV:** the vehicle type, I_adm, speed and axle masses. ERATV gives design masses (MND), so MNO, the
  operational mass that IG02038 asks for locomotives, is approximated by MND.
- **In neither register:**
  - the number of axles, which the ontology defines but ERATV-KG doesn't publish;
  - Bqst, which comes from the test report, though the axle mass may replace it.
