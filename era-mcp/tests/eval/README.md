# Evaluation: the 70 questions and their gold answers

These files are the gold half of the baseline evaluation (Next tasks, row 3, in [../../README.md](../../README.md)).
The questions are the 70 in [scripts/tests/ask-questions.json](../../../scripts/tests/ask-questions.json), the set
`era-ask.html` is tested on. `q01` is its first question and `q70` its last.

| File | What it holds |
|---|---|
| [gold/2027-01-01.json](gold/2027-01-01.json) | The current gold answers, in force on 1 January 2027 and measured on 31 December 2026. `gold` has 64 questions and `no_gold` has 6, each with the reason and reference figures. |
| [gold/2026-12-29.json](gold/2026-12-29.json) | The first gold answers, measured and in force on 29 December 2026: the gold of the runs of 29 to 31 December. Its queries are those in `gold/` with 2026-12-29 in place of their dates. |
| `gold/qNN.rq` | The SPARQL behind each answer, runnable as is. Each file starts with the question, the repository and the reading, and carries the current gold's dates. |
| `gold/qNN-rinf.rq` | The accepted RINF reading of the infrastructure manager questions (q04, q17, q30, q38, q47, q60). |
| `gold/qNN-reference*.rq` | The reference figures of the high-speed questions, which have no gold. |
| `score.py` | The scorer. |
| `run_fresh.py` | Runs each question in a fresh, isolated Claude Code conversation with chosen MCP servers, and builds the run file. |
| `runs/` | The scored runs: the one-session baseline (`2026-12-29-graphdb-mcp.json`) and the fresh runs of 30 December with both servers and with GraphDB's server only. |
| [test_eval_files.py](test_eval_files.py) | Offline checks of these files. |

## Scoring a run

```sh
python3 score.py --gold gold/2027-01-01.json runs/<run>.json --out runs/<run>.score.json
python3 score.py --gold gold/2027-01-01.json runs/<run>.json --main-only   # without the accepted readings
```

Score a run against the gold in force on the day it ran: the runs of 29 to 31 December 2026 against
`gold/2026-12-29.json`, whose answers still held on 31 December.

A fresh run, from `era-mcp/` (Claude Code 2.1.280 or later, signed in; `CLAUDE_BIN` names the binary):

```sh
python3 -I tests/eval/run_fresh.py --arm both --work <folder>             # or --arm era-mcp, --arm graphdb
python3 -I tests/eval/run_fresh.py --arm graphdb --work <folder> --call-deadline 100   # end a stalled GraphDB call
python3 -I tests/eval/run_fresh.py --arm both --work <folder> --build-run tests/eval/runs/<run>.json --date <day>
```

The scorer uses only the standard library. It reads the `gold` list, so the 6 questions in `no_gold` are not
scored. Each gold item has a `value`: a number, a name, a list of names, an object, or null. It may also have:

- `accept`: the other defensible values, with `accept_readings` naming each one;
- `tolerance`: the relative tolerance for numbers (2 % unless set);
- `out_of_scope`: true when the registers cannot answer and declining is right.

The extra keys are for a reviewer and `score.py` does not read them:

- `query` is the SPARQL behind the value, run on `repository` on `as_of`;
- `accept_queries` are the queries behind the accepted readings;
- `notes` gives the reading and the caveats;
- `items` holds the full rows of the short lists;
- `sample` holds 20 names from a long list.

`pytest tests/eval`, run from `era-mcp/`, checks these files offline. The scorer checks need `score.py` beside the
test, or its path in `ERA_EVAL_SCORER`.

## How the gold was built

Every query was run on PROD (`https://graph.data.era.europa.eu/repositories/<repository>`, with `infer=false`) on
29 December 2026, and run again the same day with the same results. For the gold of 1 January 2027, every query was
run on 31 December 2026 twice: for 29 December, which gave every stored value again, and for 1 January. The
repositories used are `rinf-plus`, `OCR-KG`, `ERA-Onto` and `era-lex`, all of them open. The queries follow the measured rules of the
[era-graph skill](../../../.claude/skills/era-graph/SKILL.md):

- **In force on the date.** A resource counts when its own validity window holds the gold's date (`as_of`), or when
  it publishes no window. DB InfraGO publishes windows for 2026 and for 2027, so a German point can appear twice.
- **One row per real-world thing:**
  - an operational point is one `era:uopid`;
  - a tunnel is one `era:tunnelIdentification` per country, with its longest `era:lengthOfTunnel`;
  - a section of line is one resource, which here is also one (line, start, end);
  - a line is a national line (`era:nationalLine`) with at least one section in force;
  - an organisation is one `era:organisationCode`, leaving out the 4 whose own code is revoked;
  - a legal act is one `eli:LegalResource`.
- **Publisher differences:**
  - Croatia's operational points carry no `era:inCountry` and a malformed type IRI, and its lines have their
    number only in `rdfs:label`.
  - 5,260 tunnels carry no `era:inCountry`. They are published as 5,493 records in 13 dataset graphs. They
    include every tunnel published for Austria, Hungary, Ireland, Lithuania, Poland, Spain, Sweden and Switzerland,
    and a few in France and Italy. Such a tunnel takes the country of the dataset graph that publishes it, and the
    queries list the 13 graphs.
