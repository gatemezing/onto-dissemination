# Ontology roadmap to 2030: cross-check with ERA's SPD and regulatory deadlines

This note checks the domains in the release simulation ([`index.html`](index.html), defaults in
[`config.js`](config.js)) against two sources:
- the digitalisation work in ERA's **draft Single Programming Document 2027–2029** (Annex III of
  Management Board Decision 396, January 2026; "SPD" below);
- the **regulatory deadlines** to 2030 where the ERA ontology, the Telematics TSI or RINF plays a role.

Page numbers are those of the SPD PDF. The figures come from the simulation with the default settings,
unless a scenario is named. The defaults include the release plan for 2027:

| Version | When | Brings in |
|---|---|---|
| v4.1.0 | around mid-March | TEL TSI XSD updates |
| v4.2.0 | around mid-August | the June 2027 TEL TSI XSD updates; Transmodel, NeTEx and SIRI |
| v4.3.0 | (no date given) | ERSAD |
| v4.4.0 | around mid-December | RINF parameters 2026 |

The capacity regulation is not an ontology release: it does not change the ontology.

## Summary

- **Coverage.**
  - The user's domains match work in the SPD. "European Instructions" is not named there; the closest
    items are the TSI OPE revision and digital operational communication.
  - The SPD names nine more pieces of ontology work. They are in the simulation as domains, with the
    SPD's dates.
  - A tenth domain, *RINF parameters 2028*, is assumed by analogy with 2027.
  - One SPD item is still open (the digital timetable project). Six items are not ontology releases.
- **2027 is all v4.**
  - The four fixed releases ship on 8 March, 9 August, 20 September and 13 December 2027, all at their
    planned dates.
  - No x release can ship before v4.4.0, so the first major, v5.0.0, ships on **3 January 2028**, after
    the year-end closure. That is 58 weeks after v4.0.0.
  - Then come 4 or 5 majors a year, up to v17.0.0 on 23 December 2030.
- **Late items.**
  - Three SPD outputs for 2027 are late:
    - Transmodel, NeTEx and SIRI ships in v4.2.0, 6 weeks after "by July" (read as 30 June);
    - the Digital Automatic Coupler ships in v5.0.0, 3 January 2028;
    - temporary capacity restrictions ships in v6.0.0, 18 April 2028.
  - The December 2027 TEL TSI update is 3 days late, in v5.0.0.
  - No scenario fixes this, because no major ships in 2027 in any of them. See the recommendations.
