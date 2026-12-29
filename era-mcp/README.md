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
| Plan | [Testing and evaluation](#testing-and-evaluation), [phases](#phases), [next tasks](#next-tasks), [what ERA IT would change](#what-era-it-would-change-on-graphdbs-mcp-server), [risks](#risks), [open decisions](#open-decisions) |
| Evidence | [evidence/probe_native_mcp.py](evidence/probe_native_mcp.py) writes [evidence/native_mcp.json](evidence/native_mcp.json) (standard library only, anonymous reads) |
| The server | [Running it](#running-it): phase 1 started on 22 December 2026, in [src/era_mcp/](src/era_mcp/) |

## Running it

**Status, 29 December 2026:** phase 1 is partly built ([what is done and what is next](#phases)). The server runs
locally over stdio, with 9 tools, 2 resources and 2 prompts. It calls ERA's SPARQL endpoints directly, on PROD,
UAT and TST. 56 unit tests pass. The 7 live contract tests passed on 22 December 2026; on 29 December the 6 on
open registers passed again.

| Tool | Reads | Does |
|---|---|---|
| `find_terms` | ERA-Onto `graph/ontology` | terms by label, name, RINF, ERATV or D2 index; deprecated terms left out unless asked, with what replaces them |
| `describe_term` | `graph/ontology`, `graph/shacl` | one term: definitions, domains and ranges (union members once), indices, RCC flag, code list, unit, and its shapes, with whether any node shape applies them |
| `concepts` | `graph/skos` | the codes of a scheme, or of a property's scheme; no label, or two, flagged |
| `organisation` | OCR-KG | by code, name or acronym (`foaf:nick` too: "ADIF" is only an acronym); address, VAT, roles with one label picked per role |
| `operational_points` | rinf-plus, OCR-KG | by OP id or name (a name shaped like an id, such as "PARIS", is searched as a name when no id matches); in force on a date, one row per OP id, IM name from OCR (also through the primary location, which is where France has it), a `POINT` preferred, unpublished fields listed |
| `vehicle_types` | UAT ERATV-KG | by name or type number, per Member State, on the model of the December 2026 reload |
| `registers` | all | every register per environment, its access, whether credentials are configured (never their values); `probe` asks each one |
| `sparql` | any register | read-only SPARQL after `lint_sparql`: the query is parsed, and `SERVICE` is allowed only to `<repository:…>` on the same host. A SELECT with no LIMIT gets one (before a trailing `VALUES`). Rows, cut flag and provenance |
| `lint_sparql` | none | 8 rules that give wrong answers without an error (`era://rules` lists them with the date each was measured) |

Every answer carries its provenance: environment, repository, the queries run (with only the prefixes they use), time
taken, when, and a workbench link when it fits. An empty answer says which gap it is (`no_match`, `not_published`,
`not_reachable`, `bad_request`). A query that GraphDB refuses (HTTP 400) is a `bad_request`. Answers from UAT and
TST say so first.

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
  registers are off there unless `ERA_ALLOW_SHARED_CREDENTIALS=1`. Phase 3 puts OAuth in front of the server
  instead.
- **Clear when missing:** without credentials, a closed register answers with a `not_reachable` gap that names the
  variables to set. A user with no password stops the call with the same hint.

Put them in the client's server entry, which stays on your machine, not in this repository. For example, in Claude
Code's `~/.claude.json`, or with `claude mcp add era -e ERA_UAT_EVR_KG_USER=… -- …`, and the password in the
keychain.

**Tests:**

```sh
.venv/bin/pytest tests/unit                    # no network: credentials, read-only checks, rules, tools on recorded answers
ERA_LIVE=1 .venv/bin/pytest tests/contract     # known answers on PROD and UAT; they break when a reload changes the model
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

What a model gets from it, measured on 16 December 2026:

- **Joins across registers work.** From `rinf-plus`, `SERVICE <repository:OCR-KG>` returns "Sncf Réseau" for code
  `0087` in 0.1 s. ERA's tools do this join in two queries today.
- **Answers are cut at 256,000 characters, without notice.** A `LIMIT 30000` query on operational points returned
  3,719 rows. The answer ends in the middle of an IRI and still reports `isError: false`.
- **The ontology schema does not fit.** `ontology_schema` on `graph/ontology` returns 255,994 characters (9,791
  lines, about 60,000 tokens) in 7 s. That is just under the same limit, so it may be cut as well. It is too
  large for one tool answer in any client.
- **Search is half on.**
  - Autocomplete works on `rinf-plus` and `ERA-Onto`: "maximum permitted speed" finds `era:maximumPermittedSpeed`
    with its RINF and D2 numbers.
  - Full-text search answers only in `rinf-plus`, where "Köln" finds NUTS regions, not the station. It returns
    nothing in `ERA-Onto` and `OCR-KG`.
  - In `OCR-KG`, autocomplete for "Adif" finds a `mailto:` IRI, not the organisation, whose acronym is a
    `foaf:nick`.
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
   cut. For lookups it uses GraphDB's autocomplete index, through the REST API or through layer 1's
   `autocomplete_iri_discovery_search`, which works anonymously today.

## Features

### Tools: the ontology and its vocabularies

| Tool | Answers | Built from |
|---|---|---|
| `find_terms(text, kind?, register?, include_deprecated=false)` | Classes, properties and concepts by label, definition or register number (`rinfIndex` `1.1.1.1.2.5`, `eratvIndex`, D2 index). Deprecated terms come with their `dcterms:isReplacedBy` | Autocomplete index, `graph/ontology` |
| `describe_term(term, env=prod)` | One card per term: label, definition, domains and ranges (union domains read once, because UAT holds each twice), super- and sub-properties, register numbers, RCC flag, legal basis (`dct:source` resolved to the act's title in era-lex), concept scheme, the shapes that check it and whether SHACL ever applies them, deprecation | `graph/ontology`, `graph/shacl`, era-lex |
| `class_profile(class, register?)` | The properties a class carries, their ranges, which are coded and in which scheme, which sit one hop out (`era:etcs`, `era:contactLineSystem`, …), and cardinalities from the shapes: the slice of `ontology_schema` that a question needs | `graph/ontology`, `graph/shacl`, the RINF parameter catalogue |
| `concepts(scheme or property, lang=en)` | Concepts with labels and notations, flagged when they have no label, two `@en` preferred labels (13 OCR role concepts do) or are retired from their scheme | `graph/skos` |
| `shapes(target, env=prod\|uat)` | Node and property shapes on a class, property or shape, with severity and message. SPARQL constraints are rebuilt runnable from the `sh:declare`s. Shapes that no node shape lists are flagged, because SHACL never applies them (617 in rc.4) | `graph/shacl`, the UAT shapes file, the logic of `era-shacl-viewer.html` |
| `ontology_changes(since?, term?)`, phase 2, optional | What changed in a release, per term | `onto-changelog-structure/data/changelog.ttl` (a proposal itself; a local file until ERA publishes it) |

### Tools: register data

| Tool | Answers | Built from |
|---|---|---|
| `find_places(text or code, type?, country?, on=today)` | Operational points, sections, tunnels, primary locations and lines, one row per real-world identifier, with the window in force on the date and the infrastructure manager by name | `rinf-plus`, `OCR-KG` |
| `describe_place(place, on=today)` | Position (WKT, a `POINT` preferred, signed coordinates read), parameters with labels (retired codes shown as codes and flagged), tracks, dataset graph | `rinf-plus`, the value explorer's in-force logic |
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
| `era://ontology/{env}` | `graph/ontology` as Turtle, with its `owl:versionInfo` |
| `era://shapes/{env}` | The SHACL shapes of the environment |
| `era://skos/{scheme}` | One concept scheme |
| `era://catalogue/rinf-parameters` | The RINF parameter catalogue: number, property, hop, scheme, RCC and D2 flags |
| `era://queries/{set}/{name}` | The verified query sets with their measurements |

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
   | Section of line | (start, end) |
   | Track | `era:trackId` within its point |
   | Tunnel | `era:tunnelIdentification` |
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
   default is 200 rows, with a cursor for more and a CSV resource link beyond that. An answer that was cut says
   so.
7. **Gentle on the endpoint:**
   - queries run in two phases;
   - `VALUES` are chunked by 250, with at most 6 queries in flight per request and a cap across all requests;
   - the client times out at 110 s, under the server's 120 s;
   - release-bound graphs (ontology, SKOS, shapes) are cached by version;
   - a failed query is retried once, with backoff.
8. **Read-only.** Every query is parsed. Updates are refused, and so is `SERVICE` to anything other than
   `repository:` on the same host.
9. **Environments are explicit.** PROD is the default, and UAT, TST and dev are chosen per call. An answer from a
   test environment says so in its first line.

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

The HTML tools' query builders are JavaScript: port their queries as `.rq` templates, not their code. TypeScript
is the alternative if reusing that JavaScript matters more (see [open decisions](#open-decisions)).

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
    sparql.py             client: timeout, retry, concurrency cap, LIMIT, provenance
    readonly.py           the read-only check (rule 8), on rdflib's parse tree
    lint.py               the query rules as checks, for lint_sparql
    tools.py              the domain tools and their queries
    rules/, tools/        planned: one module per rule and per register, when tools.py grows
    queries/              planned: .rq templates, from scripts/assets/rcc, scripts/assets/routebook and the explorers
  tests/
    unit/                 lint rules, read-only checks, credentials, tools on mocked answers (no network)
    contract/             live, run by hand (ERA_LIVE=1): known answers that break when a reload changes the model
    eval/                 planned: questions with gold answers (see Testing and evaluation)
  evidence/               probe_native_mcp.py, which writes native_mcp.json
```

### Configuration

| Variable | Default | Meaning |
|---|---|---|
| `ERA_ENV` | `prod` | Default environment |
| `ERA_ENDPOINT_PROD`, `_UAT`, `_TST` | The three GraphDB hosts | Base URLs |
| `ERA_<ENV>[_<REPO>]_USER`, `…_PASSWORD`, `…_PASSWORD_FILE` | unset | Credentials for closed registers (EVR-KG), from the environment, a secret file or the OS keychain; never logged, never written to disk (see [Running it](#running-it)) |
| `ERA_MAX_ROWS` | `200` | Rows per `sparql` answer when the call gives no `max_rows` (no cursor yet) |
| `ERA_TIMEOUT_S` | `110` | Per query, under GraphDB's 120 s (httpx's timeout: per read, not in total) |
| `ERA_CONCURRENCY` | `6` | Queries in flight, across all requests |
| `ERA_CACHE_DIR` | `~/.cache/era-mcp` | Release files, by version (not used yet) |
| `ERA_TRANSPORT`, `ERA_PORT` | `stdio`, `8000` | `http` to serve Streamable HTTP |
| `ERA_ALLOW_SHARED_CREDENTIALS` | unset | `1` lets closed registers use the operator's credentials over HTTP |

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

  Today the 56 unit tests check each lint rule on a short query, the read-only check (updates and `SERVICE`
  refused, `<repository:…>` allowed), the LIMIT, credentials and the client on mocked answers. The recorded
  answers above are not in yet.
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

  Today the 7 contract tests run by hand (`ERA_LIVE=1`), not nightly. They check `0087`, the acronym "Adif",
  Köln Hbf, `era:maximumPermittedSpeed`, a code list, Regiolis types on UAT ERATV-KG, and that EVR-KG refuses
  anonymous reads. DB InfraGO's count and the ERADIS samples are not in.
- **Evaluation.**
  - **Questions.** Start from the 70 questions in `scripts/tests/ask-questions.json`, the set `era-ask.html` is
    tested on, which it reads correctly 68 times out of 70. Write a gold answer for each from the explorers'
    outputs, with its date.
  - **Runs.** Run one model three ways: GraphDB's MCP server only, era-mcp only, and both.
  - **Scores.** Record accuracy, answers that are wrong but stated with confidence, tool calls, tokens and time.
  - **Result.** The run is the evidence for ERA's decision.

## Phases

| Phase | Scope | Done when | Status, 29 December 2026 |
|---|---|---|---|
| 0: use what exists | The `claude mcp add` line above; the changes asked of ERA IT; a baseline evaluation with GraphDB's MCP server | The baseline score is recorded | In part: GraphDB's MCP server is measured ([evidence](evidence/native_mcp.json), 16 December 2026) and the changes are written below. Not done: the baseline evaluation |
| 1: minimum viable server, PROD, local | `find_terms`, `describe_term`, `class_profile`, `concepts`, `shapes`, `find_places`, `describe_place`, `organisation`, `sparql`, `lint_sparql`; the resources `registers`, `rules`, `catalogue` and `queries`; stdio | Unit and contract tests pass, and the evaluation beats the baseline on accuracy and on wrong-but-confident answers | Started on 22 December 2026: 6 of the 10 tools, `find_places` for operational points only, 2 of the 4 resources, stdio. Unit and contract tests pass; no evaluation yet |
| 2: registers and checks | `line`, `parameter_values`, `route_check`, `legal_act`, `vehicle_type`, `ec_documents`, `validate`, `ontology_changes`; UAT and TST; the prompts | Contract tests pass on UAT, and the per-point validity window is fixed in the RCC and route-book tools and in the server | Started early: `vehicle_types` on UAT ERATV-KG, UAT and TST chosen per call, 2 of the 5 prompts (`explain_parameter`, `organisation_profile`) |
| 3: hosted at ERA | Streamable HTTP, container, rate limits, metrics, OAuth for closed registers; listed with ERA's linked-data documentation | ERA runs it, and contract tests stay green through one release cycle | Not started. `ERA_TRANSPORT=http` serves Streamable HTTP on 127.0.0.1 only, with closed registers off |

### Phase 1, item by item

| Item | State | Missing |
|---|---|---|
| `find_terms` | Built | Concepts are not searched; it scans `graph/ontology` with `CONTAINS` instead of using the autocomplete index |
| `describe_term` | Built | The legal basis from era-lex and the sub-properties |
| `concepts` | Built | Concepts retired from their scheme are not flagged |
| `organisation` | Built, OCR-KG only | Sites and revocation dates; where the code appears in RINF, ERADIS-KG and VKM-KG |
| `sparql`, `lint_sparql` | Built | No byte cap and no LIMIT on CONSTRUCT and DESCRIBE; rules R2, R2b and R4 are not lint checks |
| `find_places` | In part, as `operational_points` | Sections, tunnels, primary locations and lines; names searched with their accents ("KOLN" does not find Köln) |
| `class_profile`, `shapes`, `describe_place` | Not started | |
| Resources `registers`, `rules` | Built | |
| Resources `catalogue`, `queries` | Not started | |
| Provenance (rule 5) | Built | The ontology version; the named graphs, given only for operational points |
| Bounded answers (rule 6) | In part | Output schemas (tools return untyped objects), cursors, a CSV resource past `max_rows` |
| Gentle on the endpoint (rule 7) | In part | `VALUES` chunks, the release-file cache (`ERA_CACHE_DIR`); a timed-out query is retried once, which doubles its cost |
| Environments (rule 9) | In part | dev: proposed above, but not in `config.py` |
| Evaluation | Not started | The questions with gold answers, and the runs |

### Next tasks

In order of priority, as of 29 December 2026.

| # | Task | Why | Done when |
|---|---|---|---|
| 1 | Cap every answer by size: read the response as a stream and stop at a byte limit (`ERA_MAX_BYTES`), and add a LIMIT to CONSTRUCT and DESCRIBE | A SELECT with a large LIMIT, or any CONSTRUCT, is read whole into memory before it is cut (rule 6). A hosted server cannot allow that | A unit test with a large mocked answer stops at the cap and reports `truncated`; a CONSTRUCT with no LIMIT is sent with one |
| 2 | Do not retry a query that timed out or failed after a long wait; give each call a total deadline | Today a heavy query costs GraphDB up to twice 120 s, and httpx's timeout is per read (rule 7) | Unit tests: one request on a read timeout; a retry only on a connection error or a quick 502, 503 or 504 |
| 3 | The baseline evaluation (phase 0) | Phases 0 and 1 are done only when the evaluation shows era-mcp does better | `tests/eval/` holds the 70 questions of `scripts/tests/ask-questions.json` with dated gold answers; one scored run with GraphDB's MCP server is recorded |
| 4 | Run the contract tests nightly, and add the missing known answers | Reloads change the model without notice | A scheduled workflow runs `ERA_LIVE=1 pytest tests/contract` on the open registers and opens an issue when one fails; DB InfraGO's count, `describe_term` and a `SERVICE <repository:OCR-KG>` join are checked |
| 5 | `find_places` beyond operational points, then `describe_place` | Phase 1 scope; places are most of the questions | Sections, tunnels, primary locations and lines by name or identifier, in force on a date, one row per identity key; accents ignored in names; contract tests on the 702 sections of the French example and on Croatia's lines |
| 6 | `class_profile` and `shapes` | `ontology_schema` is too large for one answer; shapes that no node shape lists are never applied | `class_profile(era:OperationalPoint)` fits one answer; `shapes` flags the unapplied shapes; a contract test checks both |
| 7 | The resources `catalogue` and `queries`, the release-file cache and the ontology version in the provenance | Phase 1 scope (rules 5 and 7) | `era://catalogue/rinf-parameters` is served from the catalogue the nightly job builds; every answer names the `owl:versionInfo` it read |
| 8 | The remaining rules as code: R2, R2b and R4 in `lint_sparql`, and R5 without a warning on a predicate bound earlier in the query | Rule 1 | Each has a function and a unit test from the era-graph skill |
| 9 | Output schemas and cursors | Rule 6; clients check typed answers | `tools/list` shows an output schema per tool; a unit test pages through 450 rows |
| 10 | dev in `config.py`, or out of the proposal | Rule 9 names it, the code does not have it | `ERA_ENDPOINT_DEV` and dev's registers, measured, are in `config.py`, or dev is removed from this README |
| 11 | What phase 3 needs first: a bind address (`ERA_HOST`), rate limits and OAuth in front of closed registers | Over HTTP the server listens on 127.0.0.1 only, and closed registers are off | A container serves the open registers; a closed register answers only to an authenticated client |

## What ERA IT would change on GraphDB's MCP server

1. **Answer caps.** Cap answers by rows and say so, instead of cutting at 256,000 characters with
   `isError: false`.
2. **Full-text search.** Turn it on for `ERA-Onto` and `OCR-KG`, and index the labels in `rinf-plus` (today
   "Köln" finds NUTS regions only).
3. **OCR-KG autocomplete.** Index `foaf:nick` so acronyms like "Adif" find their organisation.
4. **Similarity index (optional).** One on the ontology's labels and definitions would help questions of the
   form "which property says…".
5. **Anonymous access.** Confirm that anonymous MCP access on PROD is intended, and set a rate limit.
6. **Reloads.** Announce, with a date, any reload that changes IRIs or namespaces, so that a failing contract test
   can be told apart from a regression.
7. **Autocomplete for era-mcp.** Open GraphDB's autocomplete REST call to era-mcp, or confirm that era-mcp may use
   `autocomplete_iri_discovery_search`.

## Risks

| Risk | Mitigation |
|---|---|
| Reloads change the model without notice | Nightly contract tests; each rule carries the date it was verified; every answer reports the ontology version seen |
| The server loads ERA's GraphDB | Row caps, caching, two-phase queries, metrics; hosting next to GraphDB |
| Users trust a fluent wrong answer | Provenance, the queries shown, gaps stated; the evaluation counts wrong-but-confident answers |
| Two sources of truth, the skill and the server | `rules/` becomes the source; the skill points to it, and `era://rules` serves it |
| Test-environment data read as official | UAT and TST answers say so in their first line |
| No owner | Open decision 1 |

## Open decisions

1. **Ownership.** Who builds and hosts the server: start in this repository and hand over, or ERA from the start?
2. **Language.** Python (recommended) or TypeScript. The first version is Python.
3. **Back end.** era-mcp calls the SPARQL endpoints directly (recommended: its own timeouts and formats, and no
   256,000-character cut) or wraps GraphDB's MCP server. The first version calls them directly.
4. **UAT registers.** Which ones to serve before they reach PROD: ERATV, ERADIS, VKM. The first version serves
   UAT ERATV-KG through `vehicle_types`, and every UAT register through `sparql`.
5. **Closed registers.** The access model for EVR-KG. The first version reads credentials where the server
   starts, sends them only to the register they are for, and turns them off over HTTP. Hosting needs OAuth.
