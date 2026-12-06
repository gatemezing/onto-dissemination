#!/usr/bin/env python3
"""Freight, Passenger and Shunting for each organisation of an ERA "Active Accounts" export.

Evidence, strongest first:
  1. the railway undertaking's valid single safety certificate (ERADIS): Directive (EU) 2016/798 and Regulation
     (EU) 2018/763 make "type of operations" part of the certificate (passengers, goods, shunting only, other);
  2. its valid licence (ERADIS, Directive 2012/34/EU): passenger, freight, traction only;
  3. the roles it declared in ERA's organisation code register (OCR-KG): RU-1/RU-2 passenger, RU-3/RU-4 freight,
     RU-7 shunting, RU-6 traction only.
The answer comes from the strongest source found; the other sources are kept in their own columns.

Matching an organisation to ERADIS records, in this order: VAT number (OCR-KG vs the certificate or licence),
national registration number (same country), name with the legal form removed (compatible country), then a fuzzy
name (score >= AUTO). Fuzzy candidates between REVIEW and AUTO are only taken when listed in overrides.csv.

Usage: build_roles.py XLSX CACHE OUT.csv [--review review.csv]
CACHE holds scert-2.json, licences.json, details.jsonl (eradis_*.py) and ocr-kg.csv (OCR-KG query in README).
Contact data (emails, people) is never read into the output, and a body registered under a person's own name
(a sole trader) is withheld: no name, code, acronym or document number.
"""
import csv, json, re, sys, unicodedata, collections, pathlib
import openpyxl
from rapidfuzz import fuzz

AUTO, REVIEW = 93, 82

ISO = {'Austria': 'AT', 'Belgium': 'BE', 'Bulgaria': 'BG', 'Croatia': 'HR', 'Cyprus': 'CY', 'Czechia': 'CZ',
       'Czech Republic': 'CZ', 'Denmark': 'DK', 'Estonia': 'EE', 'Finland': 'FI', 'France': 'FR', 'Germany': 'DE',
       'Greece': 'EL', 'Hungary': 'HU', 'Ireland': 'IE', 'Italy': 'IT', 'Latvia': 'LV', 'Liechtenstein': 'LI',
       'Lithuania': 'LT', 'Luxembourg': 'LU', 'Malta': 'MT', 'Netherlands': 'NL', 'The Netherlands': 'NL',
       'Norway': 'NO', 'Poland': 'PL', 'Portugal': 'PT', 'Romania': 'RO', 'Slovakia': 'SK', 'Slovak Republic': 'SK',
       'Slovenia': 'SI', 'Spain': 'ES', 'Sweden': 'SE', 'Switzerland': 'CH', 'United Kingdom': 'UK',
       'United Kingdom of Great Britain and Northern Ireland (the)': 'UK', 'Northern Ireland': 'UK',
       'Channel Tunnel*': 'CT', 'Albania': 'AL', 'Ukraine': 'UA', 'Japan': 'JP', 'Serbia': 'RS'}
VAT_PREFIX = {'GR': 'EL', 'GB': 'UK', 'XI': 'UK', 'CHE': 'CH'}

LEGAL = """gmbh mbh ag kg kgaa co ohg ug haftungsbeschrankt ev eg gbr se sa spa srl sro as ab oy oyj bv nv ltd
limited plc llc kft zrt nyrt rt doo ad ead ood eood sas sarl sl slu sau aps asa ou uab sia lda cvba bvba sc scrl
gie sasu eurl spol zoo spk sk cv ks vos aktiengesellschaft gesellschaft mit beschrankter haftung
akciova spolecnost spolecnost rucenim omezenym spolka akcyjna ograniczona odpowiedzialnoscia akciova spolocnost
rucenim obmedzenym societa per azioni responsabilita limitata sociedad anonima societe anonyme aktiebolag
osakeyhtio aktieselskab aksjeselskap besloten vennootschap naamloze vennootschap the company""".split()
LEGAL_SET = set(LEGAL)


