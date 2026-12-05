/* ------------------------------------------------------------------ *
 * Results table
 * ------------------------------------------------------------------ */
const TABLE_LIMIT = 300;
const breakdownTotal = r => r.rows.reduce((s, x) => s + Object.values(x.byCountry).reduce((a, b) => a + b, 0), 0);

const paramOrder = r => lastRun.params.indexOf(r.param);
/* A share is only meaningful against its own parameter's total — summing
   across different parameters would divide by an unrelated denominator. */
function paramTotal(param){
  return lastRun.rows.reduce((s, x) => x.param === param ? s + x.resources : s, 0) || 1;
}
function sortedRows(){
  const {key, dir} = sortState;
  const rows = lastRun.rows.slice();
  // Rows from different parameters never interleave: sort inside each
  // parameter, keeping the order they were picked in.
  if(lastRun.params.length > 1 && sortState.key !== 'param'){
    rows.sort((a, b) => paramOrder(a) - paramOrder(b));
    const groups = new Map();
    rows.forEach(r => { (groups.get(r.param) || groups.set(r.param, []).get(r.param)).push(r); });
    return [...groups.values()].flatMap(g => sortGroup(g, key, dir));
  }
  return sortGroup(rows, key, dir);
}
function sortGroup(rows, key, dir){
  rows.sort((a, b) => {
    let x, y;
    if(key === 'param'){ x = paramOrder(a); y = paramOrder(b); }
    else if(key === 'resources'){ x = a.resources; y = b.resources; }
    else if(key === 'value'){ x = a.value; y = b.value; }
    else if(key === 'label'){ x = a.label || ''; y = b.label || ''; }
    else { x = a.byCountry[key] || 0; y = b.byCountry[key] || 0; }
    if(typeof x === 'string') return dir * x.localeCompare(y, 'en', {numeric:true});
    return dir * (x - y);
  });
  return rows;
}

/* Two different concept URIs can share a local name — Croatia publishes
   op-types/OperationalPointTypes/70 where everyone else publishes
   op-types/70. Showing just "70" for both would make two genuinely
   different values look identical, so widen the display to the shortest
   trailing path that is unique across this result. */
function displayValues(rows){
  const uris = rows.filter(x => x.isUri);
  for(let depth = 1; depth <= 4; depth++){
    const seen = new Map();
    uris.forEach(x => {
      const short = x.value.split('/').slice(-depth).join('/');
      seen.set(short, (seen.get(short) || 0) + 1);
    });
    const unique = uris.every(x => seen.get(x.value.split('/').slice(-depth).join('/')) === 1);
    if(unique || depth === 4){
      uris.forEach(x => { x.display = x.value.split('/').slice(-depth).join('/'); });
      return;
    }
  }
}

/* One chip per selected parameter saying, in words, whether it returned data
   and where it did not. An empty result and a failed query look identical in a
   blank table, and telling them apart is the difference between "this country
   does not publish it" and "something went wrong". */
function renderCoverage(){
  const r = lastRun;
  const name = cc => (BY_CODE[cc] && BY_CODE[cc].l) || cc;
  const list = codes => codes.length > 4
    ? codes.slice(0, 4).map(name).join(', ') + ' and ' + (codes.length - 4) + ' more'
    : codes.map(name).join(', ');
  $('coverStrip').innerHTML = r.perParam.map(x => {
    const ix = x.param.i[0] || '—';
    if(x.failed){
      return `<span class="cov err" title="${esc(x.failed.message + ' — ' + x.failed.detail)}">` +
        `<span class="ix">${esc(ix)}</span><span>${esc(x.param.l || x.param.n)}</span>` +
        `<span class="n">query failed</span><span class="where">${esc(x.failed.title)}</span></span>`;
    }
    if(!x.values){
      return `<span class="cov none" title="The query ran and returned zero rows — this is data coverage, not an error">` +
        `<span class="ix">${esc(ix)}</span><span>${esc(x.param.l || x.param.n)}</span>` +
        `<span class="n">no data</span><span class="where">in ${esc(list(r.countries_))}</span></span>`;
    }
    const gap = x.perCountryKnown && x.empty.length
      ? `<span class="where">· none in ${esc(list(x.empty))}</span>` : '';
    return `<span class="cov has"><span class="ix">${esc(ix)}</span>` +
      `<span>${esc(x.param.l || x.param.n)}</span>` +
      `<span class="n">${fmt(x.values)} value${x.values === 1 ? '' : 's'}</span>${gap}</span>`;
  }).join('');
  $('coverStrip').hidden = !r.perParam.length;
}

