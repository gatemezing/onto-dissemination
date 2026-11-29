#!/usr/bin/env python3
"""Checks the slides as a web server will serve them: the build in dist/ (npm run build).

- the built files name no font service or CDN, and the entry page uses relative addresses only;
- served from a site root and from a sub-path, in a browser that blocks every request leaving the local server:
  every slide renders, every image loads, the text is set in the bundled Source Sans 3, the demo video loads,
  the presenter view opens, no request fails and the page raises no error.

The local server is Python's http.server, which has no byte-range support: stricter than nginx or Apache.

Usage: python3 etcs-review/tests/check_server_build.py [--no-build]   (needs npm ci in etcs-review and Playwright's Chromium)
"""
import functools, http.server, os, pathlib, re, socketserver, subprocess, sys, tempfile, threading
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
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

    def handle_error(self, request, client_address):   # the browser drops the video download when a slide changes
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
    index = (DIST / "index.html").read_text()
    absolute = re.findall(r'(?:src|href)="(/[^"]*)"', index)
    check(not absolute, f"index.html uses relative addresses only {absolute[:3]}")
    check(any(p.suffix == ".woff2" for p in DIST.rglob("*")), "the font files are in the build")


def walk(browser, origin, url, slides, label):
    print(f"--- served at {label}: {url}")
    page = browser.new_page(viewport={"width": 1280, "height": 720})
    external, bad, errors, types = [], [], [], {}
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(origin) else (external.append(r.request.url), r.abort()))
    page.on("response", lambda r: (bad.append(f"{r.status} {r.url}") if r.status >= 400 else None,
                                   types.__setitem__(r.url.rsplit("/", 1)[-1], r.headers.get("content-type", ""))))
    page.on("requestfailed", lambda r: None if not r.url.startswith(origin) or "etcs-synthetic-demo" in r.url else bad.append(f"failed {r.url}"))
    # headless Chromium refuses the screen wake lock the presenter view asks for (a desktop browser grants it): not a deck error
    page.on("pageerror", lambda e: None if "Wake Lock" in str(e) else errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "Wake Lock" not in m.text else None)

    page.goto(url + "#/1")
    page.wait_for_selector(".slidev-page-1")
    rendered, empty, video_slide = 0, [], None
    for n in range(1, slides + 1):
        page.evaluate("n => { location.hash = '#/' + n }", n)
        page.wait_for_selector(f".slidev-page-{n}", state="attached")
        page.wait_for_function("n => [...document.querySelectorAll('.slidev-page-' + n + ' img')].every(i => i.complete && i.naturalWidth > 0)",
                               arg=n, timeout=15000)
        text = page.evaluate("n => document.querySelector('.slidev-page-' + n).innerText.trim().length", n)
        rendered += 1
        if text < 20:
            empty.append(n)
        if video_slide is None and page.evaluate("n => !!document.querySelector('.slidev-page-' + n + ' video')", n):
            video_slide = n
            page.wait_for_function("n => { const v = document.querySelector('.slidev-page-' + n + ' video'); return v.readyState >= 1 && v.duration > 0 }",
                                   arg=n, timeout=30000)
            dur = page.evaluate("n => document.querySelector('.slidev-page-' + n + ' video').duration", n)
            check(100 < dur < 130, f"slide {n}: the demo video loads ({dur:.1f} s)")
    check(rendered == slides and not empty, f"{rendered} of {slides} slides render with their content {empty}")
    check(video_slide is not None, "a slide holds the demo video")
    check(types.get("etcs-synthetic-demo.webm", "").startswith("video/webm"), f"the video is served as video/webm ({types.get('etcs-synthetic-demo.webm')})")
    imgs = page.evaluate("[...document.querySelectorAll('img')].filter(i => /era-ontology-logo/.test(i.src)).map(i => i.naturalWidth)")
    check(imgs and all(w > 0 for w in imgs), f"the ERA Ontology logos load ({len(imgs)} on the rendered slides)")

    page.evaluate("document.fonts.ready")
    fonts = page.evaluate("[...document.fonts].filter(f => f.family.replace(/[\"']/g, '') === 'Source Sans 3' && f.status === 'loaded').map(f => f.weight)")
    family = page.evaluate("getComputedStyle(document.querySelector('.slidev-layout')).fontFamily")
    check(fonts and family.strip('"\'').startswith("Source Sans 3"), f"text is set in the bundled Source Sans 3 (weights loaded: {sorted(set(fonts))})")

    page.evaluate("location.hash = '#/presenter/1'")
    page.wait_for_selector(".slidev-presenter", timeout=15000)
    notes = page.evaluate("[...document.querySelectorAll('.slidev-note')].map(e => e.innerText.trim().length)")
    check(notes and max(notes) > 50, f"the presenter view opens with the speaker notes ({max(notes or [0])} characters)")

    check(not external, f"no request leaves the server {external[:3]}")
    check(not bad, f"no request fails {bad[:3]}")
    check(not errors, f"no page or console error {errors[:2]}")
    page.close()


def main():
    if "--no-build" not in sys.argv:
        r = subprocess.run(["npm", "run", "build"], cwd=ROOT, capture_output=True, text=True)
        check(r.returncode == 0, "npm run build" + ("" if r.returncode == 0 else ": " + r.stderr[-400:]))
    if not (DIST / "index.html").exists():
        sys.exit("no build in etcs-review/dist")
    slides = slide_count()
    static_checks()
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        nested = pathlib.Path(tmp) / "intranet" / "decks"
        nested.mkdir(parents=True)
        os.symlink(DIST, nested / "etcs-review")
        browser = p.chromium.launch()
        for directory, path, label in ((DIST, "/", "the site root"), (tmp, "/intranet/decks/etcs-review/", "a sub-path")):
            srv, origin = serve(directory)
            walk(browser, origin, origin + path, slides, label)
            srv.shutdown()
        browser.close()
    print(f"{len(failures)} FAILED" if failures else "all checks pass")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
