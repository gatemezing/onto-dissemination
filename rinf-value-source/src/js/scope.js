/* ------------------------------------------------------------------ *
 * Scope
 * ------------------------------------------------------------------ */
const chosen = new Set();   // country codes currently ticked

/* What the user asked for, kept apart from what is currently possible.
   Both options get disabled in situations that make them meaningless (one
   country, or a parameter with no path to a section of line). Without
   remembering the intent, a box switched off by such a rule would stay off
   after the rule stopped applying — selecting more countries would silently
   leave the breakdown out. */
let prefBreakdown = true;
let prefDetail = true;

function chosenCountries(){
  return COUNTRIES.filter(c => chosen.has(c.c));
}
function isAll(){ return chosen.size === COUNTRIES.length; }

function renderCountryGrid(){
  $('countryGrid').innerHTML = COUNTRIES.map(c =>
    '<label class="cy' + (chosen.has(c.c) ? ' on' : '') + '" data-c="' + c.c + '">' +
      '<input type="checkbox"' + (chosen.has(c.c) ? ' checked' : '') + ' value="' + c.c + '">' +
      '<span class="nm">' + esc(c.l) + '</span>' +
      '<span class="ds" title="' + c.g.length + ' national dataset' + (c.g.length > 1 ? 's' : '') + '">' +
        c.c + '</span>' +
    '</label>').join('');
}

function setChosen(codes){
  chosen.clear();
  codes.forEach(c => { if(BY_CODE[c]) chosen.add(c); });
  renderCountryGrid();
  updateScopeUI();
}

function updateScopeUI(){
  const n = chosen.size;
  const names = chosenCountries().map(c => c.l);
  const datasets = chosenCountries().reduce((a, c) => a + c.g.length, 0);
  $('countrySummary').textContent =
    n === 0 ? 'No country selected — pick at least one'
    : isAll() ? 'All ' + n + ' countries in RINF · ' + datasets + ' national datasets'
    : n + (n === 1 ? ' country' : ' countries') + ' · ' + datasets +
      (datasets === 1 ? ' dataset' : ' datasets') + ' · ' +
      (n <= 4 ? names.join(', ') : names.slice(0, 3).join(', ') + ' +' + (n - 3) + ' more');

  // A per-country matrix only means anything with more than one country, and
  // only stays bounded for parameters with a modest number of distinct values.
  const bd = $('breakdown');
  // Disabled if any chosen parameter is too wide for a matrix.
  const tooWide = picked.some(e => e.v > BREAKDOWN_MAX);
  const tooFew = n < 2;
  bd.disabled = tooWide || tooFew;
  bd.checked = prefBreakdown && !bd.disabled;
  const lbl = bd.closest('.chk');
  lbl.style.opacity = bd.disabled ? '.5' : '';
  lbl.title = tooWide
    ? (isBulkPick()
        ? 'Unavailable: one or more of the selected parameters has too many distinct values RINF-wide for a per-country matrix.'
        : 'Unavailable: ' + picked.filter(e => e.v > BREAKDOWN_MAX).map(e => e.l || e.n).join(', ') +
          ' has too many distinct values RINF-wide for a per-country matrix.')
    : tooFew ? 'Select two or more countries to compare them.' : '';

  // The full-data sheet needs a resolved path from the parameter to a
  // section of line; 11 of the populated parameters have none.
  const dt = $('wantDetail');
  // Available as long as at least one chosen parameter has a path; the ones
  // without are skipped and named, rather than blocking the whole run.
  const withPath = picked.filter(e => e.loc);
  const without = picked.filter(e => e.s && !e.loc);
  const noPath = picked.length > 0 && withPath.length === 0;
  dt.disabled = noPath;
  dt.checked = prefDetail && !dt.disabled;
  const dlbl = dt.closest('.chk');
  dlbl.style.opacity = noPath ? '.5' : '';
  dlbl.title = noPath
    ? 'Unavailable: no chosen parameter has a known path to a section of line, so there are no start/end operational points to report.'
    : without.length && !isBulkPick() ? 'No path to a section of line for: ' + without.map(e => e.l || e.n).join(', ') +
      ' — those are skipped in the full-data sheet.'
    : without.length ? without.length + ' of the selected parameters have no path to a section of line and are skipped in the full-data sheet.'
    : '';

  $('runBtn').disabled = picked.length === 0 || n === 0;
  $('runBtn').textContent = picked.length > 1
    ? 'Extract distinct values for ' + picked.length + ' parameters'
    : 'Extract distinct values';

  // Offered only against a single country — running the whole catalogue
  // across several at once would multiply an already-heavy operation.
  const apRow = $('allParamsRow');
  apRow.hidden = n !== 1;
  if(n === 1){
    const countable = CATALOG.filter(x => x.s > 0).length;
    const cname = chosenCountries()[0].l;
    $('allParamsBtn').textContent = 'Extract every RINF parameter for ' + cname;
    $('allParamsNote').textContent = 'Runs all ' + fmt(countable) + ' RINF parameters that report any data at ' +
      'all, each as its own query, against ' + cname + ' alone — this can take a few minutes.';
  }
}

$('countryGrid').addEventListener('change', ev => {
  const box = ev.target.closest('input[type=checkbox]');
  if(!box) return;
  if(box.checked) chosen.add(box.value); else chosen.delete(box.value);
  box.closest('.cy').classList.toggle('on', box.checked);
  updateScopeUI();
});
$('selAll').addEventListener('click', () => setChosen(COUNTRIES.map(c => c.c)));
$('selNone').addEventListener('click', () => setChosen([]));
$('selInvert').addEventListener('click', () =>
  setChosen(COUNTRIES.filter(c => !chosen.has(c.c)).map(c => c.c)));
$('breakdown').addEventListener('change', ev => { prefBreakdown = ev.target.checked; updateScopeUI(); });
$('wantDetail').addEventListener('change', ev => { prefDetail = ev.target.checked; updateScopeUI(); });

/* "Extract every RINF parameter for this country" — every catalogue entry
   known to report data, run against the one selected country in one go.
   Bypasses the MAX_PARAMS cap on selectParam() deliberately: that cap exists
   to keep a hand-built multi-parameter pick affordable, not to block a
   single-country dump a reader explicitly asked for. */
$('allParamsBtn').addEventListener('click', () => {
  if(chosen.size !== 1) return;
  const cname = chosenCountries()[0].l;
  const withData = CATALOG.filter(x => x.s > 0);
  if(!confirm('Extract all ' + fmt(withData.length) + ' RINF parameters that report data, for ' + cname +
    ' alone?\n\nThis runs one query per parameter (plus a full-data query each if that option stays checked) ' +
    'and can take a few minutes.')) return;
  picked = withData.slice();
  renderSelected();
  updateScopeUI();
  hideRunPanels();
  setStatus('');
  runExtract();
});

