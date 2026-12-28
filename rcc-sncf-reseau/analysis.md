# Automating SNCF Réseau's route compatibility check from RINF, OCR and ERATV

Measured on 22 December 2026:
- RINF and OCR-KG on PROD (`graph.data.era.europa.eu`);
- ERATV-KG on UAT (`graph.uat.data.test-era.europa.eu`), the only ERATV-KG that answers anonymous queries.

RINF counts are of resources in force that day. The runs of IG02038's engine and IG02040's Annex A search were
made on 28 December 2026 (tracks in force on 23 December).

## 1. In short

- **About two thirds of the check can be computed from the three graphs today.**
  - **Route:** SNCF Réseau publishes 69 of the 79 RINF parameters flagged for the RCC, and the inputs its
    procedures name:
    - for the track and bridges: the Demaux group, the cant deficiency, the EN 15528 line category and the
      bridges to check;
    - for gauging: the reference profiles and 20,484 points to check;
    - for train detection: the track circuits and detectors to check, and the sections with a detection
      limitation;
    - for brakes: where eddy-current and magnetic brakes may be used.
  - **Vehicle:** ERATV-KG has, for most of the 439 types that can be authorised in France, the inputs the
    procedures take from ERATV: category, design speed, static axle loads, gauging, energy supply.
  - **Shared parameters:** 16 RCC parameters use the same IRI on both sides, so those comparisons need no mapping.
- **The rest needs three things the graphs don't give:**
  1. **SNCF Réseau's rules, written as data.** IG02038 and IG02042 are PDFs, and their decision tables (Demaux
     groups, locomotive classes, bridge classes AUTOM/VOIT/LOC/WAG 1–3) must be codified once, by hand, and
     re-checked at each new version. IG02038's are now codified in [rules/ig02038/](rules/ig02038/): the
     engine reproduces the document's 11 worked examples, and has been run on every French ERATV type and every
     SNCF Réseau track. IG02037's five train-detection checks are codified in [rules/ig02037/](rules/ig02037/),
     IG02040's gauging steps, gauge nesting and Annex A in [rules/ig02040/](rules/ig02040/), and IG02042's bridge
     tables in [rules/ig02042/](rules/ig02042/), whose engine reproduces its six worked examples.
  2. **Inputs that no graph holds:**
     - the track construction (rail profile, sleepers and their spacing), which SNCF Réseau publishes only as
       one workbook, `RINF_ARMEMENT.xlsx`, behind a bot filter;
     - the vehicle aggressivity indicator Bqst, which the procedure allows to be replaced by the axle load;
     - the number of axles, and the signalling diagrams of the bridges.
  3. **The braking data of each line.** The speed each category of train may run at is in the line's
     "Renseignements Techniques" (RT): 449 PDFs, of which 345 are behind the bot filter and 104 are dangling
     references on ERA's service. RINF's own braking distance is 100 on every track of a section of line.
- **The gauging, train-detection and braking procedures add little that is automatic beyond the generic D1
  comparisons** (section 2). Their rules are short, and their decisions turn on facts about the vehicle that
  ERATV doesn't record:
  - for gauging (IG02040), whether the vehicle exceeds its maximum construction gauge when moving;
  - for train detection (IG02037), whether it has a powered UIC 552 train line, and its series;
  - for eddy-current brakes, the design of the brake.

  What they do give is where to look. RINF locates the points to check, and IG02037's five rules and IG02040's
  decision steps are now tables ([rules/ig02037/](rules/ig02037/), [rules/ig02040/](rules/ig02040/)). Run on SNCF
  Réseau's 31,728 running tracks in force, IG02037's rules find a Régiolis not compatible on the 576 with a detection limitation, and a vehicle with eddy-current brakes not
  compatible on 31,604, with the other 124 to be checked against the brake design. ERATV has the eddy-current and magnetic brakes fitted, and, as text, the impedance at
  50 Hz.
- **FOVEA.zip, the gauging data, can't be used as published.** Its detailed profiles are in a 7z archive split
  into volumes, and the archive's own header shows the last 221 MB are missing. Only its summary table opens.
- **A sensible first step is an "RCC pre-check".** For one vehicle type and one route on a date, it would give:
  - per track, a verdict: compatible, compatible at a reduced speed, not compatible, or to be checked by hand;
  - the reason and the data each verdict rests on;
  - the list of documents the railway undertaking must still read.

  It does not replace the check, which the railway undertaking remains responsible for under Appendix D1.

## 2. The procedure

