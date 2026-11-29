/* <era-reference-codes> — organisation codes and primary location codes for the Telematics TSI,
 * searched and downloaded live from ERA's knowledge graphs (OCR-KG and RINF).
 *
 * One script, one element, in any page:
 *   <script type="module" src="https://gatemezing.github.io/onto-dissemination/reference-codes/era-reference-codes.js"></script>
 *   <era-reference-codes></era-reference-codes>
 *
 * Attributes: tab="org|plc" (which opens first), theme="light|dark|auto", sync-url (keep the open
 * record in the address: #org=0087, #plc=AT01001), no-header, page-size, ocr-endpoint, rinf-endpoint.
 * CSS custom properties on the element restyle it (--erc-accent, --erc-bg, --erc-font, …).
 * Event: "erc-select" {detail:{kind:'organisation'|'location', code}} when a record is opened.
 * The data side (queries, search, Excel) is era-reference-codes-core.js. */
import * as C from './era-reference-codes-core.js';

const STYLE = `
:host{display:block;container-type:inline-size;
  --erc-font:system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;
  --erc-mono:ui-monospace,"SF Mono",Menlo,Consolas,monospace;
  --erc-bg:#ffffff;--erc-surface:#f5f7fa;--erc-text:#1a2330;--erc-muted:#5a6676;--erc-border:#dbe2ea;
  --erc-accent:#1f4e79;--erc-accent-2:#2c6cb0;--erc-accent-soft:#e8f0f9;--erc-focus:#2c6cb0;
  --erc-warn:#9a5b00;--erc-warn-soft:#fff4e0;--erc-ok:#1d7a4f;--erc-mark:#ffe58a;--erc-radius:10px;
  color:var(--erc-text);font-family:var(--erc-font);font-size:14px;line-height:1.45}
:host([theme="dark"]){--erc-bg:#0f1724;--erc-surface:#162133;--erc-text:#e6edf6;--erc-muted:#9fb0c6;--erc-border:#2a3a52;
  --erc-accent:#8cbcf0;--erc-accent-2:#8cbcf0;--erc-accent-soft:#1c3352;--erc-focus:#8cbcf0;--erc-warn:#f0b65a;--erc-warn-soft:#3a2c12;
  --erc-ok:#6fd3a0;--erc-mark:#6b5a12}
@media (prefers-color-scheme:dark){:host([theme="auto"]){--erc-bg:#0f1724;--erc-surface:#162133;--erc-text:#e6edf6;--erc-muted:#9fb0c6;
  --erc-border:#2a3a52;--erc-accent:#8cbcf0;--erc-accent-2:#8cbcf0;--erc-accent-soft:#1c3352;--erc-focus:#8cbcf0;--erc-warn:#f0b65a;
  --erc-warn-soft:#3a2c12;--erc-ok:#6fd3a0;--erc-mark:#6b5a12}}
*{box-sizing:border-box}
[hidden]{display:none !important}
.erc{background:var(--erc-bg);border:1px solid var(--erc-border);border-radius:calc(var(--erc-radius) + 4px);overflow:hidden}
.vh{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
button,input,select{font:inherit;color:inherit}
:focus-visible{outline:2px solid var(--erc-focus);outline-offset:2px}
a{color:var(--erc-accent-2)}
.hd{padding:18px 20px 6px}
.hd h2{margin:0;font-size:20px;line-height:1.25;color:var(--erc-accent)}
.hd p{margin:4px 0 0;color:var(--erc-muted);max-width:90ch}
:host([no-header]) .hd{display:none}
.tabs{display:flex;gap:4px;padding:10px 16px 0;border-bottom:1px solid var(--erc-border)}
.tab{background:none;border:1px solid transparent;border-bottom:none;border-radius:8px 8px 0 0;padding:9px 14px;cursor:pointer;
  color:var(--erc-muted);font-weight:600;margin-bottom:-1px;display:inline-flex;gap:8px;align-items:center}
.tab:hover{color:var(--erc-text)}
.tab[aria-selected="true"]{color:var(--erc-accent);background:var(--erc-bg);border-color:var(--erc-border)}
.badge{font-size:11.5px;font-weight:600;background:var(--erc-surface);border:1px solid var(--erc-border);border-radius:20px;padding:0 7px;
  color:var(--erc-muted);font-variant-numeric:tabular-nums}
.panel{padding:14px 16px 16px}
.bar{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.search{flex:1 1 300px;position:relative;display:flex;align-items:center}
.search svg{position:absolute;left:11px;width:16px;height:16px;color:var(--erc-muted);pointer-events:none}
.search input{width:100%;padding:10px 12px 10px 34px;border:1px solid var(--erc-border);border-radius:8px;background:var(--erc-bg);font-size:15px}
.search input:focus{border-color:var(--erc-focus)}
select,input[type=date]{padding:9px 10px;border:1px solid var(--erc-border);border-radius:8px;background:var(--erc-bg);max-width:100%}
.bar select{flex:0 1 14em;min-width:9em;text-overflow:ellipsis}
.check{display:inline-flex;gap:6px;align-items:center;color:var(--erc-muted);font-size:13px;white-space:nowrap;cursor:pointer}
.check input{margin:0;accent-color:var(--erc-accent-2)}
.meta{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:12px 0 10px;min-height:32px}
.count{color:var(--erc-muted);font-size:13px}
.count b{color:var(--erc-text)}
.grow{flex:1}
.btn{border:1px solid var(--erc-border);background:var(--erc-bg);border-radius:8px;padding:7px 12px;cursor:pointer;font-weight:600;font-size:13px;
  display:inline-flex;gap:7px;align-items:center;white-space:nowrap}
.btn:hover:not(:disabled){border-color:var(--erc-accent-2);color:var(--erc-accent-2)}
.btn.primary{background:var(--erc-accent);border-color:var(--erc-accent);color:#fff}
:host([theme="dark"]) .btn.primary{color:#0f1724}
.btn.primary:hover:not(:disabled){filter:brightness(1.1);color:#fff}
.btn:disabled{opacity:.5;cursor:not-allowed}
.btn svg{width:15px;height:15px}
.filterChip{display:inline-flex;gap:6px;align-items:center;background:var(--erc-accent-soft);color:var(--erc-accent);border-radius:20px;
  padding:3px 4px 3px 11px;font-size:12.5px;font-weight:600}
.filterChip button{border:none;background:none;cursor:pointer;color:inherit;font-size:15px;line-height:1;padding:0 6px;border-radius:50%}
.split{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);gap:14px;align-items:start}
.list{border:1px solid var(--erc-border);border-radius:var(--erc-radius);overflow:hidden;background:var(--erc-bg)}
.list ul{list-style:none;margin:0;padding:0;max-height:var(--erc-list-height,560px);overflow-y:auto}
.list li + li{border-top:1px solid var(--erc-border)}
.row{width:100%;text-align:left;background:none;border:none;cursor:pointer;padding:9px 12px;display:grid;
  grid-template-columns:5.6em minmax(0,1fr) auto;gap:10px;align-items:baseline}
.row:hover{background:var(--erc-surface)}
.row[aria-current="true"]{background:var(--erc-accent-soft);box-shadow:inset 3px 0 0 var(--erc-accent-2)}
.row:focus-visible{outline-offset:-2px}
.code{font-family:var(--erc-mono);font-weight:600;color:var(--erc-accent);font-size:13px;white-space:nowrap}
.nm{display:block;font-weight:500;overflow:hidden;text-overflow:ellipsis}
.sub{display:block;color:var(--erc-muted);font-size:12.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.cty{color:var(--erc-muted);font-size:12.5px;white-space:nowrap;text-align:right}
.tag{display:inline-block;font-size:11px;font-weight:600;border-radius:20px;padding:0 7px;margin:2px 4px 0 0;background:var(--erc-surface);
  border:1px solid var(--erc-border);color:var(--erc-muted);white-space:nowrap}
.tag.warn{background:var(--erc-warn-soft);border-color:transparent;color:var(--erc-warn)}
.tag.info{background:var(--erc-accent-soft);border-color:transparent;color:var(--erc-accent)}
mark{background:var(--erc-mark);color:inherit;border-radius:2px;padding:0 1px}
.more{display:block;width:100%;border:none;border-top:1px solid var(--erc-border);background:var(--erc-surface);padding:10px;cursor:pointer;
  color:var(--erc-accent-2);font-weight:600}
.empty,.loading,.error{padding:28px 18px;text-align:center;color:var(--erc-muted)}
.error{color:var(--erc-warn)}
.error .btn{margin-top:10px}
.spin{display:inline-block;width:16px;height:16px;border:2px solid var(--erc-border);border-top-color:var(--erc-accent-2);border-radius:50%;
  animation:spin .8s linear infinite;vertical-align:-3px;margin-right:8px}
@keyframes spin{to{transform:rotate(360deg)}}
.skel{height:14px;border-radius:6px;background:linear-gradient(90deg,var(--erc-surface),var(--erc-border),var(--erc-surface));
  background-size:200% 100%;animation:sh 1.4s ease-in-out infinite;margin:14px 12px}
@keyframes sh{to{background-position:-200% 0}}
.detail{border:1px solid var(--erc-border);border-radius:var(--erc-radius);padding:16px 18px;background:var(--erc-bg);min-height:220px;
  position:sticky;top:12px;max-height:var(--erc-detail-height,640px);overflow-y:auto}
.detail:focus{outline:none}
.detail .placeholder{color:var(--erc-muted);padding:30px 6px;text-align:center}
.detail .placeholder svg{width:34px;height:34px;opacity:.5;display:block;margin:0 auto 10px}
.dhead{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.big{font-family:var(--erc-mono);font-size:22px;font-weight:700;color:var(--erc-accent);letter-spacing:.5px}
.detail h3{margin:6px 0 2px;font-size:17px;line-height:1.3}
.detail .acr{margin:0;color:var(--erc-muted)}
.copy{border:1px solid var(--erc-border);background:var(--erc-bg);border-radius:6px;font-size:12px;padding:3px 9px;cursor:pointer;color:var(--erc-muted)}
.copy:hover{color:var(--erc-accent-2);border-color:var(--erc-accent-2)}
dl.kv{display:grid;grid-template-columns:minmax(9em,auto) minmax(0,1fr);gap:7px 14px;margin:14px 0 0}
dl.kv dt{color:var(--erc-muted);font-size:12.5px}
dl.kv dd{margin:0;overflow-wrap:anywhere}
dl.kv dd.na{color:var(--erc-muted);font-style:italic}
.section{margin-top:16px;padding-top:12px;border-top:1px solid var(--erc-border)}
.section h4{margin:0 0 8px;font-size:13px;text-transform:uppercase;letter-spacing:.4px;color:var(--erc-muted)}
.chips{display:flex;flex-wrap:wrap;gap:5px}
.chip{border:1px solid var(--erc-border);background:var(--erc-surface);border-radius:20px;padding:2px 10px;font-size:12.5px;cursor:pointer;color:var(--erc-text)}
.chip:hover{border-color:var(--erc-accent-2);color:var(--erc-accent-2)}
.chip .code{font-size:12px}
.note{color:var(--erc-muted);font-size:12.5px;margin:8px 0 0}
.links{display:flex;gap:14px;flex-wrap:wrap;margin-top:14px;font-size:13px}
.back{display:none;margin-bottom:10px}
.ft{border-top:1px solid var(--erc-border);padding:10px 16px 12px;color:var(--erc-muted);font-size:12.5px;background:var(--erc-surface)}
.ft details summary{cursor:pointer;color:var(--erc-text);font-weight:600}
.ft ul{margin:8px 0 4px;padding-left:18px}
.ft li{margin:3px 0}
.ft .src{margin-top:6px}
.banner{border-radius:8px;padding:9px 12px;font-size:13px;margin:0 0 10px;background:var(--erc-warn-soft);color:var(--erc-warn)}
@container (max-width:760px){
  .split{grid-template-columns:minmax(0,1fr)}
  .split.open .list{display:none}
  .split:not(.open) .detail{display:none}
  .detail{position:static;max-height:none}
  .back{display:inline-flex}
  .row{grid-template-columns:5.2em minmax(0,1fr)}
  .row .cty{display:none}
}
@container (max-width:480px){ .tab .badge{display:none} }
@media (prefers-reduced-motion:reduce){.spin,.skel{animation:none}}
`;

