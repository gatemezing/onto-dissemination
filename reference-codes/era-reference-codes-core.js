/* ERA reference codes — the data side of <era-reference-codes>.
 *
 * Organisation codes come from OCR-KG (ERA's Organisation Codes Register as a knowledge graph),
 * primary location codes from rinf-plus (RINF), both on graph.data.era.europa.eu, queried live
 * from the browser. No DOM here: the same module runs in Node for the tests.
 *
 * Measured 2026-11-29, against teleref.era.europa.eu (the Reference Data Portal) and its
 * "Download Organisation Codes" workbook:
 *  - OCR-KG holds the same 5,666 organisation codes. Name, acronym (foaf:nick), second code
 *    (era:alternativeCode), street, zip code and city are identical for all of them; the allocation
 *    date is dcterms:issued (5,665 identical, one 0001-01-01 placeholder).
 *  - Websites are normalised in OCR-KG ("www.x.al" → "http://www.x.al/"); domains of activity differ
 *    for 916 organisations (labels such as "National safety authority" against "National Safety
 *    Authority (NSA)", and some roles on one side only).
 *  - OCR-KG keeps one revocation per organisation: 111 of the workbook's 230 revoked codes, with the
 *    same dates; 16 more are "----" placeholders, not codes.
 *  - Not in OCR-KG at all: e-mail, phone, and whether a code is an organisation code or a RICS code
 *    (a 4-digit code is not reliably a RICS code: 2,022 mismatches).
 */

export const ENDPOINTS = {
  ocr: 'https://graph.data.era.europa.eu/repositories/OCR-KG',
  rinf: 'https://graph.data.era.europa.eu/repositories/rinf-plus',
};
export const WORKBENCH = 'https://graph.data.era.europa.eu/sparql';
export const RESOURCE_VIEW = 'https://graph.data.era.europa.eu/resource';
export const workbenchUrl = (query, repo) =>
  `${WORKBENCH}?repositoryId=${repo}&infer=false&sameAs=false&query=${encodeURIComponent(query)}`;
export const resourceUrl = (iri, repo) =>
  `${RESOURCE_VIEW}?uri=${encodeURIComponent(iri).replace(/%3A/gi, ':')}&repositoryId=${repo}&role=subject`;

/* ------------------------------------------------------------------ *
 * Fetching
 * ------------------------------------------------------------------ */

/* SPARQL 1.1 CSV results (RFC 4180): quoted fields may hold commas, quotes and line breaks. */
export function parseCsv(text){
  text = text.replace(/^﻿/, '');
  const re = /(?:"((?:[^"]|"")*)"|([^,"\r\n]*))(,|\r\n|\n|\r|$)/y, out = [];
  let row = [];
  while(re.lastIndex < text.length){
    const at = re.lastIndex, m = re.exec(text);
    if(!m) throw new Error('Unreadable CSV from the endpoint at character ' + at);
    row.push(m[1] !== undefined ? m[1].replace(/""/g, '"') : m[2]);
    if(m[3] !== ','){ out.push(row); row = []; if(m[3] === '') break; }
  }
  if(row.length) out.push(row);
  const [head = [], ...body] = out;
  return body.map(r => Object.fromEntries(head.map((h, k) => [h, r[k] === undefined ? '' : r[k]])));
}

/* A query, its answer as CSV rows. The endpoint answers a query it gives up on with an HTTP error,
   but has gone silent for minutes at times; past timeoutS the page stops waiting and says so. */
export async function sparqlCsv(endpoint, query, {signal, timeoutS = 120, fetchImpl = globalThis.fetch} = {}){
  const ctrl = new AbortController();
  let late = false;
  const timer = setTimeout(() => { late = true; ctrl.abort(); }, timeoutS * 1000);
  const relay = () => ctrl.abort();
  if(signal){ if(signal.aborted) ctrl.abort(); else signal.addEventListener('abort', relay, {once:true}); }
  try{
    let res;
    try{
      res = await fetchImpl(endpoint, {method:'POST', signal:ctrl.signal, credentials:'omit', body:query,
        headers:{'Content-Type':'application/sparql-query', 'Accept':'text/csv'}});
    }catch(err){
      if(late) throw Object.assign(new Error(`No answer from ${new URL(endpoint).host} within ${timeoutS} s.`), {kind:'timeout'});
      if(err && err.name === 'AbortError') throw err;
      throw Object.assign(new Error(`Could not reach ${new URL(endpoint).host}: the network, or the server, did not let the request through.`), {kind:'network', cause:err});
    }
    if(!res.ok){
      const body = await res.text().catch(() => '');
      throw Object.assign(new Error(`The endpoint answered HTTP ${res.status}` + (res.status === 503 ? ' (busy, or the query took too long)' : '') + '.'),
        {kind:'http', status:res.status, detail:body.slice(0, 300)});
    }
    return parseCsv(await res.text());
  }catch(err){
    if(late && err && err.name === 'AbortError') throw Object.assign(new Error(`No answer from ${new URL(endpoint).host} within ${timeoutS} s.`), {kind:'timeout'});
    throw err;
  }finally{ clearTimeout(timer); if(signal) signal.removeEventListener('abort', relay); }
}

/* At most `size` jobs in flight. */
export async function pooled(jobs, size = 4){
  const out = new Array(jobs.length); let next = 0;
  await Promise.all(Array.from({length:Math.min(size, jobs.length)}, async () => {
    while(next < jobs.length){ const i = next++; out[i] = await jobs[i](); }
  }));
  return out;
}

/* ------------------------------------------------------------------ *
 * Queries — organisation codes (OCR-KG)
 * ------------------------------------------------------------------ */
const ERA = 'http://data.europa.eu/949/';
const OCR_PREFIXES = `PREFIX era: <${ERA}>
PREFIX foaf: <http://xmlns.com/foaf/0.1/>
PREFIX dct: <http://purl.org/dc/terms/>
PREFIX org: <http://www.w3.org/ns/org#>
PREFIX locn: <http://www.w3.org/ns/locn#>
PREFIX gr: <http://purl.org/goodrelations/v1#>
PREFIX prov: <http://www.w3.org/ns/prov#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>`;

