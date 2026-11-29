#!/usr/bin/env python3
"""Record the two-minute demo of synthetic ETCS data (public/assets/etcs-synthetic-demo.webm).

It drives the real synthetic-data page (scripts/assets/era-synthetic-rdf.html, served locally) through a fixed
storyboard, with captions and click markers drawn into the page. Frames come from Chrome's screencast and are
encoded to VP9/WebM at 25 fps by the ffmpeg that Playwright installs; the generator's warm-up (Pyodide, the shapes)
happens before the first frame, so the video shows no waiting.

Needs Playwright with Chromium and its ffmpeg (pip install playwright && playwright install chromium ffmpeg).
Usage: python3 etcs-review/demo/record_demo.py [--stills DIR]   (--stills saves one frame every 5 s, for review)
"""
import base64, functools, glob, http.server, os, pathlib, shutil, socketserver, subprocess, sys, tempfile, threading, time
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
ASSETS = HERE.parent.parent / "scripts" / "assets"
OUT = HERE.parent / "public" / "assets" / "etcs-synthetic-demo.webm"
HASH = "#c=ETCS&n=12&cc=DEU&seed=42&preset=core"
FPS, W, H = 25, 1280, 720
PACE = 1.13   # every pause of the storyboard, stretched to bring the demo to two minutes
STILLS = pathlib.Path(sys.argv[sys.argv.index("--stills") + 1]) if "--stills" in sys.argv else None

OVERLAY_CSS = """
#demo-cap{position:fixed;left:50%;bottom:22px;transform:translateX(-50%);max-width:1040px;z-index:99999;background:rgba(10,22,48,.92);
  color:#fff;font:600 21px/1.35 'Source Sans 3','Segoe UI',Arial,sans-serif;padding:12px 22px;border-radius:12px;border-left:6px solid #FFCC00;
  box-shadow:0 10px 30px rgba(0,0,0,.35);opacity:0}
#demo-cap small{display:block;font-weight:400;font-size:16px;opacity:.85;margin-top:3px}
#demo-card{position:fixed;inset:0;z-index:100000;background:#004493;color:#fff;display:flex;flex-direction:column;justify-content:center;
  padding:0 110px;font-family:'Source Sans 3','Segoe UI',Arial,sans-serif;opacity:0;pointer-events:none}
#demo-card h1{font-size:46px;margin:0 0 14px;line-height:1.1}#demo-card h1::after{content:"";display:block;width:70px;height:5px;background:#FFCC00;margin-top:14px}
#demo-card p{font-size:23px;margin:6px 0;opacity:.92;max-width:980px}#demo-card .u{font-family:Menlo,monospace;font-size:19px;opacity:.85;margin-top:22px}
.demo-click{position:fixed;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;border:4px solid #FFCC00;z-index:99998;pointer-events:none;
  animation:demo-pulse .7s ease-out forwards}
@keyframes demo-pulse{from{transform:scale(.4);opacity:1}to{transform:scale(1.6);opacity:0}}
.demo-hl{outline:3px solid #FFCC00 !important;outline-offset:3px;border-radius:6px}
#demo-box{position:fixed;z-index:99997;border:3px solid #FFCC00;border-radius:8px;pointer-events:none;box-shadow:0 0 0 9999px rgba(0,0,0,.18)}
"""


def ffmpeg():
    found = sorted(glob.glob(os.path.expanduser("~/Library/Caches/ms-playwright/ffmpeg-*/ffmpeg-mac")) +
                   glob.glob(os.path.expanduser("~/.cache/ms-playwright/ffmpeg-*/ffmpeg-linux")))
    if not found:
        sys.exit("Playwright's ffmpeg is missing: playwright install ffmpeg")
    return found[-1]


class Recorder:
    """Keeps the latest screencast frame and logs it at a constant rate, in real time. Frames go to a temporary folder
    with their repeat counts, and are encoded only at the end: VP9 at 720p is slower than real time, and encoding
    while recording would stall the page's events and repeat stale frames."""
    def __init__(self, page):
        self.page, self.cdp, self.last, self.written, self.t0 = page, page.context.new_cdp_session(page), None, 0, None
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="etcs-demo-"))
        self.schedule = []   # [frame file, repeat count]
        self.saved = None
        self.cdp.on("Page.screencastFrame", self.frame)
        self.cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 88, "maxWidth": W, "maxHeight": H, "everyNthFrame": 1})

    def frame(self, f):
        self.last = base64.b64decode(f["data"])
        try:
            self.cdp.send("Page.screencastFrameAck", {"sessionId": f["sessionId"]})
        except Exception:
            pass

    def run(self, seconds):
        """Let `seconds` of real time pass, logging frames as they are due."""
        end = time.time() + seconds * PACE
        while time.time() < end:
            self.page.wait_for_timeout(15)
            self.flush()

    def flush(self):
        if self.last is None:
            return
        if self.t0 is None:
            self.t0 = time.time()
        due = int((time.time() - self.t0) * FPS)
        while self.written < due:
            if self.saved is not self.last:
                path = self.tmp / f"{len(self.schedule):05d}.jpg"
                path.write_bytes(self.last)
                self.schedule.append([path, 0])
                self.saved = self.last
            self.schedule[-1][1] += 1
            if STILLS and self.written % (FPS * 5) == 0:
                (STILLS / f"t{self.written // FPS:03d}.jpg").write_bytes(self.last)
            self.written += 1

    def close(self):
        self.cdp.send("Page.stopScreencast")
        # -nostdin: the frames arrive on standard input, which ffmpeg would otherwise also read as keyboard commands
        enc = subprocess.Popen([ffmpeg(), "-y", "-nostdin", "-loglevel", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(FPS),
                                "-i", "file:/dev/stdin", "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "33", "-row-mt", "1",
                                "-deadline", "good", "-cpu-used", "4", "-pix_fmt", "yuv420p", str(OUT)], stdin=subprocess.PIPE)
        for path, n in self.schedule:
            data = path.read_bytes()
            for _ in range(n):
                enc.stdin.write(data)
        enc.stdin.close()
        enc.wait()
        shutil.rmtree(self.tmp, ignore_errors=True)
        return self.written / FPS


