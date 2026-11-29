---
theme: default
title: "ETCS in the ERA Knowledge Graph"
info: |
  For the Eisenbahn-Bundesamt and the ETCS Laboratory. How ERA Ontology v4.0.0 models trackside ETCS, how complete
  and consistent the ETCS data in the RINF knowledge graph is today, and synthetic ETCS data generated from the same rules.
  Every figure is measured live (scripts/measure_rinf_etcs.py) and can be rerun.
  Ghislain Atemezing, European Union Agency for Railways.
author: Ghislain Atemezing
highlighter: shiki
lineNumbers: false
drawings:
  persist: false
transition: slide-left
mdc: true
routerMode: hash
# self-contained: no Google Fonts, no CDN favicon (see README, "Deploy on a server")
fonts:
  sans: Source Sans 3
  mono: Menlo
  provider: none
favicon: /favicon.svg
layout: cover
class: era-cover
---

<div class="era-cover-panel">

<img src="/assets/era-ontology-logo-blue.png" class="w-52 mb-5 -ml-2" alt="ERA Ontology · Interoperable by Design" />

# ETCS in the ERA Knowledge Graph

## What ontology v4.0.0 models, what RINF holds today, and ETCS test data generated from the same rules

<div class="mt-8 text-base opacity-95">
<b>Ghislain Atemezing</b><br>
<span class="opacity-75">European Union Agency for Railways</span>
</div>

<div class="mt-4 text-sm opacity-70">For the Eisenbahn-Bundesamt and the ETCS Laboratory · measured on the live graph on <Num p="inForceOn" /></div>

</div>

<div class="absolute top-0 bottom-0 right-0 flex flex-col justify-center gap-4" style="left: 60%; padding: 40px 34px 40px 26px;">
  <div class="hero"><div class="n"><Num p="summary.installed" /></div><div class="l">trackside ETCS objects with level 1, 2 or 3, in force in RINF</div></div>
  <div class="hero"><div class="n" style="color: var(--c-miss)"><Num p="readings.asWritten" /></div><div class="l">of them pass the v4.0.0 ETCS rule as written</div></div>
  <div class="hero"><div class="n"><Num p="summary.block12to16NothingPct" /> %</div><div class="l">carry neither value nor “not yet available” for the track conditions, level crossing, RBC rejection and national values (1.1.1.3.2.12–16)</div></div>
  <div class="text-xs muted">In force on <Num p="inForceOn" /> · rinf-plus on graph.data.era.europa.eu · ERA Ontology v4.0.0</div>
</div>

<!--
[0:00 → 0:40]
Thank you for having me. I'm Ghislain Atemezing, from the Agency's ontology and knowledge-graph team.
Three numbers frame this talk. RINF holds about twenty-seven thousand trackside ETCS objects with level 1, 2 or 3 in force today.
None of them passes the ETCS rule of ontology v4.0.0 as it is written. And for 94 percent of them the newer RINF parameters, track conditions to national values, are simply absent.
Part of that is data. Part of it is the model. I'll separate the two, and end with test data you can generate yourselves.
-->

---

# Three questions

<div class="grid grid-cols-3 gap-5 mt-10">
<div class="contrib"><div class="num">1</div>

### How does v4.0.0 model trackside ETCS?

The classes, the 27 parameters the ETCS rule ties to the level, their code lists, and what v4.0.0 changed.

</div>
<div class="contrib"><div class="num">2</div>

### What does RINF hold today?

Levels, completeness and code values of every ETCS object in force, per infrastructure manager, with DB InfraGO in detail.

</div>
<div class="contrib"><div class="num">3</div>

### Can we generate ETCS test data?

Synthetic ETCS objects from ERA's own shapes and code lists, coherent with the level, checked against the v4.0.0 rule. A two-minute demo.

</div>
</div>

<div class="card mt-8">The measurements are queries against the public knowledge graph, kept in the repository with the slides: rerun them and every chart updates. Nothing here was edited by hand.</div>

<!--
[0:40 → 1:20]
Three questions. The model, the data, and test data.
One methodological point: every figure on these slides comes from a script that queries the live graph, and the charts read its output directly. If you rerun it next month, the slides update. That also means you can check anything I say.
-->

---

# Where the ETCS data lives

<div class="grid grid-cols-3 gap-4 mt-6">
<div class="layer owl">
<span class="pill owl">OWL · ontology</span>