const ICON = {
  search:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
  xls:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"/><path d="M14 3v6h6M9 13l4 5M13 13l-4 5"/></svg>',
  pick:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9h10M7 13h6"/></svg>',
};

const HTML = `
<div class="erc" part="frame">
  <header class="hd" part="header">
    <h2>Organisation and location codes</h2>
    <p>Telematics TSI reference data: the organisation codes ERA allocates, and the primary location codes published in RINF.
      Searched and downloaded live from ERA's knowledge graphs.</p>
  </header>
  <div class="tabs" role="tablist" aria-label="Reference data">
    <button type="button" class="tab" role="tab" id="tab-org" aria-controls="panel-org" aria-selected="true">Organisation codes <span class="badge" id="orgTotal"></span></button>
    <button type="button" class="tab" role="tab" id="tab-plc" aria-controls="panel-plc" aria-selected="false" tabindex="-1">Primary location codes <span class="badge" id="plTotal"></span></button>
  </div>

  <section class="panel" id="panel-org" role="tabpanel" aria-labelledby="tab-org">
    <div class="bar">
      <label class="search">${ICON.search}<span class="vh">Search organisations</span>
        <input id="orgQ" type="search" autocomplete="off" spellcheck="false" placeholder="Name, acronym or code — e.g. SNCF Réseau, ÖBB, 0080"></label>
      <select id="orgCountry" aria-label="Country"><option value="">All countries</option></select>
      <select id="orgRole" aria-label="Domain of activity"><option value="">All domains of activity</option></select>
      <label class="check"><input type="checkbox" id="orgRevoked"> With a revoked code</label>
    </div>
    <div class="meta">
      <span class="count" id="orgCount" role="status" aria-live="polite"></span>
      <span class="grow"></span>
      <button type="button" class="btn" id="orgXlsShown" disabled>${ICON.xls}<span>Excel — these results</span></button>
      <button type="button" class="btn primary" id="orgXlsAll" disabled title="Two worksheets, as on the Reference Data Portal: Organisation Codes and Revoked Codes">${ICON.xls}<span>Excel — all organisation codes</span></button>
    </div>
    <div class="split" id="orgSplit">
      <div class="list" id="orgList"></div>
      <aside class="detail" id="orgDetail" tabindex="-1" aria-label="Organisation details"></aside>
    </div>
  </section>

  <section class="panel" id="panel-plc" role="tabpanel" aria-labelledby="tab-plc" hidden>
    <div class="bar">
      <label class="search">${ICON.search}<span class="vh">Search primary locations</span>
        <input id="plQ" type="search" autocomplete="off" spellcheck="false" placeholder="Location name or code — e.g. Köln Hbf, Wien Westbf, FR06453"></label>
      <select id="plCountry" aria-label="Country"><option value="">All countries</option></select>
      <label class="check"><input type="checkbox" id="plInForce"> In force on</label>
      <input type="date" id="plDay" aria-label="Date the location must be in force on">
    </div>
    <div class="meta">
      <span class="count" id="plCount" role="status" aria-live="polite"></span>
      <span id="plManaged"></span>
      <span class="grow"></span>
      <button type="button" class="btn primary" id="plXls" disabled>${ICON.xls}<span>Excel — these results</span></button>
    </div>
    <div class="split" id="plSplit">
      <div class="list" id="plList"></div>
      <aside class="detail" id="plDetail" tabindex="-1" aria-label="Primary location details"></aside>
    </div>
  </section>

  <footer class="ft" part="footer">
    <details>
      <summary>About the data</summary>
      <ul>
        <li><b>Organisation codes</b> come from ERA's Organisation Codes Register as the knowledge graph <code>OCR-KG</code>: the same
          codes as the Reference Data Portal, with the same names, acronyms, second codes and addresses.</li>
        <li>OCR-KG does not publish <b>e-mail, phone</b>, or whether a code is an organisation code or a RICS code: the Excel keeps those
          columns, empty, so it reads like the portal's.</li>
        <li>OCR-KG keeps <b>one revocation per organisation</b>; an organisation that has had several revoked codes shows only one.
          Searching for a revoked code finds the organisation that held it.</li>
        <li><b>Domains of activity</b> are OCR-KG's organisation roles; their wording can differ from the portal's.</li>
        <li><b>Primary location codes</b> come from RINF (<code>rinf-plus</code>). Where RINF gives a location no name of its own
          (most of DB InfraGO's), the name of an operational point that points to it is shown, and marked as such.</li>
        <li>RINF does not publish freight and passenger validity periods, free text, or who added a location and when.</li>
      </ul>
    </details>
    <div class="src">Live from <a href="https://graph.data.era.europa.eu/" target="_blank" rel="noopener">graph.data.era.europa.eu</a> — OCR-KG and rinf-plus. Nothing else is sent anywhere.</div>
  </footer>
</div>`;

