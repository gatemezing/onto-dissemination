#!/usr/bin/env python3
"""Live browser check of the synthetic data page (scripts/assets/era-synthetic-rdf.html, deployed as synthetic.html).

For each register (RINF, EVR + ERATV, ERADIS) it generates a small set in the page (RDFGraphGen runs in Pyodide, so the
first run takes a while) and checks that:

- the Turtle parses (rdflib) and holds the classes and the chain the register promises: RINF sections; EVR vehicles with
  their types, authorisations and registrations; ERADIS declarations with the certificates they rest on, the evidence
  sets, assessment checks, invented organisations, and TSIs and constituents of era-lex;
- the ERADIS identifiers have the formats of the shapes' patterns, and the dates agree: every certificate is valid on the
  day of the declaration that cites it, and was issued before it;
- the Checks tab runs, and for EVR and ERADIS its register-structure table has no failing row;
- the page does not confuse its users: only RINF shows the infrastructure manager (country options, the IM role in the
  data, the reference-data header line, the Layout and Part of controls, the map); EVR and ERADIS show none of it, fetch
  nothing from RINF, and say "Registering country" / "Country of the applicant";
- switching registers back and forth keeps the country and restores the RINF controls;
- the browser console shows no error.

Needs Playwright (pip install playwright && playwright install chromium) and rdflib. The page is served over HTTP from
scripts/assets (the tile and shape servers refuse file://); the shapes, the ontology and RINF are read live (UAT and
production), Pyodide and the Python packages from their CDNs.

Usage: python3 scripts/tests/synthetic_check.py
"""
import functools, http.server, pathlib, re, socketserver, sys, threading
from datetime import date

import rdflib
from rdflib import RDF, RDFS, Namespace
from playwright.sync_api import sync_playwright

ASSETS = pathlib.Path(__file__).resolve().parent.parent / "assets"
ERA = Namespace("http://data.europa.eu/949/")
DCT = Namespace("http://purl.org/dc/terms/")
VPA = Namespace("https://w3id.org/vpa#")
TIME = Namespace("http://www.w3.org/2006/time#")
ORG = Namespace("http://www.w3.org/ns/org#")
RINF_HOST = "graph.data.era.europa.eu"
LONG = 300_000  # Pyodide, PyPI and the SPARQL endpoints: generous


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


failures = []
def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        failures.append(what)


def parse(ttl):
    g = rdflib.Graph()
    g.parse(data=ttl, format="turtle")
    return g


def instances(g, cls):
    return set(g.subjects(RDF.type, cls))


def generate(page, reg, count, cls=None):
    """Switches to the register (and class), generates `count` instances and returns the Turtle."""
    page.evaluate("() => { S.result = null; }")
    if page.evaluate("S.register") != reg:
        page.click(f'[data-register="{reg}"]')
    page.wait_for_function(f"S.register === '{reg}' && S.cls && S.sets['{reg}'] && document.querySelectorAll('#classList .cls').length", timeout=LONG)
    if cls:
        page.click(f'#classList .cls[data-cls$="{cls}"]')
        page.wait_for_function(f"S.cls.endsWith('{cls}')", timeout=LONG)
    page.fill("#count", str(count))
    page.wait_for_function("!!S.py", timeout=LONG)
    page.click("#go")
    page.wait_for_function(f"S.result && S.result.meta.register === '{reg}' && !document.getElementById('go').disabled", timeout=LONG)
    err = page.inner_text("#err").strip()
    check(not err, f"{reg}: generation reports no error" + (f" ({err[:200]})" if err else ""))
    return page.evaluate("S.result.ttl")


def country_options(page):
    return page.eval_on_selector_all("#country option", "os => os.map(o => o.textContent.trim())")


def visible(page, sel):
    return page.is_visible(sel)


