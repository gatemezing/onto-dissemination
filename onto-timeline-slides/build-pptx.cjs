// Builds onto-timeline.pptx from data/deck-data.json, the same data as slides.md (Slidev).
// Usage: node build-pptx.cjs [out.pptx]      (needs pptxgenjs: npm install)
const path = require('path');
const pptxgen = require('pptxgenjs');
const D = require('./data/deck-data.json');

const OUT = process.argv[2] || path.join(__dirname, 'onto-timeline.pptx');
const LOGO = path.join(__dirname, 'public/assets/era-logo.png');
const SHOT = path.join(__dirname, 'public/assets/roadmap-2027.png');
const K = D.colors;

const THEME = {
  name: 'ERA ontology',
  headFontFace: 'Calibri', bodyFontFace: 'Calibri',
  colors: { dk1: K.ink, lt1: 'FFFFFF', dk2: K.navy, lt2: K.surface, accent1: K.blue, accent2: K.legal,
    accent3: K.x, accent4: K.y, accent5: K.z, accent6: K.met, hlink: K.blue, folHlink: K.muted },
};

const pres = new pptxgen();
pres.layout = 'LAYOUT_WIDE';                       // 13.333 x 7.5 in
pres.author = D.meta.author;
pres.company = D.meta.org;
pres.title = `${D.meta.title}: ${D.meta.subtitle}`;
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;
const S = pres.shapes;
const W = 13.333, M = 0.6;                         // slide width, side margin

// ---------- layouts: the logo is top left on every one ----------
const LOGO_H = 0.62, LOGO_W = LOGO_H * 460 / 279;
pres.defineSlideMaster({
  title: 'COVER',
  background: { color: 'FFFFFF' },
  objects: [{ image: { x: M, y: 0.5, w: 1.25 * 460 / 279, h: 1.25, path: LOGO, altText: 'European Union Agency for Railways' } }],
});
pres.defineSlideMaster({
  title: 'CONTENT',
  background: { color: 'FFFFFF' },
  margin: [0.5, M, 0.6, M],
  objects: [
    { image: { x: M - 0.12, y: 0.24, w: LOGO_W, h: LOGO_H, path: LOGO, altText: 'European Union Agency for Railways' } },
    { placeholder: { options: { name: 'title', type: 'title', x: M + LOGO_W + 0.2, y: 0.24, w: W - (M + LOGO_W + 0.2) - M, h: LOGO_H,
      fontSize: 28, bold: true, color: C.text2, align: 'left', valign: 'middle', margin: 0 }, text: '' } },
    { text: { text: D.meta.footer, options: { x: M, y: 7.05, w: 8, h: 0.3, fontSize: 10, color: K.subtle, margin: 0 } } },
  ],
  slideNumber: { x: W - M - 0.8, y: 7.05, w: 0.8, h: 0.3, fontSize: 10, color: K.subtle, align: 'right' },
});

// ---------- helpers ----------
const box = (o) => Object.assign({ isTextBox: true, margin: 0, valign: 'top', fontSize: 15, color: C.text1 }, o);
function glyph(slide, type, cx, cy, s = 0.26) {
  const o = { x: cx - s / 2, y: cy - s / 2, w: s, h: s };
  if (type === 'x') slide.addShape(S.DIAMOND, { ...o, fill: { color: K.x }, line: { color: 'FFFFFF', width: 1 }, objectName: 'x release' });
  else if (type === 'y') slide.addShape(S.RECTANGLE, { ...o, x: cx - s * 0.4, y: cy - s * 0.4, w: s * 0.8, h: s * 0.8, fill: { color: K.y }, line: { color: 'FFFFFF', width: 1 }, objectName: 'y release' });
  else if (type === 'z') slide.addShape(S.OVAL, { ...o, x: cx - s * 0.35, y: cy - s * 0.35, w: s * 0.7, h: s * 0.7, fill: { color: K.z }, line: { color: 'FFFFFF', width: 1 }, objectName: 'z release' });
  else if (type === 'rc') slide.addShape(S.DIAMOND, { ...o, fill: { color: 'FFFFFF' }, line: { color: K.x, width: 1.5, dashType: 'dash' }, objectName: 'release candidate' });
}
function deadlineMark(slide, kind, cx, cy, s = 0.24) {
  const color = kind === 'legal' ? K.legal : kind === 'programme' ? K.blue : 'A3A9B6';
  slide.addShape(S.ISOSCELES_TRIANGLE, { x: cx - s / 2, y: cy - s / 2, w: s, h: s * 0.85, rotate: 180,
    fill: { color }, line: { color: kind === 'legal' ? K.legalInk : color, width: 0.75 }, objectName: `${kind} deadline` });
}
const BADGE = { legal: [K.legal, K.legalInk], spd: [K.spd, K.spdInk], plan: [K.plan, K.planInk] };
function badge(slide, kind, x, y, w = 0.78) {
  const [bg, ink] = BADGE[kind];
  slide.addText(D.drivers[kind].label, { shape: S.ROUNDED_RECTANGLE, rectRadius: 0.06, x, y, w, h: 0.27, fill: { color: bg },
    line: { color: kind === 'plan' ? 'B8BDC7' : bg, width: 0.75 }, color: ink, fontSize: 10, bold: true, align: 'center', valign: 'middle',
    margin: 0, objectName: `badge ${D.drivers[kind].label}` });
  return x + w + 0.08;
}
// In table cells a badge is a highlighted run. Its text is dark on a light tint, so it stays readable
// where the highlight is not drawn (Quick Look, some viewers).
const RUN_BADGE = { legal: [K.legal, K.legalInk], spd: ['D6E4F7', K.spd], plan: [K.plan, K.planInk] };
const badgeRuns = (kinds) => kinds.flatMap((k, i) => [
  { text: ` ${D.drivers[k].label} `, options: { highlight: RUN_BADGE[k][0], color: RUN_BADGE[k][1], bold: true, fontSize: 9 } },
  ...(i < kinds.length - 1 ? [{ text: ' ', options: { fontSize: 9 } }] : []),
]);
const STATUS_COLOR = { met: K.met, late: K.late, plan: K.planInk, check: K.check, ref: K.muted, act: K.check };
const statusRun = (status, text) => ({ text: `${D.status[status] ? D.status[status].icon + ' ' : ''}${text || D.status[status].label}`,
  options: { color: STATUS_COLOR[status], bold: true } });