### What things are

`era:ETCS`, the trackside equipment of one track; `era:RadioBlockCenter`; `era:VehicleType` on the vehicle side. <Num of="onto" p="checks.rcc.length" /> ETCS parameters feed the route compatibility check.

</div>
<div class="layer shacl">
<span class="pill shacl">SHACL · shapes</span>

### What a dataset must contain

One property shape per parameter, and one rule, `ETCSNon70ShapeSPARQLViolation`: an ETCS with level 1, 2 or 3 must state <Num of="onto" p="requiredByRule.length" /> parameters.

</div>
<div class="layer skos">
<span class="pill skos">SKOS · code lists</span>

### Which values are allowed

<Num of="onto" p="schemes.etcs-levels.size" /> levels, <Num of="onto" p="schemes.etcs-baselines.size" /> baselines, <Num of="onto" p="schemes.etcs-m-versions.size" /> M_versions, <Num of="onto" p="schemes.etcs-system-compatibilities.size" /> system compatibilities (ESC), <Num of="onto" p="schemes.transmitted-tcs.size" /> track conditions…

</div>
</div>

<div class="grid grid-cols-2 gap-4 mt-6">
<div class="tk">

**RINF knowledge graph** (`rinf-plus`): one named graph per infrastructure manager, the same data as the RINF database, queryable with SPARQL by anyone.

</div>
<div class="tk">

**In force today.** Some managers publish next year's data ahead (DB InfraGO's 2027 copy of its tracks). Every count here keeps only tracks whose validity covers <Num p="inForceOn" />.

</div>
</div>

<!--
[1:20 → 2:40]
For those less used to the semantic-web side: three layers.
The ontology says what things are: there is a class for the trackside ETCS of a track, a class for the RBC, and on the vehicle side the vehicle type.
The shapes say what a dataset must contain. For ETCS, beyond one shape per parameter, there is one rule that matters: if the level is 1, 2 or 3, twenty-seven parameters must be stated.
The code lists say which values are allowed: levels, baselines, M_versions, the 150 ETCS system compatibility codes.
And the data: the RINF graph, one named graph per infrastructure manager. One caution I'll keep throughout: DB InfraGO publishes next year's tracks ahead, so I always count what is in force today.
-->

---

# The model: one ETCS object per track

<EtcsModel />

<!--
[2:40 → 4:30]
This is the model as v4.0.0 states it.
A running track, or a common-characteristics subset of a section, points with era:etcs to one ETCS object. Since v3.1.8 the parameters sit on that object, not on the track: level, baseline, system compatibility, M_version; infill; packet 44, restrictions, train integrity, track conditions, level-crossing procedure, RBC reject reasons; and the thirteen national values of SUBSET-026.
Three of these are the very same properties as on the vehicle type: baseline, infill and system compatibility. That is the hinge for route compatibility: the RCC compares the same IRIs on both sides. The ones marked RCC feed the check.
Two things to notice on the right. The RBC is its own class, an infrastructure element with an id and a phone number, but no property links an ETCS to its RBC.
And in red: two parameters the ETCS rule requires of the ETCS object, the packet 44 function and the restrictions document, are track properties in the ontology. I'll come back to that: it decides whether anybody can pass the rule.
-->

---

# The parameters, as v4.0.0 states them

<div class="mt-2">
<ParamTable />
</div>

<div class="src mt-1">RINF index 1.1.1.3.2.x (sections of line); the same parameters are 1.2.1.1.1.x on tracks in operational points. “Due” is <code>era:legalDeadline</code>. ● = <code>era:usedInRCCCalculations</code>.</div>

<!--
[4:30 → 5:40]
The same parameters as a table, straight from the ontology: index, label, the property, its values, whether it feeds the RCC, its ERATV counterpart on the vehicle side, and when it was due.
Two generations are visible. The first, level to M_version, was due between 2019 and 2021. The second, from track conditions at .12 to the national values at .16 and the RBC at .17, was due twelve months after the Article 7 guide. v4.0.0 considers that period over: it turned these from warnings into violations.
-->

---

# What v4.0.0 changed for ETCS

