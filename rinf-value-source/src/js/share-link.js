/* ------------------------------------------------------------------ *
 * Shareable link — reopens the exact parameter + scope
 * ------------------------------------------------------------------ */
function currentHash(){
  if(!picked.length) return '';
  const p = new URLSearchParams();
  p.set('p', picked.map(e => e.n).join(','));
  p.set('s', isAll() ? 'ALL' : chosenCountries().map(c => c.c).join(','));
  if($('breakdown').checked && !$('breakdown').disabled) p.set('b', '1');
  if(!($('wantDetail').checked && !$('wantDetail').disabled)) p.set('d', '0');
  return '#' + p.toString();
}
$('linkBtn').addEventListener('click', async () => {
  const url = location.origin + location.pathname + location.search + currentHash();
  const btn = $('linkBtn');
  try{
    await navigator.clipboard.writeText(url);
    btn.textContent = 'Link copied';
  } catch {
    location.hash = currentHash();
    btn.textContent = 'Link is in the address bar';
  }
  setTimeout(() => { btn.textContent = 'Copy shareable link'; }, 2200);
});

function applyHash(){
  const p = new URLSearchParams(location.hash.replace(/^#/, ''));
  const name = p.get('p');
  if(!name) return false;
  const wanted = name.split(',').map(x => x.trim()).filter(Boolean);
  const found = wanted.map(w => CATALOG.find(e => e.n === w) || CATALOG.find(e => e.u === w));
  const missing = wanted.filter((w, i) => !found[i]);
  const entry = found.filter(Boolean);
  if(!entry.length){
    // A link naming a parameter this build doesn't know about: clear the
    // selection rather than leaving a stale one that contradicts the URL.
    picked = [];
    renderSelected();
    updateScopeUI();
    hideRunPanels();
    setStatus('“' + name + '” is not a RINF parameter in this catalogue — pick one below.', 'error');
    return false;
  }
  if(entry.some(e => !e.s)) $('showEmpty').checked = true;
  picked = entry.slice(0, MAX_PARAMS);
  renderSelected();
  setStatus(missing.length ? 'Not in this catalogue, so skipped: ' + missing.join(', ') : '',
            missing.length ? 'warn' : '');
  const sc = p.get('s');
  if(sc === 'ALL') setChosen(COUNTRIES.map(c => c.c));
  else if(sc){
    const codes = sc.split(',').map(x => x.trim()).filter(x => BY_CODE[x]);
    if(codes.length) setChosen(codes);
  }
  if(p.has('b')) prefBreakdown = p.get('b') === '1';
  if(p.has('d')) prefDetail = p.get('d') !== '0';
  updateScopeUI();
  return true;
}

