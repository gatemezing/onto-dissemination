#!/usr/bin/env python3
"""Checks the webinar slides as a web server will serve them: the build in dist/ (npm run build).

- the built files name no font service or CDN, and the entry page uses relative addresses only;
- served from a site root and from a sub-path, in a browser that blocks every request leaving the local server:
  every slide renders, every image loads (photos and logos), the text is set in the bundled Source Sans 3,
  no box overflows and nothing runs off the slide, the reference links point where the PowerPoint's do,
  the presenter view shows the source notes, the PowerPoint download is served, no request fails, no page error.

Usage: python3 era-ontology-webinar-intro/tests/check_deck.py [--no-build]   (needs npm ci there and Playwright's Chromium)
"""
import functools, http.server, os, pathlib, re, socketserver, subprocess, sys, tempfile, threading, urllib.request
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
LINKS = {
    "http://data.europa.eu/949/",
    "https://rinf.data.era.europa.eu/era-vocabulary/",
    "https://graph.data.era.europa.eu",
    "https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/",
    "https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items",
}
# boxes whose content must stay inside them (the carriages on slide 3 are left out: their wheels hang below by design)
BOXES = ".row, .callout, .card, .goal, .stop, .idcard, .mrz, .panel, .links a, .explore, .step"
failures = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        failures.append(what)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError)):
            super().handle_error(request, client_address)


