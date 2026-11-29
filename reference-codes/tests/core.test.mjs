/* Tests for era-reference-codes-core.js: the queries it sends, the records it builds, the search
   and the Excel workbooks. Every query is parsed with sparqljs, so a syntax error fails here
   rather than on the endpoint; the workbooks are unzipped and read back.

   Run:  npm install --no-save sparqljs@3.7.3 && node --test reference-codes/tests/core.test.mjs
   The live check, in a browser against the endpoints: python3 reference-codes/tests/live_check.py */
import test from 'node:test';
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import zlib from 'node:zlib';
import * as C from '../era-reference-codes-core.js';

const require = createRequire(import.meta.url);
const {Parser} = require('sparqljs');
const parse = q => new Parser().parse(q);

test('every query parses', () => {
  for(const q of [C.ORG_INDEX_QUERY, C.OCR_LABELS_QUERY, C.PL_INDEX_QUERY, C.GRAPH_COUNTRIES_QUERY,
    C.plDetailQuery(['AT01001']), C.plDetailQuery(['AT01001', 'FR06453', 'ES04313']), C.managedLocationsQuery('0087')])
    assert.doesNotThrow(() => parse(q), q);
  // one row per code, whatever the number of roles or resources
  assert.deepEqual(parse(C.ORG_INDEX_QUERY).group.map(g => g.expression.value), ['code']);
  assert.deepEqual(parse(C.plDetailQuery(['AT01001'])).group.map(g => g.expression.value), ['code']);
  assert.deepEqual(parse(C.PL_INDEX_QUERY).group.map(g => g.expression.value), ['code', 'country']);
});

test('nothing but a code reaches a query', () => {
  assert.throws(() => C.plDetailQuery(['AT01001" } } DROP ALL #']), /Not a code/);
  assert.throws(() => C.managedLocationsQuery('0087"'), /Not a code/);
  assert.match(C.plDetailQuery(['AT01001', 'FR06453']), /VALUES \?code \{ "AT01001" "FR06453" \}/);
});

test('the CSV answer is read as RFC 4180', () => {
  assert.deepEqual(C.parseCsv('﻿a,b,c\r\n1,"x, ""y""",\r\n2,"two\nlines",z\r\n'),
    [{a:'1', b:'x, "y"', c:''}, {a:'2', b:'two\nlines', c:'z'}]);
  assert.throws(() => C.parseCsv('a\nbad"quote\n'), /Unreadable CSV/);
});

test('organisation records: placeholders are not data', () => {
  const o = C.orgRecord({code:'9Z2K', name:'X', allocated:'0001-01-01T00:00:00Z', revoked:'----', revokedAt:'2026-09-11T09:19:30Z', roles:'IM RU-1'});
  assert.equal(o.allocated, '');
  assert.equal(o.revoked, '');
  assert.equal(o.revokedAt, '');
  assert.deepEqual(o.roles, ['IM', 'RU-1']);
  const r = C.orgRecord({code:'5239', name:'ALSTOM', revoked:'P0EF', revokedAt:'2026-09-11T09:19:30Z', allocated:'2021-01-02T03:04:05Z'});
  assert.equal(r.revoked, 'P0EF');
  assert.equal(r.allocated, '2021-01-02T03:04:05Z');
});

const orgs = [
  {code:'0087', name:'Sncf Réseau', acronym:'SNCF Réseau'},
  {code:'5235', name:"SNCF Etoile d'Amiens", acronym:'EAMS'},
  {code:'0081', name:'ÖBB-Infrastruktur AG', acronym:'ÖBB'},
  {code:'5491', name:'Oensingen-Balsthal-Bahn AG', acronym:'OeBB'},
  {code:'5239', name:'ALSTOM Transportation Germany GmbH', acronym:'ATG', revoked:'P0EF'},
  {code:'3519', name:'Bahn 3519', secondCode:'4015'},
].map(rec => ({rec, keys:C.orgKeys(rec)}));
const top = (items, q, score) => C.search(items, q, score).map(r => r.rec.code);

