#!/usr/bin/env python3
"""Live browser check of <era-reference-codes> (reference-codes/), against graph.data.era.europa.eu.

- Organisation codes: the register loads whole (as many codes as OCR-KG holds, counted apart);
  a code, a name without its accents, a German spelling and a revoked code all find the right
  organisation; the detail names the primary locations it manages (as many as RINF says);
  the Excel has the portal's two worksheets and columns, every code, every revocation.
- Primary location codes: the index holds every code RINF has; a station named only through its
  operational point is found; the detail names the company from OCR-KG; the Excel opens.
- Cross-links, keyboard, shareable addresses, and the element inside someone else's page (its own
  styles, a dark theme, a narrow column, the erc-select event).

Needs Playwright (pip install playwright openpyxl && playwright install chromium).
Usage: python3 reference-codes/tests/live_check.py
"""
import functools, http.server, json, pathlib, socketserver, sys, tempfile, threading, urllib.request
import openpyxl
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
GRAPH = "https://graph.data.era.europa.eu/repositories/"
TELEREF_COLUMNS = ['Organisation Name', 'Organisation Acronym', 'Code', 'Second code', 'Code details', 'Allocation date',
                   'Address', 'Zipcode', 'City', 'Country', 'Email', 'Phone', 'Website', 'Revoked Codes', 'Domains of Activity']


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


failures = []
def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        failures.append(what)


def count(repo, query):
    req = urllib.request.Request(GRAPH + repo, data=query.encode(), method="POST", headers={
        "Content-Type": "application/sparql-query", "Accept": "application/sparql-results+json"})
    with urllib.request.urlopen(req, timeout=150) as r:
        return int(json.load(r)["results"]["bindings"][0]["n"]["value"])


E = "document.querySelector('era-reference-codes')"
ORGS_READY = f"(e => e && e.org && e.org.status === 'ready')({E})"
PLS_READY = f"(e => e && e.pl && e.pl.status === 'ready')({E})"
def sel(page, css):
    return page.locator("era-reference-codes >> " + css)
def typed(page, box, text):
    sel(page, box).fill(text)
    page.wait_for_timeout(350)


