# ETCS in the ERA Knowledge Graph

Slides for the Eisenbahn-Bundesamt and the ETCS Laboratory, on three questions:
1. how ERA Ontology v4.0.0 models trackside ETCS;
2. how complete and consistent the ETCS data in the RINF knowledge graph is today;
3. whether realistic ETCS test data can be generated from the same rules, with a two-minute demo.

Published as `/etcs-review/` on GitHub Pages:
<https://gatemezing.github.io/onto-dissemination/etcs-review/>. A Slidev deck with speaker notes,
about 20 minutes.

Every figure comes from two scripts. The charts and the `<Num>` figures in the text read their output
directly, so nothing on a slide is typed by hand.

| File | What it holds |
|---|---|
| `scripts/extract_ontology_etcs.py` → `data/ontology-etcs.json` | The ETCS classes, properties, code lists and the 27-parameter rule of ontology v4.0.0, read from the GitLab tag. Also model checks computed from those files (see below). |
| `scripts/measure_rinf_etcs.py` → `data/rinf-etcs-quality.json` | Every ETCS object on a running track in force on the day, measured on `rinf-plus`: level, the 27 required parameters, coded values against the v4.0.0 vocabularies, the rule read four ways, RBCs, deprecated properties. Every query is saved with its result. |
| `slides.md`, `components/` | The deck. `EtcsModel`, `ParamTable`, `LevelBars`, `ImTable`, `Completeness`, `RuleReadings` and `CrossTab` read the two JSON files. |
| `demo/record_demo.py` → `public/assets/etcs-synthetic-demo.webm` | Records the two-minute demo from the real synthetic-data page. |
| `scripts/package_for_server.py` | Builds the deck and packs it in one zip for a web server, with deployment notes. See [Deploy on a server](#deploy-on-a-server). |
| `tests/` | `check_deck.py` (offline), `check_server_build.py` (the build as a server serves it) and `synthetic_etcs_check.py` (live, in a browser). |

```sh
python3 etcs-review/scripts/measure_rinf_etcs.py            # ~2 min against graph.data.era.europa.eu; --day 2027-01-01 for another date
python3 etcs-review/scripts/extract_ontology_etcs.py        # needs rdflib
cd etcs-review && npm ci && npx slidev slides.md            # or: npm run build (→ dist/, see below)
python3 etcs-review/tests/check_deck.py [--build]           # the data files agree; every figure in the slides resolves
python3 etcs-review/tests/check_server_build.py             # builds dist/ and serves it, offline, at a root and a sub-path
python3 etcs-review/tests/synthetic_etcs_check.py           # the ETCS additions to the synthetic-data page
python3 etcs-review/demo/record_demo.py                     # needs Playwright's Chromium and ffmpeg (playwright install chromium ffmpeg)
```

## Deploy on a server

```sh
cd etcs-review && npm ci && npm run package     # → etcs-review-slides-<date>.zip
```

The zip holds a folder `etcs-review/` to copy to any directory of any web server, and `DEPLOY.txt` for whoever runs
the server. `npm run build` alone writes the same folder to `dist/`.

- **Any path, no rebuild.** The build uses a relative base (`--base ./`), and slides are addressed after a `#`
  (`#/1` to `#/18`, presenter view `#/presenter/1`). So the folder works at `/`, `/etcs-review/` or deeper, with no
  rewrite rules.
- **No external requests.** The deck runs on an intranet without internet access, and visitors' browsers contact
  no third party.
  - The font, Source Sans 3 (SIL OFL 1.1), comes from `@fontsource/source-sans-3` and is bundled. It is no longer
    fetched from Google Fonts.
  - Slidev's own Google Fonts and its CDN favicon are turned off in the headmatter (`fonts.provider: none`,
    `favicon: /favicon.svg`).
