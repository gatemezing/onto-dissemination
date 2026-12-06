# Capacity management in the ERA Ontology

**Analysis of Regulation (EU) 2026/1184 and gap analysis against ERA Ontology v4.0.0-rc.4**

Draft for discussion with the ERA Ontology CCM board, 11 November 2026. Nothing here is part of a release.

## Summary

- **What the regulation changes.** Regulation (EU) 2026/1184 turns railway capacity management into a chain of published, dated objects:
  - capacity rights in two forms;
  - a three-step planning chain (strategy, model, supply plan) with fixed deadlines;
  - capacity restrictions classified by impact;
  - congestion declarations.

  Article 66 requires all of this to be handled by digital tools, aligned with the register of infrastructure (RINF), by 31 December 2027.
- **What rc.4 has.** It covers two of the three layers this needs:
  - the *infrastructure* layer: RINF operational points, sections of line and tracks;
  - the *message* layer: TAF TSI path request, path details, path confirmed and the other path messages.

  It has no *domain* layer. There is no class for a capacity right, a train path, a framework agreement, a capacity plan, a capacity restriction or a congestion declaration. In the path messages the parties are plain strings (`era:responsibleApplicant`, `era:leadRU`, `era:coordinatingIM` …), so a request cannot be joined to the organisation that made it.
- **What we propose.** 31 classes, 56 properties, 11 SKOS code lists and 3 organisation roles ([era-capacity.ttl](era-capacity.ttl)), plus a SHACL profile ([era-capacity-shapes.ttl](era-capacity-shapes.ttl)):
  - every term cites its article through an ELI IRI;
  - the new layer connects to the TAF messages and to RINF, and duplicates neither.
- **Is it sound.** Yes, as far as the checks reach:
  - no IRI collides with rc.4, and every `era:` term the drafts use is declared;
  - HermiT finds rc.4 plus the draft plus the example consistent, with no unsatisfiable class;
  - the SHACL profile accepts the worked example and rejects 11 deliberate regulatory errors;
  - 10 competency questions return the expected answers.
