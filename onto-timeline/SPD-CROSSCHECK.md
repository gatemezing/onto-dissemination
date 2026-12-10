# Ontology roadmap to 2030: cross-check with ERA's SPD and regulatory deadlines

This note checks the domains in the release simulation ([`index.html`](index.html), defaults in
[`config.js`](config.js)) against two sources:
- the digitalisation work in ERA's **draft Single Programming Document 2027–2029** (Annex III of
  Management Board Decision 396, January 2026; "SPD" below);
- the **regulatory deadlines** to 2030 where the ERA ontology, the Telematics TSI or RINF plays a role.

Page numbers are those of the SPD PDF. The figures come from the simulation with the default settings,
unless a scenario is named. The defaults include the release plan for 2027 and 2028:

| Version | When | Brings in |
|---|---|---|
| v4.1.0 | around mid-March 2027 | TEL TSI XSD updates |
| v4.2.0 | around mid-August 2027 | the June 2027 TEL TSI XSD updates; Transmodel, NeTEx and SIRI |
| v4.3.0 | (no date given) | ERSAD |
| v4.4.0 | around 29 November 2027 | RINF parameters 2026; temporary capacity restrictions |
| v5.0.0-rc.1 | 4 weeks before v5.0.0 | release candidate: the draft of the Digital Automatic Coupler |
| v5.0.0 | by 31 December 2027 | military mobility (the EVR adaptation) |
| v6.0.0 | by mid-2028 | TSI semantic annotation |
| v6.1.0 | by 30 June 2028 | ISS |

From December 2027, each TEL TSI update ships in a y release two months after its publication.

The capacity regulation is not an ontology release: it does not change the ontology.

## Summary

- **Coverage.**
  - The user's domains match work in the SPD. "European Instructions" is not named there; the closest
    items are the TSI OPE revision and digital operational communication.
  - The SPD names nine more pieces of ontology work. They are in the simulation as domains, with the
    SPD's dates.
  - A tenth domain, *RINF parameters 2028*, is assumed by analogy with 2027.
  - One SPD item is still open (the digital timetable project). Six items are not ontology releases.
- **2027.**
  - The four v4 releases ship on 8 March, 9 August, 20 September and 29 November 2027.
  - The release candidate v5.0.0-rc.1 ships on 15 November, and **v5.0.0 on 13 December 2027**, 55 weeks
    after v4.0.0.
  - 13 December is the last train of 2027: ERA is closed from 23 December, and the train of 27 December
    moves to 3 January 2028. So v4.4.0 moves from mid-December to the train before, 29 November.
- **2028 to 2030.**
  - v6.0.0 ships on 20 March 2028, and v6.1.0 (ISS) on 2 May 2028, both before their 30 June date.
  - Then 4 majors a year, up to v16.0.0 on 9 December 2030.
  - After v5.0.0, every x gap keeps the 14–16 week cadence.
- **Late items.**
  - Of the SPD outputs for 2027, only Transmodel, NeTEx and SIRI is late: it ships in v4.2.0, 6 weeks after
    "by July" (read as 30 June).
  - The Digital Automatic Coupler has its draft in v5.0.0-rc.1 (15 November) and ships in v5.0.0
    (13 December).
  - Temporary capacity restrictions ships in v4.4.0.
  - The six TEL TSI updates from December 2027 to June 2030 all ship on time, two months after
    publication. One of their y releases (v11.1.0, August 2029) comes 4 weeks after an x release.
- **Regulatory deadlines.**
  - Two deadlines need a domain, and both are met:
    - MMTIS, by v4.2.0, with 68.6 weeks to spare;
    - ERA's 2028 TSI milestone, by v6.0.0, with 40.9 weeks.
  - The capacity regulation's dates stay as reference dates for RINF.

## 1. Coverage: SPD items and domains

Status:
- *covered*: one of the user's domains;
- *added*: a new domain in [`config.js`](config.js);
- *not a release*: work that is not an ontology release;
- *to confirm*: still open.

An SPD output for 2027 is due by 31 December 2027, unless the SPD gives a month. A 2027–2029 ambition is
due by 31 December 2029.

