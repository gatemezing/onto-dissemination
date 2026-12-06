"""Scrape the ERADIS licences grid into JSON. Usage: eradis_licences.py OUTDIR"""
import re, html, json, sys, time, urllib.request, urllib.parse, http.cookiejar, pathlib
URL = 'https://eradis.era.europa.eu/safety_docs/licences/default.aspx'
RESULTS = 'https://eradis.era.europa.eu/safety_docs/licences/search_results.aspx'
PP = 'ctl00$MainContentPlaceHolder$LicSearch$ddlItemsPerPage'
NEXT = 'ctl00$MainContentPlaceHolder$LicSearch$lnkPageNext'
out = pathlib.Path(sys.argv[1])
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
op.addheaders = [('User-Agent', 'Mozilla/5.0 (research script)')]
def get(data=None, url=URL):
    for attempt in range(4):
        try:
            return op.open(url, data, timeout=120).read().decode('utf-8', 'replace')
        except Exception as e:
            print('retry', e, file=sys.stderr); time.sleep(5 * (attempt + 1))
    raise SystemExit('failed')
def hidden(s):
    return {k: html.unescape(v) for k, v in re.findall(r'<input type="hidden" name="([^"]+)" id="[^"]*" value="([^"]*)"', s)}
def cell(c):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'<br\s*/?>', ' ; ', c)))).strip()
def rows(s):
    body = s[s.find('lnkPassengerService'):s.find('tdPaging')]
    res, country = [], None
    for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', body, re.S):
        tds = re.findall(r'<td([^>]*)>(.*?)</td>', tr, re.S)
        if tds and 'rowspan' in tds[0][0]:
            country = cell(tds[0][1]); tds = tds[1:]
        if len(tds) != 8: continue
        c = [cell(t[1]) for t in tds]
        link = re.search(r'href="([^"]*view\.aspx\?id=\d+)"', tds[2][1])
        res.append(dict(country=country, ru=c[0], licence_no=c[1], history=c[2], link=link.group(1) if link else None,
                        issued=c[3], service=c[4], insurance=c[5], validity=c[7]))
    return res
s = get()
f = hidden(s); f.update({'ctl00$MainContentPlaceHolder$ddlCountry': '0', 'ctl00$MainContentPlaceHolder$btnGo': 'Search'})
s = get(urllib.parse.urlencode(f).encode())
total = int(re.search(r'Total (\d+) item', s).group(1))
f = hidden(s); f.update({'__EVENTTARGET': PP, '__EVENTARGUMENT': '', PP: '100'})
s = get(urllib.parse.urlencode(f).encode(), RESULTS)
allrows = rows(s)
while NEXT.replace('$', '_')[6:] in s.replace('$', '_') and len(allrows) < total:
    f = hidden(s); f.update({'__EVENTTARGET': NEXT, '__EVENTARGUMENT': '', PP: '100'})
    time.sleep(0.4)
    s = get(urllib.parse.urlencode(f).encode(), RESULTS)
    r = rows(s)
    if not r: break
    allrows += r
(out / 'licences.json').write_text(json.dumps(allrows, ensure_ascii=False, indent=0))
print('rows', len(allrows), 'of', total, file=sys.stderr)
