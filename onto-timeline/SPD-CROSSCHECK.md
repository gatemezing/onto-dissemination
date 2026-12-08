# Ontology roadmap to 2030: cross-check with ERA's SPD and regulatory deadlines

This note checks the domains in the release simulation ([`index.html`](index.html), defaults in
[`config.js`](config.js)) against two sources:
- the digitalisation work in ERA's **draft Single Programming Document 2027–2029** (Annex III of
  Management Board Decision 396, January 2026; "SPD" below);
- the **regulatory deadlines** to 2030 where the ERA ontology, the Telematics TSI or RINF plays a role.

Page numbers are those of the SPD PDF. The figures come from the simulation with the default settings,
unless a scenario is named.

## Summary

- **Coverage.**
  - All six original domains match work in the SPD. "European Instructions" is not named there; the
    closest items are the TSI OPE revision and digital operational communication.
  - The SPD names nine more pieces of ontology work. They are now in the simulation as domains, with the
    SPD's dates.
  - A tenth domain, *RINF parameters 2028*, is assumed by analogy with 2027.
  - One SPD item is still open (the digital timetable project). Six items are not ontology releases.
- **Forecast to 2030.**
  - 16 x releases, from v5.0.0 (8 March 2027) to v20.0.0 (23 December 2030): four a year.
  - One cadence break a year, caused by the June and December TEL TSI updates.
- **Regulatory deadlines.** With the default settings, all six deadlines that need a domain are met.
  - The tightest is ERA's second TSI recommendation milestone (end 2028): 12.9 weeks.
  - The capacity regulation ships in v6.0.0 (14 June 2027): 26 weeks before its first legal date.
- **The binding constraint is 2027.**
  - The SPD sets six ontology outputs for 2027, and only four x releases ship that year.
  - At one domain per x release, two outputs slip into 2028:
    - RINF parameters 2026: v9.0.0, 20 March 2028;
    - temporary capacity restrictions: v10.0.0, 26 June 2028.
  - Two domains per x release removes the slip.
- **Dates matter for the order.** Domains with no date (ISS, European Instructions, ERTMS blueprint) wait
  until December 2029 to June 2030 behind the SPD items. In list order instead, the NeTEx target and the
  2028 TSI milestone are missed.

## 1. Coverage: SPD items and domains

Status:
- *covered*: an original domain;
- *added*: a new domain in [`config.js`](config.js);
- *not a release*: SPD work that is not an ontology release;
- *to confirm*: still open.

An SPD output for 2027 is due by 31 December 2027, unless the SPD gives a month. A 2027–2029 ambition is
due by 31 December 2029.

