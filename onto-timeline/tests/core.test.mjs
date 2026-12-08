// Run with: node --test onto-timeline/tests/core.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';

const require = createRequire(import.meta.url);
const T = require('../timeline-core.js');
const window = {};
new Function('window', readFileSync(new URL('../config.js', import.meta.url), 'utf8'))(window);
const DEFAULTS = window.ONTO_TIMELINE_DEFAULTS;
const D = T.toDay, F = T.fromDay;
const withCfg = patch => Object.assign(JSON.parse(JSON.stringify(DEFAULTS)), patch);

test('dates: Easter and ISO weeks', () => {
  assert.equal(F(T.easter(2026)), '2026-04-05');
  assert.equal(F(T.easter(2027)), '2027-03-28');
  assert.equal(F(T.easter(2028)), '2028-04-16');
  assert.equal(T.isoWeek(D('2026-12-14')), 51);
  assert.equal(T.isoWeek(D('2027-01-01')), 53);
  assert.equal(T.isoWeek(D('2027-01-04')), 1);
  assert.ok(Number.isNaN(D('2027-02-30')));
});

test("the closure rule reproduces ERA's published 2026 and 2027 closures on working days", () => {
  const { closures } = T.parseClosures(DEFAULTS.closures);
  for (const year of [2026, 2027]) {
    const days = list => {
      const s = new Set();
      for (const c of list) for (let d = c.from; d <= c.to; d++) {
        const wd = T.weekday(d);
        if (wd > 0 && wd < 6 && d >= D(`${year}-01-03`) && d <= D(`${year}-12-22`)) s.add(F(d));
      }
      return [...s].sort();
    };
    assert.deepEqual(days(T.ruleClosures(year)), days(closures), String(year));
  }
});

test('closure lines: ranges, single days and errors', () => {
  const { closures, errors } = T.parseClosures('2027-03-25..2027-03-29 Easter\n2027-07-14 14 July\n# comment\nnot a date\n2027-05-02..2027-05-01 backwards');
  assert.equal(closures.length, 2);
  assert.equal(closures[0].label, 'Easter');
  assert.equal(closures[1].from, closures[1].to);
  assert.deepEqual(errors.map(e => e.line), [4, 5]);
});

test('default roadmap: the first releases and the domains', () => {
  const r = T.simulate(DEFAULTS);
  assert.deepEqual(r.warnings, []);
  const rel = r.releases.map(x => [F(x.actual), x.type, x.version]);
  assert.deepEqual(rel[0], ['2026-12-14', 'z', '4.0.1']);
  // 28 Dec 2026 is in the year-end closure: the slot moves to 4 Jan 2027, which opens the y window.
  assert.deepEqual(rel[1], ['2027-01-04', 'y', '4.1.0']);
  assert.equal(r.releases[1].shift, 7);
  const x = r.releases.filter(v => v.type === 'x');
  // Due date first: NeTEx by July, the capacity regulation by its first capacity strategy (14 Dec 2027).
  assert.deepEqual(x.slice(0, 4).map(v => [F(v.actual), v.version, v.domains.join()]), [
    ['2027-03-08', '5.0.0', 'Transmodel, NeTEx, SIRI'], ['2027-06-14', '6.0.0', 'Capacity regulation'],
    ['2027-09-20', '7.0.0', 'ERSAD'], ['2027-12-13', '8.0.0', 'Digital Automatic Coupler'],
  ]);
  // Six SPD outputs are due in 2027 and four x releases ship: two slip into 2028.
  assert.deepEqual(r.domains.filter(d => d.status !== 'on time').map(d => [d.name, d.release]),
    [['RINF parameters 2026', '9.0.0'], ['Temporary capacity restrictions', '10.0.0']]);
  assert.equal(r.domains.find(d => d.name === 'Capacity regulation').dueBy, 'First capacity strategy (X-36, timetable 2031)');
  assert.equal(x[x.length - 1].version, '20.0.0');
  const tel = r.pins.filter(p => p.label.endsWith('2027'));
  assert.deepEqual(tel.map(p => [p.label, p.servedBy, p.status]), [
    ['TEL TSI update, June 2027', '6.0.0', 'on time'], ['TEL TSI update, December 2027', '8.0.0', 'on time'],
  ]);
  // Pinning June and December costs one x gap a year: 26 weeks cannot be cut into 14-16 week gaps.
  assert.equal(x[3].gapFlag, 'short');
});

