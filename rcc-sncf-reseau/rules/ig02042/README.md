# IG02042 as data

[IG02042](source.json) is SNCF Réseau's procedure for checking that a vehicle is compatible with the railway
bridges of its lines: version 02 of 11 October 2021, applicable from 2 November 2021. RINF gives it under
1.1.1.1.2.4.4 (`era:compatibilityProcedureDocument`).

The files here hold its tables as CSV, transcribed from the PDF (SHA-256 in `source.json`) and compared with its
page images. The engine, [`scripts/ig02042.py`](../../scripts/ig02042.py), applies them to one vehicle, or one
train, on one track. The tests, [`tests/test_ig02042.py`](../../tests/test_ig02042.py), check both against the
document's six worked examples.

- **No rules invented.** Every row cites its table or section. Where an input is missing, or IG02042 has no rule,
  the engine says "manual" and names what it lacks.
- **Not a replacement.** The railway undertaking still makes the check (TSI OPE Appendix D1).

```sh
python3 -m unittest discover -s rcc-sncf-reseau/tests -v     # 18 tests for IG02042
python3 rcc-sncf-reseau/scripts/ig02042.py examples          # the worked examples of §10 and §11
python3 rcc-sncf-reseau/scripts/ig02042_screen.py            # every French ERATV type and SNCF Réseau track, live
```

## How the check works

1. **Class** (Table 2): coach `VOIT`, locomotive `LOC`, multiple unit `AUTOM`, wagon or special vehicle `WAG`.
2. **Level 1, 2 or 3** (§9): the lowest whose limits all hold, for the type of bogie. The limits are on the load of
   the heaviest axle (3 % tolerance) and on the axle distances. Wagons are classed on distances only.
3. **Speed ceiling** (Table 12), by class, level and line category C4 or D4. Only `AUTOM_1` may run at line speed
   above 220 km/h. `LOC_3`, and wagons with load D, are not allowed on C4 lines.
4. **Bridges in exception** (RINF 1.1.1.1.2.4.3, Table 13): the vehicle runs there as a train of a stricter
   composition index, for example ME120. The speed itself is on the signalling diagrams, which RINF doesn't have.
   Wagons and special vehicles are exempt.
5. **A vehicle that fits no level** (§7.4) runs by its EN 15528 category: as MA80, or not at all (Table 16).

## Files

| File | From | What |
|---|---|---|
| `vehicle_classes.csv` | Tables 2, 8 | kind of vehicle → class, and the load states to use |
| `levels.csv` | §9.1–§9.5 | the limits of each level, one row per class, bogie type, level and variant |
| `special_vehicle_loads.csv` | Table 20 | load category A to D of a special vehicle |
| `speed_ceilings.csv` | Table 12 | ceiling per class, level, load and line category |
| `exception_bridges.csv` | Table 13 | composition index on the bridges in exception |
| `composition_indices.csv` | Table 13 | those indices from least to most restrictive |
| `en15528_conditions.csv` | Table 16 | conditions for vehicles IG02042 can't classify |
| `parameters.csv` | §4, §7.2.2, §7.4.1, §9.5 | 3 %, 22.6 t, 220 km/h, 80 km/h |
| `route_values.csv` | Table 3 | the RINF concepts for C4 and D4 |
| `eratv_kinds.csv` | **not from IG02042** | our mapping of ERATV's vehicle subcategories to its kinds of vehicle |
| `examples.json` | §10, §11 | the six worked examples, with the results the document gives |
| `source.json` | | the document: version, RINF IRI, URL, SHA-256 |

## Choices the document leaves open

- **The order of the composition indices** is read from Table 13, where a higher level, or C4 instead of D4, is never
  less strict. IG02042 states only that ME120 is stricter than V160.
- **`LOC_n` with CC bogies** keeps the label `LOC_n`. The document writes `LOC_2_CC` in its example.
- **Bogie types with no table**, such as a multiple unit with `Mixte` or a special vehicle with `CC`, count as "not
  classable", so the EN 15528 category decides. The units with mixed end bogies in Figures 9 and 10 are entered under
  their repeated bogie, SA or AB.
- **EN 15528 categories missing from Table 16** (such as D1 or E1) give "manual".

## In the document

- **Table 20's row is headed "Pmax en MVD"**, but its caption and §9.5 say MXD. MXD is used here.
- **Table 20 stops at 22.0 t**, which is 22.66 t with the 3 % tolerance, while §9.5 says 22.6 t with the tolerance
  included. The stricter 22.6 t is used.
- **Example 4 writes the limit of `AUTOM_2` as Dc ≤ 28**, and its tables write "7 ≤ b" for c. §9.3.2 has 29 and
  "7 ≤ c", which are used. The result doesn't change.
- **§6 says the bridges in exception are only on classic lines.** In RINF, 13 SNCF Réseau tracks above 220 km/h have
  some (23 December 2026).
