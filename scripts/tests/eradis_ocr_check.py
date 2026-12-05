#!/usr/bin/env python3
"""Browser check of the OCR organisation codes in the ERADIS Explorer (scripts/assets/era-eradis-explorer.html),
served over http, with the snapshot it ships:

- a declaration whose applicant and authorised representative both have an OCR code shows each code under
  the name, linked to the register's record (reference-codes/#org=CODE), with the rule in its tooltip,
  in the results table and in the details;
- an organisation without a code shows none;
- the organisation pickers show the code and find an organisation by it;
- a certificate's applicant shows its code;
- the CSV export carries the codes;
- the same declaration run live on ERADIS-KG shows the same codes (skipped, and said so, when the dev
  endpoint cannot be reached).
Needs Playwright (pip install playwright && playwright install chromium).

Usage: python3 scripts/tests/eradis_ocr_check.py
"""
import functools, gzip, http.server, json, pathlib, socketserver, sys, threading
from playwright.sync_api import sync_playwright

ASSETS = pathlib.Path(__file__).resolve().parent.parent / "assets"
SNAP = json.loads(gzip.decompress((ASSETS / "era-eradis-snapshot.json.gz").read_bytes()))
CERTS = json.loads(gzip.decompress((ASSETS / "era-eradis-certificates.json.gz").read_bytes()))
ORGS = SNAP["orgs"]
ocr = lambda i: ORGS[i][5] if i is not None and len(ORGS[i]) > 5 else None

# Picked from the snapshot, so the check follows the data: the newest declaration whose applicant and
# representative have a code each (two different ones where possible), one whose applicant has none, and a certificate whose applicant has one.
BOTH = max((d for d in SNAP["decls"] if ocr(d.get("a")) and ocr(d.get("r"))),        # two codes, if any declaration has them
           key=lambda d: (ocr(d["a"])[0] != ocr(d["r"])[0], d["d"], d["id"]))
NONE = max((d for d in SNAP["decls"] if d.get("a") is not None and not ocr(d["a"]) and "r" not in d), key=lambda d: (d["d"], d["id"]))
CERT = max((c for c in CERTS["certs"] if ocr(c.get("a"))), key=lambda c: (c.get("d", ""), c["k"]))
assert sum(1 for d in SNAP["decls"] if d["id"] == BOTH["id"]) == 1, "the declaration picked should have a unique Document ID"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


failures = []
def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        failures.append(what)


def cells(page, col):
    return page.eval_on_selector_all(f"#resultsTable tbody tr td:nth-child({col})", "els => els.map(e => e.innerHTML)")