const dayOfYear = (iso) => { const d = new Date(iso + 'T00:00:00Z'); return (d - Date.UTC(d.getUTCFullYear(), 0, 1)) / 864e5; };
function line(slide, x1, y1, x2, y2, color = K.stroke, width = 1, dash) {
  slide.addShape(S.LINE, { x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.max(Math.abs(x2 - x1), 0.001), h: Math.max(Math.abs(y2 - y1), 0.001),
    flipH: (x2 - x1) * (y2 - y1) < 0, line: { color, width, dashType: dash } });
}
function card(slide, x, y, w, h, fill = K.surface) {
  slide.addShape(S.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.1, fill: { color: fill }, line: { color: fill === 'FFFFFF' ? K.stroke : fill, width: 0.75 } });
}
const tableBase = { x: M, w: W - 2 * M, fontFace: 'Calibri', fontSize: 13, color: K.ink, valign: 'middle',
  border: { type: 'solid', pt: 0.75, color: K.stroke }, margin: [4, 6, 4, 6] };
const head = (labels) => labels.map((t) => ({ text: t, options: { bold: true, color: K.muted, fill: { color: K.surface }, fontSize: 12 } }));

function content(section, title, notes) {
  const s = pres.addSlide({ masterName: 'CONTENT', sectionTitle: section });
  s.addText(title, { placeholder: 'title' });
  if (notes) s.addNotes(notes);
  return s;
}

// ---------- 1. cover ----------
pres.addSection({ title: 'Introduction' });
{
  const s = pres.addSlide({ masterName: 'COVER', sectionTitle: 'Introduction' });
  s.addText(D.meta.title, box({ x: M, y: 2.35, w: 7, h: 0.95, fontSize: 54, bold: true, color: C.text2, fontFace: 'Calibri' }));
  s.addText(D.meta.subtitle, box({ x: M, y: 3.35, w: 6.6, h: 1.0, fontSize: 24, color: C.text1 }));
  s.addText([
    { text: D.meta.author, options: { bold: true, breakLine: true } },
    { text: D.meta.org, options: { color: K.muted, breakLine: true } },
    { text: D.meta.date, options: { color: K.muted } },
  ], box({ x: M, y: 5.25, w: 6.5, h: 1.1, fontSize: 16 }));
  // the release train, drawn with the app's markers
  const px = 7.7, py = 0.9, pw = 5.03, ph = 5.7;
  card(s, px, py, pw, ph);
  s.addText('The release train', box({ x: px + 0.35, y: py + 0.3, w: 4, h: 0.4, fontSize: 18, bold: true, color: C.text2 }));
  const lanes = [['x', 'x release (major)', 1.9], ['y', 'y release', 3.0], ['z', 'z release (minor)', 4.1]];
  const ax0 = px + 0.45, ax1 = px + pw - 0.35, weeks = 30, X = (wk) => ax0 + (ax1 - ax0) * wk / weeks;
  const sched = { x: [16], y: [6, 12, 24], z: [2, 4, 8, 10, 14, 18, 20, 22, 26, 28, 30] };
  for (const [t, label, ly] of lanes) {
    s.addText(label, box({ x: ax0, y: py + ly - 0.62, w: 3, h: 0.3, fontSize: 12, color: K.muted }));
    line(s, ax0, py + ly, ax1, py + ly, K.stroke, 1.25);
    for (const wk of sched[t]) glyph(s, t, X(wk), py + ly, t === 'x' ? 0.34 : 0.3);
  }
  glyph(s, 'rc', X(12.5), py + 1.9, 0.3);
  s.addText('z every 2 weeks · y every 6–8 · x every 14–16', box({ x: ax0, y: py + 4.6, w: 4.3, h: 0.35, fontSize: 13, color: K.muted }));
  s.addText('Illustration: 30 weeks; the dashed diamond is a release candidate', box({ x: ax0, y: py + 4.95, w: 4.3, h: 0.5, fontSize: 11, color: K.subtle }));
  s.addNotes('onto-timeline simulates the ERA ontology release train to 2030 and places on it every domain we must integrate. ' +
    'This talk introduces the tool, then shows which domains are mandatory because of ERA\'s Single Programming Document or EU law, and what the current plan gives.');
}