Under TSI OPE Appendix D1 the railway undertaking checks a vehicle against a route using RINF on the
infrastructure side and the vehicle's authorisation (ERATV, or the technical file) on the vehicle side. SNCF
Réseau gives its procedures in RINF 1.1.1.1.2.4.4 (`era:compatibilityProcedureDocument`). It gives two, for
the track and the bridges. Its other procedures and rules are given as the documents of particular parameters:
- for gauging (1.1.1.1.3.1.3): IG02040;
- for train detection (1.1.1.3.7.1.3): IG02037;
- for braking (1.1.1.3.11.3, 1.1.1.1.6.4): IG02354, the EPSF rules RC A-B 7a n°1 and RFN-CG-SE 02 C-00 n°007.

### IG02038: compatibility with the track construction (v03, 11 January 2022)

For each vehicle and stretch of track the procedure:
1. **Classifies the vehicle:**
   - by type: locomotive, multiple unit, coach, wagon, maintenance vehicle;
   - by running category I, II or III, from the cant deficiency of its authorisation (I_adm), with
     130 ≤ I_adm < 150 mm for I, 150 ≤ I_adm < 165 mm for II, and 165 mm for III;
   - by load category C or D, from the axle load under normal payload (C ≤ 20 t < D ≤ 22.5 t);
   - for locomotives, by class, LOC4 17 … LOC6 21 (Table 35), from Bqst or, when Bqst is unknown, from the axle
     load in normal operational payload (MNO) and the number of axles. Bqst also decides low against high
     aggressivity (≤ 156 kN at 130 mm); without it, 20 t per axle decides.
2. **Classifies the track:**
   - LGV (high-speed line) or classic line;
   - for classic lines, the Demaux group (1, 2, 3 low/high, 4 low/high, 5). The group comes from RINF
     1.1.1.1.2.4.1, or is computed from the ratio I/v/L of the rail profile and sleeper spacing given under
     1.1.1.1.3.5.1;
   - Vignole or double-headed rail.
3. **Reads Table 6 and §8–10** for the case: compatible, compatible with a speed restriction, or not compatible.
4. **Computes the speed allowed by the cant deficiency** (RINF 1.1.1.1.4.2) and keeps the lower of that speed
   and the construction speed.

#### Run on real data (28 December 2026)

[scripts/ig02038_screen.py](scripts/ig02038_screen.py) runs IG02038 on the 439 French types of ERATV-KG (UAT) and
SNCF Réseau's 23,676 running tracks in force on 23 December (RINF PROD). It is a screening:
- the track construction is unknown, so the engine works from RINF's Demaux group. Without the profile the rail
  type is unknown too: the engine uses a cell of Tables 7 to 10 only where the Vignole and DC tables agree;
- the radius of each curve is unknown, so the speed allowed by the cant deficiency isn't computed;
- a locomotive's number of axles isn't in ERATV-KG, so 4 and 6 are both tried;
- the axle mass is ERATV's MND, which stands for the MNO the procedure asks for;
- a line above 220 km/h is read as an LGV, as IG02038 §3 defines one.

| Kind | Types | Compatible | With a restriction | Not compatible | Manual | Depends on the axle count |
|---|---|---|---|---|---|---|
| Locomotives | 80 | 53.2 % | 0.5 % | < 0.1 % | 10.6 % | 35.7 % |
| Multiple units | 158 | 94.4 % | 0.1 % | | 5.5 % | |
| Coaches | 13 | 94.5 % | | | 5.5 % | |
| Wagons | 88 | 59.7 % | | 4.0 % | 36.3 % | |
| Maintenance vehicles | 100 | 91.3 % | | 2.0 % | 6.7 % | |
| **All type × track pairs** | **439** | **79.2 %** | **0.1 %** | **1.3 %** | **12.9 %** | **6.5 %** |

- **The vehicles classify where ERATV has the values.** 360 types get a running category (I 149, II 123, III 88), 130
  of them from ERATV 4.6.1 because 4.6.4 is empty. 156 of the 188 wagons and maintenance vehicles get a load
  category (C 74, D 82). 79 locomotives get a class if they have 4 axles: 34 of low aggressivity, 45 of high.
- **1,293 classic tracks have no usable Demaux group:** 742 say `voie locale` and 551 give none. They are most of
  the manual verdicts outside the locomotives.
- **A third of the wagon pairs are manual** because 30 wagon types give no plausible axle mass. Wagons and
  maintenance vehicles in load D are not compatible on the 1,590 C4 tracks.
