---
theme: default
title: "onto-timeline: planning ERA ontology releases against the SPD and EU law"
info: |
  onto-timeline simulates the ERA ontology release train to 2030 and places on it the domains to integrate.
  Which domains are mandatory: ERA's draft Single Programming Document 2027-2029 and EU legal acts.
  Ghislain Atemezing, European Union Agency for Railways. December 2026.
author: Ghislain Atemezing
highlighter: shiki
lineNumbers: false
drawings:
  persist: false
transition: slide-left
mdc: true
routerMode: hash
layout: default
class: cover
---

<div class="absolute" style="left: 40px; top: 170px; width: 470px;">
  <div style="font-size: 54px; font-weight: 700; color: #00336E; line-height: 1;">onto-timeline</div>
  <div style="font-size: 23px; margin-top: 16px; line-height: 1.3;">Planning ERA ontology releases against the SPD and EU law, 2027–2030</div>
  <div style="margin-top: 52px; font-size: 16px; line-height: 1.5;"><b>Ghislain Atemezing</b><br><span class="muted">European Union Agency for Railways<br>December 2026</span></div>
</div>

<div class="absolute panel" style="left: 540px; top: 50px; width: 400px; height: 440px;">
  <div style="font-size: 18px; font-weight: 700; color: #00336E; margin-bottom: 18px;">The release train</div>
  <TrainDiagram compact />
  <div class="muted" style="font-size: 13px; margin-top: 6px;">z every 2 weeks · y every 6–8 · x every 14–16</div>
  <div style="font-size: 11px; color: #8D93A3; margin-top: 4px;">Illustration: 30 weeks; the dashed diamond is a release candidate</div>
</div>

<!--
onto-timeline simulates the ERA ontology release train to 2030 and places on it every domain we must integrate. This talk introduces the tool, then shows which domains are mandatory because of ERA's Single Programming Document or EU law, and what the current plan gives.
-->

---

# Why simulate the release roadmap

<div class="grid grid-cols-3 gap-5 mt-2">
  <div class="panel" style="min-height: 255px;">
    <div class="icon"><Glyph type="y" :size="26" /></div>
    <h3 class="ch">15 domains to fit in</h3>
    <p class="cp">TEL TSI updates, SPD outputs, registers, safety, accessibility. Each one needs a release: one new domain per major by default.</p>
  </div>
  <div class="panel" style="min-height: 255px;">
    <div class="icon"><Glyph type="legal" :size="26" /></div>
    <h3 class="ch">Dates set by others</h3>
    <p class="cp">Outputs of ERA's Single Programming Document for 2027 and 2027–2029, and EU regulations such as MMTIS (2028) and the capacity regulation (2030).</p>
  </div>
  <div class="panel" style="min-height: 255px;">
    <div class="icon"><Glyph type="x" :size="28" /></div>
    <h3 class="ch">A fixed release train</h3>
    <p class="cp">z every 2 weeks, y every 6–8 weeks, x every 14–16 weeks. An ERA closure day moves the train, or skips it.</p>
  </div>
</div>

<div class="callout mt-6">The simulator answers two questions: which release brings each domain in, and does that release make its date?</div>