/* The whole register, one row per organisation code: 5,666 rows, ~2 s, 1.2 MB as CSV. Every
   property is single-valued in the data but the roles; SAMPLE keeps it one row per code even so. */
export const ORG_INDEX_QUERY = `${OCR_PREFIXES}
# ERA Organisation Codes Register (OCR-KG): every organisation code, one row each
SELECT ?code (SAMPLE(?nm) AS ?name) (SAMPLE(?nk) AS ?acronym) (SAMPLE(?al) AS ?secondCode) (SAMPLE(?is) AS ?allocated)
  (SAMPLE(?st) AS ?street) (SAMPLE(?zp) AS ?zip) (SAMPLE(?ct) AS ?city) (SAMPLE(?cy) AS ?country) (SAMPLE(?wb) AS ?website)
  (SAMPLE(?vt) AS ?vat) (SAMPLE(?lg) AS ?legal) (SAMPLE(?rv) AS ?revoked) (SAMPLE(?ra) AS ?revokedAt) (SAMPLE(?o) AS ?iri)
  (GROUP_CONCAT(DISTINCT STRAFTER(STR(?role), "/organisation-roles/"); separator=" ") AS ?roles)
WHERE {
  ?o a era:Body ; era:organisationCode ?code ; foaf:name ?nm .
  OPTIONAL { ?o foaf:nick ?nk } OPTIONAL { ?o era:alternativeCode ?al } OPTIONAL { ?o dct:issued ?is }
  OPTIONAL { ?o org:hasSite/org:siteAddress ?a .
    OPTIONAL { ?a locn:thoroughfare ?st } OPTIONAL { ?a locn:postCode ?zp } OPTIONAL { ?a locn:postName ?ct }
    OPTIONAL { ?a locn:adminUnitL1 ?cyI } BIND(STRAFTER(STR(?cyI), "/country/") AS ?cy) }
  OPTIONAL { ?o foaf:homepage/foaf:page ?wb } OPTIONAL { ?o gr:vatID ?vt } OPTIONAL { ?o gr:legalNumber ?lg }
  # one revocation per organisation is all OCR-KG keeps (its change activity)
  OPTIONAL { ?o era:changeActivity ?act . ?act era:revokedCode ?rv ; prov:atTime ?ra }
  OPTIONAL { ?r era:roleOf ?o ; era:hasOrganisationRole ?role }
}
GROUP BY ?code`;

/* English labels of the domains of activity (role concepts) and of the countries in addresses. Every label
   is read, not a SAMPLE: some concepts have two (see pickLabel). */
export const OCR_LABELS_QUERY = `${OCR_PREFIXES}
SELECT ?kind ?id (GROUP_CONCAT(DISTINCT STR(?l); separator="|~|") AS ?labels) WHERE {
  { ?r era:hasOrganisationRole ?x . BIND("role" AS ?kind) BIND(STRAFTER(STR(?x), "/organisation-roles/") AS ?id) }
  UNION { ?a locn:adminUnitL1 ?x . BIND("country" AS ?kind) BIND(STRAFTER(STR(?x), "/country/") AS ?id) }
  ?x skos:prefLabel ?l FILTER(LANG(?l) = "en" || LANG(?l) = "")
}
GROUP BY ?kind ?id`;

/* 13 role concepts carry two English skos:prefLabels in OCR-KG's graph/skos (measured 2026-11-29; SKOS allows
   one per language): "Infrastructure Manager" and "Infrastructure Manager (IM)", "Vehicle Keeper" and "Railway
   Vehicle Keeper", … A SAMPLE then changes the wording from one read to the next. The wording the Reference
   Data Portal uses wins; any other pair takes the alphabetically last, so the choice never changes. */
export const PORTAL_ROLE_WORDING = new Set(['Assessment Body (AsBo) Certification Body', 'Designated Body',
  'Entity in Charge of Maintenance (ECM)', 'ECM Certification Body', 'Infrastructure Manager (IM)', 'Vehicle Keeper',
  'Railway Manufacturer', 'Notified Body (NoBo)', 'Vehicle Owner', 'Railway Representative Body',
  'Railway Undertaking passenger', 'Railway Undertaking freight']);
export function pickLabel(labels){
  const ls = [...new Set(labels.map(l => l.trim()).filter(Boolean))].sort();
  return ls.find(l => PORTAL_ROLE_WORDING.has(l)) || ls[ls.length - 1] || '';
}
/* The labels query's rows → {role: Map(id → label), country: Map(ISO3 → name)}. */
export function labelMaps(rows){
  const out = {role:new Map(), country:new Map()};
  for(const r of rows) if(out[r.kind]) out[r.kind].set(r.id, pickLabel((r.labels || r.label || '').split('|~|')));
  return out;
}

/* ------------------------------------------------------------------ *
 * Queries — primary location codes (rinf-plus)
 * ------------------------------------------------------------------ */
const RINF_PREFIXES = `PREFIX era: <${ERA}>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX time: <http://www.w3.org/2006/time#>
PREFIX geo: <http://www.opengis.net/ont/geosparql#>`;
/* A validity bound is a time:inXSDDate for most managers, an inXSDDateTimeStamp or inXSDDateTime
   for a few; its first ten characters are read as the date. */
const BOUND = '(time:inXSDDate|time:inXSDDateTimeStamp|time:inXSDDateTime)';
const WINDOW = `CONCAT(COALESCE(SUBSTR(STR(?b0), 1, 10), ".."), "/", COALESCE(SUBSTR(STR(?e0), 1, 10), ".."))`;

/* What the search needs, one row per (code, country named by era:inCountry): ~48,900 rows, ~14 s,
   2.8 MB as CSV. Validity windows are listed as "begin/end" (".." for an open bound), so the page
   can tell what is in force on any day. Half the codes have no name of their own (DB InfraGO's
   labels are just the code): the name of an operational point that points to the code stands in,
   and is said to be one — with it, every code has a name (24,062 own, 24,796 through a point). */