- **Locomotives are where the procedure bites.**
  - A locomotive of 20.6 t (LOC4_21, high aggressivity) is compatible on the 20,000 tracks in groups 4 haut and 5
    and on LGV, and not compatible on group 1.
  - On group 4 bas it is compatible with 4 axles and held to 60 km/h with 6.
  - On groups 3 bas and 3 haut it needs the rail type, since Tables 9 and 10 differ there.
  - Most "depends on the axle count" pairs are locomotives above 21 t, which have no class with 6 axles (§6.7.2).
- **On LGV, every type above 220 km/h that gives its MND is within Table 11 at its design speed** (39 of 42). If
  they ran in exceptional payload, which ERATV doesn't say, §10 would hold 32 of them below their design speed,
  26 to 220 km/h.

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

#### Run on real data (23 December 2026)

[scripts/ig02042_screen.py](scripts/ig02042_screen.py) runs IG02042 on the 439 French types of ERATV-KG (UAT) and
SNCF Réseau's tracks in force (RINF PROD). It is a screening: ERATV-KG has no bogie type, so each is tried, and one
value each for the axle distances, taken to hold all along the vehicle.

| Kind | Types | A possible class | An input is missing | No level fits |
|---|---|---|---|---|
| Locomotives | 80 | 31 | 49 | 0 |
| Multiple units | 158 | 59 | 81 | 18 |
| Coaches | 13 | 8 | 4 | 1 |
| Wagons | 88 | 16 | 71 | 1 |
| Special vehicles | 100 | 74 | 11 | 15 |
| **All** | **439** | **188** | **216** | **35** |

- **The axle distances are what is missing**, for nearly all of the 216.
- **A multiple unit's class is conditional.** It also needs Db, the distance between the bogies of adjacent vehicles,
  which can't be computed from ERATV: for a TGV, the one b given appears to be the power car's.
- **The high-speed class comes out as intended:** 14 of the 23 TGV types that have the inputs can be `AUTOM_1`. Of
  the other 9, 4 exceed the axle load limit in exceptional payload, and 5 have a c too short for §9.3.2's Dc. That c
  may be the power car's.
- **"No level fits" can be a data error.** Nine types have a and c swapped, among them Régiolis hybrids with
  a = 12.95 m and c = 2.4 m.
- **On the route side, almost everything is decided:** 23,648 of the 23,671 tracks with an input have a line category,
  22,058 D4 and 1,590 C4. A `LOC_1` or `LOC_2` type slower than the ceiling is compatible on 19,166 tracks, and on the
  4,482 with bridges in exception must run there at a stricter index. A `LOC_3` type is not compatible on the
  1,590 C4 tracks.
- **13 tracks above 220 km/h have bridges in exception**, which IG02042 §6 says exist only on classic lines.

### IG02040: gauging (v02 of 15 November 2021)

IG02040 covers four items, each checked on its own: high obstacles (above 400 mm from the rail), low
obstacles, track centres, and platforms. Each item has two cases:

1. **The vehicle stays within its maximum construction gauge (GMC) when moving.** Then the only check is
   Appendix D1's: the vehicle's reference profile (ERATV 4.2.1) must be within the route's (RINF 1.1.1.1.3.1.1
   on sections of line, 1.2.1.0.3.4 at operational points). The profiles nest:
   - GC ⊃ GB1 ⊃ GB ⊃ GA ⊃ G1, and FR3.3 ⊃ G1, at the same speed and in the same conditions (§6);
   - for low obstacles there are two profiles: "classique" (GI1, GI2) and rolling motorway (GI3) (§7).
2. **The vehicle exceeds its GMC when moving.** The profile comparison is still needed, plus a study:
   - **vehicles in Annex A** are studied only at the critical points. RINF locates those points (1.1.1.1.3.1.2,
     1.2.1.0.3.5), and documents describe them (1.1.1.1.3.1.3, 1.2.1.0.3.6). The study follows EN 15273 and
     simulates the vehicle's swept envelope. Its margins are 30 mm, and 10 mm at platforms; for track centres,
     the adjacent track holds a vehicle filling the line's limit verification gauge (GVL). Annex A has 19
     entries: AGC, MI79, MI2N, Francilien, RIB/RIO, TER 2N NG and PG, TGV, Velaro D, VB2N, X TER, Z 5300,
     Z 6400, Z 8100, Z TER, Z2N, BB 22200, BB 15000 and BB 7200;
   - **other vehicles** are also studied against the GVL of the whole line, from data SNCF Réseau sends on
     request.

