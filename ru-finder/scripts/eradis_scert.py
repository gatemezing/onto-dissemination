"""Scrape the ERADIS safety certificates grid into OUTDIR/scert-CERTTYPE.json. Usage: eradis_scert.py OUTDIR 2

CERTTYPE 2 = single safety certificates. ERADIS lists only certificates in force: Part A, Part B, expired and
revoked certificates return nothing (checked 6 Dec 2026, also through the advanced search)."""
import re, html, json, sys, time, urllib.request, urllib.parse, http.cookiejar, pathlib
URL = 'https://eradis.era.europa.eu/safety_docs/scert/default.aspx'
out = pathlib.Path(sys.argv[1]); ctype = sys.argv[2]
cj = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
op.addheaders = [('User-Agent', 'Mozilla/5.0 (research script)')]
RESULTS = 'https://eradis.era.europa.eu/safety_docs/scert/search_results.aspx'
def get(data=None, url=URL):
    for attempt in range(4):
        try:
            return op.open(url, data, timeout=120).read().decode('utf-8', 'replace')
        except Exception as e:
            print('retry', e, file=sys.stderr); time.sleep(5 * (attempt + 1))
    raise SystemExit('failed')
PP = 'ctl00$MainContentPlaceHolder$ScertSearch$ddlItemsPerPage'
def form(s, search=False):
    f = {k: html.unescape(v) for k, v in re.findall(r'<input type="hidden" name="([^"]+)" id="[^"]*" value="([^"]*)"', s)}
    if search:
        f['ctl00$MainContentPlaceHolder$ddlCertType'] = ctype
        f['ctl00$MainContentPlaceHolder$ddlCountry'] = '0'
    else:
        f[PP] = '100'
    return f
def cell(c):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<br\s*/?>', '\n', c).replace('\n', ' ; ') if False else html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'<br\s*/?>', ' ; ', c))))).strip()
def rows(s):
    i = s.find('lnkRUName'); j = s.find('tdPaging')
    body = s[i:j]
    res, country = [], None
    for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', body, re.S):
        tds = re.findall(r'<td([^>]*)>(.*?)</td>', tr, re.S)
        if not tds: continue
        if 'rowspan' in tds[0][0]:
            country = cell(tds[0][1]); tds = tds[1:]
        if len(tds) != 11: continue
        c = [cell(t[1]) for t in tds]
        link = re.search(r'href="([^"]*view\.aspx\?id=\d+)"', tds[2][1])
        res.append(dict(country=country, ru=c[0], ein=c[1], history=c[2], link=link.group(1) if link else None,
                        language=c[3], issued=c[4], valid_from=c[5], valid_until=c[6], validity=c[7],
                        transport=c[8], cert_type=c[9]))
    return res
s = get()
f = form(s, True); f['ctl00$MainContentPlaceHolder$btnGo'] = 'Go'
s = get(urllib.parse.urlencode(f).encode())
total = int(re.search(r'Total (\d+) item', s).group(1))
f = form(s); f['__EVENTTARGET'] = PP; f['__EVENTARGUMENT'] = ''
s = get(urllib.parse.urlencode(f).encode(), RESULTS)
allrows, page = rows(s), 1
print('total', total, file=sys.stderr)
while 'lnkPageNext' in s and len(allrows) < total:
    f = form(s); f['__EVENTTARGET'] = 'ctl00$MainContentPlaceHolder$ScertSearch$lnkPageNext'; f['__EVENTARGUMENT'] = ''
    time.sleep(0.4)
    s = get(urllib.parse.urlencode(f).encode(), RESULTS)
    page += 1
    r = rows(s)
    if not r: break
    allrows += r
    if page % 10 == 0: print(page, len(allrows), file=sys.stderr)
(out / f'scert-{ctype}.json').write_text(json.dumps(allrows, ensure_ascii=False, indent=0))
print('rows', len(allrows), 'of', total, file=sys.stderr)
