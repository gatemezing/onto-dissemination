# IG02037 as data

[IG02037](source.json) is SNCF Réseau's procedure for checking that a vehicle is compatible with the
train-detection equipment of its lines: version 02 of 1 February 2022, applicable from 14 February 2022. RINF
gives it under 1.1.1.3.7.1.3 (`era:trainDetectionSystemSpecificCheckDocument`) and 1.1.1.1.6.4
(`era:eddyCurrentBrakingConditionsDocument`).

The files here hold its five checks as CSV, transcribed from the PDF (SHA-256 in `source.json`). The engine,
[`scripts/ig02037.py`](../../scripts/ig02037.py), applies them to one vehicle on one track. The tests,
[`tests/test_ig02037.py`](../../tests/test_ig02037.py), check both against the document's worked examples.

- **No rules invented.** Every row cites its section. Where a RINF value has no rule in IG02037, the engine says
  "manual" and names the value.
- **Not a replacement.** The railway undertaking still makes the check (TSI OPE Appendix D1).

```sh
python3 -m unittest discover -s rcc-sncf-reseau/tests -v     # 17 tests for IG02037
python3 rcc-sncf-reseau/scripts/ig02037.py examples          # the worked examples of §5 to §7
python3 rcc-sncf-reseau/scripts/ig02037.py check '{"vehicle": {"series_family": "AGC"}, "track": {"detection_limitation": true}}'
```

[`queries/ig02037-route-facts.rq`](../../queries/ig02037-route-facts.rq) reads the RINF side for all of SNCF
Réseau's running tracks in force: 31,728 tracks in about 5 seconds (22 December 2026).

## The five checks

| § | Applies to | Not compatible where (RINF) | Remedy |
|---|---|---|---|
| 5.1 | ATER, AGC, Régiolis | detection limitation "Y+1" (1.1.1.3.7.1.4) | a specific study by SNCF Réseau |
| 6.1 | a powered train line (UIC 552) | DC track circuits (1.1.1.3.7.1.2 `FR_TC_140`) | run with the train line unpowered: the engine gives "compatible with conditions" |
| 6.2 | below 0.3 Ω at 50 Hz, for the whole train: 1/Σ(1/Zᵢ) | 50 Hz track circuits (`FR_TC_100`) | none given |
| 7.1 | not shown compatible with Zp30H/Zp30K | Zp30H/Zp30K (`FR_AC_110`) | tests under Directive 2016/797 Art. 23(2) |
| 7.2 | eddy-current brakes used in braking | 1.1.1.1.6.2 "not allowed" (`/50`); "allowed under conditions" (`/20`) only for the brake design of §7.2 | the conditions of 1.1.1.1.6.4; another design needs a study |

## Files

| File | From | What |
|---|---|---|
| `checks.csv` | §5–§7 | the five checks: who they apply to, where they fail, the risk and the remedy |
| `route_values.csv` | §5.1.1, §6.1.1, §6.2.1, §7.1.1, §7.2.1 | the RINF property path and concept each check reads, and what each value means |
| `series.csv` | §5.1.1 | the three families of §5.1, with a pattern to find them in ERATV type names |
| `eddy_current_brake_design.csv` | §7.2, §7.2.1 | the one brake design LGV Est and Rhin-Rhône accept: 8 coils, 180 mm apart, 1,508 mm long, 130 mm wide, 20 to 95 A |
| `parameters.csv` | §6.2, §7.1, §7.2 | 0.3 Ω at 50 Hz; the presumption for vehicles authorised after 2004; the two lines; ERA/ERTMS/033281 v2.0 |
| `examples.json` | §4–§7 | the fictitious "RFN Express" on the study line, and the impedance example of §6.2 |
| `source.json` | | the document: version, RINF IRIs, URL, SHA-256 |

## Choices the document leaves open

- **Families are matched on ERATV type names.** Names are free text, so a match is reported as "confirm it". Only
  the AGC pattern has series numbers, taken from IG02040 Annex A; IG02037 itself gives only "all series" for AGC
  and Régiolis.
- **The 2004 presumption applies to one vehicle only.** §6.2 says vehicles authorised after 2004 don't have a low
  impedance. A train of several units can still be below 0.3 Ω (four units of 0.9 Ω make 0.225 Ω). So for a
  train the engine needs every unit's impedance.
- **ERATV's impedance text is parsed** ("0,98 for 50Hz", "000000.980000 Ohm per 000050.000000 Hz", "0.628").
  A value of 0 reads as "not given". A value at another frequency, or with no number, makes check 6.2 manual.
- **Eddy-current values SNCF Réseau doesn't use** (`/10`, `/30`, `/40`) give "manual": IG02037 has no rule for them.
  So do specific checks of 1.1.1.3.7.1.2 that it doesn't cover (`FR_TC_110`, `FR_TC_120`, `FR_TC_130`, `FR_AC_100`).
- **On a classic line with no 1.1.1.1.6.2 value**, a vehicle with eddy-current brakes is not compatible (§7.2: "jugé
  incompatible avec toutes les lignes classiques").

## In the document

- **The RINF copy is marked "COPIE non tenue à jour du 20/05/2022"**, an uncontrolled copy of that date.
- **"Y+1" stands for "yes".** §5.1.1 explains that RINF's application could not show "OUI". In RINF-KG the value is a
  resource with `era:frenchTrainDetectionSystemLimitationApplicable true`, so the workaround is no longer needed
  to read it. SNCF Réseau gives it the number `train-detection-numbers/1` ("tonnage below 15,000 t/day/track") on
  all 576 tracks.
- **§7.1 has no worked example.**