<div class="grid grid-cols-2 gap-x-6 gap-y-3 mt-4">
<div class="finding minor"><b class="sev">ENFORCED</b>The grace period after the Article 7 guide is over: the ETCS parameters checked only as warnings are now <b>violations</b> (<code>ETCSShapeWarning</code>, <code>RbcIDFutureRequired</code> removed, their constraints moved to the violation shapes).</div>
<div class="finding minor"><b class="sev">SCOPE</b>The applicability rules now apply only where ETCS <b>level 1, 2 or 3</b> is installed: not to level 0, NTC, no ETCS, or an ETCS without a level. “Under construction” gets the same checks as warnings.</div>
<div class="finding minor"><b class="sev">TYPE</b><code>era:rbcID</code> changes from <code>xsd:string</code> to <code>xsd:integer</code>.</div>
<div class="finding minor"><b class="sev">VALUES</b>An ETCS may now list <b>several</b> transmitted track conditions. Four ESC codes added: ESC-ES-111, -112, -122, -132.</div>
</div>

<div class="card mt-6">Earlier (v3.1.8): the domain of 1.1.1.3.2.1–.16 moved from the track to <code>era:ETCS</code>. Two parameters the rule names, the packet 44 function and the restrictions document, did not move, and lost their RINF index.</div>

<div class="src mt-3">Source: CHANGELOG of the v4.0.0 tag (23 November 2026), entries for issues 941, 392, 524, 793.</div>

<!--
[5:40 → 6:40]
What v4.0.0 changed. Four things.
Enforcement: the grace period is over; what was a warning is now a violation.
Scope: the rules apply only where level 1, 2 or 3 is installed. That is good: a level 0 or NTC line is no longer asked for national values.
The RBC id becomes an integer.
And an ETCS may now list several track conditions; four Spanish system-compatibility codes were added.
The note at the bottom is the earlier move of the parameters onto the ETCS object, and the two that stayed behind on the track.
-->

---

# What RINF holds: every ETCS object in force

<div class="grid grid-cols-5 gap-6 mt-2">
<div class="col-span-3">
<LevelBars />
</div>
<div class="col-span-2 flex flex-col gap-3 mt-2">
<div class="hero"><div class="n"><Num p="summary.etcsInForce" /></div><div class="l">ETCS objects that in-force tracks point to</div></div>
<div class="hero"><div class="n"><Num p="summary.installed" /></div><div class="l">with level 1, 2 or 3: <Num p="summary.level1" /> L1, <Num p="summary.level2" /> L2, <Num p="summary.level3" /> L3</div></div>
<div class="card warn text-sm"><b><Num p="summary.retiredN" /></b> still say <b>“N”</b> with code 10, deprecated in v3.1 and gone from v4.0.0 — most in Spain, Romania, Hungary and Sweden.</div>
</div>
</div>

<!--
[6:40 → 7:50]
Now the data. About a hundred and thirty thousand ETCS objects hang off tracks in force.
Only twenty-seven thousand have level 1, 2 or 3: twenty-three thousand level 1, four thousand level 2, no level 3.
Most of the rest is a placeholder: an ETCS object saying the level is not applicable — that is how many managers state "no ETCS here".
Thirteen and a half thousand still use code 10, which meant "N", no ETCS, and was deprecated in v3.1. v4.0.0 removed it, so these values point to nothing.
And seventeen thousand have no level at all.
-->

---

# Per infrastructure manager

<ImTable :top="13" highlight="0080" />

<div class="src mt-2">ETCS objects that tracks in force point to, per dataset. “Read conditionally”: see the rule two slides on. A few objects are in two Swiss datasets, so rows do not add up to the totals.</div>

<!--
[7:50 → 9:00]
Per manager. SNCF Réseau and SBB carry the most ETCS objects; SBB alone has most of the installed level 1.
DB InfraGO, highlighted, has eighteen thousand ETCS objects in force, of which four hundred and forty-five are installed: sixty-five level 1, three hundred and eighty level 2. The other seventeen thousand declare the level not applicable.
The last column is the rule, read the most charitable way. Very few pass anywhere; I'll show why.
-->

---

# Completeness of the 27 required parameters