export const PL_INDEX_QUERY = `${RINF_PREFIXES}
# RINF primary locations: code, country, name, validity windows, for searching
SELECT ?code ?country (SAMPLE(?nm) AS ?name) (SAMPLE(?lb) AS ?label) (SAMPLE(?on) AS ?opName)
  (GROUP_CONCAT(DISTINCT ${WINDOW}; separator=" ") AS ?validity) (SAMPLE(STRAFTER(STR(?g), "/graph/")) AS ?graph)
WHERE {
  ?pl a era:PrimaryLocation ; era:primaryLocationCode ?code .
  OPTIONAL { ?pl era:inCountry ?ic } BIND(COALESCE(STRAFTER(STR(?ic), "/country/"), "") AS ?country)
  OPTIONAL { ?pl era:primaryLocationName ?nm FILTER(LANG(?nm) = "en" || LANG(?nm) = "") }
  OPTIONAL { ?pl rdfs:label ?lb FILTER(LANG(?lb) = "en" || LANG(?lb) = "") }
  OPTIONAL { FILTER(!BOUND(?nm)) ?op era:primaryLocation ?pl ; era:opName ?on }
  OPTIONAL { ?pl era:validity/time:hasBeginning/${BOUND} ?b0 }
  OPTIONAL { ?pl era:validity/time:hasEnd/${BOUND} ?e0 }
  OPTIONAL { FILTER(!BOUND(?ic)) GRAPH ?g { ?pl a era:PrimaryLocation } }
}
GROUP BY ?code ?country`;

/* A code without era:inCountry and without a country prefix (the 17 "EU…" codes) takes the country
   of the sections of line in its dataset graph. */
export const GRAPH_COUNTRIES_QUERY = `PREFIX era: <${ERA}>
SELECT DISTINCT ?graph ?country WHERE {
  GRAPH ?g { ?s a era:SectionOfLine ; era:inCountry ?c }
  BIND(STRAFTER(STR(?g), "/graph/") AS ?graph) BIND(STRAFTER(STR(?c), "/country/") AS ?country)
}`;

export const SEP = '|~|';   // between list values that may hold spaces (101 Belgian point names contain " | ")
const safeCode = c => { if(!/^[A-Za-z0-9_.-]{1,40}$/.test(c)) throw new Error('Not a code: ' + c); return c; };

/* Everything RINF says about some codes, one row per code: each field its own UNION branch, so
   multi-valued fields add rows instead of multiplying them. */
export function plDetailQuery(codes){
  const gc = (expr, as, sep) => `(GROUP_CONCAT(DISTINCT ${expr}${sep ? `; separator="${SEP}"` : ''}) AS ?${as})`;
  const tagged = v => `CONCAT(STR(?${v}), IF(LANG(?${v}) = "", "", CONCAT("@", LANG(?${v}))))`;
  return `${RINF_PREFIXES}
# RINF primary locations: every field of ${codes.length === 1 ? codes[0] : codes.length + ' codes'}
SELECT ?code ${gc('STRAFTER(STR(?fC), "/country/")', 'inCountry')} ${gc(tagged('fN'), 'names', true)} ${gc(tagged('fL'), 'labels', true)}
  ${gc('?fIm', 'im')} ${gc('STR(?fP)', 'passenger')} ${gc('STR(?fF)', 'freight')} ${gc('STR(?fK)', 'container')} ${gc('STR(?fH)', 'handover')}
  ${gc('?fV', 'validity')} (MIN(IF(STRSTARTS(STR(?fW), "POINT"), STR(?fW), CONCAT("~", STR(?fW)))) AS ?wkt)
  ${gc('REPLACE(STR(?fNuts), "^.*/", "")', 'nuts3')} ${gc('STRAFTER(STR(?fG), "/graph/")', 'graphs')}
  ${gc('CONCAT(STR(?fOp), "=", COALESCE(STR(?fOpN), ""))', 'ops', true)} ${gc('STR(?pl)', 'iris')}
WHERE {
  VALUES ?code { ${codes.map(c => JSON.stringify(safeCode(c))).join(' ')} }
  ?pl a era:PrimaryLocation ; era:primaryLocationCode ?code .
  { ?pl era:primaryLocationName ?fN } UNION { ?pl rdfs:label ?fL } UNION { ?pl era:inCountry ?fC }
  UNION { ?pl era:passengerFlag ?fP } UNION { ?pl era:freightFlag ?fF }
  UNION { ?pl era:containerHandlingFlag ?fK } UNION { ?pl era:handoverPointFlag ?fH }
  UNION { ?pl era:inNUTS3 ?fNuts }
  UNION { ?pl era:infrastructureManager ?imB . ?imB era:organisationCode|era:roleOf/era:organisationCode ?fIm }
  UNION { ?pl era:validity ?v . OPTIONAL { ?v time:hasBeginning/${BOUND} ?b0 } OPTIONAL { ?v time:hasEnd/${BOUND} ?e0 } BIND(${WINDOW} AS ?fV) }
  UNION { { ?pl era:netReference/geo:hasGeometry/geo:asWKT ?fW } UNION { ?pl geo:hasGeometry/geo:asWKT ?fW } }
  UNION { GRAPH ?fG { ?pl a era:PrimaryLocation } }
  UNION { ?op era:primaryLocation ?pl ; era:uopid ?fOp . OPTIONAL { ?op era:opName ?fOpN } }
}
GROUP BY ?code`;
}

/* The primary locations whose era:infrastructureManager carries an organisation code. */
export function managedLocationsQuery(orgCode){
  return `${RINF_PREFIXES}
# RINF primary locations managed by organisation ${safeCode(orgCode)}
SELECT ?code (SAMPLE(?nm) AS ?name) (SAMPLE(?lb) AS ?label) (SAMPLE(STRAFTER(STR(?ic), "/country/")) AS ?country) WHERE {
  ?b era:organisationCode|era:roleOf/era:organisationCode ${JSON.stringify(orgCode)} .
  ?pl era:infrastructureManager ?b ; a era:PrimaryLocation ; era:primaryLocationCode ?code .
  OPTIONAL { ?pl era:primaryLocationName ?nm FILTER(LANG(?nm) = "en" || LANG(?nm) = "") }
  OPTIONAL { ?pl rdfs:label ?lb FILTER(LANG(?lb) = "en" || LANG(?lb) = "") }
  OPTIONAL { ?pl era:inCountry ?ic }
}
GROUP BY ?code ORDER BY ?code`;
}