const variants = {
  default: {},
  latest: { pick: 'latest' }, middle: { pick: 'middle' }, random: { pick: 'random', seed: 7 },
  previous: { closurePolicy: 'previous' }, skip: { closurePolicy: 'skip' },
  cadence: { pinPolicy: 'cadence' }, wait: { pinConflict: 'wait' }, squeeze: { pinConflict: 'squeeze' },
  noMerge: { mergeYIntoX: false }, needsContent: { xNeedsContent: true }, twoPerX: { domainsPerX: 2 }, sparseZ: { zShare: 0.6 },
};

for (const [name, patch] of Object.entries(variants)) {
  test(`invariants hold: ${name}`, () => {
    const cfg = withCfg(patch), r = T.simulate(cfg);
    const { closures } = T.closuresFor(T.normalise(cfg)[0], cfg.endYear);
    const closed = new Set();
    for (const c of closures) for (let d = c.from; d <= c.to; d++) closed.add(d);
    let prev = null;
    for (const v of r.releases) {
      assert.ok(T.weekday(v.actual) >= 1 && T.weekday(v.actual) <= 5, `${v.version} on a weekend`);
      assert.ok(!closed.has(v.actual), `${v.version} on a closure day (${F(v.actual)})`);
      assert.match(v.version, /^\d+\.\d+\.\d+$/);
      if (prev) {
        assert.ok(v.actual > prev.actual, 'dates increase');
        const [a, b] = [prev.version.split('.').map(Number), v.version.split('.').map(Number)];
        const expected = v.type === 'x' ? [a[0] + 1, 0, 0] : v.type === 'y' ? [a[0], a[1] + 1, 0] : [a[0], a[1], a[2] + 1];
        assert.deepEqual(b, expected, `${prev.version} → ${v.version}`);
      }
      prev = v;
    }
    if (name === 'skip') assert.ok(r.skipped.some(s => F(s.planned) === '2026-12-28'));
    if (name === 'cadence') for (const v of r.releases) if (v.type === 'x' && !v.late) assert.equal(v.gapFlag, null, `${v.version} keeps the cadence`);
    if (name !== 'noMerge') for (const v of r.releases) if (v.type === 'y' && !v.late) assert.equal(v.gapFlag, null, `${v.version} y gap`);
  });
}

test('without recurring updates, x releases keep the 14-16 week cadence', () => {
  const r = T.simulate(withCfg({ domains: DEFAULTS.domains.filter(d => !d.months) }));
  const x = r.releases.filter(v => v.type === 'x');
  assert.ok(x.length >= 10);
  for (const v of x) assert.ok(v.gapDays >= 98 && v.gapDays <= 112, `${v.version}: ${v.gapDays} days`);
});

test('random picks are reproducible, and the Monte Carlo ranges are ordered', () => {
  const cfg = withCfg({ pick: 'random', seed: 3, runs: 40 });
  assert.deepEqual(T.simulate(cfg).releases, T.simulate(cfg).releases);
  const mc = T.monteCarlo(cfg);
  assert.equal(mc.runs, 40);
  for (const y of Object.values(mc.years)) for (const s of Object.values(y)) assert.ok(s.min <= s.median && s.median <= s.max);
  assert.ok(T.isRandom(cfg) && !T.isRandom(DEFAULTS));
});

test('exports: CSV and iCalendar', () => {
  const r = T.simulate(DEFAULTS);
  const csv = T.toCSV(r.releases, DEFAULTS.labels).trim().split('\n');
  assert.equal(csv[0], 'date,weekday,version,type,planned,shift_days,note');
  assert.equal(csv.length, r.releases.length + 1);
  const ics = T.toICS(r.releases, DEFAULTS.labels, 'x');
  assert.equal((ics.match(/BEGIN:VEVENT/g) || []).length, r.releases.length);
  assert.ok(ics.includes('DTSTART;VALUE=DATE:20270308'));
});