// ---------- 2. why ----------
{
  const s = content('Introduction', 'Why simulate the release roadmap',
    'Three things meet: a list of domains, dates set by others, and a release train with fixed rules. A spreadsheet cannot show how they interact; the simulator does, year by year.');
  const cards = [
    ['y', '15 domains to fit in', 'TEL TSI updates, SPD outputs, registers, safety, accessibility. Each one needs a release: one new domain per major by default.'],
    ['dl', 'Dates set by others', 'Outputs of ERA\'s Single Programming Document for 2027 and 2027–2029, and EU regulations such as MMTIS (2028) and the capacity regulation (2030).'],
    ['x', 'A fixed release train', 'z every 2 weeks, y every 6–8 weeks, x every 14–16 weeks. An ERA closure day moves the train, or skips it.'],
  ];
  const cw = (W - 2 * M - 2 * 0.35) / 3;
  cards.forEach(([g, t, body], i) => {
    const x = M + i * (cw + 0.35), y = 1.45;
    card(s, x, y, cw, 3.55);
    s.addShape(S.OVAL, { x: x + 0.35, y: y + 0.35, w: 0.7, h: 0.7, fill: { color: 'FFFFFF' }, line: { color: K.stroke, width: 0.75 } });
    if (g === 'dl') deadlineMark(s, 'legal', x + 0.7, y + 0.72, 0.34); else glyph(s, g, x + 0.7, y + 0.7, 0.36);
    s.addText(t, box({ x: x + 0.35, y: y + 1.3, w: cw - 0.7, h: 0.45, fontSize: 20, bold: true, color: C.text2 }));
    s.addText(body, box({ x: x + 0.35, y: y + 1.85, w: cw - 0.7, h: 1.55, fontSize: 15 }));
  });
  s.addText('The simulator answers two questions: which release brings each domain in, and does that release make its date?',
    { shape: S.ROUNDED_RECTANGLE, rectRadius: 0.1, x: M, y: 5.35, w: W - 2 * M, h: 0.95, fill: { color: 'E3ECFA' }, line: { color: 'E3ECFA' },
      fontSize: 18, bold: true, color: C.text2, margin: [0, 18, 0, 18], valign: 'middle' });
}

// ---------- 3. the release train ----------
{
  const s = content('Introduction', 'The release train and its rules',
    'Versions are vX.Y.Z. z releases ship on the train, y and x releases replace a train slot in their window. The first release is v4.0.1 on 14 December 2026, after v4.0.0 of 23 November. ' +
    'Closures come from ERA\'s published lists for 2026 and 2027, and an assumed pattern after that.');
  const px = M, pw = 7.4, ax0 = px + 1.35, ax1 = px + pw - 0.25, weeks = 30, X = (wk) => ax0 + (ax1 - ax0) * wk / weeks;
  card(s, px, 1.35, pw, 5.3);
  // closure band
  const cb = 19.4;
  s.addShape(S.RECTANGLE, { x: X(cb), y: 1.95, w: X(cb + 1.2) - X(cb), h: 3.25, fill: { color: K.closure }, line: { color: K.closure } });
  s.addText('ERA closure', box({ x: X(cb) - 0.55, y: 1.6, w: 1.6, h: 0.3, fontSize: 11, color: K.muted, align: 'center' }));
  const lanes = [['x', 'x (major)', 2.45], ['y', 'y', 3.55], ['z', 'z (minor)', 4.65]];
  const sched = { x: [[16, 'v5.0.0']], y: [[6, 'v4.1.0'], [12, 'v4.2.0'], [24, 'v5.1.0']],
    z: [[2, 'v4.0.1'], [4, ''], [8, ''], [10, ''], [14, ''], [18, ''], [21, 'moved'], [22, ''], [26, ''], [28, ''], [30, '']] };
  for (const [t, label, ly] of lanes) {
    s.addText(label, box({ x: px + 0.25, y: ly - 0.15, w: 1.05, h: 0.3, fontSize: 13, bold: true, color: K.muted }));
    line(s, ax0, ly, ax1, ly, K.stroke, 1.25);
    for (const [wk, v] of sched[t]) {
      glyph(s, t, X(wk), ly, t === 'x' ? 0.34 : 0.3);
      if (v) s.addText(v, box({ x: X(wk) - 0.6, y: ly + 0.22, w: 1.2, h: 0.28, fontSize: 11, color: v === 'moved' ? K.check : K.muted, align: 'center', bold: v === 'moved' }));
    }
  }
  for (let wk = 0; wk <= 30; wk += 6) s.addText(`w${wk}`, box({ x: X(wk) - 0.3, y: 5.35, w: 0.6, h: 0.28, fontSize: 11, color: K.subtle, align: 'center' }));
  s.addText('Illustration: weeks after an x release', box({ x: px + 0.25, y: 5.85, w: 5, h: 0.3, fontSize: 12, color: K.subtle }));
  const rules = [
    ['z', 'every 2 weeks, on the train'],
    ['y', '6–8 weeks after the last y or x'],
    ['x', '14–16 weeks after the last x; it resets y and z'],
    ['closure', 'a train on a closure day moves to the next working day (at most 7 days), or is skipped'],
    ['fixed', 'a fixed release pins a version to a date: around (on) or at the latest (by)'],
    ['rc', 'a release candidate (5.0.0-rc.1) previews a release and takes no train slot'],
  ];
  const rx = px + pw + 0.45;
  rules.forEach(([g, t], i) => {
    const y = 1.45 + i * 0.85;
    if (['x', 'y', 'z', 'rc'].includes(g)) glyph(s, g, rx + 0.18, y + 0.2, 0.3);
    else if (g === 'closure') s.addShape(S.RECTANGLE, { x: rx + 0.04, y: y + 0.06, w: 0.28, h: 0.28, fill: { color: K.closure }, line: { color: 'B8BDC7', width: 0.75 } });
    else s.addShape(S.OVAL, { x: rx + 0.03, y: y + 0.05, w: 0.3, h: 0.3, fill: { color: 'FFFFFF' }, line: { color: K.ink, width: 1, dashType: 'sysDot' } });
    s.addText(t, box({ x: rx + 0.5, y, w: W - M - rx - 0.5, h: 0.75, fontSize: 15 }));
  });
}

