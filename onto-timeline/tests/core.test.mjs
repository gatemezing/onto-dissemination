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

test('default roadmap: the fixed v4 releases, v5.0.0 in 2027, v6.0.0 and v6.1.0 by mid-2028, then the majors', () => {
  const r = T.simulate(DEFAULTS);
  assert.deepEqual(r.warnings, []);
  const rel = r.releases.map(x => [F(x.actual), x.type, x.version]);
  assert.deepEqual(rel[0], ['2026-12-14', 'z', '4.0.1']);
  // v4.1.0 around 15 March: 8 and 22 March are equally near, so the earlier; v4.2.0 around 15 August: 9 August.
  // v4.3.0 (ERSAD) has no date: it follows the y cadence, 6 weeks after v4.2.0. v4.4.0 on 29 November leaves
  // v5.0.0 the train of 13 December, the last before ERA's year-end closure.
  const fixed = r.releases.filter(v => v.fixed).map(v => [F(v.actual), v.type, v.version, v.domains.join(' + ')]);
  assert.deepEqual(fixed, [
    ['2027-03-08', 'y', '4.1.0', 'TEL TSI XSD updates'],
    ['2027-08-09', 'y', '4.2.0', 'TEL TSI XSD, June 2027 + Transmodel, NeTEx, SIRI'],
    ['2027-09-20', 'y', '4.3.0', 'ERSAD'],
    ['2027-11-29', 'y', '4.4.0', 'RINF parameters 2026 + Temporary capacity restrictions'],
    ['2027-12-13', 'x', '5.0.0', 'Military mobility + Digital Automatic Coupler'],
    // by 30 June 2028: v6.0.0 at the x cadence (20 March), with the next domain in the queue; v6.1.0 at the y
    // cadence after it, 1 May moved to 2 May (Labour Day)
    ['2028-03-20', 'x', '6.0.0', 'TSI semantic annotation + REG+ registers'],
    ['2028-05-02', 'y', '6.1.0', 'ISS'],
  ]);
  assert.ok(r.milestones.every(m => m.status === 'on time'));
  assert.equal(r.milestones.length, 7);
  assert.deepEqual(r.releases.filter(v => v.type !== 'z' && v.actual < D('2028-01-01')).map(v => v.version), ['4.1.0', '4.2.0', '4.3.0', '4.4.0', '5.0.0']);
  // The DAC draft: the release candidate four weeks before v5.0.0.
  assert.deepEqual(r.candidates.map(c => [c.version, F(c.actual), c.domains.join(), c.status]), [['5.0.0-rc.1', '2027-11-15', 'Digital Automatic Coupler', 'on time']]);
  assert.equal(r.domains.find(d => d.name === 'Digital Automatic Coupler').draft, '5.0.0-rc.1');
  // The TEL TSI updates from December 2027: a y release two months after each, or the x release on that train.
  assert.deepEqual(r.pins.map(p => [p.label.replace('TEL TSI update, ', ''), F(p.from), p.servedType, p.status]), [
    ['December 2027', '2028-02-21', 'y', 'on time'], ['June 2028', '2028-08-21', 'y', 'on time'], ['December 2028', '2029-02-19', 'y', 'on time'],
    ['June 2029', '2029-08-20', 'y', 'on time'], ['December 2029', '2030-02-18', 'x', 'on time'], ['June 2030', '2030-08-19', 'y', 'on time'],
  ]);
  // Only v5.0.0 breaks the x cadence, 55 weeks after v4.0.0. One TEL TSI y release comes 4 weeks after an x release.
  const x = r.releases.filter(v => v.type === 'x');
  assert.deepEqual(x.filter(v => v.gapFlag).map(v => [v.version, v.gapFlag, v.gapDays / 7]), [['5.0.0', 'long', 55]]);
  assert.deepEqual(r.releases.filter(v => v.type === 'y' && v.gapFlag).map(v => [F(v.actual), v.version, v.gapFlag]), [['2029-08-20', '11.1.0', 'short']]);
  assert.equal(x[x.length - 1].version, '16.0.0');
  // Only Transmodel misses its SPD date (30 June): v4.2.0 ships on 9 August.
  assert.deepEqual(r.domains.filter(d => d.status !== 'on time').map(d => [d.name, d.release]), [['Transmodel, NeTEx, SIRI', '4.2.0']]);
  assert.ok(!r.domains.some(d => d.name === 'Capacity regulation'));
  assert.equal(r.domains.find(d => d.name === 'ERSAD').releaseType, 'y');
  assert.equal(r.domains.find(d => d.name === 'ISS').releaseType, 'y');
});