### IG02037: train detection (v02 of 1 February 2022)

IG02037 has five checks. Each applies to some vehicles, and fails where RINF says the route has the
equipment concerned:

| § | Applies to | Not compatible where | RINF |
|---|---|---|---|
| 5.1 | ATER (X 73500, X 73900), AGC and Régiolis, all series: vehicles known to lose the shunt of track circuits | the section has a train-detection limitation, published as "Y+1" | 1.1.1.3.7.1.4 |
| 6.1 | a vehicle with a powered train line (UIC 552) | DC track circuits. It may run with the train line unpowered | 1.1.1.3.7.1.2 |
| 6.2 | a vehicle or train whose impedance at 50 Hz, pantograph to rail, is below 0.3 Ω. A train's is 1/Σ(1/Zᵢ) over its units | 50 Hz track circuits, found only on 1,500 V DC lines | 1.1.1.3.7.1.2 |
| 7.1 | a vehicle not shown compatible with Thales Zp30H/Zp30K wheel detectors: not by its authorisation or ERATV, not by ERA/ERTMS/033281 v2.0 or later (EN 50592), and not by non-electric traction with conforming wheels | Zp30H or Zp30K detectors | 1.1.1.3.7.1.2 |
| 7.2 | a vehicle with eddy-current brakes used in service or emergency braking | every classic line, and every high-speed line except LGV Est and Rhin-Rhône. Their hot-axle-box detectors resist only one brake design: 8 coils 180 mm apart, 1,508 mm long, 130 mm wide, 20 to 95 A | 1.1.1.1.6.2, 1.1.1.1.6.4 |

Where a check fails, the railway undertaking can ask SNCF Réseau for a specific study, or test the vehicle.

### Braking: RC A-B 7a n°1, IG02354 and the RT

Every track of a section of line has three kinds of braking document under 1.1.1.3.11.3:
- **RC A-B 7a n°1** (EPSF recommendation, version 6, applicable from 13 December 2020). It holds the general
  rules for composition, haulage, braking, speed limit and mass. It defines a train's category: by
  composition index for hauled trains, by composition code for multiple units. It also says how to compute
  the braked mass and the braked-mass percentage (λ).
- **IG02354** (v01 of 28 September 2026). It gives the braking performance each signalling system requires:
  - **lateral signalling:** Tables 2 (passenger) and 3 (freight). For each train category and speed limit,
    they give the minimum announcement distance on the level and on the steepest gradient allowed. Three
    values each: in emergency braking, with KVB, without KVB. For example AUT160 at 160 km/h needs 1,400 m on
    the level;
  - **TVM 300/430** (high-speed lines): blocks, buffers and speed checks;
  - **ETCS level 1** (classic lines) and **level 2** (high-speed lines): the safety coefficients for trains
    described by λ or by deceleration (γ);
  - **gradients:** 35 mm/m in general, up to 40–70 mm/m on the lines it lists, and the long downhill runs
    (Annex 2).
- **The RT of the line:** the speed limit of each train category on each section. There are 449 distinct
  RT, 1 to 6 per track.

So the check is:
1. the train's category, from its composition (RC A-B 7a n°1);
2. the speed the RT allows that category on each section;
3. IG02354's requirements for the line's signalling.

Eddy-current brakes on high-speed lines have their own document, **RFN-CG-SE 02 C-00 n°007** (v05 of
24 February 2020):
- They may be used from the line speed down to 50 km/h, only on LGV Est and LGV Rhin-Rhône.
- From 1 April to 15 October, the number of trains using them is limited per track and per sliding hour. The
  limit depends on the rail temperature and the brake type (STI 2/3, STI, Velaro D in multiple unit): from
  10 down to 1 train an hour.
- Those limits are an operating rule, applied day by day by SNCF Réseau's national operations centre, not a
  compatibility verdict.

## 3. Where each input is

Coverage on the ERATV side counts the 439 types with an authorisation case for France, as authorising Member
State or in the area of use. A value counts whether it is on the type or on one of its parameter sets.

### Route (RINF, graph/0087, running tracks in force)