// ---------- 4. the app ----------
{
  const s = content('Introduction', 'What the app shows: one year at a time',
    'This is 2027 with the default settings. Each lane is a release type; below are the domain lanes, from ready to release, with a red tick at the due date. ' +
    'The settings panel, not shown, changes every rule live. Copy link shares a scenario.');
  const h = 5.55, w = h * 1600 / 1229;
  s.addImage({ path: SHOT, x: M, y: 1.2, w, h, altText: 'The onto-timeline roadmap for 2027: release lanes, domain lanes and deadlines' });
  s.addShape(S.RECTANGLE, { x: M, y: 1.2, w, h, fill: { type: 'none' }, line: { color: K.stroke, width: 0.75 } });
  const items = [
    ['x', 'Releases', 'x, y and z releases with their versions, and the window each x and y release could use'],
    ['closure', 'ERA closures', 'closure days, and the trains they move'],
    ['y', 'Domain lanes', 'from ready to the release that brings the domain in; a red tick marks its due date'],
    ['dl', 'Deadlines', 'met, late or for reference, with the margin in weeks'],
    ['rc', 'Settings and exports', 'every rule editable; Copy link; CSV and calendar (.ics) exports'],
  ];
  const rx = M + w + 0.4, rw = W - M - rx;
  items.forEach(([g, t, body], i) => {
    const y = 1.25 + i * 1.02;
    if (g === 'closure') s.addShape(S.RECTANGLE, { x: rx + 0.04, y: y + 0.06, w: 0.28, h: 0.28, fill: { color: K.closure }, line: { color: 'B8BDC7', width: 0.75 } });
    else if (g === 'dl') deadlineMark(s, 'legal', rx + 0.18, y + 0.22, 0.28);
    else glyph(s, g, rx + 0.18, y + 0.2, 0.3);
    s.addText(t, box({ x: rx + 0.5, y, w: rw - 0.5, h: 0.32, fontSize: 16, bold: true, color: C.text2 }));
    s.addText(body, box({ x: rx + 0.5, y: y + 0.34, w: rw - 0.5, h: 0.62, fontSize: 13, color: K.ink }));
  });
  s.addText([{ text: 'Open the app', options: { hyperlink: { url: D.meta.app }, bold: true, color: C.accent1 } }],
    box({ x: rx + 0.5, y: 6.45, w: rw - 0.5, h: 0.3, fontSize: 14 }));
}

// ---------- 5. three drivers ----------
pres.addSection({ title: 'Mandatory domains' });
{
  const s = content('Mandatory domains', 'Mandatory or not: three kinds of driver',
    'Every domain is tagged with what drives it. LEGAL: an EU legal act. SPD: an output of ERA\'s draft Single Programming Document 2027–2029, Annex III of Management Board Decision 396. ' +
    'PLAN: our own target or an assumption. Five domains are both LEGAL and SPD; the next slides list them.');
  const kinds = ['legal', 'spd', 'plan'];
  const counts = { legal: '5 of 15 domains', spd: '13 of 15 domains', plan: '2 of 15 domains, and our own dates' };
  const cw = (W - 2 * M - 2 * 0.35) / 3;
  kinds.forEach((k, i) => {
    const x = M + i * (cw + 0.35), y = 1.45;
    card(s, x, y, cw, 4.0, 'FFFFFF');
    const [bg, ink] = BADGE[k];
    s.addText(D.drivers[k].label, { shape: S.ROUNDED_RECTANGLE, rectRadius: 0.08, x: x + 0.35, y: y + 0.4, w: 1.5, h: 0.5, fill: { color: bg },
      line: { color: k === 'plan' ? 'B8BDC7' : bg, width: 0.75 }, color: ink, fontSize: 18, bold: true, align: 'center', valign: 'middle', margin: 0 });
    s.addText(D.drivers[k].title, box({ x: x + 0.35, y: y + 1.15, w: cw - 0.7, h: 0.45, fontSize: 20, bold: true, color: C.text2 }));
    s.addText(D.drivers[k].text, box({ x: x + 0.35, y: y + 1.7, w: cw - 0.7, h: 1.6, fontSize: 15 }));
    s.addText(counts[k], box({ x: x + 0.35, y: y + 3.4, w: cw - 0.7, h: 0.35, fontSize: 15, bold: true, color: K.muted }));
  });
  s.addText('Five domains are both LEGAL and SPD: the TEL TSI updates, Transmodel/NeTEx/SIRI, temporary capacity restrictions, RINF parameters 2026 and military mobility.',
    box({ x: M, y: 5.75, w: W - 2 * M, h: 0.7, fontSize: 15, color: K.muted }));
}