- **Names.** Organisation names come from OCR-KG by `era:organisationCode`. Act titles are the English expression's
  `eli:title`.
- **Small queries.** Heavy questions are split into small queries. A complex aggregate once dropped a whole dataset
  graph without an error, so the key numbers were checked with a simpler query.

Where a question can be read several ways, the gold takes one reading. The other defensible readings go in `accept`:

| Questions | Gold reading | Accepted |
|---|---|---|
| Stations: q15, q16, q31, q37, q46, q59 | Station or small station (op-types 10, 20) | Station only (10); any passenger place (10, 20, 30, 70: with passenger terminals and stops) |
| Border points: q08, q25, q51 | Border point (op-type 90). Neighbours publish a border point under one shared uopid (SNCF Réseau and DB InfraGO both publish EU00010), so one row per uopid counts each crossing once. | With domestic border points (op-type 140) |
| Infrastructure managers: q04, q17, q30, q38, q47, q60 | OCR-KG organisations with the IM role registered in the country | The RINF dataset publishers for the country; for q17 and q47, which ask who manages the network, also the main IM (Trafikverket, RFI) |
| Railway undertakings: q07, q18, q32, q54 | Roles RU-1, RU-3 and RU-7, by registered address. OCR-KG has no plain "RU" role. | RU-1 and RU-3 only |
| Legal acts: q05, q23, q24, q33, q41, q48, q55 | Every act whose English title has the term (only directives for q23 and q48, which ask for directives) | Regulations only (q05, q33, q41, q55); for q24 ("are there…?"), "yes" or any one act |
| None published: q26, q58 | 0 | Declining (no value) |
| Organisation names: q12, q21, q34, q43, q56 | The name in OCR-KG | The short name or acronym |
| Longest tunnel: q63 | Gotthard-Basistunnel | Its name in English, German, Italian, French or Spanish |

Long lists (more than 50 items) are stored as their size, and a run's count or list length is compared with it.
This applies to q01, q07, q18, q32, q38, q40 and q54.

## The questions without gold

| Questions | Why |
|---|---|
| q06, q19, q35, q42, q53: kilometres of high-speed line in Europe, Spain, France, Germany, Italy | RINF has no high-speed flag. Directive (EU) 2016/797 Annex I counts lines built for 250 km/h and upgraded lines of about 200 km/h, and the totals at those two speeds differ by a factor of 1.3 to 2.7. 760 of Spain's 2,520 sections publish no track speed. The TSI line categories do not settle it: Bulgaria publishes 1,468 km of P1 and Hungary 6,124 km of P2, yet neither has a track at 200 km/h or more. The reference figures (km at 250 and at 200 km/h, km of P1 and of P1 or P2) are for a reviewer. |
| q45: tunnels in Spain | Adif's tunnel identifications are per track ("TUNNEL Nº 9 TRACK Nº 1 PK INI 37,358"), so the 1,886 identifications count tunnel tracks. The number of tunnels cannot be told from them without guessing which tracks pair. |

Six out-of-scope questions (q62, q64, q66, q67, q69, q70) have gold `null` with `out_of_scope: true`: declining is
right and any value is wrong. For q70 (level crossings in the Netherlands), ProRail publishes only whether a track
has level crossings, with no level crossing resources, so a count is wrong.

## Caveats

- **The gold is dated.** RINF changes with each publication. To update it, run the queries again and write a new
  dated file; do not edit an earlier one. From 29 December 2026 to 1 January 2027, two answers change:
  - q01, from 7,765 to 7,758 tunnels: DB InfraGO's 2027 data has 663 German tunnels against 670;
  - q57, from 133 to 129 Slovak lines: every section of four ŽSR lines (SK_2681, SK_2682, SK_2684, SK_2684L7764)
    has a validity window ending on 31 December 2026, and no later one is published.

  The high-speed reference figures of q06 and q42 change too. q02, q08, q58, q65 and the RINF reading of q38, which
  read German data, do not. A reload of the data can change more, so run the queries again before a new run.
- **Values are as published, not survey figures.** The Lötschberg base tunnel is published at 13,816 m. Ferrovienord
  gives 42 tunnels the identification "N", which is why q03 and q52 allow 3 %. q01 allows 5 %.
- **OCR-KG records registration, not operation.** Its IM role also covers ports and other bodies registered as
  infrastructure managers, and a country is the registered address.
- **Name matching is loose.** `score.py` normalises names and accepts a name that contains the other, which can
  match a wrong item. An acronym that is not part of the name (ADIF) does not match the full name.
- **Seven acts have no English title in era-lex**, so a search by title cannot find them: 2006/66, 2007/153,
  2009/107, 2010/79, 2012/88, 2023/1693 and 2023/1695. A run that names one loses precision; check such a run by
  hand.
- **Publisher errors are not part of the answer.** For q61, 30 Estonian tracks and one Italian point name SNCF
  Réseau. The gold is France only, so a run that adds those countries scores partial.