/* ------------------------------------------------------------------ *
 * Records
 * ------------------------------------------------------------------ */
const split = v => v ? v.split(' ').filter(Boolean) : [];
const splitSep = v => v ? v.split(SEP).filter(Boolean) : [];
const PLACEHOLDER_DATE = /^0001-/;   // one organisation's allocation date is 0001-01-01

export function orgRecord(r){
  const revoked = r.revoked && !/^-+$/.test(r.revoked) ? r.revoked : '';   // "----" is a placeholder, not a code
  return {
    code:r.code, name:r.name, acronym:r.acronym, secondCode:r.secondCode,
    allocated:PLACEHOLDER_DATE.test(r.allocated) ? '' : r.allocated,
    street:r.street, zip:r.zip, city:r.city, country:r.country, website:r.website, vat:r.vat, legal:r.legal,
    revoked, revokedAt:revoked ? r.revokedAt : '', iri:r.iri, roles:split(r.roles),
  };
}

/* ISO-2 prefixes of primary-location codes, for a code that names no country. */
export const ISO2 = {AUT:'AT',BEL:'BE',BGR:'BG',HRV:'HR',CZE:'CZ',DNK:'DK',EST:'EE',FIN:'FI',FRA:'FR',DEU:'DE',GRC:'GR',HUN:'HU',
  IRL:'IE',ITA:'IT',LVA:'LV',LTU:'LT',LUX:'LU',NLD:'NL',NOR:'NO',POL:'PL',PRT:'PT',ROU:'RO',SVK:'SK',SVN:'SI',ESP:'ES',SWE:'SE',CHE:'CH',LIE:'LI'};
const FROM_ISO2 = Object.fromEntries(Object.entries(ISO2).map(([c, i]) => [i, c]));

/* The name a primary location goes by: era:primaryLocationName when published, else its label with
   the code taken out (Poland "PL06419 Stary Łążek", Austria "PL_AT35048_AB CUT", Luxembourg
   "Name [LU66170]"), unless nothing but the code is left (DB InfraGO's labels are just the code). */
const tidy = s => String(s || '').replace(/\s+/g, ' ').trim();   // some point names are padded with spaces
export function locationName(code, name, label){
  if(name) return tidy(name);
  const bare = code.replace(/[^A-Za-z0-9]/g, '');
  const t = tidy(label).replace(new RegExp('^PL_' + bare + '_'), '').replace(new RegExp('^' + bare + '\\s+'), '')
    .replace(new RegExp('\\s*\\[' + bare + '\\]\\s*$'), '').trim();
  return t && t !== code ? t : '';
}
/* Where the name came from: the location's own name or label, or an operational point's name. */
export const NAME_SOURCE = {own:'era:primaryLocationName', label:'rdfs:label', op:'operational point (era:opName)'};

export function windowsOf(v){
  return split(v).map(w => { const [b, e] = w.split('/'); return {b:b === '..' ? '' : b, e:e === '..' ? '' : e}; })
    .sort((a, b) => a.b.localeCompare(b.b));
}
/* In force on a day: the day inside a window, both ends included, or no dated validity at all. */
export function inForce(windows, day){
  return !windows.length || windows.some(w => (!w.b || w.b <= day) && (!w.e || w.e >= day));
}

export function plIndexRecord(r, graphCountry){
  const country = r.country || FROM_ISO2[r.code.slice(0, 2)] || (graphCountry && graphCountry.get(r.graph)) || '';
  const own = locationName(r.code, r.name, r.label);
  return {code:r.code, country, name:own || tidy(r.opName), nameFromOp:!own && !!r.opName, windows:windowsOf(r.validity)};
}

function untag(s){
  const m = /^([\s\S]*)@([A-Za-z]{2,3}(?:-[A-Za-z0-9]+)*)$/.exec(s);
  return m ? {text:m[1], lang:m[2]} : {text:s, lang:''};
}
const LANG_RANK = l => l === 'en' ? 0 : l === '' ? 1 : 2;
const uniq = xs => [...new Set(xs)];