- **Regulatory deadlines.**
  - Two deadlines need a domain, and both are met:
    - MMTIS, by v4.2.0, with 68.6 weeks to spare;
    - ERA's 2028 TSI milestone, by v7.0.0, with 26.9 weeks.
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
| Extend the ontology in telematics; NSPs (p. 16). Location reference data (PLC, SLC, retail codes) in the ERA KG, linked in RINF; change control management (p. 40) | TEL TSI XSD updates (v4.1.0); TEL TSI XSD, June 2027 (v4.2.0); TEL TSI update every June and December from December 2027 | covered | v4.1.0, 8 Mar 2027; v4.2.0, 9 Aug 2027 |
| ERA ontology extension for the accessibility of infrastructure and rolling stock (p. 39); ERSAD delivery and maintenance (p. 15) | ERSAD | covered | 31 Dec 2027; v4.3.0, 20 Sep 2027 |
| ISS: Reference Manual v1, CSM ASLP service with the ISS pilot (p. 48). The annex aimed at a legally valid CSM ASLP ontology in its 2025 column, A6.5 (p. 122) | ISS | covered | none; v12.0.0, Oct 2029 |
| TSI OPE revision; digitalised operational communication (p. 15, 38) | European Instructions | covered in substance; the SPD does not use the name | none; v13.0.0, Dec 2029 |
| Support the capacity regulation; digital tools compliant with the Telematics TSI (p. 22, 42) | none | not a release: the capacity regulation does not change the ontology. Its RINF dates are kept for reference | — |
| ERTMS blueprint reference finalised, for CEF and resilience funding (p. 42) | ERTMS blueprint | covered | none; v14.0.0, Mar 2030 |
| Ontology alignment with Transmodel, NeTEx and SIRI "by July" (p. 39) | Transmodel, NeTEx, SIRI | added | 30 Jun 2027; v4.2.0, 9 Aug 2027 (**late**) |
| Draft ontology for the available elements of the Digital Automatic Coupler (p. 39) | Digital Automatic Coupler | added | 31 Dec 2027; v5.0.0, 3 Jan 2028 (**late**) |
| RINF+ data provision updated with the parameters of ERA Recommendation 2026 (p. 39) | RINF parameters 2026 (ready 1 Jan 2027) | added | 31 Dec 2027; v4.4.0, 13 Dec 2027 |
| Telematics components for temporary capacity restrictions, with the TSI OPE (p. 40) | Temporary capacity restrictions | added | 31 Dec 2027; v6.0.0, 18 Apr 2028 (**late**) |
| Semantic annotation of TSIs, for vehicle authorisation and the clean-up of national rules (p. 16) | TSI semantic annotation | added | 31 Dec 2028 through the TSI milestone below; v7.0.0, Jun 2028 |
| REG+: ERADIS, EVR, ERATV, OCR and VKM read and write to the Agency KG (p. 16, 39). The annex target of 100 % migration (A7.3, p. 124) was for 2025 | REG+ registers | added | 31 Dec 2029; v8.0.0, Oct 2028 |
| Multimodal freight terminals in the ontology (p. 16) | Multimodal freight terminals | added | 31 Dec 2029; v9.0.0, Dec 2028 |
| Safety elements for future systems in the common ontology of the registers (p. 16) | Safety elements, future systems | added | 31 Dec 2029; v10.0.0, Mar 2029 |
| Military mobility: EVR adaptation, dual-use vehicles, pending the regulation (p. 14, 42) | Military mobility (ready from 1 Jan 2028, assumed) | added | none; v15.0.0, Jun 2030 |
| TSI revision: recommendation milestones at the end of 2026, the end of 2028 and after 2030 (p. 13); the 2028 TSI package (p. 15) | Deadlines below. *RINF parameters 2028* (ready 1 Jan 2029) is assumed by analogy with 2027 | added (assumed) | 31 Dec 2029; v11.0.0, Jun 2029 |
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
| 31 Dec 2027 | Digital tools for capacity, aligned with RINF | Reg. (EU) 2026/1184, Art. 66, 81 | RINF | — | reference: no ontology release | — | v4.4.0 | legal text |
| 1 Dec 2028 | MMTIS: dynamic travel data on the national access points (NeTEx, SIRI) | Del. Reg. (EU) 2024/490 | ontology | Transmodel, NeTEx, SIRI | v4.2.0, 9 Aug 2027 | 68.6 weeks | v8.0.4 | secondary |
| 31 Dec 2028 | TSI revision: second milestone (2028 package) | EC request, SPD p. 13, 15 | ontology, RINF | TSI semantic annotation (assumed link) | v7.0.0, 26 Jun 2028 | 26.9 weeks | v9.0.0 | SPD |
| 14 Dec 2030 | Capacity regulation in full; rail freight corridor Regulation 913/2010 repealed | Reg. 2026/1184, Art. 80, 81 | RINF | — | reference | — | v16.1.2 | legal text |
| 31 Dec 2030 | ERTMS on the TEN-T core network | Reg. (EU) 2024/1679 | RINF | — | reference | — | v17.0.0 | secondary |

Two consequences:
- **`era:freightCorridor`.** The RINF parameter loses its legal basis on 14 December 2030. Deprecate it
  in the first x release after that date, **v17.0.0 on 23 December 2030**, and not before (finding B4 of
  the capacity-regulation analysis).
- **Telematics TSI and RINF.**
  - No dated obligation for 2027–2030 was found in Regulation (EU) 2026/253 or in the RINF Regulation
    (EU) 2019/777.
  - The TEL TSI dates in the plan come from the planned release dates.
  - RINF changes arrive through the TSI revision: the 2026 recommendation (in v4.4.0), then the 2028
    package.

## 3. Forecast to 2030 (default settings)

