"""Fetch ERADIS SSC and licence detail pages; keep ONLY identifiers and operation types (no contact data).
Usage: eradis_details.py OUTDIR [WORKERS=3]   (reads OUTDIR/scert-2.json and OUTDIR/licences.json; appends JSON lines, resumable)"""
import re, html, json, sys, time, pathlib, urllib.request, concurrent.futures as cf
out = pathlib.Path(sys.argv[1])
BASE = 'https://eradis.era.europa.eu/safety_docs/'
def fetch(url):
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (research script)'})
            return urllib.request.urlopen(req, timeout=90).read().decode('utf-8', 'replace')
        except Exception as e:
            time.sleep(4 * (attempt + 1))
    return None
def span(s, sid):
    m = re.search(r'<span id="[^"]*%s"[^>]*>(.*?)</span>' % re.escape(sid), s, re.S)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', m.group(1)))).strip() if m else None
def ssc(id_):
    s = fetch(BASE + 'ssc/view.aspx?id=%s' % id_)
    if s is None: return dict(kind='ssc', id=id_, error=True)
    ops = []
    for n in sorted(set(re.findall(r'Repeater4_ctl(\d+)_lb_MemberState', s))):
        p = 'Repeater4_ctl%s_lb_' % n
        ops.append(dict(state=span(s, p + 'MemberState'), passenger=bool(span(s, p + 'PassengerHighSpeedService')),
                        freight=bool(span(s, p + 'FreightDangerousGoodsService')), shunting=bool(span(s, p + 'Shunting')),
                        other=bool(span(s, p + 'Other'))))
    return dict(kind='ssc', id=id_, ein=span(s, 'SscFormView_lbIdentificationNumber'),
                name=span(s, 'RUFormView_lbLegalDenomination'), reg=span(s, 'RUFormView_lbRegistrationNumber'),
                vat=span(s, 'RUFormView_lbVatNumber'), ops=ops)
def lic(id_):
    s = fetch(BASE + 'licences/view.aspx?id=%s' % id_)
    if s is None: return dict(kind='lic', id=id_, error=True)
    t = re.sub(r'<[^>]+>', ' | ', s); t = re.sub(r'(\s*\|\s*)+', ' | ', html.unescape(t))
    m = re.search(r'\| 2\. Licence holder \| Railway undertaking \| (.*?) \|.*?\| Registration No \|(.*?)\| VAT No \|(.*?)\| 3\. Validity', t)
    if not m: return dict(kind='lic', id=id_, name=None, reg=None, vat=None)
    return dict(kind='lic', id=id_, name=m.group(1).strip(), reg=m.group(2).strip() or None, vat=m.group(3).strip() or None)
done = out / 'details.jsonl'
seen = set()
if done.exists():
    for l in done.read_text().splitlines():
        r = json.loads(l)
        if not r.get('error'): seen.add((r['kind'], r['id']))
jobs = [('ssc', re.search(r'id=(\d+)', r['link']).group(1)) for r in json.loads((out / 'scert-2.json').read_text())]
jobs += [('lic', re.search(r'id=(\d+)', r['link']).group(1)) for r in json.loads((out / 'licences.json').read_text()) if r['link']]
jobs = [j for j in dict.fromkeys(jobs) if j not in seen]
print(len(jobs), 'to fetch', file=sys.stderr, flush=True)
def work(j):
    time.sleep(0.3)
    return ssc(j[1]) if j[0] == 'ssc' else lic(j[1])
with done.open('a') as fh, cf.ThreadPoolExecutor(int(sys.argv[2]) if len(sys.argv) > 2 else 3) as ex:
    for i, r in enumerate(ex.map(work, jobs), 1):
        fh.write(json.dumps(r, ensure_ascii=False) + '\n'); fh.flush()
        if i % 250 == 0: print(i, file=sys.stderr, flush=True)
print('done', file=sys.stderr)