function renderResults(){
  const r = lastRun;
  renderCoverage();
  displayValues(r.rows);
  const total = r.rows.reduce((s, x) => s + x.resources, 0);
  $('statValues').textContent    = fmt(r.rows.length) + (r.capped ? '+' : '');
  $('statValuesLabel').textContent = r.params.length > 1
    ? 'Rows · ' + r.params.length + ' parameters' : 'Distinct values';
  $('statResources').textContent = compact(total);
  $('statResources').parentElement.title =
    'Sum of the per-value resource counts. A resource that carries two different values for this parameter is counted under each.';
  $('statScope').textContent     = r.all ? COUNTRIES.length + ' countries'
    : r.countries_.length === 1 ? r.countries_[0]
    : r.countries_.length + ' countries';
  $('statTime').textContent      = r.elapsed.toFixed(1) + 's';

  const multi = r.params.length > 1;
  const showLabel = r.rows.some(x => x.label) || r.params.some(e => e.k === 'O');
  const showType  = r.rows.some(x => x.datatype);
  const cols = [];
  if(multi) cols.push({k:'param', t:'Parameter'});
  cols.push({k:'value', t:'Value'});
  if(showLabel) cols.push({k:'label', t:'Label'});
  if(showType)  cols.push({k:'datatype', t:'Type', plain:true});
  cols.push({k:'resources', t:'Resources', num:true});
  if(!r.breakdown) cols.push({k:'share', t:'Share', plain:true});
  r.countries.forEach(c => cols.push({k:c, t:BY_CODE[c].c, num:true, title:BY_CODE[c].l}));

  const thead = cols.map(c => {
    const sortable = !c.plain;
    const arrow = sortState.key === c.k ? '<span class="arrow">' + (sortState.dir < 0 ? '▼' : '▲') + '</span>' : '';
    return '<th' + (sortable ? ' data-k="' + esc(c.k) + '" tabindex="0"' : '') +
      (c.title ? ' title="' + esc(c.title) + '"' : '') + '>' + esc(c.t) + arrow + '</th>';
  }).join('');
  $('resultTable').querySelector('thead').innerHTML = '<tr>' + thead + '</tr>';

  const rows = sortedRows();
  // Not Math.max(...rows): "every parameter" for Germany is 244,019 rows,
  // past the engine's argument limit, and the RangeError surfaced as a CORS
  // diagnosis.
  const max = rows.reduce((m, x) => Math.max(m, x.resources), 1);
  const body = rows.slice(0, TABLE_LIMIT).map(x => {
    const cells = cols.map(c => {
      if(c.k === 'param'){
        return '<td class="lbl" title="' + esc(x.param.u) + '">' +
          '<span style="color:var(--teal);font-family:\'SF Mono\',Consolas,monospace;font-size:11px">' +
          esc(x.param.i[0] || '') + '</span> ' + esc(x.param.l || x.param.n) + '</td>';
      }
      if(c.k === 'value'){
        const short = x.isUri ? (x.display || localName(x.value)) : x.value;
        return '<td class="val" title="' + esc(x.value) + '">' + esc(short) + '</td>';
      }
      if(c.k === 'label')    return '<td class="lbl" title="' + esc(x.label) + '">' + esc(x.label || '—') + '</td>';
      if(c.k === 'datatype') return '<td>' + esc(x.datatype || '—') + '</td>';
      if(c.k === 'resources')return '<td class="num">' + fmt(x.resources) + '</td>';
      if(c.k === 'share'){
        const pct = x.resources / paramTotal(x.param) * 100;
        return '<td class="num" title="' + pct.toFixed(2) + '%">' +
          '<span class="bar" style="width:' + Math.max(2, x.resources / max * 46).toFixed(1) + 'px"></span> ' +
          pct.toFixed(pct < 1 ? 2 : 1) + '%</td>';
      }
      if(r.brkFailed.has(x.param.u))
        return '<td class="num" title="unknown — the per-country breakdown query for this parameter failed">?</td>';
      const v = x.byCountry[c.k];
      return v ? '<td class="num">' + fmt(v) + '</td>'
        : '<td class="num" title="no data — this country publishes no resource with this value">' +
          '<span style="opacity:.28">·</span></td>';
    }).join('');
    return '<tr>' + cells + '</tr>';
  }).join('');
  /* Parameters that returned nothing are shown as rows rather than omitted,
     so an empty result is visible in the table itself and not inferred from
     the absence of one. */
  const nameOf = cc => (BY_CODE[cc] && BY_CODE[cc].l) || cc;
  const failedRows = r.perParam.filter(x => x.failed).map(x =>
    '<tr class="noData"><td class="lbl" title="' + esc(x.param.u) + '">' +
    '<span style="font-family:\'SF Mono\',Consolas,monospace;font-size:11px">' +
    esc(x.param.i[0] || '') + '</span> ' + esc(x.param.l || x.param.n) + '</td>' +
    '<td colspan="' + (cols.length - 1) + '" style="color:var(--danger)" title="' + esc(x.failed.detail) + '">' +
    'query failed — ' + esc(x.failed.title) + '. Nothing came back, which is not the same as no data; ' +
    'use “Try again” above.</td></tr>').join('');
  const noDataRows = failedRows + r.perParam.filter(x => !x.values && !x.failed).map(x =>
    '<tr class="noData"><td class="lbl" title="' + esc(x.param.u) + '">' +
    '<span style="font-family:\'SF Mono\',Consolas,monospace;font-size:11px">' +
    esc(x.param.i[0] || '') + '</span> ' + esc(x.param.l || x.param.n) + '</td>' +
    '<td colspan="' + (cols.length - 1) + '">no data — the query ran and returned zero rows for ' +
    esc(r.countries_.map(nameOf).join(', ')) + '</td></tr>').join('');
  $('resultTable').querySelector('tbody').innerHTML = (body + noDataRows) ||
    '<tr><td colspan="' + cols.length + '" style="padding:22px;text-align:center;color:var(--muted)">' +
    'No data — the query ran without error and returned zero rows in this scope.</td></tr>';

  $('moreNote').textContent = rows.length > TABLE_LIMIT
    ? 'Showing the first ' + TABLE_LIMIT + ' of ' + fmt(rows.length) + ' rows — the download contains all of them.'
    : '';

  /* A handful of resources — border stations, mostly — sit in two countries'
     registers at once. The country columns credit each register, so they can
     sum to more than the de-duplicated total. Say so instead of hiding it. */
  const overlap = r.breakdown ? breakdownTotal(r) - total : 0;
  $('overlapNote').textContent = overlap > 0
    ? 'The country columns sum to ' + fmt(breakdownTotal(r)) + ', which is ' + fmt(overlap) +
      ' more than the ' + fmt(total) + ' above: that many resources are registered by two countries at once ' +
      '(cross-border objects), and each register is credited in its own column.'
    : '';
  if(r.hasDetail){
    const located = r.detail.filter(d => d.start || d.end || d.op).length;
    const pct = r.detail.length ? Math.round(located / r.detail.length * 100) : 0;
    $('detailNote').textContent = 'Full data: ' + fmt(r.detail.length) + ' row' +
      (r.detail.length === 1 ? '' : 's') + ', ' + pct + '% carrying a start/end operational point' +
      (r.detailCapped
        ? ' — ' + r.cappedCountries.length + ' of the ' + r.countries_.length +
          ' countries filled their ' + fmt(r.detailShare) + '-row share (' +
          r.cappedCountries.map(c => BY_CODE[c].l).slice(0, 4).join(', ') +
          (r.cappedCountries.length > 4 ? ' +' + (r.cappedCountries.length - 4) + ' more' : '') +
          '), so those are partial. Select fewer countries for a bigger share each.'
        : ' — complete, nothing was truncated.') +
      (r.detailFailed.length
        ? ' The full-data query failed for ' + r.detailFailed.map(e => e.l || e.n).slice(0, 3).join(', ') +
          (r.detailFailed.length > 3 ? ' +' + (r.detailFailed.length - 3) + ' more' : '') +
          ', so those have no rows here.'
        : '');
  } else {
    $('detailNote').textContent = r.detailFailed.length
      ? 'The full-data query failed for every parameter, so there is no full-data sheet for this run.' : '';
  }
  $('detailCsvBtn').hidden = !(r.hasDetail && r.detail.length);

  $('sparqlOut').textContent = r.query;
  $('csvBtn').disabled = $('xlsBtn').disabled = !rows.length;
  $('resultPanel').hidden = false;
}

$('resultTable').addEventListener('click', ev => {
  const th = ev.target.closest('th[data-k]');
  if(!th) return;
  const k = th.dataset.k;
  sortState = {key:k, dir: sortState.key === k ? -sortState.dir : (k === 'value' || k === 'label' ? 1 : -1)};
  renderResults();
});
$('resultTable').addEventListener('keydown', ev => {
  if((ev.key === 'Enter' || ev.key === ' ') && ev.target.matches('th[data-k]')){ ev.preventDefault(); ev.target.click(); }
});

