# Route compatibility check: SNCF Réseau's documents in RINF

The documents SNCF Réseau (organisation code 0087) gives in RINF for the route compatibility check (RCC) of
TSI OPE (Regulation 2019/773) Appendix D1, downloaded where that is possible, and an analysis of how far the
check can be automated from RINF-KG, OCR-KG and ERATV-KG: [analysis.md](analysis.md), also as a page,
<https://gatemezing.github.io/onto-dissemination/rcc-sncf-reseau.html> ([analysis.html](analysis.html)).

Measured on 22 December 2026, on the resources in force that day.

## What is here

| Path | What |
|---|---|
| [manifest.csv](manifest.csv) | one row per document: RINF property, RINF index, RCC flag, how many resources point at it (in force), web address, download result, file, size, SHA-256 |
| [properties.csv](properties.csv) | the 20 properties that hold documents (18 with range `era:Document`, 2 that SNCF Réseau fills with a web address), and how many SNCF documents each has |
| `documents/rcc/` | documents for the RCC: pointed at by a property flagged `era:usedInRCCCalculations`, or named as an input by an SNCF Réseau procedure |
| `documents/other/` | the other documents SNCF Réseau gives in RINF (local rules, tunnels, level crossings) |
| [scripts/fetch_documents.py](scripts/fetch_documents.py) | finds the documents and downloads them (standard library only) |
| [rules/ig02038/](rules/ig02038/) | IG02038's tables as CSV, with the document's worked examples as test cases |
| [scripts/ig02038.py](scripts/ig02038.py), [tests/test_ig02038.py](tests/test_ig02038.py) | applies those tables to one vehicle on one stretch of track; 24 tests |
| [scripts/ig02038_screen.py](scripts/ig02038_screen.py), [tests/test_ig02038_screen.py](tests/test_ig02038_screen.py) | runs IG02038 live on the 439 French ERATV types and SNCF Réseau's tracks in force; 8 tests, offline |
| [queries/ig02038-route-facts.rq](queries/ig02038-route-facts.rq), [queries/ig02038-vehicle-facts.rq](queries/ig02038-vehicle-facts.rq) | the RINF and ERATV inputs of IG02038 |
| [rules/ig02037/](rules/ig02037/) | IG02037's five train-detection checks as CSV, with the document's worked examples |
| [scripts/ig02037.py](scripts/ig02037.py), [tests/test_ig02037.py](tests/test_ig02037.py) | applies them to one vehicle on one track; 17 tests |
| [rules/ig02040/](rules/ig02040/) | IG02040's gauging procedure as CSV: the four items, the decision steps of its Figures 2 to 5, the nesting of the gauges and Annex A |
| [scripts/ig02040.py](scripts/ig02040.py), [tests/test_ig02040.py](tests/test_ig02040.py), [queries/ig02040-vehicle-names.rq](queries/ig02040-vehicle-names.rq) | applies it to one vehicle on one track, item by item, and finds Annex A's series among ERATV's type names; 20 tests |
| [rules/ig02042/](rules/ig02042/) | IG02042's railway-bridge tables as CSV, with the document's worked examples |
| [scripts/ig02042.py](scripts/ig02042.py), [tests/test_ig02042.py](tests/test_ig02042.py) | applies them to one vehicle or train on one track; 18 tests |
| [scripts/ig02042_screen.py](scripts/ig02042_screen.py) | runs IG02042 live on the 439 French ERATV types and SNCF Réseau's tracks in force |
| [queries/ig02042-route-facts.rq](queries/ig02042-route-facts.rq), [queries/ig02042-vehicle-facts.rq](queries/ig02042-vehicle-facts.rq) | the RINF and ERATV inputs of IG02042 |
| [queries/ig02037-route-facts.rq](queries/ig02037-route-facts.rq) | the RINF inputs of IG02037 for every SNCF Réseau running track in force |
| [proposals/d1-comparisons/](proposals/d1-comparisons/) | proposal to ERA: each RCC parameter's Appendix D1 comparison as data (23 examples, the code order, SHACL), with a worked example on a Régiolis |
| [scripts/d1_compare.py](scripts/d1_compare.py), [tests/test_d1_comparisons.py](tests/test_d1_comparisons.py), [tests/d1_live_check.py](tests/d1_live_check.py) | applies those comparisons to one vehicle type and one track, live or on the worked example; 19 tests (need rdflib; the SHACL ones also pyshacl), and a live check against ERA's ontology |

All tests: `python3 -m unittest discover -s rcc-sncf-reseau/tests` (106). The two screens and `d1_live_check.py`
query the live graphs.

`documents/` is not in git (`.gitignore`): these are SNCF Réseau's files, and FOVEA.zip alone is 1.13 GiB.

## The documents

RINF graph `graph/0087` points at **482 documents**: 479 `era:Document` resources, plus 3 web addresses that
SNCF Réseau writes as text in other properties. Every one is referenced by at least one resource in force.
465 are for the RCC.

| Result | Documents | Of which for the RCC |
|---|---|---|
| Downloaded | 15 (11 distinct files, 1.2 GB) | 11 |
| ERA's document service answers HTTP 404 "Document not found" | 119 | 106 |
| On www.sncf-reseau.com, not requested: the site's bot filter refuses scripted downloads | 348 | 348 |

- **Downloaded, for the RCC:**
  - the two procedures cited by RINF 1.1.1.1.2.4.4:
    - IG02038, compatibility with the track construction ("armement de voie"), version 03 of 11 January 2022;
    - IG02042, compatibility with railway bridges ("ponts rails");
  - for gauging (1.1.1.1.3.1.3): IG02040 and FOVEA.zip;
  - for train detection and eddy-current brakes (1.1.1.3.7.1.3, 1.1.1.1.6.4): IG02037 and RFN-CG-SE 02 C-00 n°007;
  - for braking (1.1.1.3.11.3): IG02354 and the EPSF rules RC A-B 7a n°1.
- **Not downloaded:**
  - **348 documents on www.sncf-reseau.com:**
    - 345 braking "Renseignements Techniques" (`RINF/RT/DST-EXP-RTECH-*.pdf`);
    - the track-construction workbook `RINF_ARMEMENT.xlsx`, which IG02038 needs;
    - two tunnel-safety PDFs.

    The site's bot filter answered HTTP 403 to every scripted request. The script records this and stops
    asking; it does not try to get round the filter. To get these files, open their addresses in
    `manifest.csv` in a browser, or ask SNCF Réseau for them.
  - **119 documents on ERA's own document service** (`rinf.data.era.europa.eu/api/v1/document/<id>/download/`),
    which answers 404 "Document not found". RINF still references these documents, but the files are gone.
- **Duplicates:** four documents are the same file as another (FOVEA.zip, IG02040, IG02037, OP56183). They
  are hard links, so they take no extra space.

## Rerun

```sh
python3 -I rcc-sncf-reseau/scripts/fetch_documents.py --day 2026-12-22 --skip-host www.sncf-reseau.com
```

- `--day` sets the date the resources must be in force on. It defaults to today.
- `--no-download` writes the manifest only.
- Files that are already there are kept, and identical files become hard links.
- Each host gets a pause between requests: 2 s for www.sncf-reseau.com, 0.5 s for the others.
- After three refusals in a row (HTTP 403), a host is not asked again in that run.
