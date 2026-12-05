async function pooled(tasks, limit, onDone){
  const results = new Array(tasks.length);
  let next = 0, done = 0;
  async function worker(){
    while(true){
      const i = next++;
      if(i >= tasks.length) return;
      results[i] = await tasks[i]();
      if(onDone) onDone(++done, tasks.length);
    }
  }
  await Promise.all(Array.from({length: Math.min(limit, tasks.length)}, worker));
  return results;
}

async function runExtract(){
  if(!picked.length || !chosen.size) return;
  const wantBreakdown = $('breakdown').checked && !$('breakdown').disabled;
  const wantDetail    = $('wantDetail').checked && !$('wantDetail').disabled;
  const day = validOn();

  let plans;
  try{
    plans = picked.map(e => ({
      param: e,
      mainQ:   buildQuery(e, false, day),
      breakQ:  wantBreakdown ? buildQuery(e, true, day) : null,
      // A parameter with no resolved path to a section of line simply has no
      // detail query; the others in the same run still get one.
      detailQ: wantDetail && e.loc ? buildDetailQuery(e, day) : null,
      fail: {},
    }));
  } catch(err){
    setStatus(err.message, 'error');
    return;
  }

  $('runBtn').disabled = true;
  hideRunPanels();
  const label = picked.length === 1 ? '' : ' for ' + picked.length + ' parameters';
  setStatus('Querying ' + new URL(META.endpoint).host + label + '…', 'loading');

  const started = performance.now();
  try{
    /* A query that fails is recorded against its parameter instead of
       aborting the run: one 503 in a 15-parameter (or 200-parameter bulk) run
       used to discard every other result with it. */
    const tasks = [];
    const guarded = (pl, key, q) => async () => {
      try{ pl[key] = await sparql(q); }
      catch(err){ pl.fail[key] = err; }
    };
    plans.forEach(pl => {
      tasks.push(guarded(pl, 'main', pl.mainQ));
      if(pl.breakQ)  tasks.push(guarded(pl, 'brk', pl.breakQ));
      if(pl.detailQ) tasks.push(guarded(pl, 'det', pl.detailQ));
    });
    await pooled(tasks, 6, (d, t) => {
      if(picked.length > 1) setStatus('Querying ' + new URL(META.endpoint).host +
        ' — ' + d + ' of ' + t + ' queries…', 'loading');
    });
    // Nothing came back at all: report the cause as a whole, as before.
    if(plans.every(pl => pl.fail.main)) throw plans[0].fail.main;
    // Otherwise each failure is put in words once, for the chips and the table.
    for(const pl of plans)
      for(const k of Object.keys(pl.fail)) pl.fail[k] = await describeFetchError(pl.fail[k], META.endpoint);

    /* One label lookup for every URI value across every parameter. Missing
       labels only cost readability, so a failure here is reported, not fatal. */
    const uriValues = [...new Set(plans.flatMap(pl =>
      (pl.main || []).filter(b => b.value.type === 'uri').map(b => b.value.value)))];
    const labels = new Map();
    let labelsFailed = null;
    if(uriValues.length){
      try{
        for(const b of await sparql(buildLabelQuery(uriValues))) labels.set(b.value.value, b.label.value);
      } catch(err){ labelsFailed = await describeFetchError(err, META.endpoint); }
    }
    const elapsed = (performance.now() - started) / 1000;

    const share = detailShare();
    const countriesSeen = new Set();
    const allRows = [], allDetail = [], perParam = [];

    for(const pl of plans){
      const rows = (pl.main || []).map(b => ({
        param: pl.param,
        value: b.value.value,
        isUri: b.value.type === 'uri',
        datatype: b.value.datatype ? localName(b.value.datatype) : (b.value['xml:lang'] ? '@' + b.value['xml:lang'] : ''),
        label: labels.get(b.value.value) || '',
        resources: +b.resources.value,
        byCountry: {},
      }));
      const index = new Map(rows.map(r => [r.value, r]));
      if(pl.brk){
        for(const b of pl.brk){
          const r = index.get(b.value.value), cc = b.country.value;
          if(!r || !BY_CODE[cc]) continue;
          r.byCountry[cc] = +b.resources.value;
          countriesSeen.add(cc);
        }
      }
      let detail = [];
      if(pl.det){
        const seen = new Set();
        for(const b of pl.det){
          const cc = b.country.value, res = b.res.value, val = b.value.value;
          const st = b.stName ? b.stName.value : '';
          const en = b.enName ? b.enName.value : '';
          const op = (b.resName && b.resName.value) || (b.opName && b.opName.value) || '';
          const len = b.length ? b.length.value : '';
          const key = cc + '\u0000' + res + '\u0000' + val + '\u0000' + st + '\u0000' + en + '\u0000' + op;
          if(seen.has(key)) continue;
          seen.add(key);
          detail.push({param: pl.param, country: cc || '', res, value: val,
                       isUri: b.value.type === 'uri', start: st, end: en, op, length: len});
        }
      }
      const perCountry = {};
      detail.forEach(d => { perCountry[d.country] = (perCountry[d.country] || 0) + 1; });
      /* Which of the countries in scope actually returned something. Only
         knowable per country when the breakdown ran; otherwise the parameter
         as a whole is either populated or not. A query that returns no rows is
         a fact about the data, and is reported as such rather than left as an
         empty table that reads like a failure. */
      const withData = pl.brk
        ? [...new Set(pl.brk.map(b => b.country.value).filter(c => BY_CODE[c]))]
        : (rows.length ? chosenCountries().map(c => c.c) : []);
      const scopeCodes = chosenCountries().map(c => c.c);
      perParam.push({
        param: pl.param,
        values: rows.length,
        capped: rows.length >= rowCap(pl.param),
        detail: detail.length,
        cappedCountries: Object.keys(perCountry).filter(c => perCountry[c] >= share),
        withData: withData.sort(),
        empty: scopeCodes.filter(c => !withData.includes(c)).sort(),
        perCountryKnown: !!pl.brk,
        failed: pl.fail.main || null,          // {title, message, detail}: no answer, which is not "no data"
        breakdownFailed: pl.fail.brk || null,
        detailFailed: pl.fail.det || null,
      });
      // Loops, not push(...): a spread passes every row as an argument.
      for(const x of rows) allRows.push(x);
      for(const x of detail) allDetail.push(x);
    }

    allDetail.sort((a, b) =>
      picked.indexOf(a.param) - picked.indexOf(b.param) ||
      (a.country || '').localeCompare(b.country || '') ||
      (a.start || '').localeCompare(b.start || '', 'en', {numeric:true}) ||
      (a.end || '').localeCompare(b.end || '', 'en', {numeric:true}));

    const hasDetail = plans.some(pl => pl.det);
    lastRun = {
      params: picked.slice(),
      perParam,
      rows: allRows,
      countries: [...countriesSeen].sort((a, b) => BY_CODE[a].l.localeCompare(BY_CODE[b].l)),
      countries_: chosenCountries().map(c => c.c),
      all: isAll(),
      graphs: scopeGraphs(),
      validOn: day,
      query: plans.map(pl => '/* === ' + (pl.param.l || pl.param.n) + ' === */\n' + pl.mainQ +
        (pl.breakQ ? '\n\n/* --- per-country breakdown --- */\n' + pl.breakQ : '') +
        (pl.detailQ ? '\n\n/* --- full data, one row per location --- */\n' + pl.detailQ : '')
      ).join('\n\n'),
      elapsed,
      capped: perParam.some(x => x.capped),
      breakdown: plans.some(pl => pl.brk),
      brkFailed: new Set(perParam.filter(x => x.breakdownFailed).map(x => x.param.u)),
      detail: allDetail,
      hasDetail,
      detailCapped: perParam.some(x => x.cappedCountries.length),
      detailShare: share,
      cappedCountries: [...new Set(perParam.flatMap(x => x.cappedCountries))],
      skippedDetail: wantDetail ? picked.filter(e => !e.loc) : [],
      detailFailed: perParam.filter(x => x.detailFailed).map(x => x.param),
      labelsFailed,
      fetched: new Date().toISOString().slice(0, 19).replace('T', ' ') + 'Z',
    };
    sortState = {key:'resources', dir:-1};
    renderResults();
    mapParamOptions();

    const totalValues = allRows.length;
    const failed = perParam.filter(x => x.failed);
    const emptyParams = perParam.filter(x => !x.values && !x.failed);
    /* Anything that did not come back is said first: a partial result must
       never read as a complete one. */
    const problems = [];
    if(failed.length) problems.push(failed.length + ' of ' + picked.length + ' parameter queries got no answer (' +
      [...new Set(failed.map(x => x.failed.title))].join('; ') + ') — marked “query failed” below, which is not ' +
      'the same as no data');
    const brkFailed = perParam.filter(x => !x.failed && x.breakdownFailed).length;
    if(brkFailed) problems.push('the per-country breakdown failed for ' + brkFailed + ' parameter' + (brkFailed === 1 ? '' : 's'));
    if(lastRun.detailFailed.length) problems.push('the full-data query failed for ' + lastRun.detailFailed.length +
      ' parameter' + (lastRun.detailFailed.length === 1 ? '' : 's'));
    if(labelsFailed) problems.push('value labels could not be fetched (' + labelsFailed.title + '), so coded values show their identifiers only');
    if(problems.length){
      setStatus('Incomplete — ' + problems.join('; ') + '. ' + fmt(totalValues) + ' distinct ' +
        (totalValues === 1 ? 'value' : 'values') + ' from the rest, in ' + elapsed.toFixed(1) + 's.', 'warn', runExtract);
    } else if(!totalValues){
      setStatus('No data — the ' + (picked.length === 1 ? 'query ran' : picked.length + ' queries ran') +
        ' without error, and ' + (picked.length === 1 ? 'this parameter is' : 'none of these parameters is') +
        ' published in ' + r_scopeWord() + ' RINF dataset.', 'warn');
    } else if(emptyParams.length){
      setStatus('Done — ' + fmt(totalValues) + ' distinct ' + (totalValues === 1 ? 'value' : 'values') +
        ', but ' + emptyParams.length + ' of ' + picked.length + ' parameters returned no data' +
        ' (listed below). ' + elapsed.toFixed(1) + 's.', 'warn');
    } else if(lastRun.capped){
      setStatus('Done — ' + fmt(totalValues) + ' rows, some parameters capped by their row limit.', 'warn');
    } else {
      setStatus('Done — ' + fmt(totalValues) + ' distinct ' + (totalValues === 1 ? 'value' : 'values') +
        (picked.length > 1 ? ' across ' + picked.length + ' parameters' : '') +
        ' in ' + elapsed.toFixed(1) + 's.', 'success');
    }
  } catch(err){
    if(err && err.name === 'AbortError') setStatus('Query error — no answer within ' + QUERY_TIMEOUT_S + ' s. ' +
      'No result was returned; this is not the same as the parameter having no data. ' +
      'Try fewer parameters or countries.', 'error', runExtract);
    else await setFetchErrorStatus($('statusArea'), 'error', err, META.endpoint, runExtract);
  } finally {
    $('runBtn').disabled = false;
  }
}