| SPD item (page) | Domain in the simulation | Status | Due |
|---|---|---|---|
| Extend the ontology in telematics; NSPs (p. 16). Location reference data (PLC, SLC, retail codes) in the ERA KG, linked in RINF; change control management (p. 40) | TEL TSI update (every June and December) | covered | each June and December from 2027 |
| ERA ontology extension for the accessibility of infrastructure and rolling stock (p. 39); ERSAD delivery and maintenance (p. 15) | ERSAD | covered; due added | 31 Dec 2027 |
| ISS: Reference Manual v1, CSM ASLP service with the ISS pilot (p. 48). The annex aimed at a legally valid CSM ASLP ontology in its 2025 column, A6.5 (p. 122) | ISS | covered | none in the SPD |
| TSI OPE revision; digitalised operational communication (p. 15, 38) | European Instructions | covered in substance; the SPD does not use the name | none |
| Support the capacity regulation; digital tools compliant with the Telematics TSI (p. 22, 42) | Capacity regulation | covered | 14 Dec 2027, from the first deadline below |
| ERTMS blueprint reference finalised, for CEF and resilience funding (p. 42) | ERTMS blueprint | covered | none for the ontology |
| Ontology alignment with Transmodel, NeTEx and SIRI "by July" (p. 39) | Transmodel, NeTEx, SIRI | added | 30 Jun 2027 |
| Draft ontology for the available elements of the Digital Automatic Coupler (p. 39) | Digital Automatic Coupler | added | 31 Dec 2027 |
| RINF+ data provision updated with the parameters of ERA Recommendation 2026 (p. 39) | RINF parameters 2026 (ready 1 Jan 2027) | added | 31 Dec 2027 |
| Telematics components for temporary capacity restrictions, with the TSI OPE (p. 40) | Temporary capacity restrictions | added | 31 Dec 2027 |
| Semantic annotation of TSIs, for vehicle authorisation and the clean-up of national rules (p. 16) | TSI semantic annotation | added | 31 Dec 2029, or 31 Dec 2028 through the TSI milestone below |
| REG+: ERADIS, EVR, ERATV, OCR and VKM read and write to the Agency KG (p. 16, 39). The annex target of 100 % migration (A7.3, p. 124) was for 2025 | REG+ registers | added | 31 Dec 2029 |
| Multimodal freight terminals in the ontology (p. 16) | Multimodal freight terminals | added | 31 Dec 2029 |
| Safety elements for future systems in the common ontology of the registers (p. 16) | Safety elements, future systems | added | 31 Dec 2029 |
| Military mobility: EVR adaptation, dual-use vehicles, pending the regulation (p. 14, 42) | Military mobility (ready from 1 Jan 2028, assumed) | added | none |
| TSI revision: recommendation milestones at the end of 2026, the end of 2028 and after 2030 (p. 13); the 2028 TSI package (p. 15) | Deadlines below. *RINF parameters 2028* (ready 1 Jan 2029) is assumed by analogy with 2027 | added (assumed) | 31 Dec 2029 |
| Outputs of the "comprehensive dynamic digital timetable" project, per its contribution agreement (p. 39) | none | **to confirm**: the SPD does not list the outputs | — |
| One legislative instrument for the data requirements (p. 16) | none | not a release: a legislative proposal. It may change RINF and register dates later | — |
| Data-quality dashboard (p. 16, 40); KG availability above 95 % (p. 39); web apps for reference codes and self-assessment; notification system (p. 40) | none | not a release: applications and operations | — |

## 2. Regulatory deadlines to 2030

The deadlines are in [`config.js`](config.js) as `deadlines`. A deadline names the domains that must ship
before it, which makes each domain due by that date.

Columns:
- **Margin:** the time between the delivering release and the date.
- **In force:** the ontology version on the date.
- **Check:**
  - *legal text*: read article by article in [`../capacity-regulation`](../capacity-regulation/README.md);
  - *SPD*: from the SPD;
  - *secondary*: not yet checked against the legal text.

| Date | Deadline | Legal basis | Role | Needs | Delivered (default plan) | Margin | In force | Check |
|---|---|---|---|---|---|---|---|---|
| 2 Mar 2026 | Telematics TSI in force; replaces TAP and TAF | Impl. Reg. (EU) 2026/253 | TEL TSI | — | before the simulation | — | — | secondary |
| 12 Jun 2026 | Capacity regulation applies (governance; Art. 7, 46, 49) | Reg. (EU) 2026/1184, Art. 81 | ontology, RINF | — | before the simulation | — | — | legal text |
| 31 Dec 2026 | TSI revision: first recommendation milestone | EC request, SPD p. 13 | ontology, RINF | — | reference | — | v4.0.1 | SPD |
| 14 Dec 2027 | First capacity strategy, X–36 before the 2031 timetable | Reg. 2026/1184, Art. 18, Annex I | ontology, RINF | Capacity regulation | v6.0.0, 14 Jun 2027 | 26.1 weeks | v8.0.0 | legal text |
| 31 Dec 2027 | Digital tools for capacity, aligned with RINF (also Art. 29(2), 30(1), 50) | Reg. 2026/1184, Art. 66, 81 | ontology, RINF | Capacity regulation | v6.0.0 | 28.6 weeks | v8.0.0 | legal text |
| 1 Dec 2028 | MMTIS: dynamic travel data on the national access points (NeTEx, SIRI) | Del. Reg. (EU) 2024/490 | ontology | Transmodel, NeTEx, SIRI | v5.0.0, 8 Mar 2027 | 90.6 weeks | v11.0.4 | secondary |
| 31 Dec 2028 | TSI revision: second milestone (2028 package) | EC request, SPD p. 13, 15 | ontology, RINF | TSI semantic annotation (assumed link) | v11.0.0, 2 Oct 2028 | **12.9 weeks** | v12.0.0 | SPD |
| 1 Jan 2029 | Information about capacity | Reg. 2026/1184, Art. 10(1)–(2), 81 | ontology, RINF | Capacity regulation | v6.0.0 | 81 weeks | v12.0.0 | legal text |
| 14 Dec 2030 | Capacity regulation in full (Chapters II and III); RFC Regulation 913/2010 repealed | Reg. 2026/1184, Art. 80, 81 | ontology, RINF | Capacity regulation | v6.0.0 | 183 weeks | v19.1.2 | legal text |
| 31 Dec 2030 | ERTMS on the TEN-T core network | Reg. (EU) 2024/1679 | RINF | — | reference | — | v20.0.0 | secondary |