// ---------- 6. legal ----------
{
  const s = content('Mandatory domains', 'Domains with a legal basis',
    'These domains follow an EU legal act. Only one carries a legal date that needs the ontology: MMTIS, 1 December 2028, for the Transmodel, NeTEx and SIRI alignment. ' +
    'The Telematics TSI sets the content of the TEL TSI updates; no dated obligation for 2027–2030 was found in it. The dagger marks dates still to check against the legal text.');
  const rows = [head(['Domain', 'Legal basis', 'Legal date', 'Ships in', 'Status'])];
  for (const r of D.legal) rows.push([
    { text: [{ text: r.domain, options: { bold: true, breakLine: true, fontSize: 14 } }, ...badgeRuns(r.drivers)] },
    { text: r.basis }, { text: r.date }, { text: r.ships }, { text: [statusRun(r.status, r.statusText)] },
  ]);
  s.addTable(rows, { ...tableBase, y: 1.3, colW: [2.75, 2.9, 2.55, 2.6, 1.33] });
  s.addText('† secondary source: not yet checked against the legal text. The capacity regulation (EU) 2026/1184 concerns RINF and changes no ontology term until the 2030 repeal (slide 9).',
    box({ x: M, y: 4.95, w: W - 2 * M, h: 0.55, fontSize: 12, color: K.muted }));
}

// ---------- 7. SPD 2027 ----------
{
  const s = content('Mandatory domains', 'SPD outputs for 2027',
    'An SPD output for 2027 is due by 31 December 2027 unless the SPD gives a month. Page numbers are those of the SPD PDF. ' +
    'Only Transmodel is late, by six weeks. ISS is a pilot in 2027; we plan the ISS ontology for v6.1.0. The ERTMS blueprint has no date in the plan, so it comes last, in July 2029.');
  const rows = [head(['SPD output (page)', 'Due', 'Ships in', 'Status'])];
  for (const r of D.spd2027) rows.push([
    { text: [{ text: r.domain + ' ', options: { bold: true } }, { text: `(${r.page})  `, options: { color: K.muted, fontSize: 12 } }, ...badgeRuns(r.drivers)] },
    { text: r.due }, { text: r.ships }, { text: [statusRun(r.status, r.statusText)] },
  ]);
  s.addTable(rows, { ...tableBase, y: 1.25, colW: [5.6, 2.3, 2.75, 1.48], fontSize: 13, rowH: 0.5 });
}

// ---------- 8. ambitions and not mandated ----------
{
  const s = content('Mandatory domains', 'SPD ambitions to 2029, and what nothing obliges',
    'The 2027–2029 ambitions are due by the end of 2029; all ship in 2028. TSI semantic annotation also serves the TSI revision milestone of end 2028, an assumed link. ' +
    'On the right, work that no text obliges: European Instructions, an assumed RINF 2028 package, and our own fixed dates.');
  const lw = 7.3;
  s.addText([...badgeRuns(['spd']), { text: '  2027–2029 ambitions, due 31 Dec 2029', options: { bold: true, color: K.navy } }], box({ x: M, y: 1.25, w: lw, h: 0.35, fontSize: 15 }));
  const rows = [head(['Ambition (page)', 'Ships in', 'Status'])];
  for (const r of D.ambitions) rows.push([
    { text: [{ text: r.domain + ' ', options: { bold: true } }, { text: `(${r.page})`, options: { color: K.muted, fontSize: 12 } }] },
    { text: r.ships }, { text: [statusRun(r.status, r.statusText)] },
  ]);
  s.addTable(rows, { ...tableBase, x: M, w: lw, y: 1.75, colW: [4.0, 2.1, 1.2], rowH: 0.55 });
  s.addText('TSI semantic annotation also meets the TSI revision milestone of 31 Dec 2028 (EC request) and our own target of 30 Jun 2028.',
    box({ x: M, y: 4.85, w: lw, h: 0.6, fontSize: 13, color: K.muted }));
  const rx = M + lw + 0.4, rw = W - M - rx;
  s.addText([...badgeRuns(['plan']), { text: '  Not mandated', options: { bold: true, color: K.navy } }], box({ x: rx, y: 1.25, w: rw, h: 0.35, fontSize: 15 }));
  D.notMandated.forEach((r, i) => {
    const y = 1.75 + i * 1.6;
    card(s, rx, y, rw, 1.45);
    s.addText([{ text: r.domain, options: { bold: true, color: K.navy, breakLine: true, fontSize: 15 } },
      { text: r.why, options: { fontSize: 12, breakLine: true } }, { text: r.ships, options: { fontSize: 12, bold: true, color: K.muted } }],
    box({ x: rx + 0.2, y: y + 0.12, w: rw - 0.4, h: 1.25, fontSize: 12 }));
  });
}

