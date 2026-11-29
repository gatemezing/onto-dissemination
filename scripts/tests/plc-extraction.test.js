/* Tests for the Primary Locations page (scripts/assets/era-plc-extraction.html, served as
   plc-extraction.html): the one query of "Countries on a date", the CSV it reads back, and the
   row each code becomes.

   The page's script is run in a vm with a stand-in DOM (it wires its form up as it loads), and
   every generated query is parsed with sparqljs, so a syntax error fails here rather than on the
   endpoint. The live check, in a browser against the endpoint:
         python3 scripts/tests/plc_extraction_check.py

   Run:  npm install --no-save sparqljs@3.7.3 && node --test scripts/tests/plc-extraction.test.js */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs'), path = require('path'), vm = require('vm');
const {Parser} = require('sparqljs');

/* An element that accepts whatever the page does to it while it loads. */
function stubElement(){
  const store = {classList: {add(){}, remove(){}, toggle(){}, contains: () => false}, style: {}, dataset: {}};
  return new Proxy(store, {
    get(t, k){
      if(k in t) return t[k];
      if(k === 'querySelectorAll') return () => [];
      if(k === 'querySelector' || k === 'closest') return () => stubElement();
      if(typeof k === 'string' && /^(add|remove|set|append|insert|focus|blur|click|scroll|dispatch)/.test(k)) return () => {};
      return undefined;
    },
    set(t, k, v){ t[k] = v; return true; },
  });
}
const elements = new Map();
const document = {
  getElementById: id => elements.get(id) || elements.set(id, stubElement()).get(id),
  addEventListener(){}, querySelector: () => stubElement(), querySelectorAll: () => [],
  createElement: () => stubElement(), body: stubElement(), activeElement: null,
};
const html = fs.readFileSync(path.join(__dirname, '../assets/era-plc-extraction.html'), 'utf8');
const ctx = vm.createContext({document, window: {addEventListener(){}}, location: {hash: '', href: 'http://localhost/plc-extraction.html'},
  history: {replaceState(){}}, navigator: {onLine: true, clipboard: {}}, console, URL, URLSearchParams, DOMException,
  setTimeout, clearTimeout, setInterval, clearInterval, performance, AbortController,
  fetch: () => Promise.reject(new Error('offline'))});
vm.runInContext([...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]).join('\n'), ctx);
const V = name => vm.runInContext(name, ctx);   // top-level const/let/function of the page
const plain = x => JSON.parse(JSON.stringify(x));   // values from the vm's realm
const parse = q => new Parser().parse(q);
const DAY = '2027-01-01';
const ALL = V('COUNTRIES').map(c => c[0]);

test('every query the page can send parses', () => {
  const qs = [V('facetQuery')(null, DAY), V('facetQuery')(['FRA'], DAY), V('facetQuery')(['FRA', 'DEU', 'HRV'], DAY),
    V('facetQuery')(ALL, DAY), V('facetCountQuery')(DAY),
    // the by-line tab's queries, unchanged
    V('plCountryQuery')('FRA'), V('plFieldsQuery')(['http://data.europa.eu/949/primaryLocation/x']),
    V('linesQuery')('FRA'), V('opsQuery')(['http://data.europa.eu/949/lps/x']), V('opPlQuery')(['http://data.europa.eu/949/op/x'])];
  for(const q of qs) assert.doesNotThrow(() => parse(q), q);
});