test('release candidates: before their release, on a working day, as drafts of their domains', () => {
  const r = T.simulate(withCfg({ domains: [{ name: 'A', due: '2027-04-01' }, { name: 'B' }], deadlines: [],
    milestones: [{ version: '5.0.0', on: '2027-04-15', domains: ['A'] }, { version: '5.0.0-rc.1', weeksBefore: 3, domains: ['A'] },
      { version: '5.0.0-rc.2', on: '2027-05-03' }, { version: '9.0.0-rc.1', by: '2027-06-01' }, { version: '5.0.0-rc.1' }, { version: '4.0.0-rc.9' }] }));
  // v5.0.0 ships on 19 April; three weeks before is Easter Monday, a closure day, so the candidate moves back to 24 March.
  assert.deepEqual(r.candidates.map(c => [c.version, F(c.actual)]), [['5.0.0-rc.1', '2027-03-24'], ['5.0.0-rc.2', '2027-05-03'], ['9.0.0-rc.1', '2028-04-28']]);
  assert.match(T.noteOf(r.candidates[0]), /release candidate of v5\.0\.0, 3 weeks before it; draft: A/);
  // A ships late in v5.0.0, but its draft is in time.
  assert.deepEqual(r.domains.map(d => [d.name, d.release, d.status, d.draft]), [['A', '5.0.0', 'candidate on time', '5.0.0-rc.1'], ['B', '5.0.0', 'on time', null]]);
  for (const re of [/v5\.0\.0-rc\.1 is listed twice/, /v4\.0\.0-rc\.9 is not after the first version/, /v5\.0\.0-rc\.2 is not before v5\.0\.0/, /v9\.0\.0-rc\.1 does not ship by 2027-06-01/])
    assert.ok(r.warnings.some(w => re.test(w)), String(re));
  // Candidates take no train slot: the release numbers do not change.
  assert.deepEqual(r.releases.filter(v => v.type === 'x').slice(0, 2).map(v => v.version), ['5.0.0', '6.0.0']);
});

test('recurring updates as y releases: two months later, on the train nearest to the 15th', () => {
  const r = T.simulate(withCfg({ domains: [{ name: 'U', months: [6, 12], from: '2027-01-01', release: 'y', lagMonths: 2 }], milestones: [], deadlines: [] }));
  const pin = r.pins.map(p => [p.label, F(p.published), F(p.target), F(p.from), p.servedType]);
  assert.deepEqual(pin.slice(0, 2), [['U, June 2027', '2027-06-01', '2027-08-15', '2027-08-09', 'y'], ['U, December 2027', '2027-12-01', '2028-02-15', '2028-02-21', 'y']]);
  // A train that is already in an x window ships the update in the x release.
  assert.deepEqual(pin[3], ['U, December 2028', '2028-12-01', '2029-02-15', '2029-02-19', 'x']);
  const y = r.releases.find(v => v.pins && v.pins.includes('U, June 2027'));
  assert.deepEqual([F(y.actual), y.type, y.version], ['2027-08-09', 'y', '6.1.0']);
  assert.ok(r.pins.every(p => p.status === 'on time'));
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
    // a fixed x release on a date overrides the cadence; every other x release keeps it
    if (name === 'cadence') for (const v of r.releases) if (v.type === 'x' && !v.late && !v.fixed) assert.equal(v.gapFlag, null, `${v.version} keeps the cadence`);
    // a y release that ships a recurring update keeps its date, even shortly after an x release
    if (name !== 'noMerge') for (const v of r.releases) if (v.type === 'y' && !v.late && !v.pins.length) assert.equal(v.gapFlag, null, `${v.version} y gap`);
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
  assert.deepEqual([art66.status, art66.inForce, art66.inForceX, art66.nextX], ['reference', '5.0.0', '5.0.0', '6.0.0']);
  assert.equal(by('Telematics TSI in force').status, 'before start');
  assert.equal(by('ERTMS on the TEN-T core network').inForceX, '16.0.0');
  // v16.0.0 ships five days before the RFC regulation is repealed: era:freightCorridor can go in v17.0.0, in March 2031
  assert.equal(by('Capacity regulation in full').nextX, null);
  const later = T.simulate(withCfg({ endYear: 2031 })).deadlines.find(l => l.label.startsWith('Capacity regulation in full'));
  assert.deepEqual([later.nextX, F(later.nextXOn)], ['17.0.0', '2031-03-17']);
  assert.ok(r.deadlines.every((l, i, a) => !i || a[i - 1].day <= l.day), 'sorted by date');
});

test('deadlines: a lead time moves the date a domain is needed by', () => {
  const label = 'TSI revision: recommendations, 2nd milestone (2028 package)';
  const base = T.simulate(DEFAULTS).deadlines.find(d => d.label === label);
  const l = T.simulate(withCfg({ deadlineLeadWeeks: 13 })).deadlines.find(d => d.label === label);
  assert.equal(F(l.need), '2028-10-01');
  assert.equal(l.margin, base.margin - 91);
  const late = T.simulate(withCfg({ deadlineLeadWeeks: 45 })).deadlines.find(d => d.label === label);
  assert.equal(late.status, 'late');                // v6.0.0 ships on 20 March 2028, after the date it is needed by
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