def checks_panel(page, reg):
    """The Checks tab: it runs, shows a verdict, and (EVR, ERADIS) the register-structure table without a failing row."""
    page.click('.tab[data-tab="checks"]')
    page.wait_for_selector("#checks .verdict", timeout=30000)
    verdict = page.inner_text("#checks .verdict")
    check(bool(verdict.strip()), f"{reg}: the Checks tab runs ({verdict.strip()[:90]})")
    if reg != "rinf":
        h = page.query_selector_all("#checks h3")
        titles = [x.inner_text() for x in h]
        want = "Register structure (EVR + ERATV)" if reg == "evr" else "Register structure (ERADIS)"
        check(any(want in t for t in titles), f"{reg}: the Checks tab has its register-structure table")
        rows = page.evaluate("""() => { const hs = [...document.querySelectorAll('#checks h3')].filter(h => /Register structure/.test(h.textContent));
            return hs.flatMap(h => [...h.nextElementSibling.querySelectorAll('tr')].map(tr => [tr.querySelector('.bad') ? 'bad' : 'ok', tr.textContent.trim().slice(0, 140)])); }""")
        check(rows and all(k == "ok" for k, _ in rows), f"{reg}: every register-structure check passes ({len(rows)} rows)"
              + "".join(f"\n       FAIL row: {t}" for k, t in rows if k != "ok"))
    page.click('.tab[data-tab="ttl"]')


def run_rinf(page, requests):
    requests.clear()
    ttl = generate(page, "rinf", 3, "SectionOfLine")
    g = parse(ttl)
    check(len(instances(g, ERA.SectionOfLine)) == 3, "rinf: 3 era:SectionOfLine in the Turtle, which parses")
    opts = country_options(page)
    check(any("France · IM 0087" == o for o in opts), "rinf: the country list shows the infrastructure manager (France · IM 0087)")
    check(page.text_content("#countryLbl") == "Country", "rinf: country label is 'Country'")
    check(visible(page, "#layoutRow"), "rinf: Layout (connected / scattered) is offered for sections of line")
    check(visible(page, '.tab[data-tab="map"]'), "rinf: the Map tab is there")
    check("organisationRole/0087_IM" in ttl, "rinf: the IM role of France is used in the data (…/organisationRole/0087_IM)")
    check("# Reference data copied from RINF: the IM role" in ttl, "rinf: the header names the IM role copied from RINF")
    check(any(RINF_HOST in u for u in requests), "rinf: RINF is read (anchors and the IM role)")
    check("infrastructure manager" in page.inner_text("footer"), "rinf: the footer explains the infrastructure manager")
    checks_panel(page, "rinf")


def run_evr(page, requests):
    requests.clear()
    ttl = generate(page, "evr", 6, "Vehicle")
    g = parse(ttl)
    check(len(instances(g, ERA.Vehicle)) == 6, "evr: 6 era:Vehicle in the Turtle, which parses")
    for cls in ("VehicleType", "VehicleTypeAuthorisation", "VehicleTypeAuthorisationCase", "VehicleSet", "VehicleRegistrationCase", "VehicleRegistration"):
        check(len(instances(g, ERA[cls])) >= 1, f"evr: the chain has era:{cls}")
    opts = country_options(page)
    check(len(opts) > 20 and not any(re.search(r"\bIM\b", o) for o in opts), "evr: no country option mentions IM")
    check(any(o == "France" for o in opts), "evr: the country list is plain names (France)")
    check(page.text_content("#countryLbl") == "Registering country", "evr: country label is 'Registering country'")
    check(not visible(page, "#layoutRow") and not visible(page, "#partOfRow"), "evr: Layout and Part of are hidden")
    check(not visible(page, '.tab[data-tab="map"]') and not visible(page, "#dlGeo"), "evr: no Map tab and no GeoJSON export")
    check(visible(page, "#chainRow"), "evr: the register chain option is offered")
    check(not re.search(r"organisationRole/\d{4}_IM|imrole|_IM\b", ttl), "evr: no IM role in the Turtle")
    check("IM role" not in ttl and "RINF" not in ttl.split("\n\n")[0], "evr: the header does not mention the IM role or RINF")
    check(not any(RINF_HOST in u for u in requests), "evr: nothing is fetched from RINF")
    foot = page.inner_text("footer")
    check("infrastructure manager" not in foot and "operational points" not in foot, "evr: the footer says nothing of infrastructure managers or operational points")
    check("Part-whole" not in page.inner_text("#pane-how") and "RINF" not in page.inner_text("#pane-how").split("Sources")[0].replace("RINF shapes", ""), "evr: How it works has no RINF part-whole section")
    checks_panel(page, "evr")