| Input | RINF | Property | Published |
|---|---|---|---|
| Demaux group | 1.1.1.1.2.4.1 | `era:nationalLoadCapability` (text) | 23,081 tracks: `5` 17,750, `4+` 2,206, `4-` 1,899, `voie locale` 742, `3-` 234, `2` 132, `3+` 105, `1` 13 |
| Cant deficiency | 1.1.1.1.4.2 | `era:cantDeficiency` | 22,517 tracks |
| Track construction (rail profile, sleepers) | 1.1.1.1.3.5.1 | `era:specificInformation` (text) | 23,676 tracks, all with the same address: `RINF_ARMEMENT.xlsx` |
| EN 15528 line category | 1.1.1.1.2.4 | `era:trackLoadCapability` → `era:loadCapabilityLineCategory` | D4 on 22,058 tracks, C4 on 1,590; every speed given is 0 |
| Bridges to check | 1.1.1.1.2.4.3 | `era:structureCheckLocation` (km) | 4,482 tracks, 3,675 positions |
| HSLM compliance | 1.1.1.1.2.4.2 | `era:highSpeedLoadModelCompliance` | 802 tracks, all `false` |
| LGV or classic | 1.1.1.1.2.2, 1.1.1.1.2.5 | `era:lineCategory` (P1/P2 are high-speed), `era:maximumPermittedSpeed` | both published; whether they match SNCF Réseau's own list of LGV is not checked |
| Procedure documents | 1.1.1.1.2.4.4 | `era:compatibilityProcedureDocument` | IG02038, IG02042: downloaded |
| Reference profile | 1.1.1.1.3.1.1, 1.2.1.0.3.4 | `era:gaugingProfile` | GI2 on 31,613 tracks, FR-3.3 24,807, GB1 16,097, GA 7,432, G1 6,782, GB 5,277, GC 661, GI3 115, G2 23. A track has several |
| Points requiring specific gauging checks | 1.1.1.1.3.1.2, 1.2.1.0.3.5 | `era:gaugingCheckLocation` (km, as text) | 7,174 tracks (5,152 in sections of line, 2,022 in operational points), 20,484 positions |
| Transversal sections of those points | 1.1.1.1.3.1.3, 1.2.1.0.3.6 | `era:gaugingTransversalDocument` | the same 7,174 tracks: IG02040 and FOVEA.zip |
| Track circuits or detectors to check | 1.1.1.3.7.1.2 | `era:trainDetectionSystem` → `era:trainDetectionSystemSpecificCheck` | 50 Hz track circuits on 614 tracks, DC track circuits on 59, Zp30H/Zp30K detectors on 20; IG02037 as the document on all 682 |
| Train-detection limitation ("Y+1") | 1.1.1.3.7.1.4 | `era:trainDetectionSystem` → `era:tdsFrenchTrainDetectionSystemLimitation` | 576 tracks. The value is a resource with `era:frenchTrainDetectionSystemLimitationApplicable true`, so the "Y+1" workaround IG02037 describes isn't needed to read it |
| Eddy-current brakes | 1.1.1.1.6.2, 1.1.1.1.6.4 | `era:eddyCurrentBraking`, `era:eddyCurrentBrakingConditionsDocument` | "allowed under conditions" on 124 tracks, "not allowed" on 31,604. The 124 have IG02037 and RFN-CG-SE 02 C-00 n°007 |
| Magnetic brakes | 1.1.1.1.6.3, 1.1.1.1.6.5 | `era:magneticBraking`, `era:magneticBrakingConditionsDocument` | "only for emergency brake" on 29,296 tracks, "under conditions, only for emergency brake" on 393. The conditions document (361 tracks) has a sentence as its label ("only in emergency braking and at 220 km/h at most"), and its file is gone |
| Maximum train deceleration | 1.1.1.1.6.1 | `era:maximumTrainDeceleration` | 2.0 m/s² on 23,351 tracks, 2.5 on 325 |
| Maximum braking distance | 1.1.1.3.11.1 | `era:maximumBrakingDistance` | 100 on all 23,676 tracks of sections of line. As metres that is far below any distance in IG02354 (1,400 m for AUT160 at 160 km/h), so it looks like a placeholder |
| Braking documents | 1.1.1.3.11.2, 1.1.1.3.11.3 | `era:hasAdditionalBrakingInformation`, `era:additionalBrakingInformationDocument` | `true` on all 23,676. Each track has RC A-B 7a n°1 and IG02354, and 1 to 6 RT (449 distinct, none downloadable) |

#### FOVEA.zip, the transversal sections

FOVEA.zip (1.13 GiB) is the same file under two RINF documents, and is dated 21 December 2026. It holds two
things:
- **`EXPORT_RINF.7z`, split into 12 volumes of 90 MiB, which can't be opened.** The archive's header says it
  is 1,353,618,631 bytes long, with its index at the end, but the 12 volumes hold only 1,132,462,080 bytes.
  The last 221 MB, about three volumes and the index, are missing.
