---
theme: default
title: "ERA Ontology: one shared language for European rail data"
info: |
  ERA Ontology webinar introduction, 3 December 2026: an introduction for everyone shaping, using or benefiting from
  railway information. The same deck as ERA_Ontology_Webinar_Introduction.pptx (downloadable next to these slides).
author: European Union Agency for Railways
colorSchema: light
fonts:
  sans: Source Sans 3
  mono: Menlo
  provider: none
favicon: /favicon.svg
routerMode: hash
transition: slide-left
mdc: true
drawings:
  persist: false
layout: cover
class: era-cover
---

<img src="/assets/era-ontology-logo-blue.png" class="cover-logo" alt="ERA Ontology · Interoperable by Design" />
<h1 class="cover-title">ERA Ontology</h1>
<p class="cover-sub">One shared language for European rail data</p>
<p class="cover-aud">An introduction for everyone shaping, using or benefiting from railway information.</p>
<p class="cover-event">ERA webinar · 3 December 2026</p>
<Journey class="abs" style="left: 44px; top: 451px" />
<img src="/assets/photo1.jpg" class="cover-photo" alt="A border stone bearing the EU flag beside the track, a high-speed train approaching, and icons of railway assets linked across a map of Europe" />

<!--
[Sources]
- Based on RINF-ERA Ontology-ERAWorkshop2026 and Webinar Ontology-draft-2026.
- Visual in this file was generated with Microsoft Copilot; in this version the Swiss flags on the border stone and on the castle tower were retouched out, leaving the EU flag.
[/Sources]
-->

---
class: wb
---

# The problem is not a lack of data

<p class="lead">It is that the same railway reality is described differently.</p>

<div class="abs flex flex-col" style="top: 136px; left: 44px; width: 463px; height: 349px">
  <div class="row k-blue"><div class="disc"><ph-translate-bold /></div><div><h3>Different words</h3><p>A “station”, “operational point” or local code can describe related things, but systems cannot safely assume equivalence.</p></div></div>
  <div class="row k-teal" style="margin-top: 18px"><div class="disc"><ph-table-bold /></div><div><h3>Different structures</h3><p>Registers, spreadsheets and applications organise information for different purposes.</p></div></div>
  <div class="row k-green" style="margin-top: 18px"><div class="disc"><ph-globe-hemisphere-west-bold /></div><div><h3>Different borders</h3><p>Journeys cross organisations and countries, while data often remains in separate silos.</p></div></div>
  <div class="callout warn" style="margin-top: auto; height: 73px"><ph-warning-fill />Result: each new use case risks becoming another costly integration project.</div>
</div>
<img src="/assets/photo2.jpg" class="abs photo" style="top: 136px; left: 540px; width: 396px; height: 349px" alt="Railway staff from several countries, each with their own spreadsheets and databases, around a map of connected European rail data" />

<!--
[Sources]
- Synthesised from RINF-ERA Ontology-ERAWorkshop2026 and ERA ontology presentation material.
- Visual in this file was generated with Microsoft Copilot.
[/Sources]
-->

---
class: wb
---

# What the ERA Ontology does

<p class="lead">It gives rail data a common meaning, identity and quality framework.</p>

<img src="/assets/photo3.jpg" class="abs photo" style="top: 136px; left: 44px; width: 397px; height: 265px" alt="A glowing network linking stations, trains, legal documents, organisations and a map of Europe" />
<div class="abs flex flex-col" style="top: 136px; left: 478px; width: 458px; gap: 22px">
  <div class="row k-blue"><div class="disc">1</div><div><h3>Names things consistently</h3><p>Shared concepts and persistent identifiers let everyone point to the same railway object.</p></div></div>
  <div class="row k-teal"><div class="disc">2</div><div><h3>Connects information</h3><p>Infrastructure, vehicles, organisations and legal references can be linked across registers.</p></div></div>
  <div class="row k-green"><div class="disc">3</div><div><h3>Checks quality</h3><p>Published rules help detect missing, inconsistent or invalid data before reuse.</p></div></div>
</div>
<div class="abs train" style="top: 423px; left: 44px; right: 44px" role="img" aria-label="OWL defines meaning, SKOS aligns code lists, SHACL checks conformance">
  <div class="carriage k-blue"><b>OWL</b> defines meaning</div><div class="coupler" />
  <div class="carriage k-green"><b>SKOS</b> aligns code lists</div><div class="coupler" />
  <div class="carriage k-terra"><b>SHACL</b> checks conformance</div>
</div>

<!--
[Sources]
- OWL, SKOS and SHACL roles based on RINF-ERA Ontology-EASA2026.
- Visual in this file was generated with Microsoft Copilot.
[/Sources]
-->

---
class: wb era-blue
---

# ERA Ontology identity card

<p class="lead">A governed, open and reusable semantic asset for the European railway system.</p>