test('organisation search: codes first, accents and German spellings ignored', () => {
  assert.equal(top(orgs, '0087', C.scoreOrg)[0], '0087');
  assert.equal(top(orgs, '0087', C.scoreOrg).length, 1);
  assert.equal(top(orgs, 'obb', C.scoreOrg)[0], '0081');            // the acronym, accent dropped
  assert.ok(top(orgs, 'oebb', C.scoreOrg).includes('0081'));        // and as German writes it
  assert.ok(top(orgs, 'reseau', C.scoreOrg).includes('0087'));
  const rev = C.search(orgs, 'p0ef', C.scoreOrg);
  assert.deepEqual([rev[0].rec.code, rev[0].why], ['5239', 'revoked code']);   // an old code finds who held it
  assert.deepEqual(C.search(orgs, '4015', C.scoreOrg).map(r => [r.rec.code, r.why]), [['3519', 'second code']]);
  assert.deepEqual(top(orgs, 'zzzz', C.scoreOrg), []);
  assert.equal(C.search(orgs, '', C.scoreOrg).length, orgs.length);  // nothing typed: everything
});

test('a role with two English labels always reads the same, in the portal\'s wording', () => {
  assert.equal(C.pickLabel(['Infrastructure Manager', 'Infrastructure Manager (IM)']), 'Infrastructure Manager (IM)');
  assert.equal(C.pickLabel(['Infrastructure Manager (IM)', 'Infrastructure Manager']), 'Infrastructure Manager (IM)');   // order does not matter
  assert.equal(C.pickLabel(['Railway Undertaking operating passenger trains ', 'Railway Undertaking passenger']), 'Railway Undertaking passenger');
  assert.equal(C.pickLabel(['Member State', 'EU Member State']), 'Member State');      // no portal wording: the same one every time
  assert.equal(C.pickLabel(['Citizen ']), 'Citizen');
  const m = C.labelMaps([{kind:'role', id:'IM', labels:'Infrastructure Manager|~|Infrastructure Manager (IM)'}, {kind:'country', id:'FRA', labels:'France'}]);
  assert.deepEqual([m.role.get('IM'), m.country.get('FRA')], ['Infrastructure Manager (IM)', 'France']);
});

test('A to Z on the letters, not the quotation marks', () => {
  const names = ['„ALSTOM TRANSPORT S.A.“', '"BARTEX" Sp. z o.o.', 'Adif', 'Österreichische Bundesbahnen', 'Zillertalbahn']
    .map((name, i) => ({name, code:String(i)})).sort(C.byName).map(o => o.name);
  assert.deepEqual(names, ['Adif', '„ALSTOM TRANSPORT S.A.“', '"BARTEX" Sp. z o.o.', 'Österreichische Bundesbahnen', 'Zillertalbahn']);
});

test('location search: a name with or without its accents, words in any order', () => {
  const pls = [{code:'DE15705', name:'Köln Hbf'}, {code:'DE96252', name:'Köln Hbf, W 72'}, {code:'AT01001', name:'Wien Westbf (in Ws)'}]
    .map(rec => ({rec, keys:C.plKeys(rec)}));
  for(const q of ['koln hbf', 'koeln hbf', 'Köln Hbf', 'hbf koln']) assert.equal(top(pls, q, C.scorePl)[0], 'DE15705', q);
  assert.equal(top(pls, 'at01001', C.scorePl)[0], 'AT01001');
  assert.deepEqual(C.matchRange('Köln Hbf', 'koeln'), [0, 4]);
  assert.deepEqual(C.matchRange('ÖBB-Infrastruktur AG', 'infra'), [4, 9]);
  assert.equal(C.matchRange('Wien', 'graz'), null);
});

