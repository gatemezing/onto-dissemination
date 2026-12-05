# Production-readiness review: RINF Value Explorer

Review of `scripts/assets/era-rinf-value-explorer.html` (2,895 lines, 251 KB) as of `origin/main` 75b9e19
(5 December 2026), before it moved into this source folder. Findings are classed BLOCKER, MAJOR, MINOR or SUGGESTION.
Each one says whether it is fixed in this change, accepted as a decision, or left open.

## What was already sound

- **Queries are guarded.** Every property IRI goes through `safeUri` and every date through `safeDay` before it reaches
  a query string. The unit tests parse every query the page can send (more than 800) with sparqljs.
- **HTML from data is escaped on the main page.** Every `innerHTML` that carries values, labels or IRIs uses `esc()`.
  Status text goes through `textContent`. The URL hash is matched only against the catalogue.
- **The endpoint is treated kindly.** At most six requests are in flight per run, which is also the browser's
  per-host limit. Each query has a 150 s timeout and stops when the user cancels. A failed query is reported per
  parameter, and the rest of the run is still shown.
- **External code is pinned.** Leaflet 1.9.4 from unpkg, with SRI hashes, in the page and in the pop-out.
- **The data rules are documented where they act.** The validity rule, the part-whole directions and the row caps
  each carry the measurement that motivated them.

## Findings

### MAJOR

**M1. The pop-out map runs markup from the data. Fixed.**
"Open map in new window" builds a page as a string and opens it from a `blob:` URL, so it runs with this page's
origin. Two paths let a RINF value become active content there:
1. The legend labels are raw parameter values (`String(it.v)`), and the pop-out puts them into `innerHTML`.
2. The whole payload is `JSON.stringify`'d into an inline `<script>`. JSON does not escape `</script>`, so a value
   containing it ends the script, and what follows is parsed as HTML.

The values are written by around a hundred publishers, and nothing in the pipeline forbids `<` in a literal. Any of
them could run script on `gatemezing.github.io` for a user who opens the pop-out.

The fix:
- labels are escaped before they are serialised;
- the payload is serialised with `<`, U+2028 and U+2029 written as `\u` escapes, so nothing in it can end or alter
  the inline script.

`test/popout.test.mjs` failed before the fix ("a value closed the inline script") and passes after it, in both map
modes. In Chromium, a legend value of `</script><img src=x onerror=…>` added an element to the old pop-out. The new
pop-out shows the value as text.

Fixing this exposed a second trap, in how the page itself is built. The first version of the fix explained itself in a
comment that quoted an HTML comment opener. In an inline script followed by the pop-out's `'<script>'` strings, that
opener puts the HTML parser in a state where it skips the real closing tag. The page then loaded with no script and no
error. The vm tests did not notice, because they cut the script out with a regular expression. Now:
- the build refuses `<!--` in a script, as it refuses `</script>`, and names the file and line;
- `build.test.mjs` checks the inline script of the built page for both, and checks that the build refuses them.

**M2. A 2,900-line file, edited by hand and rewritten every night by a bot. Fixed.**
CSS, markup, 2,400 lines of script and a generated 92 KB data line lived in one file. The nightly catalogue job
rewrote that file in place with a regular expression. Now:
- the sources live in `src/`, split by responsibility;
- the generated data is its own file;
- a zero-dependency build concatenates them, and it rebuilt the deployed page byte for byte before any change.

`build.test.mjs` fixes the contract:
- every source file is built, and only once;
- no two files declare the same global;
- each file compiles on its own, so a syntax error names its file;
- the committed page equals the build.

**M3. The tests did not run anywhere. Fixed.**
The unit test needed a manual `npm install --no-save` and was not in CI. A refactor or a nightly data change could
break every query unnoticed. Now:
- `npm test` runs in `.github/workflows/rinf-value-explorer.yml` on every pull request and push that touches the
  explorer;
- `sparqljs` is pinned in `package-lock.json`;
- the Pages deploy refuses a page that its sources would not build.

### MINOR

**m1. CSV cells are not defused against spreadsheet formulas. Accepted.**
A value that starts with `=`, `+`, `-` or `@` is a formula when the CSV is opened in a spreadsheet. The CSV export
keeps values verbatim on purpose: it is the format for data reuse, where a defusing apostrophe would corrupt values
such as `-8.61` or `+3 °C`. The XLSX export, the one meant for spreadsheet users, writes every text as a shared
string, which a spreadsheet never evaluates. Revisit if a value starting with `=` or `@` ever appears in RINF.

**m2. The catalogue script read and wrote the page without an explicit encoding. Fixed.**
`Path.read_text()` used the locale's encoding. It now reads and writes `catalog.generated.js` as UTF-8.

**m3. No Content-Security-Policy. Open.**
A policy would turn a missed escape into a blocked script rather than an executed one. It needs care: the page and
the pop-out are inline scripts, so the build would have to emit their SHA-256 hashes. A `blob:` page inherits the
opener's policy. The policy must allow `connect-src` to the endpoint and `img-src` to the Esri and OpenRailwayMap
tile hosts. Do it with a browser test that opens the pop-out under the policy.

**m4. Shared global scope across files. Accepted for now.**
The files share globals because the page always did, and keeping that made the first build byte-identical. Moving
to ES modules (bundled into one IIFE) would make dependencies explicit. It is worth doing once the UI files have
tests of their own. The duplicate-name test guards the shared scope meanwhile.

### SUGGESTION

- **s1.** Run `npm run test:live` on a schedule (weekly, `workflow_dispatch` too) to catch endpoint or data changes
  that break the page. It sends real queries to ERA's production endpoint, including an all-country map, so agree
  the schedule with ERA first.
- **s2.** `scripts/assets/era-rinf-value-explorer-v0.html` is a dead copy of the first version, which nothing deploys.
  Move it to an archive folder or delete it.
- **s3.** Leaflet comes from unpkg. If unpkg is unreachable, the map fails but the rest works. Inline Leaflet
  (≈150 KB) if the page must work fully offline.

## How this change was verified

- The build rebuilt the deployed page byte for byte (`cmp`) before any change in behaviour.
- `npm test`: build contract, helpers, every query parses, validity and part-whole rules, pop-out escaping (24 tests).
- A Playwright check (Chromium, over HTTP) opened the pop-out of the old and the new page with a hostile legend value:
  one injected element before, none after, and the value shown as text.
- `npm run test:live`: Playwright against the live endpoint.
- `scripts/build-rinf-parameter-catalog.py` was run against the live endpoint through the new data file and build.
