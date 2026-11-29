#!/usr/bin/env python3
"""Live browser check of the Primary Locations page (scripts/assets/era-plc-extraction.html),
against graph.data.era.europa.eu:

- "Countries on a date": the facet counts arrive for every country, and a country's count is the
  number of rows its extraction returns, and an independent count of the codes in force that day;
- the one query the page shows is the one it sends, and its "Open in GraphDB" link opens the
  workbench with that exact query;
- every country in one query: one row per country and code, as many as the counts say;
- a shareable link reproduces the run; a query the endpoint gives up on offers one query per country;
- "One country, by national line" still runs.

The failure is injected (HTTP 503) for the multi-country query; everything else is live.
Needs Playwright (pip install playwright && playwright install chromium).

Usage: python3 scripts/tests/plc_extraction_check.py [--quick]   (--quick skips the every-country run)
"""
import csv, datetime, functools, http.server, io, json, pathlib, socketserver, sys, threading, urllib.request
from playwright.sync_api import sync_playwright

ASSETS = pathlib.Path(__file__).resolve().parent.parent / "assets"
ENDPOINT = "https://graph.data.era.europa.eu/repositories/rinf-plus"
QUICK = "--quick" in sys.argv
DAY = f"{datetime.date.today().year + 1}-01-01"   # the "1 Jan" quick date


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


failures = []
def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        failures.append(what)


def sparql(query):
    req = urllib.request.Request(ENDPOINT, data=query.encode(), method="POST", headers={
        "Content-Type": "application/sparql-query", "Accept": "application/sparql-results+json"})
    with urllib.request.urlopen(req, timeout=150) as r:
        return json.load(r)["results"]["bindings"]


def in_force_codes(cc, day):
    """Written apart from the page: France's resources all carry era:inCountry."""
    bound = "(time:inXSDDate|time:inXSDDateTimeStamp|time:inXSDDateTime)"
    return int(sparql(
        "PREFIX era: <http://data.europa.eu/949/> PREFIX time: <http://www.w3.org/2006/time#> "
        f"SELECT (COUNT(DISTINCT ?code) AS ?n) WHERE {{ ?pl a era:PrimaryLocation ; "
        f"era:inCountry <http://publications.europa.eu/resource/authority/country/{cc}> ; era:primaryLocationCode ?code . "
        f"FILTER NOT EXISTS {{ ?pl era:validity/time:hasBeginning/{bound} ?b FILTER(SUBSTR(STR(?b), 1, 10) > \"{day}\") }} "
        f"FILTER NOT EXISTS {{ ?pl era:validity/time:hasEnd/{bound} ?e FILTER(SUBSTR(STR(?e), 1, 10) < \"{day}\") }} }}")[0]["n"]["value"])


COUNTED = "countCache.get(fDay()) instanceof Map"
RAN = "!fRunning && lastRun && lastRun.mode === 'facet'"

def counts(page):
    return page.evaluate("() => Object.fromEntries([...countCache.get(fDay())].map(([c, k]) => [c, k.valid]))")

def run_facet(page):
    page.click("#fRun")
    page.wait_for_function(RAN, timeout=300000)