| SPD item (page) | Domain in the simulation | Status | Due; release |
|---|---|---|---|
| Extend the ontology in telematics; NSPs (p. 16). Location reference data (PLC, SLC, retail codes) in the ERA KG, linked in RINF; change control management (p. 40) | TEL TSI XSD updates (v4.1.0); TEL TSI XSD, June 2027 (v4.2.0); TEL TSI update every June and December from December 2027, in a y release two months later | covered | v4.1.0, 8 Mar 2027; v4.2.0, 9 Aug 2027; then v5.1.0, 21 Feb 2028, and every six months |
| ERA ontology extension for the accessibility of infrastructure and rolling stock (p. 39); ERSAD delivery and maintenance (p. 15) | ERSAD | covered | 31 Dec 2027; v4.3.0, 20 Sep 2027 |
| ISS: Reference Manual v1, CSM ASLP service with the ISS pilot (p. 48). The annex aimed at a legally valid CSM ASLP ontology in its 2025 column, A6.5 (p. 122) | ISS | covered | 30 Jun 2028 (fixed release v6.1.0); v6.1.0, 2 May 2028 |
| TSI OPE revision; digitalised operational communication (p. 15, 38) | European Instructions | covered in substance; the SPD does not use the name | none; v10.0.0, Apr 2029 |
| Support the capacity regulation; digital tools compliant with the Telematics TSI (p. 22, 42) | none | not a release: the capacity regulation does not change the ontology. Its RINF dates are kept for reference | — |
| ERTMS blueprint reference finalised, for CEF and resilience funding (p. 42) | ERTMS blueprint | covered | none; v11.0.0, Jul 2029 |
| Ontology alignment with Transmodel, NeTEx and SIRI "by July" (p. 39) | Transmodel, NeTEx, SIRI | added | 30 Jun 2027; v4.2.0, 9 Aug 2027 (**late**) |
| Draft ontology for the available elements of the Digital Automatic Coupler (p. 39) | Digital Automatic Coupler | added | 31 Dec 2027; draft in v5.0.0-rc.1, 15 Nov 2027; v5.0.0, 13 Dec 2027 |
| RINF+ data provision updated with the parameters of ERA Recommendation 2026 (p. 39) | RINF parameters 2026 (ready 1 Jan 2027) | added | 31 Dec 2027; v4.4.0, 29 Nov 2027 |
| Telematics components for temporary capacity restrictions, with the TSI OPE (p. 40) | Temporary capacity restrictions | added | 31 Dec 2027; v4.4.0, 29 Nov 2027 |
| Semantic annotation of TSIs, for vehicle authorisation and the clean-up of national rules (p. 16) | TSI semantic annotation | added | 30 Jun 2028 (fixed release v6.0.0), and 31 Dec 2028 through the TSI milestone below; v6.0.0, 20 Mar 2028 |
| REG+: ERADIS, EVR, ERATV, OCR and VKM read and write to the Agency KG (p. 16, 39). The annex target of 100 % migration (A7.3, p. 124) was for 2025 | REG+ registers | added | 31 Dec 2029; v6.0.0, Mar 2028 |
| Multimodal freight terminals in the ontology (p. 16) | Multimodal freight terminals | added | 31 Dec 2029; v7.0.0, Jun 2028 |
| Safety elements for future systems in the common ontology of the registers (p. 16) | Safety elements, future systems | added | 31 Dec 2029; v8.0.0, Oct 2028 |
| Military mobility: EVR adaptation, dual-use vehicles, pending the regulation (p. 14, 42) | Military mobility | added | 31 Dec 2027 (fixed release v5.0.0; the SPD gives no date); v5.0.0, 13 Dec 2027 |
| TSI revision: recommendation milestones at the end of 2026, the end of 2028 and after 2030 (p. 13); the 2028 TSI package (p. 15) | Deadlines below. *RINF parameters 2028* (ready 1 Jan 2029) is assumed by analogy with 2027 | added (assumed) | 31 Dec 2029; v9.0.0, Jan 2029 |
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