| Release | Date | New domains | TEL TSI | Note |
|---|---|---|---|---|
| v4.1.0 | 8 Mar 2027 | TEL TSI XSD updates | (XSD) | fixed, around mid-March: 8 and 22 March are equally near |
| v4.2.0 | 9 Aug 2027 | TEL TSI XSD of June 2027; Transmodel, NeTEx, SIRI (late) | (XSD, June 2027) | fixed, around mid-August |
| v4.3.0 | 20 Sep 2027 | ERSAD | | fixed; 6 weeks after v4.2.0 |
| v4.4.0 | 13 Dec 2027 | RINF parameters 2026 | | fixed, around mid-December |
| v5.0.0 | 3 Jan 2028 | Digital Automatic Coupler (late) | December 2027 (3 days late) | 58 weeks after v4.0.0 ⚠ |
| v6.0.0 | 18 Apr 2028 | Temporary capacity restrictions (late) | | |
| v7.0.0 | 26 Jun 2028 | TSI semantic annotation | June 2028 | 10 weeks ⚠ |
| v8.0.0 | 2 Oct 2028 | REG+ registers | | |
| v9.0.0 | 11 Dec 2028 | Multimodal freight terminals | December 2028 | 10 weeks ⚠ |
| v10.0.0 | 19 Mar 2029 | Safety elements, future systems | | |
| v11.0.0 | 25 Jun 2029 | RINF parameters 2028 | June 2029 | |
| v12.0.0 | 1 Oct 2029 | ISS | | |
| v13.0.0 | 10 Dec 2029 | European Instructions | December 2029 | 10 weeks ⚠ |
| v14.0.0 | 18 Mar 2030 | ERTMS blueprint | | |
| v15.0.0 | 24 Jun 2030 | Military mobility | June 2030 | |
| v16.0.0 | 30 Sep 2030 | — | | the queue is empty |
| v17.0.0 | 23 Dec 2030 | — | December 2030 | 12 weeks ⚠ |

Majors per year: 0 in 2027, 5 in 2028, 4 in 2029 and 4 in 2030.

## 4. Scenarios

Each scenario changes the default settings as described. In every one, the four fixed releases ship at
their dates, and the December 2027 TEL TSI update is 3 days late.

| Scenario | Domains late | Deadlines missed | Smallest margin | x gaps outside 14–16 weeks (after v5.0.0) |
|---|---|---|---|---|
| **A. Default:** one domain per x, earliest due date first | 3: Transmodel, DAC, temporary capacity restrictions | none | 26.9 weeks | 4 |
| B. As A, in list order | 5: A's 3, plus TSI semantic annotation and RINF parameters 2028 | 2028 TSI milestone (11 weeks late) | — | 4 |
| C. Two domains per x | 3: the same; temporary capacity restrictions moves to v5.0.0 | none | 36.7 weeks | 4 |
| D. x every 12–16 weeks | 3: the same | none | 26.9 weeks | **0** |
| E. As A, with a 13-week lead | 3: the same | none | 13.9 weeks | 4 |
| F. Keep the x cadence; updates wait | 3: the same; 3 more TEL updates late, December 2030 not served | none | 20.9 weeks | 0 |
| G. x every 12–16 weeks, two per x, 13-week lead | 3: the same | none | 25.9 weeks | **0** |

## 5. Recommendations

1. **Decide where the Digital Automatic Coupler and temporary capacity restrictions go.** With v4.4.0 in
   December, no major ships in 2027, so both miss their SPD 2027 target in every scenario. Two options:
   - if their terms are additive, put them in a v4 fixed release (v4.4.0, or a v4.5.0 before the end of
     the year);
   - otherwise, accept 2028.
2. **Transmodel, NeTEx and SIRI.** v4.2.0 in mid-August is 6 weeks after the SPD's "by July".
   - Either move the alignment to an earlier release, or record that the SPD output slips to August.
   - MMTIS (1 December 2028) is met either way.
3. **The TEL TSI updates from December 2027.** The 2027 XSD updates ship in y releases two to three months
   after publication (December 2026 in v4.1.0 in March; June 2027 in v4.2.0 in August). From December 2027
   the simulation still applies the earlier rule: an x release in each June and December.
   - If the y-release pattern continues, model the later updates as fixed y releases too.
   - That would also remove the late December 2027 update and most cadence breaks.
4. **x every 12–16 weeks** removes the cadence breaks after v5.0.0, as long as the June and December rule
   stays.
5. **Give ISS, European Instructions and the ERTMS blueprint target dates.** Without them, they come last,
   between October 2029 and March 2030.
6. **Check three dates against the legal text:**
   - the Telematics TSI dates (2026/253);
   - MMTIS 1 December 2028 (2024/490);
   - TEN-T ERTMS core network 2030 (2024/1679).

   EUR-Lex refused automated reads for this check.
7. **Confirm the ontology outputs of the digital timetable project.**
8. **Deprecate `era:freightCorridor` in v17.0.0** (23 December 2030), the first major after the repeal,
   and add a scope note now.

## Limits

- The SPD is a draft; the adopted SPD may change the outputs or their years.
- 2027 outputs are read as due by the end of 2027, and 2027–2029 ambitions as due by the end of 2029.
  "By July" is read as 30 June.
- Each domain takes one slot in a release; the simulation does not model effort.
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