Two consequences:
- **`era:freightCorridor`.** It should be deprecated after 14 December 2030, not before (finding B4 of
  the capacity-regulation analysis). The first x release after that date is **v20.0.0, 23 December 2030**.
- **Telematics TSI and RINF.**
  - No dated obligation for 2027–2030 was found in Regulation (EU) 2026/253 or in the RINF Regulation
    (EU) 2019/777.
  - The June and December TEL TSI updates are a working assumption, not a legal date.
  - RINF changes arrive through the TSI revision: the 2026 recommendation, then the 2028 package.

## 3. Forecast to 2030 (default settings)

| x release | Date | New domain | TEL TSI update | x gap |
|---|---|---|---|---|
| v5.0.0 | 8 Mar 2027 | Transmodel, NeTEx, SIRI | | |
| v6.0.0 | 14 Jun 2027 | Capacity regulation | June 2027 | |
| v7.0.0 | 20 Sep 2027 | ERSAD | | |
| v8.0.0 | 13 Dec 2027 | Digital Automatic Coupler | December 2027 | 12 weeks ⚠ |
| v9.0.0 | 20 Mar 2028 | RINF parameters 2026 (late ⚠) | | |
| v10.0.0 | 26 Jun 2028 | Temporary capacity restrictions (late ⚠) | June 2028 | |
| v11.0.0 | 2 Oct 2028 | TSI semantic annotation | | |
| v12.0.0 | 11 Dec 2028 | REG+ registers | December 2028 | 10 weeks ⚠ |
| v13.0.0 | 19 Mar 2029 | Multimodal freight terminals | | |
| v14.0.0 | 25 Jun 2029 | Safety elements, future systems | June 2029 | |
| v15.0.0 | 1 Oct 2029 | RINF parameters 2028 | | |
| v16.0.0 | 10 Dec 2029 | ISS | December 2029 | 10 weeks ⚠ |
| v17.0.0 | 18 Mar 2030 | European Instructions | | |
| v18.0.0 | 24 Jun 2030 | ERTMS blueprint | June 2030 | |
| v19.0.0 | 30 Sep 2030 | Military mobility | | |
| v20.0.0 | 23 Dec 2030 | — | December 2030 | 12 weeks ⚠ |

Each year has 4 x and 3 y releases (4 y in 2030), and 18 or 19 z releases.

## 4. Scenarios

Each scenario changes the default settings as described. Every one serves all eight TEL TSI updates on
time, except F.