<div class="grid grid-cols-5 gap-5">
<div class="col-span-3">
<Completeness :height="14" />
</div>
<div class="col-span-2 flex flex-col gap-3 mt-6">
<div class="hero"><div class="n" style="color: var(--c-miss)"><Num p="summary.block12to16NothingPct" /> %</div><div class="l">of installed ETCS state nothing for 1.1.1.3.2.12 to .16: track conditions, level crossing procedure, RBC reject reasons, national values</div></div>
<div class="card text-sm">National values are published for <b><Num p="summary.nationalValuesPresent" /></b> installed ETCS objects and declared “not yet available” for <Num p="summary.nationalValuesNotYetAvailable" />.</div>
<div class="card warn text-sm">The restrictions document is present on <b><Num p="summary.restrictionsDocPresent" /></b>, the packet 44 function on <b><Num p="summary.packet44FunctionPresent" /></b>.</div>
</div>
</div>

<!--
[9:00 → 10:30]
Completeness of the twenty-seven, over all installed ETCS.
Blue is a value. Yellow, "not yet available", which the rule accepts. Grey, "not applicable", which it does not. Red, nothing at all.
The first generation is in good shape: baseline, infill, packet 44 and restrictions flags are nearly complete. System compatibility and M_version are mostly declared "not yet available".
The second generation, from track conditions to national values, is red: ninety-four percent state nothing. For an ETCS lab, the national values are the interesting part, and they are published for five hundred objects.
-->

---

# The ETCS rule against the data

<div class="grid grid-cols-5 gap-6 mt-4">
<div class="col-span-3">
<RuleReadings />
</div>
<div class="col-span-2 text-sm flex flex-col gap-3">
<div class="finding blocker"><b class="sev">MODEL</b>As written, the rule asks every installed ETCS for the <b>packet 44 function</b> and the <b>restrictions document</b>, even where its own yes/no says no.</div>
<div class="finding blocker"><b class="sev">MODEL</b>Both are <b>track</b> properties in v4.0.0: <code>rdfs:domain era:Track</code>, shapes on <code>era:Track</code>, no RINF index. Stating them on the ETCS object breaks the domain; stating them on the track does not satisfy the rule.</div>
<div class="card text-xs">So nothing can pass as written, whatever a manager publishes, except by declaring both “not yet available”.</div>
</div>
</div>

<!--
[10:30 → 12:00]
The rule against the data, four ways.
As written: zero of twenty-seven thousand. That zero is not only the data. The rule asks every installed ETCS for the packet 44 function and the restrictions document, even where the ETCS itself says "no packet 44" and "no restrictions".
Worse, the ontology puts both on the track: their domain is the track, their shapes target the track, and they have no RINF index. So a manager cannot satisfy the rule without breaking the model.
Read conditionally — ask for those only where the flag says yes — four hundred and seventeen pass. Accept "not applicable" as managers use it, thirteen hundred.
The gap from there to twenty-seven thousand is real data: the second-generation parameters.
-->

---

# Values: retired codes, and a check for the experts

<div class="grid grid-cols-5 gap-6 mt-2">
<div class="col-span-2 flex flex-col gap-3 text-sm">
<div class="finding major"><b class="sev">CODES</b><b><Num p="summary.retiredN" /></b> ETCS objects use level code <b>10 (“N”)</b> and <b><Num p="summary.retiredOldLevel3" /></b> code <b>40</b> (the old level 3). Both were deprecated in the v3.1 vocabulary; v4.0.0 dropped them, so the values resolve to nothing.</div>
<div class="finding major"><b class="sev">CODES</b>MÁV writes <b>“N”</b> for baseline (<Num p="summary.baselineN" />) and infill (<Num p="summary.infillN" />): not in any ERA code list.</div>
<div class="finding minor"><b class="sev">CHECK</b><b><Num p="summary.b2WithSystemVersion2" /></b> objects pair a Baseline 2 trackside with system version 2.x. Possible, or a typo? Your call.</div>
</div>
<div class="col-span-3">
<CrossTab />
</div>
</div>

<!--
[12:00 → 13:20]
Values. Thirteen and a half thousand still use the code for "N", and six the old code for level 3. v4.0.0 removed both from the vocabulary rather than keeping them deprecated, so a validator now sees values that point to nothing.
MÁV writes N for baseline and infill, which is not a code at all.
And a question for you, the experts. On the right, baseline against M_version for installed ETCS. Most combinations are what you'd expect: Baseline 3 R2 running system version 1.1 for Baseline 2 trains, for instance. Sixty-one objects pair a Baseline 2 trackside with system version 2.x. My understanding is that Baseline 2 predates system version 2; tell me if that's wrong.
-->