| Date | Deadline | Legal basis | Role | Needs | Delivered | Margin | In force | Check |
|---|---|---|---|---|---|---|---|---|
| 2 Mar 2026 | Telematics TSI in force; replaces TAP and TAF | Impl. Reg. (EU) 2026/253 | TEL TSI | — | before the simulation | — | — | secondary |
| 31 Dec 2026 | TSI revision: first recommendation milestone | EC request, SPD p. 13 | ontology, RINF | — | reference | — | v4.0.1 | SPD |
| 31 Dec 2027 | Digital tools for capacity, aligned with RINF | Reg. (EU) 2026/1184, Art. 66, 81 | RINF | — | reference: no ontology release | — | v5.0.0 | legal text |
| 1 Dec 2028 | MMTIS: dynamic travel data on the national access points (NeTEx, SIRI) | Del. Reg. (EU) 2024/490 | ontology | Transmodel, NeTEx, SIRI | v4.2.0, 9 Aug 2027 | 68.6 weeks | v8.1.1 | secondary |
| 31 Dec 2028 | TSI revision: second milestone (2028 package) | EC request, SPD p. 13, 15 | ontology, RINF | TSI semantic annotation (assumed link) | v6.0.0, 20 Mar 2028 | 40.9 weeks | v8.1.2 | SPD |
| 14 Dec 2030 | Capacity regulation in full; rail freight corridor Regulation 913/2010 repealed | Reg. 2026/1184, Art. 80, 81 | RINF | — | reference | — | v16.0.0 | legal text |
| 31 Dec 2030 | ERTMS on the TEN-T core network | Reg. (EU) 2024/1679 | RINF | — | reference | — | v16.0.1 | secondary |

Two consequences:
- **`era:freightCorridor`.** The RINF parameter loses its legal basis on 14 December 2030. v16.0.0 ships
  five days before that, on 9 December 2030. Deprecate the parameter in the first x release after the
  repeal, **v17.0.0 around 17 March 2031**, and not before (finding B4 of the capacity-regulation
  analysis). That release is beyond the 2030 horizon; the app shows it with *Show years up to* set to 2031.
- **Telematics TSI and RINF.**
  - No dated obligation for 2027–2030 was found in Regulation (EU) 2026/253 or in the RINF Regulation
    (EU) 2019/777.
  - The TEL TSI dates in the plan come from the planned release dates: a y release two months after each
    June and December publication.
  - RINF changes arrive through the TSI revision: the 2026 recommendation (in v4.4.0), then the 2028
    package.

## 3. Forecast to 2030 (default settings)

The table lists the x releases, the fixed and candidate releases, and the y releases that ship a TEL TSI
update. The other y releases and the z releases are in the app.

| Release | Date | New domains | TEL TSI update | Note |
|---|---|---|---|---|
| v4.1.0 | 8 Mar 2027 | TEL TSI XSD updates | (XSD) | fixed, around mid-March: 8 and 22 March are equally near |
| v4.2.0 | 9 Aug 2027 | TEL TSI XSD of June 2027; Transmodel, NeTEx, SIRI (late) | (XSD, June 2027) | fixed, around mid-August |
| v4.3.0 | 20 Sep 2027 | ERSAD | | fixed; 6 weeks after v4.2.0 |
| v5.0.0-rc.1 | 15 Nov 2027 | draft: Digital Automatic Coupler | | release candidate, 4 weeks before v5.0.0 |
| v4.4.0 | 29 Nov 2027 | RINF parameters 2026; temporary capacity restrictions | | fixed |
| v5.0.0 | 13 Dec 2027 | Military mobility; Digital Automatic Coupler | | fixed, by 31 Dec 2027; 55 weeks after v4.0.0 ⚠ |
| v5.1.0 | 21 Feb 2028 | | December 2027 | y |
| v6.0.0 | 20 Mar 2028 | TSI semantic annotation; REG+ registers | | fixed, by 30 Jun 2028 |
| v6.1.0 | 2 May 2028 | ISS | | fixed, by 30 Jun 2028; y, 1 May moved to 2 May (Labour Day) |
| v7.0.0 | 26 Jun 2028 | Multimodal freight terminals | | |
| v7.1.0 | 21 Aug 2028 | | June 2028 | y |
| v8.0.0 | 2 Oct 2028 | Safety elements, future systems | | |
| v9.0.0 | 8 Jan 2029 | RINF parameters 2028 | | |
| v9.1.0 | 19 Feb 2029 | | December 2028 | y |
| v10.0.0 | 16 Apr 2029 | European Instructions | | |
| v11.0.0 | 23 Jul 2029 | ERTMS blueprint | | |
| v11.1.0 | 20 Aug 2029 | | June 2029 | y, 4 weeks after v11.0.0 ⚠ |
| v12.0.0 | 29 Oct 2029 | — | | the queue is empty |
| v13.0.0 | 18 Feb 2030 | — | December 2029 | the update's train is this x release |
| v14.0.0 | 27 May 2030 | — | | |
| v14.2.0 | 19 Aug 2030 | | June 2030 | y |
| v15.0.0 | 2 Sep 2030 | — | | |
| v16.0.0 | 9 Dec 2030 | — | | |

