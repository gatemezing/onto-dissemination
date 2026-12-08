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

test('default roadmap: the fixed v4 releases, then the majors', () => {
  const r = T.simulate(DEFAULTS);
  assert.deepEqual(r.warnings, []);
  const rel = r.releases.map(x => [F(x.actual), x.type, x.version]);
  assert.deepEqual(rel[0], ['2026-12-14', 'z', '4.0.1']);
  // v4.1.0 around 15 March: 8 and 22 March are equally near, so the earlier; v4.2.0 around 15 August: 9 August.
  // v4.3.0 (ERSAD) has no date: it follows the y cadence, 6 weeks after v4.2.0. v4.4.0 around 15 December: 13 December.
  const fixed = r.releases.filter(v => v.fixed).map(v => [F(v.actual), v.type, v.version, v.domains.join(' + ')]);
  assert.deepEqual(fixed, [
    ['2027-03-08', 'y', '4.1.0', 'TEL TSI XSD updates'],
    ['2027-08-09', 'y', '4.2.0', 'TEL TSI XSD, June 2027 + Transmodel, NeTEx, SIRI'],
    ['2027-09-20', 'y', '4.3.0', 'ERSAD'],
    ['2027-12-13', 'y', '4.4.0', 'RINF parameters 2026'],
  ]);
  assert.deepEqual(r.milestones.map(m => m.status), ['on time', 'on time', 'on time', 'on time']);
  // No y release between the fixed ones, and no x release in 2027.
  assert.deepEqual(r.releases.filter(v => v.type !== 'z' && v.actual < D('2028-01-01')).map(v => v.version), ['4.1.0', '4.2.0', '4.3.0', '4.4.0']);
  // The first major ships after v4.4.0 and the year-end closure: the December 2027 TEL TSI update is late.
  const x = r.releases.filter(v => v.type === 'x');
  assert.deepEqual([F(x[0].actual), x[0].version, x[0].domains.join(), x[0].pins.join(), x[0].gapFlag],
    ['2028-01-03', '5.0.0', 'Digital Automatic Coupler', 'TEL TSI update, December 2027 (late)', 'long']);
  assert.equal(x[x.length - 1].version, '17.0.0');
  // Transmodel ships in v4.2.0, after its SPD target of 30 June; two other SPD outputs for 2027 slip into 2028.
  assert.deepEqual(r.domains.filter(d => d.status !== 'on time').map(d => [d.name, d.release]),
    [['Transmodel, NeTEx, SIRI', '4.2.0'], ['Digital Automatic Coupler', '5.0.0'], ['Temporary capacity restrictions', '6.0.0']]);
  assert.ok(!r.domains.some(d => d.name === 'Capacity regulation'));
  assert.equal(r.domains.find(d => d.name === 'ERSAD').releaseType, 'y');
});

test('fixed releases: a deadline, readiness, and no x release before them', () => {
  const r = T.simulate(withCfg({ domains: [{ name: 'A', ready: '2027-05-01' }], deadlines: [],
    milestones: [{ version: '4.1.0', by: '2027-04-30', domains: ['A'] }] }));
  const [y, x] = r.releases.filter(v => v.type !== 'z');
  assert.deepEqual([F(y.actual), y.version, y.domains.join()], ['2027-05-03', '4.1.0', 'A']);   // the first slot once A is ready
  assert.equal(r.milestones[0].status, 'late');
  assert.equal(r.domains[0].status, 'late');
  assert.ok(x.actual > y.actual && x.version === '5.0.0' && x.late);
});

test('fixed releases: an x release on a date, with the queue', () => {
  const r = T.simulate(withCfg({ domains: [{ name: 'A' }, { name: 'B' }], deadlines: [],
    milestones: [{ version: '5.0.0', on: '2027-04-15', domains: ['A'] }] }));
  const x = r.releases.find(v => v.type === 'x');
  assert.deepEqual([F(x.actual), x.version, x.domains], ['2027-04-19', '5.0.0', ['A', 'B']]);
});

test('fixed releases: a held x release ships at once when the pinned month is far enough', () => {
  const r = T.simulate(withCfg({ domains: [{ name: 'U', months: [6, 12], from: '2027-12-01' }], deadlines: [],
    milestones: [{ version: '4.1.0', on: '2027-07-05' }] }));
  const [y, x] = r.releases.filter(v => v.type !== 'z');
  assert.deepEqual([F(y.actual), F(x.actual), x.version, x.late], ['2027-06-28', '2027-07-12', '5.0.0', true]);
});

test('fixed releases: bad entries are reported', () => {
  const r = T.simulate(withCfg({ domains: [{ name: 'A' }], deadlines: [],
    milestones: [{ version: 'x' }, { version: '4.1.2' }, { version: '4.0.0' }, { version: '4.1.0', domains: ['Z'] }, { version: '4.1.0' }, { version: '4.2.0', on: '2027-13-01' }] }));
  for (const re of [/not a version/, /only x and y releases/, /not after the first version/, /names the domain "Z"/, /listed twice/, /not a date/])
    assert.ok(r.warnings.some(w => re.test(w)), String(re));
  assert.deepEqual(r.milestones.map(m => m.version), ['4.1.0']);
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
  const r = T.simulate(withCfg({ domains: DEFAULTS.domains.filter(d => !d.months), milestones: [] }));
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
  const mmtis = by('MMTIS');
  assert.equal(mmtis.status, 'met');
  assert.deepEqual(mmtis.deliveries.map(d => [d.domain, d.release, F(d.on)]), [['Transmodel, NeTEx, SIRI', '4.2.0', '2027-08-09']]);
  assert.equal(mmtis.margin, D('2028-12-01') - D('2027-08-09'));
  const art66 = by('Digital tools for capacity');           // the capacity regulation needs no ontology release
  assert.deepEqual([art66.status, art66.inForce, art66.inForceX, art66.nextX], ['reference', '4.4.0', '4.0.0', '5.0.0']);
  assert.equal(by('Telematics TSI in force').status, 'before start');
  assert.equal(by('ERTMS on the TEN-T core network').inForceX, '17.0.0');
  assert.equal(by('Capacity regulation in full').nextX, '17.0.0');   // where era:freightCorridor can be deprecated
  assert.ok(r.deadlines.every((l, i, a) => !i || a[i - 1].day <= l.day), 'sorted by date');
});

test('deadlines: a lead time moves the date a domain is needed by', () => {
  const label = 'TSI revision: recommendations, 2nd milestone (2028 package)';
  const base = T.simulate(DEFAULTS).deadlines.find(d => d.label === label);
  const l = T.simulate(withCfg({ deadlineLeadWeeks: 13 })).deadlines.find(d => d.label === label);
  assert.equal(F(l.need), '2028-10-01');
  assert.equal(l.margin, base.margin - 91);
  const late = T.simulate(withCfg({ deadlineLeadWeeks: 30 })).deadlines.find(d => d.label === label);
  assert.equal(late.status, 'late');                // v7.0.0 ships on 26 June 2028, after the date it is needed by
});

test('deadlines: a deadline makes its domain due, and missing domains are reported', () => {
  const cfg = withCfg({
    domains: [{ name: 'A' }, { name: 'B' }, { name: 'U', months: [6] }],
    queue: 'due', milestones: [],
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
  const none = T.simulate(withCfg({ domains: [{ name: 'A', ready: '2031-01-01' }], milestones: [], deadlines: [{ date: '2030-06-01', label: 'x', domains: ['A'] }] }));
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