test('one row per country and code, every field aggregated', () => {
  const q = V('facetQuery')(['FRA'], DAY), p = parse(q);
  assert.equal(p.queryType, 'SELECT');
  assert.deepEqual(p.group.map(g => g.expression.value), ['country', 'code']);
  // every projected column but the two keys is an aggregate, so a code is one row however many resources it has
  const cols = p.variables.map(v => v.variable ? v.variable.value : v.value);
  assert.deepEqual(cols, ['country', 'code', 'rule', 'inCountry', 'names', 'labels', 'im', 'passenger', 'freight', 'container',
    'handover', 'validity', 'wkt', 'wkt2', 'nuts3', 'opLang', 'nya', 'na', 'datasets', 'ops', 'iris']);
  assert.ok(p.variables.slice(2).every(v => v.expression && v.expression.type === 'aggregate'));
  // lists that can hold a space are joined with a separator no value holds (101 Belgian point names
  // contain " | "); the others with GROUP_CONCAT's default space
  for(const c of ['rule', 'names', 'labels', 'ops']) assert.match(q, new RegExp(';separator="\\|~\\|"\\) AS \\?' + c + '\\)'));
  assert.equal((q.match(/separator=/g) || []).length, 4);
  // a POINT is preferred over another geometry, per source
  assert.match(q, /MIN\(IF\(STRSTARTS\(STR\(\?fW\),"POINT"\)/);
});

test('validity: in force on the day, both ends included, or undated', () => {
  const q = V('facetQuery')(['DEU'], DAY);
  // guarded by BOUND(): an open end must not turn the status into an error
  assert.ok(q.includes(`BOUND(?vb)&&?vb>"${DAY}","not yet valid"`));
  assert.ok(q.includes(`BOUND(?ve)&&?ve<"${DAY}","ended"`));
  assert.ok(q.includes('FILTER(?status IN("in force","undated"))'));
  // all three ways a bound is written are read
  assert.ok(q.includes('time:hasBeginning/(time:inXSDDate|time:inXSDDateTimeStamp|time:inXSDDateTime)'));
  // the linked points are held to the same day
  assert.ok(q.includes(`FILTER(SUBSTR(STR(?ob),1,10)>"${DAY}")`) && q.includes(`FILTER(SUBSTR(STR(?oe),1,10)<"${DAY}")`));
  // the counts use the very same rule
  const c = V('facetCountQuery')(DAY);
  assert.ok(c.includes(V('facetBase')(null, DAY)));
  assert.ok(c.includes('MAX(IF(?status IN("in force","undated"),1,0))'));
  // nothing that is not a date, or not a country code, reaches a query
  assert.throws(() => V('facetQuery')(['DEU'], DAY + '") } DELETE {'), /malformed date/);
  assert.throws(() => V('facetQuery')(['DE U'], DAY), /Bad country code/);
});

test('the country rule: era:inCountry, else the code prefix, else the dataset', () => {
  const some = V('facetQuery')(['FRA', 'HRV'], DAY);
  assert.ok(some.includes('VALUES ?ic{eu:FRA eu:HRV}'));
  assert.equal((some.match(/FILTER\(\?country IN\("FRA","HRV"\)\)/g) || []).length, 2);   // prefix and dataset branches
  assert.ok(some.includes('.HR-HRV.') && some.includes('.LT-LTU.'));
  const every = V('facetQuery')(null, DAY);
  assert.ok(!every.includes('VALUES ?ic') && !every.includes('?country IN') && !every.includes('PREFIX eu:'));
  // the dataset rule runs as two subqueries (one pattern took 38 of 44 s)
  assert.match(every, /\{SELECT \?pl \?code \?g WHERE/);
  assert.match(every, /\{SELECT DISTINCT \?g \?country WHERE\{GRAPH \?g\{\?s a era:SectionOfLine/);
  // every country ticked asks for every country, unrestricted
  ctx.__all = ALL; vm.runInContext('fChosen.clear(); __all.forEach(c => fChosen.add(c));', ctx);
  assert.equal(V('fScope')(), null);
  vm.runInContext('fChosen.delete("LIE");', ctx);
  assert.equal(plain(V('fScope')()).length, ALL.length - 1);
});

test('the workbench link carries the exact query, and fits the server for usual selections', () => {
  const url = V('workbenchUrl'), max = V('WORKBENCH_MAX');
  for(const ccs of [null, ['FRA'], ['FRA', 'DEU', 'ITA', 'ESP', 'POL', 'CZE']]){
    const q = V('facetQuery')(ccs, DAY), u = url(q);
    assert.ok(u.startsWith('https://graph.data.era.europa.eu/sparql?repositoryId=rinf-plus&'));
    assert.ok(u.length <= max, (ccs || 'all') + ': URL of ' + u.length + ' characters');
    assert.equal(decodeURIComponent(u.split('&query=')[1]), q);
  }
  // the counts query too, which the results offer to open
  assert.ok(url(V('facetCountQuery')(DAY)).length <= max);
});

test('the CSV answer is read as RFC 4180', () => {
  const rows = plain(V('parseCsv')('﻿a,b,c\r\n1,"x, ""y""",\r\n2,"two\nlines",z\r\n'));
  assert.deepEqual(rows, [{a: '1', b: 'x, "y"', c: ''}, {a: '2', b: 'two\nlines', c: 'z'}]);
  assert.deepEqual(plain(V('parseCsv')('a\n')), []);
  assert.deepEqual(plain(V('parseCsv')('a,b\nlast,row')), [{a: 'last', b: 'row'}]);
  assert.throws(() => V('parseCsv')('a\nbad"quote\n'), /Unreadable CSV/);
});

test('a row of the answer becomes the same CSV row as the by-line tab makes', () => {
  const S = '|~|';
  const rec = {
    country: 'BEL', code: 'BE12345', rule: 'era:inCountry', inCountry: 'BEL', names: '', labels: 'BE12345 Ruisbroek@nl' + S + 'BE12345@en',
    im: '0072', passenger: 'false true', freight: 'true', container: '', handover: '',   // space-separated lists
    validity: '2014-03-01/.. 2020-01-01/2099-12-31', wkt: '~GEOMETRYCOLLECTION(POINT(4 50))', wkt2: 'POINT (4.3 50.8)',
    nuts3: '', opLang: '', nya: 'inNUTS3', na: '', datasets: '0072',
    ops: 'BE00000002=Ruisbroek-Bundel-Inrit | Ruisbroek-Bundel-Inrit' + S + 'BE00000001=km 8,568=8,595' + S + 'BE00000003=',
    iris: 'http://x/b http://x/a',
  };
  const r = plain(V('buildRow')(rec.country, rec.code, V('facetRecord')(rec), new Map([['0072', 'Infrabel']])));
  assert.equal(r.name, 'Ruisbroek');                      // the label, with the code stripped
  assert.equal(r.nameSource, 'rdfs:label');
  assert.equal(r.nameLang, 'nl');
  assert.equal(r.passenger, 'true | false');
  assert.equal(r.vBegin, '2014-03-01 | 2020-01-01');
  assert.equal(r.vEnd, 'no data | 2099-12-31');
  assert.equal(r.vStatus, 'in force');
  assert.equal(r.wkt, 'POINT (4.3 50.8)');                // a POINT beats a collection
  assert.equal(r.posSrc, 'geo:hasGeometry');
  assert.deepEqual([r.lon, r.lat], ['4.3', '50.8']);
  assert.equal(r.nuts3, 'not yet available');             // declared by the manager
  assert.equal(r.opIds, 'BE00000001 | BE00000002 | BE00000003');
  assert.equal(r.opNames, 'km 8,568=8,595 | Ruisbroek-Bundel-Inrit | Ruisbroek-Bundel-Inrit | no data');
  assert.equal(r.opCount, 3);
  assert.equal(r.iris, 'http://x/a | http://x/b');
  assert.equal(r.iriCount, 2);
  assert.equal(r.imName, 'Infrabel');
  // an undated code
  const u = plain(V('buildRow')('DEU', 'DE1', V('facetRecord')({country: 'DEU', code: 'DE1', validity: '', iris: 'http://x/1', names: 'Köln@de' + S + 'Cologne@en'}), new Map()));
  assert.equal(u.vStatus, 'no dated validity');
  assert.equal(u.name, 'Cologne');                         // English first
  assert.equal(u.namesAll, 'Cologne@en | Köln@de');
});

test('quick dates: today, the next timetable change, 1 January', () => {
  const p = d => plain(V('presets')(d));
  assert.deepEqual(p(new Date(2026, 10, 28)), [['Today', '2026-11-28'], ['Timetable 2027 starts', '2026-12-13'], ['1 Jan 2027', '2027-01-01']]);
  // past the change, the next one: 2nd Saturday of Dec 2027 is the 11th, so the timetable starts on the 12th
  assert.deepEqual(p(new Date(2026, 11, 13))[1], ['Timetable 2028 starts', '2027-12-12']);
  assert.equal(V('localIso')(new Date(2027, 0, 1, 0, 30)), '2027-01-01');
});

test('a query with no answer is given up on, and reported as a time-out', async () => {
  const never = sg => new Promise((_, reject) => sg.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError'))));
  await assert.rejects(V('timed')(never, null, 0.05), /^Error: HTTP 504 — no answer within 0.05 s/);
  // a run the person replaces is a cancellation, not a time-out
  const ctl = new AbortController();
  const p = V('timed')(never, ctl.signal, 60);
  ctl.abort();
  await assert.rejects(p, e => e.name === 'AbortError');
  assert.equal(await V('timed')(async () => 'answer', null, 60), 'answer');
  const d = await V('describeFetchError')(new Error('HTTP 504 — no answer within 300 s; this page stopped waiting'));
  assert.match(d.title, /took too long/);
});