def fold(s):
    s = unicodedata.normalize('NFKD', s or '')
    return ''.join(c for c in s if not unicodedata.combining(c)).lower().replace('ß', 'ss').replace('ł', 'l')


PERSON_TITLE = re.compile(r"^\s*(Ing|Mgr|Bc|Dr|MUDr|JUDr|RNDr|PhDr|Prof|Doc|doc|prof|Mag|Dipl\.-Ing)\.\s?")
PERSON_LEGAL = re.compile(r"\b(s\.\s?r\.\s?o|a\.\s?s|spol|k\.\s?s|v\.\s?o\.\s?s|s\.\s?p|GmbH|AG|SA|S\.A|SE|Ltd|"
                          r"Oyj|AB|S\.p\.A|S\.r\.l|SRL|srl|SpA|N\.V|B\.V|d\.o\.o|organizace)\b", re.I)


def is_natural_person(name):
    """A body registered under a person's own name (a sole trader): an academic title and no legal form.
    The same rule as the ESWC paper's evidence (rinf_publications.py)."""
    return bool(PERSON_TITLE.match(name or '')) and not PERSON_LEGAL.search(name or '')


WITHHELD = 'natural person (withheld)'


def name_key(s):
    s = re.sub(r'(&|\+|\band\b)\s*co\b\.?', ' ', fold(s))     # GmbH & Co. KG
    s = s.replace('&', ' and ').replace('+', ' and ')
    s = re.sub(r'\b([a-z])\.\s*(?=[a-z]\b)', r'\1', s)       # s.r.o. / s.r.o / e. V. / S.A -> sro, ev, sa
    s = re.sub(r'[^a-z0-9]+', ' ', s)
    s = re.sub(r'\bsp\s*z\s*o\s*o\b|\bsp\s*zoo\b|\bsp\s*k\b', ' ', s)
    toks = [t for t in s.split() if t not in LEGAL_SET]
    return ' '.join(toks)


def vat_key(v):
    if not v:
        return None
    s = re.sub(r'[^A-Z0-9]', '', fold(v).upper())
    s = re.sub(r'(MWST|TVA|IVA|HR|VAT)$', '', s) if s.startswith('CHE') else s
    m = re.match(r'^(CHE|[A-Z]{2})(?=[0-9A-Z]*\d)', s)
    cc = None
    if m:
        cc = VAT_PREFIX.get(m.group(1), m.group(1)); s = s[len(m.group(1)):]
    core = s.lstrip('0')
    return (cc, core) if len(core) >= 6 and re.search(r'\d{5}', core) else None


def reg_key(v):
    """National registration number: the longest run of digits (separators inside it removed), with the check
    letter of Austrian Firmenbuch numbers kept (FN 45372 z -> 45372Z)."""
    if not v:
        return None
    s = re.sub(r'(?<=[0-9])[\s.\-/]+(?=[0-9A-Za-z]\b|[0-9])', '', fold(v).upper())
    runs = re.findall(r'([0-9]+)([A-Z]?)\b', s) + re.findall(r'([0-9]+)()', s)
    if not runs:
        return None
    digits, letter = max(runs, key=lambda r: (len(r[0]), len(r[1])))
    digits = digits.lstrip('0')
    if len(digits) >= 6 or (letter and len(digits) >= 4):
        return digits + letter
    return None


def digits(v):
    return re.sub(r'\D', '', v or '').lstrip('0') or None


def same_register(a, b):
    """Two registration numbers that may be the same: unknown, equal, or one extends the other (SIREN/SIRET)."""
    return not a or not b or a.startswith(b) or b.startswith(a)


def parse_types(text):
    """'AT: Passenger / Freight, SI: Freight' -> ({'Passenger','Freight'}, {'AT': {...}, 'SI': {...}})."""
    per = {}
    for part in (text or '').split(','):
        if ':' not in part:
            continue
        cc, kinds = part.split(':', 1)
        ks = set()
        for k in kinds.split('/'):
            k = k.strip().lower()
            ks |= {'passenger': {'Passenger'}, 'freight': {'Freight'}, 'shunting only': {'Shunting'},
                   'other': {'Other'}}.get(k, set())
        per[cc.strip()] = ks
    return set().union(*per.values()) if per else set(), per