Majors per year: 1 in 2027, 3 in 2028, 4 in 2029 and 4 in 2030. The December 2030 update is due in
February 2031, beyond the horizon.

## 4. Scenarios

Each scenario changes the default settings as described. In every one, the fixed releases and the
release candidate ship at their dates, v5.0.0 ships on 13 December 2027, and Transmodel is the only late
domain.

| Scenario | Smallest margin | x gaps outside 14–16 weeks (after v5.0.0) | Short y gaps | TEL TSI updates late | Note |
|---|---|---|---|---|---|
| **A. Default:** one domain per x, earliest due date first | 40.9 weeks | 0 | 1 | 0 | |
| B. As A, in list order | 40.9 weeks | 0 | 1 | 0 | the DAC's final moves to v7.0.0 (June 2028); its draft is still in time |
| C. Two domains per x | 40.9 weeks | 0 | 1 | 0 | every domain is in by v7.0.0 (June 2028), except RINF parameters 2028 (ready in 2029) |
| D. x every 12–16 weeks | 42.9 weeks | 0 | **0** | 0 | 4 majors in 2028; v17.0.0 in 2030 |
| E. As A, with a 13-week lead | 27.9 weeks | 0 | 1 | 0 | |
| F. Keep the cadence; updates wait | 40.9 weeks | 0 | 0 | **4 of 6** | |
| G. x every 12–16 weeks, two per x, 13-week lead | 29.9 weeks | 0 | 0 | 0 | |
| H. An x release every June and December (the earlier rule) | 40.9 weeks | **3** (10–12 weeks) | 0 | 0 | |

No scenario misses a regulatory deadline.

## 5. Recommendations

1. **Transmodel, NeTEx and SIRI** is the one SPD output for 2027 still late. v4.2.0 in mid-August is
   6 weeks after the SPD's "by July".
   - Either move the alignment to an earlier release, or record that the SPD output slips to August.
   - MMTIS (1 December 2028) is met either way.
2. **v5.0.0 has no slack.** 13 December is the last train of 2027. If v5.0.0 slips by one train, it ships
   on 3 January 2028 and misses "by the end of 2027". If that is a hard date, plan v5.0.0 itself earlier.
3. **Military mobility.** The SPD gives no date (p. 14, 42: pending the regulation); the end of 2027 is the
   plan's own target. Check the EVR changes against the regulation once it is adopted.
4. **The DAC ships twice in 2027:** as a draft in v5.0.0-rc.1 (15 November), and in v5.0.0 itself.
   v5.0.0 takes it because each major also takes the next domain in the queue.
   - If the DAC should stay a draft until 2028, give it a ready date in 2028. It then ships in v6.0.0
     (20 March 2028) and still counts as on time through its draft.
   - In that case, consider naming the candidate after the release it previews (v6.0.0-rc.1) and giving
     it its own date in 2027.
5. **The short y gap in August 2029** (v11.1.0, 4 weeks after v11.0.0) goes away with x every 12–16 weeks
   (scenario D), which also adds a fourth major in 2028.
6. **Give European Instructions and the ERTMS blueprint target dates.** Without them, they come after the
   dated domains, in April and July 2029.
7. **Check three dates against the legal text:**
   - the Telematics TSI dates (2026/253);
   - MMTIS 1 December 2028 (2024/490);
   - TEN-T ERTMS core network 2030 (2024/1679).

   EUR-Lex refused automated reads for this check.
8. **Confirm the ontology outputs of the digital timetable project.**
9. **Deprecate `era:freightCorridor` in v17.0.0** (around March 2031), the first major after the repeal,
   and add a scope note now.

## Limits

- The SPD is a draft; the adopted SPD may change the outputs or their years.
- 2027 outputs are read as due by the end of 2027, and 2027–2029 ambitions as due by the end of 2029.
  "By July" is read as 30 June.
- Each domain takes one slot in a release; the simulation does not model effort.
- TEL TSI XSD updates are assumed to be published in June and December; each y release targets the
  15th of the month two months later, as v4.2.0 does in 2027.
- A release candidate takes no train slot. It is dated 4 weeks before its release unless it has its own
  date.
- The capacity regulation dates come from the article-by-article analysis in
  [`../capacity-regulation`](../capacity-regulation/README.md) (Art. 66, 80, 81).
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