- **Server settings.** Static files only. Serve `.webm` as `video/webm`: nginx, Apache and Caddy do so by default,
  and `DEPLOY.txt` gives the IIS `mimeMap`. HTTP or HTTPS is needed, because module scripts do not run from `file://`.
- **Checked.** `tests/check_server_build.py` serves `dist/` from a site root and from `/intranet/decks/etcs-review/`,
  in a browser that blocks every request leaving the server. It checks that:
  - every slide renders, with its logos, the bundled font and the demo video (119.5 s, `video/webm`);
  - the presenter view shows the notes;
  - no request fails.

GitHub Pages builds its own copy with an absolute base (`.github/workflows/pages.yml`). That copy also makes no
external requests now.

## What the measurement found (in force on 29 November 2026)

**RINF holds 131,150 ETCS objects on tracks in force.**
- **Installed: 26,920**, with level 1, 2 or 3: 22,765 at level 1, 4,155 at level 2, none at level 3.
- **Placeholders: 67,098**, which declare the level not applicable. That is how most managers say "no ETCS".
- **No level at all: 17,023.**
- **Retired code: 13,483** still use code 10 ("N"), which v3.1 deprecated and v4.0.0 removed.

Counts are of distinct objects. A few sit in two Swiss datasets, so per-dataset rows add up to more.

**The v4.0.0 rule** (`era-sh:ETCSNon70ShapeSPARQLViolation`) says an installed ETCS must state 27 parameters,
or declare each `era:notYetAvailable`. Read four ways, it passes:

| Reading | Passing | Of installed |
|---|---|---|
| as written | 0 | 26,920 |
| asking for the restrictions document, the packet 44 function and the transmitted track conditions only where their yes/no says yes | 417 | 26,920 |
| the same, with `era:notApplicable` accepted | 1,306 | 26,920 |

**The zero is partly the model.** The rule requires `era:etcsNationalPacket44Function` and
`era:etcsRestrictionsConditionsDoc` on the ETCS object. In v4.0.0 both are track properties: their
`rdfs:domain` is `era:Track` (or a common-characteristics subset), their shapes target `era:Track`, and they
have no RINF index. The rest of the gap is data: 94 % of installed ETCS state nothing for 1.1.1.3.2.12 to .16.
v4.0.0 now enforces that block as violations.

**Other findings:**
- **RBCs:** RINF holds 10 RBCs (SNCF Réseau 1, RFI 9). All their ids are strings, while v4.0.0 made `era:rbcID` an
  integer. No property links an ETCS to its RBC; the data uses `era:isPartOf`.
- **Baseline vs M_version:** 61 installed ETCS pair a Baseline 2 trackside with system version 2.x. This is marked for
  expert review in the deck, not called an error.
- **Germany:** DB InfraGO publishes 18,313 ETCS objects in force. 445 are installed (65 level 1, 380 level 2), and
  none passes even the conditional reading. DB InfraGO also publishes its 2027 tracks already, so every count is
  taken on a date.

## The synthetic-data page, for ETCS

`scripts/assets/era-synthetic-rdf.html` (published as `synthetic.html`) gained three things for this review:

- **ETCS coherence.** RDFGraphGen draws each property on its own, so a level 0 or NTC trackside got a baseline and
  national values. After generation, the page now applies v4.0.0's applicability rules:
  - the 27 parameters stay only on level 1, 2, 3 or "under construction";
  - a dependant stays only where its yes/no parameter says yes;
  - whatever only the dropped statements pointed to goes with them.
- **The ETCS rule in the Checks tab.** It runs on the generated objects, both as written and read conditionally.
  It explains why complete data fails it as written.
- **Same seed, same data, across page loads.** RDFGraphGen draws coded values from Python sets of strings, whose
  order changed with Python's per-process hash seed. The page now starts Pyodide with `PYTHONHASHSEED=0`. Before
  this, the promise held only within one page load.

Try it with: `synthetic.html#c=ETCS&n=12&cc=DEU&seed=42&preset=core`.
