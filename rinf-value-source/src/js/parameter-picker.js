/* ------------------------------------------------------------------ *
 * Parameter combobox
 * ------------------------------------------------------------------ */
const paramSearch = $('paramSearch'), paramList = $('paramList');

function searchable(e){
  return (e._s || (e._s = (e.i.join(' ') + ' ' + e.n + ' ' + e.l + ' ' + e.u).toLowerCase()));
}
function matches(q){
  const showEmpty = $('showEmpty').checked;
  const pool = CATALOG.filter(e => showEmpty || e.s > 0);
  if(!q) return pool.slice(0, 60);
  const terms = q.toLowerCase().split(/\s+/).filter(Boolean);
  const scored = [];
  for(const e of pool){
    const hay = searchable(e);
    if(!terms.every(t => hay.includes(t))) continue;
    // rank: index prefix match first, then name prefix, then usage
    let score = 0;
    if(e.i.some(ix => ix.startsWith(q))) score += 1000;
    if(e.n.toLowerCase().startsWith(q)) score += 500;
    if(e.l.toLowerCase().startsWith(q)) score += 250;
    score += Math.min(100, Math.log10(e.s + 1) * 20);
    scored.push([score, e]);
  }
  scored.sort((a, b) => b[0] - a[0]);
  return scored.slice(0, 60).map(x => x[1]);
}
function valueChipText(e){
  if(!e.s) return 'no data';
  return fmt(e.v) + (e.v === 1 ? ' value' : ' values');
}
function renderList(){
  const q = paramSearch.value.trim();
  // Hide what is already chosen, so the list only offers something new.
  filtered = matches(q).filter(e => !picked.some(x => x.u === e.u));
  activeIdx = filtered.length ? 0 : -1;
  if(!filtered.length){
    paramList.innerHTML = '<div class="noHits">No RINF parameter matches “' + esc(q) + '”.' +
      ($('showEmpty').checked ? '' : '<br>Tip: tick “also show parameters with no data” to search all ' + CATALOG.length + '.') + '</div>';
  } else {
    paramList.innerHTML = filtered.map((e, i) =>
      '<div class="opt' + (i === activeIdx ? ' active' : '') + '" role="option" data-i="' + i + '" id="opt' + i + '"' +
        ' aria-selected="' + (i === activeIdx) + '">' +
        '<span class="ix">' + esc(e.i[0] || '—') + (e.i.length > 1 ? ' +' + (e.i.length - 1) : '') + '</span>' +
        '<span class="txt"><span class="nm">' + esc(e.l || e.n) + '</span>' +
        '<span class="sub">era:' + esc(e.n) + '</span></span>' +
        '<span class="vc' + (e.s ? '' : ' none') + '">' + esc(valueChipText(e)) + '</span>' +
      '</div>').join('');
  }
  paramList.hidden = false;
  paramSearch.setAttribute('aria-expanded', 'true');
  scrollActiveIntoView();
}
function scrollActiveIntoView(){
  const el = paramList.querySelector('.opt.active');
  if(el) el.scrollIntoView({block:'nearest'});
  paramSearch.setAttribute('aria-activedescendant', el ? el.id : '');
}
function closeList(){
  paramList.hidden = true;
  paramSearch.setAttribute('aria-expanded', 'false');
  paramSearch.removeAttribute('aria-activedescendant');
}
function selectParam(e){
  if(picked.some(x => x.u === e.u)){
    // Already chosen — treat a second pick as "show me this one" rather than
    // silently doing nothing.
    setStatus('“' + (e.l || e.n) + '” is already selected.', 'warn');
  } else if(picked.length >= MAX_PARAMS){
    setStatus('At most ' + MAX_PARAMS + ' parameters at a time — each one costs its own queries. Remove one first.', 'warn');
    return;
  } else {
    picked.push(e);
    setStatus('');
  }
  paramSearch.value = '';
  closeList();
  renderSelected();
  updateScopeUI();
  hideRunPanels();
}
function removeParam(uri){
  picked = picked.filter(e => e.u !== uri);
  renderSelected();
  updateScopeUI();
  hideRunPanels();
  setStatus('');
}
function clearAllParams(){
  picked = [];
  renderSelected();
  updateScopeUI();
  hideRunPanels();
  setStatus('');
}
$('paramChips').addEventListener('click', ev => {
  if(ev.target.closest('#clearAllParamsBtn')){ clearAllParams(); return; }
  const b = ev.target.closest('button[data-u]');
  if(b) removeParam(b.dataset.u);
});

/* A bulk "every parameter for this country" pick can carry 200+ entries —
   selectParam() itself never allows past MAX_PARAMS, so any count above that
   only happens via the bulk path, and a chip per parameter would flood the
   form. One summary chip with a Clear action stands in for the list instead. */
function isBulkPick(){ return picked.length > MAX_PARAMS; }