<div class="abs idcard" style="top: 131px; left: 44px; right: 44px; height: 362px">
  <img src="/assets/photo6.jpg" class="abs photo" style="top: 20px; left: 22px; width: 268px; height: 265px" alt="A certified document with the EU flag, linked to icons of trains, tracks, organisations and data layers" />
  <div class="abs" style="top: 20px; left: 320px; width: 350px">
    <div class="lbl issuer">European Union Agency for Railways</div>
    <div class="lbl" style="margin-top: 16px">What it is</div>
    <div class="val">Human and machine-readable definitions, relations and quality rules for rail data.</div>
    <div class="lbl" style="margin-top: 14px">Owner</div>
    <div class="val">European Union Agency for Railways (ERA).</div>
    <div class="lbl" style="margin-top: 14px">Legal anchor</div>
    <div class="val">Article 4(8) of Directive (EU) 2016/797; ERA vocabulary is used for RINF infrastructure data.</div>
  </div>
  <div class="abs" style="top: 50px; left: 688px; width: 184px">
    <div class="lbl">Current release</div>
    <div class="release">4.0.0</div>
    <div class="val" style="color: var(--muted); font-size: 14px">Issued 23 November 2026</div>
    <div class="lbl" style="margin-top: 18px">Open foundations</div>
    <div class="pills"><span class="k-purple">RDF</span><span class="k-blue">OWL</span><span class="k-green">SKOS</span><span class="k-terra">SHACL</span></div>
    <div class="val" style="color: var(--muted); font-size: 12px; margin-top: 8px">EUPL v1.2 · reuses DCAT-AP and Core Vocabularies</div>
  </div>
  <div class="abs mrz" style="left: 22px; right: 22px; bottom: 18px"><span class="lbl">Main ontology namespace</span><a href="http://data.europa.eu/949/" target="_blank">http://data.europa.eu/949/</a></div>
</div>

<!--
[Sources]
- Identity card adapted from Slides-links-GraphwiseSubmit2026 and RINF-ERA Ontology-EASA2026.
- Release information from ERA Ontology Version 4.0.0 documentation, issued 23 November 2026.
- Visual in this file was generated with Microsoft Copilot.
[/Sources]
-->

---
class: wb
---

# Why it matters beyond technology

<p class="lead">A shared vocabulary improves decisions, services and accountability.</p>

<div class="abs grid grid-cols-2" style="top: 132px; left: 44px; width: 588px; gap: 18px 22px">
  <div class="card k-blue"><div class="disc"><ph-train-fill /></div><h3>For railway organisations</h3><p>Less repeated mapping, clearer requirements and reusable data across projects.</p></div>
  <div class="card k-teal"><div class="disc"><ph-bank-fill /></div><h3>For public authorities</h3><p>Traceable links between legal requirements, definitions and published information.</p></div>
  <div class="card k-green"><div class="disc"><ph-laptop-bold /></div><h3>For service builders</h3><p>A reliable basis for route compatibility, route books, analytics and digital services.</p></div>
  <div class="card k-purple"><div class="disc"><ph-users-three-fill /></div><h3>For passengers and freight</h3><p>More consistent information across borders and organisations.</p></div>
</div>
<div class="abs flex flex-col" style="top: 132px; left: 662px; width: 274px; gap: 15px">
  <img src="/assets/photo4.jpg" class="photo" style="width: 274px; height: 184px" alt="Passengers on a station platform and a control room team reading a map of connected railway data" />
  <div class="goal"><ph-quotes-fill />The goal is not to make everyone an ontology expert. It is to exchange data with less ambiguity.</div>
</div>

<!--
[Sources]
- Benefits synthesised from ERA ontology presentation material and Webinar Ontology draft.
- Visual in this file was generated with Microsoft Copilot.
[/Sources]
-->

---
class: wb
---

# Governance, identifiers and reference links

<p class="lead">Changes move from documented needs to expert alignment, approval and publication.</p>

<div class="abs process" style="top: 141px; left: 44px; right: 44px">
  <div class="step k-blue"><div class="disc"><ph-lightbulb-fill /></div><b>1. Propose</b><span>GitLab work item or verified business need</span></div>
  <div class="step k-blue"><div class="disc"><ph-code-bold /></div><b>2. Develop</b><span>Ontology Team prepares the change and tests</span></div>
  <div class="step k-teal"><div class="disc"><ph-handshake-fill /></div><b>3. Align</b><span>Control Group and relevant WGs seek consensus</span></div>
  <div class="step k-teal"><div class="disc"><ph-stamp-fill /></div><b>4. Approve</b><span>CCM Ontology Board reviews release gates</span></div>
  <div class="step k-green"><div class="disc"><ph-rocket-launch-fill /></div><b>5. Publish</b><span>Versioned ontology, documentation and shapes</span></div>