test('names: ASCII spelling, and the code taken out of a label', () => {
  assert.equal(C.asciiName('Łódź Kaliska'), 'Lodz Kaliska');
  assert.equal(C.asciiName('Straße – Øresund'), 'Strasse  Oresund');
  assert.equal(C.locationName('PL06419', '', 'PL06419 Stary Łążek'), 'Stary Łążek');
  assert.equal(C.locationName('AT35048', '', 'PL_AT35048_AB CUT'), 'AB CUT');
  assert.equal(C.locationName('LU66170', '', 'Gare [LU66170]'), 'Gare');
  assert.equal(C.locationName('DE10002', '', 'DE10002'), '');                    // only the code: no name
  assert.equal(C.locationName('X1', 'Büchenbach     (Üst)', ''), 'Büchenbach (Üst)');   // padded names tidied
});

test('validity: in force on a day, both ends included, or undated', () => {
  const w = C.windowsOf('2020-01-01/2026-12-31 2027-01-01/..');
  assert.deepEqual(w, [{b:'2020-01-01', e:'2026-12-31'}, {b:'2027-01-01', e:''}]);
  assert.ok(C.inForce(w, '2026-12-31') && C.inForce(w, '2027-01-01') && C.inForce(w, '2040-01-01'));
  assert.ok(!C.inForce(w, '2019-12-31'));
  assert.ok(C.inForce([], '1900-01-01'));
  assert.ok(C.inForce(C.windowsOf('../..'), '2026-01-01'));
});

test('a primary location as the portal shows it', () => {
  const S = C.SEP;
  const p = C.plDetailRecord({code:'DE10002', inCountry:'DEU', names:'', labels:'DE10002@en', im:'0080 0080', passenger:'true false',
    freight:'true', container:'', handover:'', validity:'2021-12-12/2099-12-31 ../..', wkt:'POINT (6.09 50.77)', nuts3:'DEA2D',
    graphs:'0080', ops:'DE000KA=Aachen   Hbf' + S + 'DE000KB=', iris:'http://x/b http://x/a'});
  assert.equal(p.name, 'Aachen Hbf');
  assert.equal(p.nameSource, 'op');
  assert.equal(p.passenger, null);                 // two resources disagree
  assert.equal(p.freight, true);
  assert.equal(p.container, undefined);            // not published
  assert.deepEqual([p.lon, p.lat], [6.09, 50.77]);
  assert.deepEqual(p.im, ['0080']);
  assert.deepEqual(p.ops, [['DE000KA', 'Aachen Hbf'], ['DE000KB', '']]);
  assert.deepEqual(p.iris, ['http://x/a', 'http://x/b']);
  const idx = C.plIndexRecord({code:'EU00223', country:'', name:'', label:'EU00223', opName:'Zagreb', validity:'', graph:'0078'}, new Map([['0078', 'HRV']]));
  assert.deepEqual([idx.country, idx.name, idx.nameFromOp], ['HRV', 'Zagreb', true]);
  assert.equal(C.plIndexRecord({code:'HR71992', country:'', name:'X', validity:''}).country, 'HRV');   // by its prefix
});

/* Read a .xlsx back: every entry, inflated when deflated, with its CRC checked. */
async function unzip(blob){
  const buf = Buffer.from(await blob.arrayBuffer()), out = {};
  const eocd = buf.lastIndexOf(Buffer.from([0x50, 0x4b, 0x05, 0x06]));
  let p = buf.readUInt32LE(eocd + 16);
  for(let i = 0; i < buf.readUInt16LE(eocd + 10); i++){
    const method = buf.readUInt16LE(p + 10), crc = buf.readUInt32LE(p + 16), size = buf.readUInt32LE(p + 20);
    const nlen = buf.readUInt16LE(p + 28), name = buf.toString('utf8', p + 46, p + 46 + nlen), off = buf.readUInt32LE(p + 42);
    const start = off + 30 + buf.readUInt16LE(off + 26) + buf.readUInt16LE(off + 28);
    const raw = buf.subarray(start, start + size), data = method === 8 ? zlib.inflateRawSync(raw) : raw;
    assert.equal(C.crc32(data), crc, name);
    out[name] = data.toString('utf8');
    p += 46 + nlen + buf.readUInt16LE(p + 30) + buf.readUInt16LE(p + 32);
  }
  return out;
}

