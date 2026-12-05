/* ------------------------------------------------------------------ *
 * Network map
 *
 * Sections of line now carry their own geometry almost everywhere too (not
 * just Croatia, as when this map was first built) — every operational point
 * still does as well, through era:netReference/geo:hasGeometry — but this map
 * draws a section as the chord between the two points it runs between
 * regardless, a simplification carried over from before section geometry was
 * widely published rather than a limit of today's data. That is a
 * topological map, not an alignment: it shows what connects to what and what
 * each stretch is worth on the chosen parameter(s), and it must not be read
 * as the route on the ground. The panel says so in as many words.
 *
 * Drawn with Leaflet over a plain Esri basemap, with the OpenRailwayMap
 * "standard" layer available as an off-by-default overlay for real track,
 * station and line-number context — off by default so its own colours never
 * compete with the parameter colours this map exists to show. That trades
 * away this tool's usual offline, no-third-party property for this one panel
 * only — every other query in the tool still runs against
 * graph.data.era.europa.eu alone.
 *
 * One parameter picked colours by that parameter's distinct values, exactly
 * as before. Several parameters picked colours by parameter instead — one
 * flat colour per parameter, since mixing two unrelated value domains (a
 * gauge in mm, a speed in km/h) into one legend would not mean anything.
 * Each country's sections are fetched once and each parameter's values in a
 * query of their own (see buildMapTopologyQuery), so five parameters cost one
 * topology query per country plus five small ones, run in parallel.
 * ------------------------------------------------------------------ */
const MAP_LIMIT = 30000;     // per country — see buildMapTopologyQuery
const MAP_SEP = '|~|';
/* No green or teal: green land cover used to be part of the default base
   tiles (and still appears if the OpenRailwayMap overlay is turned on), so a
   green segment could all but disappear. Eight hues chosen to stay mutually
   distinct and to read clearly over a light basemap instead. */
const MAP_PALETTE = ['#2a78d6','#e34948','#eb6834','#4a3aa7',
                     '#e87ba4','#eda100','#1c3f6e','#7a4419'];
const MAP_NONE = '#b7bcc4';     // segment carries no value for this parameter
const MAP_OTHER = '#5f6672';    // segment's value didn't make the legend's top slots
const OSM_ATTRIB = 'Base map: © <a href="https://www.esri.com" target="_blank" rel="noopener">Esri</a>, HERE, Garmin, © ' +
  '<a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors';
const ORM_ATTRIB = 'Railway style: <a href="https://creativecommons.org/licenses/by-sa/2.0/" ' +
  'target="_blank" rel="noopener">CC-BY-SA 2.0</a> <a href="https://www.openrailwaymap.org/" target="_blank" ' +
  'rel="noopener">OpenRailwayMap</a>';

let mapData = null;          // {mode: 'single'|'multi', segs, …} — see drawNetwork()
let mapOff  = new Set();     // single mode only: values switched off in the legend
let mapParamOff = new Set(); // indices into lastRun.params currently excluded from the map
let leafletMap = null, orwLayer = null, segLayer = null;

/* The first coordinate pair in the WKT: the point itself for a POINT, which
   the topology query picks whenever the place has one, else the first vertex
   of whatever it has — 102 Norwegian sections end at a point published only
   as a GEOMETRYCOLLECTION of LINESTRINGs, and this map draws chords anyway.
   Signed coordinates are valid WKT and some publishers write them: Czechia
   and Lithuania give every point as `POINT (+14.3659840 49.1908230)`, which a
   pattern without "+" rejected, so neither country was ever drawn. */