test('deadlines: delivery, margin, status and the version in force', () => {
  const r = T.simulate(DEFAULTS);
  const by = label => r.deadlines.find(l => l.label.startsWith(label));
  const art66 = by('Digital tools for capacity');
  assert.equal(art66.status, 'met');
  assert.deepEqual(art66.deliveries.map(d => [d.domain, d.release, F(d.on)]), [['Capacity regulation', '6.0.0', '2027-06-14']]);
  assert.equal(art66.margin, D('2027-12-31') - D('2027-06-14'));
  assert.equal(art66.inForce, '8.0.0');
  assert.equal(by('Telematics TSI in force').status, 'before start');
  assert.equal(by('ERTMS on the TEN-T core network').status, 'reference');
  assert.equal(by('ERTMS on the TEN-T core network').inForceX, '20.0.0');
  assert.equal(by('Capacity regulation in full').nextX, '20.0.0');   // 23 Dec 2030: where era:freightCorridor can be deprecated
  assert.ok(r.deadlines.every((l, i, a) => !i || a[i - 1].day <= l.day), 'sorted by date');
});

test('deadlines: a lead time moves the date a domain is needed by', () => {
  const r = T.simulate(withCfg({ deadlineLeadWeeks: 13 }));
  const l = r.deadlines.find(d => d.label.startsWith('TSI revision: recommendations, 2nd'));
  assert.equal(F(l.need), '2028-10-01');
  assert.equal(l.status, 'late');                   // v11.0.0 ships on 2 October 2028, one day late
  assert.equal(r.domains.find(d => d.name === 'TSI semantic annotation').status, 'late');
});

test('deadlines: a deadline makes its domain due, and missing domains are reported', () => {
  const cfg = withCfg({
    domains: [{ name: 'A' }, { name: 'B' }, { name: 'U', months: [6] }],
    queue: 'due',
    deadlines: [
      { date: '2027-04-30', label: 'needs B', domains: ['B'] },
      { date: '2027-05-15', label: 'needs A', domains: ['A'], leadWeeks: 10 },
      { date: '2027-07-31', label: 'needs the update', domains: ['U'] },
      { date: '2040-01-01', label: 'far', domains: ['A', 'Z'] },
      { date: '2027-02-30', label: 'bad date' },
    ],
  });
  const r = T.simulate(cfg);
  assert.ok(r.warnings.some(w => /names the domain "Z"/.test(w)));
  assert.ok(r.warnings.some(w => /bad date/.test(w)));
  // B is due by 30 April, A by 6 March (10 weeks before 15 May): A ships first, in the first x release.
  assert.deepEqual(r.domains.map(d => [d.name, d.release, F(d.dueDay)]), [['A', '5.0.0', '2027-03-06'], ['B', '6.0.0', '2027-04-30']]);
  const st = Object.fromEntries(r.deadlines.map(l => [l.label, l.status]));
  assert.deepEqual(st, { 'needs B': 'late', 'needs A': 'late', 'needs the update': 'met', far: 'met' });
  assert.equal(r.deadlines.find(l => l.label === 'needs the update').deliveries[0].release, '6.0.0');
  const none = T.simulate(withCfg({ domains: [{ name: 'A', ready: '2031-01-01' }], deadlines: [{ date: '2030-06-01', label: 'x', domains: ['A'] }] }));
  assert.equal(none.deadlines[0].status, 'not delivered');
});

test('deadlines: CSV and calendar', () => {
  const r = T.simulate(DEFAULTS);
  const csv = T.deadlinesToCSV(r.deadlines).trim().split('\n');
  assert.match(csv[0], /^date,deadline,kind,regulation,roles,verified,needed_by,domains,delivered_in,margin_weeks,status/);
  assert.equal(csv.length, r.deadlines.length + 1);
  const ics = T.toICS(r.releases, DEFAULTS.labels, 'x', r.deadlines);
  assert.equal((ics.match(/BEGIN:VEVENT/g) || []).length, r.releases.length + r.deadlines.length);
  assert.ok(ics.includes('SUMMARY:Deadline: Digital tools for capacity (Art. 66)'));
});

test('bad settings are repaired with a warning', () => {
  const r = T.simulate(withCfg({ cadence: { zWeeks: 2, yMinWeeks: 8, yMaxWeeks: 6, xMinWeeks: 14, xMaxWeeks: 16 }, start: { version: 'four', date: '2026-12-14' } }));
  assert.ok(r.warnings.some(w => /swapped/.test(w)));
  assert.ok(r.warnings.some(w => /Start version/.test(w)));
  assert.equal(r.releases[0].version, '4.0.1');
});
