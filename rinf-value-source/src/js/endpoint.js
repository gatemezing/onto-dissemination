/* ------------------------------------------------------------------ *
 * Running the extraction
 * ------------------------------------------------------------------ */
function setStatus(msg, kind, retry){
  const el = $('statusArea');
  el.className = kind || '';
  if(kind === 'loading') el.innerHTML = '<span class="spinner"></span><span>' + esc(msg) + '</span>';
  else el.textContent = msg;
  if(retry && kind !== 'loading') appendRetry(el, retry);
}
function appendRetry(el, retry){
  const b = document.createElement('button');
  b.type = 'button'; b.className = 'retryBtn inline'; b.textContent = 'Try again';
  b.addEventListener('click', retry);
  el.append(' ', b);
}

/* Each query gets its own deadline. The endpoint stops a query itself at
   120 s and answers 503, so this only catches a connection that never
   answers. It used to be one 180 s timer for the whole run, which cancelled
   every query of a long run at once: "Extract every RINF parameter" is a few
   hundred queries, six at a time, and went past it on Germany. */
const QUERY_TIMEOUT_S = 150;
async function sparql(query, signal, timeoutS = QUERY_TIMEOUT_S){
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutS * 1000);
  const relay = () => ctrl.abort();
  if(signal){ if(signal.aborted) ctrl.abort(); else signal.addEventListener('abort', relay, {once: true}); }
  try{
    let res;
    try{
      res = await fetch(META.endpoint, {
        method: 'POST',
        headers: {'Content-Type':'application/sparql-query', 'Accept':'application/sparql-results+json'},
        body: query,
        signal: ctrl.signal,
      });
    } catch(err){
      // Only a failure of the request itself may be read as network or CORS.
      if(err && err.name !== 'AbortError') err.network = true;
      throw err;
    }
    if(!res.ok){
      const body = await res.text().catch(() => '');
      throw new Error('HTTP ' + res.status + (body ? ' — ' + body.slice(0, 240) : ''));
    }
    return (await res.json()).results.bindings;
  } finally {
    clearTimeout(timer);
    if(signal) signal.removeEventListener('abort', relay);
  }
}

/* ------------------------------------------------------------------ *
 * Fetch error diagnosis — shown instead of a raw browser error string.
 *
 * Browsers deliberately hide *why* a cross-origin request failed: a CORS
 * block, a DNS failure, "connection refused" and being offline all throw the
 * same generic TypeError, worded differently per browser and meaningless to
 * whoever reads it. Telling them apart takes a follow-up probe, not just
 * reading err.message — a plain no-cors fetch to the same origin resolves
 * (even though its body can't be read) whenever the server is reachable at
 * all, and rejects only on a genuine connectivity failure. That is the one
 * signal a page is allowed to observe, and it is enough to tell "the server
 * said no" from "there was no server to ask" — the two failures that call
 * for different next steps. Confirmed against this endpoint's live CORS
 * regression (2026-09-03): a GET/POST that returns real data over curl still
 * throws this generic error in a browser, with zero Access-Control-Allow-*
 * headers on the actual response — not just the preflight. */
async function describeFetchError(err, endpoint){
  if(err && err.name === 'AbortError')
    return {title:'Timed out', message:'No answer within ' + QUERY_TIMEOUT_S + ' s, so the request was cancelled.',
            detail:String(err.message || err)};
  const m = /^HTTP (\d+)/.exec((err && err.message) || '');
  if(m){
    const code = +m[1];
    const KNOWN = {
      400:['The endpoint rejected this query', 'This is almost always a bug in this tool’s query, not something you did — worth reporting.'],
      403:['The endpoint refused this request', 'Access to this query or resource may be restricted right now.'],
      404:['The endpoint address has changed', 'This tool may be pointing at a URL that no longer exists.'],
      500:['The endpoint hit an internal error', 'This is on the server side — try again in a moment.'],
      502:['The endpoint is temporarily unreachable', 'A gateway in front of it returned an error — try again shortly.'],
      503:['The endpoint is overloaded or busy', 'It rejected the request rather than queue it — try again in a moment, or narrow the query.'],
      504:['The endpoint took too long to respond', 'It may be under heavy load — try again, or narrow the query.'],
    };
    const known = KNOWN[code] || ['The endpoint returned an error', 'HTTP ' + code + ' — see technical detail below.'];
    return {title:known[0], message:known[1], detail:err.message};
  }
  /* Anything else thrown on the way (a bug in this page, an unreadable
     answer) is not a network failure, and the probe below would call it a
     CORS block: the data arrived, so say what actually broke. */
  if(!(err && err.network))
    return {title:'This page failed while handling the answer',
            message:'The endpoint answered, but this tool hit an error processing the result — most likely a bug ' +
                    'here rather than on the endpoint, and worth reporting with the technical detail below.',
            detail:String((err && (err.name + ': ' + err.message)) || err)};
  let reachable = false;
  try{ await fetch(new URL(endpoint).origin + '/', {mode:'no-cors', cache:'no-store'}); reachable = true; }
  catch{ reachable = false; }
  if(reachable)
    return {
      title:'Blocked by your browser, not by you',
      message:'The server responded, but didn’t grant this page permission to read cross-origin responses (a missing CORS header). That’s a configuration issue on the endpoint’s side — there is nothing to fix here or in your browser.',
      detail:String((err && err.message) || err),
    };
  return {
    title:'Could not reach the server',
    message:(typeof navigator !== 'undefined' && navigator.onLine === false)
      ? 'Your device appears to be offline — check your connection and try again.'
      : 'The endpoint didn’t respond at all. It may be down, or something on your network (firewall, VPN, ad-blocker) is blocking the request.',
    detail:String((err && err.message) || err),
  };
}

/* Renders {title, message, detail} into any status/hint container, with the
   raw error tucked behind the same "Show technical detail" affordance these
   tools already use for the SPARQL that produced a result — familiar, and
   out of the way unless someone wants it. */
function renderFetchError(el, diag, retry){
  const e = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  el.innerHTML =
    '<div class="fetchErr"><div class="h">' + e(diag.title) + '</div>' +
    '<div class="b">' + e(diag.message) + (retry ? ' <button type="button" class="retryBtn">Try again</button>' : '') + '</div>' +
    '<details><summary>Technical detail</summary><code class="tech">' + e(diag.detail) + '</code></details></div>';
  if(retry){ const b = el.querySelector('.retryBtn'); if(b) b.addEventListener('click', retry); }
}
async function setFetchErrorStatus(el, className, err, endpoint, retry){
  if(className !== null) el.className = className;
  const diag = await describeFetchError(err, endpoint);
  renderFetchError(el, diag, retry);
}

/* Run tasks with a small concurrency cap: a 15-parameter run over 27
   countries is ~45 queries, and firing them all at once just makes the
   endpoint queue them anyway. */