function parsePoint(w){
  const m = /\(\s*([-+\d.eE]+)\s+([-+\d.eE]+)/.exec(w || '');
  if(!m) return null;
  const lon = +m[1], lat = +m[2];
  return (isFinite(lon) && isFinite(lat)) ? [lat, lon] : null; // Leaflet order: [lat, lng]
}

/* The map is fetched in two phases, per country (era-graph skill, Rule 4):
   the sections with their end positions once, then one small query per
   parameter for the values, joined here on the section URI.

   Per country, because one LIMIT over the whole scope dropped whole
   countries: an all-country map filled its 30,000 rows partway through
   Germany, and the 17 countries after it in the list came back with no
   section at all — read as "Italy publishes nothing". Each country now has
   the whole cap to itself (the largest, France, has 13,515 sections).

   Values apart from the topology, because one query carrying every
   parameter as its own OPTIONAL multiplied a section's rows by each
   parameter's tracks × values: Austria (~4.6 tracks a section) took 84 s for
   three parameters. Separately, each costs what that one parameter costs
   and they run in parallel: five parameters for Germany went from 50 s in
   one query to 2.5 s + 20.8 s (the slowest, era:gradientProfile).

   Grouped by section, with one geometry per end picked deterministically.
   Grouping by the two end positions instead drew a section once per
   geometry its points carry (Norway: 708 sections as 4,760 segments) and
   merged distinct sections that share both ends (736 in Germany).

   Tracks are reached by `era:isPartOf|^era:hasPart`: Austria, Croatia,
   Lithuania and Luxembourg publish only era:hasPart, so an isPartOf-only join
   drew every Austrian section grey (0 of 1,376 with a speed; 1,435 of 1,493
   now). Per country and per parameter, the either-way path costs nothing
   noticeable (DEU 5.4 s vs 4.7 s, FRA 3.9 s vs 4.0 s). Sections not yet in
   force are left out, as in the table (see inForce); their tracks follow
   their window. */
const MAP_PREFIXES = ['PREFIX era: <http://data.europa.eu/949/>',
                      'PREFIX geo: <http://www.opengis.net/ont/geosparql#>', ...VALIDITY_PREFIXES];
const mapGraphs = cc => BY_CODE[cc].g.map(g => '<' + GRAPH_URI(g) + '>').join(' ');

function buildMapTopologyQuery(cc, day){
  /* A point can carry several geometries (up to 24 in Norway, 627 of them
     GEOMETRYCOLLECTIONs of LINESTRINGs). Take the smallest POINT, so the pick
     is deterministic and a line never wins over a point that exists. */
  const pick = w => 'MIN(IF(STRSTARTS(STR(?' + w + '), "POINT"), STR(?' + w + '), CONCAT("~", STR(?' + w + '))))';
  return [...MAP_PREFIXES,
    'SELECT ?sol (' + pick('wa') + ' AS ?a) (' + pick('wb') + ' AS ?b) (SAMPLE(?st) AS ?startName) (SAMPLE(?en) AS ?endName)',
    'WHERE {',
    '  VALUES ?g { ' + mapGraphs(cc) + ' }',
    '  GRAPH ?g {',
    '    ?sol a era:SectionOfLine ; era:opStart ?o1 ; era:opEnd ?o2 .',
    '    ?o1 era:netReference/geo:hasGeometry/geo:asWKT ?wa ; era:opName ?st .',
    '    ?o2 era:netReference/geo:hasGeometry/geo:asWKT ?wb ; era:opName ?en .',
    '    ' + inForce('sol', day),
    '  }',
    '}',
    'GROUP BY ?sol',
    'LIMIT ' + MAP_LIMIT].join('\n');
}

function buildMapValueQuery(e, cc, day){
  const propUri = safeUri(e.u);
  // The value may sit on the section itself or on one of its tracks.
  const branches = ['{ ?sol <' + propUri + '> ?v }',
    '{ ?trk era:isPartOf|^era:hasPart ?sol . ?trk <' + propUri + '> ?v }'];
  // Some parameters (the catalogue's "via:" shape — e.g. era:umax2, which
  // actually sits on the track's era:ContactLineSystem, not the track
  // itself) live one hop further out on a sub-object. Without this branch
  // the map found geometry for every section but a value for none of them:
  // the track never carries the value directly.
  if(viaHop(e))
    branches.push('{ ?trkv era:isPartOf|^era:hasPart ?sol . ?trkv <' + viaHop(e) + '> ?sub . ?sub <' + propUri + '> ?v }');
  return [...MAP_PREFIXES,
    'SELECT ?sol (GROUP_CONCAT(DISTINCT ?v; separator="' + MAP_SEP + '") AS ?value)',
    'WHERE {',
    '  VALUES ?g { ' + mapGraphs(cc) + ' }',
    '  GRAPH ?g {',
    '    ?sol a era:SectionOfLine .',
    '    ' + inForce('sol', day),
    '    ' + branches.join('\n    UNION '),
    '  }',
    '}',
    'GROUP BY ?sol',
    'LIMIT ' + MAP_LIMIT].join('\n');
}

/* Keep at least one entry in `universe` switched on; returns false (no
   change made) if the toggle would empty it. Shared by the pre-draw picker
   and the post-draw multi-parameter legend, since both are "which of these
   parameters is visible" toggles over the same mapParamOff set. */
function tryToggleParam(i, universe){
  if(mapParamOff.has(i)){ mapParamOff.delete(i); return true; }
  if(universe.filter(x => !mapParamOff.has(x)).length <= 1) return false;
  mapParamOff.add(i);
  return true;
}

function renderMapParamPicks(){
  $('mapParamPicks').innerHTML = lastRun.params.map((e, i) =>
    '<span class="lg' + (mapParamOff.has(i) ? ' off' : '') + '" data-pi="' + i + '">' +
    '<span class="sw" style="background:' + MAP_PALETTE[i % MAP_PALETTE.length] + '"></span>' +
    '<span>' + esc(e.i[0] || '—') + ' — ' + esc(e.l || e.n) + '</span></span>').join('');
}

$('mapParamPicks').addEventListener('click', ev => {
  const el = ev.target.closest('.lg');
  if(!el) return;
  if(!tryToggleParam(+el.dataset.pi, lastRun.params.map((_, i) => i))){
    $('mapStatus').textContent = 'At least one parameter must stay selected.';
    return;
  }
  renderMapParamPicks();
});

/* The map belongs to the run it was drawn from: mapData's parameter indices
   point into that run's parameter list. It used to outlive the run — change
   the parameter and run again, and the old map and legend stayed on screen;
   a click on that legend then read a parameter index the new run doesn't
   have, threw, and left the only parameter switched off, after which "Draw
   map" silently did nothing until the page was reloaded. Now the map panel
   is hidden whenever the results are (a parameter, scope or run change), the
   old map is cleared when a new run lands, and a map that was on screen is
   redrawn for the new run, so it follows the parameter. */
let mapDrawSeq = 0;          // the latest drawNetwork() call; older ones discard their answer
function hideRunPanels(){
  $('resultPanel').hidden = true;
  $('mapPanel').hidden = true;
}
function resetMap(){
  mapDrawSeq++;              // a draw still in flight belongs to the old run
  mapData = null;
  mapOff = new Set();
  if(segLayer) segLayer.clearLayers();
  $('mapWrap').hidden = true; $('mapLegend').hidden = true;
  $('mapReset').hidden = true; $('mapPopBtn').hidden = true;
  $('mapNote').innerHTML = '';
  $('mapStatus').className = 'moreNote';
  $('mapBtn').disabled = false;
}

function mapParamOptions(){
  const redraw = !!mapData;  // a map was on screen: keep it in step with the new run
  resetMap();
  mapParamOff = new Set(lastRun.params.map((_, i) => i).slice(1)); // default: just the first
  renderMapParamPicks();
  $('mapPanel').hidden = false;
  $('mapStatus').textContent = lastRun.params.length > 1
    ? 'Pick one or more parameters above, then draw. One parameter shows its values; several show one colour ' +
      'each instead.'
    : 'Draws every section of line in scope, coloured by the value it carries for the chosen parameter.';
  if(redraw) drawNetwork();
}

/* One Leaflet map, created once and reused across redraws. */
function ensureMap(){
  if(leafletMap) return leafletMap;
  leafletMap = L.map('mapCanvas', {preferCanvas: true, minZoom: 3, maxZoom: 19, worldCopyJump: false});
  // Plain Esri basemap rather than tile.openstreetmap.org: that server actively
  // 403-blocks apps it decides aren't following its usage policy (osm.wiki/Blocked),
  // and a bare light basemap also keeps the parameter colours legible. Esri's tile
  // scheme is z/y/x, the reverse of the standard z/x/y order used below.
  L.tileLayer('https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}',
    {maxZoom: 19, attribution: OSM_ATTRIB})
    .addTo(leafletMap);
  orwLayer = L.tileLayer('https://tiles.openrailwaymap.org/standard/{z}/{x}/{y}.png',
    {maxZoom: 19, opacity: 0.85, attribution: ORM_ATTRIB});
  if($('mapBase').checked) orwLayer.addTo(leafletMap);
  L.control.scale({metric: true, imperial: false}).addTo(leafletMap);
  segLayer = L.layerGroup().addTo(leafletMap);
  return leafletMap;
}

const segColour = x => x.v === null ? MAP_NONE : (mapData.colour.get(x.v) || MAP_OTHER);

function fitToSegments(){
  const pts = mapData.segs.flatMap(s => [s.A, s.B]);
  leafletMap.fitBounds(L.latLngBounds(pts), {padding: [24, 24]});
}

/* Every value a section carries, across every currently-visible parameter —
   used for the multi-parameter tooltip so hovering a section shows the full
   picture even where colours overlap. */
function multiTooltipHTML(s){
  const cc = BY_CODE[s.cc] ? BY_CODE[s.cc].l : s.cc;
  const rows = mapData.origIndex.filter(oi => !mapParamOff.has(oi)).map(oi => {
    const e = mapData.params[oi], v = s.vals.get(oi);
    const nm = esc((e.i[0] || '—') + ' ' + (e.l || e.n));
    return v === undefined
      ? '<span style="color:#7a8394">○ ' + nm + ': no data</span>'
      : '<span style="color:' + mapData.colour.get(oi) + '">●</span> ' + nm + ': ' + esc(v);
  });
  return '<b>' + esc(s.s || '?') + ' → ' + esc(s.t || '?') + '</b><br>' + esc(cc) + '<br>' + rows.join('<br>');
}

function renderSegments(){
  segLayer.clearLayers();
  if(mapData.mode === 'single'){
    /* Unvalued track first, coloured track over it, so colour is never buried. */
    for(const isNone of [true, false]){
      for(const s of mapData.segs){
        if((s.v === null) !== isNone) continue;
        if(mapOff.has(s.v)) continue;
        const line = L.polyline([s.A, s.B], {
          color: segColour(s), weight: isNone ? 1.6 : 2.8, opacity: isNone ? 0.55 : 0.95
        }).addTo(segLayer);
        const cc = BY_CODE[s.cc] ? BY_CODE[s.cc].l : s.cc;
        line.bindTooltip('<b>' + esc(s.s || '?') + ' → ' + esc(s.t || '?') + '</b><br>' + esc(cc) + '<br>' +
          (isNone ? '<span style="color:#7a8394">no data for this parameter</span>' : esc(s.v)),
          {className: 'eraTip', sticky: true});
      }
    }
  } else {
    /* Every section in scope, faint, so the full network gives context even
       where none of the visible parameters cover it. */
    for(const s of mapData.segs){
      L.polyline([s.A, s.B], {color: MAP_NONE, weight: 1.4, opacity: 0.45})
        .bindTooltip(multiTooltipHTML(s), {className: 'eraTip', sticky: true})
        .addTo(segLayer);
    }
    /* Then one coloured pass per visible parameter. Where a section carries
       more than one, whichever is drawn last wins the pixels — the tooltip
       is how you see the rest. */
    for(const oi of mapData.origIndex){
      if(mapParamOff.has(oi)) continue;
      const color = mapData.colour.get(oi);
      for(const s of mapData.segs){
        if(!s.vals.has(oi)) continue;
        L.polyline([s.A, s.B], {color, weight: 2.6, opacity: 0.9})
          .bindTooltip(multiTooltipHTML(s), {className: 'eraTip', sticky: true})
          .addTo(segLayer);
      }
    }
  }
}

/* Nothing drawable came back. Only "no data" when every country answered. */
function showNoSegments(failedCc){
  mapData = null;
  $('mapWrap').hidden = true; $('mapLegend').hidden = true;
  $('mapReset').hidden = true; $('mapPopBtn').hidden = true;
  const name = cc => (BY_CODE[cc] && BY_CODE[cc].l) || cc;
  $('mapStatus').className = failedCc.length ? 'moreNote err' : 'moreNote';
  $('mapStatus').textContent = failedCc.length
    ? 'Nothing to draw from the countries that answered, and no answer for ' +
      failedCc.map(x => name(x.cc)).join(', ') + ' — so this is not the same as no data.'
    : 'No data — the query ran without error, but no section of line in this ' +
      'scope has both of its operational points positioned.';
  if(failedCc.length) appendRetry($('mapStatus'), drawNetwork);
}

async function drawNetwork(){
  if(!lastRun) return;
  const run = lastRun, token = ++mapDrawSeq;
  const stale = () => token !== mapDrawSeq;   // a newer draw or run took over
  const picks = run.params.map((e, i) => ({e, i})).filter(p => !mapParamOff.has(p.i));
  if(!picks.length){
    $('mapStatus').className = 'moreNote';
    $('mapStatus').textContent = 'Pick at least one parameter above, then draw.';
    return;
  }
  $('mapBtn').disabled = true;
  // The run's own scope and day, not whatever is ticked now: the map has to
  // show the same thing as the table it sits under.
  const scope = run.countries_, day = run.validOn;
  const what = picks.length > 1 ? picks.length + ' networks' : 'the network';
  $('mapStatus').className = 'moreNote';
  $('mapStatus').textContent = 'Fetching ' + what + '…';
  const t0 = performance.now();
  try{
    const params = picks.map(p => p.e);
    // One topology query per country and one value query per country and
    // parameter, all through the same six-wide pool.
    const results = scope.map(cc => ({cc, rows: null, vals: params.map(() => null), err: null}));
    const tasks = [];
    results.forEach(x => {
      tasks.push(async () => {
        try{ x.rows = await sparql(buildMapTopologyQuery(x.cc, day)); } catch(err){ x.err = x.err || err; }
      });
      params.forEach((e, qi) => tasks.push(async () => {
        try{ x.vals[qi] = new Map((await sparql(buildMapValueQuery(e, x.cc, day))).map(b => [b.sol.value, b.value])); }
        catch(err){ x.err = x.err || err; }
      }));
    });
    await pooled(tasks, 6, (d, t) => {
      if(!stale()) $('mapStatus').textContent = 'Fetching ' + what + ' — ' + d + ' of ' + t + ' queries…';
    });
    if(stale()) return;
    /* A country with any query unanswered is left off the map and named: drawn
       with a missing value query, its sections would read "no data". */
    const failedCc = results.filter(x => x.err);
    if(failedCc.length === results.length) throw failedCc[0].err;
    for(const x of failedCc) x.diag = await describeFetchError(x.err, META.endpoint);
    if(stale()) return;
    const cappedCc = results.filter(x => !x.err && x.rows.length >= MAP_LIMIT).map(x => x.cc);
    const rows = results.filter(x => !x.err).flatMap(x => x.rows.map(b => {
      const row = Object.assign(b, {country: {value: x.cc}});
      x.vals.forEach((m, qi) => { const v = m.get(b.sol.value); if(v) row['value' + qi] = v; });
      return row;
    }));
    const elapsed = (performance.now() - t0) / 1000;

    if(picks.length === 1){
      const e = picks[0].e;
      const label = new Map();
      run.rows.filter(x => x.param === e && x.label).forEach(x => label.set(x.value, x.label));
      const segs = [];
      for(const b of rows){
        const A = parsePoint(b.a.value), B = parsePoint(b.b.value);
        if(!A || !B) continue;
        const raw = (b.value0 && b.value0.value) ? b.value0.value.split(MAP_SEP).filter(Boolean) : [];
        /* Reuse the labels the extraction already resolved, so the legend reads
           "1435 mm" rather than the concept's local name "30". */
        const vals = raw.map(v => label.get(v) || (/^https?:/.test(v) ? localName(v) : v));
        segs.push({A, B, cc: b.country.value,
                   s: b.startName ? b.startName.value : '',
                   t: b.endName ? b.endName.value : '',
                   v: vals.length ? [...new Set(vals)].sort().join(' | ') : null});
      }
      if(!segs.length){ showNoSegments(failedCc); return; }
      /* Rank values by how much network carries them, so the legend is ordered
         by what the reader will actually see on screen. Colours start at this
         parameter's own palette slot (the same one its chip showed in "Colour
         the network by" above) rather than always restarting at slot 0 — so
         toggling every other parameter off doesn't change the colour of the
         one left on screen. */
      const counts = new Map();
      segs.forEach(x => counts.set(x.v, (counts.get(x.v) || 0) + 1));
      const ranked = [...counts.entries()].filter(x => x[0] !== null).sort((a, b) => b[1] - a[1]);
      const paletteOffset = picks[0].i % MAP_PALETTE.length;
      const colour = new Map();
      ranked.slice(0, MAP_PALETTE.length).forEach((x, i) =>
        colour.set(x[0], MAP_PALETTE[(paletteOffset + i) % MAP_PALETTE.length]));
      mapData = {mode: 'single', segs, param: e, params: run.params, colour, ranked,
                 otherCount: ranked.slice(MAP_PALETTE.length).reduce((s, x) => s + x[1], 0),
                 noneCount: counts.get(null) || 0, elapsed};
      mapOff = new Set();
    } else {
      const labelMaps = picks.map(p => {
        const m = new Map();
        run.rows.filter(x => x.param === p.e && x.label).forEach(x => m.set(x.value, x.label));
        return m;
      });
      const segs = [];
      for(const b of rows){
        const A = parsePoint(b.a.value), B = parsePoint(b.b.value);
        if(!A || !B) continue;
        const vals = new Map(); // original run.params index -> value string
        picks.forEach((p, qi) => {
          const field = b['value' + qi];
          const raw = (field && field.value) ? field.value.split(MAP_SEP).filter(Boolean) : [];
          const vs = raw.map(v => labelMaps[qi].get(v) || (/^https?:/.test(v) ? localName(v) : v));
          if(vs.length) vals.set(p.i, [...new Set(vs)].sort().join(' | '));
        });
        segs.push({A, B, cc: b.country.value,
                   s: b.startName ? b.startName.value : '', t: b.endName ? b.endName.value : '', vals});
      }
      if(!segs.length){ showNoSegments(failedCc); return; }
      const origIndex = picks.map(p => p.i);
      const colour = new Map(origIndex.map(i => [i, MAP_PALETTE[i % MAP_PALETTE.length]]));
      mapData = {mode: 'multi', segs, params: run.params, origIndex, colour, elapsed};
    }

    $('mapWrap').hidden = false;
    ensureMap();
    leafletMap.invalidateSize();
    renderSegments();
    fitToSegments();
    renderLegend();
    renderMapParamPicks();
    const segCount = mapData.segs.length;
    const ccName = cc => (BY_CODE[cc] && BY_CODE[cc].l) || cc;
    const capNote = cappedCc.length
      ? ' Capped at ' + fmt(MAP_LIMIT) + ' sections in ' + cappedCc.map(ccName).join(', ') + ', so partial there.' : '';
    const failNote = failedCc.length
      ? ' Missing: ' + failedCc.map(x => ccName(x.cc) + ' (' + x.diag.title.toLowerCase() + ')').join(', ') +
        ' — no answer, so those sections are not drawn; this is not the same as no data.' : '';
    $('mapStatus').className = failedCc.length ? 'moreNote err' : 'moreNote';
    $('mapStatus').textContent = (mapData.mode === 'single'
      ? fmt(segCount) + ' sections of line drawn in ' + mapData.elapsed.toFixed(1) + 's.'
      : fmt(segCount) + ' sections of line in scope, over ' + picks.length + ' parameters, drawn in ' +
        mapData.elapsed.toFixed(1) + 's.') + capNote + failNote;
    if(failedCc.length) appendRetry($('mapStatus'), drawNetwork);
    $('mapNote').innerHTML = mapData.mode === 'single'
      ? '<strong>Read this as topology, not alignment.</strong> Sections of line now publish their own ' +
        'geometry almost everywhere too, but each is still drawn as the straight chord between the two ' +
        'operational points it runs between rather than that real curve, so the length on screen is not the ' +
        'length on the ground. Grey means the section carries no value for this parameter. Scroll to zoom, drag to ' +
        'pan, click a legend entry to hide it. Base tiles: Esri. Railway overlay (off by default): OpenRailwayMap ' +
        '“standard” style — both © their contributors.'
      : '<strong>Read this as topology, not alignment</strong> — same caveat as one parameter, and here each ' +
        'colour is a parameter, not a value: pick which ones above, or click a legend entry to hide it. Grey ' +
        'means none of the visible parameters have a value for that section. Where a section carries more than ' +
        'one, whichever is drawn last wins the pixels on screen — hover it to see every value. Base tiles: ' +
        'Esri. Railway overlay (off by default): OpenRailwayMap “standard” style — both © their contributors.';
    $('mapReset').hidden = false;
    $('mapPopBtn').hidden = false;
  } catch(err){
    if(stale()) return;
    $('mapWrap').hidden = true; $('mapLegend').hidden = true;
    $('mapReset').hidden = true; $('mapPopBtn').hidden = true;
    mapData = null;
    await setFetchErrorStatus($('mapStatus'), 'moreNote err', err, META.endpoint, drawNetwork);
  } finally {
    if(!stale()) $('mapBtn').disabled = false;
  }
}

/* Normalized legend rows, shared by the on-page legend and the pop-out
   window: {key, off, label, count, color}. key is the raw value (single
   mode) or the mapData.params index (multi mode) — kept only so the on-page
   legend can still wire up its click-to-toggle behaviour. */
function legendItems(){
  if(mapData.mode === 'single'){
    const d = mapData;
    const items = d.ranked.slice(0, MAP_PALETTE.length)
      .map(x => ({v: x[0], n: x[1], c: d.colour.get(x[0])}));
    if(d.otherCount) items.push({v: '__other', n: d.otherCount, c: MAP_OTHER, lab: 'other values'});
    if(d.noneCount)  items.push({v: null, n: d.noneCount, c: MAP_NONE, lab: 'no data for this parameter'});
    return items.map(it =>
      ({key: it.v, off: mapOff.has(it.v), label: it.lab || String(it.v), count: it.n, color: it.c}));
  }
  return mapData.origIndex.map(oi => {
    const e = mapData.params[oi];
    return {key: oi, off: mapParamOff.has(oi), label: (e.i[0] || '—') + ' — ' + (e.l || e.n),
            count: mapData.segs.filter(s => s.vals.has(oi)).length, color: mapData.colour.get(oi)};
  });
}

function renderLegend(){
  const items = legendItems();
  const attr = mapData.mode === 'single'
    ? it => 'data-v="' + (it.key === null ? ' none' : esc(String(it.key))) + '"'
    : it => 'data-pi="' + it.key + '"';
  $('mapLegend').innerHTML = items.map(it =>
    '<span class="lg' + (it.off ? ' off' : '') + '" ' + attr(it) + '>' +
    '<span class="sw" style="background:' + it.color + '"></span>' +
    '<span>' + esc(it.label) + '</span>' +
    '<span class="ct">' + fmt(it.count) + '</span></span>').join('');
  $('mapLegend').hidden = false;
}

$('mapLegend').addEventListener('click', ev => {
  const el = ev.target.closest('.lg');
  if(!el || !mapData) return;
  if(mapData.mode === 'single'){
    const raw = el.dataset.v;
    const v = raw === ' none' ? null : raw;
    if(v === '__other'){
      const named = new Set(mapData.colour.keys());
      const others = mapData.ranked.map(x => x[0]).filter(x => !named.has(x));
      const anyOn = others.some(x => !mapOff.has(x));
      others.forEach(x => anyOn ? mapOff.add(x) : mapOff.delete(x));
      if(mapOff.has('__other')) mapOff.delete('__other'); else mapOff.add('__other');
    } else if(mapOff.has(v)){
      mapOff.delete(v);
    } else {
      mapOff.add(v);
    }
    renderLegend();
    renderSegments();
  } else {
    if(!tryToggleParam(+el.dataset.pi, mapData.origIndex)) return;
    renderLegend();
    renderMapParamPicks();
    renderSegments();
  }
});

$('mapBase').addEventListener('change', () => {
  if(!leafletMap || !orwLayer) return;
  if($('mapBase').checked) orwLayer.addTo(leafletMap); else leafletMap.removeLayer(orwLayer);
});
$('mapBtn').addEventListener('click', drawNetwork);
$('mapReset').addEventListener('click', () => { if(mapData) fitToSegments(); });
window.addEventListener('resize', () => { if(leafletMap) leafletMap.invalidateSize(); });