def run_eradis(page, requests):
    requests.clear()
    ttl = generate(page, "eradis", 6, "ECDeclaration")
    g = parse(ttl)
    ecds = instances(g, ERA.ECDeclaration)
    clds = instances(g, ERA.CertificationLevelDocument)
    check(len(ecds) == 6, "eradis: 6 era:ECDeclaration in the Turtle, which parses")
    check(len(clds) >= 6, f"eradis: the declarations rest on certificates ({len(clds)} era:CertificationLevelDocument)")
    check(len(instances(g, ERA.CABEvidence)) == 6, "eradis: one era:CABEvidence set per declaration")
    check(len(instances(g, ERA.CABAssessmentCheck)) == len(clds), "eradis: one assessment check per certificate")
    check(len(instances(g, ERA.Body)) >= 2 and len(instances(g, ERA.OrganisationRole)) >= 3, "eradis: invented organisations and their roles (era:Body, era:OrganisationRole)")
    nobo = ERA["concepts/organisation-roles/NOBO"]
    nobo_roles = set(g.subjects(ERA.hasOrganisationRole, nobo))
    codes = [str(g.value(r, ERA.nandoCode)) for r in nobo_roles]
    check(nobo_roles and all(re.fullmatch(r"NB 9\d{3}", c) for c in codes), f"eradis: notified bodies carry invented NANDO codes NB 9xxx ({', '.join(sorted(codes))})")
    # identifiers: the shapes' patterns
    ecd_ids = [str(g.value(e, DCT.identifier)) for e in ecds]
    cld_ids = [str(g.value(c, DCT.identifier)) for c in clds]
    check(all(re.fullmatch(r"[A-Z]{2}/[A-Z0-9]{14}/[0-9]{4}/[0-9]{6}", i) for i in ecd_ids) and len(set(ecd_ids)) == len(ecd_ids),
          "eradis: declaration IDs match CC/14 characters/year/6 digits and are unique")
    check(all(re.fullmatch(r"[0-9]{4}/[0-9]/[A-Z]{2}[0-9]/[0-9]{4}/[A-Z]{3}/[A-Z]{2}/[0-9]{4}(/V[0-9]+)?", i) for i in cld_ids) and len(set(cld_ids)) == len(cld_ids),
          "eradis: certificate IDs match NNNN/N/CCN/YYYY/AAA/LL/NNNN/VNN and are unique")
    # the chain: ECD -requires-> evidence -member-> CLD; one notified body; dates agree
    def day(x):
        return date.fromisoformat(str(x))
    bad_dates, bad_nobo, bad_subject, n_cited = 0, 0, 0, 0
    for e in ecds:
        members = [c for ev in g.objects(e, DCT.requires) for c in g.objects(ev, RDFS.member)]
        n_cited += len(members)
        if len({str(g.value(c, DCT.identifier)).split("/")[0] for c in members}) != 1:
            bad_nobo += 1
        issued = day(g.value(e, DCT.issued))
        for c in members:
            iv = g.value(c, VPA.valid)
            b = day(g.value(g.value(iv, TIME.hasBeginning), TIME.inXSDDate))
            en = day(g.value(g.value(iv, TIME.hasEnd), TIME.inXSDDate))
            if not (day(g.value(c, DCT.issued)) < issued and b <= issued <= en):
                bad_dates += 1
            if g.value(c, DCT.subject) is None or g.value(e, DCT.subject) not in set(g.objects(c, DCT.subject)):
                bad_subject += 1
    check(n_cited >= len(ecds) and not bad_dates, f"eradis: every certificate is valid on the day of the declaration citing it, and was issued before ({n_cited} citations)")
    check(not bad_nobo, "eradis: the certificates of one declaration come from one notified body")
    check(not bad_subject, "eradis: a declaration and its certificates cite the same interoperability constituent")
    lex = {str(o) for e in ecds for o in g.objects(e, DCT.coverage)}
    check(lex and all(u.startswith(str(ERA) + "legislation/requirements/") for u in lex), "eradis: the TSIs are era-lex requirement IRIs")
    check(any(str(u).startswith("http://data.europa.eu/eli/dir/2016/797/oj") for c in clds for u in g.objects(c, DCT.source)), "eradis: certificates cite the ELI IRI of Directive (EU) 2016/797")
    check(all(g.value(c, DCT.conformsTo) is not None and g.value(c, VPA.valid) is not None for c in clds), "eradis: every certificate has a module and a validity interval")
    # the interface
    opts = country_options(page)
    check(len(opts) > 20 and not any(re.search(r"\bIM\b", o) for o in opts), "eradis: no country option mentions IM")
    check(page.text_content("#countryLbl") == "Country of the applicant", "eradis: country label is 'Country of the applicant'")
    check(not visible(page, "#layoutRow") and not visible(page, "#partOfRow"), "eradis: Layout and Part of are hidden")
    check(not visible(page, '.tab[data-tab="map"]') and not visible(page, "#dlGeo"), "eradis: no Map tab and no GeoJSON export")
    check(visible(page, "#chainRow") and "certificates" in page.inner_text("#chainTxt"), "eradis: the register chain option is offered")
    check(not re.search(r"organisationRole/\d{4}_IM|imrole|_IM\b", ttl) and "IM role" not in ttl, "eradis: no IM role in the Turtle")
    head = ttl.split("\n\n")[0]
    check("RINF" not in head and "ERADIS" in head, "eradis: the header names ERADIS and not RINF")
    check(not any(RINF_HOST in u for u in requests), "eradis: nothing is fetched from RINF")
    foot = page.inner_text("footer")
    check("infrastructure manager" not in foot and "operational points" not in foot and "ERADIS" in foot, "eradis: the footer is about ERADIS")
    check("ERADIS" in page.title() and "ERADIS" in page.inner_text("#lede") and "ERADIS" in page.get_attribute("#metaDesc", "content"), "eradis: title, lede and description are ERADIS's")
    check(page.query_selector("#classList .cls") is not None and page.eval_on_selector_all("#classList .cls", "els => els.length") == 2, "eradis: the class list offers declarations and certificates")
    how = page.inner_text("#pane-how")
    check("Part-whole" not in how and "ERADIS: declarations and certificates" in how, "eradis: How it works describes ERADIS, not the RINF part-whole structure")
    checks_panel(page, "eradis")
    # the other main class: certificates, with the declarations that cite them
    ttl2 = generate(page, "eradis", 5, "CertificationLevelDocument")
    g2 = parse(ttl2)
    check(len(instances(g2, ERA.CertificationLevelDocument)) == 5 and len(instances(g2, ERA.ECDeclaration)) >= 2, "eradis: 5 certificates, grouped under the declarations that cite them")
    checks_panel(page, "eradis")