function renderSelected(){
  // Chips for every pick; the full definition card only when there is one to
  // describe, since a stack of cards would bury the rest of the form.
  $('paramChips').hidden = picked.length === 0;
  if(isBulkPick()){
    $('paramChips').innerHTML =
      '<span class="pchip"><span class="nm">' + fmt(picked.length) + ' parameters (every one with data)</span>' +
      '<button type="button" id="clearAllParamsBtn" aria-label="Clear all selected parameters">×</button></span>';
  } else {
    $('paramChips').innerHTML = picked.map(e =>
      '<span class="pchip' + (e.s ? '' : ' dim') + '">' +
        '<span class="ix">' + esc(e.i[0] || '—') + '</span>' +
        '<span class="nm" title="' + esc(e.u) + '">' + esc(e.l || e.n) + '</span>' +
        '<button type="button" data-u="' + esc(e.u) + '" aria-label="Remove ' + esc(e.l || e.n) + '">×</button>' +
      '</span>').join('');
  }

  const n = picked.length;
  const cnt = $('paramCount');
  cnt.textContent = n === 0 ? ''
    : n === 1 ? ''
    : isBulkPick() ? 'Bulk extraction — every parameter is queried separately against a single country, which ' +
      'can take a few minutes. Results and exports carry a Parameter column.'
    : n + ' parameters selected' + (n >= MAX_PARAMS ? ' — that is the maximum' : '') +
      '. Each is queried separately, so results and exports carry a Parameter column.';
  cnt.classList.toggle('full', n >= MAX_PARAMS && !isBulkPick());

  const e = n === 1 ? picked[0] : null;
  if(!e){ $('selCard').hidden = true; return; }
  $('selCard').hidden = false;
  $('selTitle').textContent = e.l || e.n;
  $('selUri').textContent = e.u;
  $('selDef').textContent = e.d || '';
  const chips = [];
  e.i.forEach(ix => chips.push('<span class="chip ix">RINF ' + esc(ix) + '</span>'));
  chips.push('<span class="chip">' + (e.k === 'O' ? 'Object property — values are URIs' : 'Datatype property — values are literals') + '</span>');
  if(!e.s){
    chips.push('<span class="chip bad">No data in RINF at the catalogue snapshot</span>');
  } else {
    chips.push('<span class="chip ok">' + fmt(e.v) + ' distinct values RINF-wide</span>');
    chips.push('<span class="chip">' + fmt(e.r) + ' resources</span>');
    if(e.v > DEFAULT_CAP) chips.push('<span class="chip warn">Looks like an identifier or measurement, not a code list</span>');
    else if(e.v <= 40) chips.push('<span class="chip">Code list</span>');
  }
  $('selChips').innerHTML = chips.join('');
}

/* Kept for the places that only make sense for a single parameter: the
   detect hints and the option-availability rules read the common case. */
function soleParam(){ return picked.length === 1 ? picked[0] : null; }

paramSearch.addEventListener('input', renderList);
paramSearch.addEventListener('focus', renderList);
paramSearch.addEventListener('blur', () => setTimeout(closeList, 160));
/* The open list drops over whatever sits below the search box — the chips,
   the country grid. A click there would otherwise be swallowed by a list
   option and select a parameter the user never asked for. pointerdown fires
   before click, so closing here lets the click land where it was aimed. */
document.addEventListener('pointerdown', ev => {
  if(!paramList.hidden && !ev.target.closest('#paramWrap')) closeList();
}, true);
paramSearch.addEventListener('keydown', ev => {
  if(paramList.hidden && (ev.key === 'ArrowDown' || ev.key === 'ArrowUp')){ renderList(); ev.preventDefault(); return; }
  if(ev.key === 'ArrowDown'){ activeIdx = Math.min(activeIdx + 1, filtered.length - 1); refreshActive(); ev.preventDefault(); }
  else if(ev.key === 'ArrowUp'){ activeIdx = Math.max(activeIdx - 1, 0); refreshActive(); ev.preventDefault(); }
  else if(ev.key === 'Enter'){
    if(!paramList.hidden && filtered[activeIdx]){ selectParam(filtered[activeIdx]); ev.preventDefault(); }
    else if(picked.length){ runExtract(); }
  }
  else if(ev.key === 'Escape'){ closeList(); }
});
function refreshActive(){
  paramList.querySelectorAll('.opt').forEach((el, i) => {
    el.classList.toggle('active', i === activeIdx);
    el.setAttribute('aria-selected', String(i === activeIdx));
  });
  scrollActiveIntoView();
}
paramList.addEventListener('mousedown', ev => {
  const opt = ev.target.closest('.opt');
  if(opt) { ev.preventDefault(); selectParam(filtered[+opt.dataset.i]); }
});
$('showEmpty').addEventListener('change', () => { if(document.activeElement === paramSearch) renderList(); });