- **`RINF_RESUME.csv`, a summary that opens.**
  - It has 326,846 profiles (measured cross-sections) of 3,625 obstacles, on 255 lines and 959 tracks. By
    profile, 239,438 are platforms, 72,573 tunnels, and the rest walls, signals and other structures.
  - Every profile is `VALIDATED`, with the overall diagnosis `VR`. Columns per family of gauge (passenger,
    freight, rolling motorway, military, low, platform zone) say which families need a check.
  - The reference gauges, cant, radii and track gauge are filled for only 6,524 profiles.

The summary locates RINF's points only roughly. Of the 18,462 check positions on tracks of sections of line:
- 11,172 (61 %) fall within an obstacle's kilometre range on the same line, and 13,023 (71 %) within 50 m;
- only 4,989 (27 %) are within 50 m of an obstacle on the same track;
- 28 of RINF's lines have no obstacle in FOVEA, and 43 of FOVEA's lines have no position in RINF.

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
| Whether the vehicle exceeds its maximum construction gauge (IG02040) | — | none | none |
| Series named by IG02040 Annex A and IG02037 §5.1 | — | the type name, `rdfs:label` (all 439), and `era:alternativeTypeName` (291) | the patterns of [rules/ig02040/annex_a.csv](rules/ig02040/annex_a.csv) find 62 types for 10 of Annex A's 19 entries (TGV 31, AGC 10, TER 2N NG 5, Francilien 4, Velaro D 4, Z TER 4, BB 7200 2, X TER 1, and one MI 79, which is also the entry Z 8100). The TGV pattern takes only the six variants the entry names, so not TGV M or Thalys; for §5.1, AGC 10 and Régiolis 33, ATER none. Names are free text, so each match needs confirming |
| Train detection systems assessed | 4.14.1 | `era:trainDetectionSystemType` | 425: track circuits 399, axle counters 373, loops 112; no type names wheel detectors |
| Impedance at 50 Hz, pantograph to wheels | 4.14.2.17 | `era:minVehicleImpedance` | 86, as 511 literals in about ten formats ("0,98 for 50Hz", "000000.980000 Ohm per 000050.000000 Hz", "0.628" …). The ontology's range is a class, `era:MinVehicleImpedance`. Read as numbers: 56 types have a value of at least 0.3 Ω at 50 Hz and none has one below; 51 have 0, which reads as "not given" |
| Powered UIC 552 train line | — | none | none |
| Eddy-current brake fitted | 4.7.4.1.1 | `era:hasEddyCurrentBrake` | 335: `true` for 2, Velaro D and Velaro D in multiple unit |
| Eddy-current brake design (coils, length, current) and type (STI 2/3, STI, Velaro D) | — | none | none |
| Magnetic brake fitted | 4.7.4.2.1 | `era:hasMagneticBrake` | 340: `true` for 115 |
| Braking performance | 4.7, 4.7.5–4.7.7 | `era:hasBrakingPerformance` → profiles with `era:profileDeceleration`, `era:profileStoppingDistance`; `era:withBrakedMassPercentage` (λ) | 234 have a braking performance, 210 a deceleration, 179 a λ |
| Composition code or index (RC A-B 7a n°1) | — | none | none |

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
| IG02038 vehicle classification | category I/II/III from I_adm (360 types, with 4.6.1 where 4.6.4 is empty); load category C/D from the axle load (156 of 188 wagons and maintenance vehicles); locomotive class and aggressivity from the axle load when Bqst is unknown; the class limits of Annex 3 (LOC4 17 … LOC6 21), codified | | Bqst, where known: in test reports, not in ERATV; the number of axles |
| IG02038 track classification | Demaux group from 1.1.1.1.2.4.1 (23,081 tracks, of which 22,339 with a group and 742 `voie locale`); LGV above 220 km/h (§3) | | the I/v/L ratio and the rail type: only in `RINF_ARMEMENT.xlsx`; the radius of each curve |
| IG02038 verdict and speed | Table 6, §8–10 and the cant-deficiency speed rule, codified in [rules/ig02038/](rules/ig02038/) and run on real data: 79.2 % of the type × track pairs compatible, 1.3 % not | | locomotives on Demaux groups 1 to 4 bas where the Vignole and DC tables differ |
| IG02042 classification | the vehicle type and axle loads; the §9 tables, codified in [rules/ig02042/](rules/ig02042/) | | the bogie type and number of axles: not in ERATV-KG; the axle distances of every vehicle of a unit |
| IG02042 route | D4/C4 (23,648 tracks) and the 3,675 bridge positions; the class speed ceilings and the extra restrictions at bridges in exception, codified | | the signalling diagrams ("Doc Explore") |
| Wagons: payload per line category | yes, for the 84 types that publish it in the RINF scheme | | |
| IG02040 gauging: the profile comparison | yes: the reference profile on 426 types and on the tracks; the nesting of §6 (GC ⊃ GB1 ⊃ GB ⊃ GA ⊃ G1, FR3.3 ⊃ G1) and the low gauges of §7, codified in [rules/ig02040/](rules/ig02040/) | | the 10 ERATV-only values (`gaugings/eratv/*`, such as "UIC 505-1" on 89 types), until mapped |
| IG02040 gauging: vehicles that exceed their maximum construction gauge | where to look: 20,484 positions on 7,174 tracks, and the documents that describe them; the decision steps of Figures 2 to 5 and Annex A with name patterns, codified (62 types match, to confirm) | | whether a vehicle exceeds its gauge; Annex A membership beyond a name match; the EN 15273 study itself; FOVEA's profiles, whose archive is incomplete |
| IG02037 train detection | the route side: 614 + 59 + 20 tracks to check, 576 with the detection limitation; the eddy-current brake fitted (335 types); the five rules, codified in [rules/ig02037/](rules/ig02037/) | the series of §5.1 as ERATV types; the impedance as a number | the UIC 552 train line; a train's impedance, which needs its composition; Zp30H/Zp30K compatibility, unless 4.14.1 "axle counters" is accepted as evidence of ERA/ERTMS/033281 |
| Eddy-current and magnetic brakes | the brake fitted (335 and 340 types) against where it may be used (124 and 393 tracks) | | the brake design IG02037 §7.2 requires; whether a magnetic brake is used in service braking |
| Braking | the vehicle's deceleration against the track's maximum (1.1.1.1.6.1) for 210 types | IG02354's Tables 2 and 3, and RC A-B 7a n°1's composition codes (IG02038 already has those for its categories) | the train's category for a given composition; the speed of each category per section, only in the RT |
| Documents to read | yes: per track, the documents that apply, with their status | | the 449 RT can't be downloaded |

