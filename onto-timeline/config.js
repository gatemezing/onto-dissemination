/* onto-timeline: the settings the app opens with.
 *
 * Edit this file to change the defaults; the app's settings panel changes the same values live, and
 * "Copy link" shares them. Dates are YYYY-MM-DD. Versions are x.y.z: x = major, y = y release,
 * z = minor (the two-weekly release).
 */
window.ONTO_TIMELINE_DEFAULTS = {
  title: 'ERA ontology release roadmap',

  // The first simulated release.
  start: { version: '4.0.1', date: '2026-12-14' },
  // The last x and y release before it: v4.0.0, released on 23 November 2026. The first x and y
  // windows are counted from here. Leave empty to count them from the start date.
  previous: { version: '4.0.0', x: '2026-11-23', y: '2026-11-23' },

  // z ships on a train every zWeeks; y between yMinWeeks and yMaxWeeks after the last y or x release;
  // x between xMinWeeks and xMaxWeeks after the last x release.
  cadence: { zWeeks: 2, yMinWeeks: 6, yMaxWeeks: 8, xMinWeeks: 14, xMaxWeeks: 16 },

  // Which train slot in a y or x window: earliest | middle | latest | random (reproducible with seed).
  pick: 'earliest',
  seed: 1,
  runs: 500,            // simulations for the min–max ranges when pick is random or zShare < 1
  zShare: 1,            // share of z slots that ship (1 = every slot, 0.8 = four in five)
  mergeYIntoX: true,    // a y release due less than yMinWeeks before an x release is folded into it

  // Domains to integrate. Each lands in an x release (a major).
  //  - one-off: ready = earliest release date (empty: ready now); due = must ship by (empty: no date).
  //    A deadline below that names the domain makes it due by that date too, if earlier.
  //  - recurring: months = an update needs an x release in each of these months, from `from` on
  // The list is the user's six domains, then the ontology work in ERA's draft Single Programming
  // Document 2027-2029 (Annex III of MB Decision 396, January 2026; SPD below), mostly activity
  // ERA1226 "Interoperable data":
  // https://www.era.europa.eu/sites/default/files/2026-01/annex%20iii%20mb%20decision%20396%20-%20spd%202027-2029.pdf
  // SPD-CROSSCHECK.md maps each SPD item to a domain. An SPD output for 2027 is due by 31 December 2027
  // unless the SPD gives a month; a 2027-2029 ambition by 31 December 2029.
  domains: [
    { name: 'TEL TSI update', months: [6, 12], from: '2027-01-01',
      note: 'Telematics TSI (Reg. (EU) 2026/253): an update every June and December. SPD 2027: telematics ontology, location reference data (PLC, SLC, retail codes) in the ERA KG linked to RINF' },
    { name: 'ERSAD', ready: '', due: '2027-12-31',
      note: 'European Railway Station Accessibility Database. SPD 2027: ontology extension for the accessibility of infrastructure and rolling stock' },
    { name: 'ISS', ready: '', due: '',
      note: 'Information Sharing System (occurrences under the CSM ASLP). The SPD annex aimed at a legally valid CSM ASLP ontology in 2025; 2027: ISS pilots' },
    { name: 'European Instructions', ready: '', due: '',
      note: 'TSI OPE revision and digital operational communication; the SPD does not name them' },
    { name: 'Capacity regulation', ready: '', due: '2027-12-31',
      note: 'Reg. (EU) 2026/1184: capacity rights, strategy, model and supply plan; Art. 66 digital tools aligned with RINF' },
    { name: 'ERTMS blueprint', ready: '', due: '',
      note: 'SPD 2027: blueprint reference for CEF and resilience funding finalised' },
    { name: 'Transmodel, NeTEx, SIRI', ready: '', due: '2027-06-30',
      note: 'SPD 2027: ontology aligned with Transmodel, NeTEx and SIRI "by July"' },
    { name: 'Digital Automatic Coupler', ready: '', due: '2027-12-31',
      note: 'SPD 2027: draft ontology for the available elements of the DAC' },
    { name: 'RINF parameters 2026', ready: '2027-01-01', due: '2027-12-31',
      note: 'SPD 2027: RINF+ data provision updated with the parameters of ERA\'s 2026 recommendation (TSI revision, end 2026)' },
    { name: 'Temporary capacity restrictions', ready: '', due: '2027-12-31',
      note: 'SPD 2027: telematics components for temporary capacity restrictions (Telematics TSI with TSI OPE)' },
    { name: 'TSI semantic annotation', ready: '', due: '2029-12-31',
      note: 'SPD 2027-2029: machine-readable TSIs for vehicle authorisation and the clean-up of national rules' },
    { name: 'REG+ registers', ready: '', due: '2029-12-31',
      note: 'SPD 2027-2029: ERADIS, EVR, ERATV, OCR and VKM read and write to the Agency KG' },
    { name: 'Multimodal freight terminals', ready: '', due: '2029-12-31', note: 'SPD 2027-2029' },
    { name: 'Safety elements, future systems', ready: '', due: '2029-12-31',
      note: 'SPD 2027-2029: the common ontology for the registers and data exchange' },
    { name: 'RINF parameters 2028', ready: '2029-01-01', due: '2029-12-31',
      note: 'Assumed, by analogy with 2027: TSI revision milestone end 2028, RINF parameters the year after. Not in the SPD' },
    { name: 'Military mobility', ready: '2028-01-01', due: '',
      note: 'Pending the military mobility regulation (EVR adaptation, dual-use vehicles). Ready date assumed' },
  ],
  domainsPerX: 1,         // new one-off domains per x release (recurring updates do not count)
  queue: 'due',           // due: earliest due date first, then the order above | list: the order above
  pinPolicy: 'pin',       // pin: x releases move into the recurring months | cadence: x keeps its cadence, updates wait
  pinConflict: 'least',   // when a pinned month is out of reach of the cadence: least | wait | squeeze
  xNeedsContent: false,   // true: an x release ships only with a domain or an update in it

  // Regulatory deadlines where the ontology, the Telematics TSI or RINF plays a role.
  // kind: legal (a regulation) | programme (a milestone in ERA's SPD) | context (for information).
  // domains: what must ship before the date, leadWeeks ahead (default deadlineLeadWeeks); without
  // domains, the chart shows the version in force. verified: false = from a secondary source.
  deadlineLeadWeeks: 0,
  deadlines: [
    { date: '2026-03-02', label: 'Telematics TSI in force', kind: 'context', roles: ['TEL TSI'],
      regulation: 'Implementing Reg. (EU) 2026/253', verified: false,
      note: 'Replaces the TAP TSI (454/2011) and the TAF TSI (1305/2014)',
      source: 'https://eur-lex.europa.eu/eli/reg_impl/2026/253/oj' },
    { date: '2026-06-12', label: 'Capacity regulation applies', kind: 'context', roles: ['ontology', 'RINF'],
      regulation: 'Reg. (EU) 2026/1184, Art. 81', note: 'ENIM governance; Art. 7, 46 and 49',
      source: 'https://github.com/gatemezing/onto-dissemination/blob/main/capacity-regulation/README.md' },
    { date: '2026-12-31', label: 'TSI revision: recommendations, 1st milestone', kind: 'programme', roles: ['ontology', 'RINF'],
      regulation: 'EC request on the multi-annual TSI revision (SPD 2027-2029)', note: 'Milestones end 2026, end 2028 and after 2030',
      source: 'https://www.era.europa.eu/sites/default/files/2026-01/annex%20iii%20mb%20decision%20396%20-%20spd%202027-2029.pdf' },
    { date: '2027-12-14', label: 'First capacity strategy (X-36, timetable 2031)', kind: 'legal', roles: ['ontology', 'RINF'],
      regulation: 'Reg. (EU) 2026/1184, Art. 18, Annex I', domains: ['Capacity regulation'],
      note: 'Final strategy 36 months before the timetable change of 14 December 2030',
      source: 'https://github.com/gatemezing/onto-dissemination/blob/main/capacity-regulation/README.md' },
    { date: '2027-12-31', label: 'Digital tools for capacity (Art. 66)', kind: 'legal', roles: ['ontology', 'RINF'],
      regulation: 'Reg. (EU) 2026/1184, Art. 66 and 81', domains: ['Capacity regulation'],
      note: 'Also Art. 29(2), 30(1) and 50. Tools aligned with RINF',
      source: 'https://github.com/gatemezing/onto-dissemination/blob/main/capacity-regulation/README.md' },
    { date: '2028-12-01', label: 'MMTIS: dynamic travel data', kind: 'legal', roles: ['ontology'],
      regulation: 'Delegated Reg. (EU) 2024/490 (amends 2017/1926)', domains: ['Transmodel, NeTEx, SIRI'], verified: false,
      note: 'Dynamic data (Annex points 2.1 and 2.2) on the national access points; NeTEx and SIRI',
      source: 'https://eur-lex.europa.eu/eli/reg_del/2024/490/oj' },
    { date: '2028-12-31', label: 'TSI revision: recommendations, 2nd milestone (2028 package)', kind: 'programme', roles: ['ontology', 'RINF'],
      regulation: 'EC request on the multi-annual TSI revision (SPD 2027-2029)', domains: ['TSI semantic annotation'],
      note: 'Assumption: the 2028 package is the first to be annotated',
      source: 'https://www.era.europa.eu/sites/default/files/2026-01/annex%20iii%20mb%20decision%20396%20-%20spd%202027-2029.pdf' },
    { date: '2029-01-01', label: 'Information about capacity (Art. 10)', kind: 'legal', roles: ['ontology', 'RINF'],
      regulation: 'Reg. (EU) 2026/1184, Art. 10(1)-(2) and 81', domains: ['Capacity regulation'],
      source: 'https://github.com/gatemezing/onto-dissemination/blob/main/capacity-regulation/README.md' },
    { date: '2030-12-14', label: 'Capacity regulation in full; RFC regulation repealed', kind: 'legal', roles: ['ontology', 'RINF'],
      regulation: 'Reg. (EU) 2026/1184, Art. 80 and 81', domains: ['Capacity regulation'],
      note: 'Chapters II and III apply to the 2031 timetable. Deprecate era:freightCorridor in the first x release after this date',
      source: 'https://github.com/gatemezing/onto-dissemination/blob/main/capacity-regulation/README.md' },
    { date: '2030-12-31', label: 'ERTMS on the TEN-T core network', kind: 'legal', roles: ['RINF'],
      regulation: 'Reg. (EU) 2024/1679 (TEN-T)', verified: false,
      note: 'RINF records ETCS per track; extended core network 2040, comprehensive 2050',
      source: 'https://eur-lex.europa.eu/eli/reg/2024/1679/oj' },
  ],

  // ERA closure days. A train slot on a closure day or weekend moves to the next working day
  // (closurePolicy: next | previous | skip), at most maxShiftDays away, else it is skipped.
  closurePolicy: 'next',
  maxShiftDays: 7,
  workingDays: [1, 2, 3, 4, 5],
  // As ERA publishes them (the pages give dates, not names):
  // https://www.era.europa.eu/content/era-2025-2026-closure-dates (updated 8 December 2025)
  // https://www.era.europa.eu/content/era-2026-2027-closure-dates (updated 26 November 2026)
  closures: [
    '2025-12-24..2026-01-02 Year-end closure',
    '2026-04-02..2026-04-06 Easter',
    '2026-05-01 Labour Day',
    '2026-05-14..2026-05-15 Ascension',
    '2026-05-25 Whit Monday',
    '2026-07-14 14 July',
    '2026-11-02 All Souls',
    '2026-12-24..2027-01-01 Year-end closure',
    '2027-03-25..2027-03-29 Easter',
    '2027-05-06..2027-05-07 Ascension',
    '2027-05-17 Whit Monday',
    '2027-07-14 14 July',
    '2027-11-01..2027-11-02 All Saints and All Souls',
    '2027-12-23..2027-12-31 Year-end closure',
  ],
  closuresPublishedUntil: '2027-12-31',
  // After that date, assume ERA's pattern: Holy Thursday to Easter Monday, 1 and 9 May, Ascension
  // Thursday and Friday, Whit Monday, 14 July, 1 and 2 November, 24 December to 1 January.
  assumeLaterClosures: true,

  endYear: 2030,
  labels: { x: 'x release (major)', y: 'y release', z: 'z release (minor)' },
};
