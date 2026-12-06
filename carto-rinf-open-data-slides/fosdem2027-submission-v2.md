# FOSDEM 2027 submission · Railways and Open Transport devroom

Submit at <https://fosdem.org/submit>, track **Railways and Open Transport**, by **27 November 2026, 23:59 Brussels time**. Selected talks are announced on 7 December; the devroom runs on the morning of Saturday 30 January 2027, on site only.

## Title

**Open source on Europe's railways: build with ERA's ontology and knowledge graph**

## Abstract

What does open source look like when the problem is not another web framework, but making railway data from many organisations work together across borders? The European Union Agency for Railways (ERA) is building a public, queryable knowledge graph from railway registers, and publishing the semantic building blocks behind it: the ERA Ontology, shared SKOS vocabularies, SHACL validation shapes, transformation mappings and developer tools.

In this talk, we will follow one real path from regulatory data to a usable application. We will inspect the ERA Ontology and its versioned public repository, see how an XSD-to-RDF tool can generate OWL, SHACL and SKOS, and run a SPARQL query against live RINF infrastructure data. Then we will look at Carto RINF: an MIT-licensed community application, built over a weekend with vibe coding by adapting public RINF data into an interactive map of stations, lines and infrastructure characteristics. You will leave with a practical map of the repositories, a first query to adapt, and a clearer sense of where an open-source contribution can help: semantics, validation, mappings, documentation or applications.

The interesting part is the boundary work: public data is not automatically openly licensed software, a public repository is not automatically a fully open-source project, and a European graph is only as useful as its identifiers, provenance and data quality. We will show what ERA has opened, what is still evolving across registers, and concrete ways the FOSDEM community can build on it.

## Description

### Why this may interest FOSDEM attendees

ERA's work is a practical open-source and open-data case study at an unusual scale. It brings together public-sector stewardship, regulated infrastructure, knowledge representation and software reuse. The talk is for developers and data practitioners who want to see what it takes to make independently managed datasets queryable as one system—and where community tools and review can improve the result.

### What you will see and learn

- **A living public-sector stack.** The ERA Knowledge Graph turns register information into RDF using a shared ontology, controlled vocabularies and SHACL quality rules. RINF, the European Register of Infrastructure, is the live primary graph today. Other registers are at different stages of readiness or migration, so we will be explicit about what is live and what is still in progress.
- **Real source artefacts, not just a project overview.** We will walk through the public ERA Ontology repository: versioned ontology releases, governance material, SKOS concept schemes, SHACL shapes, examples and SPARQL queries. The current ERA Ontology release is v4.0.0 (23 November 2026), distributed under EUPL 1.2.
- **A reusable conversion tool.** ERA's `xsd2rdf` project is published under EUPL 1.2. It converts XML Schema into OWL, SHACL and SKOS, illustrating how a familiar standards artefact can feed a semantic data pipeline.
- **A weekend vibe-coding case study.** Carto RINF was built over a weekend by adapting public RINF data into an interactive map. We will show how vibe coding helped get from a question about railway infrastructure to a working prototype, and where understanding the ontology, identifiers and data quality still mattered. Carto RINF is an MIT-licensed community project, not an ERA product; it is a concrete example of what an independent developer can build on the graph.
- **Where the edges show.** We will discuss uneven source data, changing ontology versions, duplicate or missing links, provenance, validation, and the distinction between being able to access data and having a clear licence to reuse it. We will also distinguish code and semantic artefacts with a stated licence from repositories that are public primarily for inspection or transparency.
- **How to contribute usefully.** ERA's public GitLab projects provide a place to inspect releases and raise technical feedback. Possible contributions include ontology and vocabulary proposals, SHACL rules, mapping fixes, query examples, documentation and applications. We will show the relevant project entry points and how to frame an actionable issue.

### Why attend

If you work with open data, RDF, linked data, SHACL, SPARQL, public infrastructure, vibe coding or interoperability, this is a chance to see a real operational graph rather than a toy dataset—and how quickly it can become the basis of a useful prototype. You will get a short route from source schema to graph query to user-facing map, plus an honest account of the governance and licensing questions that determine whether public-sector assets are genuinely reusable.

### Links and material

- ERA Knowledge Graph overview: <https://www.era.europa.eu/domains/registers/era-knowledge-graph>
- ERA public GitLab group: <https://gitlab.com/era-europa-eu/public>
- ERA Ontology repository: <https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology>
- `xsd2rdf` converter (EUPL 1.2): <https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/xsd2rdf>
- ERA KG mappings: <https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-kg-mappings>
- Public RINF SPARQL service: <https://graph.data.era.europa.eu/repositories/rinf-plus>
- Carto RINF (MIT, weekend vibe-coding experiment and community application): <https://github.com/gatemezing/SemanticsCartoTchoo>

## Notes for the organisers

20 minutes including Q&A: about 15 minutes of presentation and 5 minutes of questions. Presented on site. No live demo dependency: slides will include a recorded query and screenshots, with repository and query links for attendees to try afterward.

## Speaker biography

Ghislain Atemezing is a Project Officer in the ICT & Operational Data Systems Unit of the European Union Agency for Railways (ERA), where since 2023 he has worked on the ERA Knowledge Graph and semantic resources for railway data. Before ERA he was Research & Development Director at Mondeca. He holds a PhD in Computer Science from Télécom Paris (2015) on publishing and consuming geospatial and government data on the Semantic Web. He has maintained Linked Open Vocabularies (LOV) since 2012, co-edited the W3C note “Best Practices for Publishing Linked Data”, and chaired the 2nd Rail Data Forum in 2025.

Homepage: <https://perso.linkedvocabs.org/>
