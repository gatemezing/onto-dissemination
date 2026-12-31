#!/usr/bin/env python3
"""Check ontology-changes.html in a headless browser, served over http, against its own embedded data.

Usage:  python3 scripts/viewer_check.py [--screenshots DIR]
Needs:  python3 with playwright (and its Chromium).
"""
import argparse, functools, http.server, json, pathlib, re, sys, threading
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent.parent
PAGE = HERE / "ontology-changes.html"


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(HERE))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    httpd.RequestHandlerClass.log_message = lambda *a: None
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--screenshots", type=pathlib.Path)
    a = ap.parse_args()
    data = json.loads(re.search(r'<script id="changelog-data" type="application/json">(.*?)</script>',
                                PAGE.read_text(encoding="utf-8"), re.S)[1].replace("<\\/", "</"))
    tooling = {"telematics-pipeline", "xsd2rdf"}
    data["changes"] = [c for c in data["changes"] if not set(c["components"]) <= tooling]   # hidden by default
    latest = max((v for v in data["versions"] if v["type"] != "release-candidate"), key=lambda v: v["date"])
    in_latest = [c for c in data["changes"] if data["sets"][c["set"]]["version"] == latest["tag"]]
    rinf_latest = [c for c in in_latest if "rinf" in c["areas"]]
    breaking_latest = [c for c in in_latest if c["breaking"]]
    httpd = serve()
    url = f"http://127.0.0.1:{httpd.server_address[1]}/{PAGE.name}"
    results, errors = [], []

    def check(name, ok, detail=""):
        results.append((name, bool(ok), detail))

    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1280, "height": 900})
        pg.on("console", lambda m: m.type == "error" and errors.append(m.text))
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(url)
        pg.wait_for_selector(".card")
        head = pg.inner_text("#headline")
        check(f"default period is the latest release ({latest['tag']})",
              f"and {latest['tag']}" in head and f": {len(in_latest)} change{'' if len(in_latest) == 1 else 's'}" in head, head[:120])
        check("one card per change of the latest release", pg.locator("#results .card").count() == len(in_latest),
              f"{pg.locator('#results .card').count()} cards, {len(in_latest)} expected")
        check("breaking tile counts the declared breaking changes",
              pg.inner_text("[data-brk] .v").strip() == str(len(breaking_latest)), pg.inner_text("[data-brk] .v"))
        check("the timeline draws one bar group per release", pg.locator("#timeline rect.bar").count() >= len(
            [v for v in data["versions"] if v["type"] != "release-candidate"]))
        if a.screenshots:
            a.screenshots.mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(a.screenshots / "viewer-latest.png"), full_page=False)

        pg.click(f"#quick button:has-text('Since {latest['tag']}')")
        check(f"'Since {latest['tag']}' says nothing was published after it",
              "No change has been published after" in pg.inner_text("#headline") and pg.locator("#results .card").count() == 0,
              pg.inner_text("#headline")[:120])

        pg.click(f"#quick button:has-text('In {latest['tag']}')")
        pg.click("[data-areas=rinf]")
        check("the RINF filter keeps the RINF changes", pg.locator("#results .card").count() == len(rinf_latest),
              f"{pg.locator('#results .card').count()} vs {len(rinf_latest)}")
        pg.click("[data-areas=rinf]")

        pg.click("[data-brk]")
        check("the breaking tile filters to the breaking changes", pg.locator("#results .card").count() == len(breaking_latest))
        pg.click("[data-brk]")

        pg.click("#quick button:has-text('Everything')")
        pg.fill("#q", "1.1.1.3.2.16.1")
        pg.wait_for_timeout(400)
        n = pg.locator("#results .card").count()
        expected = [c for c in data["changes"] if "1.1.1.3.2.16.1" in c["text"] or any(
            "1.1.1.3.2.16.1" in data["terms"].get(t, {}).get("rinf", []) for t in c["terms"])]
        check("searching a RINF index finds the entries that name it or name its property", n == len(expected) and n > 0,
              f"{n} cards, {len(expected)} expected")
        pg.fill("#q", "")
        pg.wait_for_timeout(300)

        term = "era:rbcID"
        pg.evaluate("t => openTerm(t)", term)
        hist = [c for c in data["changes"] if term in c["terms"]]
        check(f"the term drawer lists the history of {term}", pg.locator("#drawer.open .hist .card").count() == len(hist) and hist,
              f"{pg.locator('#drawer .hist .card').count()} vs {len(hist)}")
        check("the drawer shows the RINF index of the term", "RINF index" in pg.inner_text("#drawer"))
        if a.screenshots:
            pg.screenshot(path=str(a.screenshots / "viewer-term.png"))
        pg.keyboard.press("Escape")

        pairs = [(r["replaced"], n) for c in data["changes"] for r in c.get("replacements", []) for n in r["by"]]
        check("each replacement is shown on its change", pairs and pg.locator("#results .repl").count() == sum(
            len(c.get("replacements", [])) for c in data["changes"]), f"{pg.locator('#results .repl').count()} shown")
        old, new = pairs[0]
        pg.evaluate("t => openTerm(t)", old)
        check(f"the drawer of {old} says what replaces it", pg.locator(f"#drawer dl [data-term='{new}']").count() == 1
              and "Replaced by" in pg.inner_text("#drawer dl"))
        pg.click(f"#drawer dl [data-term='{new}']")
        check(f"and leads to {new}, which says what it replaces", "Replaces" in pg.inner_text("#drawer dl"))
        pg.keyboard.press("Escape")

        model = data["model"]
        pg.click("#model summary")
        rows = pg.locator("#model tbody tr").count()
        expected = sum(len(model[k]) for k in ("terms", "types", "areas", "components", "release_types", "rules"))
        check("the model panel lists every term, controlled value and rule", rows == expected and pg.locator("#model table").first.is_visible(),
              f"{rows} vs {expected}")
        chips = pg.locator("#components .chip").all_inner_texts()
        check("the filters use the labels of the concept schemes", len(chips) == len(model["components"]) and all(
            t.startswith(x["label"]) for t, x in zip(chips, model["components"])), "; ".join(chips))
        if a.screenshots:
            pg.locator("#model").screenshot(path=str(a.screenshots / "viewer-model.png"))

        # the newest release that had release candidates: a patch release, such as v4.0.1, usually has none
        stable = sorted((v for v in data["versions"] if v["type"] != "release-candidate"), key=lambda v: v["date"])
        rc_rel = [v for v in stable if any(s["version"] == v["tag"] and s["rc"] for s in data["sets"])][-1]
        prev = stable[stable.index(rc_rel) - 1]["tag"]
        pg.goto(url + f"#from={prev}&to={rc_rel['tag']}")
        pg.wait_for_selector(".card")
        pg.check("#withRC")
        rcs = {c["rc"] for c in data["sets"] if c["version"] == rc_rel["tag"] and c["rc"]}
        heads = pg.locator("#results .version h2").all_inner_texts()
        check(f"with release candidates, {rc_rel['tag']} is split by candidate",
              len(heads) == len(rcs) and all("-rc." in h for h in heads), "; ".join(h[:20] for h in heads))
        pg.uncheck("#withRC")

        pg.click("#modeDate")
        pg.fill("#fromD", "2026-10-01"); pg.dispatch_event("#fromD", "change")
        pg.fill("#toD", "2026-10-31"); pg.dispatch_event("#toD", "change")
        pg.select_option("#basis", "made")
        made_oct = [c for c in data["changes"] if "2026-10-01" <= (data["sets"][c["set"]]["date"] or "") <= "2026-10-31"]
        check("dates mode, 'made' basis: the changes of the revisions and candidates of October 2026",
              pg.locator("#results .card").count() == len(made_oct), f"{pg.locator('#results .card').count()} vs {len(made_oct)}")

        pg.goto(url + "#from=v3.3.0&to=v3.3.4&area=eratv&term=era:minInServiceWheelDiameter")
        pg.wait_for_selector(".card")
        exp = [c for c in data["changes"] if data["sets"][c["set"]]["version"] in ("v3.3.1", "v3.3.2", "v3.3.3", "v3.3.4") and "eratv" in c["areas"]]
        check("a shared link restores the period, the filter and the open term",
              pg.locator("#results .card").count() == len(exp) and pg.locator("#drawer.open").count() == 1,
              f"{pg.locator('#results .card').count()} vs {len(exp)}")

        pg.goto(url + "#from=v3.3.4&to=v4.0.0")
        pg.wait_for_selector(".card")
        before = pg.locator("#results .card").count()
        pg.check("#tooling")
        after = pg.locator("#results .card").count()
        check("the tooling toggle adds the changes that only touch the build tooling", after > before,
              f"{before} -> {after}")
        pg.uncheck("#tooling")

        pg.set_viewport_size({"width": 390, "height": 844})
        pg.goto(url); pg.wait_for_selector(".card")
        pg.evaluate("document.getElementById('model').open = true")
        overflow = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check("no horizontal scroll on a phone-sized screen", overflow <= 1, f"{overflow}px")
        b.close()
    httpd.shutdown()
    check("no console errors", not errors, "; ".join(errors[:3]))
    for name, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail and not ok else ""))
    failed = sum(not ok for _, ok, _ in results)
    print(f"{len(results) - failed}/{len(results)} checks passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