const fmt = n => Number(n).toLocaleString('en-GB');
const esc = s => String(s === undefined || s === null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[c]));
const localIso = (d = new Date()) => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
const longDate = iso => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || ''); return m ? new Date(+m[1], +m[2] - 1, +m[3]).toLocaleDateString('en-GB', {day:'numeric', month:'short', year:'numeric'}) : ''; };
const hl = (text, q) => { const r = q ? C.matchRange(text || '', q) : null; return r ? esc(text.slice(0, r[0])) + '<mark>' + esc(text.slice(r[0], r[1])) + '</mark>' + esc(text.slice(r[1])) : esc(text); };
const natural = (a, b) => a.localeCompare(b, 'en', {numeric:true});
/* The 28 RINF countries, for when OCR-KG has no label for one. */
const COUNTRY_FALLBACK = {AUT:'Austria', BEL:'Belgium', BGR:'Bulgaria', HRV:'Croatia', CZE:'Czechia', DNK:'Denmark', EST:'Estonia', FIN:'Finland',
  FRA:'France', DEU:'Germany', GRC:'Greece', HUN:'Hungary', IRL:'Ireland', ITA:'Italy', LVA:'Latvia', LTU:'Lithuania', LUX:'Luxembourg',
  NLD:'Netherlands', NOR:'Norway', POL:'Poland', PRT:'Portugal', ROU:'Romania', SVK:'Slovakia', SVN:'Slovenia', ESP:'Spain', SWE:'Sweden',
  CHE:'Switzerland', LIE:'Liechtenstein'};
const PL_EXCEL_MAX = 2000;
/* Several elements on one page share the big reads (the register, the location index, the labels):
   one request each, whatever the number of elements. A failed read is forgotten, so "Try again" asks again. */
const SHARED = new Map();
function shared(endpoint, query, timeoutS){
  const key = endpoint + '\n' + query;
  if(!SHARED.has(key)) SHARED.set(key, C.sparqlCsv(endpoint, query, {timeoutS}).catch(err => { SHARED.delete(key); throw err; }));
  return SHARED.get(key);
}

class EraReferenceCodes extends HTMLElement {
  constructor(){
    super();
    const root = this.attachShadow({mode:'open'});
    root.innerHTML = `<style>${STYLE}</style>${HTML}`;
    this.$ = id => root.getElementById(id);
    this.org = {status:'idle', items:[], byCode:new Map(), roleLabel:new Map(), countryLabel:new Map(), results:[], shown:0, selected:'', managed:new Map()};
    this.pl = {status:'idle', items:[], results:[], shown:0, selected:'', details:new Map(), managedBy:null};
  }
  get pageSize(){ return Math.max(10, +this.getAttribute('page-size') || 50); }
  get endpoints(){ return {ocr:this.getAttribute('ocr-endpoint') || C.ENDPOINTS.ocr, rinf:this.getAttribute('rinf-endpoint') || C.ENDPOINTS.rinf}; }
  countryName(c){ return this.org.countryLabel.get(c) || COUNTRY_FALLBACK[c] || c || ''; }
  roleName(id){ return this.org.roleLabel.get(id) || id; }

  connectedCallback(){
    if(this._wired) return;
    this._wired = true;
    this.wire();
    this.$('plDay').value = localIso();
    const url = this.readUrl();
    this.showTab(url.tab || (this.getAttribute('tab') === 'plc' ? 'plc' : 'org'), false);
    this.loadOrgs().then(() => { if(url.org) this.openOrg(url.org, {scroll:true}); });
    if(url.plc) this.openPl(url.plc, {scroll:true});
    if(this.hasAttribute('sync-url')) window.addEventListener('hashchange', () => {
      const u = this.readUrl();
      if(u.org && u.org !== this.org.selected){ this.showTab('org', false); this.openOrg(u.org, {scroll:true}); }
      if(u.plc && u.plc !== this.pl.selected){ this.showTab('plc', false); this.openPl(u.plc, {scroll:true}); }
    });
  }