def lic_types(text):
    t = (text or '').lower()
    return {k for k, w in (('Passenger', 'pass'), ('Freight', 'freight'), ('Traction only', 'traction')) if w in t}


OCR_MAP = {'RU-1': 'Passenger', 'RU-2': 'Passenger', 'RU-3': 'Freight', 'RU-4': 'Freight', 'RU-7': 'Shunting',
           'RU-6': 'Traction only'}


def load(xlsx, cache):
    wb = openpyxl.load_workbook(xlsx, read_only=True)
    rows = list(wb.worksheets[0].iter_rows(values_only=True))
    orgs = [dict(zip(rows[0], r)) for r in rows[1:] if any(r)]
    ocr = {r['code']: r for r in csv.DictReader(open(cache / 'ocr-kg.csv', encoding='utf-8'))}
    det = {}
    for line in open(cache / 'details.jsonl', encoding='utf-8'):
        r = json.loads(line)
        if not r.get('error'):
            det[(r['kind'], r['id'])] = r
    recs = []
    for r in json.loads((cache / 'scert-2.json').read_text(encoding='utf-8')):
        i = re.search(r'id=(\d+)', r['link']).group(1)
        d = det.get(('ssc', i), {})
        types, per = parse_types(r['transport'])
        ein_cc = r['ein'][:2] if r['ein'] and r['ein'][:2] != 'EU' else None
        vk = vat_key(d.get('vat'))
        recs.append(dict(kind='ssc', id=i, name=r['ru'], ein=r['ein'], types=types, per=per,
                         transport=r['transport'].replace('\n', ' '), vat=vk, reg=reg_key(d.get('reg')),
                         reg_digits=digits(d.get('reg')),
                         country=(vk[0] if vk and vk[0] else None) or ein_cc, issuer=r['country'],
                         valid_until=r['valid_until'], detail_ops=d.get('ops')))
    for r in json.loads((cache / 'licences.json').read_text(encoding='utf-8')):
        if not r['link']:
            continue
        i = re.search(r'id=(\d+)', r['link']).group(1)
        d = det.get(('lic', i), {})
        vk = vat_key(d.get('vat'))
        recs.append(dict(kind='lic', id=i, name=r['ru'], licence_no=r['licence_no'], types=lic_types(r['service']),
                         service=r['service'], vat=vk, reg=reg_key(d.get('reg')), reg_digits=digits(d.get('reg')),
                         country=ISO.get(r['country']) or (vk[0] if vk else None)))
    return orgs, ocr, recs


def compatible(a, b):
    return not a or not b or a == b


def match(org, o, recs, by_vat, by_reg, by_name, overrides, org_names):
    """Return [(record, method)] for one organisation."""
    cc = ISO.get(org['Country'])
    found = {}
    own = {name_key(org['Organisation Name'])} | ({name_key(o['name'])} if o and o.get('name') else set())
    def elsewhere(r):   # the record names another organisation of the list: a sister company sharing an identifier
        k = name_key(r['name'])
        return k in org_names and k not in own
    code = org['Code'] or ''
    for rid in overrides.get(code or org['Organisation Name'], {}).get('reject', ()):
        found[rid] = None
    def add(r, how):
        k = (r['kind'], r['id'])
        if k not in found:
            found[k] = (r, how)
    vk = vat_key(o.get('vat')) if o else None
    if vk:
        for r in by_vat.get(vk[1], ()):
            if not compatible(vk[0], r['vat'][0]) or elsewhere(r):
                continue
            # one VAT number for several companies (a VAT group): the names differ and so do the registration numbers
            if max(fuzz.token_set_ratio(n, name_key(r['name'])) for n in own) < 70 and \
                    not same_register(digits(o.get('legal')), r['reg_digits']):
                continue
            add(r, 'VAT')
    rk = reg_key(o.get('legal')) if o else None
    if rk:
        for r in by_reg.get(rk, ()):
            if r['country'] and r['country'] == cc and not elsewhere(r):
                add(r, 'registration number')
    names = {name_key(org['Organisation Name'])} | ({name_key(o['name'])} if o and o.get('name') else set())
    names.discard('')
    for n in names:
        for r in by_name.get(n, ()):
            if compatible(cc, r['country']):
                add(r, 'name')
    for rid in overrides.get(code or org['Organisation Name'], {}).get('accept', ()):
        r = next((x for x in recs if (x['kind'], x['id']) == rid), None)
        if r:
            add(r, 'name (reviewed)')
    best, review = None, []
    if not any(v for v in found.values()):
        for r in recs:
            if not compatible(cc, r['country']):
                continue
            sc = max(fuzz.token_sort_ratio(n, name_key(r['name'])) for n in names) if names else 0
            if sc >= REVIEW:
                review.append((sc, r))
        review.sort(key=lambda x: -x[0])
        for sc, r in review:
            if sc >= AUTO:
                add(r, 'similar name (%d)' % sc)
    return [v for v in found.values() if v], [x for x in review if x[0] < AUTO]


