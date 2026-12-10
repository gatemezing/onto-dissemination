/* onto-timeline core: simulates the release train of the ERA ontology.
 *
 * Versions are vX.Y.Z. A z release ships on a train every `zWeeks` weeks; a y release replaces a train
 * slot between `yMinWeeks` and `yMaxWeeks` after the last y (or x) release; an x release replaces a slot
 * between `xMinWeeks` and `xMaxWeeks` after the last x release. A slot that falls on a weekend or an ERA
 * closure day moves to the next (or previous) working day, or is skipped. All intervals are measured
 * between the dates releases actually ship.
 *
 * Domains feed the x releases: one-off domains (ERSAD, ISS …) queue for the next x release once ready,
 * `domainsPerX` at a time. A recurring domain is an update published in given months: either it pins an
 * x release into each of those months, or (release: 'y') a y release ships it `lagMonths` later, on the
 * train nearest to the 15th of that month (the TEL TSI XSD of June in a y release in mid-August). Pins
 * and the cadence can conflict; the result flags every x gap outside the cadence and every domain or pin
 * that ships after its date.
 *
 * A fixed release pins a version to domains and a date: v4.2.0 by 30 June 2027 brings in the domains named,
 * in the y release numbered 4.2.0, no later than that date. Until it ships, no x release ships in its major
 * (that would skip the version); it waits for its domains to be ready, and is never folded into an x release.
 *
 * A release candidate (a version such as 5.0.0-rc.1) takes no train slot: it ships `weeksBefore` weeks
 * (default 4) before its release, or around its own date, as a draft of the domains it names. The domains
 * still ship in their release; a domain whose release is late counts as on time if its candidate is not.
 *
 * Regulatory deadlines (a regulation's date, or a milestone of ERA's programming document) name the domains
 * that must ship before them; a domain is due by the earliest such date. Each deadline gets the release that
 * delivers its domains, the margin, and the ontology version in force on the date.
 *
 * No DOM here: the same file runs in the browser (as window.OntoTimeline) and in Node (require) for
 * the tests. Dates are whole days since 1970-01-01 (UTC), so time zones never shift a release.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.OntoTimeline = factory();
}(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  const MS = 86400000;
  const pad = n => String(n).padStart(2, '0');
  const DATE = /^(\d{4})-(\d{2})-(\d{2})$/;

  /** 'YYYY-MM-DD' → day number, or NaN when it is not a real date. */
  function toDay(s) {
    const m = DATE.exec(String(s || '').trim());
    if (!m) return NaN;
    const t = Date.UTC(+m[1], +m[2] - 1, +m[3]);
    const d = new Date(t);
    if (d.getUTCFullYear() !== +m[1] || d.getUTCMonth() !== +m[2] - 1 || d.getUTCDate() !== +m[3]) return NaN;
    return Math.round(t / MS);
  }
  const fromDay = n => new Date(n * MS).toISOString().slice(0, 10);
  const weekday = n => new Date(n * MS).getUTCDay();            // 0 Sunday … 6 Saturday
  const yearOf = n => new Date(n * MS).getUTCFullYear();
  const ymd = (y, m, d) => Math.round(Date.UTC(y, m - 1, d) / MS);

  /** ISO 8601 week number of a day. */
  function isoWeek(n) {
    const thursday = n - ((weekday(n) + 6) % 7) + 3;
    const firstThursday = ymd(yearOf(thursday), 1, 4);
    return 1 + Math.round((thursday - (firstThursday - ((weekday(firstThursday) + 6) % 7) + 3)) / 7);
  }

  /** Easter Sunday (Gregorian calendar, anonymous algorithm). */
  function easter(year) {
    const a = year % 19, b = Math.floor(year / 100), c = year % 100, d = Math.floor(b / 4), e = b % 4;
    const f = Math.floor((b + 8) / 25), g = Math.floor((b - f + 1) / 3), h = (19 * a + b - d - g + 15) % 30;
    const i = Math.floor(c / 4), k = c % 4, l = (32 + 2 * e + 2 * i - h - k) % 7, m = Math.floor((a + 11 * h + 22 * l) / 451);
    const month = Math.floor((h + l - 7 * m + 114) / 31), day = ((h + l - 7 * m + 114) % 31) + 1;
    return ymd(year, month, day);
  }

  /** The closures ERA's published lists follow (2026 and 2027), for a year ERA has not published yet.
   *  Reproduces both published years on working days, except the exact year-end dates. */
  function ruleClosures(year) {
    const e = easter(year);
    return [
      { from: e - 3, to: e + 1, label: 'Easter (Holy Thursday to Easter Monday)' },
      { from: ymd(year, 5, 1), to: ymd(year, 5, 1), label: 'Labour Day' },
      { from: ymd(year, 5, 9), to: ymd(year, 5, 9), label: 'Europe Day' },
      { from: e + 39, to: e + 40, label: 'Ascension (Thursday and Friday)' },
      { from: e + 50, to: e + 50, label: 'Whit Monday' },
      { from: ymd(year, 7, 14), to: ymd(year, 7, 14), label: '14 July' },
      { from: ymd(year, 11, 1), to: ymd(year, 11, 2), label: 'All Saints and All Souls' },
      { from: ymd(year, 12, 24), to: ymd(year + 1, 1, 1), label: 'Year-end closure' },
    ].map(c => Object.assign(c, { assumed: true }));
  }

  /** Lines such as '2027-03-25..2027-03-29 Easter' or '2027-07-14 14 July' → closures and errors. */
  function parseClosures(lines) {
    const closures = [], errors = [];
    (Array.isArray(lines) ? lines : String(lines || '').split('\n')).forEach((raw, i) => {
      const line = String(raw).replace(/#.*$/, '').trim();
      if (!line) return;
      const m = /^(\d{4}-\d{2}-\d{2})(?:\s*(?:\.\.|–|—|to)\s*(\d{4}-\d{2}-\d{2}))?\s*(.*)$/.exec(line);
      const from = m ? toDay(m[1]) : NaN, to = m ? (m[2] ? toDay(m[2]) : from) : NaN;
      if (Number.isNaN(from) || Number.isNaN(to) || to < from) errors.push({ line: i + 1, text: line });
      else closures.push({ from, to, label: (m[3] || 'Closure').trim(), assumed: false });
    });
    return { closures, errors };
  }

  /** Published closures, plus rule-based ones after `publishedUntil` when `assume` is set. */
  function closuresFor(cfg, lastYear) {
    const { closures, errors } = parseClosures(cfg.closures);
    const until = toDay(cfg.closuresPublishedUntil);
    if (cfg.assumeLaterClosures && !Number.isNaN(until)) {
      for (let y = yearOf(until); y <= lastYear + 1; y++) {
        for (const c of ruleClosures(y)) {
          if (c.from > until) closures.push(c);
          else if (c.to > until) closures.push(Object.assign({}, c, { from: until + 1 }));
        }
      }
    }
    closures.sort((a, b) => a.from - b.from || a.to - b.to);
    return { closures, errors };
  }

  /** mulberry32: a small seeded generator, so a "random" roadmap can be reproduced. */
  function rng(seed) {
    let a = (seed >>> 0) || 1;
    return function () {
      a = (a + 0x6D2B79F5) >>> 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  const num = (v, d) => (Number.isFinite(+v) && v !== '' && v !== null ? +v : d);

  /** Fill gaps and fix inconsistent settings; returns [normalised config, warnings]. */
  function normalise(input) {
    const c = JSON.parse(JSON.stringify(input || {}));
    const w = [];
    c.cadence = c.cadence || {};
    const k = c.cadence;
    k.zWeeks = Math.max(1, Math.round(num(k.zWeeks, 2)));
    for (const [lo, hi, dl, dh] of [['yMinWeeks', 'yMaxWeeks', 6, 8], ['xMinWeeks', 'xMaxWeeks', 14, 16]]) {
      k[lo] = Math.max(1, num(k[lo], dl)); k[hi] = Math.max(1, num(k[hi], dh));
      if (k[lo] > k[hi]) { w.push(`${lo} is above ${hi}: swapped.`); [k[lo], k[hi]] = [k[hi], k[lo]]; }
    }
    if (k.yMinWeeks >= k.xMinWeeks) w.push('The y interval is not shorter than the x interval: y releases will rarely ship.');
    c.start = c.start || {};
    if (!/^\d+\.\d+\.\d+$/.test(String(c.start.version || ''))) { w.push('Start version must look like 4.0.1: using 4.0.1.'); c.start.version = '4.0.1'; }
    if (Number.isNaN(toDay(c.start.date))) { w.push('Start date is not a date: using 2026-12-14.'); c.start.date = '2026-12-14'; }
    c.previous = c.previous || {};
    c.pick = ['earliest', 'middle', 'latest', 'random'].includes(c.pick) ? c.pick : 'earliest';
    c.closurePolicy = ['next', 'previous', 'skip'].includes(c.closurePolicy) ? c.closurePolicy : 'next';
    c.maxShiftDays = Math.max(0, Math.round(num(c.maxShiftDays, 7)));
    c.zShare = Math.min(1, Math.max(0, num(c.zShare, 1)));
    c.seed = Math.round(num(c.seed, 1));
    c.runs = Math.min(5000, Math.max(1, Math.round(num(c.runs, 500))));
    c.mergeYIntoX = c.mergeYIntoX !== false;
    c.workingDays = Array.isArray(c.workingDays) && c.workingDays.length ? c.workingDays.map(Number) : [1, 2, 3, 4, 5];
    const startYear = yearOf(toDay(c.start.date));
    c.endYear = Math.min(startYear + 15, Math.max(startYear, Math.round(num(c.endYear, startYear + 3))));
    c.pinPolicy = c.pinPolicy === 'cadence' ? 'cadence' : 'pin';
    c.queue = c.queue === 'due' ? 'due' : 'list';
    c.pinConflict = ['least', 'wait', 'squeeze'].includes(c.pinConflict) ? c.pinConflict : 'least';
    c.domainsPerX = Math.max(0, Math.round(num(c.domainsPerX, 1)));
    c.xNeedsContent = c.xNeedsContent === true;
    c.deadlineLeadWeeks = Math.max(0, num(c.deadlineLeadWeeks, 0));
    c.deadlines = Array.isArray(c.deadlines) ? c.deadlines : [];
    c.milestones = Array.isArray(c.milestones) ? c.milestones : [];
    c.labels = Object.assign({ x: 'x release (major)', y: 'y release', z: 'z release (minor)', rc: 'release candidate' }, c.labels || {});
    return [c, w];
  }

  const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];

  /** Domains to integrate: one-off domains queue for x releases; a domain with `months` is a recurring
   *  update published in each of those months (a "pin"): it needs an x release in the month `lagMonths`
   *  later, or with `release: 'y'`, a y release around the 15th of that month. */
  function normaliseDomains(list, warnings) {
    const out = [];
    (Array.isArray(list) ? list : []).forEach((d, i) => {
      if (!d || !String(d.name || '').trim()) return;
      const months = (Array.isArray(d.months) ? d.months : String(d.months || '').split(/[\s,;]+/))
        .map(Number).filter(m => Number.isInteger(m) && m >= 1 && m <= 12);
      const o = { name: String(d.name).trim(), order: i, note: d.note || '', months: [...new Set(months)].sort((a, b) => a - b),
        ready: d.ready || '', due: d.due || '', from: d.from || '', release: d.release === 'y' ? 'y' : 'x', lagMonths: Math.max(0, Math.round(num(d.lagMonths, 0))) };
      for (const f of ['ready', 'due', 'from']) if (o[f] && Number.isNaN(toDay(o[f]))) { warnings.push(`${o.name}: "${o[f]}" is not a date (${f}), ignored.`); o[f] = ''; }
      out.push(o);
    });
    return out;
  }

  const KINDS = ['legal', 'programme', 'context'];
  /** Regulatory deadlines: a date in a regulation (legal), in ERA's programming document (programme) or for
   *  information (context). A deadline names the domains that must ship before it, `leadWeeks` ahead (the
   *  time the sector needs to adopt the release); without domains it only shows the version in force. */
  function normaliseDeadlines(list, warnings, domainNames, leadWeeks) {
    const out = [];
    (Array.isArray(list) ? list : []).forEach((d, i) => {
      if (!d || !String(d.label || '').trim()) return;
      const day = toDay(d.date);
      if (Number.isNaN(day)) { warnings.push(`Deadline "${d.label}": "${d.date}" is not a date, ignored.`); return; }
      const domains = (Array.isArray(d.domains) ? d.domains : d.domains ? [d.domains] : []).map(n => String(n).trim()).filter(Boolean);
      for (const n of domains) if (!domainNames.has(n)) warnings.push(`Deadline "${d.label}" names the domain "${n}", which is not in the list.`);
      const lead = Math.max(0, num(d.leadWeeks, leadWeeks));
      out.push({ label: String(d.label).trim(), order: i, date: d.date, day, need: day - Math.round(lead * 7), leadWeeks: lead,
        kind: KINDS.includes(d.kind) ? d.kind : 'legal', regulation: d.regulation || '', roles: Array.isArray(d.roles) ? d.roles : [],
        domains: domains.filter(n => domainNames.has(n)), source: d.source || '', verified: d.verified !== false, note: d.note || '' });
    });
    return out.sort((a, b) => a.day - b.day || a.order - b.order);
  }

  const vcmp = (a, b) => a[0] - b[0] || a[1] - b[1] || a[2] - b[2];
  /** Fixed releases: { version: 'x.y.0', on: 'YYYY-MM-DD' (around that date), by: 'YYYY-MM-DD' (at the latest),
   *  domains: [...] }. An x.0.0 version is the x release of that major; an x.y.0 version (y > 0) is the y-th
   *  y release of major x. With `on`, the release takes the train slot nearest to the date (the earlier one on
   *  a tie); without, it follows the cadence. A version with a pre-release part (5.0.0-rc.1) is a release
   *  candidate of x.y.0: `weeksBefore` weeks before it (default 4), or on `on`, with drafts of its domains. */
  function normaliseMilestones(list, warnings, domainNames, startVersion) {
    const out = [], seen = new Set(), start = startVersion.split('.').map(Number);
    (Array.isArray(list) ? list : []).forEach(m => {
      if (!m) return;
      const v = String(m.version || '').trim().replace(/^v/i, '');
      const parts = /^(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z][0-9A-Za-z.-]*))?$/.exec(v);
      if (!parts) { warnings.push(`Fixed release "${m.version || ''}": not a version such as 4.2.0 or 5.0.0-rc.1, ignored.`); return; }
      const [M, N, Z] = parts.slice(1, 4).map(Number), candidate = !!parts[4];
      if (Z !== 0) { warnings.push(`Fixed release v${v}: only x and y releases (x.y.0) can be fixed, ignored.`); return; }
      if (seen.has(v)) { warnings.push(`Fixed release v${v} is listed twice: the first is used.`); return; }
      seen.add(v);
      const byDay = m.by ? toDay(m.by) : Infinity, onDay = m.on ? toDay(m.on) : NaN;
      if (Number.isNaN(byDay)) { warnings.push(`Fixed release v${v}: "${m.by}" is not a date, ignored.`); return; }
      if (m.on && Number.isNaN(onDay)) { warnings.push(`Fixed release v${v}: "${m.on}" is not a date, ignored.`); return; }
      const domains = (Array.isArray(m.domains) ? m.domains : m.domains ? [m.domains] : []).map(n => String(n).trim()).filter(Boolean);
      for (const n of domains) if (!domainNames.has(n)) warnings.push(`Fixed release v${v} names the domain "${n}", which is not in the list.`);
      const passed = vcmp([M, N, Z], start) <= 0;
      if (passed) warnings.push(`Fixed release v${v} is not after the first version (${startVersion}): ignored.`);
      out.push({ version: v, major: M, minor: N, level: candidate ? 'candidate' : N === 0 ? 'x' : 'y', base: `${M}.${N}.${Z}`,
        weeksBefore: Math.max(0, num(m.weeksBefore, 4)), by: m.by || '', byDay, on: m.on || '', onDay, note: m.note || '',
        domains: domains.filter(n => domainNames.has(n)), passed, release: null });
    });
    return out;
  }

  /** Run one simulation. Returns the releases, the skipped slots, the windows x and y releases were picked
   *  from, the pins (recurring updates) and the domains with the release that delivers each, the closures
   *  used and warnings. */
  function simulate(input, seedOverride) {
    const [cfg, warnings] = normalise(input);
    const k = cfg.cadence, random = rng(seedOverride !== undefined ? seedOverride : cfg.seed);
    const start = toDay(cfg.start.date), end = ymd(cfg.endYear, 12, 31);
    const { closures, errors } = closuresFor(cfg, cfg.endYear);
    errors.forEach(e => warnings.push(`Closure line ${e.line} is not understood: "${e.text}".`));
    const domains = normaliseDomains(cfg.domains, warnings);
    const deadlines = normaliseDeadlines(cfg.deadlines, warnings, new Set(domains.map(d => d.name)), cfg.deadlineLeadWeeks);
    const fixedAll = normaliseMilestones(cfg.milestones, warnings, new Set(domains.filter(d => !d.months.length).map(d => d.name)), cfg.start.version)
      .filter(m => !m.passed);
    const milestones = fixedAll.filter(m => m.level !== 'candidate'), candidates = fixedAll.filter(m => m.level === 'candidate');

    const closed = new Map();
    for (const c of closures) for (let d = c.from; d <= c.to; d++) if (!closed.has(d)) closed.set(d, c);
    const working = d => cfg.workingDays.includes(weekday(d)) && !closed.has(d);
    const why = d => (closed.has(d) ? closed.get(d).label : 'weekend');

    // The train: planned slots every zWeeks, each moved off non-working days or skipped.
    const step = k.zWeeks * 7, ships = [], skipped = [];
    let prev = -Infinity;
    for (let p = start; p <= end; p += step) {
      let day = working(p) ? p : null;
      if (day === null && cfg.closurePolicy !== 'skip') {
        const dir = cfg.closurePolicy === 'previous' ? -1 : 1;
        for (let s = 1; s <= cfg.maxShiftDays; s++) {
          const d = p + dir * s;
          if (dir > 0 ? d >= p + step : d <= prev) break;
          if (working(d)) { day = d; break; }
        }
      }
      if (day === null) skipped.push({ planned: p, reason: why(p) });
      else { ships.push({ planned: p, actual: day, reason: day === p ? '' : why(p) }); prev = day; }
    }
    if (!ships.length) return { config: cfg, releases: [], candidates: [], skipped, windows: [], pins: [], domains: [], milestones: [], deadlines: [], closures, warnings: warnings.concat('No release-train slot ships.') };
    if (ships[0].planned !== start) warnings.push('The start date is not a working day; the first release ships on the first working slot.');

    // The train slot after `after` nearest to `day`, not before `from` (the earlier one on a tie).
    const nearest = (after, day, from) => {
      let best = -1;
      for (let j = after + 1; j < ships.length; j++) {
        const a = ships[j].actual;
        if (a < from) continue;
        if (best < 0 || Math.abs(a - day) < Math.abs(ships[best].actual - day)) best = j;
        else if (a > day) break;
      }
      return best;
    };
    // Pins: one per publication month of each recurring domain, from its `from` date (or the start) on. An x pin
    // is the whole month `lagMonths` later; a y pin is the train slot nearest to the 15th of that month.
    const pins = [];
    for (const d of domains) {
      if (!d.months.length) continue;
      const from = Math.max(start, d.from ? toDay(d.from) : start);
      for (let y = yearOf(from); y <= cfg.endYear; y++) for (const m of d.months) {
        const published = ymd(y, m, 1), lo = ymd(y, m + d.lagMonths, 1), hi = ymd(y, m + d.lagMonths + 1, 1) - 1;
        if (ymd(y, m + 1, 1) - 1 < from || lo > end) continue;
        const p = { domain: d.name, label: `${d.name}, ${MONTHS[m - 1]} ${y}`, level: d.release, published, from: lo, to: hi, servedBy: null, onTime: null };
        if (d.release === 'y') {
          p.target = ymd(y, m + d.lagMonths, 15);
          if (p.target > end) continue;
          p.idx = nearest(-1, p.target, published);
          p.from = p.to = p.idx >= 0 ? ships[p.idx].actual : p.target;
        }
        pins.push(p);
      }
    }
    pins.sort((a, b) => a.from - b.from);
    // A one-off domain is due by its own date or by the earliest deadline that needs it, whichever comes first.
    // A domain in a fixed release ships in that release, due by its date.
    const oneOff = domains.filter(d => !d.months.length).map(d => {
      let dueDay = d.due ? toDay(d.due) : Infinity, dueBy = d.due ? 'own' : '';
      for (const l of deadlines) if (l.domains.includes(d.name) && l.need >= start && l.need < dueDay) { dueDay = l.need; dueBy = l.label; }
      const m = milestones.find(o => o.domains.includes(d.name));   // release candidates only draft a domain
      if (m && m.byDay < dueDay) { dueDay = m.byDay; dueBy = 'fixed release v' + m.version; }
      return Object.assign(d, { readyDay: d.ready ? toDay(d.ready) : -Infinity, dueDay, dueBy, release: null, milestone: m ? m.version : null });
    });
    const queue = cfg.queue === 'due' ? oneOff.slice().sort((a, b) => a.dueDay - b.dueDay || a.order - b.order) : oneOff;
    // the updates a release on `day` delivers: an x release all those due, a y release those meant for one
    const pinsDue = (day, level) => pins.filter(p => !p.servedBy && p.from <= day && (level === 'x' || p.level === 'y'));
    const readyAt = day => queue.filter(d => !d.release && !d.milestone && d.readyDay <= day);
    const hasContent = day => pinsDue(day, 'x').length > 0 || readyAt(day).length > 0;
    const pinned = cfg.pinPolicy === 'pin';

    const choose = list => !list.length ? -1
      : cfg.pick === 'latest' ? list[list.length - 1]
      : cfg.pick === 'middle' ? list[Math.floor((list.length - 1) / 2)]
      : cfg.pick === 'random' ? list[Math.floor(random() * list.length)]
      : list[0];
    const between = (after, lo, hi) => { const r = []; for (let j = after + 1; j < ships.length; j++) { const a = ships[j].actual; if (a > hi) break; if (a >= lo) r.push(j); } return r; };
    const firstFrom = (after, lo, ok) => { for (let j = after + 1; j < ships.length; j++) if (ships[j].actual >= lo && (!ok || ok(j))) return j; return -1; };

    let lastX = toDay(cfg.previous.x), lastY = toDay(cfg.previous.y);
    if (Number.isNaN(lastX)) lastX = ships[0].actual;
    if (Number.isNaN(lastY) || lastY < lastX) lastY = lastX;
    const xMin = k.xMinWeeks * 7, xMax = k.xMaxWeeks * 7;

    // The next x release: in the cadence window, but steered so that the pinned months get one.
    // The fixed y release still to come in the current major, if any: no x release before it.
    const heldBy = () => milestones.find(m => m.level === 'y' && !m.release && m.major === ver[0] && m.minor > ver[1]);
    const readyOf = m => Math.max(-Infinity, ...m.domains.map(n => oneOff.find(d => d.name === n).readyDay));
    function planX(i) {
      const lo = lastX + xMin, hi = lastX + xMax, now = ships[i].actual;
      const plan = { level: 'x', from: lo, to: hi, idx: -1, late: false, pin: null };
      const h = heldBy();
      if (h) return Object.assign(plan, { held: h.version });
      const fx = milestones.find(m => m.level === 'x' && !m.release && m.major === ver[0] + 1 && Number.isFinite(m.onDay));
      if (fx) return Object.assign(plan, { idx: nearest(i, fx.onDay, readyOf(fx)), fixed: fx.version });
      const P = pinned ? pins.find(p => p.level === 'x' && !p.servedBy && p.to > now) : null;
      const next = i + 1 < ships.length ? ships[i + 1].actual : Infinity;
      if (hi < next && P && P.to - next < xMin) {             // held past its window, and the next pinned month is too
        plan.pin = P.label; plan.late = true;                 // close for two x releases: ship once, in that month
        const inPin = between(i, P.from, P.to);
        plan.idx = inPin.length ? choose(inPin) : -1;
      } else if (P && P.from <= hi) {                               // the pin is reachable in this cycle: release in it
        plan.pin = P.label;
        plan.idx = choose(between(i, Math.max(lo, P.from), Math.min(hi, P.to)));
        if (plan.idx < 0) {                                  // the cadence window misses the month: the pin wins
          const inPin = between(i, P.from, P.to);
          plan.idx = !inPin.length ? -1 : P.to < lo ? inPin[inPin.length - 1] : inPin[0];
        }
      } else if (P) {                                        // the pin is later: leave room to reach it
        const feasible = between(i, Math.max(lo, P.from - xMax), Math.min(hi, P.to - xMin));
        if (feasible.length) plan.idx = choose(feasible);
        else if (lo > P.to - xMin) {                         // no room for a regular x before the pin
          const inPin = between(i, P.from, P.to), cand = between(i, lo, hi);
          if (inPin.length) {
            // wait: one long gap up to the pin; squeeze: one more x now, then a short gap to the pin
            const longBy = ships[inPin[0]].actual - lastX - xMax;
            const shortBy = cand.length ? xMin - (ships[inPin[inPin.length - 1]].actual - ships[cand[0]].actual) : Infinity;
            const wait = cfg.pinConflict === 'wait' || !cand.length || (cfg.pinConflict === 'least' && longBy <= shortBy);
            if (wait) { plan.pin = P.label; plan.idx = inPin[0]; } else plan.idx = cand[0];
          }
        }
      }
      if (plan.idx < 0 && !plan.pin && pinned) {           // a y update due in the window: the x release ships it
        const Q = pins.find(p => p.level === 'y' && !p.servedBy && p.idx > i && p.from >= lo && p.from <= hi);
        if (Q) { plan.idx = Q.idx; plan.pin = Q.label; }
      }
      if (plan.idx < 0 && !plan.pin) plan.idx = choose(between(i, lo, hi));
      if (plan.idx < 0) { plan.idx = firstFrom(i, lo); plan.late = plan.idx >= 0; }
      if (plan.idx >= 0 && cfg.xNeedsContent && !hasContent(ships[plan.idx].actual)) {
        const j = firstFrom(plan.idx - 1, ships[plan.idx].actual, j2 => hasContent(ships[j2].actual));
        plan.late = plan.late || j !== plan.idx; plan.idx = j; plan.waited = true;
      }
      return plan;
    }
    function planY(i, x) {
      const lo = lastY + k.yMinWeeks * 7, hi = lastY + k.yMaxWeeks * 7, gap = k.yMinWeeks * 7;
      // the next y release is a fixed one: it waits for its domains, and x releases wait for it
      const m = milestones.find(o => o.level === 'y' && !o.release && o.major === ver[0] && o.minor === ver[1] + 1);
      if (m && Number.isFinite(m.onDay)) return { level: 'y', from: m.onDay, to: m.onDay, idx: nearest(i, m.onDay, readyOf(m)), late: false, merged: false, fixed: m.version, target: true };
      const from = m ? Math.max(lo, readyOf(m)) : lo;
      const fits = j => x.idx < 0 || (cfg.mergeYIntoX ? j < x.idx && ships[x.idx].actual - ships[j].actual >= gap : j !== x.idx);
      // a recurring update due in a y release before the next x: it ships on its slot, and a regular y only
      // if it leaves yMinWeeks before that slot
      const P = pinned && !m ? pins.find(p => p.level === 'y' && !p.servedBy && p.idx > i) : null;
      if (P && (x.idx < 0 || P.idx < x.idx)) {
        const plan = { level: 'y', from: lo, to: hi, idx: P.idx, late: false, merged: false, fixed: null, pin: P.label };
        const room = P.from <= hi ? [] : between(i, from, Math.min(hi, P.from - gap)).filter(fits);
        if (room.length) return Object.assign(plan, { idx: choose(room), pin: null });
        return plan;
      }
      let idx = from <= hi ? choose(between(i, from, hi).filter(fits)) : -1, late = false, merged = false;
      if (idx < 0) {
        const j = firstFrom(i, from);
        if (j >= 0 && fits(j)) { idx = j; late = true; } else merged = x.idx >= 0;
      }
      return { level: 'y', from: lo, to: hi, idx, late, merged, fixed: m ? m.version : null };
    }

    const [X, Y, Z] = cfg.start.version.split('.').map(Number);
    let ver = [X, Y, Z];
    const releases = [], windows = [];
    const add = (s, type, extra) => {
      const r = Object.assign({ version: ver.join('.'), type, planned: s.planned, actual: s.actual, shift: s.actual - s.planned, reason: s.reason }, extra || {});
      releases.push(r);
      return r;
    };

    // A release ships the recurring updates due.
    const serve = (r, level) => {
      for (const p of pinsDue(r.actual, level)) { p.servedBy = r.version; p.servedOn = r.actual; p.servedType = level; p.onTime = r.actual <= p.to; r.pins.push(p.label + (p.onTime ? '' : ' (late)')); }
    };
    // A fixed release ships its domains.
    const deliver = (m, r, day) => {
      m.release = r.version; m.shipped = day; m.onTime = day <= m.byDay;
      r.fixed = m.version; r.fixedBy = m.by; r.fixedOn = m.on; r.domains = r.domains || [];
      for (const n of m.domains) {
        const d = oneOff.find(o => o.name === n);
        if (d.release) continue;
        d.release = r.version; d.releasedOn = day; d.releaseType = r.type; d.onTime = day <= d.dueDay; r.domains.push(n);
      }
    };

    add(ships[0], cfg.start.type || 'z', { start: true });
    let x = planX(0), y = planY(0, x);
    for (let i = 1; i < ships.length; i++) {
      const s = ships[i];
      if (i === x.idx) {
        ver = [ver[0] + 1, 0, 0];
        const merged = y.merged || (y.idx > i);
        if (merged) windows.push(Object.assign({}, y, { merged: true, into: ver.join('.'), chosen: null }));
        const r = add(s, 'x', { late: x.late, mergedY: merged, gapDays: s.actual - lastX, pins: [], domains: [] });
        serve(r, 'x');
        const mx = milestones.find(m => m.level === 'x' && !m.release && m.major === ver[0]);
        if (mx) deliver(mx, r, s.actual);
        for (const d of readyAt(s.actual).slice(0, Math.max(0, cfg.domainsPerX))) {
          d.release = r.version; d.releasedOn = s.actual; d.releaseType = 'x'; d.onTime = s.actual <= d.dueDay; r.domains.push(d.name);
        }
        windows.push(Object.assign({}, x, { chosen: s.actual }));
        lastX = lastY = s.actual;
        x = planX(i); y = planY(i, x);
      } else if (i === y.idx) {
        ver = [ver[0], ver[1] + 1, 0];
        const r = add(s, 'y', { late: y.late, gapDays: s.actual - lastY, pins: [] });
        serve(r, 'y');
        const my = milestones.find(m => m.level === 'y' && !m.release && m.major === ver[0] && m.minor === ver[1]);
        if (my) deliver(my, r, s.actual);
        windows.push(Object.assign({}, y, { chosen: s.actual }));
        lastY = s.actual;
        if (x.held) x = planX(i);
        y = planY(i, x);
      } else if (cfg.zShare >= 1 || random() < cfg.zShare) {
        ver = [ver[0], ver[1], ver[2] + 1];
        add(s, 'z');
      } else {
        skipped.push({ planned: s.planned, reason: 'no z content (simulated)' });
      }
    }
    // Windows still open at the end of the horizon, so the chart can show what comes next.
    for (const p of [x, y]) if (p.idx < 0 && p.from <= end && !p.merged) windows.push(Object.assign({}, p, { chosen: null, open: true }));
    // Cadence checks: x gaps outside [xMin, xMax], y-level gaps under yMin.
    for (const r of releases) {
      if (r.type === 'x') r.gapFlag = r.gapDays < xMin ? 'short' : r.gapDays > xMax ? 'long' : null;
      if (r.type === 'y') r.gapFlag = r.gapDays < k.yMinWeeks * 7 ? 'short' : null;
    }
    skipped.sort((a, b) => a.planned - b.planned);
    // Release candidates: before their release, on the previous working day; they take no train slot.
    const prevWorking = d => { for (let s = 0; s < 21; s++) if (working(d - s)) return d - s; return d; };
    const rcs = candidates.map(c => {
      const base = releases.find(r => r.version === c.base);
      let day = Number.isFinite(c.onDay) ? c.onDay : base ? base.actual - Math.round(c.weeksBefore * 7) : NaN;
      if (Number.isFinite(day)) day = prevWorking(day);
      const shipped = Number.isFinite(day) && day >= start && day <= end;
      if (shipped && base && day >= base.actual) warnings.push(`Release candidate v${c.version} is not before v${c.base}.`);
      const onTime = shipped && day <= c.byDay;
      if (!onTime && c.byDay <= end) warnings.push(`Release candidate v${c.version} does not ship by ${c.by}.`);
      if (shipped) for (const n of c.domains) {
        const d = oneOff.find(o => o.name === n);
        if (!d.draft || day < d.draftOn) { d.draft = c.version; d.draftOn = day; }
      }
      return { version: c.version, base: c.base, type: 'rc', candidate: true, actual: shipped ? day : null, planned: shipped ? day : null, shift: 0, reason: '',
        weeksBefore: Number.isFinite(c.onDay) ? null : c.weeksBefore, fixedOn: c.on, fixedBy: c.by, domains: c.domains.slice(), note: c.note,
        baseOn: base ? base.actual : null, status: shipped ? (onTime ? 'on time' : 'late') : c.byDay <= end ? 'late' : 'not reached' };
    });
    const domainStatus = oneOff.map(d => ({ name: d.name, note: d.note, ready: d.ready, due: d.due, release: d.release, releasedOn: d.release ? d.releasedOn : null,
      releaseType: d.release ? d.releaseType : null, milestone: d.milestone,
      draft: d.draft || null, draftOn: d.draft ? d.draftOn : null,
      dueDay: Number.isFinite(d.dueDay) ? d.dueDay : null, dueBy: d.dueBy,
      status: d.release && d.onTime ? 'on time' : d.draft && d.draftOn <= d.dueDay ? 'candidate on time'
        : !d.release ? (d.dueDay <= end ? 'late' : 'not scheduled') : 'late' }));
    for (const p of pins) p.status = !p.servedBy ? (p.to < end ? 'missed' : 'open') : p.onTime ? 'on time' : 'late';
    const prevX = toDay(cfg.previous.x), previous = Number.isNaN(prevX) || !cfg.previous.version ? null : { version: cfg.previous.version, type: 'x', actual: prevX };
    const fixed = milestones.map(m => ({ version: m.version, level: m.level, by: m.by, byDay: Number.isFinite(m.byDay) ? m.byDay : null, on: m.on, onDay: Number.isFinite(m.onDay) ? m.onDay : null, domains: m.domains, note: m.note,
      release: m.release, shipped: m.release ? m.shipped : null, status: m.release ? (m.onTime ? 'on time' : 'late') : m.byDay <= end ? 'late' : 'not reached' }));
    for (const m of milestones) if (!m.release && m.byDay <= end) warnings.push(`Fixed release v${m.version} does not ship by ${m.by}.`);
    return { config: cfg, releases, candidates: rcs, skipped, windows, pins, domains: domainStatus, milestones: fixed, deadlines: assess(deadlines, releases, domainStatus, pins, start, end, previous), closures, warnings };
  }

  /** For each deadline: the version in force on its date, the next x release, and for the domains it needs
   *  the release that delivers each and the margin (days between that release and the date it was needed by).
   *  Status: met | late | not delivered (in the horizon) | before start | reference (no domain). */
  function assess(deadlines, releases, domains, pins, start, end, previous) {
    if (previous && (!releases.length || previous.actual < releases[0].actual)) releases = [previous].concat(releases);
    return deadlines.map(l => {
      const before = releases.filter(r => r.actual <= l.day), lastX = before.filter(r => r.type === 'x').pop();
      const nextX = releases.find(r => r.type === 'x' && r.actual > l.day);
      const deliveries = l.domains.map(n => {
        const d = domains.find(o => o.name === n);
        if (d) return { domain: n, release: d.release, on: d.releasedOn, margin: d.release ? l.need - d.releasedOn : null };
        // a recurring domain: the last update delivered before the date it is needed by
        const p = pins.filter(q => q.domain === n && q.servedOn != null && q.servedOn <= l.need).pop();
        return { domain: n, release: p ? p.servedBy : null, on: p ? p.servedOn : null, margin: p ? l.need - p.servedOn : null };
      });
      const margins = deliveries.filter(d => d.margin !== null).map(d => d.margin);
      const status = l.day < start ? 'before start' : !deliveries.length ? 'reference'
        : deliveries.some(d => d.margin === null) ? (l.need <= end ? 'not delivered' : 'beyond horizon')
        : Math.min(...margins) < 0 ? 'late' : 'met';
      return Object.assign({}, l, { inForce: before.length ? before[before.length - 1].version : null, inForceX: lastX ? lastX.version : null,
        nextX: nextX ? nextX.version : null, nextXOn: nextX ? nextX.actual : null, deliveries, margin: margins.length ? Math.min(...margins) : null, status });
    });
  }

  /** Releases per year and type. */
  function countByYear(releases) {
    const out = {};
    for (const r of releases) {
      const y = yearOf(r.actual);
      const o = out[y] || (out[y] = { x: 0, y: 0, z: 0, total: 0, domains: 0, breaks: 0 });
      o[r.type]++; o.total++;
      if (r.domains) o.domains += r.domains.length;
      if (r.type === 'x' && r.gapFlag) o.breaks++;
    }
    return out;
  }

  /** Repeat the simulation with seeds seed … seed+runs-1; per year and type: min, median, max. */
  function monteCarlo(input, runs) {
    const [cfg] = normalise(input);
    const n = runs || cfg.runs, samples = {};
    for (let r = 0; r < n; r++) {
      const counts = countByYear(simulate(cfg, cfg.seed + r).releases);
      for (let yr = yearOf(toDay(cfg.start.date)); yr <= cfg.endYear; yr++) {
        const c = counts[yr] || { x: 0, y: 0, z: 0, total: 0, domains: 0, breaks: 0 };
        const s = samples[yr] || (samples[yr] = { x: [], y: [], z: [], total: [], domains: [], breaks: [] });
        for (const t of Object.keys(s)) s[t].push(c[t]);
      }
    }
    const out = {};
    for (const [yr, s] of Object.entries(samples)) {
      out[yr] = {};
      for (const [t, v] of Object.entries(s)) {
        v.sort((a, b) => a - b);
        out[yr][t] = { min: v[0], median: v[Math.floor((v.length - 1) / 2)], max: v[v.length - 1] };
      }
    }
    return { runs: n, years: out };
  }

  /** Whether a configuration has any randomness (so a Monte Carlo summary is worth showing). */
  const isRandom = input => { const [c] = normalise(input); return c.pick === 'random' || c.zShare < 1; };

  function toCSV(releases, labels) {
    const rows = [['date', 'weekday', 'version', 'type', 'planned', 'shift_days', 'note']];
    const days = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
    for (const r of releases) rows.push([fromDay(r.actual), days[weekday(r.actual)], 'v' + r.version, labels ? labels[r.type] : r.type,
      fromDay(r.planned), r.shift, noteOf(r)]);
    return rows.map(r => r.map(v => /[",\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : v).join(',')).join('\n') + '\n';
  }

  function noteOf(r) {
    const n = [];
    if (r.start) n.push('start of the simulation');
    if (r.candidate) n.push(`release candidate of v${r.base}` + (r.weeksBefore != null && r.baseOn != null ? `, ${r.weeksBefore} weeks before it` : r.fixedOn ? ', around ' + r.fixedOn : ''));
    if (r.shift) n.push(`moved ${r.shift > 0 ? '+' : ''}${r.shift} d: ${r.reason}`);
    if (r.late) n.push('later than its window');
    if (r.mergedY) n.push('the y release due before it is folded in');
    if (r.fixed && !r.candidate) n.push('fixed release' + (r.fixedOn ? ', around ' + r.fixedOn : '') + (r.fixedBy ? ', due by ' + r.fixedBy : ''));
    if (r.domains && r.domains.length) n.push((r.candidate ? 'draft: ' : 'new: ') + r.domains.join(', '));
    if (r.pins && r.pins.length) n.push('update: ' + r.pins.join(', '));
    if (r.gapFlag) n.push(`${r.gapFlag === 'short' ? 'shorter' : 'longer'} than the ${r.type} cadence (${Math.round(r.gapDays / 7 * 10) / 10} weeks)`);
    return n.join('; ');
  }

  /** The deadline assessment as CSV. */
  function deadlinesToCSV(deadlines) {
    const rows = [['date', 'deadline', 'kind', 'regulation', 'roles', 'verified', 'needed_by', 'domains', 'delivered_in', 'margin_weeks', 'status', 'version_in_force', 'next_x', 'source']];
    for (const l of deadlines) rows.push([l.date, l.label, l.kind, l.regulation, l.roles.join(' '), l.verified ? 'yes' : 'no', fromDay(l.need), l.domains.join('; '),
      l.deliveries.map(d => d.release ? `v${d.release} (${fromDay(d.on)})` : 'none').join('; '), l.margin === null ? '' : Math.round(l.margin / 7 * 10) / 10,
      l.status, l.inForce ? 'v' + l.inForce : '', l.nextX ? 'v' + l.nextX : '', l.source]);
    return rows.map(r => r.map(v => /[",\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : v).join(',')).join('\n') + '\n';
  }

  function toICS(releases, labels, title, deadlines) {
    const stamp = new Date().toISOString().replace(/[-:]/g, '').replace(/\.\d+Z$/, 'Z');
    const esc = s => String(s).replace(/[\\;,]/g, m => '\\' + m).replace(/\n/g, '\\n');
    const lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//onto-dissemination//onto-timeline//EN', 'CALSCALE:GREGORIAN',
      'X-WR-CALNAME:' + esc(title || 'Ontology releases')];
    for (const r of releases) {
      const d = fromDay(r.actual).replace(/-/g, ''), e = fromDay(r.actual + 1).replace(/-/g, '');
      lines.push('BEGIN:VEVENT', `UID:v${r.version}-${d}@onto-timeline`, 'DTSTAMP:' + stamp, 'DTSTART;VALUE=DATE:' + d, 'DTEND;VALUE=DATE:' + e,
        'SUMMARY:' + esc(`v${r.version} — ${labels ? labels[r.type] : r.type}`), 'DESCRIPTION:' + esc(noteOf(r) || 'Planned release'), 'END:VEVENT');
    }
    for (const l of deadlines || []) {
      const d = fromDay(l.day).replace(/-/g, ''), e = fromDay(l.day + 1).replace(/-/g, '');
      lines.push('BEGIN:VEVENT', `UID:deadline-${d}-${l.order}@onto-timeline`, 'DTSTAMP:' + stamp, 'DTSTART;VALUE=DATE:' + d, 'DTEND;VALUE=DATE:' + e,
        'SUMMARY:' + esc('Deadline: ' + l.label), 'DESCRIPTION:' + esc([l.regulation, l.status, l.source].filter(Boolean).join(' — ')), 'END:VEVENT');
    }
    lines.push('END:VCALENDAR');
    return lines.join('\r\n') + '\r\n';
  }

  return { MONTHS, toDay, fromDay, weekday, yearOf, isoWeek, easter, ruleClosures, parseClosures, closuresFor, normalise,
    simulate, countByYear, monteCarlo, isRandom, toCSV, toICS, noteOf, deadlinesToCSV };
}));
