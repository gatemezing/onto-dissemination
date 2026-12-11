# onto-timeline: a release roadmap simulator for the ERA ontology

**Live:** https://gatemezing.github.io/onto-dissemination/onto-timeline/ · **Slides:** https://gatemezing.github.io/onto-dissemination/onto-timeline-slides/

Or open [`index.html`](index.html) in a browser. It works from the file system as well as from a web
server, and it needs no build or network access. Pick a year to see its roadmap as a timeline.

The roadmap shows:
- **Releases:** x, y and z releases with their versions.
- **Windows:** the window each x and y release could use.
- **Closures:** ERA's closure days, and the releases they move.
- **Domains:** the domains each release brings in, the fixed releases and the release candidates.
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

## Domains: how they feed the releases

A domain lands in its fixed release, or else in an x release. There are two kinds:

- **One-off domains.**
  - The user's domains are the TEL TSI XSD updates, ERSAD, ISS, European Instructions and the ERTMS
    blueprint.
  - The others come from ERA's draft SPD 2027–2029 (see [`SPD-CROSSCHECK.md`](SPD-CROSSCHECK.md)):
    Transmodel/NeTEx/SIRI, the Digital Automatic Coupler, RINF parameters 2026, temporary capacity
    restrictions, TSI semantic annotation, REG+ registers, multimodal freight terminals, safety elements
    for future systems, RINF parameters 2028 (assumed) and military mobility.
  - The capacity regulation is not a domain: it does not change the ontology.
  - A domain named in a fixed release ships in it. The others wait in a queue. Each x release takes the
    next *ready* one: one per release by default, earliest due date first. The other order is the list
    order.
  - A domain can have a *ready from* date (not before) and a *due by* date (flagged late after it).
  - A deadline that needs a domain makes it due by that date, if that is earlier.
- **Recurring updates** are published in given months. Each one needs either an x release in that month,
  or (`release: 'y'`) a y release `lagMonths` later, on the train nearest to the 15th of that month.
  - The **TEL TSI update** is published every **June and December**, from December 2027. Each ships in a
    **y release two months later**, around 15 February and 15 August, as the June 2027 XSD updates do in
    v4.2.0. The 2027 XSD updates themselves are in the fixed releases v4.1.0 and v4.2.0.
  - If that train is already an x release, the x release ships the update.
  - A y release that ships an update keeps its date even if it comes less than 6 weeks after an x
    release. The app flags that gap.
  - *Recurring updates → steer releases to them* (default) puts the releases on those dates. *Keep the
    cadence; updates wait* ships each update in the next release after its date, late.

Most domains have no *ready* date, so they are ready now. Set the dates as plans firm up. With *due date
first*, domains without a due date come last, in list order.

## Fixed releases

A fixed release pins a version to its domains and a date:
- **`on`:** around a date. The release takes the train slot nearest to it, or the earlier slot on a tie.
- **`by`:** at the latest. Without `on`, the release follows the y cadence and is flagged late after
  `by`.

A fixed release waits for its domains to be ready. A version `x.y.0` is a y release; `x.0.0` is an x release.
An x release still takes the next domain in the queue as well.

Until a fixed y release has shipped, no x release ships in its major, since that would skip the version.
The x release that was due meanwhile ships right after it. If the next month that needs an x release for a
recurring update is less than an x interval away, it waits for that month instead, rather than shipping twice.

**Release candidates.** A version with a pre-release part, such as `5.0.0-rc.1`, is a release candidate:
- it ships `weeksBefore` weeks before its release (4 by default), or around its own date (`on`), on the
  working day on or before that date;
- it takes no train slot, so the version numbers do not change;
- its domains get a draft on that date. They still ship in their release, or in the queue. A domain
  whose release is late counts as *candidate on time* if its draft was in time.

The defaults hold seven fixed releases and one release candidate:

| Version | When | Brings in |
|---|---|---|
| v4.1.0 | around mid-March 2027 | TEL TSI XSD updates |
| v4.2.0 | around mid-August 2027 | TEL TSI XSD updates of June 2027; Transmodel, NeTEx, SIRI |
| v4.3.0 | y cadence after v4.2.0 | ERSAD |
| v4.4.0 | around 29 November 2027 | RINF parameters 2026; temporary capacity restrictions |
| v5.0.0-rc.1 | 4 weeks before v5.0.0 | draft of the Digital Automatic Coupler |
| v5.0.0 | by 31 December 2027 | military mobility (the EVR adaptation) |
| v6.0.0 | by mid-2028 (30 June) | TSI semantic annotation |
| v6.1.0 | by 30 June 2028 | ISS |

v4.4.0 was planned for mid-December. ERA is closed from 23 December 2027, so the train of 27 December
moves to 3 January 2028, and 13 December is the last train of 2027. v4.4.0 takes the train before it, so
that v5.0.0 can still ship in 2027.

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

The defaults hold seven deadlines from 2026 to 2030:
- the Telematics TSI;
- the TSI revision milestones;
- the capacity regulation (Art. 66 and the 2030 repeal of the rail freight corridor regulation), for
  reference: they concern RINF, not the ontology;
