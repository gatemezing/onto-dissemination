# onto-timeline: a release roadmap simulator for the ERA ontology

**Live:** https://gatemezing.github.io/onto-dissemination/onto-timeline/

Or open [`index.html`](index.html) in a browser. It works from the file system as well as from a web
server, and it needs no build or network access. Pick a year to see its roadmap as a timeline.

The roadmap shows:
- **Releases:** x, y and z releases with their versions.
- **Windows:** the window each x and y release could use.
- **Closures:** ERA's closure days, and the releases they move.
- **Domains:** the domains each major release brings in.
- **Regulatory deadlines:** the dates in regulations and in ERA's programming document, and whether the
  releases meet them.

Below the timeline are the counts for the year, the deadlines, the domains with their status, and every
release in a table. You can export the releases and the deadlines as CSV, or both as a calendar file
(`.ics`). The simulation runs to **2030**.

[`SPD-CROSSCHECK.md`](SPD-CROSSCHECK.md) checks the domains against ERA's draft Single Programming
Document 2027–2029 and lists the deadlines, their sources and the scenarios.

## The rules it simulates

Versions are `vX.Y.Z`. The first release is **v4.0.1 on Monday 14 December 2026**. The previous x release
is v4.0.0 (23 November 2026), so the first x and y windows count from that date.

| Release | Example | When |
|---|---|---|
| z (minor) | v4.0.2 | On a release train every **2 weeks**, on the weekday of the first release |
| y | v4.1.0 | **6–8 weeks** after the last y or x release, in place of a train slot |
| x (major) | v5.0.0 | **14–16 weeks** after the last x release, in place of a train slot |

- An x release resets y and z, and a y release resets z.
- When a window holds several train slots, *Slot in a window* picks the **earliest** (default), middle,
  latest or a random one. Random picks use a seed, so the same seed gives the same roadmap.
- A y release due less than 6 weeks before an x release is folded into the x release (a setting).
- All intervals are measured between the dates releases actually ship.

**ERA closures.** A train slot on a weekend or an ERA closure day moves to the next working day, at most
7 days later. Otherwise it is skipped. You can also choose the previous working day, or always skip.

