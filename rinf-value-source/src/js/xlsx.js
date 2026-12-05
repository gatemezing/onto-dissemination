/* ------------------------------------------------------------------ *
 * XLSX — a minimal, dependency-free writer (stored/uncompressed ZIP)
 * ------------------------------------------------------------------ */
let CRC_TABLE = null;
function crc32(bytes){
  if(!CRC_TABLE){
    CRC_TABLE = new Uint32Array(256);
    for(let i = 0; i < 256; i++){
      let c = i;
      for(let k = 0; k < 8; k++) c = (c & 1) ? (0xEDB88320 ^ (c >>> 1)) : (c >>> 1);
      CRC_TABLE[i] = c >>> 0;
    }
  }
  let c = 0xFFFFFFFF;
  for(let i = 0; i < bytes.length; i++) c = CRC_TABLE[(c ^ bytes[i]) & 0xFF] ^ (c >>> 8);
  return (c ^ 0xFFFFFFFF) >>> 0;
}
function zip(files){
  const enc = new TextEncoder();
  const parts = [], central = [];
  let offset = 0;
  const now = new Date();
  const dosTime = ((now.getHours() << 11) | (now.getMinutes() << 5) | (now.getSeconds() >> 1)) & 0xFFFF;
  const dosDate = (((now.getFullYear() - 1980) << 9) | ((now.getMonth() + 1) << 5) | now.getDate()) & 0xFFFF;
  for(const f of files){
    const name = enc.encode(f.name);
    const data = enc.encode(f.data);
    const crc = crc32(data);
    const lh = new DataView(new ArrayBuffer(30));
    lh.setUint32(0, 0x04034b50, true); lh.setUint16(4, 20, true); lh.setUint16(6, 0x0800, true);
    lh.setUint16(8, 0, true); lh.setUint16(10, dosTime, true); lh.setUint16(12, dosDate, true);
    lh.setUint32(14, crc, true); lh.setUint32(18, data.length, true); lh.setUint32(22, data.length, true);
    lh.setUint16(26, name.length, true); lh.setUint16(28, 0, true);
    parts.push(new Uint8Array(lh.buffer), name, data);
    const ch = new DataView(new ArrayBuffer(46));
    ch.setUint32(0, 0x02014b50, true); ch.setUint16(4, 20, true); ch.setUint16(6, 20, true);
    ch.setUint16(8, 0x0800, true); ch.setUint16(10, 0, true);
    ch.setUint16(12, dosTime, true); ch.setUint16(14, dosDate, true);
    ch.setUint32(16, crc, true); ch.setUint32(20, data.length, true); ch.setUint32(24, data.length, true);
    ch.setUint16(28, name.length, true);
    ch.setUint32(42, offset, true);
    central.push(new Uint8Array(ch.buffer), name);
    offset += 30 + name.length + data.length;
  }
  const cdSize = central.reduce((s, a) => s + a.length, 0);
  const eo = new DataView(new ArrayBuffer(22));
  eo.setUint32(0, 0x06054b50, true);
  eo.setUint16(8, files.length, true); eo.setUint16(10, files.length, true);
  eo.setUint32(12, cdSize, true); eo.setUint32(16, offset, true);
  return new Blob([...parts, ...central, new Uint8Array(eo.buffer)],
                  {type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'});
}
const xesc = s => String(s).replace(/[\x00-\x08\x0B\x0C\x0E-\x1F]/g, '')
                           .replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&apos;'}[c]));
function colName(i){
  let s = '';
  for(i += 1; i > 0; i = Math.floor((i - 1) / 26)) s = String.fromCharCode(65 + (i - 1) % 26) + s;
  return s;
}
/* A shared-string table. The full-data sheet repeats country and station
   names thousands of times, and this ZIP is stored uncompressed, so interning
   them is the difference between a lean workbook and a bloated one. */
function newStrings(){
  const map = new Map(), list = [];
  return {
    list,
    id(v){
      let i = map.get(v);
      if(i === undefined){ i = list.length; map.set(v, i); list.push(v); }
      return i;
    },
  };
}

/* rows: array of arrays; finite numbers become numeric cells, everything
   else becomes a shared string. headerRows get the bold style. */
function sheetXml(rows, opts, ss){
  opts = opts || {};
  const headerRows = opts.headerRows === undefined ? 1 : opts.headerRows;
  const widths = [];
  const sample = Math.min(rows.length, 400);   // width from a sample: 50k rows need not all be measured
  for(let ri = 0; ri < sample; ri++){
    rows[ri].forEach((c, i) => {
      const len = String(c === null || c === undefined ? '' : c).length;
      widths[i] = Math.min(opts.maxWidth || 52, Math.max(widths[i] || 9, len + 2));
    });
  }
  rows.forEach(r => { while(widths.length < r.length) widths.push(12); });
  const cols = widths.length
    ? '<cols>' + widths.map((w, i) => '<col min="' + (i + 1) + '" max="' + (i + 1) + '" width="' + w + '" customWidth="1"/>').join('') + '</cols>'
    : '';
  const out = [];
  for(let ri = 0; ri < rows.length; ri++){
    const r = rows[ri];
    let cells = '';
    for(let ci = 0; ci < r.length; ci++){
      const v = r[ci];
      const ref = colName(ci) + (ri + 1);
      const style = ri < headerRows ? ' s="1"' : (opts.boldFirstCol && ci === 0 ? ' s="1"' : '');
      if(typeof v === 'number' && Number.isFinite(v)){
        cells += '<c r="' + ref + '"' + style + '><v>' + v + '</v></c>';
      } else {
        const str = v === null || v === undefined ? '' : String(v);
        if(str) cells += '<c r="' + ref + '" t="s"' + style + '><v>' + ss.id(str) + '</v></c>';
      }
    }
    out.push('<row r="' + (ri + 1) + '">' + cells + '</row>');
  }
  const nCols = widths.length || 1;
  const freeze = headerRows > 0
    ? '<sheetViews><sheetView workbookViewId="0"><pane ySplit="' + headerRows + '" topLeftCell="A' + (headerRows + 1) +
      '" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
    : '';
  const filter = opts.autoFilter && rows.length > 1
    ? '<autoFilter ref="A1:' + colName(nCols - 1) + rows.length + '"/>' : '';
  return '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
    '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">' +
    '<dimension ref="A1:' + colName(nCols - 1) + Math.max(1, rows.length) + '"/>' +
    freeze + cols + '<sheetData>' + out.join('') + '</sheetData>' + filter + '</worksheet>';
}

/* specs: [{name, rows, opts}] — sheets are rendered here so they can all
   share one string table. */
function buildXlsx(specs){
  const ss = newStrings();
  const sheets = specs.map(sp => ({name: sp.name, xml: sheetXml(sp.rows, sp.opts, ss)}));
  const ct = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">' +
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>' +
    '<Default Extension="xml" ContentType="application/xml"/>' +
    '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>' +
    '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>' +
    '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>' +
    sheets.map((s, i) => '<Override PartName="/xl/worksheets/sheet' + (i + 1) +
      '.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>').join('') +
    '</Types>';
  const rels = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' +
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>' +
    '</Relationships>';
  const wb = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
    '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" ' +
    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>' +
    sheets.map((s, i) => '<sheet name="' + xesc(s.name) + '" sheetId="' + (i + 1) + '" r:id="rId' + (i + 1) + '"/>').join('') +
    '</sheets></workbook>';
  const wbRels = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' +
    sheets.map((s, i) => '<Relationship Id="rId' + (i + 1) +
      '" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet' + (i + 1) + '.xml"/>').join('') +
    '<Relationship Id="rId' + (sheets.length + 1) +
    '" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>' +
    '<Relationship Id="rId' + (sheets.length + 2) +
    '" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/>' +
    '</Relationships>';
  const sst = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
    '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="' + ss.list.length +
    '" uniqueCount="' + ss.list.length + '">' +
    ss.list.map(v => '<si><t xml:space="preserve">' + xesc(v) + '</t></si>').join('') + '</sst>';
  const styles = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
    '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">' +
    '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font>' +
    '<font><b/><sz val="11"/><name val="Calibri"/></font></fonts>' +
    '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>' +
    '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>' +
    '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>' +
    '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>' +
    '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs>' +
    '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>';
  return zip([
    {name:'[Content_Types].xml', data:ct},
    {name:'_rels/.rels', data:rels},
    {name:'xl/workbook.xml', data:wb},
    {name:'xl/_rels/workbook.xml.rels', data:wbRels},
    {name:'xl/styles.xml', data:styles},
    {name:'xl/sharedStrings.xml', data:sst},
    ...sheets.map((s, i) => ({name:'xl/worksheets/sheet' + (i + 1) + '.xml', data:s.xml})),
  ]);
}

$('xlsBtn').addEventListener('click', () => {
  if(!lastRun) return;
  const r = lastRun;
  const {head, body} = exportTable();
  const specs = [{name:'Values', rows:[head, ...body], opts:{autoFilter:true}}];

  if(r.breakdown && r.countries.length){
    const multi = r.params.length > 1;
    const mh = (multi ? ['Parameter'] : []).concat(['Value', 'Label',
      ...r.countries.map(c => BY_CODE[c].l), 'Total']);
    const mb = sortedRows().map(x => (multi ? [x.param.l || x.param.n] : []).concat([
      x.value, x.label || '',
      ...r.countries.map(c => x.byCountry[c] || 0),
      r.countries.reduce((s, c) => s + (x.byCountry[c] || 0), 0),
    ]));
    const foot = (multi ? [''] : []).concat(['Countries reporting the value', '',
      ...r.countries.map(c => r.rows.filter(x => x.byCountry[c]).length), '']);
    specs.push({name:'By country', rows:[mh, ...mb, [], foot], opts:{autoFilter:false}});
  }

  if(r.hasDetail && r.detail.length){
    const d = detailTable();
    const t = transposedTable();
    specs.push({name:'By location', rows:[t.head, ...t.body], opts:{autoFilter:true, maxWidth:40}});
    specs.push({name:'Full data (long)', rows:[d.head, ...d.body], opts:{autoFilter:true, maxWidth:46}});
  }

  const about = [
    ['ERA RINF Parameter Values — extraction record', ''],
    [],
    ['Parameters', r.params.length],
  ];
  r.params.forEach((e, i) => {
    about.push([]);
    about.push([(r.params.length > 1 ? (i + 1) + '. ' : '') + 'RINF parameter', e.l || e.n]);
    about.push(['   RINF index', e.i.join(', ') || '(none)']);
    about.push(['   Property URI', e.u]);
    about.push(['   Property kind', e.k === 'O' ? 'owl:ObjectProperty (values are URIs)' : 'owl:DatatypeProperty (values are literals)']);
    about.push(['   Location path', e.loc || 'none — not in the full-data sheet']);
    if(e.d) about.push(['   Definition', e.d]);
  });
  about.push(...[
    [],
    ['Country scope', scopeLabel()],
    ['RINF datasets queried', r.graphs.join(', ')],
    ['Named graph pattern', META.graphPrefix + '{dataset}'],
    [],
    ['In force on', r.validOn + ' — resources whose validity begins later are left out (DB InfraGO already ' +
      'publishes a 2027 copy of most German data); undated resources and ended windows are kept'],
    ['Parameters whose query failed', r.perParam.filter(x => x.failed).length
      ? r.perParam.filter(x => x.failed).map(x => (x.param.l || x.param.n) + ' (' + x.failed.title + ')').join('; ') +
        ' — no answer, which is not the same as no data'
      : 'none'],
    [],
    ['Countries selected', r.countries_.length],
    ['Distinct values returned', r.rows.length],
    ['Result capped', r.capped ? 'YES — top ' + r.rows.length + ' by resource count' : 'no'],
    ['Total resources', r.rows.reduce((s, x) => s + x.resources, 0)],
    ['Per-country breakdown', r.breakdown ? 'yes' : 'no'],
    ['Cross-border double registration', !r.breakdown ? 'n/a' :
      (breakdownTotal(r) - r.rows.reduce((s, x) => s + x.resources, 0) === 0
        ? 'none — every resource belongs to exactly one country'
        : (breakdownTotal(r) - r.rows.reduce((s, x) => s + x.resources, 0)) +
          ' resource(s) are in two countries\' registers at once; country columns sum to ' +
          breakdownTotal(r) + ' against a de-duplicated total of ' + r.rows.reduce((s, x) => s + x.resources, 0))],
    [],
    ['Full-data rows', r.hasDetail ? r.detail.length : 'not requested'],
    ['Full-data row budget', !r.hasDetail ? 'n/a'
      : r.detailShare + ' rows per country (' + DETAIL_CAP + ' shared across ' + r.countries_.length + ')'],
    ['Full data truncated', !r.hasDetail ? 'n/a'
      : (r.detailCapped
          ? 'YES for ' + r.cappedCountries.map(c => BY_CODE[c].l).join(', ') + ' — those filled their share'
          : 'no — every row in scope is present')],
    ['Full-data rows with a location', !r.hasDetail ? 'n/a'
      : r.detail.filter(d => d.start || d.end || d.op).length + ' of ' + r.detail.length],
    ['Full-data rows with a section length', !r.hasDetail ? 'n/a'
      : r.detail.filter(d => d.length).length + ' of ' + r.detail.length],
    [],
    ['SPARQL endpoint', META.endpoint],
    ['Extracted at (UTC)', r.fetched],
    ['Query time', r.elapsed.toFixed(2) + ' s'],
    [],
    ['Method — what "country" means', 'RINF is published as national datasets, one named graph per infrastructure manager.'],
    ['', 'A country\'s scope is the union of its IMs\' graphs, rather than the per-resource era:inCountry property,'],
    ['', 'because many parameters sit on sub-objects that carry no country of their own.'],
    ['', 'Caveat: dataset 0081 (Austria) is 99.76% Austrian; 13 of 5,402 country-tagged resources are LIE/CHE/DEU border objects.'],
    ['', 'Liechtenstein and the United Kingdom publish no dataset of their own and have no country entry.'],
    ['', '"Resources" counts distinct subjects carrying the value within the selected scope, in force on the day above.'],
    ['', 'For a value on an ETCS, contact-line, train-detection or HABD sub-object (undated, minted per track), the'],
    ['', 'tracks pointing at it decide: it is left out only when every one of them is not yet valid.'],
    [],
    ['Method — the Full data sheet', 'One row per location where the value applies, de-duplicated.'],
    ['', 'A running track hangs off a section of line, which gives Start OP and End OP; a station track hangs'],
    ['', 'off an operational point, which gives that point\'s name instead. The part-whole link is read in either'],
    ['', 'direction (era:isPartOf or era:hasPart), since publishers assert one or the other. Where the value sits on a'],
    ['', 'sub-object (contact line system, ETCS, train detection), the row reports the track that points at it,'],
    ['', 'since the sub-object itself is reused across many tracks and carries no location of its own.'],
    [],
    ['SPARQL query', ''],
  ]);
  r.query.split('\n').forEach(line => about.push(['', line]));
  specs.push({name:'About', rows:about, opts:{headerRows:1, boldFirstCol:true, maxWidth:110}});

  download(buildXlsx(specs), fileBase() + '.xlsx');
});