  /* ---------------------------------------------------------------- wiring */
  wire(){
    const $ = this.$;
    $('tab-org').addEventListener('click', () => this.showTab('org', true));
    $('tab-plc').addEventListener('click', () => this.showTab('plc', true));
    this.shadowRoot.querySelector('.tabs').addEventListener('keydown', e => {
      if(e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
      e.preventDefault();
      this.showTab(this.tab === 'org' ? 'plc' : 'org', true); this.$('tab-' + this.tab).focus();
    });
    let t1 = null, t2 = null;
    $('orgQ').addEventListener('input', () => { clearTimeout(t1); t1 = setTimeout(() => this.applyOrg(), 90); });
    $('plQ').addEventListener('input', () => { clearTimeout(t2); t2 = setTimeout(() => this.applyPl(), 120); });
    for(const id of ['orgCountry', 'orgRole', 'orgRevoked']) $(id).addEventListener('change', () => this.applyOrg());
    for(const id of ['plCountry', 'plInForce']) $(id).addEventListener('change', () => this.applyPl());
    $('plDay').addEventListener('change', () => { if(!$('plDay').value) $('plDay').value = localIso(); $('plInForce').checked = true; this.applyPl(); });
    this.wireList('org', $('orgQ'), $('orgList'), code => this.openOrg(code));
    this.wireList('plc', $('plQ'), $('plList'), code => this.openPl(code));
    $('orgQ').addEventListener('keydown', e => { if(e.key === 'Enter' && this.org.results[0]){ e.preventDefault(); this.openOrg(this.org.results[0].rec.code); } });
    $('plQ').addEventListener('keydown', e => {
      if(e.key !== 'Enter') return;
      e.preventDefault();
      const q = $('plQ').value.trim();
      if(this.pl.results[0]) this.openPl(this.pl.results[0].rec.code);
      else if(this.pl.status !== 'ready' && /^[A-Za-z]{2}[0-9A-Za-z]{3,}$/.test(q)) this.openPl(q.toUpperCase());   // a full code needs no index
    });
    $('orgXlsAll').addEventListener('click', () => this.downloadOrgs(true));
    $('orgXlsShown').addEventListener('click', () => this.downloadOrgs(false));
    $('plXls').addEventListener('click', () => this.downloadPls());
    /* Detail panels: copy buttons, cross-links, "back" on narrow layouts. */
    this.shadowRoot.addEventListener('click', e => {
      const b = e.target.closest('button'); if(!b) return;
      if(b.dataset.copy){ this.copy(b, b.dataset.copy); }
      else if(b.dataset.openPlc){ this.showTab('plc', false); this.openPl(b.dataset.openPlc, {scroll:true}); }
      else if(b.dataset.openOrg){ this.showTab('org', false); this.loadOrgs().then(() => this.openOrg(b.dataset.openOrg, {scroll:true})); }
      else if(b.dataset.back){ this.$(b.dataset.back + 'Split').classList.remove('open'); const r = this.$(b.dataset.back === 'org' ? 'orgList' : 'plList').querySelector('[aria-current="true"]'); if(r) r.focus(); }
      else if(b.dataset.showManaged){ this.showManaged(b.dataset.showManaged); }
      else if(b.dataset.clearManaged !== undefined){ this.pl.managedBy = null; this.applyPl(); }
      else if(b.dataset.retry === 'org'){ this.org.status = 'idle'; this.loadOrgs(); }
      else if(b.dataset.retry === 'plc'){ this.pl.status = 'idle'; this.loadPls(); }
      else if(b.dataset.more){ const s = b.dataset.more === 'org' ? this.org : this.pl; s.shown += this.pageSize; b.dataset.more === 'org' ? this.renderOrgList() : this.renderPlList(); }
    });
  }
  /* Results are buttons in a list: ↑/↓ move, Home/End jump, Esc goes back to the search box. */
  wireList(kind, input, list, open){
    input.addEventListener('keydown', e => { if(e.key === 'ArrowDown'){ const f = list.querySelector('.row'); if(f){ e.preventDefault(); f.focus(); } } });
    list.addEventListener('click', e => { const r = e.target.closest('.row'); if(r) open(r.dataset.code); });
    list.addEventListener('keydown', e => {
      const rows = [...list.querySelectorAll('.row')], i = rows.indexOf(this.shadowRoot.activeElement);
      if(i < 0) return;
      const go = j => { e.preventDefault(); rows[Math.max(0, Math.min(rows.length - 1, j))].focus(); };
      if(e.key === 'ArrowDown') go(i + 1); else if(e.key === 'ArrowUp'){ if(i === 0){ e.preventDefault(); input.focus(); } else go(i - 1); }
      else if(e.key === 'Home') go(0); else if(e.key === 'End') go(rows.length - 1);
      else if(e.key === 'Escape'){ e.preventDefault(); input.focus(); }
    });
  }
  showTab(tab, user){
    this.tab = tab;
    for(const t of ['org', 'plc']){
      const on = t === tab;
      this.$('tab-' + t).setAttribute('aria-selected', String(on)); this.$('tab-' + t).tabIndex = on ? 0 : -1;
      this.$('panel-' + t).hidden = !on;
    }
    if(tab === 'plc') this.loadPls();
    if(user && this.hasAttribute('sync-url')) this.writeUrl(tab === 'org' ? (this.org.selected ? {org:this.org.selected} : {tab:'org'}) : (this.pl.selected ? {plc:this.pl.selected} : {tab:'plc'}));
  }

  /* ---------------------------------------------------------------- organisations */
  loadOrgs(){
    if(this.org.status === 'loading' || this.org.status === 'ready') return this.org.promise;
    this.org.status = 'loading'; this.renderOrgList();
    this.org.promise = (async () => {
      try{
        this.ensureLabels();   // in parallel; the list does not wait for them
        const rows = await shared(this.endpoints.ocr, C.ORG_INDEX_QUERY, 90);
        this.org.items = rows.map(C.orgRecord).map(rec => ({rec, keys:C.orgKeys(rec)}));
        this.org.byCode = new Map(this.org.items.map(it => [it.rec.code, it.rec]));
        this.org.fetched = new Date();
        this.org.status = 'ready';
        this.fillOrgFilters();
        this.$('orgTotal').textContent = fmt(this.org.items.length);
        this.$('orgXlsAll').disabled = false;
        if(this.pl.selected) this.renderPlDetail();   // company names can now be shown
      }catch(err){ this.org.status = 'error'; this.org.error = err; }
      this.applyOrg();
    })();
    return this.org.promise;
  }
  /* Labels of the domains of activity and of countries. The register is usable without them, but the
     Excel's "Domains of Activity" is not, so a failure is retried once now and again before a download. */
  ensureLabels(){
    if(this.org.roleLabel.size) return Promise.resolve(true);
    if(this._labels) return this._labels;
    const once = () => shared(this.endpoints.ocr, C.OCR_LABELS_QUERY, 60);
    this._labels = once().catch(() => once()).then(rows => {
      const {role, country} = C.labelMaps(rows);
      this.org.roleLabel = role; this.org.countryLabel = country;
      if(this.org.status === 'ready'){ this.fillOrgFilters(); this.renderOrgList(); this.renderOrgDetail(); }
      return true;
    }).catch(() => false).finally(() => { this._labels = null; });
    return this._labels;
  }
  fillOrgFilters(){
    const byCountry = new Map(), byRole = new Map();
    for(const {rec} of this.org.items){
      if(rec.country) byCountry.set(rec.country, (byCountry.get(rec.country) || 0) + 1);
      for(const r of rec.roles) byRole.set(r, (byRole.get(r) || 0) + 1);
    }
    this.$('orgCountry').innerHTML = '<option value="">All countries</option>' + [...byCountry].map(([c, n]) => [this.countryName(c), c, n])
      .sort((a, b) => a[0].localeCompare(b[0], 'en')).map(([l, c, n]) => `<option value="${esc(c)}">${esc(l)} (${fmt(n)})</option>`).join('');
    this.$('orgRole').innerHTML = '<option value="">All domains of activity</option>' + [...byRole].map(([r, n]) => [this.roleName(r), r, n])
      .sort((a, b) => a[0].localeCompare(b[0], 'en')).map(([l, r, n]) => `<option value="${esc(r)}">${esc(l)} (${fmt(n)})</option>`).join('');
  }
  applyOrg(){
    const q = this.$('orgQ').value.trim(), country = this.$('orgCountry').value, role = this.$('orgRole').value, revoked = this.$('orgRevoked').checked;
    this.org.q = q;
    this.org.results = this.org.status !== 'ready' ? [] : C.search(this.org.items, q, C.scoreOrg,
      o => (!country || o.country === country) && (!role || o.roles.includes(role)) && (!revoked || !!o.revoked),
      /* equal scores: the tighter match first ("Sncf Réseau" before "SNCF Etoile d'Amiens"); A to Z when browsing */
      (a, b) => (q ? a.name.length - b.name.length : 0) || C.byName(a, b));
    this.org.filtered = !!(country || role || revoked);
    this.org.shown = this.pageSize;
    this.renderOrgList();
  }
  renderOrgList(){
    const s = this.org, list = this.$('orgList');
    if(s.status === 'loading' || s.status === 'idle'){
      this.$('orgCount').innerHTML = '<span class="spin" aria-hidden="true"></span>Loading the organisation codes…';
      list.innerHTML = '<div class="skel"></div><div class="skel" style="width:80%"></div><div class="skel" style="width:90%"></div><div class="skel" style="width:70%"></div>';
      this.renderOrgDetail(); return;
    }
    if(s.status === 'error'){
      this.$('orgCount').textContent = '';
      list.innerHTML = `<div class="error" role="alert">The organisation codes could not be read. ${esc(s.error && s.error.message)}<br><button type="button" class="btn" data-retry="org">Try again</button></div>`;
      this.renderOrgDetail(); return;
    }
    const n = s.results.length, total = s.items.length;
    this.$('orgCount').innerHTML = s.q || s.filtered
      ? `<b>${fmt(n)}</b> of ${fmt(total)} organisations${s.q ? ` match “${esc(s.q)}”` : ''}`
      : `<b>${fmt(total)}</b> organisations, A to Z — type to search`;
    this.$('orgXlsShown').disabled = !n;
    this.$('orgXlsShown').querySelector('span').textContent = `Excel — ${n === total ? 'these results' : fmt(n) + ' result' + (n === 1 ? '' : 's')}`;
    if(!n){ list.innerHTML = `<div class="empty">No organisation matches${s.q ? ` “${esc(s.q)}”` : ''}${s.filtered ? ' with these filters' : ''}.<br>Try part of the name, the acronym, or a 4-character code.</div>`; return; }
    const shown = s.results.slice(0, s.shown);
    list.innerHTML = '<ul role="list" aria-label="Organisations">' + shown.map(({rec:o, why}) => `<li><button type="button" class="row" data-code="${esc(o.code)}" aria-current="${o.code === s.selected}">
      <span class="code">${hl(o.code, why === 'code' ? s.q : '')}</span>
      <span><span class="nm">${hl(o.name, s.q)}</span>${o.acronym ? `<span class="sub">${hl(o.acronym, s.q)}</span>` : ''}${
        why === 'revoked code' ? `<span class="tag warn">held revoked code ${esc(o.revoked)}</span>` : why === 'second code' ? `<span class="tag info">second code ${esc(o.secondCode)}</span>` : ''}</span>
      <span class="cty">${esc(this.countryName(o.country))}</span></button></li>`).join('') + '</ul>' +
      (n > s.shown ? `<button type="button" class="more" data-more="org">Show ${fmt(Math.min(this.pageSize, n - s.shown))} more of ${fmt(n - s.shown)}</button>` : '');
  }
  openOrg(code, {scroll} = {}){
    this.org.selected = code;
    this.$('orgSplit').classList.add('open');
    this.renderOrgList(); this.renderOrgDetail();
    const row = this.$('orgList').querySelector(`.row[data-code="${CSS.escape(code)}"]`);
    if(row && scroll) row.scrollIntoView({block:'nearest'});
    if(this.hasAttribute('sync-url')) this.writeUrl({org:code});
    this.emit('organisation', code);
    if(!this.org.managed.has(code)) this.loadManaged(code);
  }
  async loadManaged(code){
    this.org.managed.set(code, {status:'loading'});
    try{
      const rows = await C.sparqlCsv(this.endpoints.rinf, C.managedLocationsQuery(code), {timeoutS:60});
      this.org.managed.set(code, {status:'ready', rows:rows.map(r => ({code:r.code, name:C.locationName(r.code, r.name, r.label), country:r.country}))});
    }catch(err){ this.org.managed.set(code, {status:'error', error:err}); }
    if(this.org.selected === code) this.renderOrgDetail();
  }
  renderOrgDetail(){
    const el = this.$('orgDetail'), code = this.org.selected;
    if(!code){
      el.innerHTML = `<div class="placeholder">${ICON.pick}Pick an organisation to see its code, address, domains of activity and the primary locations it manages.
        <p class="note">Tip: search for an old, revoked code to find who held it.</p></div>`; return;
    }
    const o = this.org.byCode.get(code);
    if(!o){
      el.innerHTML = this.org.status === 'ready' ? `<div class="placeholder">No organisation code ${esc(code)} in OCR-KG.</div>`
        : '<div class="placeholder"><span class="spin"></span>Loading…</div>'; return;
    }
    const dd = (label, value, html, none = 'not published') => `<dt>${esc(label)}</dt>` + (value ? `<dd>${html ? value : esc(value)}</dd>` : `<dd class="na">${none}</dd>`);
    const address = [o.street, [o.zip, o.city].filter(Boolean).join(' '), this.countryName(o.country)].filter(Boolean).map(esc).join('<br>');
    const web = o.website ? `<a href="${esc(/^https?:\/\//i.test(o.website) ? o.website : 'https://' + o.website)}" target="_blank" rel="noopener">${esc(o.website)}</a>` : '';
    const m = this.org.managed.get(code);
    let managed = '';
    if(!m || m.status === 'loading') managed = '<p class="note"><span class="spin"></span>Looking in RINF…</p>';
    else if(m.status === 'error') managed = `<p class="note">RINF could not be read (${esc(m.error.message)}).</p>`;
    else if(!m.rows.length) managed = '<p class="note">RINF names it as manager of no primary location.</p>';
    else managed = `<p class="note" style="margin-top:0">${fmt(m.rows.length)} primary location code${m.rows.length === 1 ? '' : 's'} name it as infrastructure manager.</p>
      <div class="chips">${m.rows.slice(0, 18).map(r => `<button type="button" class="chip" data-open-plc="${esc(r.code)}"><span class="code">${esc(r.code)}</span> ${esc(r.name)}</button>`).join('')}</div>
      <p style="margin:10px 0 0"><button type="button" class="btn" data-show-managed="${esc(code)}">Show all ${fmt(m.rows.length)} in Primary location codes →</button></p>`;
    el.innerHTML = `<button type="button" class="btn back" data-back="org">← Results</button>
      <div class="dhead"><span class="big">${esc(o.code)}</span><button type="button" class="copy" data-copy="${esc(o.code)}" aria-label="Copy the code ${esc(o.code)}">Copy</button>
        ${o.revoked ? `<span class="tag warn">also held ${esc(o.revoked)}, revoked</span>` : ''}</div>
      <h3>${esc(o.name)}</h3>${o.acronym ? `<p class="acr">${esc(o.acronym)}</p>` : ''}
      <dl class="kv">
        ${dd('Second code', o.secondCode, false, 'none')}
        ${dd('Allocation date', o.allocated ? longDate(o.allocated) : '')}
        ${dd('Address', address, true)}
        ${dd('Website', web, true)}
        ${dd('VAT number', o.vat)}
        ${dd('Legal number', o.legal)}
        ${o.revoked ? dd('Revoked code', `<span class="code">${esc(o.revoked)}</span>${o.revokedAt ? ' — revoked ' + esc(longDate(o.revokedAt)) : ''}`, true) : ''}
      </dl>
      <div class="section"><h4>Domains of activity</h4>${o.roles.length
        ? `<div class="chips">${o.roles.map(r => [this.roleName(r), r]).sort((a, b) => a[0].localeCompare(b[0])).map(([l]) => `<span class="tag">${esc(l)}</span>`).join('')}</div>`
        : '<p class="note" style="margin:0">None published.</p>'}</div>
      <div class="section"><h4>Primary locations it manages</h4>${managed}</div>
      <div class="links"><a href="${esc(C.resourceUrl(o.iri, 'OCR-KG'))}" target="_blank" rel="noopener">Open in GraphDB</a>
        <span>Not published in OCR-KG: e-mail, phone, code type (organisation or RICS).</span></div>`;
  }
  showManaged(code){
    const m = this.org.managed.get(code), o = this.org.byCode.get(code);
    if(!m || m.status !== 'ready') return;
    this.pl.managedBy = {code, name:o ? o.name : code, codes:new Set(m.rows.map(r => r.code))};
    this.showTab('plc', false);
    this.$('plQ').value = '';
    this.applyPl();
    this.$('plQ').focus();
  }
  async downloadOrgs(all){
    const s = this.org, btn = this.$(all ? 'orgXlsAll' : 'orgXlsShown');
    const recs = all ? s.items.map(it => it.rec) : s.results.map(r => r.rec);
    const filters = [s.q && `matching “${s.q}”`, this.$('orgCountry').value && 'in ' + this.countryName(this.$('orgCountry').value),
      this.$('orgRole').value && 'with the domain “' + this.roleName(this.$('orgRole').value) + '”', this.$('orgRevoked').checked && 'with a revoked code'].filter(Boolean);
    await this.busy(btn, async () => {
      const labelled = await this.ensureLabels();
      const blob = await C.buildXlsx(C.orgWorkbook(recs, {roleLabel:id => this.roleName(id), countryLabel:c => this.countryName(c),
        fetched:s.fetched, scope:all ? 'Every organisation code' : 'Organisation codes ' + (filters.join(', ') || '(all)'),
        queries:[C.ORG_INDEX_QUERY, C.OCR_LABELS_QUERY], unlabelled:!labelled}));
      this.save(blob, `ERA_OrganisationCodes_${all ? '' : 'selection_'}${localIso()}.xlsx`);
    });
  }

  /* ---------------------------------------------------------------- primary locations */
  loadPls(){
    if(this.pl.status === 'loading' || this.pl.status === 'ready') return this.pl.promise;
    this.pl.status = 'loading'; this.renderPlList();
    this.pl.promise = (async () => {
      try{
        const [rows, graphs] = await Promise.all([
          shared(this.endpoints.rinf, C.PL_INDEX_QUERY, 180),
          shared(this.endpoints.rinf, C.GRAPH_COUNTRIES_QUERY, 60).catch(() => []),
        ]);
        const graphCountry = new Map(graphs.map(g => [g.graph, g.country]));
        /* One entry per code: a code in two countries (ES04313 is French and Spanish) is listed once, under both. */
        const byCode = new Map();
        for(const r of rows){
          const rec = C.plIndexRecord(r, graphCountry), had = byCode.get(rec.code);
          if(!had){ rec.countries = rec.country ? [rec.country] : []; byCode.set(rec.code, rec); continue; }
          if(rec.country && !had.countries.includes(rec.country)) had.countries.push(rec.country);
          if(!had.name && rec.name) Object.assign(had, {name:rec.name, nameFromOp:rec.nameFromOp});
          for(const w of rec.windows) if(!had.windows.some(x => x.b === w.b && x.e === w.e)) had.windows.push(w);
        }
        this.pl.items = [...byCode.values()].map(rec => ({rec, keys:C.plKeys(rec)}));
        this.pl.codes = new Set(byCode.keys());
        this.pl.status = 'ready';
        const byCountry = new Map();
        for(const {rec} of this.pl.items) for(const c of rec.countries) byCountry.set(c, (byCountry.get(c) || 0) + 1);
        this.$('plCountry').innerHTML = '<option value="">All countries</option>' + [...byCountry].map(([c, n]) => [this.countryName(c), c, n])
          .sort((a, b) => a[0].localeCompare(b[0], 'en')).map(([l, c, n]) => `<option value="${esc(c)}">${esc(l)} (${fmt(n)})</option>`).join('');
        this.$('plTotal').textContent = fmt(this.pl.codes.size);
      }catch(err){ this.pl.status = 'error'; this.pl.error = err; }
      this.applyPl();
    })();
    return this.pl.promise;
  }
  applyPl(){
    const q = this.$('plQ').value.trim(), country = this.$('plCountry').value, day = this.$('plDay').value || localIso(), only = this.$('plInForce').checked, mb = this.pl.managedBy;
    Object.assign(this.pl, {q, day, only});
    this.pl.results = this.pl.status !== 'ready' ? [] : C.search(this.pl.items, q, C.scorePl,
      p => (!country || p.countries.includes(country)) && (!only || C.inForce(p.windows, day)) && (!mb || mb.codes.has(p.code)),
      (a, b) => (q ? a.name.length - b.name.length : 0) || natural(a.code, b.code));
    this.pl.filtered = !!(country || only || mb);
    this.pl.shown = this.pageSize;
    this.$('plManaged').innerHTML = mb ? `<span class="filterChip">Managed by ${esc(mb.code)} ${esc(mb.name)}<button type="button" data-clear-managed aria-label="Remove the manager filter">×</button></span>` : '';
    this.renderPlList();
  }
  renderPlList(){
    const s = this.pl, list = this.$('plList');
    if(s.status === 'loading' || s.status === 'idle'){
      this.$('plCount').innerHTML = '<span class="spin" aria-hidden="true"></span>Loading the primary location codes (about 15 s, once)…';
      list.innerHTML = '<div class="loading">The index of every code is read once, so that search is then instant.<br>A full code, typed and entered, opens straight away.</div>' +
        '<div class="skel"></div><div class="skel" style="width:85%"></div><div class="skel" style="width:75%"></div>';
      this.$('plXls').disabled = true; this.renderPlDetail(); return;
    }
    if(s.status === 'error'){
      this.$('plCount').textContent = '';
      list.innerHTML = `<div class="error" role="alert">The primary location codes could not be read. ${esc(s.error && s.error.message)}<br><button type="button" class="btn" data-retry="plc">Try again</button></div>`;
      this.$('plXls').disabled = true; this.renderPlDetail(); return;
    }
    const n = s.results.length, total = s.items.length, today = localIso();
    this.$('plCount').innerHTML = s.q || s.filtered
      ? `<b>${fmt(n)}</b> of ${fmt(total)} primary locations${s.q ? ` match “${esc(s.q)}”` : ''}${s.only ? ' in force on ' + esc(longDate(s.day)) : ''}`
      : `<b>${fmt(total)}</b> primary locations — type a name or a code`;
    this.$('plXls').disabled = !n;
    this.$('plXls').title = n > PL_EXCEL_MAX ? `The first ${fmt(PL_EXCEL_MAX)}; for whole countries, use the Primary Locations extractor (plc-extraction.html)` : 'Every field of these primary locations, as on the Reference Data Portal';
    this.$('plXls').querySelector('span').textContent = n > PL_EXCEL_MAX ? `Excel — first ${fmt(PL_EXCEL_MAX)}` : `Excel — ${fmt(n)} result${n === 1 ? '' : 's'}`;
    if(!n){ list.innerHTML = `<div class="empty">No primary location matches${s.q ? ` “${esc(s.q)}”` : ''}${s.filtered ? ' with these filters' : ''}.<br>Try part of the name, or a code such as AT01001.</div>`; return; }
    const status = w => { if(!w.length || C.inForce(w, today)) return ''; const past = w.every(x => x.e && x.e < today);
      return past ? `<span class="tag warn">ended ${esc(longDate(w[w.length - 1].e))}</span>` : `<span class="tag info">from ${esc(longDate(w[0].b))}</span>`; };
    list.innerHTML = '<ul role="list" aria-label="Primary locations">' + s.results.slice(0, s.shown).map(({rec:p}) => `<li><button type="button" class="row" data-code="${esc(p.code)}" aria-current="${p.code === s.selected}">
      <span class="code">${hl(p.code, s.q)}</span>
      <span><span class="nm">${p.name ? hl(p.name, s.q) : '<i>no name in RINF</i>'}</span>${p.nameFromOp ? '<span class="sub">name of its operational point</span>' : ''}${status(p.windows)}</span>
      <span class="cty">${esc(p.countries.map(c => this.countryName(c)).join(', '))}</span></button></li>`).join('') + '</ul>' +
      (n > s.shown ? `<button type="button" class="more" data-more="plc">Show ${fmt(Math.min(this.pageSize, n - s.shown))} more of ${fmt(n - s.shown)}</button>` : '');
  }
  async openPl(code, {scroll} = {}){
    this.pl.selected = code;
    this.$('plSplit').classList.add('open');
    if(this.pl.status === 'ready') this.renderPlList();
    const row = this.$('plList').querySelector(`.row[data-code="${CSS.escape(code)}"]`);
    if(row && scroll) row.scrollIntoView({block:'nearest'});
    if(this.hasAttribute('sync-url')) this.writeUrl({plc:code});
    this.emit('location', code);
    if(!this.pl.details.has(code)){
      this.pl.details.set(code, {status:'loading'});
      this.renderPlDetail();
      try{
        const rows = await C.sparqlCsv(this.endpoints.rinf, C.plDetailQuery([code]), {timeoutS:60});
        this.pl.details.set(code, rows.length ? {status:'ready', rec:C.plDetailRecord(rows[0])} : {status:'missing'});
      }catch(err){ this.pl.details.set(code, {status:'error', error:err}); }
    }
    if(this.pl.selected === code) this.renderPlDetail();
  }
  renderPlDetail(){
    const el = this.$('plDetail'), code = this.pl.selected;
    if(!code){ el.innerHTML = `<div class="placeholder">${ICON.pick}Pick a primary location to see every field RINF publishes for it: validity, manager, flags, position and the operational points that use it.</div>`; return; }
    const d = this.pl.details.get(code);
    if(!d || d.status === 'loading'){ el.innerHTML = `<div class="placeholder"><span class="spin"></span>Reading ${esc(code)} from RINF…</div>`; return; }
    if(d.status === 'error'){ el.innerHTML = `<div class="placeholder error">${esc(code)} could not be read: ${esc(d.error.message)}</div>`; this.pl.details.delete(code); return; }
    if(d.status === 'missing'){ el.innerHTML = `<div class="placeholder">RINF has no primary location ${esc(code)}.</div>`; return; }
    const p = d.rec, w = p.windows;
    const flag = v => v === true ? 'Yes' : v === false ? 'No' : v === null ? 'Yes and No (its resources disagree)' : '';
    const dd = (label, value, html) => `<dt>${esc(label)}</dt>` + (value !== '' && value !== null && value !== undefined ? `<dd>${html ? value : esc(value)}</dd>` : '<dd class="na">not published</dd>');
    const company = p.im.map(c => { const o = this.org.byCode.get(c);
      return `<button type="button" class="chip" data-open-org="${esc(c)}"><span class="code">${esc(c)}</span> ${esc(o ? o.name : (this.org.status === 'ready' ? 'not in OCR-KG' : '…'))}</button>`; }).join(' ');
    const src = {own:'', label:' (from its label)', op:' (the name of its operational point: RINF gives the location none)'}[p.nameSource] || '';
    const pos = p.lat !== null ? `${p.lat.toFixed(6)}, ${p.lon.toFixed(6)} · <a href="https://www.openstreetmap.org/?mlat=${p.lat}&mlon=${p.lon}#map=16/${p.lat}/${p.lon}" target="_blank" rel="noopener">map</a>` : '';
    el.innerHTML = `<button type="button" class="btn back" data-back="pl">← Results</button>
      <div class="dhead"><span class="big">${esc(p.code)}</span><button type="button" class="copy" data-copy="${esc(p.code)}" aria-label="Copy the code ${esc(p.code)}">Copy</button>
        ${w.length && !C.inForce(w, localIso()) ? '<span class="tag warn">not in force today</span>' : ''}</div>
      <h3>${esc(p.name) || '<i>no name in RINF</i>'}</h3>
      <dl class="kv">
        ${dd('Country', p.countries.map(c => this.countryName(c)).join(', '))}
        ${dd('Start validity', w.length && w[0].b ? longDate(w[0].b) : (w.length ? 'open' : ''))}
        ${dd('End validity', w.length && w[w.length - 1].e ? longDate(w[w.length - 1].e) : (w.length ? 'open' : ''))}
        ${dd('Company', company, true)}
        ${dd('Location name', p.name ? esc(p.name) + (src ? `<span class="sub">${esc(src.trim())}</span>` : '') : '', true)}
        ${dd('Location name ASCII', p.nameAscii)}
        ${dd('NUTS code', p.nuts.join(', '))}
        ${dd('Container handling', flag(p.container))}
        ${dd('Handover point', flag(p.handover))}
        ${dd('Freight possible', flag(p.freight))}
        ${dd('Passenger possible', flag(p.passenger))}
        ${dd('Latitude, longitude', pos, true)}
      </dl>
      ${w.length > 1 ? `<p class="note">${w.length} validity windows: ${w.map(x => esc((x.b || '…') + ' → ' + (x.e || '…'))).join('; ')}.</p>` : ''}
      <div class="section"><h4>Operational points using it</h4>${p.ops.length
        ? `<div class="chips">${p.ops.slice(0, 24).map(([id, n]) => `<span class="tag"><span class="code">${esc(id)}</span> ${esc(n)}</span>`).join('')}</div>${p.ops.length > 24 ? `<p class="note">and ${fmt(p.ops.length - 24)} more.</p>` : ''}`
        : '<p class="note" style="margin:0">None points to it with era:primaryLocation.</p>'}</div>
      <div class="links">${p.iris.slice(0, 3).map((iri, i) => `<a href="${esc(C.resourceUrl(iri, 'rinf-plus'))}" target="_blank" rel="noopener">Open in GraphDB${p.iris.length > 1 ? ' (' + (i + 1) + ')' : ''}</a>`).join('')}
        <span>Dataset ${esc(p.graphs.join(', ') || '—')}. Not in RINF: freight and passenger validity, free text, added by and when.</span></div>`;
  }
  async downloadPls(){
    const s = this.pl, btn = this.$('plXls');
    const codes = s.results.map(r => r.rec.code).slice(0, PL_EXCEL_MAX);
    await this.busy(btn, async label => {
      if(this.org.status !== 'ready') await this.loadOrgs();
      let done = 0;
      const parts = await C.pooled(Array.from({length:Math.ceil(codes.length / 200)}, (_, i) => async () => {
        const rows = await C.sparqlCsv(this.endpoints.rinf, C.plDetailQuery(codes.slice(i * 200, i * 200 + 200)), {timeoutS:120});
        done += rows.length; label.textContent = `Preparing… ${fmt(done)} of ${fmt(codes.length)}`;
        return rows;
      }), 4);
      const byCode = new Map(parts.flat().map(r => [r.code, C.plDetailRecord(r)]));
      const recs = codes.map(c => byCode.get(c)).filter(Boolean);
      const scope = ['Primary location codes', s.q && `matching “${s.q}”`, this.$('plCountry').value && 'in ' + this.countryName(this.$('plCountry').value),
        s.only && 'in force on ' + s.day, s.managedBy && 'managed by ' + s.managedBy.code].filter(Boolean).join(' ');
      const blob = await C.buildXlsx(C.plWorkbook(recs, {orgName:c => (this.org.byCode.get(c) || {}).name || '', countryLabel:c => this.countryName(c),
        scope, queries:[C.plDetailQuery(codes.slice(0, Math.min(3, codes.length))).replace(/VALUES \?code \{[^}]*\}/, 'VALUES ?code { … the codes listed … }')]}));
      this.save(blob, `ERA_PrimaryLocationCodes_${localIso()}.xlsx`);
    });
  }

