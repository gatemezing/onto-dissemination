/* ------------------------------------------------------------------ *
 * Init
 * ------------------------------------------------------------------ */
setChosen(['DEU']);
renderSelected();

const withData = CATALOG.filter(e => e.s > 0).length;
$('emptyCount').textContent = (CATALOG.length - withData) + ' parameters';
$('fMapNote').textContent = COUNTRIES.length + ' countries over ' + META.datasets +
  ' datasets, from ' + BY_CODE.BEL.g.length + ' for Belgium to ' + BY_CODE.ITA.g.length + ' for Italy';
$('fSnap').textContent = META.snapshot;
$('fCounts').textContent = CATALOG.length + ' current properties carry an era:rinfIndex, ' + withData +
  ' of them are populated somewhere in RINF; parameters marked owl:deprecated are excluded';

/* Retired parameters: excluded from the catalogue, but still present in the
   data. Showing which datasets carry them is the point &mdash; a reuser needs to
   know that querying only current parameters silently misses this. */
(function renderDeprecated(){
  const d = typeof DEPRECATED !== 'undefined' ? DEPRECATED : null;
  if(!d || !d.countries.length){ $('deprPanel').hidden = true; return; }
  $('deprSummary').textContent =
    '\u26a0 ' + d.countries.length + ' countries still publish ' + d.parameters.length +
    ' retired parameters \u2014 ' + fmt(d.distinctStatements) + ' statements. Show which.';
  $('deprTable').querySelector('thead').innerHTML =
    '<tr><th>Country</th><th>Datasets</th><th style="text-align:right">Statements</th>' +
    '<th>Retired parameters still published</th></tr>';
  $('deprTable').querySelector('tbody').innerHTML = d.countries.map(c =>
    '<tr><td>' + esc(c.l) + '</td><td>' + esc(c.g.join(', ')) + '</td>' +
    '<td class="num">' + fmt(c.s) + '</td>' +
    '<td class="params">' + c.p.map(esc).join(', ') + '</td></tr>').join('');
  const top = d.parameters.slice(0, 3).map(x => x.n + ' (' + fmt(x.s) + ')').join(', ');
  $('deprNote').textContent =
    'Most affected parameters: ' + top + '. Counted per national dataset the total is ' +
    fmt(d.datasetStatements) + ', higher than the ' + fmt(d.distinctStatements) +
    ' distinct statements because a resource published in two of a country\u2019s datasets is counted in each.';
})();

$('runBtn').addEventListener('click', runExtract);
$('countryGrid').addEventListener('change', () => { if(lastRun) hideRunPanels(); });
window.addEventListener('hashchange', applyHash);

updateScopeUI();
if(!applyHash()) paramSearch.focus();