---

# The radio block centre

<div class="grid grid-cols-2 gap-6 mt-4">
<div class="flex flex-col gap-3">
<div class="hero"><div class="n"><Num p="summary.rbcs" /></div><div class="l">RBCs in all of RINF: SNCF Réseau and RFI</div></div>
<div class="finding major"><b class="sev">TYPE</b>All <Num p="summary.rbcIdsAsString" /> RBC ids are strings; v4.0.0 made <code>era:rbcID</code> an integer. Every RBC in RINF now fails its shape.</div>
</div>
<div class="flex flex-col gap-3">
<div class="finding major"><b class="sev">LINK</b>No property links an ETCS to its RBC. The data reaches the RBCs only through the generic <code>era:isPartOf</code>, from <Num p="summary.rbcReferrers" /> resources.</div>
<div class="card text-sm">In level 2 (<Num p="summary.level2" /> installed ETCS objects in RINF) the RBC issues the movement authorities. A direct link, e.g. <code>era:radioBlockCenter</code> from <code>era:ETCS</code>, would make RBC coverage queryable.</div>
</div>
</div>

<!--
[13:20 → 14:20]
The RBC. Ten in all of RINF, one French, nine Italian. Their ids are strings, and v4.0.0 made the id an integer, so all ten now fail.
More structurally: nothing in the model says which RBC serves which ETCS. The data uses the generic part-of. For four thousand level 2 objects, a direct link would let anyone ask "which level 2 tracks have no RBC published".
-->

---

# DB InfraGO in detail

<div class="grid grid-cols-5 gap-5">
<div class="col-span-2 flex flex-col gap-3 mt-2">
<div class="hero"><div class="n"><Num p="summary.de.etcs" /></div><div class="l">ETCS objects on DB InfraGO tracks in force</div></div>
<div class="hero"><div class="n"><Num p="summary.de.installed" /></div><div class="l">installed: <Num p="summary.de.level1" /> level 1, <Num p="summary.de.level2" /> level 2</div></div>
<div class="card text-sm"><b><Num p="summary.de.levelNotApplicable" /></b> ETCS objects declare the level not applicable: a German track without ETCS still gets an ETCS object, saying so.</div>
<div class="card warn text-sm">DB InfraGO also publishes its 2027 tracks now, valid from 1 January 2027. Counted without a date, Germany doubles.</div>
</div>
<div class="col-span-3">
<div class="text-sm muted mb-1">The 27 parameters on DB InfraGO's installed ETCS</div>
<Completeness dataset="0080" :height="13" />
</div>
</div>

<!--
[14:20 → 15:40]
DB InfraGO, in detail, since Germany is your network.
Eighteen thousand ETCS objects on tracks in force, four hundred and forty-five installed: sixty-five level 1 and three hundred and eighty level 2.
Every other German track gets an ETCS object saying "not applicable" — a clean way to say "no ETCS", by the way.
On the right, the same completeness chart for those four hundred and forty-five. The first generation is complete. The second is largely "not yet available" or empty, and none passes even the conditional reading.
A practical warning if you query this yourselves: DB InfraGO publishes its 2027 tracks already. Without a date filter you count Germany twice.
-->

---
layout: center
---

# Synthetic ETCS data, from the same rules

<div class="grid grid-cols-3 gap-4 mt-6 text-left" style="max-width: 900px">
<div class="tk"><b>From ERA's shapes.</b> RDFGraphGen reads the RINF shapes in your browser and draws every ETCS parameter within its constraints: ranges for national values, real codes from the ERA code lists.</div>
<div class="tk"><b>Coherent with the level.</b> The v4.0.0 applicability rules are applied after generation: a level 0 or NTC ETCS carries no baseline or national values; a dependant appears only where its yes/no says yes.</div>
<div class="tk"><b>Checked against v4.0.0.</b> The Checks tab runs the shapes and the ETCS rule, as written and read conditionally, on what was generated. Same seed, same data.</div>
</div>

<div class="mt-6 text-sm muted">Clearly synthetic: its own IRI base, invented identifiers. Never mixed with RINF.</div>