def main():
    srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ASSETS)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}/era-plc-extraction.html"
    with sync_playwright() as p:
        browser = p.chromium.launch()

        print(f"--- countries on a date ({DAY})")
        page = browser.new_page(viewport={"width": 1366, "height": 900})
        errors, sent = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: sent.append(r.post_data) if r.method == "POST" and r.headers.get("accept") == "text/csv" else None)
        page.goto(base)
        check(page.is_visible("#facetPanel") and page.is_hidden("#linePanel"), "the page opens on 'Countries on a date'")
        page.wait_for_function(COUNTED, timeout=150000)
        page.click(f"#fPresets button[data-d='{DAY}']")
        page.wait_for_function(f"fDay() === '{DAY}' && {COUNTED}", timeout=150000)
        n = counts(page)
        check(len([c for c, v in n.items() if v]) >= 24 and all(c not in n for c in ("PRT", "IRL", "EST")),
              f"the counts arrive for every country that publishes primary locations ({len(n)})")
        check(page.inner_text('label.fc:has(input[value="PRT"]) .ct') == "none", "a country with none says so")
        fra = in_force_codes("FRA", DAY)
        check(n["FRA"] == fra, f"France's count is the codes in force on {DAY} ({n['FRA']:,}; counted apart: {fra:,})")
        page.check('label.fc input[value="FRA"]')
        page.check('label.fc input[value="LUX"]')
        check(page.inner_text("#fRun").startswith(f"Extract {n['FRA'] + n['LUX']:,} "), "the button says how many rows: " + page.inner_text("#fRun"))
        shown = page.text_content("#fQuery")
        href = page.get_attribute("#fOpen", "href")
        sent.clear()
        run_facet(page)
        per = page.evaluate("lastRun.per")
        check(per == {"FRA": n["FRA"], "LUX": n["LUX"]}, f"one row per code, as many as the counts ({per})")
        check(len(sent) == 1 and sent[0] == shown, "one query is sent, and it is the one shown")
        check(page.evaluate("document.getElementById('sparqlDetails').open") and
              page.locator("#sparqlOut pre").first.text_content() == shown, "the results show that query, open")
        with page.expect_download() as dl:
            page.click("#csvBtn")
        rows = list(csv.reader(io.StringIO(pathlib.Path(dl.value.path()).read_text(encoding="utf-8-sig"))))
        check(rows[0][:3] == ["country", "primary_location_code", "country_rule"] and "selected_lines" not in rows[0]
              and len(rows) - 1 == sum(per.values()), f"the CSV: {len(rows) - 1:,} rows, {len(rows[0])} columns")
        check(dl.value.suggested_filename.startswith(f"RINF_primary_locations_FRA-LUX_valid_{DAY}_"), dl.value.suggested_filename)
        rows_before = page.evaluate("lastRun.rows.map(r => r.country + r.code + r.name + r.vBegin + r.opIds).join('\\n')")

        print("--- changing the selection")
        page.focus('label.fc input[value="LUX"]')
        page.keyboard.press("Space")
        check(page.evaluate("document.activeElement.value") == "LUX" and not page.is_checked('label.fc input[value="LUX"]'),
              "a keyboard user keeps the focus on the country they untick")
        check(page.inner_text("#fStatus").startswith("The results below are for FRA, LUX"),
              "results that no longer match the selection say so: " + page.inner_text("#fStatus")[:60])
        page.keyboard.press("Space")
        check(page.inner_text("#fStatus").startswith("Done"), "and stop saying so when it matches again")

        print("--- the query opens in GraphDB")
        check(href and len(href) <= 7500, f"a workbench link of {len(href or ''):,} characters")
        wb = browser.new_page()
        status = wb.goto(href).status
        opened = False
        for _ in range(12):
            wb.wait_for_timeout(2000)
            if shown in wb.evaluate("() => [...document.querySelectorAll('.CodeMirror')].map(e => e.CodeMirror ? e.CodeMirror.getValue() : '')"):
                opened = True
                break
        check(status == 200 and opened, f"the workbench opens with the exact query (HTTP {status})")
        wb.close()

        print("--- a shareable link reproduces the run")
        link = page.url
        check(link.endswith(f"#m=f&c=FRA&c=LUX&d={DAY}"), link.split("#")[1])
        page2 = browser.new_page()
        page2.goto(link + "&run=1")
        page2.wait_for_function(RAN, timeout=300000)
        check(page2.evaluate("lastRun.rows.map(r => r.country + r.code + r.name + r.vBegin + r.opIds).join('\\n')") == rows_before,
              "the same rows")
        page2.close()

        print("--- a query the endpoint gives up on")
        def busy(route):
            body = route.request.post_data or ""
            if route.request.headers.get("accept") == "text/csv" and "eu:FRA eu:LUX" in body:
                return route.fulfill(status=503, headers={"Access-Control-Allow-Origin": "*"}, body="busy (test)")
            return route.continue_()
        page.route("https://graph.data.era.europa.eu/**", busy)
        page.click("#fRun")
        page.wait_for_selector("#fStatus .altBtn", timeout=60000)
        check("overloaded" in page.inner_text("#fStatus"), "the error says the endpoint gave up")
        page.click("#fStatus .altBtn")
        page.wait_for_function(RAN + " && lastRun.split", timeout=300000)
        check(page.evaluate("lastRun.rows.map(r => r.country + r.code + r.name + r.vBegin + r.opIds).join('\\n')") == rows_before,
              "'one query per country' gives the same rows")
        page.unroute("https://graph.data.era.europa.eu/**")

        if not QUICK:
            print("--- every country, one query")
            page.click("#fAll")
            run_facet(page)
            per = page.evaluate("lastRun.per")
            want = {c: v for c, v in n.items() if v}
            check(per == want, f"{sum(per.values()):,} rows in {len(per)} countries, as the counts say"
                  + ("" if per == want else f" (differ: {[c for c in set(per) | set(want) if per.get(c) != want.get(c)]})"))
            check(page.evaluate("lastRun.all") and page.evaluate("!lastRun.log[0].query.includes('VALUES ?ic')"),
                  f"asked as every country, unrestricted, in {page.evaluate('lastRun.stats.querySeconds'):.0f} s")
            check(page.evaluate("new Set(lastRun.rows.map(r => r.country + '|' + r.code)).size === lastRun.rows.length"),
                  "no (country, code) twice")
        check(not errors, f"no page errors {errors[:3]}")
        page.close()

        print("--- one country, by national line")
        page = browser.new_page(viewport={"width": 1366, "height": 900})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "#c=LUX&run=1")
        page.wait_for_function("lastRun && lastRun.mode === 'lines' && !document.getElementById('runBtn').disabled", timeout=300000)
        check(page.is_visible("#linePanel") and page.is_hidden("#facetPanel"), "an old link opens the by-line tab")
        check(page.evaluate("lastRun.rows.length") > 100, f"and runs ({page.evaluate('lastRun.rows.length')} rows for Luxembourg)")
        check(not errors, f"no page errors {errors[:3]}")
        browser.close()

    print(f"{len(failures)} FAILED" if failures else "all checks pass")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