<style>
.icon { width: 50px; height: 50px; border-radius: 50%; background: #fff; border: 1px solid #D9DDE6; display: flex; align-items: center; justify-content: center; }
.ch { font-size: 19px; font-weight: 700; color: #00336E; margin: 16px 0 8px; }
.cp { font-size: 14.5px; line-height: 1.45; margin: 0; }
</style>

<!--
Three things meet: a list of domains, dates set by others, and a release train with fixed rules. A spreadsheet cannot show how they interact; the simulator does, year by year.
-->

---

# The release train and its rules

<div class="grid gap-6" style="grid-template-columns: 580px 1fr;">
  <div class="panel"><TrainDiagram /></div>
  <div class="rules">
    <div><Glyph type="z" :size="17" /> every 2 weeks, on the train</div>
    <div><Glyph type="y" :size="17" /> 6–8 weeks after the last y or x</div>
    <div><Glyph type="x" :size="17" /> 14–16 weeks after the last x; it resets y and z</div>
    <div><span class="sw"></span> a train on a closure day moves to the next working day (at most 7 days), or is skipped</div>
    <div><span class="sw dot"></span> a fixed release pins a version to a date: around (on) or at the latest (by)</div>
    <div><Glyph type="rc" :size="17" /> a release candidate (5.0.0-rc.1) previews a release and takes no train slot</div>
  </div>
</div>

<style>
.rules div { display: flex; gap: 10px; align-items: flex-start; font-size: 14.5px; line-height: 1.35; margin-bottom: 14px; }
.rules .glyph, .rules .sw { margin-top: 2px; }
.sw { flex: none; width: 16px; height: 16px; background: #E4E6EA; border: 1px solid #B8BDC7; display: inline-block; }
.sw.dot { border-radius: 50%; background: #fff; border: 1.5px dotted #14213D; }
</style>

<!--
Versions are vX.Y.Z. z releases ship on the train, y and x releases replace a train slot in their window. The first release is v4.0.1 on 14 December 2026, after v4.0.0 of 23 November. Closures come from ERA's published lists for 2026 and 2027, and an assumed pattern after that.
-->

---

# What the app shows: one year at a time

<div class="grid gap-6" style="grid-template-columns: 560px 1fr;">
  <img src="/assets/roadmap-2027.png" style="width: 560px; border: 1px solid #D9DDE6;" alt="The onto-timeline roadmap for 2027: release lanes, domain lanes and deadlines" />
  <div class="feat">
    <div><Glyph type="x" :size="17" /><div><b>Releases</b><br>x, y and z releases with their versions, and the window each x and y release could use</div></div>
    <div><span class="sw"></span><div><b>ERA closures</b><br>closure days, and the trains they move</div></div>
    <div><Glyph type="y" :size="17" /><div><b>Domain lanes</b><br>from ready to the release that brings the domain in; a red tick marks its due date</div></div>
    <div><Glyph type="legal" :size="17" /><div><b>Deadlines</b><br>met, late or for reference, with the margin in weeks</div></div>
    <div><Glyph type="rc" :size="17" /><div><b>Settings and exports</b><br>every rule editable; Copy link; CSV and calendar (.ics) exports</div></div>
    <a href="https://gatemezing.github.io/onto-dissemination/onto-timeline/" target="_blank" class="font-bold" style="margin-left: 27px;">Open the app</a>
  </div>
</div>

<style>
.feat > div { display: flex; gap: 10px; font-size: 13px; line-height: 1.35; margin-bottom: 10px; }
.feat b { color: #00336E; font-size: 14.5px; }
.feat .glyph, .feat .sw { margin-top: 3px; }
.sw { flex: none; width: 16px; height: 16px; background: #E4E6EA; border: 1px solid #B8BDC7; display: inline-block; }
</style>

<!--
This is 2027 with the default settings. Each lane is a release type; below are the domain lanes, from ready to release, with a red tick at the due date. The settings panel, not shown, changes every rule live. Copy link shares a scenario.
-->

---

# Mandatory or not: three kinds of driver

<DriverCards />

<p class="muted mt-5" style="font-size: 14.5px;">Five domains are both LEGAL and SPD: the TEL TSI updates, Transmodel/NeTEx/SIRI, temporary capacity restrictions, RINF parameters 2026 and military mobility.</p>

<!--
Every domain is tagged with what drives it. LEGAL: an EU legal act. SPD: an output of ERA's draft Single Programming Document 2027–2029, Annex III of Management Board Decision 396. PLAN: our own target or an assumption. Five domains are both LEGAL and SPD; the next slides list them.
-->

---

# Domains with a legal basis

<LegalTable />

<p class="muted mt-3" style="font-size: 12px;">† secondary source: not yet checked against the legal text. The capacity regulation (EU) 2026/1184 concerns RINF and changes no ontology term until the 2030 repeal (slide 9).</p>

<!--
These domains follow an EU legal act. Only one carries a legal date that needs the ontology: MMTIS, 1 December 2028, for the Transmodel, NeTEx and SIRI alignment. The Telematics TSI sets the content of the TEL TSI updates; no dated obligation for 2027–2030 was found in it. The dagger marks dates still to check against the legal text.
-->

---

# SPD outputs for 2027

<Spd2027Table />

<!--
An SPD output for 2027 is due by 31 December 2027 unless the SPD gives a month. Page numbers are those of the SPD PDF. Only Transmodel is late, by six weeks. ISS is a pilot in 2027; we plan the ISS ontology for v6.1.0. The ERTMS blueprint has no date in the plan, so it comes last, in July 2029.
-->

---

# SPD ambitions to 2029, and what nothing obliges

<Ambitions />

<!--
The 2027–2029 ambitions are due by the end of 2029; all ship in 2028. TSI semantic annotation also serves the TSI revision milestone of end 2028, an assumed link. On the right, work that no text obliges: European Instructions, an assumed RINF 2028 package, and our own fixed dates.
-->

---

# Dated obligations to 2030

<DeadlineSpine />

<!--
Seven dates: four in legal acts, two milestones of the EC request on the TSI revision, and one for context. Two need a domain, and both are met with months to spare. The 2030 repeal of the rail freight corridor regulation removes the legal basis of era:freightCorridor: deprecate it in the first major after, v17.0.0, around March 2031.
-->

---

# 2027: four v4 releases, a release candidate and v5.0.0

<YearPlan year="2027" />

<div class="note-box mt-4"><b>Why v4.4.0 moved to 29 November:</b> ERA is closed 23–31 December, so 13 December is the last train of 2027. v4.4.0 takes the train before it, so that v5.0.0 ships by the end of the year. <span class="muted">1 x · 4 y · 21 z releases, 1 release candidate.</span></div>

<!--
The fixed releases carry the 2027 SPD outputs. 13 December is the last train of 2027: ERA is closed from 23 December, and the train of 27 December moves to 3 January 2028. So v4.4.0 takes 29 November, and v5.0.0 still ships in 2027. The DAC appears twice: as a draft in the release candidate and in v5.0.0.
-->

---

# 2028: TSI annotation, ISS, and TEL TSI updates as y releases

<YearPlan year="2028" />

<div class="note-box mt-4"><b>TEL TSI updates:</b> published in December 2027 → v5.1.0 on 21 Feb; published in June 2028 → v7.1.0 on 21 Aug. All six updates to June 2030 ship on time. December: MMTIS (1 Dec) and the TSI milestone (31 Dec) are met. <span class="muted">3 x · 4 y · 19 z releases.</span></div>

<!--
From December 2027, each TEL TSI XSD update, published in June and December, ships in a y release two months later, around 15 February and 15 August. v6.0.0 brings TSI semantic annotation well before the TSI milestone of end 2028; v6.1.0 brings ISS by our June target. The triangles in December are MMTIS and the TSI milestone, both met.
-->

---

# 2028 in the app: each domain before its due date

<div class="grid gap-5" style="grid-template-columns: 540px 1fr;">
  <img src="/assets/roadmap-2028.png" style="width: 540px; border: 1px solid #D9DDE6;" alt="The onto-timeline roadmap for 2028: three majors, four y releases, the domain lanes and two deadlines met" />
  <RoadmapNotes year="2028" />
</div>

<!--
The app, set to 2028. The two ringed releases are fixed: v6.0.0 brings TSI semantic annotation and the REG+ registers in March, and v6.1.0 brings ISS in May, both before the due tick at the end of June. The dashed boxes are the TEL TSI updates, from publication to the y release two months later. The green triangles in December are MMTIS and the TSI milestone, both met.
-->

---

# 2029: RINF parameters 2028, then the domains without a date

<div class="grid gap-5" style="grid-template-columns: 540px 1fr;">
  <img src="/assets/roadmap-2029.png" style="width: 540px; border: 1px solid #D9DDE6;" alt="The onto-timeline roadmap for 2029: four majors, four y releases and the last three domains" />
  <RoadmapNotes year="2029" />
</div>

<!--
The app, set to 2029. RINF parameters 2028 is ready on 1 January and ships in v9.0.0. European Instructions and the ERTMS blueprint have no date, so they come last: v10.0.0 in April and v11.0.0 in July. After that the queue is empty: v12.0.0 brings no new domain. The red ticks at the end of the year are due dates of domains that have already shipped.
-->

---

# What the plan delivers

<StatCards />

<p class="muted mt-5" style="font-size: 15px;">Across eight scenarios (cadence, queue order, domains per release, lead time), no regulatory deadline is missed, and Transmodel stays the only late domain.</p>

<!--
Four figures. The dated obligations that need a domain are met. The TEL TSI updates all ship on time. One SPD output for 2027 is late: Transmodel. And v5.0.0 has no slack at all. The eight scenarios in SPD-CROSSCHECK.md vary the cadence, the queue order, the domains per release and the lead time; none misses a regulatory deadline.
-->

---

# Decisions and checks

<DecideCheck />

<!--
Four decisions for the team, and four checks before the plan is final. The legal dates marked with a dagger come from secondary sources: EUR-Lex refused automated reads.
-->

---

# Try it, and change it

<div class="grid gap-6" style="grid-template-columns: 1.45fr 1fr;">
  <div class="panel" style="background: #E3ECFA; min-height: 370px;">
    <a href="https://gatemezing.github.io/onto-dissemination/onto-timeline/" target="_blank" style="font-size: 26px; font-weight: 700; color: #004493;">Open the app</a>
    <div class="muted" style="font-size: 13.5px; margin-bottom: 18px;">gatemezing.github.io/onto-dissemination/onto-timeline/</div>
    <div class="step"><Glyph type="z" :size="17" /> Pick a year: the timeline, its counts, the deadlines and the domain status</div>
    <div class="step"><Glyph type="y" :size="17" /> Change any rule in the settings panel: cadence, fixed releases, domains, closures</div>
    <div class="step"><Glyph type="x" :size="17" /> Copy link to share a scenario; export releases and deadlines as CSV or a calendar (.ics)</div>
    <div class="step"><Glyph type="rc" :size="17" /> Edit the defaults in config.js; SPD-CROSSCHECK.md maps each SPD item to a domain</div>
  </div>
  <div class="panel" style="min-height: 370px;">
    <div style="font-size: 19px; font-weight: 700; color: #00336E; margin-bottom: 10px;">Limits</div>
    <ul class="lim">
      <li>A simulation: its dates follow from the rules. They are not release commitments.</li>
      <li>The SPD is a draft; the adopted SPD may change outputs or years.</li>
      <li>One slot per domain: the simulation does not model effort.</li>
      <li>Three legal dates (†) still to check against the legal text.</li>
    </ul>
  </div>
</div>

<style>
.step { display: flex; gap: 10px; font-size: 14.5px; line-height: 1.35; margin-bottom: 14px; }
.step .glyph { margin-top: 2px; }
.lim li { font-size: 14.5px; line-height: 1.4; margin-bottom: 10px; }
</style>

<!--
The app needs no install: open the link, pick a year, change a rule. Copy link shares the settings as a URL. The defaults live in config.js, with comments; SPD-CROSSCHECK.md maps each SPD item to a domain; 31 tests guard the rules.
-->