// ---------- 9. deadlines ----------
{
  const s = content('Mandatory domains', 'Dated obligations to 2030',
    'Seven dates: four in legal acts, two milestones of the EC request on the TSI revision, and one for context. Two need a domain, and both are met with months to spare. ' +
    'The 2030 repeal of the rail freight corridor regulation removes the legal basis of era:freightCorridor: deprecate it in the first major after, v17.0.0, around March 2031.');
  const sx = 2.45, y0 = 1.3, rh = 0.77;
  line(s, sx, y0 + 0.1, sx, y0 + rh * D.deadlines.length - 0.2, K.stroke, 2);
  D.deadlines.forEach((d, i) => {
    const y = y0 + i * rh;
    s.addText(d.short, box({ x: M, y: y + 0.05, w: sx - M - 0.3, h: 0.32, fontSize: 14, bold: true, align: 'right' }));
    deadlineMark(s, d.kind, sx, y + 0.2, 0.28);
    s.addText([{ text: d.label, options: { bold: true, breakLine: true } },
      { text: `${d.basis} · ${D.deadlineKinds[d.kind]}`, options: { fontSize: 12, color: K.muted } }],
    box({ x: sx + 0.35, y, w: 5.3, h: rh - 0.08, fontSize: 15 }));
    s.addText([...(d.needs ? [{ text: `needs ${d.needs}`, options: { breakLine: true, fontSize: 12, color: K.muted } }] : []),
      statusRun(d.status, d.result)], box({ x: 8.25, y, w: W - M - 8.25, h: rh - 0.08, fontSize: 14 }));
  });
  // legend
  let lx = M;
  for (const [k, t] of Object.entries(D.deadlineKinds)) {
    deadlineMark(s, k, lx + 0.12, 6.78, 0.22);
    s.addText(t, box({ x: lx + 0.32, y: 6.66, w: 2.6, h: 0.26, fontSize: 11, color: K.muted }));
    lx += t.length * 0.075 + 0.75;
  }
  s.addText('† secondary source', box({ x: lx + 0.2, y: 6.66, w: 2, h: 0.26, fontSize: 11, color: K.muted }));
}

// ---------- 10–11. the plan by year ----------
function yearPlan(s, year, data, opts = {}) {
  const ax0 = M + 0.15, ax1 = W - M - 0.15, ay = 1.75;
  const X = (iso) => ax0 + (ax1 - ax0) * dayOfYear(iso) / 365;
  if (data.closure) {
    const x1 = X(data.closure.from), x2 = X(data.closure.to) + 0.03;
    s.addShape(S.RECTANGLE, { x: x1, y: ay - 0.3, w: x2 - x1, h: 0.6, fill: { color: K.closure }, line: { color: K.closure } });
  }
  line(s, ax0, ay, ax1, ay, 'B8BDC7', 1.5);
  'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ').forEach((m, i) => {
    const x = X(`${year}-${String(i + 1).padStart(2, '0')}-01`);
    line(s, x, ay - 0.08, x, ay + 0.08, 'B8BDC7', 1);
    s.addText(m, box({ x: x + 0.05, y: ay - 0.52, w: 0.8, h: 0.26, fontSize: 12, color: K.muted }));
  });
  for (const d of data.deadlines || []) {
    deadlineMark(s, d.kind, X(d.date), ay - 0.78, 0.24);
  }
  const n = data.releases.length, gap = 0.15, cw = (ax1 - ax0 - gap * (n - 1)) / n, cy = 2.55, ch = opts.cardH || 2.85;
  data.releases.forEach((r, i) => {
    const mx = X(r.date), cx = ax0 + i * (cw + gap);
    line(s, mx, ay + 0.17, cx + cw / 2, cy, 'B8BDC7', 1);
    glyph(s, r.type, mx, ay, r.type === 'x' ? 0.36 : 0.3);
    card(s, cx, cy, cw, ch, 'FFFFFF');
    glyph(s, r.type, cx + 0.3, cy + 0.33, 0.28);
    s.addText(r.version, box({ x: cx + 0.55, y: cy + 0.16, w: cw - 0.6, h: 0.36, fontSize: r.version.length > 7 ? 15 : 18, bold: true, color: C.text2 }));
    s.addText(r.short, box({ x: cx + 0.2, y: cy + 0.58, w: cw - 0.4, h: 0.3, fontSize: 14, color: K.muted }));
    s.addText(r.brings.map((b, j) => ({ text: b, options: { breakLine: j < r.brings.length - 1, paraSpaceAfter: 4 } })),
      box({ x: cx + 0.2, y: cy + 0.98, w: cw - 0.4, h: ch - 1.45, fontSize: 14 }));
    let bx = cx + 0.2;
    for (const k of r.drivers) bx = badge(s, k, bx, cy + ch - 0.42, 0.68);
  });
}
pres.addSection({ title: 'The plan' });
{
  const s = content('The plan', '2027: four v4 releases, a release candidate and v5.0.0',
    'The fixed releases carry the 2027 SPD outputs. 13 December is the last train of 2027: ERA is closed from 23 December, and the train of 27 December moves to 3 January 2028. ' +
    'So v4.4.0 takes 29 November, and v5.0.0 still ships in 2027. The DAC appears twice: as a draft in the release candidate and in v5.0.0.');
  yearPlan(s, 2027, D.year2027);
  s.addText([{ text: 'Why v4.4.0 moved to 29 November: ', options: { bold: true, color: K.navy } },
    { text: 'ERA is closed 23–31 December, so 13 December is the last train of 2027. v4.4.0 takes the train before it, so that v5.0.0 ships by the end of the year. ' },
    { text: D.year2027.counts + '.', options: { color: K.muted } }],
  { shape: S.ROUNDED_RECTANGLE, rectRadius: 0.1, x: M, y: 5.65, w: W - 2 * M, h: 1.05, fill: { color: K.surface }, line: { color: K.surface },
    fontSize: 14, color: K.ink, margin: [6, 16, 6, 16], valign: 'middle' });
}
{
  const s = content('The plan', '2028: TSI annotation, ISS, and TEL TSI updates as y releases',
    'From December 2027, each TEL TSI XSD update, published in June and December, ships in a y release two months later, around 15 February and 15 August. ' +
    'v6.0.0 brings TSI semantic annotation well before the TSI milestone of end 2028; v6.1.0 brings ISS by our June target. The triangles in December are MMTIS and the TSI milestone, both met.');
  yearPlan(s, 2028, D.year2028);
  s.addText([{ text: 'TEL TSI updates: ', options: { bold: true, color: K.navy } },
    { text: 'published in December 2027 → v5.1.0 on 21 Feb; published in June 2028 → v7.1.0 on 21 Aug. All six updates to June 2030 ship on time. ' },
    { text: 'December: MMTIS (1 Dec) and the TSI milestone (31 Dec) are met. ', options: { } },
    { text: D.year2028.counts + '.', options: { color: K.muted } }],
  { shape: S.ROUNDED_RECTANGLE, rectRadius: 0.1, x: M, y: 5.65, w: W - 2 * M, h: 1.05, fill: { color: K.surface }, line: { color: K.surface },
    fontSize: 14, color: K.ink, margin: [6, 16, 6, 16], valign: 'middle' });
}

