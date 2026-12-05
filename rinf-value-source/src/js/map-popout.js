/* ------------------------------------------------------------------ *
 * Pop the map out into its own browser window — a real second window with
 * its own Leaflet instance and its own zoom/pan, so it can be dragged to a
 * second monitor or just given more room than the panel embedded in the
 * page. Nothing is re-queried: the segments currently on screen (already
 * coloured and tooltipped, exactly as drawn) are serialized to JSON and
 * redrawn from scratch there, over the same Esri/OpenRailwayMap tiles.
 * ------------------------------------------------------------------ */
function popoutSegments(){
  const out = [];
  if(mapData.mode === 'single'){
    for(const isNone of [true, false]){
      for(const s of mapData.segs){
        if((s.v === null) !== isNone) continue;
        if(mapOff.has(s.v)) continue;
        const cc = BY_CODE[s.cc] ? BY_CODE[s.cc].l : s.cc;
        out.push({A: s.A, B: s.B, color: segColour(s), weight: isNone ? 1.6 : 2.8, opacity: isNone ? 0.55 : 0.95,
          tooltip: '<b>' + esc(s.s || '?') + ' \u2192 ' + esc(s.t || '?') + '</b><br>' + esc(cc) + '<br>' +
            (isNone ? '<span style="color:#7a8394">no data for this parameter</span>' : esc(s.v))});
      }
    }
  } else {
    for(const s of mapData.segs){
      out.push({A: s.A, B: s.B, color: MAP_NONE, weight: 1.4, opacity: 0.45, tooltip: multiTooltipHTML(s)});
    }
    for(const oi of mapData.origIndex){
      if(mapParamOff.has(oi)) continue;
      const color = mapData.colour.get(oi);
      for(const s of mapData.segs){
        if(!s.vals.has(oi)) continue;
        out.push({A: s.A, B: s.B, color, weight: 2.6, opacity: 0.9, tooltip: multiTooltipHTML(s)});
      }
    }
  }
  return out;
}

/* JSON is not safe inside an inline script element: a string holding its closing tag ends the block
   and the rest is parsed as HTML, and an HTML comment opener changes how the block is parsed. Writing
   every "<" (and the two line separators old engines treat as line ends) as a \u escape keeps the data
   data. It matters because the pop-out runs from a blob: URL, with this page's origin, and the values
   come from RINF's publishers. */
const inlineJSON = v => JSON.stringify(v)
  .replace(/</g, '\\u003c').replace(/\u2028/g, '\\u2028').replace(/\u2029/g, '\\u2029');