- **Decisions needed** ([below](#decisions-for-the-ccm-board)):
  1. A separate *capacity applicant* role. The existing `role:Applicant` is the *authorisation* applicant of Directive (EU) 2016/797.
  2. A deprecation plan for `era:freightCorridor`. Regulation (EU) No 913/2010 on rail freight corridors is repealed from 14 December 2030.
  3. Where the terms live, and when they become stable relative to ENIM's frameworks, which are due by 12 December 2027.
- **When.** The first capacity strategy under the regulation, for the timetable starting 14 December 2030, is due at X–36, that is **December 2027**. The terms need to be usable by then.

## Contents

- [Sources and method](#sources-and-method)
- [Part A — The regulation as a domain model](#part-a--the-regulation-as-a-domain-model)
- [Part B — Gap analysis against rc.4](#part-b--gap-analysis-against-rc4)
- [Part C — Proposed concepts and relations](#part-c--proposed-concepts-and-relations)
- [Competency questions](#competency-questions)
- [Validation](#validation)
- [Decisions for the CCM board](#decisions-for-the-ccm-board)
- [Roadmap](#roadmap)
- [Limits and open issues](#limits-and-open-issues)
- [Files](#files)

## Sources and method

| Baseline | Reference |
|---|---|
| Regulation | Regulation (EU) 2026/1184, [ELI](http://data.europa.eu/eli/reg/2026/1184/oj). Articles are cited as `http://data.europa.eu/eli/reg/2026/1184/art_28/oj`. |
| Ontology | ERA Ontology v4.0.0-rc.4, commit [`ff594d55`](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/tree/ff594d55c447a11291a63228a10e7ce1b2318600) (27 October 2026). |
| `ontology.ttl` | SHA-256 `79fdc91d86615b18e48b77c2c7714e6dd879a16b62229b3a7a9448f63df20d4a`. ERA namespace: 1,056 classes, 1,521 object properties, 1,963 datatype properties. |
| `era-skos.ttl` | SHA-256 `78d26b86f74c5a62d6efc434e6345faf5cbea5061efeabcab46f05df7ecb4061` |
| `era-telem-skos.ttl` | SHA-256 `372dc35e848bb73f8aba2ec26e4ede1412a8690167cdda844197dd3d7705ebf2`. Holds the TAF code lists: process types, object types, type-of-information codes. |

Method:

1. Read the regulation article by article: Articles 5–81 and Annexes I, II, IV and VII.
2. For each concept, search rc.4 by IRI, label, comment, domain, range and code list.
3. Classify the result as *covered*, *partial*, *missing* or *conflict*. A *conflict* is a homonym: an existing term with the same name but a different meaning.
4. Propose terms only where nothing reusable exists.

A missing name alone does not prove a gap. Every "missing" below was also checked for a term with the same meaning under another name.

## Part A — The regulation as a domain model

### A.1 Scope and timing

The regulation governs the use of railway infrastructure capacity in the single European railway area, including service facilities (Art. 2(2)). IMs and the operators of service facilities on the TEN-T network coordinate their capacity, so that one request covers both (Art. 31). It amends Directive 2012/34/EU (Art. 78) and repeals Regulation (EU) No 913/2010 on rail freight corridors with effect from 14 December 2030 (Art. 80).

| From | What applies (Art. 81) |
|---|---|
| 12 June 2026 | The regulation in general, including ENIM's governance tasks |
| 31 December 2027 | Art. 29(2) and 30(1) on allocation and multi-network rights; Art. 50 on traffic-management information; **Art. 66 on digital tools** |
| 1 January 2029 | Art. 10(1)–(2) on information about capacity |
| Timetables from 14 December 2030 | Chapter II (capacity management) and Chapter III (traffic management). The exceptions are the articles above and Art. 7, 46 and 49, which apply from 12 June 2026. |

Existing framework agreements continue until they expire (Art. 79).

### A.2 Actors

| Actor | Source | Role in capacity management |
|---|---|---|
| Infrastructure manager (IM) | Dir. 2012/34 | Plans, allocates and changes capacity; publishes all deliverables |
| Applicant | Dir. 2012/34 Art. 3(19); Art. 8 | Requests and holds capacity rights. Can be a railway undertaking, shipper, forwarder, combined-transport operator or competent authority. If it is not a railway undertaking, it appoints one (Art. 8(1)). |
| Railway undertaking (RU) | Dir. 2012/34 | Runs the train; may be the applicant |
| Allocation body | Dir. 2012/34 | Allocates capacity where the IM is not independent |
| Operator of a service facility | Art. 31 | Coordinates its capacity with the IM; one request covers both (Art. 31(3)) |
| Regulatory body / ENRRB | Art. 67–72 | Supervises; the ENRRB is the European Network of Rail Regulatory Bodies |
| ENIM | Art. 58–60 | European Network of Infrastructure Managers; adopts the European frameworks |
| Network coordinator | Art. 61–62 | Appointed by ENIM by 12 December 2026 |
| European Railway Platform (ERP) | Art. 63 | Stakeholder platform; consulted on the frameworks |
| Single point of contact | Art. 30 | One IM acting for all IMs of a multi-network request |

### A.3 Capacity rights

A **capacity right** is allocated by an IM to an applicant against a charge. It has exactly one of two forms (Art. 28(1)):

- a **capacity specification**, which states the commercial and operational characteristics. It may span several timetable periods and is converted into train paths before the run (Art. 28(2)).
- a **train path**, which is an exact route with timing. It is valid for at most one working timetable period (Art. 28(3)).

A capacity right cannot be transferred (Art. 28(5)). A **multi-network capacity right** is the set of rights granted by different IMs for one multi-network service (Art. 5, 30). It is requested once, through a single point of contact and an ENIM one-stop shop (Art. 66(5)). The working timetable is the set of allocated rights (Art. 5, 32).

### A.4 Allocation

Rights are granted by four methods (Art. 29):

| Method | Article | Grants | Constraint |
|---|---|---|---|
| Framework agreement | Art. 33 | Capacity specifications only; never train paths (Art. 33(1)) | Longer than one working timetable period (Art. 5(6)) |
| Annual allocation process | Art. 34 | Train paths or capacity specifications; specifications are converted into paths (Art. 34(4)) | Fixed schedule (Annex I §4) |
| Rolling planning | Art. 35 | Train paths or specifications within the period of the first running day; specifications only beyond it (Art. 35(2)) | Multi-annual |
| Ad hoc process | Art. 36 | Train paths only (Art. 36(1)) | First come, first served. Offer within 7 calendar days, and in any case 24 hours before the run (Annex I §7). |

Conflicting requests go through the consensual mechanism (Art. 38), then the formal one (Art. 39). After allocation, either party may change a right, and a cancellation counts as a change (Art. 41). A change categorised as significant triggers a penalty (Art. 42), unless an exemption applies, such as force majeure. Before modulation the penalty is 1–8 EUR per km of the affected path (Annex IV). Modulation multiplies it by a factor of 0.1 to 2 (Art. 42(5)).

### A.5 Strategic planning

Each IM produces three versioned deliverables per working timetable period. Each one refines the previous (Art. 13, 18–20; Annex I §1–2).

X is the timetable change: midnight on the second Saturday of December (Annex I §4).

| Deliverable | Article | Final publication | Content |
|---|---|---|---|
| Capacity strategy | Art. 18 | X–36 (started X–60) | Demand and supply outlook; planned works with major impact |
| Capacity needs announcements | Art. 14(4)(c) | X–24 | Non-binding input from applicants |
| Capacity model | Art. 19 | X–18 | Capacity volumes per planning section, per service type and for works |
| Capacity supply plan | Art. 20 | X–11, updated until X+12 | Daily available and unavailable capacity, as **capacity objects** (Art. 22) |

For the first two timetable periods, starting in December 2030 and December 2031, the capacity strategy follows a shortened schedule: draft at X–38, final at X–36.

### A.6 Network scope

- **Element of railway infrastructure** (Art. 5): a portion of track the IM chooses as the scope of a provision. This is a capacity-management scope, not a physical asset.
- **Planning sections and nodes** (Art. 5(19), Annex I): the graph strategic planning works on.
- **Highly utilised and congested infrastructure** (Art. 23, Annex II). A declaration names the timetable period, the element and the time periods concerned (Art. 23(3)). The thresholds are:

| Status | Heterogeneous traffic | Homogeneous traffic | Reference period |
|---|---|---|---|
| Highly utilised | > 85 % of theoretical capacity | > 90 % | More than four hours, more than 200 days per year |
| Congested | > 95 % | > 95 % | More than four hours, more than 250 days per year |

A declaration leads to:

- a capacity analysis (Art. 24);
- a capacity-enhancement plan (Art. 25);
- **capacity partitioning** (Art. 27): shares of capacity assigned to service types and works, chosen from ranked scenarios.

### A.7 Capacity restrictions

A **capacity restriction** reduces capacity or performance below design values. Causes include works, asset degradation and extreme weather (Art. 5, 11). Annex I §3 classifies each restriction by duration and by the share of daily traffic on the line affected. The class fixes the consultation and publication deadlines:

| Impact | Duration | Traffic affected | Final publication |
|---|---|---|---|
| Major | > 30 days | > 50 % | X–12 |
| High | > 7 days | > 30 % | X–12 |
| Medium | ≤ 7 days | > 50 % | X–12 |
| Low | ≤ 7 days | > 10 % | X–4 |

### A.8 Traffic, disruption and crisis management

- An **incident** is any occurrence that disrupts traffic (Art. 5).
- The IM declares a **network disruption** when two conditions hold (Art. 48, Annex VII):
  - restoring capacity takes three days or more;
  - 50 % or more of the trains on the section need an operational treatment.

  The disruption is **multi-network** when 50 % or more of the trains that run on more than one network need, or are expected to need, an operational treatment.
- **Crisis situations** (Art. 49) and **contingency plans** (Art. 21) follow. Rescheduling during disruption is governed by Art. 43.

### A.9 Digitalisation

Article 66 requires:

- digital tools for every capacity and traffic process;
- information requested only once;
- a single interface for cross-border services;
- an ENIM one-stop shop for multi-network rights;
- data aligned with the register of infrastructure (RINF);
- extensions to the TSIs, developed with ERA, wherever the TSIs do not yet cover what is needed (Art. 66(3)).

This is the hook for the ERA Ontology. The TAF TSI already defines the messages. RINF already defines the infrastructure. What sits between them is not yet defined.

## Part B — Gap analysis against rc.4

**Status.** ✅ covered · 🟡 partial · ❌ missing · ⚠️ conflict, meaning an rc.4 term with the same name but a different meaning.

| Regulation concept | Article | In rc.4 today | Status | Proposal |
|---|---|---|---|---|
| Capacity right, in two forms | 28(1) | Nothing. A path exists only as the content of a TAF message. | ❌ | `era:CapacityRight` = disjoint union of `era:CapacitySpecification` and `era:TrainPath` |
| Train path | 5 | `era:PathInformation` inside path messages; object type `PA` as a code | 🟡 | `era:TrainPath`, with `era:pathDescription` → `era:PathInformation` |
| Capacity specification, conversion to paths | 28(1)–(2) | Nothing | ❌ | `era:CapacitySpecification`, `era:convertedInto` |
| Multi-network right, single point of contact | 5, 30 | `era:leadRU` and `era:coordinatingIM` as strings on path messages | 🟡 | `era:MultiNetworkCapacityRight`, `era:singlePointOfContact`, `role:SPOC` |
| Capacity applicant | Dir. 2012/34 3(19); 8 | `role:Applicant` is defined as "requesting an **authorisation**" (Dir. 2016/797); `era:responsibleApplicant` is an `xsd:string` | ⚠️ | `role:CAPP`, `era:capacityRightHolder`, `era:appointedRailwayUndertaking` |
| IM, RU, allocation body, service-facility operator, regulatory body | — | `role:IM`, `role:RU` (and `RU-1`…`RU-7`), `role:ALBO`, `role:SFO`, `role:REGB` | ✅ | Reuse through `era:OrganisationRole` |
| ENIM, network coordinator, ERP, ENRRB | 58–72 | Nothing | ❌ | `role:NCOORD`; the bodies themselves are `era:Body` instances, not new classes |
| Working timetable period and X | 5; Annex I §4 | `era:timetableYear` (integer) on composite identifiers | 🟡 | `era:WorkingTimetablePeriod` ⊑ `time:ProperInterval`, `era:timetableChangeDate` |
| Working timetable | 32 | Nothing | ❌ | `era:WorkingTimetable` ⊑ `dcat:Dataset`, `era:includesCapacityRight` |
| Capacity request, capacity needs announcement | 8; 14(4)(c) | `era:PathRequestMessage`; object types `PR` and `CN` | 🟡 | `era:CapacityRequest`, `era:CapacityNeedsAnnouncement`, `era:conveyedBy` to the messages |
| Allocation methods | 29, 33–36 | Process types 0, 1 (annual: new, late), 2 (ad hoc) and 3 (rolling planning). No framework agreement. | 🟡 | Scheme `capacity-allocation-methods`, `skos:closeMatch` to the process types |
| Framework agreement | 5, 33, 79 | Nothing | ❌ | `era:FrameworkAgreement`, `era:agreementPeriod` |
| Conflict resolution | 38–39 | Nothing | ❌ | `era:CapacityConflict`, scheme `conflict-resolution-mechanisms` |
| Changes, cancellation, penalties | 41–42; Annex IV | Process types 5, 6 and 10 (modification, alteration, cancellation); no penalty | 🟡 | `era:CapacityRightChange`, `era:CapacityPenalty` |
| Capacity strategy, model, supply plan | 13, 18–20; Annex I | Object type `CM` only | ❌ | `era:CapacityPlanningDeliverable` and three subclasses; `era:refines` |
| Capacity objects (pre-planned capacity) | 20, 22 | Object type `CP` (catalogue path); `era:preArrangedPath` (string); process types 7 and 8 | 🟡 | `era:CapacityPlanningObject` |
| Planning sections and nodes | 5(19) | RINF `era:OperationalPoint` and `era:SectionOfLine`, which are register entities | 🟡 | `era:PlanningSection` with `era:fromNode` and `era:toNode` → `era:OperationalPoint` |
| Element of railway infrastructure | 5 | `era:InfrastructureElement` is the class of physical assets | ⚠️ | `era:InfrastructureCapacityElement`, `era:comprisesInfrastructure` |
| Capacity restriction and its impact class | 11, 37; Annex I §3 | `era:Restriction` is a restriction on an authorisation (⊑ `vpa:Restriction`); `era:Interruption` reports effects on trains | ⚠️ | `era:CapacityRestriction` ⊑ `era:Feature`, scheme `capacity-restriction-impacts` |
| Railway infrastructure work | 5 | Nothing | ❌ | `era:RailwayInfrastructureWork`, scheme `infrastructure-work-types` |
| Highly utilised or congested infrastructure; capacity analysis; enhancement plan | 23–25; Annex II | Nothing | ❌ | `era:CapacityUtilisationDeclaration`, `era:CapacityEnhancementPlan`, two statuses |
| Capacity partitioning | 27 | Nothing | ❌ | `era:CapacityPartitioning`, `era:PartitioningScenario` |
| Types of rail transport service | 14(2) | `traffic-types` has only Passenger and Freight; `era:TrafficType` is a placeholder class | 🟡 | Scheme `rail-transport-service-types` with the three minimum types |
| Incident, network disruption, crisis, contingency | 5, 21, 43–49; Annex VII | `era:Interruption`, `era:TrainDelayCauseMessage`, which report effects on trains | 🟡 | `era:Incident`, `era:NetworkDisruption`, `era:CrisisSituation`, `era:ContingencyPlan` |
| Network statement | 65; Annex V | Nothing | ❌ | `era:NetworkStatement` ⊑ `dcat:Dataset` |
| Traffic-management information exchange | 50 | TAF TSI running messages | ✅ | None. The message layer suffices. |
| Route compatibility for multi-network military transport | 30(2)(e) | RINF route compatibility check parameters (`era:usedInRCCCalculations`) | ✅ | None |
| Capacity of service facilities | 31 | `role:SFO` exists; there is no service-facility class | ❌ | Deferred |
| Performance review | 51–54 | Nothing | ❌ | Deferred until ENIM's performance framework (12 August 2028) |
| Rail freight corridors → European Transport Corridors | 80 | `era:freightCorridor` (11 RFC concepts, not deprecated); process type 7 "Pre-arranged Path publication by RFC"; `era:europeanTransportCorridor` (9 ETC concepts, on `era:TENTCorridor`) | ⚠️ over time | No new term; a deprecation plan (B4) |

### Cross-cutting findings

**B1 — MAJOR — rc.4 has no domain layer for capacity.**
All 10 competency questions below fail on rc.4 alone, because a capacity right exists only inside a message:
- rc.4 can represent "a path details message about path X";
- it cannot represent "the path the IM granted to applicant Y for period Z".

With nothing for messages to be *about*, a path cannot be followed across its messages over its life: request, offer, booking, change, cancellation. The type-of-information codes (44 lifecycle states, from "harmonisation – in process" to "booked") describe a message's step, not the right's state.
*Fix:* the domain classes in Part C, linked to the messages by `era:conveyedBy` and `era:pathDescription`.

**B2 — MAJOR — the parties in path messages are strings.**
`era:responsibleApplicant`, `era:responsibleIM`, `era:responsibleRU`, `era:leadRU` and `era:coordinatingIM` are all `xsd:string`. So is `era:preArrangedPath`. A request therefore cannot be joined to an `era:OrganisationRole`, to the Organisation Codes Register, or to the IM that RINF records on each section of line.
*Fix:* do not retype the message properties, which mirror the TAF XSD. Instead, give the domain objects real links (`era:capacityRightHolder`, `era:grantedBy`, `era:singlePointOfContact`). Let the mapping from message to domain object resolve the codes.

**B3 — MAJOR — `role:Applicant` means something else.**
rc.4 defines it as "a natural or legal person requesting an authorisation". That is the vehicle and ERTMS approval applicant of Directive (EU) 2016/797. The capacity applicant of Directive 2012/34/EU Art. 3(19) is a different legal role, held by different organisations: a shipper is a capacity applicant but never an authorisation applicant.
*Fix:* a new concept, `role:CAPP`. Assert no `skos:exactMatch` with `role:Applicant`. The SHACL profile rejects `role:Applicant` as a capacity-right holder, and a negative test confirms it.

**B4 — MAJOR — the rail freight corridor terms lose their legal basis on 14 December 2030.**
`era:freightCorridor` is a RINF parameter (indices 1.1.1.1.2.3 and 1.2.1.0.2.3) on `era:CommonCharacteristicsSubset` and `era:RunningTrack`. Its scheme holds the 11 RFCs, none deprecated, and process type 7 publishes pre-arranged paths "by RFC". All rest on Regulation (EU) No 913/2010, which Art. 80 repeals. The regulation uses the European Transport Corridors of Regulation (EU) 2024/1679 instead (Art. 5, 11, 53, 55, 56). rc.4 already models these as `era:europeanTransportCorridor` on `era:TENTCorridor`.
*Fix:*
- Do not deprecate now: the RFCs exist until the repeal, and RINF data uses them.
- Add a `skos:scopeNote` with the end date now, and deprecate in the first release after 14 December 2030.
- Do not state `dct:isReplacedBy era:europeanTransportCorridor`. The domains differ, and RFCs and ETCs do not map one to one: any link between their concepts is a `skos:relatedMatch` for domain experts to assert.
- Process type 7 should follow the TAF TSI change process.

**B5 — MINOR — the TAF code lists do not cover the regulation's processes.**
The process-type scheme has 11 codes (0–8, 10 and 11). None covers:
- allocation by framework agreement;
- conversion of a capacity specification into a train path;
- publication of a capacity model or a capacity supply plan.

`traffic-types` has two values, where Art. 14(2) needs at least three service types. ENIM may also publish a longer list.
*Fix:* do not add codes to TAF schemes from the ontology side. Raise a TAF TSI change request (Art. 66(3) foresees exactly this). Keep the regulation's own lists in their own schemes, with `skos:closeMatch` or `skos:broadMatch` to the TAF codes.

**B6 — MINOR — homonyms to keep apart.**

| rc.4 term | What it means in rc.4 | The regulation's term with that name |
|---|---|---|
| `era:Restriction` | A condition on an authorisation | Capacity restriction |
| `era:capacity` | A property of `era:HandicapCardType`, from OSDM | Capacity |
| `era:InfrastructureElement` | A physical asset | Element of railway infrastructure |
| `era:Booking`, `era:Offer`, `era:Reservation`, `era:AllocationType` | Passenger ticketing (OSDM, TAP) | Capacity offer and allocation |

The proposal therefore qualifies every name (`CapacityRestriction`, `InfrastructureCapacityElement`, `CapacityAllocation`, `CapacityPenalty`), and gives the qualified form in each label as well.

**B7 — SUGGESTION — calendars.**
TAF calendars are `era:bitmapDays` strings. They work inside messages but cannot be queried as time. The domain layer uses OWL-Time intervals (`time:ProperInterval`) for timetable periods, agreement periods and declared periods. Running-day patterns for capacity specifications are left to ENIM's characteristics (Art. 28(1)).

### Incidental rc.4 findings (outside capacity)

The reasoning check below surfaced two OWL 2 DL issues in rc.4 itself.

- **MINOR — `era:dNvroll`.** Its range restricts `xsd:double` with `xsd:decimal` facet values (`0.0`, `327670.0`). In OWL 2 the two value spaces are disjoint, and HermiT stops with `UnsupportedFacetException`.
  *Fix:* type the facets `"0.0"^^xsd:double` and `"327670.0"^^xsd:double`.
- **SUGGESTION — datatypes outside the OWL 2 datatype map.** rc.4 uses:
  - `xsd:date`: as the range of 36 properties, in 4 datatype unions and on 2,208 literals;
  - `xsd:time` and `xsd:gYear`;
  - `geo:wktLiteral`.

  None of these is in the OWL 2 datatype map, so strict OWL 2 DL reasoners refuse the ontology as published. This is common practice and not wrong for RDF and SHACL users. It is worth stating in the release notes, and HermiT users need a mapped copy, as in [reason.py](reason.py).

## Part C — Proposed concepts and relations

### C.1 Architecture: three layers, one namespace

```
 TAF TSI message layer (rc.4)   PathRequestMessage · PathDetailsMessage · PathInformation · CompositIdentifierPlannedType · process/object-type codes
            ▲  era:conveyedBy · era:pathDescription · era:capacityIdentifier
 capacity domain layer (new)    CapacityRight = CapacitySpecification ⊔ TrainPath · FrameworkAgreement · CapacityAllocation
                                CapacityStrategy → CapacityModel → CapacitySupplyPlan · CapacityPlanningObject · CapacityRestriction
                                CapacityUtilisationDeclaration · CapacityPartitioning · Incident · NetworkDisruption
            ▼  era:fromNode/toNode · era:comprisesInfrastructure · era:restricts · era:Feature + era:validity
 RINF infrastructure layer (rc.4)  OperationalPoint · SectionOfLine · Track · OrganisationRole · TENTCorridor
```

- **Namespace.** The terms use `era:`, as the telematics extension does. rc.4 marks telematics terms with `era:usedInTelematics`. A matching flag would let the capacity module be built, documented and validated on its own, while staying in the same namespace.
- **Reuse.** The draft reuses standard vocabularies wherever their meaning fits:

| Draft term | Reuses | Because it is |
|---|---|---|
| Deliverables, working timetable, network statement, enhancement and contingency plans | `dcat:Dataset` | Published, versioned datasets; versions use `prov:wasRevisionOf` |
| `era:CapacityAllocation`, `era:CapacityRightChange`, `era:RailwayInfrastructureWork`, `era:CapacityPartitioning` | `prov:Activity` | Activities |
| Requests, agreements, declarations | `prov:Entity` | Entities |
| `era:WorkingTimetablePeriod` | `time:ProperInterval` | A time interval |
| `era:CapacityRestriction`, `era:Incident` | `era:Feature` | Features that inherit `era:validity` and network positioning from rc.4 |
| Parties | `era:OrganisationRole` | The rc.4 pattern for organisation roles |
| Legal sources | `dct:source` | An ELI article IRI on every term |

### C.2 Main classes

| Class | Superclass | Defined in | Key relations |
|---|---|---|---|
| `era:CapacityRight` | `owl:disjointUnionOf (CapacitySpecification TrainPath)` | Art. 28(1) | `capacityRightHolder` (functional), `grantedBy`, `appointedRailwayUndertaking`, `forWorkingTimetablePeriod`, `transportServiceType`, `capacityIdentifier` |
| `era:CapacitySpecification` | `era:CapacityRight` | Art. 5, 28 | `convertedInto` → `TrainPath` |
| `era:TrainPath` | `era:CapacityRight` | Art. 5 | `pathDescription` → `era:PathInformation` |
| `era:MultiNetworkCapacityRight` | (an aggregate, not a third form) | Art. 5, 30 | `comprisesCapacityRight`, `singlePointOfContact` |
| `era:WorkingTimetablePeriod` | `time:ProperInterval` | Art. 5 | `timetableChangeDate` (X) |
| `era:WorkingTimetable` | `dcat:Dataset` | Art. 5, 32 | `includesCapacityRight` |
| `era:CapacityRequest`, `era:CapacityNeedsAnnouncement` | `prov:Entity` | Art. 8, 14, 28 | `conveyedBy` → TAF messages |
| `era:CapacityAllocation` | `prov:Activity` | Art. 29 | `allocationMethod`, `grantsCapacityRight`, `inResponseTo` |
| `era:FrameworkAgreement` | `prov:Entity` | Art. 5, 33 | `grantsCapacityRight`, `agreementPeriod` |
| `era:CapacityConflict` | — | Art. 38–39 | `conflictingRequest`, `resolutionMechanism` |
| `era:CapacityRightChange`, `era:CapacityPenalty` | `prov:Activity`, `prov:Entity` | Art. 41–42 | `changedRight`, `initiatedBy`, `alternativeOffered`, `changeSignificance`; `penaltyFor`, `basePenaltyRate`, `affectedPathLength` |
| `era:CapacityStrategy`, `era:CapacityModel`, `era:CapacitySupplyPlan` | `era:CapacityPlanningDeliverable` ⊑ `dcat:Dataset` | Art. 18–20 | `refines` (transitive), `includesCapacityObject`, `dct:issued`, `dct:publisher` |
| `era:CapacityPlanningObject` | — | Art. 20, 22 | `capacityObjectStatus`, `numberOfPaths`, `onPlanningSection`, `transportServiceType` |
| `era:PlanningSection` | — | Art. 5(19) | `fromNode`, `toNode` → `era:OperationalPoint` |
| `era:InfrastructureCapacityElement` | — | Art. 5 | `comprisesInfrastructure` → `era:InfrastructureElement` |
| `era:CapacityRestriction` | `era:Feature` | Art. 5, 11 | `restricts`, `restrictionCause`, `impactCategory`, `restrictionDurationDays`, `affectedTrafficShare`, `alternativeCapacity`, `causedByWork` |
| `era:RailwayInfrastructureWork` | `prov:Activity` | Art. 5 | `workType` |
| `era:CapacityUtilisationDeclaration` | `prov:Entity` | Art. 23 | `declaredElement`, `declaredTimePeriod`, `utilisationStatus`, `declarationGround`, `capacityUtilisation`, `trafficHomogeneity` |
| `era:CapacityPartitioning`, `era:PartitioningScenario` | `prov:Activity`, — | Art. 27 | `evaluatedScenario`, `selectedScenario` (⊑ evaluated), `scenarioRank`, `capacityShare` |
| `era:Incident`, `era:NetworkDisruption`, `era:CrisisSituation`, `era:ContingencyPlan` | `era:Feature`, `prov:Entity`, `prov:Entity`, `dcat:Dataset` | Art. 5, 21, 48–49 | `attributedToIncident`, `declaredForIncident`, `multiNetwork` |
| `era:NetworkStatement`, `era:CapacityEnhancementPlan` | `dcat:Dataset` | Art. 25, 65 | `dct:references` to the RINF dataset (Annex V(1)) |

Five classes point to the matching TAF object-type concept with `rdfs:seeAlso`:

| Class | Object type |
|---|---|
| `era:TrainPath` | `PA` |
| `era:CapacityRequest` | `PR` |
| `era:CapacityNeedsAnnouncement` | `CN` |
| `era:CapacityModel` | `CM` |
| `era:CapacityPlanningObject` | `CP` |

`skos:closeMatch` would be wrong here. SKOS mapping properties have domain and range `skos:Concept`, so under RDFS entailment the class would become a concept. rc.4 has no class-to-concept mapping pattern to follow.

### C.3 Where each rule lives: OWL or SHACL

The rule used here: OWL states what holds *by definition*. SHACL checks what a *publication* must contain. Arithmetic on dates and numbers is SHACL too.

| Rule | Article | Where | Why |
|---|---|---|---|
| A capacity right is a specification or a path, never both | 28(1) | **OWL** `owl:disjointUnionOf` | Definitional. HermiT finds an individual typed as both inconsistent. |
| One holder per right | 28(5) | **OWL** functional property + **SHACL** min 1, max 1 | OWL states uniqueness; only SHACL can require a holder to be present |
| The holder is a capacity applicant or an RU, not an authorisation applicant | 3(19) Dir.; 8 | SHACL `sh:in` on the holder's role | A data-quality check on code values |
| A capacity applicant that is not an RU names its RU | 8(1), 28(5) | SHACL-SPARQL | Conditional presence |
| Framework agreements grant capacity specifications only | 33(1) | SHACL | An OWL `allValuesFrom` would silently type an untyped right as a specification, or make the whole graph inconsistent for one wrong record. SHACL reports the faulty agreement. |
| Framework agreements last longer than one timetable period | 5 | SHACL-SPARQL | Date arithmetic |
| Ad hoc allocation grants train paths only | 36(1) | SHACL-SPARQL | Same reasoning as Art. 33(1) |
| A train path is valid for one timetable period | 28(3) | SHACL max 1 | Closed-world count |
| A multi-network right spans at least two IMs and has one single point of contact | 5, 30 | SHACL-SPARQL | Counting distinct values |
| Strategy at X–36, model at X–18, supply plan at X–11 | Annex I §2 | SHACL-SPARQL | Date arithmetic against X |
| Supply plan refines model, which refines strategy | 19(1), 20(1) | **OWL** transitive `era:refines` + SHACL order check | Transitivity is semantic; the order is a publication rule |
| The declared impact class matches duration and traffic share | Annex I §3 | SHACL-SPARQL | The IM declares the class. SHACL checks it against the numbers instead of inferring it. |
| A congestion declaration names an element, a period and time periods | 23(3) | SHACL | Presence |
| Penalty of 1–8 EUR/km before modulation | Annex IV | SHACL range | Numeric bounds |
| Annex II thresholds, Annex VII criteria | — | `skos:definition` only | Checking them needs measurement series the data does not carry |

### C.4 Code lists (SKOS)

All 11 new schemes sit under `http://data.europa.eu/949/concepts/`, and each cites its article.

| Scheme | Concepts | Alignment |
|---|---|---|
| `rail-transport-service-types` | FRE, PLD (long-distance passenger), PUR (urban and regional passenger) | FRE `closeMatch` traffic type 02 (Freight); PLD and PUR `broadMatch` 01 (Passenger) |
| `capacity-allocation-methods` | FA, ANN, RP, AH | ANN `closeMatch` process types 0 and 1; RP `closeMatch` 3; AH `closeMatch` 2. FA has no TAF code (B5). |
| `capacity-restriction-impacts` | MAJOR, HIGH, MEDIUM, LOW | — |
| `capacity-restriction-causes` | — | — |
| `infrastructure-work-types` | — | — |
| `capacity-object-statuses` | — | — |
| `capacity-utilisation-statuses` | — | — |
| `utilisation-declaration-grounds` | — | — |
| `traffic-homogeneity` | — | — |
| `capacity-change-significance` | — | — |
| `conflict-resolution-mechanisms` | — | — |
| Organisation roles, in the existing `OrgRoles` scheme | `role:CAPP` (capacity applicant), `role:NCOORD` (network coordinator), `role:SPOC` (single point of contact) | — |

ENIM may replace `rail-transport-service-types` with a longer harmonised list (Art. 14(2)). Its scope note says so.

### C.5 Worked example

[example.ttl](example.ttl) is a fictional timetable period: WTT 2031, with X = 14 December 2030. It is the first period governed by the regulation. The two IM roles are real RINF IRIs (`0087_IM`, `0088_IM`); everything else is invented. It contains:

1. a capacity strategy, model and supply plan, each published on time;
2. a framework agreement granting a daily freight capacity specification, which is converted into a train path;
3. an ad hoc train path requested through a TAF path request message;
4. a multi-network right across two IMs, with a single point of contact;
5. a 45-day track renewal affecting 60 % of traffic, classed as major, with alternative capacity offered;
6. a congestion declaration at 97 % utilisation on weekday mornings;
7. an IM-initiated change with a penalty of 4.5 EUR/km over 182 km.

### C.6 Deliberately not modelled yet

- Capacity of service facilities (Art. 31). This needs a service-facility class, which rc.4 does not have.
- Performance review (Art. 51–54).
- Charges.
- Feasibility assessments (Art. 10(3)).
- Refusal on public-order grounds (Art. 12).
- Specialised infrastructure (Art. 26).
- Penalty modulation (Art. 42(5)).
- Per-class publication milestones for restrictions (Annex I §3).
- Consultation records.

The characteristics of a capacity specification (Art. 28(1)) and of capacity objects (Art. 22(5)) are for ENIM to define. The draft leaves them open rather than guessing.

## Competency questions

Each question is a SPARQL query in [validate.py](validate.py), run on the draft plus the example, and each returns its expected answer. None can be answered with rc.4 alone (B1).

1. Which capacity rights does an applicant hold for a timetable period, in which form, from which IM, and run by which RU?
2. Which train paths were prepared from capacity specifications granted by a framework agreement?
3. Which pre-planned capacity objects in the supply plan are available for freight, and how many paths does each offer?
4. Which sections carry a major-impact restriction, why, and what alternative capacity is offered?
5. Which RINF sections of line lie inside infrastructure declared congested, and for which time periods?
6. For each multi-network right, how many IMs are involved, and who is the single point of contact?
7. Which TAF messages carried the request behind an ad hoc allocation, and what did the allocation grant?
8. What base penalty is due for changes initiated by an IM?
9. Which planning deliverables does each deliverable refine, directly or indirectly?
10. Which TAF process type does each allocation method correspond to?

For example, CQ 5 connects a capacity declaration to RINF register entities:

```sparql
SELECT ?decl ?sol ?when WHERE {
  ?decl era:utilisationStatus us:CONGESTED ;
        era:declaredElement ?element ;
        era:declaredTimePeriod/rdfs:label ?when .
  ?element era:comprisesInfrastructure ?sol .
  ?sol a era:SectionOfLine .
}
```

## Validation

Both scripts read the rc.4 files from the pinned commit. They ran with Python 3.13, rdflib 7.6.0, pySHACL 0.30.1, owlready2 0.48 (HermiT) and OpenJDK 17.

```
python validate.py ontology.ttl era-skos.ttl era-telem-skos.ttl     # exit 0
python reason.py   ontology.ttl                                     # exit 0
```

| Check | Result |
|---|---|
| Parsing | Draft 609 triples, shapes 212, example 131 |
| `era:` terms used by the drafts | 159, all declared in rc.4 or the draft |
| IRI collisions with rc.4 | None among the 134 new terms (31 classes, 56 properties, 11 schemes, 36 concepts) |
| SHACL, example | Conforms |
| SHACL, 11 negative cases | All rejected, each with the expected message. The cases: a framework agreement granting a train path; ad hoc granting a specification; an authorisation applicant as holder; a missing RU; a supply plan at X–9; a major restriction labelled medium; a 12 EUR/km penalty; a multi-network right with one IM; an inverted refinement; a framework agreement within one period; a declaration without an element. |
| Competency questions | 10 of 10 return the expected answer |
| HermiT: rc.4 + draft + example (58,244 triples) | **Consistent**, no unsatisfiable class |
| HermiT control: an individual typed as both a train path and a specification | **Inconsistent**, as intended |
| HermiT control: a framework agreement granting a train path | Consistent, as intended. This rule belongs to SHACL. |

Notes on method:

- **HermiT.** It ran on a copy in which datatypes outside the OWL 2 map become `rdfs:Literal` or `xsd:string`, and the `era:dNvroll` facets are retyped. The check is therefore structural and does not cover date semantics.
- **pySHACL.** It rejects `VALUES` in SHACL-SPARQL constraints, which GraphDB accepts and ERA's own shapes use. [validate.py](validate.py) relaxes that one check.

## Decisions for the CCM board

1. **Capacity applicant.** Add `role:CAPP` to `OrgRoles`, and assert no mapping to `role:Applicant` (B3). *Recommended.*
2. **Two forms of capacity right as an OWL disjoint union.** This is a semantic commitment: a resource typed as both forms makes the graph inconsistent. *Recommended*, because Art. 28(1) is definitional.
3. **Placement.** Use the `era:` namespace, a separate source module, and a module flag modelled on `era:usedInTelematics`. Or use a separate namespace. *The first is recommended*, consistent with the telematics extension.
4. **Status until ENIM publishes.** Release the terms as unstable in the next minor release, and stabilise them after ENIM adopts the capacity framework (12 December 2027). The concepts to re-align then are capacity specification characteristics, service types and capacity objects.
5. **Rail freight corridors.** Add a scope note now and deprecate after 14 December 2030, with no `dct:isReplacedBy` (B4).
6. **TAF code lists.** Raise a TAF TSI change request for process types (framework agreement, conversion, planning publications) and for service types, instead of extending TAF schemes in the ontology (B5).
7. **rc.4 OWL 2 DL hygiene.** Fix the `era:dNvroll` facets, and state the datatype choice in the release notes.

## Roadmap

| Date | Trigger | Ontology action |
|---|---|---|
| Now – Q1 2027 | This draft | CCM review of decisions 1–3; competency questions confirmed with IM and applicant representatives |
| 12 Dec 2026 | Network coordinator appointed; ERP organised (Art. 61, 63) | Identify contacts for alignment |
| 12 Jun 2027 | ENIM's common network-statement structure (Art. 65); draft capacity framework sent to the ENRRB (Art. 7(4)) | Align `era:NetworkStatement`; review the draft framework against Part C |
| Oct – Dec 2027 | First capacity strategy for WTT 2031: draft at X–38, final at X–36 | Terms usable in a release (unstable status) |
| 12 Dec 2027 | European framework for capacity management adopted (Art. 7(1)) | Align specification characteristics, service types and capacity objects; stabilise |
| 31 Dec 2027 | Art. 66 digital tools; Art. 29(2), 30(1) and 50 apply | Stable terms; SHACL profile in ERA's validation pipeline |
| 12 Aug 2028 | Performance review framework (Art. 52) | Performance module (C.6) |
| 1 Jan 2029 | Art. 10(1)–(2) information duties | Review publication patterns with IMs |
| 14 Dec 2030 | WTT 2031 in force; Regulation (EU) No 913/2010 repealed | Deprecate the RFC terms (decision 5) |

## Limits and open issues

- **This is a draft by one author**, not reviewed by IMs, applicants or the CCM board. Definitions quote the regulation. Modelling choices are the author's.
- **Not tested on real data.** No IM publishes capacity data in the ERA knowledge graph today, so everything was tested on a fictional example.
- **SHACL date rules approximate months** as `YEAR×12 + MONTH`, ignoring the day of the month. "Longer than one working timetable period" is approximated as "more than 12 months".
- **Annex II and Annex VII** are recorded as definitions, not checked (C.3).
- **The HermiT check is structural**, and pySHACL needed one relaxation ([Validation](#validation)).
- **Unexplained warnings.** owlready2 printed punning warnings for six rc.4 OSDM properties (for example `era:bookingIdReference`). I could not trace them to a triple, and they do not touch the capacity terms.
- **[evidence.json](evidence.json) predates this analysis** and was not regenerated:
  - it refers to `proposal.ttl` and `shapes.ttl`, which are not in this folder;
  - its class count (2,078) includes anonymous class expressions, where the counts above are ERA-namespace IRIs only.

## Files

| File | Content |
|---|---|
| [era-capacity.ttl](era-capacity.ttl) | Draft OWL classes and properties, plus SKOS code lists |
| [era-capacity-shapes.ttl](era-capacity-shapes.ttl) | SHACL profile (Core and SHACL-SPARQL) |
| [example.ttl](example.ttl) | Fictional worked example, WTT 2031 |
| [validate.py](validate.py) | Term, collision, SHACL, negative-case and competency-question checks |
| [reason.py](reason.py) | HermiT consistency check with controls |
| [evidence.json](evidence.json) | Earlier inventory of rc.4 terms (not regenerated) |
