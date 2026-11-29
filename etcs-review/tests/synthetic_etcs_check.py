#!/usr/bin/env python3
"""Live browser check of the ETCS additions to the synthetic-data page (scripts/assets/era-synthetic-rdf.html):

- ETCS coherence: no ETCS object whose level is not 1, 2, 3 or "under construction" keeps any of the 27 parameters
  the v4.0.0 rule makes applicable; a dependant (transmitted track conditions) appears only where its yes/no says yes;
- the N-Triples download holds exactly what the page shows;
- the Checks tab runs the v4.0.0 ETCS rule, as written and read conditionally;
- the same seed gives the same data across page loads (Python's string hashing is pinned);
- another class (a section of line) still generates, without an ETCS section.

Needs Playwright (pip install playwright && playwright install chromium); the page loads Pyodide and the UAT shapes.
Usage: python3 etcs-review/tests/synthetic_etcs_check.py
"""
import functools, hashlib, http.server, pathlib, socketserver, sys, threading
from playwright.sync_api import sync_playwright

ASSETS = pathlib.Path(__file__).resolve().parent.parent.parent / "scripts" / "assets"
ERA = "http://data.europa.eu/949/"
APPLICABLE = """etcsBaseline etcsInfillLineAccess etcsInfill hasEtcsNationalPacket44 etcsNationalPacket44Function hasETCSRestrictionsConditions
etcsRestrictionsConditionsDoc trainIntegrityOnBoardRequired etcsSystemCompatibility etcsMVersion etcsTransmitsTrackConditions
etcsTransmittedTrackConditions etcsImplementsLevelCrossingProcedure reasonsEtcsRadioBlockCenterReject dNvroll qNvemrrls vNvallowovtrp
vNvsupovtrp dNvovtrp tNvovtrp dNvpotrp tNvcontact mNvcontact mNvderun qNvdriverAdhes qNvsbtsmperm nationalValuesBrakeModel""".split()
failures = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        failures.append(what)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def generate(browser, url):
    page = browser.new_page(viewport={"width": 1280, "height": 800}, accept_downloads=True)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url)
    page.wait_for_function("document.getElementById('engTxt').textContent.startsWith('Engine ready')", timeout=240000)
    page.click("#go")
    page.wait_for_function("document.getElementById('engTxt').textContent.startsWith('Done')", timeout=240000)
    return page, errors


def main():
    srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ASSETS)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}/era-synthetic-rdf.html"
    etcs_url = base + "#c=ETCS&n=24&cc=DEU&seed=7&preset=core"
    with sync_playwright() as p:
        browser = p.chromium.launch()

        print("--- twenty-four ETCS objects")
        page, errors = generate(browser, etcs_url)
        objs = page.evaluate("""(era) => { const st = S.result.store;
          return st.getSubjects(RDF + 'type', era + 'ETCS', null).map(t => t.value).map(s => ({ s,
            level: ((st.getObjects(s, era + 'etcsLevelType', null)[0] || {}).value || '').split('/').pop(),
            props: [...new Set(st.getQuads(s, null, null, null).map(q => q.predicate.value.replace(era, '')))],
            tcFlag: st.getObjects(s, era + 'etcsTransmitsTrackConditions', null).some(o => o.value === 'true') })) }""", ERA)
        check(len(objs) == 24, f"24 ETCS objects ({len(objs)})")
        stray = [o["s"].rsplit("/", 1)[1] for o in objs if o["level"] not in ("20", "30", "80", "70") and set(o["props"]) & set(APPLICABLE)]
        check(not stray, f"no level 0, NTC or level-less ETCS keeps an applicable parameter {stray[:3]}")
        installed = [o for o in objs if o["level"] in ("20", "30", "80")]
        check(installed and all("etcsBaseline" in o["props"] for o in installed), f"the {len(installed)} installed ones keep theirs")
        dep = [o["s"].rsplit("/", 1)[1] for o in objs if "etcsTransmittedTrackConditions" in o["props"] and not o["tcFlag"]]
        check(not dep, f"transmitted track conditions only where etcsTransmitsTrackConditions is true {dep[:3]}")
        with page.expect_download() as dl:
            page.click("#dlNt")
        nt = pathlib.Path(dl.value.path()).read_text()
        check(len([l for l in nt.splitlines() if l.strip()]) == page.evaluate("S.result.triples") == page.evaluate("S.result.store.size"),
              "the N-Triples download is what the page shows")
        page.click('.tab[data-tab="checks"]')
        text = page.inner_text("#checks")
        check("ETCS rules of ERA Ontology v4.0.0" in text and "As written:" in text and "Read conditionally:" in text,
              "the Checks tab runs the v4.0.0 ETCS rule, both ways")
        rule = page.evaluate("etcsRule(S.result.store).filter(x => x.installed)")
        check(rule and all(x["asWritten"] for x in rule), "as written, no installed ETCS passes (the rule asks for two track properties)")
        check(all(set(x["conditional"]) <= {"etcsNationalPacket44Function", "etcsRestrictionsConditionsDoc"} for x in rule),
              "read conditionally, only the two track properties are ever missing")
        check(not errors, f"no page errors {errors[:2]}")
        first = hashlib.sha1("\n".join(sorted(nt.splitlines())).encode()).hexdigest()
        page.close()

        print("--- same seed, same data, across page loads")
        page, errors = generate(browser, etcs_url)
        again = hashlib.sha1("\n".join(sorted(page.evaluate("S.result.nt").splitlines())).encode()).hexdigest()
        check(first == again, f"a second load gives the same N-Triples ({first[:10]} / {again[:10]})")
        page.close()

        print("--- another class is unaffected")
        page, errors = generate(browser, base + "#c=SectionOfLine&n=4&cc=BEL&seed=3&preset=required")
        page.click('.tab[data-tab="checks"]')
        check(page.evaluate("S.result.main.length") == 4 and "ETCS rules" not in page.inner_text("#checks") and page.evaluate("!S.result.etcs.dropped"),
              "four sections of line, no ETCS section, nothing dropped")
        check(not errors, f"no page errors {errors[:2]}")
        browser.close()

    print(f"{len(failures)} FAILED" if failures else "all checks pass")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
