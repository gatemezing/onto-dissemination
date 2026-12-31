# An ERA MCP server for the knowledge graph and the ontology

**Proposal.** Give AI assistants an ERA-specific MCP server. This is a small, read-only service that works with
Claude, VS Code, Copilot or any other MCP client. Its tools answer railway questions the way ERA's own tools do:
in force on a date, one row per real-world thing, with the gaps reported and the SPARQL shown. Without it, a model
writes raw SPARQL against a graph whose traps give wrong answers without an error.

The server builds on what ERA already runs. GraphDB 11.5.1 on PROD and UAT has its own MCP server, open to
anonymous clients. It is measured here on 16 December 2026.

Nothing in this folder is published or run by ERA. The package name, tool names and hosting below are proposals.

| | |
|---|---|
| What exists | [GraphDB's MCP server on ERA's endpoints](#what-exists-today) |
| Why it is not enough | [The traps a generic SPARQL tool walks into](#why-a-generic-sparql-tool-is-not-enough) |
| The proposal | [Two layers](#the-proposal-two-layers), [features](#features), [design rules](#design-rules) |
| Setup | [Stack, layout, configuration, clients, hosting](#setup) |
| Plan | [Testing and evaluation](#testing-and-evaluation), [phases](#phases), [next tasks](#next-tasks), [what ERA IT would change](#what-era-it-would-change-on-graphdbs-mcp-server), [risks](#risks), [decisions](#decisions), [open decisions](#open-decisions) |
| Evidence | [evidence/probe_native_mcp.py](evidence/probe_native_mcp.py) writes [evidence/native_mcp.json](evidence/native_mcp.json), and [evidence/probe_search_indexes.py](evidence/probe_search_indexes.py) writes [evidence/search_indexes.json](evidence/search_indexes.json) (standard library only, anonymous reads, contact addresses never written) |
| The server | [Running it](#running-it): phase 1 started on 22 December 2026, in [src/era_mcp/](src/era_mcp/) |

## Running it

**Status, 29 December 2026:** phase 1 is mostly built ([what is done and what is next](#phases)). The server runs
locally over stdio, or as a container over Streamable HTTP, with 12 tools, 4 resources and 3 resource templates,
and 2 prompts. It calls ERA's SPARQL endpoints directly, on PROD, UAT, TST and dev. 204 unit tests and the 9
checks of the evaluation files pass. On 29 December 2026, 30 of the 31 live contract tests passed; the one that
calls EVR-KG was not run by hand. A
nightly workflow runs all of them once this is on `main`. On every pull request and push to `main` that touches
`era-mcp/`, CI ([`.github/workflows/era-mcp-ci.yml`](../.github/workflows/era-mcp-ci.yml)) runs the unit tests and
the evaluation-file checks on Python 3.11 and 3.13, and builds and starts the container.

| Tool | Reads | Does |
|---|---|---|
| `find_terms` | ERA-Onto `graph/ontology` | terms by label, name, RINF, ERATV or D2 index; deprecated terms left out unless asked, with what replaces them |
| `describe_term` | `graph/ontology`, `graph/shacl` | one term: definitions, domains and ranges (union members once), indices, RCC flag, code list, unit, and its shapes, with whether any node shape applies them |
| `class_profile` | `graph/ontology`, `graph/shacl` | the properties a class carries, inherited ones too, with ranges, code lists, register numbers, RCC flag, cardinalities and the properties one hop out; `era:OperationalPoint` in about 17,000 characters |
| `shapes` | `graph/shacl` | the shapes on a class, property or shape, one row per property shape, SPARQL constraints rebuilt runnable, and the property shapes SHACL never applies (422 of 6,316, PROD and UAT) |
| `concepts` | `graph/skos` | the codes of a scheme, or of a property's scheme; no label, or two, flagged |
| `organisation` | OCR-KG | by code, name or acronym (`foaf:nick` too: "ADIF" is only an acronym); address, VAT, roles with one label picked per role |
| `find_places` | rinf-plus, OCR-KG | operational points, sections, tunnels, primary locations and lines by name (accents ignored: "KOLN" finds Köln) or identifier; in force on a date, one row per identity key, with what was left out as ended or not yet valid; country from `era:inCountry`, else the identifier's prefix, else the dataset graph, and which one |
| `describe_place` | rinf-plus, ERA-Onto, OCR-KG | one place by IRI or identifier: validity, position, parameters with labels and RINF indices (the Rule 2b sub-objects included, retired codes flagged, deprecated properties left out), parts each by its own window, what it is part of, dataset; `ambiguous` when two places share the identifier |
| `vehicle_types` | UAT ERATV-KG | by name or type number, per Member State, on the model of the December 2026 reload. UAT ERATV-KG is used for testing: answers are not official |
| `registers` | all | every register per environment, its access, whether credentials are configured (never their values), whether a call must name its environment (`env_required`: EVR-KG); `probe` asks each one |
| `sparql` | any register | read-only SPARQL after `lint_sparql`: the query is parsed, and `SERVICE` is allowed only to `<repository:…>` on the same host. A query with no LIMIT gets one (before a trailing `VALUES`), and no answer reads more than `ERA_MAX_BYTES`. A SELECT with no LIMIT or OFFSET of its own pages with `cursor`=`next_cursor`. A call to EVR-KG must give `env`. Rows or Turtle, cut flag, notes and provenance |
| `lint_sparql` | none | 11 rules that give wrong answers without an error, or time out (`era://rules` lists them with the date each was measured) |

Every answer carries its provenance: environment, repository, the queries run (with only the prefixes they use), time
taken, when, the ontology version of the environment, and a workbench link when it fits. An empty answer says which gap it is (`no_match`, `not_published`,
`not_reachable`, `bad_request`, `ambiguous`). A query that GraphDB refuses (HTTP 400) is a `bad_request`. Answers from UAT, TST
and dev are not official data, and say so first: "Answer from the TST test environment: not official data. Ask
production (env=prod) for official answers." `registers` marks only PROD's registers `official`.

**Install and run** (Python 3.11 or later: where `python3` is older, use e.g. `python3.13 -m venv`; the MCP SDK is
2.x, where FastMCP is now `MCPServer`):

```sh
cd era-mcp
python3 -m venv .venv && .venv/bin/pip install -e ".[test]"
.venv/bin/era-mcp                      # stdio; ERA_TRANSPORT=http serves Streamable HTTP on ERA_PORT
claude mcp add era -- "$PWD/.venv/bin/era-mcp"
```

**Registers and access**, measured on 22 December 2026 from each host's `/rest/security/free-access`:

| Host | Anonymous | Needs credentials |
|---|---|---|
| PROD | rinf-plus, OCR-KG, ERA-Onto, era-lex | EVR-KG, ERADIS-KG |
| UAT | rinf-plus, OCR-KG, ERA-Onto, era-lex, ERATV-KG, ERADIS-KG, VKM-KG, iss-onto | EVR-KG |
| TST | rinf-plus, OCR-KG, ERA-Onto, era-lex, ERATV-KG, ERADIS-KG, VKM-KG | EVR-KG |
| dev | rinf-plus, OCR-KG, ERA-Onto, era-lex, ERADIS-KG, VKM-KG | EVR-KG, ERATV-KG |

**EVR-KG needs credentials and an explicit environment** ([decision 4](#decisions)). A `sparql` call to it without
`env` is refused as a `bad_request` before anything is sent, to any host: it never falls back to `ERA_ENV`.
`registers` marks its four registers `env_required`.

**Credentials for EVR-KG** (and PROD ERADIS-KG). The server reads them where it starts, never from a client:

| Variable | For |
|---|---|
| `ERA_<ENV>_<REPO>_USER`, `ERA_<ENV>_<REPO>_PASSWORD` | one register, e.g. `ERA_UAT_EVR_KG_USER` |
| `ERA_<ENV>_USER`, `ERA_<ENV>_PASSWORD` | every closed register of one host, e.g. `ERA_UAT_USER` |
| `…_PASSWORD_FILE` instead of `…_PASSWORD` | a file holding only the password, as container secrets are mounted |
| the OS keychain, with `pip install -e ".[keychain]"` | a user variable with no password: service `era-mcp`, account `<env>:<user>`, set with `keyring set era-mcp uat:<user>` |

How they are kept:
- **Only where they belong:** a credential goes only to the closed register it is for. Open registers never
  receive it, even when an environment-wide user is set.
- **Only over HTTPS, and no redirects:** a redirect is not followed with the `Authorization` header.
- **Never shown:** the password never appears in an answer, a log line, an error or the provenance. `registers`
  shows only where a credential came from, e.g. `ERA_UAT_USER + ERA_UAT_PASSWORD`, and an error echoed by the
  server is redacted. Answers from closed registers carry no workbench link.
- **Not shared over HTTP:** over Streamable HTTP every client would use the operator's credential, so closed
  registers are off there unless `ERA_ALLOW_SHARED_CREDENTIALS=1`. With `ERA_AUTH_ISSUER` set, a closed register
  answers only a request whose bearer token carries `ERA_AUTH_SCOPE` (see [hosting](#hosting-at-era-phase-3)), and
  the server refuses to start if both are set.
- **Clear when missing:** without credentials, a closed register answers with a `not_reachable` gap that names the
  variables to set. A user with no password stops the call with the same hint.

Put them in the client's server entry, which stays on your machine, not in this repository. For example, in Claude
Code's `~/.claude.json`, or with `claude mcp add era -e ERA_UAT_EVR_KG_USER=… -- …`, and the password in the
keychain.

**Tests:**

```sh
.venv/bin/pytest tests/unit                    # no network: credentials, read-only checks, rules, tools on recorded answers
ERA_LIVE=1 .venv/bin/pytest tests/contract     # known answers on PROD and UAT; they break when a reload changes the model
.venv/bin/pytest tests/eval                    # no network: the gold answers, their queries and the scorer agree
```

**Not built yet:** see [phase 1, item by item](#phase-1-item-by-item) and the [next tasks](#next-tasks). No tool
reads EVR-KG: it needs credentials, so it is reachable only through `sparql`, once they are set.

## What exists today

`https://graph.data.era.europa.eu/mcp` (PROD) and `https://graph.uat.data.test-era.europa.eu/mcp` (UAT) answer the
MCP handshake:

- server: "GraphDB MCP Server" 2.0.0;
- protocol: 2025-06-18, over Streamable HTTP with a session id;
- access: no credentials;
- offer: nine tools and no prompts.

| Tool | What it does |
|---|---|
| `get_repository_ids` | PROD: `rinf-plus`, `ERA-Onto`, `era-lex`, `OCR-KG`. UAT adds `ERATV-KG`, `ERADIS-KG`, `VKM-KG`, `iss-onto` |
| `sparql_query` | `SELECT`, `CONSTRUCT` or `DESCRIBE` on one repository; the others are reachable with `SERVICE <repository:…>` |
| `ontology_schema` | the classes and properties of a named graph, or of a `CONSTRUCT` |
| `autocomplete_iri_discovery_search` | GraphDB's autocomplete index |
| `fts_search`, `iri_discovery_search` | full-text search |
| `retrieval_search`, `similarity_search`, `get_similarity_options` | vector search through connectors |

What a model gets from it, measured on 16 December 2026, and again on 29 December for answer size and search
([evidence](evidence/search_indexes.json)):

- **Joins across registers work.** From `rinf-plus`, `SERVICE <repository:OCR-KG>` returns "Sncf Réseau" for code
  `0087` in 0.1 s. ERA's tools do this join in two queries today.
- **Answers are cut at 256,000 characters, without notice.** A `LIMIT 30000` query on operational points returned
  3,719 rows on 16 December and 3,936 on 29 December. The answer ends in the middle of an IRI and still reports
  `isError: false`.
- **The ontology schema does not fit.** `ontology_schema` on `graph/ontology` returns 255,994 characters (9,791
  lines, about 60,000 tokens) in 7 s. That is just under the same limit, so it may be cut as well. It is too
  large for one tool answer in any client.
- **Autocomplete is on in every PROD repository; full-text search is on in one, in part** (29 December 2026).
  - GraphDB's autocomplete index is ready in `rinf-plus`, `ERA-Onto`, `OCR-KG` and `era-lex`. It answers
    anonymously through the MCP tool, through SPARQL (`auto:query`) and through the REST call, in 0.1 to 0.5 s.
    - "Köln Hbf" finds the two operational points and the primary location `DE15705`.
    - "maximum permitted speed" finds `era:maximumPermittedSpeed` with its RINF and D2 numbers.
    - In `OCR-KG`, "Adif" finds organisation `0071` by its acronym; on 16 December it found only a `mailto:` IRI.
  - The index does not fold accents. "Koln Hbf" finds nothing, and "koeln" reaches Köln only through the label
    "Koeln Hbf". It splits identifiers into words: "1.1.1.1.2.5" finds unrelated concepts, not the parameter.
  - **OCR-KG's index is stale, and it serves personal data.** For "Adif", "ProRail" or "sncf reseau" it returns
    `mailto:` IRIs of contact persons, although OCR-KG's data holds no `mailto:` IRI at all. Anyone can read
    those addresses through it.
  - Full-text search (`fts_search`, `iri_discovery_search`, `onto:fts`) answers only in `rinf-plus`, and only
    for literals without a language tag. It finds tunnel names but no operational point, whose names are
    tagged `@en`, so "Köln" still finds NUTS regions only. It finds nothing in `ERA-Onto`, `OCR-KG` and
    `era-lex`, where it answers an empty list. No Lucene, Elasticsearch, OpenSearch or Solr connector is defined.
  - No similarity index is configured.
- **It is read-only.** The free-access user has `READ_REPO` rights only.

## Why a generic SPARQL tool is not enough

A naive query on the ERA graph does not fail. It returns a wrong number. The traps are recorded in the
[`era-graph` skill](../.claude/skills/era-graph/SKILL.md), each measured on the live endpoints. A model writing
SPARQL through `sparql_query` meets every one of them:

| A model asks | Naive answer | Right answer | Rule |
|---|---|---|---|
| How many operational points does DB InfraGO publish? | 19,233, the URIs in `graph/0080` | 9,712 identifiers, 9,635 of them in force on 16 Dec 2026 | One row per `era:uopid`; validity on a date |
| Where is Köln Hbf? | Two operational points: autocomplete offers "Köln Hbf (from 2026-01-01 until 2026-12-31)" and "Köln Hbf (from 2027-01-01)" | The one in force on the date asked | Validity on a date |
| The current sections of a French line | A line-wide newest window keeps 2 of its 702 sections | The newest window per place | Rule 3 |
| The lines of Croatia or Norway | None, because `era:lineId` is absent | Read from the LPS `rdfs:label` | Rule 2 |
| `era:umax2` on French tracks | "No data" for every section | Read on `era:contactLineSystem` (47 of 294 parameters sit one hop out) | Rule 2b |
| GSM-R versions with their labels | The retired codes disappear (about 54,600 statements) | The code IRI is shown and flagged as retired | Rule 2c |
| The EC declarations of a country | Zero rows, with the whole query in `GRAPH <…/graph/eradis>` | Pin only the declaration to its graph | ERADIS |
| An ERATV vehicle type (UAT) | Queries written before the reload of 7 Dec 2026 find nothing: one graph per type now, and new VPA namespace and type IRIs | Queries tested against the current load | ERATV |
| Places, parameters and validity in one query | HTTP 503 at the 120 s limit | Two phases: 3.6 s for DEU line `4000` | Rule 4 |

These rules belong in code that is tested, not in a prompt that a model may or may not follow. That is the case
for a domain server.

## The proposal: two layers

```mermaid
flowchart LR
  C["MCP clients<br/>Claude, VS Code, Copilot, …"] -->|stdio or Streamable HTTP| E["era-mcp<br/>domain tools, rules, provenance"]
  C -.->|expert use: raw SPARQL| N["GraphDB MCP<br/>/mcp on each host"]
  E -->|SPARQL 1.1 protocol| G[("GraphDB 11.5<br/>PROD · UAT · TST · dev")]
  N --> G
  E --> F["Release files<br/>ontology, shapes, SKOS, application guides"]
```

1. **GraphDB's own MCP server stays.** ERA IT configures it (see [what ERA IT would change](#what-era-it-would-change-on-graphdbs-mcp-server)).
   It serves experts who know the rules, and exploration.
2. **`era-mcp` adds the domain tools.** It calls the SPARQL endpoints directly, not through layer 1. That way it
   sets its own timeouts and formats (CSV, TSV), chunks its `VALUES`, and does not inherit the 256,000-character
   cut. For lookups it uses GraphDB's autocomplete index, which answers anonymously through SPARQL
   (`auto:query`) and the REST call in all four PROD repositories (29 December 2026). It folds accents itself,
   because the index does not.

## Features

### Tools: the ontology and its vocabularies

| Tool | Answers | Built from |
|---|---|---|
| `find_terms(text, kind?, register?, include_deprecated=false)` | Classes, properties and concepts by label, definition or register number (`rinfIndex` `1.1.1.1.2.5`, `eratvIndex`, D2 index). Deprecated terms come with their `dcterms:isReplacedBy` | Autocomplete index, `graph/ontology` |
| `describe_term(term, env=prod)` | One card per term: label, definition, domains and ranges (union domains read once, because UAT holds each twice), super- and sub-properties, register numbers, RCC flag, legal basis (`dct:source` resolved to the act's title in era-lex), concept scheme, the shapes that check it and whether SHACL ever applies them, deprecation | `graph/ontology`, `graph/shacl`, era-lex |
| `class_profile(class, register?, include_deprecated=false, env=prod\|uat)` | The properties a class carries, inherited ones too: ranges, concept scheme, RINF, ERATV and D2 numbers, RCC flag, cardinalities from the shapes, conditional shapes, and the properties that sit one hop out (`era:etcs`, `era:contactLineSystem`, `era:trainDetectionSystem`, `era:tracksideHabd`). `register` is `rinf`, `eratv`, `d2` or `rcc`. The slice of `ontology_schema` a question needs: `class_profile(era:OperationalPoint)` is about 17,000 characters (29 December 2026) | `graph/ontology`, `graph/shacl` |
| `concepts(scheme or property, lang=en)` | Concepts with labels and notations, flagged when they have no label, two `@en` preferred labels (13 OCR role concepts do) or are retired from their scheme | `graph/skos` |
| `shapes(target, env=prod\|uat, queries=true, offset=0, limit=30)` | The shapes on a class, property or shape, one row per property shape, with severity, checks and message. SPARQL constraints are rebuilt runnable from the `sh:declare`s, with `$this` bound to the targets. Property shapes that no targeted shape reaches are flagged, because SHACL never applies them: 422 of 6,316 on PROD and UAT (29 December 2026), of the 564 that no node shape lists, since some are reached through `sh:or`, `sh:and` or `sh:xone` | `graph/shacl`, the logic of `era-shacl-viewer.html` |
| `ontology_changes(since?, term?)`, phase 2, optional | What changed in a release, per term | `onto-changelog-structure/data/changelog.ttl` (a proposal itself; a local file until ERA publishes it) |

### Tools: register data

| Tool | Answers | Built from |
|---|---|---|
| `find_places(text or code, type?, country?, on=today)` | Operational points, sections, tunnels, primary locations and lines, one row per real-world identifier (uopid; line, start and end; country and tunnel identification; primary location code; country and line identifier), the window in force on the date with what was left out, names searched with accents ignored, the country with where it was read, position and the infrastructure manager by name | `rinf-plus`, `OCR-KG` |
| `describe_place(place, on=today)` | Position (WKT, a `POINT` preferred, signed coordinates read), parameters with labels and RINF indices (retired codes shown as codes and flagged, deprecated properties left out, track parameters read on `era:etcs`, `era:contactLineSystem`, `era:trainDetectionSystem` and `era:tracksideHabd`), tracks and other parts each by its own window, what it is part of, dataset graph; a resource not in force points to the one with the same key that is | `rinf-plus`, `ERA-Onto`, `OCR-KG` |
| `line(country, line_id, on=today)` | Sections and points in order, reached both ways (kilometre posts and section ends), with positions; unpositioned places come last | `scripts/assets/rcc/` and `scripts/assets/routebook/` query sets |
| `parameter_values(parameter, country?, line?, on=today)` | The distinct values of a RINF parameter (IRI or RINF number), counted per country or listed per place on a line, with sub-object hops and deprecated properties left out | `era-rinf-value-explorer.html`, `scripts/build-rinf-parameter-catalog.py` |
| `route_check(lines, profile=rcc\|routebook, on=today)` | RCC parameters or TSI OPE Appendix D2 elements along lines, with their coverage and the elements nobody can fill | `era-rcc-parameters.html`, `era-route-book.html`, once their per-point validity window is fixed |
| `organisation(code or name)` | From OCR: name and acronym (both `foaf:name` and `foaf:nick` searched), roles (one label picked deterministically), sites, allocation date, revocation. Also where the code appears: RINF infrastructure-manager graphs, ERADIS organisations (`owl:sameAs`), VKM keepers | `OCR-KG`, `rinf-plus`, `ERADIS-KG`, `VKM-KG`, `reference-codes/` |
| `legal_act(reference)` | An act by CELEX, ELI or year and number: English title, subdivisions, the ontology terms that cite it, and the ERADIS documents that cite it (slash and hyphen forms both read) | `era-lex`, `ERA-Onto`, `ERADIS-KG` |
| `vehicle_type(type_id, member_state?)`, UAT | The current authorisation, configurations and values, with the gaps (no type name, unlabelled codes) | `ERATV-KG` (UAT) |
| `ec_documents(organisation?, number?, act?, subsystem?)`, UAT | EC declarations and NoBo certificates in their current version, with validity read from `dct:valid`, not `era:state` | `ERADIS-KG` (UAT), `era-eradis-explorer.html` |

### Tools: SPARQL and data quality

| Tool | Answers | Built from |
|---|---|---|
| `sparql(query, repository, env=prod, max_rows=200, format=table\|csv)` | Raw read-only SPARQL, run after `lint_sparql`. Returns the row count, whether the answer was cut, the warnings and a workbench link | The SPARQL client below |
| `lint_sparql(query)` | Checks a query against the rules without running it: deprecated properties not filtered out, a required `skos:prefLabel` path, a line-wide `MAX` for validity, `geo:lat`/`geo:long`, the wrong VPA or LOCN namespace, a whole-query `GRAPH` on ERADIS, an unbound-predicate scan, several multi-valued `OPTIONAL`s, `ORDER BY` on a variable that is not projected | The era-graph rules, one check per rule |
| `validate(turtle, profile=rinf\|eratv\|…, env=prod\|uat)` | pyshacl against ERA's shapes plus the reference graphs, with results grouped per shape and message; input size is limited | `crd-kg/scripts/validate.py` and its four workarounds |

That is 18 tools, near the upper end of what a model chooses from reliably. Phase 1 has ten.

### Resources

| URI | Content |
|---|---|
| `era://registers` | Each repository: its environment, access, contents and the last load seen |
| `era://rules` | The query rules, each with the date it was last verified |
| `era://ontology/{env}` | `graph/ontology` as Turtle, with its `owl:versionInfo`; cached by version |
| `era://shapes/{env}` | The SHACL shapes of the environment (`graph/shacl`) as Turtle; cached by version |
| `era://skos/{scheme}` | One concept scheme (planned) |
| `era://catalogue/rinf-parameters` | The RINF parameter catalogue the nightly job builds: number, property, hop, label, statement counts, and the country datasets (no scheme, RCC or D2 flags yet) |
| `era://queries`, `era://queries/{set}/{name}` | The verified query sets `rcc` and `routebook` with their measurements; `name` = `README` gives the set's notes |

A tool answer too large to return inline comes back as a link to a CSV resource.

### Prompts

- `explain-parameter`: a RINF parameter's meaning, legal basis and values, and who publishes it.
- `organisation-profile`: one organisation across OCR, RINF, ERADIS and VKM.
- `check-my-data`: validate a sample and explain the violations.
- `route-compatibility`: RCC parameters along a route, gaps first.
- `prod-vs-uat`: what the next release changes for a term or a shape.

### Server instructions

About ten lines sent at connection (the MCP `instructions` field):

- use PROD unless told otherwise;
- answer every data question for a date: ask for one, or say "today";
- report gaps as gaps;
- quote the provenance block;
- prefer the domain tools to `sparql`.

## Design rules

Every tool is to follow these rules, and each rule is to have tests. On 29 December 2026 rule 8 holds in the code;
the others hold in part ([phase 1, item by item](#phase-1-item-by-item)).

1. **The rules are code.** Each rule from the era-graph skill has an identifier, a function and a test with a
   recorded answer: R1 deprecated properties, R2 publisher differences, R2b sub-object hops, R2c coded values,
   R3 validity, R4 two phases, R5 query shapes.
2. **In force on a date.** Every data tool takes `on`, which defaults to today. The answer says which window it used
   and how many resources it left out as ended or not yet valid. Resources with no validity are kept, because ten
   countries publish none.
3. **One row per real-world thing.** The identity keys are:

   | Thing | Key |
   |---|---|
   | Operational point | `era:uopid` |
   | Section of line | (line, start `era:uopid`, end `era:uopid`): ERA's `era:canonicalURI` where it is published. (start, end) alone merges parallel lines (France: 13,540 sections, 13,473 pairs) |
   | Track | `era:trackId` within its point |
   | Tunnel | (country, `era:tunnelIdentification`): two Gotthardtunnels, in CHE and DEU |
   | Primary location | `era:primaryLocationCode` (Lithuania mints up to 156 resources per code) |
   | Line | (country, `era:lineId`, else the `@en` label): Czechia mints one LPS per section |
   | Organisation | `era:organisationCode` |
   | Vehicle type | Type ID and Member State |
   | Certificate | `dct:identifier` |

4. **A gap is an answer.** The server tells five cases apart:
   - no such thing;
   - not published by this publisher;
   - published under a retired code;
   - no label;
   - not reachable (401, timeout).

   It never returns an empty list without saying which case applies.
5. **Provenance on every answer:**
   - the environment, the repository and the named graphs;
   - the text of the queries run, the time taken and when it was measured;
   - the ontology version;
   - a workbench link, when its escaped address fits in 7,900 characters.
6. **Bounded answers.** Each answer is structured content with an output schema, plus a short text summary. The
   default is 200 rows, with a cursor for more and a CSV resource link beyond that. Built: every tool lists a typed
   output schema (`outputs.py`), all fields optional since an answer is a result or a gap, and open to new keys. An
   answer that does not match its schema is still sent, with the field renamed `<field>_unchecked` and a note,
   because the MCP SDK otherwise fails the call. `sparql` pages a SELECT with no LIMIT or OFFSET of its own:
   `next_cursor` is the next page (null on the last), tied to the query, repository and environment, and each page
   reruns the query with LIMIT and OFFSET, so an ORDER BY is needed for pages not to overlap. No answer reads more than
   `ERA_MAX_BYTES` (4 MB) from GraphDB: the stream is closed there, a cut SELECT keeps its complete rows, and a cut
   CONSTRUCT or DESCRIBE ends at its last complete statement. An answer that was cut says so.
7. **Gentle on the endpoint:**
   - queries run in two phases;
   - `VALUES` are chunked by 250, with at most 6 queries in flight per request and a cap across all requests;
   - the client times out at 110 s per read, under the server's 120 s, and each call ends at 115 s in total, the
     wait for a free slot included;
   - release-bound graphs (ontology, SKOS, shapes) are cached by version;
   - a query is retried once, only when it never reached GraphDB (a connection error) or a 502, 503 or 504 came
     back within 10 s. A query that timed out is not sent again: GraphDB would run it a second time.
8. **Read-only.** Every query is parsed. Updates are refused, and so is `SERVICE` to anything other than
   `repository:` on the same host.
9. **Environments are explicit.** PROD is the default, and UAT, TST and dev are chosen per call. Only PROD's data
   is official: an answer from a test environment says in its first line that its data is not official.

## Setup

### Stack

- **Python 3.11 or later**, with the official MCP Python SDK (`mcp`, FastMCP). The protocol revision 2026-07-28
  makes Streamable HTTP stateless; the SDK installed on 29 December 2026 (2.4.1) implements it, and its own client
  still negotiated 2025-11-25 with the server over stdio. Whether it still talks 2025-06-18 to older clients is
  not tested.
- **`httpx`** (async) for SPARQL; **`rdflib`** to parse release files and to check that queries are read-only;
  **`pyshacl`** as an optional extra (`era-mcp[validate]`, not added yet).
- **`uv`** for packaging, so `uvx` runs the server without installing it.

Why Python:

- the repository's builders and checks are Python (`scripts/build-rinf-parameter-catalog.py`,
  `crd-kg/scripts/validate.py`, `scripts/tests/*_check.py`);
- pyshacl runs ERA's SHACL-SPARQL constraints with the workarounds in `validate.py`.

The HTML tools' query builders are JavaScript: port their queries as `.rq` templates, not their code. The
language is Python ([decision 2](#decisions)).

### Layout

What exists on 29 December 2026; the lines marked "planned" are not there yet.

```text
era-mcp/
  README.md               this proposal
  pyproject.toml          package era-mcp, entry point era-mcp
  src/era_mcp/
    server.py             MCPServer app: tools, resources, prompts, instructions
    config.py             environments, endpoints, registers, limits (environment variables)
    credentials.py        credentials for closed registers: environment, secret file, keychain
    sparql.py             client: streamed reads capped by size, LIMIT, deadline, retry, concurrency cap, provenance
    paging.py             cursors for paging a SELECT
    outputs.py            each tool's output schema, and the fallback for an answer that does not match it
    readonly.py           the read-only check (rule 8), on rdflib's parse tree
    lint.py               the query rules as checks, for lint_sparql
    tools.py              the domain tools and their queries
    places.py             find_places and describe_place
    schema.py             class_profile and shapes
    releases.py           ontology version, release-file cache, catalogue and query sets
    rules/, tools/        planned: one module per rule and per register, when tools.py grows
    queries/              planned: .rq templates, from scripts/assets/rcc, scripts/assets/routebook and the explorers
  tests/
    unit/                 lint rules, read-only checks, credentials, tools on mocked answers (no network);
                          in CI on every pull request, .github/workflows/era-mcp-ci.yml
    contract/             live (ERA_LIVE=1), nightly in .github/workflows/era-mcp-contract.yml: known answers
                          that break when a reload changes the model
    eval/                 planned: questions with gold answers (see Testing and evaluation)
  evidence/               probe_native_mcp.py, which writes native_mcp.json; probe_search_indexes.py, which
                          writes search_indexes.json
```

### Configuration

| Variable | Default | Meaning |
|---|---|---|
| `ERA_ENV` | `prod` | Default environment |
| `ERA_ENDPOINT_PROD`, `_UAT`, `_TST`, `_DEV` | The four GraphDB hosts | Base URLs |
| `ERA_<ENV>[_<REPO>]_USER`, `…_PASSWORD`, `…_PASSWORD_FILE` | unset | Credentials for closed registers (EVR-KG), from the environment, a secret file or the OS keychain; never logged, never written to disk (see [Running it](#running-it)) |
| `ERA_MAX_ROWS` | `200` | Rows per `sparql` answer, or page, when the call gives no `max_rows` (at most 5,000) |
| `ERA_MAX_BYTES` | `4000000` | Bytes read of one answer, at most; past it the answer is cut and says so. CONSTRUCT and DESCRIBE text is also held to 200 bytes per row of `max_rows` |
| `ERA_TIMEOUT_S` | `110` | Per read, under GraphDB's 120 s (httpx's timeout) |
| `ERA_DEADLINE_S` | `115` | One call in total: the wait for a free slot, the query, a retry and the read |
| `ERA_CONCURRENCY` | `6` | Queries in flight, across all requests |
| `ERA_CACHE_DIR` | `~/.cache/era-mcp` | Release files (ontology, shapes, SKOS), as `<env>/<version>/<graph>-<triples>.ttl`; register data is never cached |
| `ERA_TRANSPORT`, `ERA_PORT` | `stdio`, `8000` | `http` to serve Streamable HTTP, at `/mcp`, with `/healthz` for the container's health check |
| `ERA_HOST` | `127.0.0.1` | Bind address over HTTP. Any other address serves the open registers to anyone who can reach it; the container sets `0.0.0.0` |
| `ERA_ALLOWED_ORIGINS` | unset | Off loopback: the browser origins allowed to call `/mcp`, comma-separated. A request with any other `Origin` header is refused; the reverse proxy checks `Host` |
| `ERA_RATE_LIMIT`, `ERA_RATE_WINDOW_S` | `60`, `60` | Tool calls per client per window over HTTP (token bucket). A client is its token's issuer, subject and client id, else its address |
| `FORWARDED_ALLOW_IPS` | `127.0.0.1` | uvicorn's own setting: the proxies whose `X-Forwarded-For` is trusted. Behind ERA's reverse proxy, set it to the proxy's address, or every anonymous client shares one rate-limit bucket |
| `ERA_PUBLIC_URL` | unset | The URL clients reach `/mcp` at; needed with `ERA_AUTH_ISSUER`, and the token audience by default |
| `ERA_AUTH_ISSUER` | unset | OAuth issuer (HTTPS). Set, the server checks bearer tokens (JWT, RFC 9068) and publishes RFC 9728 metadata; closed registers then need the scope below |
| `ERA_AUTH_AUDIENCE`, `ERA_AUTH_JWKS_URL` | `ERA_PUBLIC_URL`, from the issuer's metadata | The `aud` a token must carry, and where its signing keys are read |
| `ERA_AUTH_SCOPE` | `era-mcp:closed-registers` | The one scope that opens closed registers. Open registers need no token; an invalid token is refused, never read as anonymous |
| `ERA_ALLOW_SHARED_CREDENTIALS` | unset | `1` lets closed registers use the operator's credentials over HTTP, for every client. Not with `ERA_AUTH_ISSUER` |

### Connecting a client

**Today, with no code**, GraphDB's own server (it answers the handshake; check the tool calls in your client):

```sh
claude mcp add --transport http era-graphdb https://graph.data.era.europa.eu/mcp
```

**With era-mcp, locally**, in Claude Code (`.mcp.json` at the repository root):

```json
{
  "mcpServers": {
    "era": {
      "command": "uv",
      "args": ["run", "--directory", "era-mcp", "era-mcp"],
      "env": { "ERA_ENV": "prod" }
    },
    "era-graphdb": { "type": "http", "url": "https://graph.data.era.europa.eu/mcp" }
  }
}
```

Claude Desktop takes the same `command` and `args` in `claude_desktop_config.json`, with an absolute
`--directory`. Other MCP clients (VS Code, Cursor, …) take the same command in their own configuration file.

**Hosted at ERA (phase 3):** `claude mcp add --transport http era https://<ERA host>/era-mcp`.

### Hosting at ERA (phase 3)

**What is built (29 December 2026).** `Dockerfile` builds a two-stage image on `python:3.13-slim` that runs as
uid 10001, serves Streamable HTTP on port 8000 and checks `/healthz`. Credentials for closed registers go in as
mounted secret files (`ERA_<ENV>_<REPO>_PASSWORD_FILE`), never in the image.

```sh
docker build -t era-mcp era-mcp/
docker run --rm -p 127.0.0.1:8000:8000 era-mcp        # open registers only
```

The container was checked on 29 December 2026, before `find_places` and `describe_place` were merged: healthy, 11 tools, organisation `0087` answered from PROD, a
CONSTRUCT sent with a LIMIT, and EVR-KG reported as off over HTTP. Not checked: tokens from ERA's identity
provider (the unit tests sign their own), several replicas, and the server behind ERA's reverse proxy.

What follows is the target.

- **Deployment.** One container image, stateless under the 2026-07-28 revision, running as several replicas
  behind the reverse proxy that fronts GraphDB. It sits on the same network as GraphDB, so its queries do not
  cross the internet.
- **Access.** Anonymous for the open repositories, rate-limited per client address. For the registers that are
  not open (EVR-KG, and PROD ERATV-KG and ERADIS-KG until they open), OAuth 2.1 as the MCP authorization
  specification describes it, through ERA's identity provider.
- **Metrics, not content.** Count calls per tool, latency, rows, cut answers, timeouts and errors. Query text and
  client identity are not stored by default.

## Testing and evaluation

- **Unit tests.** Each rule is tested on recorded answers: the French per-place window, Croatia's line
  identifiers in labels, a retired GSM-R code, the Austrian part-whole direction.

  Today the 204 unit tests check each lint rule on a short query, the read-only check (updates and `SERVICE`
  refused, `<repository:…>` allowed), the LIMIT, the byte cap, cursors, output schemas, the deadline and the
  retry rule, credentials, bearer tokens and rate limits, `class_profile`, `shapes`, the release-file cache and
  the place tools on mocked answers. CI runs them, with the evaluation-file checks, on every pull request and
  push to `main` that touches `era-mcp/`, on Python 3.11 and 3.13; it also builds the container and waits for its
  health check. Of the recorded answers above, the French per-place window and Croatia's line
  identifiers in labels are in; the retired GSM-R code and the Austrian part-whole direction are not.
- **Contract tests, nightly, on PROD and UAT.** A workflow like the nightly catalogue refresh checks known
  answers:
  - `0087` is "Sncf Réseau";
  - "Köln Hbf" is one operational point in force;
  - DB InfraGO's operational points in force are within 2 % of 9,635;
  - `era:maximumPermittedSpeed` is RINF `1.1.1.1.2.5`, D2 `3.1.4`, used in RCC;
  - samples from ERATV and ERADIS.

  A failure means the data or the model changed. The ERADIS-KG reload (November 2026) and the ERATV-KG reload
  (7 December 2026) changed IRIs and namespaces without notice. After the second, the ERATV explorer's live parity
  test found no vehicle type at all (13 December 2026).

  Today `.github/workflows/era-mcp-contract.yml` runs the 31 contract tests at 03:30 UTC, reruns the failures
  once, and opens or comments on an issue labelled `era-mcp-contract` if they still fail. It has not run on
  GitHub yet. Besides the answers above, they check the acronym "Adif", a code list, a `SERVICE <repository:OCR-KG>`
  join, Regiolis types on UAT ERATV-KG, 44,280 declarations and 48,117 certificates in UAT ERADIS-KG,
  `class_profile`, `shapes`, the resources, the 722 sections of French line `830000-1`, Croatia's lines,
  "KOLN hbf", the two Gotthardtunnels, and that EVR-KG refuses anonymous reads.
- **Evaluation.**
  - **Questions.** The 70 questions in `scripts/tests/ask-questions.json`, the set `era-ask.html` is tested on.
    Their gold answers are in [`tests/eval/gold/2027-01-01.json`](tests/eval/gold/2027-01-01.json), in force on
    1 January 2027 and measured on PROD on 31 December 2026, with the SPARQL behind each one beside it
    (`tests/eval/gold/*.rq`). The runs below, made in December 2026, are scored against the first gold,
    [`tests/eval/gold/2026-12-29.json`](tests/eval/gold/2026-12-29.json); two of its answers change on 1 January
    (q01 and q57). 64 questions have a gold answer, and for 6 of them the right answer is to decline. 6 have none:
    the five high-speed totals, since RINF has no high-speed flag and the definition changes the total by a factor
    of up to 2.7, and Spain's tunnels, which Adif identifies per track. Other defensible readings are accepted,
    such as stations with or without stops. [`tests/eval/README.md`](tests/eval/README.md) says how the gold was built and how to score.
  - **Runs.** Run one model three ways: GraphDB's MCP server only, era-mcp only, and both.
  - **Scores.** Record accuracy, answers that are wrong but stated with confidence, tool calls, tokens and time.
  - **Result.** The run is the evidence for ERA's decision.

  Today: the run with GraphDB's MCP server only is recorded
  ([`tests/eval/runs/2026-12-29-graphdb-mcp.json`](tests/eval/runs/2026-12-29-graphdb-mcp.json)), made with
  [`tests/eval/native_client.py`](tests/eval/native_client.py) on PROD, anonymously: 70 answers, 63 with a value,
  43 stated with confidence, 100 tool calls. Scored with [`tests/eval/score.py`](tests/eval/score.py): 61 of the
  64 correct and 1 wrong answer stated with confidence; against the main gold value only, without the accepted
  readings, 54 correct and 4 wrong with confidence. Seven answers are correct only through an accepted reading
  (q15, q17, q37, q41, q46, q47, q58).

  So the baseline is strong, and the bar for era-mcp is high. Read it with four limits:
  - one model answered all 70 questions in one sequence, so what it learnt early helped later answers;
  - its context held this project's notes on the publishers' traps (validity windows, duplicates);
  - several accepted readings were proposed to the gold's author from the baseline's own answers, which is why
    the score without them is given too;
  - PROD changed during the run (France's tracks at 250 km/h or more went from 612 to 2,470 km), and tokens were
    not counted.

  **Fresh runs, 30 and 31 December 2026.** The 70 questions were run again with each question in its own
  conversation and without this project's notes, made with [`tests/eval/run_fresh.py`](tests/eval/run_fresh.py).
  Each is `claude -p` (Claude Code 2.1.358, Opus 5.5) started in an empty folder, with only the run's MCP servers on
  PROD, no settings, memory, skills or built-in tools, and the same answer protocol. A run counts only if every
  server was connected at its start.

  | Run | Correct, accepted readings | Correct, main gold only | Wrong with confidence | Stated with confidence | Tool calls | Cost |
  |---|---|---|---|---|---|---|
  | [Both servers](tests/eval/runs/2026-12-30-both-fresh.json) | 54 of 64 (57 corrected) | 48 (51 corrected) | 0 | 21 | 347 | $15.27 |
  | [GraphDB's MCP server only](tests/eval/runs/2026-12-30-graphdb-fresh.json) | 42 of 64 (45 corrected) | 35 (38 corrected) | 5 (8 on the main gold only) | 25 | 473 | $10.07 |
  | [Baseline, one session](tests/eval/runs/2026-12-29-graphdb-mcp.json) (29 December) | 61 of 64 | 54 | 1 (4) | 43 | 100 | not counted |

  Scores without "corrected" are `score.py`'s, and `--main-only` gives the main-gold column. Read them with these
  points:
  - **Offered both servers, the model called only era-mcp** (347 calls, none to GraphDB's server), so the
    both-servers run measures era-mcp in practice. No separate era-mcp-only run was made.
  - **In the same setup, era-mcp did better than GraphDB's server**: 57 of 64 right against 45, and no wrong
    answer stated with confidence against 5, with fewer tool calls (347 against 473). With GraphDB's server alone,
    the model counted tunnel records instead of tunnels (q03, q52) and border-point records instead of border
    points (q08), listed the reference border points by their cross-border names (q25, q51), gave only the RINF
    publisher's code, without the name OCR-KG holds, for the infrastructure managers (q04, q30, q38), and gave no
    value for three organisation names (q32, q34, q60).
  - **GraphDB's server did better on four questions:** q02 (era-mcp was close, 823 against 841), q26, q41 and q55.
  - **The one-session baseline is still ahead** on accuracy, 61 against 57. It had the project's notes and what it
    learnt on earlier questions. Without them, the fresh runs hedged far more: 21 and 25 answers stated with
    confidence against 43. era-mcp's 21 were all right but one, which was close.
  - **Corrected by hand, by the same rules for both fresh runs:** a length total in metres where the gold is in
    kilometres (q14 and q36 in both runs), a key named `organisation_code` instead of `code` (q61 in both), and a
    list sample put inside the value (q01 and q18 for GraphDB's server, still wrong once corrected).
  - **Where era-mcp lost against the baseline:** q26 read "goods yards" as shunting yards (2) rather than freight
    terminals (0); the legal-act lists of q33, q41 and q55 came out only partly right; q02 was close.
  - **Stalled calls.** In the GraphDB-only run, 15 questions stalled twice, mostly on a GraphDB `sparql_query`
    that never returned: Claude Code's 100 s tool limit did not end those calls, and one answered after 17
    minutes. On 31 December they were run again through a local proxy that ends a GraphDB call after 100 s with an
    error, as the baseline's client did (`run_fresh.py --call-deadline 100`). It ended 11 calls, and all 15
    questions were answered at the first attempt. 39 attempts failed in that run and 19 in the both-servers run
    (API retries, or a call that never returned); all were run again.
  - **Cost** is what Claude Code reports at API prices, for the answered runs only. Tokens: era-mcp 167,000
    output, 7.45 million read from cache and 1.30 million written to it, 40 minutes of model time; GraphDB's
    server 161,000 output, 5.26 million and 0.72 million, 54 minutes.
  - **One run per question.** A rerun of the same setup would give a somewhat different score, and how much has
    not been measured yet: read differences of a few questions with care.

## Phases

| Phase | Scope | Done when | Status, 29 December 2026 |
|---|---|---|---|
| 0: use what exists | The `claude mcp add` line above; the changes asked of ERA IT; a baseline evaluation with GraphDB's MCP server | The baseline score is recorded | Done on 29 December 2026: GraphDB's MCP server measured ([evidence](evidence/native_mcp.json)), the changes written below, the baseline run scored (61 of 64, 54 without accepted readings) |
| 1: minimum viable server, PROD, local | `find_terms`, `describe_term`, `class_profile`, `concepts`, `shapes`, `find_places`, `describe_place`, `organisation`, `sparql`, `lint_sparql`; the resources `registers`, `rules`, `catalogue` and `queries`; stdio | Unit and contract tests pass, and the evaluation beats the baseline on accuracy and on wrong-but-confident answers | The 10 tools, the 4 resources plus `ontology` and `shapes`, stdio. Unit and contract tests pass. Evaluation, 30-31 December: in the same fresh setup era-mcp beats GraphDB's server alone (57 against 45 of 64, 0 against 5 wrong with confidence), but not yet the one-session baseline on accuracy (61) |
| 2: registers and checks | `line`, `parameter_values`, `route_check`, `legal_act`, `vehicle_type`, `ec_documents`, `validate`, `ontology_changes`; UAT and TST; the prompts | Contract tests pass on UAT, and the per-point validity window is fixed in the RCC and route-book tools and in the server | Started early: `vehicle_types` on UAT ERATV-KG, UAT and TST chosen per call, 2 of the 5 prompts (`explain_parameter`, `organisation_profile`) |
| 3: hosted at ERA | Streamable HTTP, container, rate limits, metrics, OAuth for closed registers; listed with ERA's linked-data documentation | ERA runs it, and contract tests stay green through one release cycle | In part: the container, a bind address, rate limits and an OAuth resource server for closed registers. Not done: metrics, a test with ERA's identity provider, running behind ERA's proxy |

### Phase 1, item by item

| Item | State | Missing |
|---|---|---|
| `find_terms` | Built | Concepts are not searched; it scans `graph/ontology` with `CONTAINS` instead of using the autocomplete index |
| `describe_term` | Built | The legal basis from era-lex and the sub-properties |
| `concepts` | Built | Concepts retired from their scheme are not flagged |
| `organisation` | Built, OCR-KG only | Sites and revocation dates; where the code appears in RINF, ERADIS-KG and VKM-KG |
| `sparql`, `lint_sparql` | Built | R2, R2b and R4 are heuristics that warn only on patterns readable from the query; "several multi-valued `OPTIONAL`s" and "`ORDER BY` on a variable not projected" are not checks yet |
| `find_places` | Built | Kilometre positions of sections; accents folded for Latin script only (Greek and Cyrillic matched as written); listing every point or primary location of a country takes 6 to 10 s |
| `class_profile` | Built | Inherited properties of the one-hop classes |
| `shapes` | Built, PROD and UAT | Rebuilt queries are not compared with a SHACL validator's results |
| `describe_place` | Built | A line is described by its LPS only (its sections through `find_places`); parts are tracks, sidings, tunnels and platform edges |
| Resources `registers`, `rules` | Built | |
| Resources `catalogue`, `queries`, `ontology`, `shapes` | Built | The catalogue has no concept scheme, RCC or D2 flags (the nightly job does not collect them); no `skos` resource |
| Provenance (rule 5) | Built | The named graphs, given only for operational points |
| Bounded answers (rule 6) | In part | Rows and bytes are capped and say so; typed output schemas; cursors for `sparql`. Missing: cursors for the other tools (`shapes` pages with `offset`), a CSV resource past `max_rows` |
| Gentle on the endpoint (rule 7) | In part | A total deadline per call and no retry after a timeout are built. Missing: `VALUES` chunks; no tool reads the release-file cache yet (only the `ontology` and `shapes` resources) |
| Environments (rule 9) | Built | PROD, UAT, TST and dev, with the registers each host opens, measured |
| Evaluation | In part | The gold answers, the scored baseline and two complete fresh runs (both servers; GraphDB's server only) are in; one run per question |

### Next tasks

In order of priority, as of 29 December 2026. Done that day: the byte cap and LIMIT on every answer, the
deadline and retry rule, the nightly contract tests, `class_profile` and `shapes`, the resources and the
ontology version in the provenance, lint rules R2, R2b and R4, dev in `config.py`, the container with
rate limits and OAuth, typed output schemas, cursors for `sparql`, `find_places` and `describe_place`, and the
gold answers with a scored baseline. Then `operational_points` was folded into `find_places`, which does
what it did and also ignores accents. On 31 December the gold was refreshed for 1 January 2027: two answers
change, q01 and q57.

| # | Task | Why | Done when |
|---|---|---|---|
| 1 | Repeat the evaluation runs, and look at era-mcp's losses | Phase 1 is done only when era-mcp beats the baseline on accuracy and on wrong answers stated with confidence. In the same setup it beats GraphDB's server (57 against 45 of 64, 0 against 5 wrong with confidence), not yet the one-session baseline's accuracy (61), and each figure rests on one run per question | Three runs per question for each server against the gold of 1 January 2027, with the spread reported; q02, q26, q33, q41 and q55 looked at |
| 2 | What hosting still needs: metrics, the proxy's address in `FORWARDED_ALLOW_IPS`, a test with ERA's identity provider | Phase 3 | Calls per tool, latency, rows, cut answers, timeouts and errors are counted, without query text or identity; a token from ERA's provider opens EVR-KG on a test host |
| 3 | The first nightly run on GitHub | The workflow has not run yet | One scheduled run is green, or its issue names the change in the data |

## What ERA IT would change on GraphDB's MCP server

Checked again on 29 December 2026 ([evidence](evidence/search_indexes.json)). The autocomplete index already
exists in `rinf-plus`, `ERA-Onto` and `OCR-KG` (and `era-lex`), so lookups need no change: two requests of
16 December are done. Acronyms such as "Adif" now find their organisation in `OCR-KG`, and the index answers
anonymously through SPARQL and REST, so era-mcp can use it as it is.

1. **Rebuild OCR-KG's autocomplete index, and every index after a reload.** It still returns contact persons'
   `mailto:` addresses that the data no longer holds. That is personal data, readable by anyone.
2. **Answer caps and a time limit.** Cap answers by rows and say so, instead of cutting at 256,000 characters
   with `isError: false` (still the case on 29 December). Give `sparql_query` the SPARQL endpoint's 120 s limit:
   in the baseline run on 29 December, one query ran 956.8 s without answering, and went on running on the
   server after the client gave up, keeping the session busy
   ([run notes](tests/eval/runs/2026-12-29-graphdb-mcp.json)).
3. **Full-text search, or no full-text tools.** Index the literals tagged with a language in `rinf-plus`, so that
   operational points and lines can be found by name, and turn full-text search on for `ERA-Onto` (definitions),
   `era-lex` (titles) and `OCR-KG`. Where there is no index, remove `fts_search` and `iri_discovery_search` from
   the server: their empty answer reads to a model as "no match".
4. **Similarity index (optional).** One on the ontology's labels and definitions would help questions of the
   form "which property says…".
5. **Anonymous access.** Confirm that anonymous MCP access on PROD is intended, and set a rate limit.
6. **Reloads.** Announce, with a date, any reload that changes IRIs or namespaces, so that a failing contract test
   can be told apart from a regression.

## Risks

| Risk | Mitigation |
|---|---|
| Reloads change the model without notice | Nightly contract tests; each rule carries the date it was verified; every answer reports the ontology version seen |
| The server loads ERA's GraphDB | Row caps, caching, two-phase queries, metrics; hosting next to GraphDB |
| Users trust a fluent wrong answer | Provenance, the queries shown, gaps stated; the evaluation counts wrong-but-confident answers |
| Two sources of truth, the skill and the server | `rules/` becomes the source; the skill points to it, and `era://rules` serves it |
| Test-environment data read as official | UAT, TST and dev answers say in their first line that their data is not official; `registers` marks only PROD official |
| No owner after the hand-over | ERA takes it over (decision 1): the container, the contract tests, the CI and the nightly workflow go with it |

## Decisions

Decided on 29 December 2026:

1. **Ownership.** The server is built in this repository and handed over to ERA, which hosts it (phase 3).
2. **Language.** Python.
3. **Back end.** era-mcp calls the SPARQL endpoints directly, not through GraphDB's MCP server: it sets its own
   timeouts, limits and formats, and does not inherit the 256,000-character cut.
4. **EVR-KG.** It needs credentials, and every call names its environment (prod, uat, tst or dev). The register
   exists on all four hosts with different credentials and data, so a call that doesn't say which one is refused
   rather than sent to the default.

## Open decisions

1. **UAT registers.** Which ones to serve before they reach PROD. Decided for ERATV: UAT ERATV-KG is used for
   testing, through `vehicle_types`, and its answers say they are not official. Still open: ERADIS and VKM, which
   the first version serves only through `sparql`.
2. **Closed registers.** Decided for EVR-KG: credentials and an explicit environment (decision 4). Still open:
   who gets credentials for which environment once ERA hosts the server. The first version reads credentials
   where the server starts, sends them only to the register they are for, and turns them off over HTTP. Hosting
   puts OAuth in front of them: a closed register answers only a bearer token with `ERA_AUTH_SCOPE`. The other
   closed registers (PROD ERADIS-KG, dev ERATV-KG) still use `ERA_ENV` when a call gives no `env`.