</div>
<div class="abs panel" style="top: 312px; left: 44px; width: 485px; height: 176px">
  <h3><ph-fingerprint-bold />Persistent identifiers</h3>
  <div class="iri k-blue"><small><b class="fg">Regulated core</b> · core terms and rail resources</small><code>http://data.europa.eu/949/</code></div>
  <div class="iri k-purple"><small><b class="fg">Non-regulated extensions</b> · extension pattern</small><code>http://data.europa.eu/dy6/def/{prefix}/</code></div>
  <div class="iri k-purple"><small><b class="fg">Non-regulated extensions</b> · SKOS concept pattern</small><code>http://data.europa.eu/dy6/id/concepts/{concept}</code></div>
</div>
<div class="abs panel" style="top: 312px; left: 551px; width: 385px; height: 176px">
  <h3>Reference links</h3>
  <div class="links">
    <a href="https://rinf.data.era.europa.eu/era-vocabulary/" target="_blank"><ph-book-open-fill />Documentation</a>
    <a href="https://graph.data.era.europa.eu" target="_blank"><ph-graph-bold />Knowledge graph</a>
    <a href="https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/" target="_blank"><ph-git-branch-bold />GitLab</a>
    <a href="https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items" target="_blank"><ph-list-checks-bold />Work items</a>
  </div>
</div>

<!--
[Sources]
- Governance process based on RINF-ERA Ontology-EASA2026 slides 21–22.
- IRI patterns and reference links based on RINF-ERA Ontology-EASA2026 slides 24 and 28 and Slides-links-GraphwiseSubmit2026.
[/Sources]
-->

---
class: wb
---

# How to engage after this webinar

<p class="lead">Start with a business question, not with an ontology tool.</p>

<img src="/assets/photo5.jpg" class="abs photo" style="top: 132px; left: 44px; width: 412px; height: 274px" alt="Webinar participants around a shared screen showing a European rail map, with books and laptops of linked data" />
<div class="abs callout ask" style="top: 423px; left: 44px; width: 412px; height: 62px"><ph-question-fill />Where would shared meaning remove friction in your work?</div>
<div class="abs stops" style="top: 125px; left: 497px; width: 439px">
  <div class="stop k-blue"><div class="disc">1</div><b>Explore</b><span>Browse the vocabulary and application guides.</span></div>
  <div class="stop k-blue"><div class="disc">2</div><b>Test</b><span>Try an existing query against the knowledge graph.</span></div>
  <div class="stop k-teal"><div class="disc">3</div><b>Map</b><span>Match your data to ERA concepts and identifiers.</span></div>
  <div class="stop k-teal"><div class="disc">4</div><b>Validate</b><span>Use published quality rules early in your pipeline.</span></div>
  <div class="stop k-green"><div class="disc">5</div><b>Contribute</b><span>Raise gaps through the public governance process.</span></div>
</div>

<!--
[Sources]
- Engagement sequence adapted from ERA ontology presentation material.
- Visual in this file was generated with Microsoft Copilot.
[/Sources]
-->

---
layout: cover
class: era-close era-blue
---

<img src="/assets/era-ontology-logo-blue.png" class="cover-logo" alt="ERA Ontology · Interoperable by Design" />
<h1 class="cover-title">Thank you</h1>
<p class="cover-sub">Questions and discussion</p>
<p class="abs" style="left: 44px; top: 298px; width: 434px; font-size: 18px; line-height: 1.3; font-weight: 700; color: var(--yellow)">Where would shared meaning remove friction in your work?</p>
<div class="abs explore" style="left: 537px; top: 70px; width: 399px">
  <h3>Keep exploring</h3>
  <div class="onward k-blue"><div class="disc"><ph-book-open-fill /></div><div><a href="https://rinf.data.era.europa.eu/era-vocabulary/" target="_blank">Documentation</a><p>Browse the vocabulary and application guides.</p></div></div>
  <div class="onward k-blue"><div class="disc"><ph-graph-bold /></div><div><a href="https://graph.data.era.europa.eu" target="_blank">Knowledge graph</a><p>Try an existing query against the knowledge graph.</p></div></div>
  <div class="onward k-teal"><div class="disc"><ph-git-branch-bold /></div><div><a href="https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/" target="_blank">GitLab</a><p>Versioned ontology, documentation and shapes.</p></div></div>
  <div class="onward k-green"><div class="disc"><ph-list-checks-bold /></div><div><a href="https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items" target="_blank">Work items</a><p>Raise gaps through the public governance process.</p></div></div>
</div>
<Journey class="abs" style="left: 44px; top: 451px" :width="892" :spacing="250" reached terminus />

<!--
[Sources]
- Closing question from "How to engage after this webinar"; reference links as on "Governance, identifiers and reference links".
[/Sources]
-->
