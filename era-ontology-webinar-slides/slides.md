---
theme: default
title: "Don’t miss the ontology train!"
info: "Five-minute opening for the European Union Agency for Railways webinar, 3 December 2026."
favicon: /assets/era-ontology-logo-white.png
canvasWidth: 980
aspectRatio: 16/9
fonts:
  provider: none
transition: slide-left
routerMode: hash
drawings:
  persist: false
layout: cover
class: era-cover
---

<div class="era-cover-panel">
  <img src="/assets/era-ontology-logo-blue.png" class="cover-logo" alt="ERA Ontology · Interoperable by Design" />

# Don’t miss the<br>ontology train!

  <p class="cover-subtitle">A shared language for European rail data</p>
  <p class="cover-event">ERA webinar · 3 December 2026</p>
</div>

<div class="cover-art"><CoverArt /></div>

<!--
**0:00–0:45**

Welcome to the European Union Agency for Railways webinar. Imagine a train preparing to cross a border. Before it leaves, someone needs to answer a simple question. Can this train run on that route?

The train may cross into another network. Its data has to cross between organisations and IT systems as well. Those systems need to agree on what the data means. That’s why we’re building the ERA Ontology, a shared language that people and software can use to describe the railway.

[ERA webinar](https://www.era.europa.eu/content/era-webinar-dont-miss-ontology-train)
-->

---
class: era-content
---

# Three carriages, one shared language

<p class="slide-intro">One parameter we’ll need at the border is <strong>nominal track gauge</strong>.</p>

<div class="carriages">
  <section class="carriage owl">
    <span class="standard">OWL</span>
    <h2>Definitions</h2>
    <p>Defines nominal track gauge and how it relates to a track or vehicle type.</p>
  </section>
  <section class="carriage skos">
    <span class="standard">SKOS</span>
    <h2>Code lists</h2>
    <p>Gives agreed gauge values such as <strong>1,435&nbsp;mm</strong> a standard code.</p>
  </section>
  <section class="carriage shacl">
    <span class="standard">SHACL</span>
    <h2>Validation rules</h2>
    <p>Checks that a track record uses a value from the right gauge list.</p>
  </section>
</div>

<p class="takeaway">The <strong>ERA Knowledge Graph</strong> connects real railway records using this shared language.</p>

<!--
**0:45–1:55**

Picture the ontology as a train with three carriages. We can see what each one carries by looking at a single parameter, nominal track gauge. That’s the distance between the rails, expressed in millimetres.

The first carriage, OWL, carries the definitions. It tells software what the gauge property means and which things we use it to describe, such as tracks and vehicle types. SKOS carries the code lists. One thousand four hundred and thirty-five millimetres has a defined entry that systems can refer to. SHACL carries the checks. When a track record has a gauge value, a validation rule can check that the record refers to an entry in the right list.

The Knowledge Graph is where you can query real railway records connected using these definitions.

[ERA Ontology](https://rinf.data.era.europa.eu/era-vocabulary/) · [RINF Application Guide](https://rinf.data.era.europa.eu/era-vocabulary/rinf-appGuide/) · [ERA Knowledge Graph](https://www.era.europa.eu/domains/registers/era-knowledge-graph)
-->

---
class: era-content
---

# Can this train run on this route?

<p class="slide-intro">At the border, compare the vehicle’s gauge with the gauge on each section.<br><span class="example-label">Illustrative gauge check</span></p>

<div class="gauge-check">
  <div class="gauge vehicle">
    <h2>Vehicle type</h2>
    <div class="reading">1,435 <small>mm</small></div>
    <p>Vehicle specification</p>
  </div>
  <div class="gauge">
    <h2>Before the border</h2>
    <div class="reading">1,435 <small>mm</small></div>
    <p>Gauge matches</p>
  </div>
  <div class="gauge mismatch">
    <h2>After the border</h2>
    <div class="reading">1,668 <small>mm</small></div>
    <p>Gauge mismatch</p>
  </div>
</div>

<p class="takeaway">Shared definitions let software compare data from different registers and networks.</p>

<!--
**1:55–3:00**

Back to our train. Suppose its vehicle type is configured for standard gauge, one thousand four hundred and thirty-five millimetres. In this example, the first section has that gauge. The section beyond the border is wider, at one thousand six hundred and sixty-eight millimetres.

The vehicle specification and infrastructure records come from different organisations. Even if their displays use different labels or languages, software can compare the defined gauge values and flag the second section. A railway team can then investigate before planning the journey.

Gauge is one part of a route compatibility check. The same approach helps teams work with other characteristics, like electrification and signalling, and reuse the data in other tools.

[ERA Route Compatibility Check](https://www.era.europa.eu/cs/node/553) · [ERA Knowledge Graph use cases](https://www.era.europa.eu/domains/registers/era-knowledge-graph)
-->

---
class: era-content
---

# Where ERA is using the ontology

<dl class="adoption">
  <div>
    <dt><span>Live</span> Infrastructure data</dt>
    <dd>The Register of Infrastructure (RINF) powers graph search, maps and route compatibility tools.</dd>
  </div>
  <div>
    <dt><span>Migration under way</span> More registers</dt>
    <dd>Vehicle records (EVR), authorised vehicle types (ERATV) and safety and interoperability documents (ERADIS).</dd>
  </div>
  <div>
    <dt><span>Common data model</span> Telematics TSI</dt>
    <dd>Passenger and freight data exchange, including operational messages such as train running reports.</dd>
  </div>
</dl>

<!--
**3:00–4:20**

Where has the Agency put this to work? Start with the Register of Infrastructure, or RINF. It’s the primary live source for the Knowledge Graph. Its data can be queried and reused in search tools, maps and use cases such as route compatibility. Organisation codes are also available in the graph.

We’re extending graph coverage to other registers. The European Vehicle Register, the register of authorised vehicle types, and the database for interoperability and safety documents are at the migration stage. The registers continue to be the authoritative sources for their data.

The Telematics Technical Specification for Interoperability takes this work into passenger and freight data exchange. For example, when a train running report is exchanged, the organisations need a common way to describe the train and the location being reported. The November release, version four, includes Telematics and NeTEx modules, expanding what the shared model can describe.

[ERA Knowledge Graph coverage roadmap](https://www.era.europa.eu/domains/registers/era-knowledge-graph) · [ERA Telematics TSI Q&A](https://www.era.europa.eu/understanding-new-telematics-tsi) · [ERA Ontology v4.0.0](https://rinf.data.era.europa.eu/era-vocabulary/) · [Telematics Application Guide](https://rinf.data.era.europa.eu/era-vocabulary/telematics-appGuide/)
-->

---
layout: section
class: era-section
---

# Next stops on today’s journey

<NextStops />

<p class="handover">What rail data would you like to be able to reuse?</p>

<!--
**4:20–5:00**

That brings us to today’s next stops. We’ll talk about how the ontology is governed, what’s on the roadmap and what it takes to put it to work. We’ll hear perspectives from ERA, Europe’s Rail and the European Commission, and we’ll have time for discussion.

As you listen, think of a piece of rail data you’d like to reuse across systems or borders. What would those systems need to agree on? With that question in mind, let’s get under way.

[ERA webinar scope and participants](https://www.era.europa.eu/content/era-webinar-dont-miss-ontology-train)
-->
