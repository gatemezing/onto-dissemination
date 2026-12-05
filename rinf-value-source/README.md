# RINF Value Explorer: sources

The sources, build and tests of the **ERA RINF Parameter Values** explorer. Its users get one self-contained page,
[`scripts/assets/era-rinf-value-explorer.html`](../scripts/assets/era-rinf-value-explorer.html), served at
<https://gatemezing.github.io/onto-dissemination/values.html>. That page is built from this folder. Do not edit it
by hand: CI and the Pages deploy refuse a page that its sources would not build.

The page queries ERA's production SPARQL endpoint (`rinf-plus`) straight from the browser. It needs no server, no
key and no build at run time, and users can save it and open it offline. The build only gathers the sources into
that one file.

## Working on it

```sh
cd rinf-value-source
npm ci                 # once: installs sparqljs, used by the tests only
# edit src/…
npm run build          # writes ../scripts/assets/era-rinf-value-explorer.html
npm test               # build contract, helpers, every query the page can send
npm run test:live      # optional: Playwright against the live endpoint (minutes)
```

Commit the sources and the built page together. Node 20 or later. The build has no dependencies.

To try the page, serve it over HTTP, not `file://`. The OpenRailwayMap tiles need a `Referer`:

```sh
python3 -m http.server -d ../scripts/assets 8000   # then open http://localhost:8000/era-rinf-value-explorer.html
```

## Layout

| Path | What it holds |
|---|---|
| `src/index.html` | The page: head, markup, and three markers where the build inlines the styles, the data and the scripts |
| `src/styles/*.css` | Styles, inlined into the one `<style>` in the order of `STYLES` in `build.mjs` |
| `src/data/catalog.generated.js` | **Generated**: the parameter catalogue, countries, datasets and retired parameters (`META`, `COUNTRIES`, `DEPRECATED`, `CATALOG`). Written by `scripts/build-rinf-parameter-catalog.py`, never by hand |
| `src/js/*.js` | Scripts, inlined into the one `<script>` after the data, in the order of `SCRIPTS` in `build.mjs` |
| `build.mjs` | The build (`--check` compares, `--out` writes elsewhere) |
| `test/` | `build.test.mjs` (the build's contract), `helpers.test.mjs`, `popout.test.mjs` (data in the pop-out map stays data), `queries.test.mjs` (every query parses; validity and part-whole rules), `harness.mjs` (runs the page in a vm with a stand-in DOM), `live_check.py` (browser, live endpoint) |

The scripts, in load order:

| File | Responsibility |
|---|---|
| `helpers.js` | `$`, `esc`, `fmt`, `compact`, `localName`; graph and country lookups; row caps |
| `state.js` | The selected parameters, the last run, sorting |
| `parameter-picker.js` | The parameter combobox and the selected-parameter cards |
| `scope.js` | The country grid and the options of a run |
| `queries.js` | Every SPARQL query the page sends; `safeUri` and `safeDay`; the validity rule (what is in force on the day) |
| `endpoint.js` | The status line, the SPARQL client (timeout, abort), fetch-error diagnosis |
| `extract.js` | `runExtract`: the queries of a run, in a pool of parallel requests |
| `results.js` | The results table, coverage strip, sorting |
| `export.js` | CSV and the two full-data sheets |
| `map.js` | The network map (Leaflet), its legend and parameter picks |
| `map-popout.js` | The map in its own window, from a `blob:` page |
| `xlsx.js` | A dependency-free XLSX writer (stored ZIP, CRC-32) |
| `share-link.js` | The URL hash that reopens a run |
| `init.js` | Wiring and first render; runs last |

## Conventions

- **One global scope.** The files are classic scripts concatenated in a fixed order: a file may use what an earlier
  one declares. This is how the page has always worked, and it keeps the built page identical to what was tested.
  `build.test.mjs` fails if a file is missing from the build list, if two files declare the same top-level name, or
  if a file does not compile on its own.
- **No `</script>` or `<!--` in a script, no `</style>` in a style.** The HTML parser reads inlined blocks before
  JavaScript does: a closing tag ends the block early, and a comment opener followed by a script tag in a string (the
  pop-out map builds one) makes it skip the real closing tag, so the page loads without its script and without an
  error. The build refuses both, with the file and line; write `<\/script>` and `'<' + '!--'` in strings.
- **Escape everything that comes from the data.** Values, labels and IRIs come from many publishers. Put them in HTML
  only through `esc()` (or `xesc()` for XLSX XML). Put text in the status line with `textContent`.
- **Every query goes through `safeUri` and `safeDay`.** Nothing that is not an IRI or a date reaches a query string.
- **External code is pinned.** Leaflet 1.9.4 from unpkg, with its integrity hashes, in the page and in the pop-out
  map. `build.test.mjs` checks that it stays the only external code.
- **Comments carry the measurements.** A rule that exists because of the data (the validity rule, the part-whole
  directions, the row caps) says what was measured, and when, next to the code.

## The catalogue snapshot

The page opens with a snapshot of every ERA property that carries an `era:rinfIndex`, which RINF datasets each
country publishes, and the retired parameters still in the data. Discovering all of that live would take about 40 s
at each load. `scripts/build-rinf-parameter-catalog.py` re-derives it from the endpoint, writes
`src/data/catalog.generated.js` and rebuilds the page. It refuses to write when a count drops by more than 20 %,
unless it is given `--allow-shrink`.

The workflow `.github/workflows/refresh-rinf-catalog.yml` runs it every evening. It commits only when something
besides the snapshot date changed, then redeploys Pages.

## Release and deployment

- **CI** (`.github/workflows/rinf-value-explorer.yml`) runs on every pull request and push that touches this folder,
  the built page or the catalogue script: `npm run check`, then `npm test`.
- **Pages** (`.github/workflows/pages.yml`) runs `node rinf-value-source/build.mjs --check` before it copies the page
  to `values.html`. A stale page stops the deploy.
- **Before a release**, run `npm run test:live`. It checks against the live endpoint that the map follows the
  parameter, that an all-country map draws every country, that counts are of what is in force today, and that a
  failed query is reported while the rest of the run is shown.

[`REVIEW.md`](REVIEW.md) is the production-readiness review: what was found and fixed, and what is left.
