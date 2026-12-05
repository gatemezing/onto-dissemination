/* ------------------------------------------------------------------ *
 * Export: shared table shape
 * ------------------------------------------------------------------ */
function exportTable(){
  const r = lastRun;
  const multi = r.params.length > 1;
  const showLabel = r.rows.some(x => x.label) || r.params.some(e => e.k === 'O');
  const showType  = r.rows.some(x => x.datatype);
  const head = multi ? ['RINF index', 'Parameter', 'Value'] : ['Value'];
  if(showLabel) head.push('Label');
  if(showType)  head.push('Datatype');
  head.push('Resources');
  if(!r.breakdown) head.push('Share %');
  r.countries.forEach(c => head.push(BY_CODE[c].l));
  const body = sortedRows().map(x => {
    const row = multi ? [x.param.i[0] || '', x.param.l || x.param.n, x.value] : [x.value];
    if(showLabel) row.push(x.label || '');
    if(showType)  row.push(x.datatype || '');
    row.push(x.resources);
    if(!r.breakdown) row.push(+(x.resources / paramTotal(x.param) * 100).toFixed(3));
    // Blank, not 0, where the breakdown failed: 0 would claim "none here".
    r.countries.forEach(c => row.push(r.brkFailed.has(x.param.u) ? '' : (x.byCountry[c] || 0)));
    return row;
  });
  return {head, body};
}

function scopeLabel(){
  const r = lastRun;
  if(r.all) return 'All RINF countries (' + COUNTRIES.length + ')';
  const names = r.countries_.map(c => BY_CODE[c].l + ' (' + c + ')');
  return names.length + (names.length === 1 ? ' country: ' : ' countries: ') + names.join(', ');
}
/* Wording for the "nothing found" message, which reads "... in X RINF dataset". */
function r_scopeWord(){
  const n = chosen.size;
  if(isAll()) return 'any';
  if(n === 1) return chosenCountries()[0].l + '\u2019s';
  return 'the ' + n + ' selected countries\u2019';
}
function fileBase(){
  const r = lastRun;
  const sc = r.all ? 'ALL'
    : r.countries_.length <= 3 ? r.countries_.join('-')
    : r.countries_.length + 'countries';
  const what = r.params.length === 1
    ? (r.params[0].i[0] || 'noindex').replace(/[^0-9.]/g, '') + '_' + r.params[0].n
    : r.params.length + 'params';
  return ('RINF_' + what + '_' + sc + '_' + r.fetched.slice(0, 10)).replace(/[^A-Za-z0-9._-]/g, '_');
}
function download(blob, name){
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = name;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 4000);
}

/* ------------------------------------------------------------------ *
 * CSV (RFC 4180, UTF-8 BOM so Excel reads accents correctly)
 * ------------------------------------------------------------------ */
