/* ------------------------------------------------------------------ *
 * Query building
 * ------------------------------------------------------------------ */
function scopeGraphs(){
  // The shared borders graph is multi-country, so it only belongs to a scope
  // that already covers every country.
  const gs = chosenCountries().flatMap(c => c.g);
  return isAll() ? gs.concat(META.sharedExcluded) : gs;
}
function rowCap(e){
  return Math.min(HARD_CAP, Math.max((e && e.v) || DEFAULT_CAP, DEFAULT_CAP));
}
/* The catalogue is a closed vocabulary compiled into this file, so a property
   URI is never user-typed. Guard it anyway: anything that could break out of
   the <...> term is refused before a query is built, rather than sent. */
function safeUri(u){
  if(typeof u !== 'string' || !/^https?:\/\//.test(u) || /[<>"{}|\\^`\s]/.test(u))
    throw new Error('Refusing to query a malformed property URI: ' + u);
  return u;
}
/* ------------------------------------------------------------------ *
 * Validity: only what is in force on the day of the run
 *
 * Infrastructure managers republish ahead of time. DB InfraGO (graph/0080)
 * carries a second copy of nearly every German section, operational point,
 * track, platform and tunnel, dated from 2027-01-01: 130,337 resources that
 * are not yet valid (measured 2026-11-26). Without a rule every German count
 * came out doubled — 36,441 tracks "carrying" era:maximumPermittedSpeed where
 * 18,215 are in force — and next year's values were listed as current (221
 * German place/value pairs exist only in the 2027 copy). Greece has 549 such
 * resources; no other dataset has any.
 *
 * The rule is one-sided on purpose: a resource whose validity begins after
 * the day of the run is left out, and nothing else is. Undated resources stay
 * (ten countries publish no validity at all), and so do ended windows: there
 * are only a few hundred, in NOR/BEL/AUT/FRA, and dropping them would delete
 * whatever has no successor. The filter is a FILTER NOT EXISTS on the subject
 * rather than a join, so a resource with no validity is never lost to it.
 *
 * ETCS, contact-line, train-detection and HABD sub-objects carry no validity
 * of their own but are minted per track — Germany's 36,647 ETCS objects are
 * one per section track, both windows included — so for a "via:" parameter
 * the rule reads the tracks that point at the sub-object, and leaves it out
 * only when every one of them is not yet valid.
 *
 * Cost, all 27 countries: ~0.5 s → ~2.7 s for a distinct-value query.
 * ------------------------------------------------------------------ */
const VALIDITY_PREFIXES = ['PREFIX time: <http://www.w3.org/2006/time#>',
                           'PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>'];
/* The local calendar day, since that is the day the reader means by "today". */
function validOn(d){
  d = d || new Date();
  return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
}
function safeDay(day){
  if(!/^\d{4}-\d{2}-\d{2}$/.test(day || '')) throw new Error('Refusing to query with a malformed date: ' + day);
  return day;
}
const notYetValid = (v, day) => '?' + v + ' era:validity/time:hasBeginning/time:inXSDDate ?' + v + 'From . ' +
  'FILTER(?' + v + 'From > "' + safeDay(day) + '"^^xsd:date)';
/* Keeps ?v unless its validity begins after `day`. */
function inForce(v, day){
  return 'FILTER NOT EXISTS { ' + notYetValid(v, day) + ' }';
}
/* For a value on a sub-object reached through `hop`: drop the sub-object only
   if some referrer is not yet valid and no referrer is in force. */
function inForceVia(v, hop, day){
  const r = v + 'Ref', r2 = v + 'Ref2';
  return 'FILTER NOT EXISTS { ?' + r + ' <' + hop + '> ?' + v + ' . ' + notYetValid(r, day) +
    ' FILTER NOT EXISTS { ?' + r2 + ' <' + hop + '> ?' + v + ' . ' + inForce(r2, day) + ' } }';
}
const viaHop = e => (e.loc || '').startsWith('via:') ? safeUri('http://data.europa.eu/949/' + e.loc.slice(4)) : null;

function buildQuery(e, withCountry, day){
  const propUri = safeUri(e.u);
  const graphs = scopeGraphs();
  const L = ['PREFIX era: <http://data.europa.eu/949/>', ...VALIDITY_PREFIXES,
             'SELECT ?value' + (withCountry ? ' ?country' : '') + ' (COUNT(DISTINCT ?s) AS ?resources)'];
  L.push('WHERE {');
  if(withCountry){
    /* Pair every dataset with the country that publishes it, so that
       COUNT(DISTINCT ?s) de-duplicates a resource that one country
       publishes in two of its own datasets (Germany's 0080 and 1080
       both carry the same operational points). Grouping by ?g instead
       would count such a resource once per dataset. */
    L.push('  VALUES (?g ?country) {');
    graphs.filter(g => GRAPH_TO_COUNTRY[GRAPH_URI(g)]).forEach(g =>
      L.push('    (<' + GRAPH_URI(g) + '> "' + GRAPH_TO_COUNTRY[GRAPH_URI(g)] + '")'));
    L.push('  }');
  } else {
    const uris = graphs.map(g => '<' + GRAPH_URI(g) + '>');
    const chunks = [];
    for(let i = 0; i < uris.length; i += 6) chunks.push('    ' + uris.slice(i, i + 6).join(' '));
    L.push('  VALUES ?g {');
    L.push(...chunks);
    L.push('  }');
  }
  L.push('  GRAPH ?g { ?s <' + propUri + '> ?value }');
  // A "via:" value can also sit directly on a dated resource, so both apply.
  L.push('  ' + inForce('s', day));
  if(viaHop(e)) L.push('  ' + inForceVia('s', viaHop(e), day));
  L.push('}');
  L.push('GROUP BY ?value' + (withCountry ? ' ?country' : ''));
  if(!withCountry){
    L.push('ORDER BY DESC(?resources) ?value');
    L.push('LIMIT ' + rowCap(e));
  }
  return L.join('\n');
}

/* Labels are resolved in one small bounded query over the distinct URI values
   that came back, never joined into the aggregation itself. Inline
   `OPTIONAL { ?value skos:prefLabel ?l }` was measured at 12.1s for five
   parameters over all countries against 2.6s without it; the same lookup as a
   VALUES-bounded query over the 51 resulting concepts takes 0.07s. */
function buildLabelQuery(values){
  return ['PREFIX skos: <http://www.w3.org/2004/02/skos/core#>',
          'PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>',
          'SELECT ?value (SAMPLE(?l) AS ?label) WHERE {',
          '  VALUES ?value {',
          ...chunk(values.map(v => '<' + v + '>'), 4),
          '  }',
          '  { ?value skos:prefLabel ?l } UNION { ?value rdfs:label ?l }',
          '  FILTER(LANG(?l) = "en" || LANG(?l) = "")',
          '} GROUP BY ?value'].join('\n');
}
function chunk(items, per){
  const out = [];
  for(let i = 0; i < items.length; i += per) out.push('    ' + items.slice(i, i + per).join(' '));
  return out;
}

/* ------------------------------------------------------------------ *
 * Full-data query: one row per location carrying the value
 *
 * How the subject reaches a section of line differs per parameter, and the
 * catalogue already stores which of the three shapes applies (resolved
 * offline by build-rinf-parameter-catalog.py). Emitting only that one shape
 * is what keeps this affordable: an earlier generic version that walked
 * back through an *unbound* predicate — `?parent ?anyPred ?res` — was killed
 * by the endpoint at 120s, while every bound-predicate form below returns in
 * about two seconds across all 27 countries.
 *
 * The parent lookup is deliberately one step, and serves both cases at once:
 * a running track hangs off a section of line (giving opStart/opEnd) and a
 * station track hangs off an operational point (giving that point's own name).
 * It reads the part-whole link in either direction, `era:isPartOf|^era:hasPart`,
 * because publishers disagree on which one they assert (measured 2026-11-26):
 * Austria (all eight datasets), Croatia, Lithuania and Luxembourg publish
 * only era:hasPart from sections to tracks, while Greece links 2,390 section
 * tracks by era:isPartOf and only 363 of them back by era:hasPart. Across all
 * countries the either-way path costs ~3 s → ~6 s with the validity rule.
 * ------------------------------------------------------------------ */
function detailShare(){
  // Split the row budget evenly across the chosen countries. A single LIMIT
  // over the whole scope silently drops whole countries — a DEU+FRA+ITA run
  // came back with no Italian rows at all, because the endpoint filled the
  // cap before it reached them. Anyone comparing countries would have read
  // that as "Italy reports nothing".
  // Split across countries *and* parameters: each parameter runs its own
  // detail query, so without dividing by both a 15-parameter run would ask
  // for fifteen times the budget.
  return Math.max(200, Math.floor(DETAIL_CAP / Math.max(1, chosen.size * Math.max(1, picked.length))));
}

function buildDetailQuery(e, day){
  const propUri = safeUri(e.u);
  const loc = e.loc || '';
  const share = detailShare();
  const P = '  ';

  const branch = (c) => {
    const vals = c.g.map(g => '<' + GRAPH_URI(g) + '>').join(' ');
    const B = [];
    B.push(P + '{ SELECT DISTINCT ?country ?res ?value ?stName ?enName ?opName ?resName ?length WHERE {');
    B.push(P + '    VALUES ?g { ' + vals + ' }');
    B.push(P + '    BIND("' + c.c + '" AS ?country)');
    if(viaHop(e)){
      // The value lives on a shared sub-object, so the row reports the track
      // that points at it — the sub-object itself has no location. That track
      // is also what carries the validity.
      B.push(P + '    GRAPH ?g { ?sub <' + propUri + '> ?value }');
      B.push(P + '    ?res <' + viaHop(e) + '> ?sub .');
    } else {
      B.push(P + '    GRAPH ?g { ?res <' + propUri + '> ?value }');
    }
    B.push(P + '    ' + inForce('res', day));
    if(loc === 'self'){
      B.push(P + '    OPTIONAL { ?res era:opStart ?st . ?st era:opName ?stName }');
      B.push(P + '    OPTIONAL { ?res era:opEnd   ?en . ?en era:opName ?enName }');
      // Same resource carries its own length whenever it is itself the
      // section of line — era:lengthOfSectionOfLine, RINF 1.1.0.0.0.5.
      B.push(P + '    OPTIONAL { ?res era:lengthOfSectionOfLine ?length }');
    } else {
      // One reverse step covers both cases: a running track hangs off a
      // section of line (opStart/opEnd, and that section's own length),
      // a station track off an operational point (its own name, no length).
      B.push(P + '    OPTIONAL {');
      B.push(P + '      ?res era:isPartOf|^era:hasPart ?parent .');
      B.push(P + '      OPTIONAL { ?parent era:opStart ?st . ?st era:opName ?stName }');
      B.push(P + '      OPTIONAL { ?parent era:opEnd   ?en . ?en era:opName ?enName }');
      B.push(P + '      OPTIONAL { ?parent era:opName ?opName }');
      B.push(P + '      OPTIONAL { ?parent era:lengthOfSectionOfLine ?length }');
      B.push(P + '    }');
      B.push(P + '    OPTIONAL { ?res era:opName ?resName }');
    }
    B.push(P + '  } LIMIT ' + share + ' }');
    return B.join('\n');
  };

  return ['PREFIX era: <http://data.europa.eu/949/>', ...VALIDITY_PREFIXES,
          'SELECT ?country ?res ?value ?stName ?enName ?opName ?resName ?length WHERE {',
          chosenCountries().map(branch).join('\n' + P + 'UNION\n'),
          '}'].join('\n');
}