  /* ---------------------------------------------------------------- helpers */
  /* A button that makes a file: disabled and saying so while it works; a failure is shown, not lost. */
  async busy(btn, run){
    const span = btn.querySelector('span'), was = span.textContent;
    btn.disabled = true; btn.setAttribute('aria-busy', 'true'); span.textContent = 'Preparing…';
    try{ await run(span); }
    catch(err){
      const b = document.createElement('div');
      b.className = 'banner'; b.setAttribute('role', 'alert'); b.textContent = 'The Excel file could not be made: ' + err.message;
      btn.closest('.panel').prepend(b); setTimeout(() => b.remove(), 12000);
    }finally{ btn.disabled = false; btn.removeAttribute('aria-busy'); span.textContent = was; }
  }
  save(blob, name){
    const url = URL.createObjectURL(blob), a = document.createElement('a');
    a.href = url; a.download = name; a.hidden = true;
    this.shadowRoot.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }
  async copy(btn, text){
    const was = btn.textContent;
    try{ await navigator.clipboard.writeText(text); btn.textContent = 'Copied'; }catch{ btn.textContent = 'Select it'; }
    setTimeout(() => { btn.textContent = was; }, 1500);
  }
  /* detail: {kind, code, name}. The name is what the element knows when the record opens: an organisation's
     always; a location's when the index or its record has been read, '' otherwise. */
  emit(kind, code){
    let name = '';
    if(kind === 'organisation') name = (this.org.byCode.get(code) || {}).name || '';
    else{
      const d = this.pl.details.get(code), it = this.pl.items.find(x => x.rec.code === code);
      name = (d && d.rec && d.rec.name) || (it && it.rec.name) || '';
    }
    this.dispatchEvent(new CustomEvent('erc-select', {detail:{kind, code, name}, bubbles:true, composed:true}));
  }
  readUrl(){
    if(!this.hasAttribute('sync-url')) return {};
    const p = new URLSearchParams(location.hash.slice(1));
    const ok = v => v && /^[A-Za-z0-9_.-]{1,40}$/.test(v) ? v : '';
    return {org:ok(p.get('org')), plc:ok(p.get('plc')), tab:p.get('plc') ? 'plc' : p.get('org') ? 'org' : (p.get('tab') === 'plc' ? 'plc' : p.get('tab') === 'org' ? 'org' : '')};
  }
  writeUrl(o){ history.replaceState(null, '', '#' + new URLSearchParams(o).toString()); }
}

if(!customElements.get('era-reference-codes')) customElements.define('era-reference-codes', EraReferenceCodes);
export {EraReferenceCodes};