// ---------- 12–13. the app's roadmap for 2028 and 2029 ----------
for (const r of D.roadmaps) {
  const s = content('The plan', r.title, r.notes);
  const h = 5.55, w = h * r.size[0] / r.size[1];
  const img = path.join(__dirname, 'public/assets', r.image);
  s.addImage({ path: img, x: M, y: 1.2, w, h, altText: r.alt });
  s.addShape(S.RECTANGLE, { x: M, y: 1.2, w, h, fill: { type: 'none' }, line: { color: K.stroke, width: 0.75 } });
  const rx = M + w + 0.4, rw = W - M - rx, tw = rw - 0.5;
  const lines = (t) => Math.ceil(t.length / Math.floor(tw * 72 / 5.5));   // 13 pt Calibri, about 5.5 pt a character
  let y = 1.25;
  for (const p of r.points) {
    if (p.glyph === 'legal') deadlineMark(s, 'legal', rx + 0.18, y + 0.17, 0.28);
    else glyph(s, p.glyph, rx + 0.18, y + 0.16, 0.3);
    s.addText(p.head, box({ x: rx + 0.5, y, w: tw, h: 0.32, fontSize: 15, bold: true, color: C.text2 }));
    const bh = lines(p.text) * 0.22 + 0.06;
    s.addText(p.text, box({ x: rx + 0.5, y: y + 0.34, w: tw, h: bh, fontSize: 13, color: K.ink }));
    y += 0.34 + bh;
    if (p.drivers) { let bx = rx + 0.5; for (const k of p.drivers) bx = badge(s, k, bx, y + 0.02, 0.7); y += 0.32; }
    y += 0.12;
  }
  s.addText(r.counts + '.', box({ x: rx + 0.5, y, w: tw, h: 0.3, fontSize: 13, color: K.muted }));
}

// ---------- 14. results ----------
{
  const s = content('The plan', 'What the plan delivers',
    'Four figures. The dated obligations that need a domain are met. The TEL TSI updates all ship on time. One SPD output for 2027 is late: Transmodel. And v5.0.0 has no slack at all. ' +
    'The eight scenarios in SPD-CROSSCHECK.md vary the cadence, the queue order, the domains per release and the lead time; none misses a regulatory deadline.');
  const n = D.stats.length, gap = 0.3, cw = (W - 2 * M - gap * (n - 1)) / n;
  D.stats.forEach((st, i) => {
    const x = M + i * (cw + gap), y = 1.45, color = st.tone === 'met' ? K.met : K.late;
    card(s, x, y, cw, 3.9);
    s.addText(st.value, box({ x: x + 0.3, y: y + 0.35, w: cw - 0.6, h: 1.0, fontSize: 54, bold: true, color }));
    s.addText(st.label, box({ x: x + 0.3, y: y + 1.45, w: cw - 0.6, h: 0.95, fontSize: 18, bold: true, color: C.text2 }));
    s.addText(st.detail, box({ x: x + 0.3, y: y + 2.45, w: cw - 0.6, h: 1.25, fontSize: 14, color: K.ink }));
  });
  s.addText('Across eight scenarios (cadence, queue order, domains per release, lead time), no regulatory deadline is missed, and Transmodel stays the only late domain.',
    box({ x: M, y: 5.65, w: W - 2 * M, h: 0.7, fontSize: 16, color: K.muted }));
}