/* A primary location as teleref shows it, from RINF. */
export function plDetailRecord(r){
  const names = splitSep(r.names).map(untag).sort((a, b) => LANG_RANK(a.lang) - LANG_RANK(b.lang) || a.lang.localeCompare(b.lang));
  const labels = splitSep(r.labels).map(untag).sort((a, b) => LANG_RANK(a.lang) - LANG_RANK(b.lang));
  const ops = new Map();
  for(const p of splitSep(r.ops)){ const i = p.indexOf('='); const id = p.slice(0, i); if(!ops.get(id)) ops.set(id, tidy(p.slice(i + 1))); }
  const fromLabel = names.length ? '' : locationName(r.code, '', labels.length ? labels[0].text : '');
  const opNamed = [...ops].sort((a, b) => a[0].localeCompare(b[0])).find(o => o[1]);
  const [name, nameSource] = names.length ? [tidy(names[0].text), 'own'] : fromLabel ? [fromLabel, 'label'] : opNamed ? [opNamed[1], 'op'] : ['', ''];
  const wkt = (r.wkt || '').replace(/^~/, '');
  const pt = /^\s*POINT\s*\(\s*([-+0-9.eE]+)\s+([-+0-9.eE]+)/i.exec(wkt);
  const flag = v => { const s = uniq(split(v)); return s.length === 1 ? s[0] === 'true' : s.length ? null : undefined; };   // null: both published
  return {
    code:r.code, countries:split(r.inCountry).length ? uniq(split(r.inCountry)) : [FROM_ISO2[r.code.slice(0, 2)]].filter(Boolean),
    name, nameSource, nameAscii:asciiName(name), names, labels,
    im:uniq(split(r.im)).sort(), nuts:uniq(split(r.nuts3)).sort(),
    passenger:flag(r.passenger), freight:flag(r.freight), container:flag(r.container), handover:flag(r.handover),
    windows:windowsOf(r.validity), wkt, lon:pt ? +pt[1] : null, lat:pt ? +pt[2] : null,
    graphs:uniq(split(r.graphs)).sort(), ops:[...ops].sort((a, b) => a[0].localeCompare(b[0], 'en', {numeric:true})),
    iris:uniq(split(r.iris)).sort(),
  };
}

/* ------------------------------------------------------------------ *
 * Search: accents and case do not matter ("koln" finds "Köln"), codes rank first
 * ------------------------------------------------------------------ */
const SPECIAL = {'ß':'ss','ẞ':'SS','Ł':'L','ł':'l','Ø':'O','ø':'o','Æ':'AE','æ':'ae','Œ':'OE','œ':'oe','Đ':'D','đ':'d','Ð':'D','ð':'d','Þ':'Th','þ':'th','ı':'i','Ħ':'H','ħ':'h'};
/* The name in plain ASCII (teleref's "Location Name ASCII"): accents dropped, special letters spelt out. */
export function asciiName(s){
  return String(s || '').replace(/[ßẞŁłØøÆæŒœĐđÐðÞþıĦħ]/g, c => SPECIAL[c]).normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^\x20-\x7E]/g, '');
}
export const fold = s => asciiName(s).toLowerCase().replace(/\s+/g, ' ').trim();
/* A to Z on the letters: „ALSTOM…“ and "BARTEX" sort under A and B, not before everything. */
export const sortKey = s => String(s || '').replace(/^[^\p{L}\p{N}]+/u, '');
export const byName = (a, b) => sortKey(a.name).localeCompare(sortKey(b.name), 'en', {sensitivity:'base'}) || a.code.localeCompare(b.code);
/* The other way a name is typed: "oebb" for ÖBB, "koeln" for Köln, "aarhus" for Århus. */
const GERMANIC = {'ä':'ae','ö':'oe','ü':'ue','Ä':'Ae','Ö':'Oe','Ü':'Ue','å':'aa','Å':'Aa','ø':'oe','Ø':'Oe'};
const foldAlt = s => fold(String(s || '').replace(/[äöüÄÖÜåÅøØ]/g, c => GERMANIC[c]));
const forms = s => [...new Set([fold(s), foldAlt(s)])];
const words = s => [...new Set(forms(s).flatMap(f => f.split(/[^a-z0-9]+/)).filter(Boolean))];

/* Each record gets its search keys once: every name in both foldings. */
export function orgKeys(o){
  return {code:o.code.toLowerCase(), second:(o.secondCode || '').toLowerCase(), revoked:(o.revoked || '').toLowerCase(),
    name:forms(o.name), acr:o.acronym ? forms(o.acronym) : [], words:words((o.name || '') + ' ' + (o.acronym || ''))};
}
export function plKeys(p){ return {code:p.code.toLowerCase(), name:forms(p.name), acr:[], words:words(p.name)}; }

/* How well a record matches: 0 is no match. `why` says what matched when it is not the name. */
const any = (xs, f) => xs.some(f);
/* A query, folded once (not once per record). A record's keys hold both foldings of its names, so
   the query needs only one. */
export function prepare(q){ const qf = fold(q); return {q, qf, toks:qf.split(/[^a-z0-9]+/).filter(Boolean)}; }
const prepared = q => typeof q === 'string' ? prepare(q) : q;
export function scoreOrg(k, q){
  const {qf, toks} = prepared(q);
  if(!qf) return {score:1};
  if(k.code === qf) return {score:1000, why:'code'};
  if(k.second && k.second === qf) return {score:900, why:'second code'};
  if(k.revoked && k.revoked === qf) return {score:850, why:'revoked code'};
  if(any(k.acr, a => a === qf)) return {score:800};
  if(any(k.name, n => n === qf)) return {score:790};
  if(k.code.startsWith(qf)) return {score:700, why:'code'};
  if(any(k.name, n => n.startsWith(qf))) return {score:600};
  if(any(k.acr, a => a.startsWith(qf))) return {score:580};
  if(toks.length && toks.every(t => k.words.some(w => w.startsWith(t)))) return {score:400};
  if(any(k.name, n => n.includes(qf)) || any(k.acr, a => a.includes(qf))) return {score:300};
  return {score:0};
}
export function scorePl(k, q){
  const {qf, toks} = prepared(q);
  if(!qf) return {score:1};
  if(k.code === qf) return {score:1000};
  if(any(k.name, n => n === qf)) return {score:900};
  if(k.code.startsWith(qf)) return {score:700};
  if(any(k.name, n => n.startsWith(qf))) return {score:600};
  if(toks.length && toks.every(t => k.words.some(w => w.startsWith(t)))) return {score:400};
  if(any(k.name, n => n.includes(qf))) return {score:300};
  return {score:0};
}
/* items: [{rec, keys}] — the matches, best first, then by `tie`. */
export function search(items, q, score, keep = () => true, tie = (a, b) => 0){
  const out = [], p = prepare(q);
  for(const it of items){
    if(!keep(it.rec)) continue;
    const s = score(it.keys, p);
    if(s.score > 0) out.push({rec:it.rec, score:s.score, why:s.why});
  }
  return out.sort((a, b) => b.score - a.score || tie(a.rec, b.rec));
}
/* Where in `text` the query matched, ignoring accents and case (in either folding): [start, end] or null. */
export function matchRange(text, q){
  if(!text) return null;
  for(const [qf, f1] of [[fold(q), fold], [foldAlt(q), foldAlt], [fold(q), foldAlt]]){
    if(!qf) return null;
    let folded = '';
    const at = [];
    for(let i = 0; i < text.length; i++){
      const f = f1(text[i]) || (/\s/.test(text[i]) ? ' ' : '');
      for(let j = 0; j < f.length; j++){ folded += f[j]; at.push(i); }
    }
    const i = folded.indexOf(qf);
    if(i >= 0) return [at[i], at[i + qf.length - 1] + 1];
  }
  return null;
}