def main():
    srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(type("Q", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None}), directory=str(ASSETS)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}/era-synthetic-rdf.html{HASH}"
    if STILLS:
        STILLS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": W, "height": H})
        page.goto(url)
        page.wait_for_function("document.getElementById('engTxt').textContent.startsWith('Engine ready')", timeout=240000)
        page.add_style_tag(content=OVERLAY_CSS)
        page.evaluate("""() => { const c = document.createElement('div'); c.id = 'demo-cap'; document.body.appendChild(c);
          const k = document.createElement('div'); k.id = 'demo-card'; document.body.appendChild(k); }""")

        def card(title, lines, url_line=""):
            page.evaluate("""([t, ls, u]) => { const k = document.getElementById('demo-card');
              k.innerHTML = '<h1>' + t + '</h1>' + ls.map(l => '<p>' + l + '</p>').join('') + (u ? '<div class="u">' + u + '</div>' : '');
              k.style.opacity = 1; }""", [title, lines, url_line])

        def uncard():
            page.evaluate("() => { document.getElementById('demo-card').style.opacity = 0; }")

        def cap(text, sub=""):
            page.evaluate("""([t, s]) => { const c = document.getElementById('demo-cap');
              c.innerHTML = t + (s ? '<small>' + s + '</small>' : ''); c.style.opacity = t ? 1 : 0; }""", [text, sub])

        def click(selector):
            box = page.locator(selector).first.bounding_box()
            page.evaluate("""([x, y]) => { const d = document.createElement('div'); d.className = 'demo-click'; d.style.left = x + 'px'; d.style.top = y + 'px';
              document.body.appendChild(d); setTimeout(() => d.remove(), 800); }""", [box["x"] + box["width"] / 2, box["y"] + box["height"] / 2])
            page.locator(selector).first.click()

        def hl(selector, on=True):
            page.evaluate("([s, on]) => document.querySelectorAll(s).forEach(e => e.classList.toggle('demo-hl', on))", [selector, on])

        def scroll_to(selector, block="start", within=None):
            page.evaluate("""([s, b, w]) => { const e = document.querySelector(s); if (!e) return;
              if (w) { const c = document.querySelector(w); c.scrollTo({ top: e.offsetTop - c.offsetTop - 10, behavior: 'smooth' }); }
              else e.scrollIntoView({ behavior: 'smooth', block: b }); }""", [selector, block, within])

        card("Synthetic ETCS trackside data", ["Generated from ERA's own SHACL shapes and code lists, in the browser",
             "ERA Ontology v4.0.0 · RINF 1.1.1.3.2 · twelve ETCS objects for Germany"])
        rec = Recorder(page)
        rec.run(6.0)

        # 1 — the class and its parameters
        uncard(); page.evaluate("window.scrollTo(0, 0)")
        cap("Class era:ETCS — the trackside ETCS of one track", "RINF 1.1.1.3.2 on sections of line, 1.2.1.1.1 in stations")
        rec.run(6.5)
        scroll_to("#props", "start")
        cap("Each parameter, with its RINF index and where its values come from", "the shapes give cardinalities, types and ranges")
        rec.run(5.5)
        page.evaluate("() => { const r = [...document.querySelectorAll('#props *')].find(e => /System compatibility|ETCS system compatibility/.test(e.textContent) && e.children.length < 3); if (r) r.scrollIntoView({behavior:'smooth', block:'center'}); }")
        cap("Coded values are real ERA concepts", "6 levels · 7 baselines · 8 M_versions · 150 system compatibilities (ESC)")
        rec.run(5.5)
        page.evaluate("() => { const r = [...document.querySelectorAll('#props *')].find(e => /D_NVROLL/.test(e.textContent) && e.children.length < 3); if (r) r.scrollIntoView({behavior:'smooth', block:'center'}); }")
        cap("National values (SUBSET-026) stay within the ranges the shapes allow", "metres, km/h, seconds, qualifiers")
        rec.run(5.5)

        # 2 — generate
        page.evaluate("window.scrollTo({ top: 0, behavior: 'smooth' })")
        cap("Twelve objects for Germany, seed 42", "same seed, same data")
        rec.run(3.0)
        hl("#count, #country, #seed"); rec.run(2.2); hl("#count, #country, #seed", False)
        click("#go")
        page.wait_for_function("document.getElementById('engTxt').textContent.startsWith('Done')", timeout=120000)
        cap("Generated by RDFGraphGen, running in the browser", page.inner_text("#engTxt"))
        rec.run(4.5)

        # 3 — Turtle: a level 2 object, then a level 0 / NTC one, each framed
        click('.tab[data-tab="ttl"]')
        rec.run(0.8)
        page.evaluate("window.scrollTo({ top: document.getElementById('ttl').getBoundingClientRect().top + window.scrollY - 64, behavior: 'smooth' })")
        rec.run(0.8)
        frame_js = """(re) => { const pre = document.getElementById('ttl'), t = pre.textContent, lines = t.split('\\n');
          const m = t.search(new RegExp(re)); if (m < 0) return null;
          const first = t.slice(0, t.lastIndexOf('syn:eTCS', m)).split('\\n').length - 1;
          let last = first; while (last < lines.length - 1 && !/\\.\\s*$/.test(lines[last])) last++;
          const lh = pre.scrollHeight / lines.length;
          pre.scrollTo({ top: Math.max(0, (first - 1) * lh) });
          setTimeout(() => { const r = pre.getBoundingClientRect(); let b = document.getElementById('demo-box');
            if (!b) { b = document.createElement('div'); b.id = 'demo-box'; document.body.appendChild(b); }
            const top = r.top + 14 + first * lh - pre.scrollTop;
            b.style.left = (r.left + 6) + 'px'; b.style.width = (r.width - 12) + 'px';
            b.style.top = (top - 4) + 'px'; b.style.height = Math.min((last - first + 1) * lh + 8, r.bottom - top) + 'px'; }, 120);
          return lines[first].trim(); }"""
        shown = page.evaluate(frame_js, "etcs-levels/30>")
        cap("A level 2 ETCS: baseline, M_version, system compatibility, national values", "every code an ERA concept, every number within its shape")
        rec.run(8.0)
        page.evaluate(frame_js, "etcs-levels/(50|60)>")
        cap("A level 0 or NTC ETCS carries its level only", "the v4.0.0 applicability rules are applied after generation: no baseline, no national values")
        rec.run(8.0)
        page.evaluate("() => { const b = document.getElementById('demo-box'); if (b) b.remove(); }")

        # 4 — graph: the level 2 object framed above
        click('.tab[data-tab="graph"]')
        page.wait_for_timeout(300)
        page.evaluate("""(subject) => { const sel = document.getElementById('gFocus'); if (!sel || !subject) return;
          const id = subject.split(/\\s/)[0].replace('syn:', '');
          const o = [...sel.options].find(o => o.value.endsWith(id) || o.textContent.includes(id)); if (o) { sel.value = o.value; sel.dispatchEvent(new Event('change')); } }""", shown)
        cap("The same level 2 object, as a graph", "levels, baselines and codes are concepts of ERA's vocabularies")
        rec.run(8.5)

        # 5 — checks: the shapes, then the v4.0.0 ETCS rule
        click('.tab[data-tab="checks"]')
        rec.run(0.6)
        page.evaluate("window.scrollTo({ top: document.getElementById('checks').getBoundingClientRect().top + window.scrollY - 70, behavior: 'smooth' })")
        cap("Every value conforms to the shapes", "cardinality, datatype, ranges, code lists — checked in the browser")
        rec.run(6.0)
        page.evaluate("""() => { const h = [...document.querySelectorAll('#checks h3')].find(h => /ETCS rules/.test(h.textContent));
          if (h) window.scrollTo({ top: h.getBoundingClientRect().top + window.scrollY - 60, behavior: 'smooth' }); }""")
        hl("#checks h3, #checks .verdict")
        cap("The ETCS rule of v4.0.0, run on the generated objects", "as written, no installed ETCS passes — not even complete data")
        rec.run(8.5)
        hl("#checks h3, #checks .verdict", False)
        cap("Read conditionally, the coherent objects pass", "the failures are the two track properties the rule asks of the ETCS object")
        rec.run(8.5)

        # 6 — downloads
        page.evaluate("window.scrollTo({ top: 0, behavior: 'smooth' })")
        rec.run(0.8)
        hl("#dlTtl, #dlNt, #dlJsonld, #copyLink")
        cap("Download it as Turtle, N-Triples or JSON-LD, or share the link", "the link holds the class, country, count and seed")
        rec.run(6.0)
        hl("#dlTtl, #dlNt, #dlJsonld, #copyLink", False)

        # 7 — end card
        cap("")
        card("Clearly synthetic, never mixed with RINF", ["Its own IRI base and invented identifiers: test data for ETCS tools, route compatibility checks and validators.",
             "Open it with the same settings:"], "gatemezing.github.io/onto-dissemination/synthetic.html" + HASH)
        rec.run(8.0)
        seconds = rec.close()
        b.close()
    print(f"wrote {OUT}: {seconds:.1f} s, {OUT.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