Everything in the "codification" column is a table taken from a dated PDF. It has to carry the document's
version and SHA-256 (in `manifest.csv`) and be checked again when SNCF Réseau publishes a new version.

## 5. A pre-check, step by step

Input: an ERATV type (`vt-<EIN>`) and, optionally, one of its configurations; a route as a list of sections of
line; a date.

1. **Vehicle.**
   - Read the type and its parameter sets from ERATV-KG.
   - Check that it has a case for France, as authorising Member State or in the area of use.
   - Report the values that are missing: on 439 types, I_adm is missing for 204 (76 once 4.6.1 fills in for 4.6.4) and axle spacing for 207.
2. **Route.** Read the tracks of each section in force on the date, in two phases (resolve the tracks, then
   their parameters in chunks), with the sub-object hops. These are the patterns the repo's RCC tool already
   uses.
3. **Generic D1 checks:** one rule per shared parameter. It gives "compatible", "not compatible", or "not
   decidable" when a value is missing, and names the side and the parameter.
4. **SNCF Réseau's rules:**
   - IG02038 and IG02042 as decision tables (done, in CSV), each row citing the section of the document it
     comes from;
   - IG02037's five rules (done, [rules/ig02037/](rules/ig02037/)), and IG02040's steps, profile nesting and
     Annex A (done, [rules/ig02040/](rules/ig02040/));
   - run by a small engine, in Python or as SPARQL with `VALUES` tables.

   Where an input is missing, the rule gives "to be checked by hand" and names the input: the track
   construction, Bqst, the bogie type, the train line, whether the vehicle exceeds its maximum construction
   gauge.
5. **Documents:** for each track, the IM documents that apply: braking, gauging, train detection, eddy-current
   and magnetic brakes. Each is listed as available, dangling (HTTP 404) or to be fetched by hand. For gauging,
   the positions to check are listed with them.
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
  RINF's document service. The 345 RT among them hold the speed of each train category, which the braking
  check needs.
- **Publish FOVEA.zip whole.** The 7z archive in it lacks its last volumes, so the profiles can't be read.
- **Give the maximum braking distance.** Every track says 100.
- **Publish the magnetic-brake conditions as a document**, or as a value. The present one has a sentence for a
  label and no file.