| Scenario | SPD outputs late | Deadlines missed | Smallest margin | x gaps outside 14–16 weeks |
|---|---|---|---|---|
| **A. Default:** one domain per x, earliest due date first | 2: RINF 2026 (Mar 2028), temporary capacity restrictions (Jun 2028) | none | 12.9 weeks | 1 a year |
| B. As A, in list order (original domains first) | 7, among them NeTEx (Jun 2028) and DAC (Oct 2028) | 2028 TSI milestone (25 weeks late) | — | 1 a year |
| C. Two domains per x | none; all ship by Oct 2028, except RINF parameters 2028 (Mar 2029, once ready) | none | 40 weeks | 1 a year |
| D. x every 12–16 weeks | the same 2 as A | none | 16.9 weeks | **0** |
| E. As A, with a 13-week lead (the sector needs a quarter to adopt a release) | 3: A's 2, plus TSI semantic annotation | 2028 TSI milestone (by one day) | — | 1 a year |
| F. Keep the x cadence; updates wait | 3, plus military mobility not scheduled | none | 6.9 weeks | 0, but 4 TEL updates late and December 2030 not served |
| **G. x every 12–16 weeks, two per x, 13-week lead** | **none** | **none** | 29 weeks | **0** |

## 5. Recommendations

1. **Plan for two domains in the 2027 x releases**, as in scenarios C and G. Another option is to ship the
   RINF 2026 parameters, which are probably additive, in a y release. That is a policy choice for the
   release process.
   - The simulation has one setting for the whole period. With two per x throughout, everything but the
     RINF 2028 parameters ships by October 2028, and the later majors carry only the TEL TSI updates. Read
     C as an upper bound.
2. **Give ISS, European Instructions and the ERTMS blueprint target dates.** Without them, ordering by due
   date puts them last, between December 2029 and June 2030.
3. **Take x every 12–16 weeks** if fixed June and December updates stay. It removes the yearly cadence
   break and changes no deadline.
4. **Check three dates against the legal text:**
   - the Telematics TSI dates (2026/253);
   - MMTIS 1 December 2028 (2024/490);
   - TEN-T ERTMS core network 2030 (2024/1679).

   EUR-Lex refused automated reads for this check, so these dates come from secondary sources.
5. **Confirm the ontology outputs of the digital timetable project.** They may belong to the capacity
   regulation domain or to the NeTEx domain.
6. **Deprecate `era:freightCorridor` in the first x release after 14 December 2030** (v20.0.0 in this
   plan), and add a scope note now.

## Limits

- The SPD is a draft; the adopted SPD may change the outputs or their years.
- 2027 outputs are read as due by the end of 2027, and 2027–2029 ambitions as due by the end of 2029.
- Each domain takes one slot in an x release; the simulation does not model effort.
- The capacity regulation dates come from the article-by-article analysis in
  [`../capacity-regulation`](../capacity-regulation/README.md) (Art. 18, 66, 80, 81 and Annex I).
- The link between TSI semantic annotation and the 2028 milestone is an assumption, and so is the
  *RINF parameters 2028* domain.

## Sources

- ERA, draft Single Programming Document 2027–2029, Annex III to MB Decision 396:
  [PDF](https://www.era.europa.eu/sites/default/files/2026-01/annex%20iii%20mb%20decision%20396%20-%20spd%202027-2029.pdf),
  [decision page](https://www.era.europa.eu/content/decision-ndeg-396-management-board-european-union-agency-railways-adopting-statement).
- Regulation (EU) 2026/1184 on railway infrastructure capacity: analysis in
  [`../capacity-regulation/README.md`](../capacity-regulation/README.md).
- Commission Implementing Regulation (EU) 2026/253 (Telematics TSI):
  [EUR-Lex](https://eur-lex.europa.eu/eli/reg_impl/2026/253/oj).
- Commission Delegated Regulation (EU) 2024/490 (MMTIS):
  [EUR-Lex](https://eur-lex.europa.eu/eli/reg_del/2024/490/oj).
- Regulation (EU) 2024/1679 (TEN-T guidelines): [EUR-Lex](https://eur-lex.europa.eu/eli/reg/2024/1679/oj).
- ERA closure dates [2025–2026](https://www.era.europa.eu/content/era-2025-2026-closure-dates) and
  [2026–2027](https://www.era.europa.eu/content/era-2026-2027-closure-dates).