Closures come from two sources:
- **2026 and 2027:** ERA's published closure dates
  ([2025–2026](https://www.era.europa.eu/content/era-2025-2026-closure-dates),
  [2026–2027](https://www.era.europa.eu/content/era-2026-2027-closure-dates)).
- **Later years:** an assumed pattern, marked *(assumed)* in the app:
  - Holy Thursday to Easter Monday;
  - 1 and 9 May;
  - Ascension Thursday and Friday;
  - Whit Monday;
  - 14 July;
  - 1 and 2 November;
  - 24 December to 1 January.

The tests check that this pattern reproduces ERA's 2026 and 2027 lists on every working day except the
year-end. When ERA publishes the next list, add its lines and move *Published until*.

## Domains: how they feed the majors

Each domain lands in an x release. There are two kinds:

- **One-off domains** wait in a queue.
  - The first five are ERSAD, ISS, European Instructions, the capacity regulation and the ERTMS blueprint.
  - The other ten come from ERA's draft SPD 2027–2029 (see [`SPD-CROSSCHECK.md`](SPD-CROSSCHECK.md)):
    Transmodel/NeTEx/SIRI, the Digital Automatic Coupler, RINF parameters 2026, temporary capacity
    restrictions, TSI semantic annotation, REG+ registers, multimodal freight terminals, safety elements
    for future systems, RINF parameters 2028 (assumed) and military mobility.
  - Each x release takes the next *ready* domain: one per release by default, earliest due date first.
    The other order is the list order.
  - A domain can have a *ready from* date (not before) and a *due by* date (flagged late after it).
  - A deadline that needs a domain makes it due by that date, if that is earlier. The capacity
    regulation is due by **14 December 2027**, the first capacity strategy under Reg. (EU) 2026/1184.
- **Recurring updates** need an x release in given months. The **TEL TSI update** needs one every
  **June and December**, from 2027.
  - *Recurring updates → move x releases into their months* (default) steers the x releases so that one
    falls in each of those months.
  - *Keep the x cadence; updates wait* ships each update in the next x release, late if it falls outside
    its month.

Most domains have no *ready* date, so they are ready now. Set the dates as plans firm up. With *due date
first*, domains without a due date come last, in list order.

## Regulatory deadlines

A deadline is a date in a regulation (*legal*), a milestone in ERA's programming document (*programme*)
or a date for information (*context*). It can name the domains that must ship before it.

For each deadline the app shows:
- the release that delivers each domain;
- the **margin**: the time from that release to the date, less the lead time;
- the ontology version in force on the date, and the next x release;
- the status: *met*, *late*, *not delivered* or *reference* (no domain).

*Ship at least N weeks before a deadline* adds a lead time, for example for the sector to adopt a
release. Each deadline can override it.

The defaults hold ten deadlines from 2026 to 2030:
- the capacity regulation: 12 June 2026, 14 and 31 December 2027, 1 January 2029 and 14 December 2030;
- the Telematics TSI;
- MMTIS;
- the TSI revision milestones;
- TEN-T ERTMS.

Deadlines marked *secondary source* are not yet checked against the legal text.

## What the default settings show

The default settings give this plan:

| Date | Release | What it brings in |
|---|---|---|
| 8 Mar 2027 | v5.0.0 | Transmodel, NeTEx, SIRI (due by July 2027) |
| 14 Jun 2027 | v6.0.0 | The capacity regulation and the June TEL TSI update |
| 20 Sep 2027 | v7.0.0 | ERSAD |
| 13 Dec 2027 | v8.0.0 | Digital Automatic Coupler and the December TEL TSI update |
| 20 Mar 2028 | v9.0.0 | RINF parameters 2026 (late: due in 2027) |

That is 4 x, 3 y and 19 z releases in 2027. Every year to 2030 has 4 x releases, up to v20.0.0 on
23 December 2030.

The six regulatory deadlines that need a domain are all met. The tightest is ERA's 2028 TSI milestone,
at 12.9 weeks. Six SPD outputs are due in 2027 and four x releases ship, so two slip into 2028. Two domains
per x release fixes that. [`SPD-CROSSCHECK.md`](SPD-CROSSCHECK.md) has the full plan and the scenarios.

**The two rules conflict.** An x release every 14–16 weeks and an x release in every June and December
don't fit together:
- Two Junes or two Decembers are 52 weeks apart. Four gaps of at least 14 weeks need 56.
- So one x gap a year falls outside the cadence: 12 weeks before December 2027, and 10 weeks in 2028
  and 2029. The app flags it with ⚠.

The options, all measured with the app:

| Setting | x gaps outside the cadence | TEL TSI updates late (of 6, 2027–2029) |
|---|---|---|
| Default: x 14–16 weeks, updates pinned to June and December | 1 a year (10–12 weeks) | 0 |
| *Month out of reach → wait* | 1 a year (24 weeks; 3 majors in 2028 and 2029) | 0 |
| *Keep the x cadence; updates wait* | 0 | 4 |
| **x every 12–16 weeks**, updates pinned | **0** | **0** |

With x every 12–16 weeks the releases settle into gaps of 12 and 14 weeks. Every update ships on time,
and no deadline changes. A cadence of 14–16 weeks and fixed June and December releases can't both hold.

## Configure it

- **In the app.** Everything is in the settings panel on the left. *Copy link* puts the settings in the
  link, and *Export settings* / *Import settings* save them as JSON.
- **Defaults.** Edit [`config.js`](config.js). Every field there is commented. The main ones:

| Field | Default | Meaning |
|---|---|---|
| `start` | `4.0.1`, `2026-12-14` | First simulated release |
| `previous` | `4.0.0`, `2026-11-23` | Last x and y release before it; the first windows count from here |
| `cadence` | 2 · 6–8 · 14–16 | z every `zWeeks`; y and x windows in weeks |
| `pick` | `earliest` | Slot in a window: `earliest`, `middle`, `latest`, `random` (with `seed`) |
| `zShare` | `1` | Share of z slots that ship. Below 1, or with `random`, the counts show min–max over `runs` |
| `domains` | 16 domains | `name`; one-off: `ready`, `due`; recurring: `months`, `from`; `note` |
| `domainsPerX`, `queue` | `1`, `due` | New domains per major; queue order (`due` or `list`) |
| `deadlines` | 10 deadlines | `date`, `label`, `kind` (`legal`, `programme`, `context`), `domains`, `roles`, `regulation`, `source`, `verified`, `leadWeeks` |
| `deadlineLeadWeeks` | `0` | Weeks a release must ship before a deadline |
| `pinPolicy`, `pinConflict` | `pin`, `least` | Recurring months steer the majors or wait; how to resolve a month out of reach |
| `xNeedsContent` | `false` | When true, an x release ships only with a domain or an update in it |
| `closures`, `closuresPublishedUntil`, `assumeLaterClosures` | ERA 2026–2027 | Closure days, and the assumed pattern after them |
| `closurePolicy`, `maxShiftDays` | `next`, `7` | What happens to a slot on a closure day |
| `endYear` | `2030` | Last year shown |

## Files

| File | What it is |
|---|---|
| `index.html` | The app: settings, year picker, timeline, tables, exports |
| `config.js` | The defaults |
| `timeline-core.js` | The simulation and the deadline check, with no DOM. The same file runs in the browser and in Node |
| `SPD-CROSSCHECK.md` | The domains against ERA's draft SPD 2027–2029; the regulatory deadlines; the scenarios |
| `tests/core.test.mjs` | 25 tests: dates, the closure pattern against ERA's lists, the default plan, invariants under 13 setting variants, deadlines, exports |

Run the tests with `node --test onto-timeline/tests/core.test.mjs` (Node 18 or later).

The roadmap is a simulation: its dates follow from the rules above. They are not release commitments.