/* ------------------------------------------------------------------ *
 * Excel (.xlsx): a dependency-free writer. Shared strings, real dates and booleans, a bold header
 * row that stays in view, filters; entries deflated where the browser can (CompressionStream).
 * ------------------------------------------------------------------ */
let CRC_TABLE = null;
export function crc32(bytes){
  if(!CRC_TABLE){
    CRC_TABLE = new Uint32Array(256);
    for(let i = 0; i < 256; i++){ let c = i; for(let k = 0; k < 8; k++) c = (c & 1) ? (0xEDB88320 ^ (c >>> 1)) : (c >>> 1); CRC_TABLE[i] = c >>> 0; }
  }
  let c = 0xFFFFFFFF;
  for(let i = 0; i < bytes.length; i++) c = CRC_TABLE[(c ^ bytes[i]) & 0xFF] ^ (c >>> 8);
  return (c ^ 0xFFFFFFFF) >>> 0;
}
async function deflateRaw(bytes){
  if(typeof CompressionStream === 'undefined') return null;
  try{ return new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(new CompressionStream('deflate-raw'))).arrayBuffer()); }
  catch{ return null; }
}
export async function zip(files){
  const enc = new TextEncoder(), parts = [], central = [];
  let offset = 0;
  const now = new Date();
  const dosTime = ((now.getHours() << 11) | (now.getMinutes() << 5) | (now.getSeconds() >> 1)) & 0xFFFF;
  const dosDate = (((now.getFullYear() - 1980) << 9) | ((now.getMonth() + 1) << 5) | now.getDate()) & 0xFFFF;
  for(const f of files){
    const name = enc.encode(f.name), data = enc.encode(f.data), crc = crc32(data);
    const packed = await deflateRaw(data);
    const deflated = packed && packed.length < data.length, body = deflated ? packed : data, method = deflated ? 8 : 0;
    const lh = new DataView(new ArrayBuffer(30));
    lh.setUint32(0, 0x04034b50, true); lh.setUint16(4, 20, true); lh.setUint16(6, 0x0800, true); lh.setUint16(8, method, true);
    lh.setUint16(10, dosTime, true); lh.setUint16(12, dosDate, true); lh.setUint32(14, crc, true);
    lh.setUint32(18, body.length, true); lh.setUint32(22, data.length, true); lh.setUint16(26, name.length, true);
    parts.push(new Uint8Array(lh.buffer), name, body);
    const ch = new DataView(new ArrayBuffer(46));
    ch.setUint32(0, 0x02014b50, true); ch.setUint16(4, 20, true); ch.setUint16(6, 20, true); ch.setUint16(8, 0x0800, true);
    ch.setUint16(10, method, true); ch.setUint16(12, dosTime, true); ch.setUint16(14, dosDate, true); ch.setUint32(16, crc, true);
    ch.setUint32(20, body.length, true); ch.setUint32(24, data.length, true); ch.setUint16(28, name.length, true); ch.setUint32(42, offset, true);
    central.push(new Uint8Array(ch.buffer), name);
    offset += 30 + name.length + body.length;
  }
  const cdSize = central.reduce((s, a) => s + a.length, 0);
  const eo = new DataView(new ArrayBuffer(22));
  eo.setUint32(0, 0x06054b50, true); eo.setUint16(8, files.length, true); eo.setUint16(10, files.length, true);
  eo.setUint32(12, cdSize, true); eo.setUint32(16, offset, true);
  return new Blob([...parts, ...central, new Uint8Array(eo.buffer)], {type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'});
}
const xesc = s => String(s).replace(/[\x00-\x08\x0B\x0C\x0E-\x1F]/g, '')
  .replace(/[&<>"']/g, c => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&apos;'}[c]));
export function colName(i){ let s = ''; for(i += 1; i > 0; i = Math.floor((i - 1) / 26)) s = String.fromCharCode(65 + (i - 1) % 26) + s; return s; }

/* A cell: a number, a boolean, a date ({date:'2026-11-29T10:40:45Z'} or {date:'2026-11-29'}), or text. */
export const asDate = iso => iso ? {date:iso} : '';
function excelSerial(iso){
  const m = /^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2})(?::(\d{2}))?)?/.exec(iso);
  if(!m) return null;
  const t = Date.UTC(+m[1], +m[2] - 1, +m[3], +(m[4] || 0), +(m[5] || 0), +(m[6] || 0));
  return t / 86400000 + 25569;   // days since 1899-12-30, as Excel counts
}
const STYLE = {text:0, head:1, datetime:2, date:3, wrap:4};
function sheetXml(sheet, strings){
  const {rows, widths = [], wrapCols = []} = sheet;
  const out = [];
  rows.forEach((r, ri) => {
    let cells = '';
    r.forEach((v, ci) => {
      const ref = colName(ci) + (ri + 1);
      const s = ri === 0 ? STYLE.head : wrapCols.includes(ci) ? STYLE.wrap : STYLE.text;
      if(v === null || v === undefined || v === '') return;
      if(typeof v === 'number' && Number.isFinite(v)) cells += `<c r="${ref}"${s ? ` s="${s}"` : ''}><v>${v}</v></c>`;
      else if(typeof v === 'boolean') cells += `<c r="${ref}" t="b"${s ? ` s="${s}"` : ''}><v>${v ? 1 : 0}</v></c>`;
      else if(v && typeof v === 'object' && 'date' in v){
        const n = excelSerial(v.date);
        if(n === null){ cells += `<c r="${ref}" t="s"><v>${strings(String(v.date))}</v></c>`; return; }
        cells += `<c r="${ref}" s="${v.date.length > 10 ? STYLE.datetime : STYLE.date}"><v>${n}</v></c>`;
      }
      else cells += `<c r="${ref}" t="s"${s ? ` s="${s}"` : ''}><v>${strings(String(v))}</v></c>`;
    });
    out.push(`<row r="${ri + 1}">${cells}</row>`);
  });
  const n = Math.max(1, ...rows.map(r => r.length));
  const w = Array.from({length:n}, (_, i) => widths[i] || Math.min(60, Math.max(10, ...rows.slice(0, 300).map(r => {
    const v = r[i]; return v && typeof v === 'object' ? 19 : String(v === undefined || v === null ? '' : v).split('\n')[0].length + 2;
  }))));
  const head = sheet.freeze === false ? '' :
    '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>';
  return '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
    '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">' +
    `<dimension ref="A1:${colName(n - 1)}${Math.max(1, rows.length)}"/>` + head +
    '<cols>' + w.map((x, i) => `<col min="${i + 1}" max="${i + 1}" width="${x}" customWidth="1"/>`).join('') + '</cols>' +
    '<sheetData>' + out.join('') + '</sheetData>' +
    (sheet.filter !== false && rows.length > 1 ? `<autoFilter ref="A1:${colName(n - 1)}${rows.length}"/>` : '') + '</worksheet>';
}
/* sheets: [{name, rows:[[header…], [cell…]…], widths?, wrapCols?, filter?, freeze?}] → a Blob. */
export async function buildXlsx(sheets){
  const map = new Map(), list = [];
  const strings = v => { let i = map.get(v); if(i === undefined){ i = list.length; map.set(v, i); list.push(v); } return i; };
  const xmls = sheets.map(s => sheetXml(s, strings));
  const ns = 'http://schemas.openxmlformats.org';
  const files = [
    {name:'[Content_Types].xml', data:'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
      `<Types xmlns="${ns}/package/2006/content-types">` +
      '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>' +
      '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>' +
      '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>' +
      '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>' +
      '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>' +
      xmls.map((_, i) => `<Override PartName="/xl/worksheets/sheet${i + 1}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>`).join('') +
      '</Types>'},
    {name:'_rels/.rels', data:'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
      `<Relationships xmlns="${ns}/package/2006/relationships">` +
      `<Relationship Id="rId1" Type="${ns}/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>` +
      `<Relationship Id="rId2" Type="${ns}/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/></Relationships>`},
    {name:'docProps/core.xml', data:'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
      `<cp:coreProperties xmlns:cp="${ns}/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" ` +
      'xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">' +
      '<dc:creator>era-reference-codes</dc:creator>' +
      `<dcterms:created xsi:type="dcterms:W3CDTF">${new Date().toISOString().slice(0, 19)}Z</dcterms:created></cp:coreProperties>`},
    {name:'xl/workbook.xml', data:'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
      `<workbook xmlns="${ns}/spreadsheetml/2006/main" xmlns:r="${ns}/officeDocument/2006/relationships"><sheets>` +
      sheets.map((s, i) => `<sheet name="${xesc(s.name.slice(0, 31))}" sheetId="${i + 1}" r:id="rId${i + 1}"/>`).join('') + '</sheets>' +
      (sheets.some(s => s.filter !== false && s.rows.length > 1) ? '<definedNames>' + sheets.map((s, i) => s.filter !== false && s.rows.length > 1
        ? `<definedName name="_xlnm._FilterDatabase" localSheetId="${i}" hidden="1">'${xesc(s.name.slice(0, 31))}'!$A$1:$${colName(Math.max(...s.rows.map(r => r.length)) - 1)}$${s.rows.length}</definedName>` : '').join('') + '</definedNames>' : '') +
      '</workbook>'},
    {name:'xl/_rels/workbook.xml.rels', data:'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
      `<Relationships xmlns="${ns}/package/2006/relationships">` +
      xmls.map((_, i) => `<Relationship Id="rId${i + 1}" Type="${ns}/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet${i + 1}.xml"/>`).join('') +
      `<Relationship Id="rId${xmls.length + 1}" Type="${ns}/officeDocument/2006/relationships/styles" Target="styles.xml"/>` +
      `<Relationship Id="rId${xmls.length + 2}" Type="${ns}/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/></Relationships>`},
    {name:'xl/styles.xml', data:'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
      `<styleSheet xmlns="${ns}/spreadsheetml/2006/main">` +
      '<numFmts count="2"><numFmt numFmtId="164" formatCode="yyyy-mm-dd hh:mm:ss"/><numFmt numFmtId="165" formatCode="yyyy-mm-dd"/></numFmts>' +
      '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font></fonts>' +
      '<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>' +
      '<fill><patternFill patternType="solid"><fgColor rgb="FF1F4E79"/><bgColor indexed="64"/></patternFill></fill></fills>' +
      '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>' +
      '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>' +
      '<cellXfs count="5"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>' +
      '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>' +
      '<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>' +
      '<xf numFmtId="165" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>' +
      '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment wrapText="1" vertical="top"/></xf></cellXfs>' +
      '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>'},
    ...xmls.map((x, i) => ({name:`xl/worksheets/sheet${i + 1}.xml`, data:x})),
  ];
  files.push({name:'xl/sharedStrings.xml', data:'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
    `<sst xmlns="${ns}/spreadsheetml/2006/main" count="${list.length}" uniqueCount="${list.length}">` +
    list.map(v => `<si><t xml:space="preserve">${xesc(v)}</t></si>`).join('') + '</sst>'});
  return zip(files);
}

/* ------------------------------------------------------------------ *
 * The workbooks
 * ------------------------------------------------------------------ */
const ddmmyyyy = d => String(d.getDate()).padStart(2, '0') + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + d.getFullYear();

/* Teleref's columns, in its order, so a sheet read by column keeps working; what OCR-KG does not hold
   (code details, e-mail, phone) stays empty and is said so on the About sheet. Then what OCR-KG adds. */
export const ORG_COLUMNS = ['Organisation Name', 'Organisation Acronym', 'Code', 'Second code', 'Code details', 'Allocation date',
  'Address', 'Zipcode', 'City', 'Country', 'Email', 'Phone', 'Website', 'Revoked Codes', 'Domains of Activity',
  'VAT number', 'Legal number', 'IRI'];
export function orgWorkbook(orgs, {roleLabel = id => id, countryLabel = c => c, fetched = new Date(), scope = 'every organisation code', queries = [], unlabelled = false} = {}){
  const sorted = orgs.slice().sort(byName);
  const rows = sorted.map(o => [o.name, o.acronym, o.code, o.secondCode, '', asDate(o.allocated), o.street, o.zip, o.city,
    o.country ? countryLabel(o.country) : '', '', '', o.website, o.revoked, o.roles.map(roleLabel).sort().join('\n'), o.vat, o.legal, o.iri]);
  const revoked = sorted.filter(o => o.revoked).map(o => [o.name, o.revoked, asDate(o.revokedAt)]);
  return [
    {name:ddmmyyyy(fetched) + '__OrganisationCodes', rows:[ORG_COLUMNS, ...rows], wrapCols:[14],
      widths:[44, 18, 9, 11, 14, 20, 36, 10, 18, 16, 10, 10, 30, 13, 36, 16, 16, 52]},
    {name:'RevokedCodes', rows:[['Organisation Name', 'Revoked Code', 'Revocation Date'], ...revoked], widths:[44, 14, 20]},
    aboutSheet([
      ['Contents', `${scope}: ${rows.length.toLocaleString('en-GB')} organisation codes, ${revoked.length.toLocaleString('en-GB')} revoked codes`],
      ['Source', 'ERA Organisation Codes Register, as the knowledge graph OCR-KG: ' + ENDPOINTS.ocr],
      ['Retrieved', fetched.toISOString().replace('T', ' ').slice(0, 19) + ' UTC'],
      ['Layout', 'The columns of the Reference Data Portal (teleref.era.europa.eu) workbook, in its order; VAT number, Legal number and IRI are added at the end.'],
      ['Code details, Email, Phone', 'Left empty: OCR-KG does not publish them.'],
      ['Allocation date', 'dcterms:issued of the organisation, in UTC.'],
      ['Revoked codes', 'OCR-KG keeps one revocation per organisation (its change activity), so an organisation that has had several shows only one.'],
      ['Domains of activity', unlabelled
        ? 'The organisation roles in OCR-KG, by their identifier (IM, RU-1, …): their labels could not be read when this file was made.'
        : 'The organisation roles in OCR-KG, with their English labels. Where OCR-KG gives a role two English labels (13 roles do), the portal\'s wording is used. Roles can still differ from the portal\'s.'],
      ['Website', 'As OCR-KG publishes it (normalised to a full URL).'],
      ...queries.map((q, i) => ['SPARQL ' + (i + 1), q]),
    ]),
  ];
}

/* Teleref's primary-location record, field by field; what RINF does not publish stays empty. */
export const PL_COLUMNS = ['Country', 'Primary Location Code', 'Start Validity', 'End Validity', 'Company Name', 'Location Name',
  'Location Name ASCII', 'NUTS Code', 'Container Handling Flag', 'Handover Point Flag', 'Freight Possible Flag',
  'Freight Start Validity', 'Freight End Validity', 'Passenger Possible Flag', 'Passenger Start Validity', 'Passenger End Validity',
  'Longitude', 'Latitude', 'FreeText', 'Add User', 'Add Date',
  'Company Code', 'Location Name Source', 'Operational Points (uopid)', 'Dataset', 'IRI'];
export function plWorkbook(pls, {orgName = () => '', countryLabel = c => c, fetched = new Date(), scope = 'search results', queries = []} = {}){
  const yn = v => v === true ? true : v === false ? false : '';
  const rows = pls.map(p => {
    const w = p.windows;
    return [p.countries.map(countryLabel).join('; '), p.code, w.length ? asDate(w[0].b) : '', w.length ? asDate(w[w.length - 1].e) : '',
      p.im.map(c => orgName(c) || c).join('; '), p.name, p.nameAscii, p.nuts.join('; '),
      yn(p.container), yn(p.handover), yn(p.freight), '', '', yn(p.passenger), '', '',
      p.lon, p.lat, '', '', '', p.im.join('; '), NAME_SOURCE[p.nameSource] || '', p.ops.map(o => o[0]).join('; '), p.graphs.join('; '), p.iris.join(' ')];
  });
  return [
    {name:'PrimaryLocations', rows:[PL_COLUMNS, ...rows],
      widths:[14, 12, 13, 13, 34, 32, 32, 11, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 10, 10, 10, 13, 26, 30, 10, 60]},
    aboutSheet([
      ['Contents', `${scope}: ${rows.length.toLocaleString('en-GB')} primary location codes`],
      ['Source', 'RINF, as the knowledge graph rinf-plus: ' + ENDPOINTS.rinf + '; company names from OCR-KG, joined on the organisation code.'],
      ['Retrieved', fetched.toISOString().replace('T', ' ').slice(0, 19) + ' UTC'],
      ['Layout', 'The fields of a primary location on the Reference Data Portal (teleref.era.europa.eu), in its order; Company Code, Operational Points, Dataset and IRI are added at the end.'],
      ['Not in RINF', 'Freight and Passenger start and end validity, FreeText, Add User and Add Date: left empty.'],
      ['Start and End Validity', 'The earliest beginning and the latest end among the code\'s validity windows in RINF; empty when undated or open.'],
      ['Location Name', 'era:primaryLocationName (English first); else the rdfs:label with the code taken out; else, for codes RINF names nowhere (most of DB InfraGO\'s), the name of an operational point that points to the code. Location Name Source says which.'],
      ['Location Name ASCII', 'Derived here from the name: accents dropped, special letters spelt out (ß → ss, Ł → L).'],
      ['Flags', 'TRUE or FALSE as RINF publishes them; empty when not published.'],
      ...queries.map((q, i) => ['SPARQL ' + (i + 1), q]),
    ]),
  ];
}
function aboutSheet(pairs){
  return {name:'About', rows:[['About this workbook', ''], ...pairs], widths:[26, 120], wrapCols:[1], filter:false, freeze:false};
}