<!--
[15:40 → 16:30]
Third question: test data.
ERA's synthetic-data page generates RINF data from ERA's own shapes, in the browser. For ETCS that means all the parameters, within their constraints, with real codes.
For this talk I taught it the ETCS rules: after generation, the applicability rules are applied, so the data is coherent with the level. And the Checks tab runs the v4.0.0 rule on what was generated.
Let me show you.
-->

---
hideLogo: true
---

# Demo: twelve ETCS objects for Germany

<video src="/assets/etcs-synthetic-demo.webm" controls preload="metadata" class="mx-auto block" style="max-height: 360px"></video>

<div class="src mt-1">Recorded from <a href="https://gatemezing.github.io/onto-dissemination/synthetic.html#c=ETCS&n=12&cc=DEU&seed=42&preset=core">synthetic.html#c=ETCS&n=12&cc=DEU&seed=42&preset=core</a> — open it to run the same generation live.</div>

<!--
[16:30 → 18:30]
(Play the two-minute recording; or open the link live if the network allows.)
Points to make while it runs:
- the property list: each parameter with its RINF index and where its values come from;
- generation is instant, and the seed makes it reproducible;
- the Turtle: a level 2 ETCS with baseline, M_version, system compatibility and national values;
- the Checks tab: the shapes pass; the ETCS rule, as written, fails even on complete data — for the two track properties; read conditionally, the coherent objects pass.
-->

---

# What we propose

<div class="grid grid-cols-3 gap-4 mt-6">
<div class="contrib"><div class="num">1</div>

### Ontology and shapes · ERA

- Ask for the packet 44 function and the restrictions document **only where their flag says yes**, and on the object the ontology puts them on.
- Link an ETCS to its RBC directly.
- Keep retired codes as **deprecated** concepts with their replacement, not deleted.

</div>
<div class="contrib"><div class="num">2</div>

### Data · infrastructure managers

- Publish 1.1.1.3.2.12–.17, or declare them “not yet available” — now a violation, not a warning.
- Replace “N” (code 10) by a declared “not applicable”.
- RBC ids as integers.

</div>
<div class="contrib"><div class="num">3</div>

### Together · EBA and the ETCS Laboratory

- These queries as a recurring check of German ETCS data, per line.
- Synthetic ETCS data for tools and test campaigns.
- Your review of the baseline × M_version combinations.

</div>
</div>

<!--
[18:30 → 20:00]
Three sets of proposals.
For us, the Agency: fix the rule — ask for the dependants only where the flag says yes, and on the right object; link ETCS to RBC; keep retired codes as deprecated rather than deleting them.
For the managers: the second-generation parameters are now violations. Publish them, or at least declare them not yet available. Replace "N". Integers for RBC ids.
And with you: these queries can run per line, as a recurring check on German ETCS data; the synthetic data is there for your tools; and I'd value your review of the baseline and M_version combinations.
-->

---

# Reproduce every figure

<div class="grid grid-cols-2 gap-6 mt-4">
<div>

```bash
# RINF, in force today (two minutes against rinf-plus)
python3 etcs-review/scripts/measure_rinf_etcs.py

# the ETCS part of ERA Ontology v4.0.0 (from the GitLab tag)
python3 etcs-review/scripts/extract_ontology_etcs.py

# the slides, which read both JSON files
cd etcs-review && npm ci && npx slidev slides.md
```

</div>
<div class="text-sm flex flex-col gap-3">
<div class="card">Every SPARQL query is saved with its result in <code>data/rinf-etcs-quality.json</code>, ready to paste into the GraphDB workbench.</div>
<div class="card">Synthetic ETCS: <code>gatemezing.github.io/onto-dissemination/synthetic.html</code>, class <code>ETCS</code>.</div>
<div class="card">The slides: <code>gatemezing.github.io/onto-dissemination/etcs-review/</code></div>
</div>
</div>

<!--
[20:00 → 20:30]
Everything is reproducible: two scripts and the slides. Each query is stored with its result, so you can paste it in the GraphDB workbench and see the rows behind any bar.
-->

---
layout: center
class: text-center
---

# Thank you

<div class="mt-6 text-lg">Questions, and corrections from the people who build ETCS, are very welcome.</div>

<div class="mt-8 muted text-sm">Ghislain Atemezing · European Union Agency for Railways · ERA Ontology and Knowledge Graph</div>

<!--
[20:30 →]
Thank you. I'm especially interested in corrections from people who build ETCS — on the combinations, on how national values should be published, and on what you would query first.
-->