def main():
    xlsx, cache, out = sys.argv[1], pathlib.Path(sys.argv[2]), sys.argv[3]
    review_out = sys.argv[sys.argv.index('--review') + 1] if '--review' in sys.argv else None
    orgs, ocr, recs = load(xlsx, cache)
    overrides = collections.defaultdict(lambda: collections.defaultdict(set))
    ov = pathlib.Path(__file__).with_name('overrides.csv')
    if ov.exists():
        for r in csv.DictReader(open(ov, encoding='utf-8')):
            overrides[r['code_or_name']][r['decision']].add((r['kind'], r['id']))
    org_names = {name_key(org['Organisation Name']) for org in orgs}
    org_names |= {name_key(r['name']) for c, r in ocr.items() if r.get('name') and c in {org['Code'] for org in orgs}}
    org_names.discard('')
    by_vat, by_reg, by_name = collections.defaultdict(list), collections.defaultdict(list), collections.defaultdict(list)
    for r in recs:
        if r['vat']:
            by_vat[r['vat'][1]].append(r)
        if r['reg']:
            by_reg[r['reg']].append(r)
        by_name[name_key(r['name'])].append(r)
    cols = ['code', 'code_type', 'alternative_code', 'organisation_name', 'acronym', 'country',
            'freight', 'passenger', 'shunting', 'roles', 'basis', 'other_operations',
            'safety_certificate_operations', 'safety_certificates', 'licence_services', 'licences',
            'ocr_declared_roles', 'matched_by', 'eradis_names', 'notes']
    rows, reviews, stats = [], [], collections.Counter()
    for org in orgs:
        o = ocr.get(org['Code'])
        hits, rev = match(org, o, recs, by_vat, by_reg, by_name, overrides, org_names)
        sscs = [(r, h) for r, h in hits if r['kind'] == 'ssc']
        lics = [(r, h) for r, h in hits if r['kind'] == 'lic']
        s_types = set().union(*(r['types'] for r, _ in sscs)) if sscs else set()
        l_types = set().union(*(r['types'] for r, _ in lics)) if lics else set()
        o_roles = sorted({x for x in (o['roles'].split() if o else []) if x in OCR_MAP})
        o_types = {OCR_MAP[x] for x in o_roles}
        main3 = {'Freight', 'Passenger', 'Shunting'}
        if s_types & main3 or (sscs and s_types):
            final, basis = s_types, 'safety certificate'
        elif l_types & main3:
            final, basis = l_types, 'licence'
        elif o_types & main3:
            final, basis = o_types, 'OCR register (declared role)'
        else:
            final, basis = set(), 'none found'
        notes = []
        if basis == 'safety certificate':
            extra = (l_types & {'Passenger', 'Freight'}) - s_types
            if extra:
                notes.append('licence also covers %s, the safety certificate does not' % ' and '.join(sorted(extra)))
        if basis != 'none found' and o_types and (o_types & main3) - final:
            notes.append('declared in OCR but not in %s: %s' % (basis, ', '.join(sorted((o_types & main3) - final))))
        own = [name_key(org['Organisation Name'])] + ([name_key(o['name'])] if o and o.get('name') else [])
        for r, h in hits:
            if h in ('VAT', 'registration number') and max(fuzz.token_set_ratio(n, name_key(r['name'])) for n in own) < 70:
                a, b = digits(o.get('legal')) if o else None, r['reg_digits']
                if h == 'VAT' and a and b and same_register(a, b):
                    notes.append('in ERADIS as "%s" (same VAT and registration number)' % r['name'])
                elif h == 'registration number':
                    notes.append('in ERADIS as "%s" (same registration number)' % r['name'])
                else:
                    notes.append('same %s as ERADIS holder "%s": check it is the same body' % (h, r['name']))
        if not o:
            notes.append('code not in OCR-KG')
        known = basis != 'none found'
        yn = lambda k: ('Yes' if k in final else 'No') if known else ''
        other = sorted((final | s_types | l_types) - main3)
        rows.append({
            'code': org['Code'] or '', 'code_type': org['Code details'] or '', 'alternative_code': org['Alternative Code'] or '',
            'organisation_name': (org['Organisation Name'] or '').strip(), 'acronym': org['Acronym'] or '',
            'country': org['Country'] or '',
            'freight': yn('Freight'), 'passenger': yn('Passenger'), 'shunting': yn('Shunting'),
            'roles': ';'.join(k for k in ('Freight', 'Passenger', 'Shunting') if k in final), 'basis': basis,
            'other_operations': ';'.join(other),
            'safety_certificate_operations': ' | '.join(sorted({r['transport'] for r, _ in sscs})),
            'safety_certificates': ' '.join(sorted({r['ein'] for r, _ in sscs})),
            'licence_services': ';'.join(sorted(l_types)),
            'licences': ' | '.join(sorted({'%s %s' % (r['country'], r['licence_no']) for r, _ in lics})),
            'ocr_declared_roles': ' '.join(o_roles),
            'matched_by': ';'.join(sorted({h for _, h in hits})),
            'eradis_names': ' | '.join(sorted({r['name'] for r, _ in hits})),
            'notes': '; '.join(dict.fromkeys(notes))})
        stats[basis] += 1
        for sc, r in rev[:3]:
            reviews.append({'code_or_name': org['Code'] or org['Organisation Name'], 'organisation_name': org['Organisation Name'],
                            'country': org['Country'], 'score': sc, 'kind': r['kind'], 'id': r['id'],
                            'eradis_name': r['name'], 'eradis_country': r['country'], 'already_matched': bool(hits)})
    for r in rows:   # sole traders: no name, code, acronym or document number that identifies the person
        if is_natural_person(r['organisation_name']) or any(is_natural_person(n) for n in r['eradis_names'].split(' | ')):
            r.update(code='', alternative_code='', organisation_name=WITHHELD, acronym='', safety_certificates='',
                     licences='', eradis_names='', notes='')
            stats['withheld (natural person)'] += 1
    rows.sort(key=lambda r: (r['country'], r['organisation_name'].casefold()))
    with open(out, 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, cols); w.writeheader(); w.writerows(rows)
    if review_out:
        with open(review_out, 'w', newline='', encoding='utf-8') as fh:
            w = csv.DictWriter(fh, list(reviews[0]) if reviews else ['code_or_name']); w.writeheader(); w.writerows(reviews)
    print(len(rows), 'organisations;', dict(stats), file=sys.stderr)
    for k in ('Freight', 'Passenger', 'Shunting'):
        print(k, sum(1 for r in rows if r[k.lower()] == 'Yes'), file=sys.stderr)
    print('matched by', collections.Counter(m for r in rows for m in r['matched_by'].split(';') if m), file=sys.stderr)


if __name__ == '__main__':
    main()