function csvCell(v){
  const s = v === null || v === undefined ? '' : String(v);
  return /[",\r\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
}
$('csvBtn').addEventListener('click', () => {
  if(!lastRun) return;
  const {head, body} = exportTable();
  const text = '﻿' + [head, ...body].map(r => r.map(csvCell).join(',')).join('\r\n') + '\r\n';
  download(new Blob([text], {type:'text/csv;charset=utf-8'}), fileBase() + '.csv');
});

/* ------------------------------------------------------------------ *
 * The two full-data sheets
 *
 * Both are the same rows seen two ways — long, one row per value, and wide,
 * one row per location with the parameters pivoted into columns — so they
 * share their location block, their value/label convention and their rule for
 * dropping a column nobody filled in. A parameter that hangs off an
 * operational point leaves Start OP and End OP empty on every row, and one that
 * hangs off a section of line leaves Operational point empty; carrying the
 * empty column into the download only invites the reader to wonder what went
 * missing.
 * ------------------------------------------------------------------ */

/* Where a value sits. Only the columns some row actually fills survive. */
function locationColumns(rows){
  const defs = [
    {h: 'Country',                  get: d => d.country ? BY_CODE[d.country].l : ''},
    {h: 'Start OP',                 get: d => d.start || ''},
    {h: 'End OP',                   get: d => d.end || ''},
    {h: 'Section length (m)',       get: d => d.length || ''},
    {h: 'Operational point',        get: d => d.op || ''},
  ];
  return defs.filter(c => rows.some(d => c.get(d) !== ''));
}

/* Keyed by (parameter, value): two parameters can share a value string while
   meaning entirely different things. */
const labelKey = (paramUri, value) => paramUri + '\u0000' + value;
function labelIndex(){
  return new Map(lastRun.rows.map(x => [labelKey(x.param.u, x.value), x.label || '']));
}
const shortValue = d => d.isUri ? localName(d.value) : d.value;

/* Long form: one row per value — the shape a database wants. */
function detailTable(){
  const r = lastRun;
  const multi = r.params.length > 1;
  const loc = locationColumns(r.detail);
  const labelOf = labelIndex();
  const labelled = r.detail.some(d => labelOf.get(labelKey(d.param.u, d.value)));
  const anyUri = r.detail.some(d => d.isUri);
  /* With one parameter the column is named after it, exactly as the wide sheet
     names its columns, so the sheet says what the value is without a constant
     column repeating it on every row. With several, the parameter varies per
     row and has to be a column of its own. */
  const vName = multi ? 'Value'
    : (r.params[0].i[0] || '—') + '  ' + (r.params[0].l || r.params[0].n);
  const head = (multi ? ['RINF index', 'Parameter'] : [])
    .concat(loc.map(c => c.h))
    .concat([vName])
    .concat(labelled ? [vName + ' — label'] : [])
    .concat(anyUri ? [vName + ' — URI'] : [])
    .concat(['Resource']);
  const body = r.detail.map(d => (multi ? [d.param.i[0] || '', d.param.l || d.param.n] : [])
    .concat(loc.map(c => c.get(d)))
    .concat([shortValue(d)])
    .concat(labelled ? [labelOf.get(labelKey(d.param.u, d.value)) || ''] : [])
    .concat(anyUri ? [d.isUri ? d.value : ''] : [])
    .concat([d.res]));
  return {head, body};
}

/* Wide form: one row per location, one column per parameter — the shape a
   railway engineer reads a route in, every parameter for a stretch of line
   side by side. A parameter carrying several values at one location has them
   joined with " | "; a parameter simply absent there is written "no data", so
   an empty cell never has to be interpreted. Each parameter contributes a
   value column and, where the ontology labels its values, a label column
   beside it under the same parameter name. */
function transposedTable(){
  const r = lastRun;
  const loc = locationColumns(r.detail);
  const labelOf = labelIndex();
  const rowsByKey = new Map();
  const key = d => [d.country || '', d.start || '', d.end || '', d.op || '', d.res || ''].join('\u0000');
  for(const d of r.detail){
    let row = rowsByKey.get(key(d));
    if(!row){ row = {d, vals: new Map(), labs: new Map()}; rowsByKey.set(key(d), row); }
    const u = d.param.u;
    if(!row.vals.has(u)){ row.vals.set(u, new Set()); row.labs.set(u, new Set()); }
    row.vals.get(u).add(shortValue(d));
    const lab = labelOf.get(labelKey(u, d.value));
    if(lab) row.labs.get(u).add(lab);
  }
  const all = [...rowsByKey.values()];
  /* A label column only where that parameter's values actually carry labels. */
  const cols = [];
  r.params.forEach(e => {
    const name = (e.i[0] || '—') + '  ' + (e.l || e.n);
    cols.push({h: name, get: x => {
      const v = x.vals.get(e.u);
      return v && v.size ? [...v].sort().join(' | ') : 'no data';
    }});
    if(all.some(x => (x.labs.get(e.u) || new Set()).size)){
      cols.push({h: name + ' — label', get: x => {
        const l = x.labs.get(e.u);
        if(l && l.size) return [...l].sort().join(' | ');
        return x.vals.get(e.u) ? '' : 'no data';
      }});
    }
  });
  const head = loc.map(c => c.h).concat(cols.map(c => c.h)).concat(['Resource']);
  const body = all
    .sort((a, b) => (a.d.country || '').localeCompare(b.d.country || '') ||
      (a.d.start || '').localeCompare(b.d.start || '', 'en', {numeric: true}) ||
      (a.d.end || '').localeCompare(b.d.end || '', 'en', {numeric: true}) ||
      (a.d.op || '').localeCompare(b.d.op || '', 'en', {numeric: true}))
    .map(x => loc.map(c => c.get(x.d)).concat(cols.map(c => c.get(x))).concat([x.d.res]));
  return {head, body, locations: body.length};
}

$('detailCsvBtn').addEventListener('click', () => {
  if(!lastRun || !lastRun.detail.length) return;
  const {head, body} = transposedTable();
  const text = '\ufeff' + [head, ...body].map(r => r.map(csvCell).join(',')).join('\r\n') + '\r\n';
  download(new Blob([text], {type:'text/csv;charset=utf-8'}), fileBase() + '_by-location.csv');
});