def serve(directory):
    srv = Server(("127.0.0.1", 0), functools.partial(Quiet, directory=str(directory)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def slide_count():
    js = ("import { load } from '@slidev/parser/fs'; const d = await load(process.cwd(), process.cwd() + '/slides.md');"
          "console.log(d.slides.filter(s => !s.frontmatter?.disabled && !s.frontmatter?.hide).length)")
    return int(subprocess.run(["node", "--input-type=module", "-e", js], cwd=ROOT, check=True, capture_output=True, text=True).stdout)


def static_checks():
    text = {p: p.read_text(errors="ignore") for p in DIST.rglob("*") if p.suffix in (".html", ".css", ".js")}
    remote = sorted({m for t in text.values() for m in re.findall(r"https?://(?:fonts\.googleapis\.com|fonts\.gstatic\.com|cdn\.jsdelivr\.net|unpkg\.com|esm\.sh)", t)})
    check(not remote, f"no font service or CDN named in the build {remote}")
    absolute = re.findall(r'(?:src|href)="(/[^"]*)"', (DIST / "index.html").read_text())
    check(not absolute, f"index.html uses relative addresses only {absolute[:3]}")
    check((DIST / "ERA_Ontology_Webinar_Introduction.pptx").stat().st_size > 500_000, "the PowerPoint version is in the build")


def walk(browser, origin, url, slides, label):
    print(f"--- served at {label}: {url}")
    page = browser.new_page(viewport={"width": 1280, "height": 720})
    external, bad, errors = [], [], []
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(origin) else (external.append(r.request.url), r.abort()))
    page.on("response", lambda r: bad.append(f"{r.status} {r.url}") if r.status >= 400 else None)
    page.on("requestfailed", lambda r: bad.append(f"failed {r.url}") if r.url.startswith(origin) else None)
    # headless Chromium refuses the screen wake lock the presenter view asks for (a desktop browser grants it): not a deck error
    page.on("pageerror", lambda e: None if "Wake Lock" in str(e) else errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "Wake Lock" not in m.text else None)

    page.goto(url + "#/1")
    page.wait_for_selector(".slidev-page-1")
    empty, overflow, offslide, links, imgs = [], [], [], set(), 0
    for n in range(1, slides + 1):
        page.evaluate("n => { location.hash = '#/' + n }", n)
        page.wait_for_selector(f".slidev-page-{n}", state="attached")
        page.wait_for_function("n => [...document.querySelectorAll('.slidev-page-' + n + ' img')].every(i => i.complete && i.naturalWidth > 0)",
                               arg=n, timeout=15000)
        page.wait_for_timeout(700)   # the slide transition
        r = page.evaluate("""([n, boxes]) => {
          const pg = document.querySelector('.slidev-page-' + n), box = pg.getBoundingClientRect(), s = box.width / 980;
          const over = [...pg.querySelectorAll(boxes)].filter(e => e.scrollHeight > e.clientHeight + 2 || e.scrollWidth > e.clientWidth + 2)
            .map(e => e.className + ': ' + e.textContent.trim().slice(0, 40));
          const off = [...pg.querySelectorAll('.slidev-layout *')].filter(e => { const r = e.getBoundingClientRect();
            return r.width && r.height && (r.left < box.left - 1 || r.top < box.top - 1 || r.right > box.right + 1 || r.bottom > box.bottom + 1) })
            .map(e => (e.className.baseVal ?? e.className) + ': ' + e.textContent.trim().slice(0, 40));
          return { text: pg.innerText.trim().length, over, off, imgs: pg.querySelectorAll('img').length,
                   links: [...pg.querySelectorAll('a[href]')].map(a => a.getAttribute('href')) } }""", [n, BOXES])
        if r["text"] < 20:
            empty.append(n)
        overflow += [f"slide {n}: {o}" for o in r["over"]]
        offslide += [f"slide {n}: {o}" for o in r["off"]]
        links |= set(r["links"])
        imgs += r["imgs"]
    check(not empty, f"{slides} of {slides} slides render with their content {empty}")
    check(imgs >= slides + 6, f"{imgs} images load (six photos, a logo on every slide)")
    check(not overflow, f"no box overflows its content {overflow[:3]}")
    check(not offslide, f"nothing runs off the slide {offslide[:3]}")
    check(LINKS <= links, f"the reference links are those of the PowerPoint {sorted(LINKS - links)}")

    page.evaluate("document.fonts.ready")
    fonts = page.evaluate("[...document.fonts].filter(f => f.family.replace(/[\"']/g, '') === 'Source Sans 3' && f.status === 'loaded').map(f => f.weight)")
    check(sorted(set(fonts)) == ["400", "600", "700"] or set(fonts) >= {"400", "700"}, f"text is set in the bundled Source Sans 3 (weights {sorted(set(fonts))})")

    page.evaluate("location.hash = '#/presenter/2'")
    page.wait_for_selector(".slidev-presenter", timeout=15000)
    notes = page.evaluate("[...document.querySelectorAll('.slidev-note')].map(e => e.innerText).join(' ')")
    check("[Sources]" in notes, "the presenter view shows the source notes")

    with urllib.request.urlopen(url + "ERA_Ontology_Webinar_Introduction.pptx") as resp:
        check(resp.status == 200 and int(resp.headers["Content-Length"]) > 500_000, "the PowerPoint download is served")
    check(not external, f"no request leaves the server {external[:3]}")
    check(not bad, f"no request fails {bad[:3]}")
    check(not errors, f"no page or console error {errors[:2]}")
    page.close()


def main():
    if "--no-build" not in sys.argv:
        r = subprocess.run(["npm", "run", "build"], cwd=ROOT, capture_output=True, text=True)
        check(r.returncode == 0, "npm run build" + ("" if r.returncode == 0 else ": " + r.stderr[-400:]))
    if not (DIST / "index.html").exists():
        sys.exit("no build in dist/")
    slides = slide_count()
    check(slides == 8, f"the deck has the PowerPoint's 8 slides ({slides})")
    static_checks()
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        nested = pathlib.Path(tmp) / "intranet" / "decks"
        nested.mkdir(parents=True)
        os.symlink(DIST, nested / "era-ontology-webinar-intro")
        browser = p.chromium.launch()
        for directory, path, label in ((DIST, "/", "the site root"), (tmp, "/intranet/decks/era-ontology-webinar-intro/", "a sub-path")):
            srv, origin = serve(directory)
            walk(browser, origin, origin + path, slides, label)
            srv.shutdown()
        browser.close()
    print(f"{len(failures)} FAILED" if failures else "all checks pass")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
