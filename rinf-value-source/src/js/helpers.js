
/* ------------------------------------------------------------------ *
 * Small helpers
 * ------------------------------------------------------------------ */
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt = n => Number(n).toLocaleString('en-GB');
function compact(n){
  if(n >= 1e6) return (n/1e6).toFixed(n >= 1e7 ? 0 : 1).replace('.0','') + 'M';
  if(n >= 1e3) return (n/1e3).toFixed(n >= 1e4 ? 0 : 1).replace('.0','') + 'k';
  return String(n);
}
const localName = u => String(u).replace(/^.*[\/#]/, '') || u;

const GRAPH_URI   = code => META.graphPrefix + code;
const COUNTRY_URI = code => META.countryPrefix + code;
const BY_CODE = Object.fromEntries(COUNTRIES.map(c => [c.c, c]));
const GRAPH_TO_COUNTRY = {};
COUNTRIES.forEach(c => c.g.forEach(g => { GRAPH_TO_COUNTRY[GRAPH_URI(g)] = c.c; }));
const ALL_GRAPHS = COUNTRIES.flatMap(c => c.g).concat(META.sharedExcluded);

/* A parameter is "breakdown-friendly" only if its RINF-wide distinct-value
   count is small enough that a value x dataset grouping stays bounded. */
const BREAKDOWN_MAX = 2000;
const DEFAULT_CAP   = 5000;
/* Full-data rows are wide; 50k keeps the download and the workbook sane
   while covering every parameter/country combination that is not itself
   an identifier-scale listing. */
const DETAIL_CAP    = 50000;
const HARD_CAP      = 50000;