- **Replace the RINF copy of IG02354.** Every page carries the name and staff number of the employee who
  downloaded it. The copies of IG02037 and IG02040 are marked "COPIE non tenue à jour du 20/05/2022",
  which means they aren't kept up to date.

**ERA, RINF:**
- **Fix or remove the 119 references whose file is gone** (HTTP 404), 106 of them for the RCC.

**ERA, ERATV:**
- **Publish ERATV-KG on PROD.** It is only on UAT, and its model changed twice in December.
- **Publish the number of axles and the bogie type**. The ontology already defines `era:numberOfAxles` and
  `era:numberOfBogies`.
- **Give the axle distances of every vehicle of a unit**, and correct the types where a and c are swapped (nine of
  the French ones). IG02042 can't classify a multiple unit without them.
- **Give the cant deficiency of the authorisation in one place.** 130 French types give it only under 4.6.1
  (`era:assessedCantDeficiency`), 230 under 4.6.4, paired with a speed. IG02038 classifies a vehicle by it.
- **Publish the impedance at 50 Hz as numbers** (`era:MinVehicleImpedance`, as the ontology says), not as
  text in ten formats.
- **Map the 1,227 payloads in `line-category/*`** onto the load-capability categories.
- **Fill `vpa:status`.**
- **Link authorisation holders to OCR codes.**

**ERA, ontology:**
- **Flag the vehicle-side inputs with `era:usedInRCCCalculations`.** That covers design speed, axle loads,
  cant deficiency, axle spacing and payload. They carry an ERATV index, but not the flag, so a tool that
  follows the flag misses them.
- **Give each RCC parameter its D1 comparison** (vehicle ≤ route, value ∈ set …) as an annotation, so the
  generic checks need no hand-written list. [proposals/d1-comparisons/](proposals/d1-comparisons/) proposes the
  terms, with 23 example comparisons, the order of the gauges, temperature ranges, fire and line categories,
  and a worked example on a Régiolis.
- **Consider vehicle parameters for what national procedures ask:** a powered UIC 552 train line, and
  whether the vehicle exceeds its maximum construction gauge. Both decide checks in IG02037 and IG02040.

## 7. Limits of this analysis

- **I read IG02038 and IG02042 in full.**
  - IG02038's tables are codified in [rules/ig02038/](rules/ig02038/) and tested against its worked examples.
  - IG02038's run on real data is a screening: the track construction and the curve radius are unknown, a
    locomotive's number of axles is tried as 4 and as 6, MND stands for MNO, and a type's parameter sets are
    merged, keeping the largest values.
  - IG02042's tables are codified in [rules/ig02042/](rules/ig02042/) and tested against its worked examples. Its
    run on real data is a screening: the bogie type is guessed, and one set of axle distances stands for the whole
    vehicle.
- **I read IG02040, IG02037 and RFN-CG-SE 02 C-00 n°007 in full.** Of IG02354 and RC A-B 7a n°1 I read the
  scope and the parts that say what a railway undertaking must check. IG02037's checks and IG02040's
  procedure are codified; the tables of IG02354 and RC A-B 7a n°1 are not. Their check also needs the speed of each
  train category from the RT, none of which can be downloaded, and the train's composition.
- **IG02040 has no worked examples**, so its engine is tested on cases built from its figures and sections. No
  IG02040 verdict was computed on real data beyond the Annex A name search: no register says whether a vehicle
  exceeds its maximum construction gauge.
- **FOVEA's profiles couldn't be read**, since the archive is incomplete. The comparison with RINF uses its
  summary table, and matches on line and kilometre, as written in both.
- **The series of Annex A and §5.1 were matched on type names**, which are free text.
- **The RT could not be read.** None is available.
- **ERATV-KG is UAT data** and may change before it reaches production.
- **Coverage counts a value as present, not as usable.** Over all ERATV-KG resources, the units are mixed:
  - **Static axle loads are mostly in kg:** 3,550 working-order values are over 1,000. About 20 per state are
    under 100, so in tonnes or 0.
  - **Some axle loads are not plausible:** up to 194,100, which looks like a total mass.
  - **Axle spacings are mostly in metres:** 3,321 are under 100, and about 110 per distance are over 1,000,
    so in millimetres.
  - **11 cant deficiencies are over 1,000 mm.**
  - **Braking decelerations go up to 99:** 6 French types are above 2.5 m/s².
  - **λ runs from 0.72 to 210:** 3 French types are under 10, so given as a fraction.

  A pre-check has to normalise the units and flag implausible values before applying a rule.