// ---------- 15. decisions ----------
pres.addSection({ title: 'Next steps' });
{
  const s = content('Next steps', 'Decisions and checks',
    'Four decisions for the team, and four checks before the plan is final. The legal dates marked with a dagger come from secondary sources: EUR-Lex refused automated reads.');
  const colW = (W - 2 * M - 0.5) / 2;
  [['To decide', D.decide, K.blue], ['To check', D.check, K.check]].forEach(([title, items, color], c) => {
    const x = M + c * (colW + 0.5);
    s.addText(title, box({ x, y: 1.25, w: colW, h: 0.4, fontSize: 20, bold: true, color: C.text2 }));
    items.forEach((it, i) => {
      const y = 1.8 + i * 1.2;
      s.addText(String(i + 1 + c * 4), { shape: S.OVAL, x, y: y + 0.02, w: 0.42, h: 0.42, fill: { color }, color: 'FFFFFF', bold: true, fontSize: 14,
        align: 'center', valign: 'middle', margin: 0 });
      s.addText([{ text: it.title, options: { bold: true, breakLine: true, color: K.navy } }, { text: it.text, options: { fontSize: 14 } }],
        box({ x: x + 0.6, y, w: colW - 0.6, h: 1.1, fontSize: 15 }));
    });
  });
}

// ---------- 16. try it ----------
{
  const s = content('Next steps', 'Try it, and change it',
    'The app needs no install: open the link, pick a year, change a rule. Copy link shares the settings as a URL. ' +
    'The defaults live in config.js, with comments; SPD-CROSSCHECK.md maps each SPD item to a domain; 31 tests guard the rules.');
  const lw = 7.2;
  card(s, M, 1.35, lw, 4.95, 'E3ECFA');
  s.addText([{ text: 'Open the app', options: { hyperlink: { url: D.meta.app }, bold: true, color: C.accent1, fontSize: 26, breakLine: true } },
    { text: D.meta.app.replace('https://', ''), options: { fontSize: 14, color: K.muted } }], box({ x: M + 0.4, y: 1.65, w: lw - 0.8, h: 1.0 }));
  const steps = ['Pick a year: the timeline, its counts, the deadlines and the domain status',
    'Change any rule in the settings panel: cadence, fixed releases, domains, closures',
    'Copy link to share a scenario; export releases and deadlines as CSV or a calendar (.ics)',
    'Edit the defaults in config.js; SPD-CROSSCHECK.md maps each SPD item to a domain'];
  steps.forEach((t, i) => {
    const y = 2.9 + i * 0.8;
    glyph(s, ['z', 'y', 'x', 'rc'][i], M + 0.6, y + 0.17, 0.3);
    s.addText(t, box({ x: M + 1.0, y, w: lw - 1.4, h: 0.7, fontSize: 15 }));
  });
  const rx = M + lw + 0.4, rw = W - M - rx;
  card(s, rx, 1.35, rw, 4.95);
  s.addText('Limits', box({ x: rx + 0.35, y: 1.65, w: rw - 0.7, h: 0.4, fontSize: 20, bold: true, color: C.text2 }));
  s.addText([
    'A simulation: its dates follow from the rules. They are not release commitments.',
    'The SPD is a draft; the adopted SPD may change outputs or years.',
    'One slot per domain: the simulation does not model effort.',
    'Three legal dates (†) still to check against the legal text.',
  ].map((t, i, a) => ({ text: t, options: { bullet: true, breakLine: i < a.length - 1, paraSpaceAfter: 10 } })),
  box({ x: rx + 0.35, y: 2.2, w: rw - 0.7, h: 3.8, fontSize: 15 }));
}

// pptxgenjs writes Office's stock colour scheme: put the ERA colours in the theme, so that the scheme
// colours used above (titles, links) resolve to them, in PowerPoint and in any later restyling.
async function applyTheme(file, theme) {
  const fs = require('fs');
  const JSZip = require(require.resolve('jszip', { paths: [require.resolve('pptxgenjs')] }));
  const zip = await JSZip.loadAsync(fs.readFileSync(file));
  const part = 'ppt/theme/theme1.xml';
  const slots = ['dk1', 'lt1', 'dk2', 'lt2', 'accent1', 'accent2', 'accent3', 'accent4', 'accent5', 'accent6', 'hlink', 'folHlink'];
  const scheme = `<a:clrScheme name="${theme.name}">` + slots.map((k) => `<a:${k}><a:srgbClr val="${theme.colors[k]}"/></a:${k}>`).join('') + '</a:clrScheme>';
  const xml = (await zip.file(part).async('string')).replace(/<a:clrScheme\b[\s\S]*?<\/a:clrScheme>/, scheme);
  if (!xml.includes(scheme)) throw new Error(`${part} has no colour scheme to replace`);
  zip.file(part, xml);
  for (const name of Object.keys(zip.files).filter((n) => n.endsWith('.xml'))) {
    const bad = (await zip.file(name).async('string')).match(/<a:srgbClr val="((?![0-9A-Fa-f]{6}")[^"]*)"/);
    if (bad) throw new Error(`${name}: a scheme colour in a hex-only option (${bad[1]})`);
  }
  const out = new JSZip();                         // files only, in their order: folder entries upset cloud viewers
  for (const [name, entry] of Object.entries(zip.files)) if (!entry.dir) out.file(name, await entry.async('uint8array'), { createFolders: false });
  fs.writeFileSync(file, await out.generateAsync({ type: 'nodebuffer', compression: 'DEFLATE' }));
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log('wrote', OUT);
})();