- MMTIS;
- TEN-T ERTMS.

Deadlines marked *secondary source* are not yet checked against the legal text.

## What the default settings show

The default settings give this plan:

| Date | Release | What it brings in |
|---|---|---|
| 8 Mar 2027 | v4.1.0 | TEL TSI XSD updates |
| 9 Aug 2027 | v4.2.0 | TEL TSI XSD updates of June 2027; Transmodel, NeTEx, SIRI (late: due by July) |
| 20 Sep 2027 | v4.3.0 | ERSAD |
| 15 Nov 2027 | v5.0.0-rc.1 | Draft of the Digital Automatic Coupler |
| 29 Nov 2027 | v4.4.0 | RINF parameters 2026; temporary capacity restrictions |
| 13 Dec 2027 | v5.0.0 | Military mobility; Digital Automatic Coupler |
| 21 Feb 2028 | v5.1.0 | TEL TSI update of December 2027 |
| 20 Mar 2028 | v6.0.0 | TSI semantic annotation; REG+ registers |
| 2 May 2028 | v6.1.0 | ISS |
| 26 Jun 2028 | v7.0.0 | Multimodal freight terminals |
| 21 Aug 2028 | v7.1.0 | TEL TSI update of June 2028 |

In 2027: 1 x, 4 y and 21 z releases, and the release candidate. v5.0.0 comes 55 weeks after v4.0.0:
the only x gap outside the cadence. Then 3 majors in 2028 and 4 a year after, up to v16.0.0 on
9 December 2030.

The two regulatory deadlines that need a domain are met: MMTIS with 69 weeks to spare, and ERA's 2028 TSI
milestone with 41 weeks. Of the SPD outputs for 2027, only Transmodel is late (v4.2.0 on 9 August,
due by July). [`SPD-CROSSCHECK.md`](SPD-CROSSCHECK.md) has the full plan and the scenarios.

**TEL TSI updates as y releases.** Two months after each publication, all 6 updates from December 2027
ship on time:
- one in an x release (v13.0.0, February 2030), where the train already is an x release;
- the others in y releases.

The one break is v11.1.0 (20 August 2029), a y release 4 weeks after v11.0.0. The options, measured
with the app (gaps after v5.0.0):

| Setting | x gaps outside the cadence | Short y gaps | TEL TSI updates late |
|---|---|---|---|
| **Default:** y release 2 months after each update, x 14–16 weeks | **0** | **1** | **0** |
| *Keep the cadence; updates wait* | 0 | 0 | 4 of 6 |
| y releases, x every 12–16 weeks | 0 | 0 | 0 (and v17.0.0 in 2030) |
| An x release every June and December (the earlier rule) | 3 (10–12 weeks) | 0 | 0 |

An x release every June and December can't keep a 14–16 week cadence: two Junes are 52 weeks apart,
and four gaps of at least 14 weeks need 56.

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
| `domains` | 17 domains | `name`; one-off: `ready`, `due`; recurring: `months`, `from`, `release` (`x` or `y`), `lagMonths`; `note` |
| `milestones` | v4.1.0–v6.1.0, v5.0.0-rc.1 | Fixed releases and release candidates: `version`, `on` (around), `by` (at the latest), `weeksBefore` (candidates), `domains` |
| `domainsPerX`, `queue` | `1`, `due` | New domains per major; queue order (`due` or `list`) |
| `deadlines` | 7 deadlines | `date`, `label`, `kind` (`legal`, `programme`, `context`), `domains`, `roles`, `regulation`, `source`, `verified`, `leadWeeks` |
| `deadlineLeadWeeks` | `0` | Weeks a release must ship before a deadline |
| `pinPolicy`, `pinConflict` | `pin`, `least` | Recurring updates steer the releases or wait; how to resolve a month out of reach for an x release |
| `xNeedsContent` | `false` | When true, an x release ships only with a domain or an update in it |
| `closures`, `closuresPublishedUntil`, `assumeLaterClosures` | ERA 2026–2027 | Closure days, and the assumed pattern after them |
| `closurePolicy`, `maxShiftDays` | `next`, `7` | What happens to a slot on a closure day |
| `endYear` | `2030` | Last year shown |

## Files

| File | What it is |
|---|---|
| `index.html` | The app: settings, year picker, timeline, tables, exports |
| `config.js` | The defaults |
| `timeline-core.js` | The simulation, the fixed releases, the release candidates and the deadline check, with no DOM. The same file runs in the browser and in Node |
| `SPD-CROSSCHECK.md` | The domains against ERA's draft SPD 2027–2029; the regulatory deadlines; the scenarios |
| `tests/core.test.mjs` | 31 tests: dates, the closure pattern against ERA's lists, the default plan, fixed releases, release candidates, updates as y releases, invariants under 13 setting variants, deadlines, exports |

Run the tests with `node --test onto-timeline/tests/core.test.mjs` (Node 18 or later).

The roadmap is a simulation: its dates follow from the rules above. They are not release commitments.