function buildPopoutHTML(){
  const segs = popoutSegments();
  // the pop-out puts legend labels into innerHTML, and a label can be a raw value from the data
  const legend = legendItems().map(it => ({label: esc(it.label), count: it.count, color: it.color}));
  // What the map shows, not how many parameters the run had.
  const shown = mapData.mode === 'single' ? [mapData.param] : mapData.origIndex.map(i => mapData.params[i]);
  const title = shown.length === 1
    ? (shown[0].i[0] || '\u2014') + '  ' + (shown[0].l || shown[0].n)
    : shown.length + ' parameters';
  const note = $('mapNote').innerHTML;
  const baseChecked = $('mapBase').checked;
  const payload = inlineJSON({segs, legend, title, note, baseChecked, osmAttrib: OSM_ATTRIB, ormAttrib: ORM_ATTRIB});
  return '<!doctype html><html><head><meta charset="utf-8">' +
    '<meta name="viewport" content="width=device-width, initial-scale=1">' +
    '<title>' + xesc(title) + ' \u2014 ERA RINF network map</title>' +
    '<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" ' +
      'integrity="sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=" crossorigin="">' +
    '<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" ' +
      'integrity="sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=" crossorigin=""><\/script>' +
    '<style>' +
      'html,body{margin:0;height:100%;font-family:"Segoe UI",Arial,sans-serif;background:#e9edf3;color:#1c2333;}' +
      '#bar{position:absolute;top:10px;left:10px;right:10px;z-index:1000;display:flex;gap:10px;align-items:center;' +
        'flex-wrap:wrap;pointer-events:none;}' +
      '#bar>*{pointer-events:auto;}' +
      '#ttl{background:rgba(255,255,255,.92);border:1px solid #c7cddb;border-radius:8px;padding:7px 12px;' +
        'font-size:13px;font-weight:600;box-shadow:0 6px 18px rgba(20,30,55,.18);}' +
      '#ovl{background:rgba(255,255,255,.92);border:1px solid #c7cddb;border-radius:8px;padding:6px 11px;' +
        'font-size:12px;display:flex;align-items:center;gap:6px;box-shadow:0 6px 18px rgba(20,30,55,.18);}' +
      '#map{position:absolute;inset:0;}' +
      '#legend{position:absolute;bottom:10px;left:10px;z-index:1000;background:rgba(255,255,255,.92);' +
        'border:1px solid #c7cddb;border-radius:8px;padding:8px 10px;font-size:12px;max-width:min(320px,42vw);' +
        'max-height:40vh;overflow:auto;box-shadow:0 6px 18px rgba(20,30,55,.18);}' +
      '#legend div{display:flex;align-items:center;gap:7px;padding:2px 0;}' +
      '#legend .sw{width:14px;height:3px;border-radius:2px;flex:none;}' +
      '#legend .ct{color:#5b6472;margin-left:auto;font-variant-numeric:tabular-nums;}' +
      '#note{position:absolute;bottom:10px;right:10px;z-index:1000;background:rgba(255,255,255,.92);' +
        'border:1px solid #c7cddb;border-radius:8px;padding:8px 11px;font-size:11px;max-width:38vw;' +
        'line-height:1.5;box-shadow:0 6px 18px rgba(20,30,55,.18);}' +
      '.leaflet-tooltip.eraTip{background:rgba(255,255,255,.97);border:1px solid #c7cddb;color:#1c2333;' +
        'border-radius:7px;padding:7px 10px;font-size:12px;line-height:1.45;max-width:270px;}' +
      '.leaflet-tooltip.eraTip b{color:#1c56a8;}' +
    '</style></head><body>' +
      '<div id="bar"><div id="ttl"></div><label id="ovl"><input type="checkbox" id="ovlChk"> Railway overlay</label></div>' +
      '<div id="map"></div>' +
      '<div id="legend"></div>' +
      '<div id="note"></div>' +
      '<script>' +
        'var DATA = ' + payload + ';' +
        'document.getElementById("ttl").textContent = DATA.title;' +
        'document.getElementById("note").innerHTML = DATA.note;' +
        'document.getElementById("legend").innerHTML = DATA.legend.map(function(it){' +
          'return "<div><span class=\\"sw\\" style=\\"background:" + it.color + "\\"></span><span>" + it.label + ' +
            '"</span><span class=\\"ct\\">" + it.count.toLocaleString("en-GB") + "</span></div>";' +
        '}).join("");' +
        'var map = L.map("map", {preferCanvas:true, minZoom:3, maxZoom:19, worldCopyJump:false});' +
        'L.tileLayer("https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}", {maxZoom:19, attribution: DATA.osmAttrib}).addTo(map);' +
        'var orw = L.tileLayer("https://tiles.openrailwaymap.org/standard/{z}/{x}/{y}.png", {maxZoom:19, opacity:0.85, attribution: DATA.ormAttrib});' +
        'var ovlChk = document.getElementById("ovlChk");' +
        'ovlChk.checked = DATA.baseChecked;' +
        'if(DATA.baseChecked) orw.addTo(map);' +
        'ovlChk.addEventListener("change", function(){ if(ovlChk.checked) orw.addTo(map); else map.removeLayer(orw); });' +
        'L.control.scale({metric:true, imperial:false}).addTo(map);' +
        'var pts = [];' +
        'DATA.segs.forEach(function(s){' +
          'L.polyline([s.A, s.B], {color:s.color, weight:s.weight, opacity:s.opacity})' +
            '.bindTooltip(s.tooltip, {className:"eraTip", sticky:true}).addTo(map);' +
          'pts.push(s.A); pts.push(s.B);' +
        '});' +
        'if(pts.length) map.fitBounds(L.latLngBounds(pts), {padding:[24,24]});' +
        'else map.setView([50,10], 4);' +
      '<\/script>' +
    '</body></html>';
}

function openMapWindow(){
  if(!mapData || !mapData.segs.length) return;
  // A blob: URL navigation rather than document.write() into a blank window:
  // a real URL loads and parses exactly like any other page (document.write
  // is a legacy API some browsers throttle or warn about for a blocking
  // external script like Leaflet's), and it is what lets the pop-out be
  // opened, resized and refreshed like a normal window.
  const url = URL.createObjectURL(new Blob([buildPopoutHTML()], {type: 'text/html'}));
  const w = window.open(url, '_blank');
  if(!w){
    URL.revokeObjectURL(url);
    $('mapStatus').textContent = 'Your browser blocked the pop-up window — allow pop-ups for this page and try again.';
    return;
  }
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}
$('mapPopBtn').addEventListener('click', openMapWindow);