def main():
    handler = functools.partial(Quiet, directory=str(ASSETS))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{httpd.server_address[1]}/era-synthetic-rdf.html"
    errors, requests = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        # the console: errors only (Pyodide logs its package loading; pkg_resources warns)
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
        page.on("request", lambda r: requests.append(r.url))
        page.goto(url)
        page.wait_for_function("typeof S !== 'undefined' && S.sets && S.sets.rinf && S.cls", timeout=LONG)
        check(page.text_content("#countryLbl") == "Country" and len(page.query_selector_all("[data-register]")) == 3, "the page has three register tabs: RINF, EVR + ERATV, ERADIS")
        check("ERADIS" in page.inner_text('[data-register="eradis"]'), "the ERADIS tab is 'ERADIS · declarations and certificates'")
        run_rinf(page, requests)
        run_evr(page, requests)
        run_eradis(page, requests)
        # back and forth: the country is kept, RINF's controls and IM come back
        page.select_option("#country", "DEU")
        page.click('[data-register="rinf"]')
        page.wait_for_function("S.register === 'rinf' && S.cls", timeout=LONG)
        check(page.input_value("#country") == "DEU", "switching registers keeps the selected country")
        check(any(o == "Germany · IM 0080" for o in country_options(page)), "back in RINF the IM is shown again (Germany · IM 0080)")
        check("infrastructure manager" in page.inner_text("footer") and visible(page, '.tab[data-tab="map"]'), "back in RINF the footer and the Map tab return")
        browser.close()
    httpd.shutdown()
    noise = [e for e in errors if "favicon" not in e]
    check(not noise, "no console error" + ("".join("\n       " + e[:200] for e in noise) if noise else ""))
    print(f"\n{len(failures)} failure(s)" if failures else "\nall checks passed")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