def main():
    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ASSETS)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}/era-eradis-explorer.html"
    a, r = ocr(BOTH["a"]), ocr(BOTH["r"])
    print(f"declaration {BOTH['id']}: applicant {ORGS[BOTH['a']][0]!r} -> OCR {a[0]}, representative {ORGS[BOTH['r']][0]!r} -> OCR {r[0]}")
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(accept_downloads=True)
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(url)
        pg.wait_for_function("typeof S !== 'undefined' && S && S.decls && S.decls.length > 0", timeout=60000)
        pg.wait_for_selector("#searchForm .searchBtn:not([disabled])")

        # --- snapshot: results table
        pg.check("#fStates input[value='0']"); [pg.check(f"#fStates input[value='{i}']") for i in range(1, len(SNAP["states"]))]
        pg.fill("#fDocId", BOTH["id"]); pg.click("#searchForm .searchBtn")
        pg.wait_for_function("document.querySelectorAll('#resultsTable tbody tr[data-i]').length === 1")
        app, rep = cells(pg, 5)[0], cells(pg, 6)[0]
        check(f">OCR {a[0]}<" in app and f"#org={a[0]}" in app, f"table: applicant shows OCR {a[0]}, linked to its record")
        check(f">OCR {r[0]}<" in rep and f"#org={r[0]}" in rep, f"table: authorised representative shows OCR {r[0]}")
        title = pg.get_attribute("#resultsTable tbody a.ocr", "title") or ""
        check("Organisation Codes Register" in title and a[1] in title and "same country" in title,
              "the code's tooltip names the register, the OCR name and the rule")

        # --- details
        pg.click("#resultsTable tbody tr[data-i]")
        pg.wait_for_selector("#detail:not([hidden]) dl.kv")
        detail = pg.inner_html("#detail dl.kv")
        check(f"OCR {a[0]}" in detail and f"OCR {r[0]}" in detail and a[1].replace("&", "&amp;") in detail,
              "details: both codes, with the OCR name")

        # --- an organisation without a code
        pg.fill("#fDocId", NONE["id"]); pg.click("#searchForm .searchBtn")
        pg.wait_for_function(f"[...document.querySelectorAll('#resultsTable tbody td.id')].some(td => td.textContent.startsWith({json.dumps(NONE['id'])}))")
        row = pg.eval_on_selector_all("#resultsTable tbody tr[data-i]", f"trs => trs.filter(t => t.querySelector('td.id').textContent.startsWith({json.dumps(NONE['id'])})).map(t => t.children[4].innerHTML)")
        check(row and "OCR" not in row[0], f"an applicant without a code ({ORGS[NONE['a']][0]!r}) shows none")

        # --- the organisation picker finds the representative by its code
        pg.click("#fArOrgBtn")
        pg.fill("#fArOrg .mselSearch", r[0])
        opts = pg.eval_on_selector_all("#fArOrg .mselList label", "ls => ls.map(l => l.textContent)")
        check(any(f"OCR {r[0]}" in o for o in opts), f"the representative picker finds OCR {r[0]} by its code")
        pg.keyboard.press("Escape")

        # --- CSV
        pg.fill("#fDocId", BOTH["id"]); pg.click("#searchForm .searchBtn")
        pg.wait_for_function("document.querySelectorAll('#resultsTable tbody tr[data-i]').length === 1")
        with pg.expect_download() as dl:
            pg.click("#csvBtn")
        text = pathlib.Path(dl.value.path()).read_text(encoding="utf-8-sig").splitlines()
        head = text[0].split(",")
        check("applicant_ocr_code" in head and "authorised_representative_ocr_code" in head and a[0] in text[1] and r[0] in text[1],
              "CSV: applicant_ocr_code and authorised_representative_ocr_code columns, filled")

        # --- live, same declaration
        pg.click("#searchForm .liveBtn")
        try:
            pg.wait_for_function("document.getElementById('statusArea').className === 'success' || document.getElementById('statusArea').className === 'error'", timeout=120000)
            if pg.get_attribute("#statusArea", "class") == "success":
                app, rep = cells(pg, 5)[0], cells(pg, 6)[0]
                check(f">OCR {a[0]}<" in app and f">OCR {r[0]}<" in rep, "live: the same codes for the same declaration")
            else:
                print("skip live: ERADIS-KG could not be reached -", pg.inner_text("#statusArea")[:120])
        except Exception as e:  # noqa: BLE001
            print("skip live:", e)

        # --- certificate applicant
        pg.click("#tab-cld")
        pg.wait_for_selector("#certForm .searchBtn:not([disabled])", timeout=60000)
        pg.fill("#cNumber", CERT["n"]); pg.click("#certForm .searchBtn")
        pg.wait_for_function(f"[...document.querySelectorAll('#resultsTable tbody td.id')].some(td => td.textContent.startsWith({json.dumps(CERT['n'])}))")
        ca = ocr(CERT["a"])
        app = pg.eval_on_selector_all("#resultsTable tbody tr[data-i]", f"trs => trs.filter(t => t.querySelector('td.id').textContent.startsWith({json.dumps(CERT['n'])})).map(t => t.children[6].innerHTML)")
        check(app and f">OCR {ca[0]}<" in app[0], f"certificate {CERT['n']}: applicant shows OCR {ca[0]}")

        check(not errors, "no page errors" + (f": {errors}" if errors else ""))
        b.close()
    srv.shutdown()
    print(f"{len(failures)} FAILED" if failures else "all checks pass")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