test('the organisation workbook reads like the portal’s', async () => {
  const recs = [C.orgRecord({code:'0087', name:'Sncf Réseau', acronym:'SNCF Réseau', allocated:'2021-08-19T10:00:00Z', country:'FRA',
    website:'http://www.sncf-reseau.fr/fr', roles:'IM SP', iri:'http://data.europa.eu/949/body/organisation/0087'}),
    C.orgRecord({code:'5239', name:'ALSTOM <Germany> & Co', revoked:'P0EF', revokedAt:'2026-09-11T09:19:30Z', roles:''})];
  const sheets = C.orgWorkbook(recs, {roleLabel:id => ({IM:'Infrastructure Manager (IM)', SP:'Service Provider'})[id], countryLabel:c => c === 'FRA' ? 'France' : c,
    fetched:new Date(2026, 10, 29, 12)});
  assert.deepEqual(sheets.map(s => s.name), ['29-11-2026__OrganisationCodes', 'RevokedCodes', 'About']);
  assert.deepEqual(sheets[0].rows[0].slice(0, 15), ['Organisation Name', 'Organisation Acronym', 'Code', 'Second code', 'Code details',
    'Allocation date', 'Address', 'Zipcode', 'City', 'Country', 'Email', 'Phone', 'Website', 'Revoked Codes', 'Domains of Activity']);
  const files = await unzip(await C.buildXlsx(sheets));
  assert.ok(['[Content_Types].xml', '_rels/.rels', 'xl/workbook.xml', 'xl/styles.xml', 'xl/sharedStrings.xml',
    'xl/worksheets/sheet1.xml', 'xl/worksheets/sheet2.xml', 'xl/worksheets/sheet3.xml'].every(n => n in files), Object.keys(files).join(' '));
  const s1 = files['xl/worksheets/sheet1.xml'], sst = files['xl/sharedStrings.xml'];
  assert.match(s1, /<c r="F3" s="2"><v>44427\.416666/);         // 2021-08-19 10:00 UTC as an Excel date-time
  assert.match(sst, /ALSTOM &lt;Germany&gt; &amp; Co/);           // escaped
  assert.match(sst, /Infrastructure Manager \(IM\)\nService Provider/);   // domains one per line, as the portal does
  assert.match(s1, /<autoFilter ref="A1:R3"\/>/);
  assert.match(files['xl/worksheets/sheet2.xml'], /<c r="C2" s="2"><v>/);   // the revocation date is a date
});

test('the primary-location workbook: the portal’s fields, booleans as booleans', async () => {
  const p = C.plDetailRecord({code:'AT01001', inCountry:'AUT', names:'Wien Westbf@en', freight:'false', validity:'2013-01-01/2099-12-31',
    wkt:'POINT (16.33 48.19)', im:'0081', iris:'http://x/a'});
  const sheets = C.plWorkbook([p], {orgName:c => c === '0081' ? 'ÖBB-Infrastruktur AG' : '', countryLabel:c => c === 'AUT' ? 'Austria' : c});
  assert.deepEqual(sheets[0].rows[0].slice(0, 21), ['Country', 'Primary Location Code', 'Start Validity', 'End Validity', 'Company Name',
    'Location Name', 'Location Name ASCII', 'NUTS Code', 'Container Handling Flag', 'Handover Point Flag', 'Freight Possible Flag',
    'Freight Start Validity', 'Freight End Validity', 'Passenger Possible Flag', 'Passenger Start Validity', 'Passenger End Validity',
    'Longitude', 'Latitude', 'FreeText', 'Add User', 'Add Date']);
  const row = sheets[0].rows[1];
  assert.deepEqual([row[0], row[1], row[4], row[5], row[10], row[16], row[17]], ['Austria', 'AT01001', 'ÖBB-Infrastruktur AG', 'Wien Westbf', false, 16.33, 48.19]);
  const files = await unzip(await C.buildXlsx(sheets));
  assert.match(files['xl/worksheets/sheet1.xml'], /<c r="K2" t="b"><v>0<\/v><\/c>/);
  assert.match(files['xl/worksheets/sheet1.xml'], /<c r="C2" s="3"><v>41275<\/v><\/c>/);   // 2013-01-01 as a date
});