def main():
    srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}/"
    out = pathlib.Path(tempfile.mkdtemp())
    n_orgs = count("OCR-KG", "PREFIX era: <http://data.europa.eu/949/> SELECT (COUNT(DISTINCT ?c) AS ?n) WHERE { ?o a era:Body ; era:organisationCode ?c }")
    n_revoked = count("OCR-KG", "PREFIX era: <http://data.europa.eu/949/> SELECT (COUNT(DISTINCT ?r) AS ?n) WHERE { ?o era:changeActivity/era:revokedCode ?r FILTER(!REGEX(?r, '^-+$')) }")
    n_pls = count("rinf-plus", "PREFIX era: <http://data.europa.eu/949/> SELECT (COUNT(DISTINCT ?c) AS ?n) WHERE { ?p a era:PrimaryLocation ; era:primaryLocationCode ?c }")
    n_sncf = count("rinf-plus", "PREFIX era: <http://data.europa.eu/949/> SELECT (COUNT(DISTINCT ?c) AS ?n) WHERE { ?b era:organisationCode|era:roleOf/era:organisationCode \"0087\" . ?p era:infrastructureManager ?b ; a era:PrimaryLocation ; era:primaryLocationCode ?c }")

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 900}, accept_downloads=True)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        print("--- organisation codes")
        page.goto(base)
        page.wait_for_function(ORGS_READY, timeout=90000)
        check(page.evaluate(f"{E}.org.items.length") == n_orgs, f"the whole register loads: {n_orgs:,} codes, as OCR-KG counts them")
        # "obb" alone ranks OBB Italia first (the tighter match), and "reseau" a name that starts with it: both right
        for q, want in (("0087", "0087"), ("sncf", "0087"), ("sncf reseau", "0087"), ("obb infra", "0081"), ("oebb infra", "0081")):
            typed(page, "#orgQ", q)
            first = sel(page, "#orgList .row").first.get_attribute("data-code")
            check(first == want, f"“{q}” → {want} first ({first})")
        typed(page, "#orgQ", "P0EF")
        check("held revoked code P0EF" in sel(page, "#orgList .row").first.inner_text(), "a revoked code finds the organisation that held it")
        typed(page, "#orgQ", "sncf")
        sel(page, "#orgQ").press("ArrowDown")
        check(page.evaluate(f"{E}.shadowRoot.activeElement && {E}.shadowRoot.activeElement.dataset.code") == "0087", "↓ from the search box moves to the results")
        page.keyboard.press("Enter")
        page.wait_for_function(f"(m => m && m.status === 'ready')({E}.org.managed.get('0087'))", timeout=60000)
        detail = sel(page, "#orgDetail").inner_text()
        check(f"{n_sncf:,} primary location codes name it" in detail, f"the detail counts the {n_sncf:,} primary locations it manages, as RINF does")
        check("Infrastructure Manager (IM)" in detail and "France" in detail, "with its domains of activity and its country, labelled")
        check(page.evaluate("location.hash") == "#org=0087", "the address keeps the open organisation")
        with page.expect_download() as dl:
            sel(page, "#orgXlsAll").click()
        f = out / dl.value.suggested_filename
        dl.value.save_as(f)
        wb = openpyxl.load_workbook(f)
        names = [ws.title for ws in wb.worksheets]
        ws, rv = wb.worksheets[0], wb.worksheets[1]
        check(names[0].endswith("__OrganisationCodes") and names[1:] == ["RevokedCodes", "About"], f"the portal's worksheets: {names}")
        check([c.value for c in ws[1]][:15] == TELEREF_COLUMNS, "the portal's 15 columns, in its order")
        check(ws.max_row - 1 == n_orgs and rv.max_row - 1 == n_revoked, f"every code ({ws.max_row - 1:,}) and every revocation OCR-KG holds ({rv.max_row - 1})")
        row = next(r for r in ws.iter_rows(min_row=2, values_only=True) if r[2] == "0087")
        check(row[0] == "Sncf Réseau" and hasattr(row[5], "year") and "Infrastructure Manager (IM)" in row[14], "a row: name, an Excel date, the domains")

        print("--- primary location codes")
        sel(page, "button[data-show-managed]").click()
        page.wait_for_function(PLS_READY, timeout=200000)
        check(page.evaluate(f"{E}.pl.items.length") == n_pls, f"the index holds every code RINF has ({n_pls:,})")
        check(page.evaluate(f"{E}.pl.results.length") == n_sncf and "Managed by 0087" in sel(page, "#plManaged").inner_text(),
              "“Show all” lists the organisation's locations, and says so")
        sel(page, "#plManaged button").click()
        typed(page, "#plQ", "koeln hbf")
        first = sel(page, "#plList .row").first
        check(first.get_attribute("data-code") == "DE15705" and "operational point" in first.inner_text(),
              "Köln Hbf is found though RINF names the location only through its operational point")
        typed(page, "#plQ", "wien westbf")
        sel(page, "#plQ").press("Enter")
        page.wait_for_function(f"(e => {{ const d = e.pl.details.get('AT01001'); return d && d.status === 'ready'; }})({E})", timeout=60000)
        page.wait_for_timeout(200)
        d = sel(page, "#plDetail").inner_text()
        check("ÖBB-Infrastruktur AG" in d and "1 Jan 2013" in d, "the detail: company from OCR-KG, validity from RINF")
        sel(page, "#plDetail button[data-open-org]").click()
        page.wait_for_timeout(300)
        check(page.evaluate(f"{E}.tab") == "org" and page.evaluate(f"{E}.org.selected") == "0081", "the company opens in Organisation codes")
        sel(page, "#tab-plc").click()
        with page.expect_download() as dl:
            sel(page, "#plXls").click()
        f = out / dl.value.suggested_filename
        dl.value.save_as(f)
        ws = openpyxl.load_workbook(f).worksheets[0]
        check(ws.max_row == 3 and ws["B2"].value == "AT01001" and ws["E2"].value == "ÖBB-Infrastruktur AG", f"the results' Excel ({ws.max_row - 1} rows)")
        check(not errors, f"no page errors {errors[:3]}")

        print("--- the labels query fails")
        page4 = browser.new_page(accept_downloads=True)
        def no_labels(route):
            if "?kind" in (route.request.post_data or ""):
                return route.fulfill(status=503, headers={"Access-Control-Allow-Origin": "*"}, body="busy (test)")
            return route.continue_()
        page4.route("https://graph.data.era.europa.eu/**", no_labels)
        page4.goto(base)
        page4.wait_for_function(ORGS_READY, timeout=90000)
        check(page4.evaluate(f"{E}.org.items.length") == n_orgs, "the register still loads")
        with page4.expect_download() as dl:
            sel(page4, "#orgXlsAll").click()
        f = out / ("nolabels-" + dl.value.suggested_filename)
        dl.value.save_as(f)
        about = {r[0]: r[1] for r in openpyxl.load_workbook(f)["About"].iter_rows(values_only=True)}
        check("could not be read" in (about.get("Domains of activity") or ""), "and the Excel says its domains are identifiers, not labels")
        page4.close()

        print("--- shareable addresses")
        page2 = browser.new_page()
        page2.goto(base + "#plc=AT01001")
        page2.wait_for_function(f"(e => {{ const d = e && e.pl && e.pl.details.get('AT01001'); return d && d.status === 'ready'; }})({E})", timeout=60000)
        check(page2.evaluate(f"{E}.tab") == "plc" and "Wien Westbf" in sel(page2, "#plDetail").inner_text(), "#plc=AT01001 opens it")
        page2.close()

        print("--- inside someone else's page")
        host = base + "host-test.html"
        html = ("<!doctype html><meta charset=utf-8><style>body{font-family:Georgia,serif;margin:0} .col{width:420px}"
                " era-reference-codes{--erc-accent:rgb(0, 68, 148)}</style><div class=col>"
                "<era-reference-codes theme=dark no-header></era-reference-codes></div>"
                "<script>window.picked=[];document.addEventListener('erc-select',e=>picked.push(e.detail))</script>"
                "<script type=module src='era-reference-codes.js'></script>")
        page3 = browser.new_page(viewport={"width": 1000, "height": 800})
        errs3 = []
        page3.on("pageerror", lambda e: errs3.append(str(e)))
        page3.route(host, lambda route: route.fulfill(status=200, content_type="text/html", body=html))
        page3.goto(host)
        page3.wait_for_function(ORGS_READY, timeout=90000)
        check(sel(page3, ".hd").is_hidden(), "no-header hides its title")
        check(page3.evaluate(f"getComputedStyle({E}.shadowRoot.querySelector('.erc')).backgroundColor") == "rgb(15, 23, 36)", "theme=dark")
        check(page3.evaluate(f"getComputedStyle({E}.shadowRoot.querySelector('#tab-org')).color") == "rgb(0, 68, 148)", "the host's --erc-accent")
        typed(page3, "#orgQ", "0087")
        sel(page3, "#orgList .row").first.click()
        page3.wait_for_timeout(200)
        check(sel(page3, "#orgList").is_hidden() and sel(page3, "#orgDetail").is_visible(), "a narrow column shows the detail alone")
        sel(page3, "#orgDetail button[data-back]").click()
        check(sel(page3, "#orgList").is_visible(), "and “← Results” goes back")
        check(page3.evaluate("picked") == [{"kind": "organisation", "code": "0087", "name": "Sncf Réseau"}], "the host hears erc-select, with the code and the name")
        check(page3.evaluate("location.hash") == "", "without sync-url, the host's address is left alone")
        check(page3.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1"), "no horizontal scroll")
        check(not errs3, f"no page errors {errs3[:3]}")

        print("--- the usage page: every example runs, and its code is what runs")
        page5 = browser.new_page(viewport={"width": 1366, "height": 900}, accept_downloads=True)
        errs5, register = [], []
        page5.on("pageerror", lambda e: errs5.append(str(e)))
        page5.on("request", lambda r: register.append(1) if r.frame == page5.main_frame and r.method == "POST" and "one row each" in (r.post_data or "") else None)
        page5.goto(base + "usage.html")
        shown = {x.get_attribute("data-show"): x.inner_text() for x in page5.locator("pre[data-show]").all()}
        check(len(shown) == 7 and not any("BASE" in v for v in shown.values()) and all("gatemezing.github.io/onto-dissemination/reference-codes" in v for v in shown.values() if "script" in v or "iframe" in v),
              "seven code blocks, each pointing at the published element")
        check("addEventListener('erc-select'" in shown["picker"] and 'no-header page-size="20"' in shown["picker"], "the picker's code is its source, as written")
        for ex in ("embed", "picker", "brand", "sidebar", "data", "frame"):
            page5.click(f'[data-demo="{ex}"] .run')
        page5.wait_for_function("[...document.querySelectorAll('[data-demo] era-reference-codes')].every(e => e.org && e.org.status === 'ready')", timeout=90000)
        check(len(register) == 2, f"four elements read the register once between them (+1 for the data example's own read): {len(register)} reads")
        page5.click("#ru-find")
        picker = page5.locator("#ru-picker era-reference-codes")
        picker.locator("#orgQ").fill("sncf voyageurs")
        page5.wait_for_timeout(350)
        picker.locator("#orgQ").press("Enter")
        page5.wait_for_timeout(300)
        check(page5.input_value("#ru-code") == "1187" and page5.inner_text("#ru-name") == "SNCF-Voyageurs" and not page5.evaluate("document.getElementById('ru-picker').open"),
              "the picker fills the form field from erc-select and closes")
        check(page5.evaluate("getComputedStyle(document.querySelector('era-reference-codes.my-brand').shadowRoot.querySelector('#tab-org')).color") == "rgb(127, 220, 188)",
              "the brand example's colours apply")
        page5.wait_for_function("!document.getElementById('im-xlsx').hidden", timeout=60000)
        n_im = int(page5.inner_text("#im-summary").split(" ")[0])
        with page5.expect_download() as dl:
            page5.click("#im-xlsx")
        f = out / "im.xlsx"
        dl.value.save_as(f)
        ws = openpyxl.load_workbook(f).worksheets[0]
        check(ws.max_row - 1 == n_im and "Infrastructure Manager (IM)" in (ws.cell(2, 15).value or ""), f"the data-only example: {n_im} managers, an Excel with labelled domains")
        page5.frame_locator('[data-demo="frame"] iframe').locator("era-reference-codes").wait_for(timeout=30000)
        check(page5.locator('[data-demo="frame"] iframe').count() == 1, "the frame example loads the published page")
        check(not errs5, f"no page errors {errs5[:3]}")
        browser.close()

    print(f"{len(failures)} FAILED" if failures else "all checks pass")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
