#!/usr/bin/env python3
"""Builds the slides for a web server and packs them in one zip: etcs-review-slides-<date>.zip, holding

  etcs-review/   the deck: copy this folder to any directory of any web server
  DEPLOY.txt     what the server needs (written for whoever runs the server)

The build uses a relative base (npm run build), so the folder works at any path without rebuilding, and it makes
no request outside the server: the font ships with it. tests/check_server_build.py checks both.

Usage: python3 etcs-review/scripts/package_for_server.py [--no-build]   (needs npm ci in etcs-review)
"""
import datetime, pathlib, subprocess, sys, zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"

DEPLOY = """ETCS in the ERA Knowledge Graph: slides for the EBA and the ETCS Laboratory
Static build of a Slidev deck: {slides} slides, {size:.1f} MB, built {day}.

INSTALL
  Copy the folder etcs-review/ to any directory a web server publishes, for example
  /var/www/html/etcs-review/, and open https://<server>/<that path>/.
  All links inside are relative, so any path works and nothing needs rebuilding.

WHAT THE SERVER NEEDS
  - Static files only: no server-side code, no database, no cookies, no rewrite rules.
    Slides are addressed after a # (index.html#/1 to #/{slides}; presenter view: #/presenter/1),
    so every address is served by index.html.
  - Serve .webm as video/webm. nginx, Apache, Caddy and Python's http.server do this by default.
    If IIS does not, add to web.config (the remove line avoids a duplicate-entry error where it does):
      <system.webServer><staticContent>
        <remove fileExtension=".webm" />
        <mimeMap fileExtension=".webm" mimeType="video/webm" />
      </staticContent></system.webServer>
  - Range requests (standard on nginx, Apache, IIS, Caddy) let viewers seek in the 2-minute video.
  - HTTP or HTTPS. Opening index.html straight from disk does not work: browsers block module
    scripts on file:// addresses.

NO EXTERNAL REQUESTS
  The deck loads nothing from outside the server, so it runs on an intranet without internet access.
  The font (Source Sans 3, SIL Open Font License 1.1) and every script are inside the folder.
  The one link on the slides (to the synthetic-data page the demo was recorded from) opens only when clicked.

TRY IT LOCALLY
  cd etcs-review && python3 -m http.server 8000     then open http://localhost:8000/
"""


def main():
    if "--no-build" not in sys.argv:
        subprocess.run(["npm", "run", "build"], cwd=ROOT, check=True)
    if not (DIST / "index.html").exists():
        sys.exit("no build in etcs-review/dist: run npm run build first")
    files = sorted(p for p in DIST.rglob("*") if p.is_file())
    slides = int(subprocess.run(
        ["node", "--input-type=module", "-e",
         "import { load } from '@slidev/parser/fs'; const d = await load(process.cwd(), process.cwd() + '/slides.md');"
         "console.log(d.slides.filter(s => !s.frontmatter?.disabled && !s.frontmatter?.hide).length)"],
        cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip())
    day = datetime.date.today().isoformat()
    out = ROOT / f"etcs-review-slides-{day}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:   # "w" replaces an older zip: no stale hashed files
        for p in files:
            z.write(p, "etcs-review/" + p.relative_to(DIST).as_posix())
        z.writestr("DEPLOY.txt", DEPLOY.format(slides=slides, size=sum(p.stat().st_size for p in files) / 1e6, day=day))
    print(f"{out}  ({len(files)} files, {out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
