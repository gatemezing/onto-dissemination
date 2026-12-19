<!-- GENERATED from the YAML change log records by changelog_records.py. Edit the records, then rebuild: an edit here is lost. -->
# Change Log

All notable changes to this project will be documented in this file, specifically the ones related to the releases of the ontology.

---

## [v4.0.2] - 2026-12-17

- Reverted the v4.0.1 change that required a `era:PrimaryLocation` to be the primary location of exactly one `era:OperationalPoint`: it may again be the primary location of at most one. The shape `era-sh:IsPrimaryLocationOfExactlyOneOP` is renamed back to `era-sh:IsPrimaryLocationOfMaxOneOP`. See issue [579](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/579).

## [v4.0.1] - 2026-12-15

- `era-sh:InSkosConceptScheme` now accepts a value that is in at least one of the concept schemes listed in `era:inSkosConceptScheme`; before, it required the value to be in each of them, so every valid value of `era:vehiclePantographHead` (CompliantPantographHeads or OtherPantographHeads) was reported as a violation. See issue [567](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/567).
- `era:wheelSetGauge` (4.1.3) accepts several values on `era:VehicleType`: it is no longer an `owl:FunctionalProperty`, as already decided in issue 205 but undone in March 2026, and the ERATV shape `era-sh-eratv:WheelSetGauge` no longer limits a vehicle type to one value. Restrictions keep at most one value in the new shape `era-sh-eratv:WheelSetGaugeRestriction`; the RINF and EVR shapes are unchanged. See issue [566](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/566).
- The ERATV type name (`rdfs:label` on `era:VehicleType`, 1.1) and alternative type name (`era:alternativeTypeName`, 1.2) are plain strings (`xsd:string`) without a language tag, as in the ERATV database and Decision 2011/665; the shapes `era-sh:TypeName` and `era-sh:AlternativeTypeName` no longer require `rdf:langString`, and the range of `era:alternativeTypeName` is `xsd:string`. A vehicle type has at most one type name and at most one alternative type name. See issue [574](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/574).
- Added the vehicle subcategory 37 "Vehicle for services (e.g. kitchen)" to the `SubCategories` concept scheme. It was a valid code until Decision 2023/1696 made it reserved, and vehicle types registered before still use it, as with subcategory 15. See issue [575](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/575).
- Linked `era:etcsBaselineCompatibility` to the `ETCSBaselines` concept scheme and added three provisional ERATV concepts (`2-2-2`, `2-0`, `3-0`). See issue [561](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/561).
- Restored `era-skos/era-skos-SubsidiaryLocationTypes.ttl`, now generated from the telematics bundle, so the `SubsidiaryLocationTypes` scheme is again published to the RINF SKOS graph. See issue [514](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/514).
- Updated the definition of `era-rsf:20` ("Requires Cat. B") in the `RollingStockFireCategories` concept scheme to the wording of SRT TSI 4.2.3(a): all tunnels on lines within the scope of the TSI, not only the trans-European Network. See issue [533](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/533).
- `era-sh:LinearPositioningSystemShape` now accepts `era:inCountry` on an `era:LinearPositioningSystem` instead of reporting it as a closed-shape violation. See issue [544](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/544).
- Seven applicability constraints on running tracks, train detection systems and tunnels now fire: they used the removed `/rinf/` concept IRIs. The two `Tsi*` ones now report warnings. See issue [550](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/550).
- Linked `era:vehicleSubCategory` to the `SubCategories` concept scheme instead of `Categories`. See issue [551](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/551).
- Removed the duplicate `geosparql` prefix from the shapes' `sh:declare` block. See issue [558](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/558).
- Added `rdfs:label` to all reused external classes and properties (`dcterms:`, `vpa:`, `prov:`, `eli:`, `locn:`, `skos:`, `org:`, `time:` and others), `era:eratvIndex` and `era:usedInEradis` to the reused properties used for ERATV vehicle type authorisations (`dcterms:identifier`, `dcterms:issued`, `dcterms:modified`, `dcterms:source`, `dcterms:title`, `rdfs:comment`, `vpa:supportsCase`, `vpa:withRestriction`, `vpa:regarding`, `vpa:checkedSection`, `vpa:valid`); declared `prov:Entity` as a superclass of `era:CertificationLevelDocument`, `era:Certificate` and `era:VehicleRegistrationApplication`, and declared `eli:consolidates` and `eli:consolidated_by`; and removed the unused `dcterms:author` and the misspelt `dcterms:modifed` and `rdfs:seeAslo`. See issue [560](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/560).
- `era-sh:HasPartSoL` no longer requires a Track on a Link SoL (`era:solNature` `sol-natures/20`). A SoL that is not a Link and has no parts at all is now reported as a violation. See issue [504](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/504).
- Made the `skos:notation` values unique in the `OrgRoles` concept scheme (`ECM-CB`, `RU-SCB`, `NSA-ECM-CB`, `NSA-RU-SCB`, `ASBO`) and added a SKOS validation warning for duplicate notations within a concept scheme. See issue [556](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/556).
- Changed `era:coversDangerousGoods` from an `xsd:boolean` to an object property with values from the new `DangerousGoodsCoverage` concept scheme ("False", "True", "True, with Tank Wagons", "True, with Specialised Wagons, other than Tank Wagons"); ECM certificates and ECM certification body attestations can state both tank wagons and other specialised wagons, while the safety certificates and MWS certificates use only "True" or "False". The SCA, SCB, SSC, MWS and ECM certification body shapes now validate only certificates of their own `dct:type` (as the ECM shape already did), and the MWS shape uses the existing type `MaintenanceFunctionsCertificate`. See issue [559](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/559).
- Added the `IndependenceCategories` concept scheme with the ISO/IEC 17020 independence types of CSM assessment bodies (A, B, C for the 2012 edition; A, non-A for the 2026 edition) and the `era-sh:AsBoIndependenceCategory` warning for AsBo permissions without exactly one of these concepts in `dcterms:conformsTo`. See issue [557](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/557).
- Renamed the label of `era:etcsBaselineCompatibility` (ERATV 4.13.1.2) from "ETCS baseline" to "ETCS baseline compatibility". It had the same label as `era:etcsBaseline` under the same parameter group, so the application guides dropped `era:etcsBaseline` (RINF 1.1.1.3.2.2, 1.2.1.1.1.2) from the parameter groups hierarchy. See issue [540](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/540).
- Added the profile number 447 to the `ProfileNumbersSwapBodies` (`C 447`) and `ProfileNumbersSemiTrailers` (`P 447`) concept schemes (1.1.1.1.3.4, 1.1.1.1.3.5), used on Swedish lines. See issue [539](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/539).
- `era:etcsNationalPacket44Function` and `era:etcsRestrictionsConditionsDoc` (1.1.1.3.2.5, 1.1.1.3.2.6) are now properties of `era:ETCS` instead of `era:Track`: their domain and property shapes moved to `era:ETCS`, so an ETCS of level 1, 2 or 3 can carry the values its applicability rules require. See issues [541](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/541), [543](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/543), [555](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/555).
- Made the `skos:notation` values unique in the `MaintenanceFunctions` concept scheme (`MDEV-INT`, `MDEV-PEXT`, `MDEV-FEXT`) and the `NationalRuleClassification` concept scheme (`12.1.2.1`, `12.1.2.2`, `8.4.2.1.1`–`8.4.2.1.5`, `8.4.2.2.1`, `8.4.2.2.2`); each of these concepts now has its own concept code as notation. See issue [556](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/556).
- Separated amending from correcting an Evidence Document or Permission: `era-doc-states:amended` (alt. label "Correction") is now the state of an EDP amended with a new resource, and the new `era-doc-states:corrected` (alt. label "Minor Correction") the state of an EDP corrected without a new resource; the definition of `era-edp-act:Amend` follows this, and `era-pub-act:Undo` no longer has the non-existent narrower publication activities `era-pub-act:EDPCorrect` and `era-pub-act:EDPAmend`.
- `era:otherCantDeficiencyBasicSSP` now accepts multiple values (removed `sh:maxCount 1` from `era-sh:OtherCantDeficiencyBasicSSP`).
- A `era:PrimaryLocation` must now be the primary location of exactly one `era:OperationalPoint` instead of at most one.

## [v4.0.0] - 2026-11-23

### rc.5 - 2026-11-18

- Added the `AdditionalAreas` collection with the TSIs on persons with reduced mobility (PRM), noise (NOI) and safety in railway tunnels (SRT) to the `Subsystems` scheme, linked with `skos:related` to the subsystems in the scope of each TSI and with the definition and scope note taken from the TSI text; declared the properties `era:isSubdivisionOf`, `era:amendmentSequence`, `era:amendsRepealedFamily` and `era:amendingActOnlyLanguage` used in the `era-lex` data; annex IRIs in `era-lex` now use the ELI segment `anx_{n}` instead of `annex-{n}`. See issue [345](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/345).
- Replaced the legal references in `era-lex` with the regenerated TSI and interoperability constituent data (ELI-based IRIs, `era:InteroperabilityConstituent`, subsystem via `eli:is_about`), now published as `era-lex.nq`; ERADIS certification level documents reference other legal acts directly by their ELI IRIs from the Publications Office (`dct:source`), and the Article 7 derogation uses the new IRI of Directive (EU) 2016/797, Article 7. See issues [345](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/345), [387](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/387).
- Added `era:CaseApplicability` (subclass of `era:TemporalFeature`) with `era:caseApplicability` on `era:VehicleRegistrationCase` and `era:VehicleTypeAuthorisationCase`, and `era:statusAcceptanceDate` (`xsd:date`), to record the date of change (`time:hasBeginning`) and the date of acceptance of a case; a change of owner case must not have `era:statusAcceptanceDate`. See issue [694](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/694).
- Removed the duplicate `States` SKOS scheme (`era-skos-States.ttl`, `http://data.europa.eu/949/concepts/states/`). The ERADIS shapes (`era-sh:EDPStatePropertyShape`, `era-sh:EDPChangeActivityState`, `era-sh:InvalidatedStateSPARQL`) and the `EDPActivityTypes` definitions now use `DocStates`, which the ontology already sets for `era:state`. See issue [920](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/920).
- Added the class `era:InteroperabilityConstituent` and renamed `era:TechnicalSpecForInteroperability` to `era:TSI`, both as `eli:LegalResourceSubdivision` with their definitions from Directive (EU) 2016/797, Article 2. See issue [929](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/929).
- Replaced the manually curated `era-skos-Languages.ttl` with the generated `languages.ttl` reference data, taken from the Publications Office language authority table (pinned to release 20260923-0) and limited to the EU official languages plus Norwegian and Russian, and published it to the SKOS graph. The PO country table and the ERA extension of `countries.ttl` moved to `reference-data/`. See issue [930](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/930).
- `era-sh:EDPChangeActivityShape` now targets only activities on Evidence Documents and Permissions: those typed from `EDPActivityTypes` or acting on an `era:CertificationLevelDocument` or `era:Certificate`. See issue [938](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/938).
- Added the `RCSStates` and `RCSActivityTypes` concept schemes for the lifecycle of Requests, Cases and Scopes, separate from the `DocStates` and `EDPActivityTypes` of Evidence Documents and Permissions, with the `EVRStates` and `EVRActivityTypes` collections of the concepts used in EVR. EVR shapes restrict `vpa:status` and the `dct:type` of the `era:changeActivity` activities on `era:VehicleRegistrationApplication` and `era:VehicleRegistrationCase` to the concepts of these collections. See issue [938](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/938).
- ETCS applicability rules now apply only when ETCS level 1, 2 or 3 is installed (1.1.1.3.2.1). The target of `era-sh:ETCSNon70ShapeSPARQLViolation` no longer selects ETCS nodes without a level or with level 0, NTC or no ETCS; `MNvcontactApplicability`, `QNvemrrlsApplicability` and `ReasonsEtcsRadioBlockCenterRejectApplicability` use the same ETCS 70/non-70 shapes; `CantDeficiencyBasicSSPApplicability`, `OtherCantDeficiencyBasicSSPApplicability` and `SafeConsistLengthInformationNecessaryApplicability` (1.1.1.3.2.14, 1.1.1.3.2.14.1, 1.1.1.3.2.11) check the running track. See issue [941](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/941).
- Removed the redundant "EDP" from the concept names of `EDPActivityTypes` (e.g. `era-edp-act:EDPRevoke` → `era-edp-act:Revoke`) and updated the ERADIS shapes accordingly. See issue [945](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/945).
- Fixed the labels of `era-va-trm:NVARFT2008` and `era-va-trm:NVERFT2008` in the `VehicleTypeRegistrationMethods` concept scheme: "of" instead of "from" a registered Type, as in the ERATV application. See issue [951](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/951).
- Changed the range of `era:lengthOfNetLinearElement`, `era:offsetFromOrigin`, `era:startOffsetFromOrigin` and `era:endOffsetFromOrigin` from `xsd:double` to `xsd:decimal` (still in metres), so that lengths and offsets compare exactly; the RINF shapes now require `xsd:decimal` values with at most three decimal places (millimetre precision), also for the start and end offsets of a section, which previously had to be whole numbers. See issues [958](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/958), [456](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/456).
- Renamed `era:additionalVehicleConditions` and `era:additionalOtherVehicleConditions` (EVR 4.1) to the singular `era:additionalVehicleCondition` and `era:additionalOtherVehicleCondition`; moved `era:additionalVehicleCondition` from `era:VehicleRegistrationCase` to `era:VehicleRegistrationCheck`, next to `era:additionalOtherVehicleCondition`; made `vpa:supportsCase` required on a `vpa:Evidence` stating compliance with a `era:VehicleRegistrationCheck` (`vpa:supportsScope` optional, but required with exactly one vehicle when the check holds `era:registeredManufacturingYear` or `era:registeredManufacturingSerialNumber`) and removed `era:evrIndex "11.9"` from `era:vehicleDependentCondition`, as 11.9 is only a heading in Decision 2018/1614. See issue [960](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/960).
- Added `era-sh:InSkosConceptSchemeDeprecated`, which reports a warning when a property annotated with `era:inSkosConceptScheme` takes a concept marked `owl:deprecated` in its scheme. Deprecated concepts are kept for historical data and should not be used in new data. See issue [963](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/963).
- Changed `owl:priorVersion` of the ontology from an `xsd:anyURI` literal to the IRI of the prior version, as OWL requires. See issue [964](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/964).
- `era:lineReferenceTunnelEnd` is no longer an `owl:FunctionalProperty`, matching `era:lineReferenceTunnelStart` and the `era-sh:LineReferenceTunnelEnd` shape, which no longer limits the number of end-of-tunnel line references. See issues [445](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/445), [965](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/965).
- Changed the unit of measure of `era:maximumInterferenceCurrent` (1.1.1.3.4.2.1, 1.2.1.1.3.2.1) from ampere per metre (`unit:A-PER-M`) to ampere (`unit:A`), as an electric current, and updated its scope note and the RINF shape messages. See issues [967](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/967), [527](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/527).
- Added the property `era:vehicleRegistrationMethod` on `era:VehicleRegistrationCase` and the concept scheme `VehicleRegistrationMethod` with the concepts `NVR` (Decision 2007/756/EC) and `EVR2016` (Implementing Decision (EU) 2018/1614). See issue [975](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/975).
- Typed the `xsd:minInclusive` and `xsd:maxInclusive` facets on the range of `era:dNvroll` as `xsd:double`, the datatype they restrict. See issue [977](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/977).
- `era-sh:FreightWagonAxleSpacingConstraint` now selects freight wagons with a SPARQL target on vehicles whose vehicle type has `era:vehicleCategory` 5X, instead of targeting the undeclared class `era:FreightWagon`, and its constraint checks `era:axleSpacingDistanceA`, `era:axleSpacingDistanceB` and `era:axleSpacingDistanceC`, the properties `era:AxleSpacing` actually uses. Before, the rule validated nothing. See issue [977](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/977).
- Removed the empty shapes `era-sh:TractionVehicleShape`, `era-sh:HauledPassengerVehicleShape` and `era-sh:SpecialVehicleShape`, which targeted undeclared classes. See issue [977](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/977).
- Corrected the namespace of the Locations vocabulary terms used for addresses (`locn:Address`, `locn:adminUnitL1`, `locn:fullAddress`, `locn:postCode`, `locn:postName`, `locn:thoroughfare`) from the misspelt `http://w3.org/ns/locn#` to `http://www.w3.org/ns/locn#`. See issue [977](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/977).
- Added `sh:maxCount 1` to the `era:NetRelation` shapes for `era:elementA`, `era:elementB`, `era:navigability`, `era:isOnOriginOfElementA` and `era:isOnOriginOfElementB`, and to the `era:SubsidiaryLocation` shape for `era:linkedToPrimaryLocation`, matching their OWL cardinality restrictions. See issue [977](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/977).
- Widened the `rdfs:domain` of `era:state` to `era:Certificate` and `prov:Activity`, the classes its ERADIS shapes validate it on. See issue [977](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/977).
- Removed `owl:FunctionalProperty` from the grouping property `era:trackDataParameter`, which made a track carrying both `era:cantDeficiency` and `era:hasBallast` inconsistent under OWL. Both sub-properties stay functional. See issue [977](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/977).
- Relaxed `era:hasTopoCoordinate` on `era:NetPointReference` back to [0..*], as in production; any value must still be an `era:TopologicalCoordinate`. See issue [978](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/978).
- The `era-sh:EtcsTransmittedTrackConditions` shape no longer limits an `era:ETCS` to one `era:etcsTransmittedTrackConditions` value, so an ETCS can list every track condition it transmits. See issue [524](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/524).
- Updated the `LegacyRadioSystems` concept scheme to revision 1.18 (19/10/2026) of ERA/TD/2011-09/INT: relabelled codes 18, 22 and 32 (`SRD/SRV`), added code 34 ("Analogue radio network simplex/semiduplex 160 MHz") and marked codes 20, 23 and 27 as not to be used, kept for historical data.
- Marked the `LegacyRadioSystems` concepts 04, 05, 06, 07, 11, 12, 20, 23, 27, 29 and 30 as `owl:deprecated`.

#### Telematics ontology

| Change | Reported by | Fixed in |
| --- | --- | --- |
| Term definitions from `definitions/terms.csv` applied in 40-bundle. The ERA Railway Terminology Collection export is vendored, and the review lists glossary definition candidates per term (#153). | internal | telematics-pipeline |
| Check that a table definition stays the term's only comment (#153). | internal | telematics-pipeline |
| Check reporting shared and unattached blank nodes (#154). | internal | telematics-pipeline |
| Python rules can add notes to the term lineage and the run node (#153). | internal | telematics-pipeline |
| Deprecated terms are marked archaic, with replacements and SHACL violations (#140). | internal | telematics-pipeline |
| Every bundle class, property, shape and concept scheme is marked with `era:usedInTelematics` (#65, #16). | internal | telematics-pipeline |
| TAF location codes are put on the location as ERA core properties (#20, #83). | internal | telematics-pipeline |
| TAF brake block, traffic type and vehicle registration aligned with ERA core. B5 `vehicleRegistration` aligned with B14 `vehiclePlate` (#20). | internal | telematics-pipeline |
| TAF company codes refer to the RINF organisation. New organisation-roles policy (#149, #96, #93). | internal | telematics-pipeline |
| B5 type-level code lists turned into concept schemes (#111). | internal | telematics-pipeline |
| Remaining era-vocabulary renames: `era:addressText` and `era:timingDwellTime` (#54). | internal | telematics-pipeline |
| Site: pipeline schematics, layer descriptions, grouped navigation, links to the documentation sites, ontology-explorer and schema-explorer. | internal | telematics-pipeline |
| Concept schemes and concepts use the ERA core IRI pattern. The `/` and `.` codes in concept IRIs are percent-encoded (#126). | internal | telematics-pipeline |
| Code lists with the same meaning are merged, and the others are named by meaning (#145). | internal | telematics-pipeline |
| `rdfs:seeAlso` replaces `skos:closeMatch` between properties. OSDM directions leave `era:direction` (#72). | internal | telematics-pipeline |
| A super-property's domain and range are widened to cover its sub-properties (#104). | internal | telematics-pipeline |
| The whole SubsidiaryLocationTypes scheme is carried as TAF and B10 define it (#155). | internal | telematics-pipeline |
| Policies accepted: property-kind-suffix (#124), core-interface-flag (#129), provenance-without-prov-o and free-text-code-fields (#134, #126), location-reference, no-functional-properties, organisation-roles. IM/RU values carry the ERA organisation role (#149). | internal | telematics-pipeline |
| Example messages that cannot be mapped were removed. | internal | telematics-pipeline |
| A union of datatypes is typed `rdfs:Datatype`, not `owl:Class` (#154). | internal | telematics-pipeline |
| The RID/RID_Class shape gets its own copy of the scheme constraint. The old range tree of a code-list property is removed (#154). | internal | telematics-pipeline |
| The fallback of an open code list gets its own copy of the union domain (#111). | internal | telematics-pipeline |
| `provenance.ttl` writes IRIs that end in a dot in full, so rdflib can read it (#126). | internal | telematics-pipeline |
| A shared term is deprecated only on the shapes of the source that deprecates it (#140). | internal | telematics-pipeline |
| The reused `era:hasCompositeBrakeBlockRetrofitted` gets a union domain (#20). | internal | telematics-pipeline |
| In message checks, a removed record's values move only onto the holder its shapes moved to (#20). | internal | telematics-pipeline |
| The four OSDM local date-time strings are typed `xsd:dateTime` (#87). | internal | telematics-pipeline |
| The VAT/Vat and trainID/trainId clashes are resolved, and the B5 type and code homonyms are split (#82). | internal | telematics-pipeline |
| ERADoco gets the bundle's parameter-group roots (#97). | internal | telematics-pipeline |
| No `skos:closeMatch` to the deprecated `era:letterMarking` (#90). | internal | telematics-pipeline |
| Review vendors ERA core v3.3.4 and fails when it is missing (#150). | internal | telematics-pipeline |
| Rule file paths are written with forward slashes. | internal | telematics-pipeline |
| **10-raw:** xsd2rdf 2.x output per source. B12, B14 and OSDM are converted with asn2rdf, jsonschema2rdf and openapi2rdf, installed from PyPI. Includes a golden snapshot test and a diff report against the published bundle. | internal | telematics-pipeline |
| **Runner** for the numbered layers. It runs SPARQL and Python rules in numeric order, with fixtures and helpers such as `split_property` and `rename_class`. | internal | telematics-pipeline |
| **20-clean:** terms documented as "not used" are marked `owl:deprecated` (#37). Code meanings move from the documentation to SKOS concepts (#110). Unused B5 named types and TAF GeographicalCoordinates are dropped (#105). B12/B14 encoding is repaired, OSDM HAL links are dropped, and long concept labels are split. | internal | telematics-pipeline |
| **30-harmonised:** Reuse of ERA core location terms. TAF namesakes of ERA core are renamed (#98, #72, #96, #99–#101). | internal | telematics-pipeline |
| **30-harmonised:** LocationIdent refers to the RINF location via `era:refersToLocation` (#80, #93, #103). | internal | telematics-pipeline |
| **30-harmonised:** TAF code lists are aligned with ERA and duplicates merged (#85, #91, #102). | internal | telematics-pipeline |
| **30-harmonised:** Free-text code fields become concept schemes with an object property (#111, #93). | internal | telematics-pipeline |
| **30-harmonised:** Session-2 renames and splits (#93, #33, #106, #107, #109). | internal | telematics-pipeline |
| **30-harmonised:** Company codes point to RINF organisations (#96, #93). | internal | telematics-pipeline |
| **30-harmonised:** `era:Message` superclass and external vocabulary alignments. | internal | telematics-pipeline |
| **30-harmonised:** OWL-Time periods, units of measure, WKT points and generated sequence numbers. | internal | telematics-pipeline |
| **30-harmonised:** Amounts in minor units and country codes. | internal | telematics-pipeline |
| **30-harmonised:** Class, case and meaning clashes are separated. | internal | telematics-pipeline |
| **40-bundle:** One ontology header and one provenance node per source. | internal | telematics-pipeline |
| **40-bundle:** `provenance.ttl` rebuilt in plain `dct` terms, with per-term rule entries (#95). | internal | telematics-pipeline |
| **40-bundle:** Term provenance links and the XSD release history (#71, #42). | internal | telematics-pipeline |
| **40-bundle:** Parameter-group hierarchy and one label per term for ERADoco (#97). | internal | telematics-pipeline |
| **40-bundle:** Domains and ranges of merged properties are unioned, and identical blank nodes are merged (#68, #84, #104). | internal | telematics-pipeline |
| **40-bundle:** Links to ERA core are flagged with `era:coreInterface` (#20, #98). | internal | telematics-pipeline |
| **40-bundle:** The DP/OP suffix is dropped where a name has one kind. | internal | telematics-pipeline |
| **50-checks:** OWL sanity, SHACL shape and ERA core conflict checks. Example messages are validated against the bundle SHACL, with LocationIdent resolved to mock RINF IRIs and free-text codes mapped by notation (#93, #96, #80, #111). | internal | telematics-pipeline |
| **60-docs:** a generated documentation site, published as the root of GitLab Pages, with statistics and harmonisation policies pages. | internal | telematics-pipeline |
| **Harmonisation policies** in `post-processing/policies.yaml`. A policy counts as accepted only once its work item is closed. Decisions recorded for review sessions 3 and 4, including code 76 (#141). | internal | telematics-pipeline |
| **NeTEx** terms are minted in `http://data.europa.eu/949/netex/` (#132, #88). | internal | telematics-pipeline |
| **Review** worklists 1–13 with a local review store. | internal | telematics-pipeline |
| Subsidiary location types missing from ERA v3.3.4 are added to ERA's scheme. | internal | telematics-pipeline |
| TAF sources updated to TAF TSI 4.0.0, with Appendix E added (#81). | internal | telematics-pipeline |
| The in-repo non-XSD converters were removed and are replaced by the PyPI packages. | internal | telematics-pipeline |
| The review compares against ERA core and SKOS v3.3.4. | internal | telematics-pipeline |
| OSDM: the ontology is declared on `http://data.europa.eu/949/`, and SKOS schemes are generated for enums inside `allOf`. | internal | telematics-pipeline |
| CI: GitLab's sign-in page is no longer taken for the published bundle. Short blank node labels are used for WIDOCO. | internal | telematics-pipeline |
| Shared telematics pipeline runner, non-XSD source processors, property IRI normalisation (DP/OP). | internal | telematics-pipeline |
| Internal self-consistency checks for the NeTEx and non-NeTEx bundles, published on Pages. | internal | telematics-pipeline |
| xsd2rdf bumped 1.3.1 → 1.6.0. Deterministic merge order in `tlm_bundle`. | internal | telematics-pipeline |
| README and `README_CI.md` rewritten for the pipeline structure. | internal | telematics-pipeline |
| New version of TAF `taf_cat_complete.xsd`, TAF type fix, and SKOS adapted to the ERA patterns. | internal | telematics-pipeline |
| NeTEx XSD source updated, and NeTEx artefacts regenerated as v2.0 with xsd2rdf 1.1.1. | internal | telematics-pipeline |
| appGuide configuration and manual PDF generation (ERA documentation) added to CI. | internal | telematics-pipeline |
| GitLab Pages indexes all CI artefacts. Conflict generation step added to CI. | internal | telematics-pipeline |
| Repository cleanup, restructuring and refactored documentation. | internal | telematics-pipeline |

#### xsd2rdf

| Change | Reported by | Fixed in |
| --- | --- | --- |
| README: the release steps include the check of the w3id redirect (#60), and two more documentation links were added. | internal | xsd2rdf |
| `--source-provenance` writes `<schema>.provenance.ttl`. Each shape, class, property and concept scheme gets `dct:source` with the W3C XSD Component Designator of the XSD component it was made from. Each property shape also gets its XML name, namespace and node kind (`xsd2rdf:xmlName`, `xsd2rdf:xmlNamespace`, `xsd2rdf:xmlNodeKind`) (#59). | internal | xsd2rdf |
| **Breaking:** xsd2rdf's own annotation properties moved to the persistent namespace `https://w3id.org/xsd2rdf#`, defined in `vocabulary/xsd2rdf.ttl`. Of the old terms, 2.0.x only wrote `xsd2rdf:abstract`; `CHANGELOG.md` has a SPARQL update for data made with 2.0.x (#60). | internal | xsd2rdf |
| An element that occurs more than once in one content model no longer stops the conversion with `ShapeModelError: ... has two values for sh:minCount`. Its occurrences share one property shape with the summed minimum and maximum, and such a property is not `owl:FunctionalProperty` (#58). | internal | xsd2rdf |
| An element ref written as a QName gives IRIs with the local name only, also in choices and optional sequences (#58). | internal | xsd2rdf |
| The minimum of an element in a sequence with `minOccurs` greater than 1 is multiplied by it (#58). | internal | xsd2rdf |
| The 1.x flag spellings (`--XSD_FILE`, `-nc`, `-un`, `-hp`, `-ssv`, `-pkqi` and others) are removed. | internal | xsd2rdf |
| `shacl-validation.py` and the legacy `xsd2rdf.py` script are removed; use `xsd2rdf validate`. Python 3.12 or later is required. | internal | xsd2rdf |
| Every schema document is checked against the XSD meta-schema; an invalid one stops the conversion with `InvalidSchemaError`. | internal | xsd2rdf |
| `parseXSD` is replaced by `xsd2rdf.loader.load()` and `XSDtoRDF.merge_documents()`. `XSDtoRDF` methods and attributes have PEP 8 names; the old names still work with a `DeprecationWarning` until 3.0. | internal | xsd2rdf |
| Progress and warnings go to the `xsd2rdf` logger instead of `print()`. | internal | xsd2rdf |
| Unused components of included and imported schemas are left out by default (#36); `--no-pruning` keeps them. | internal | xsd2rdf |
| A named simpleType no longer becomes an OWL property, and an element typed by it is no longer its `rdfs:subPropertyOf` (#56); `--simple-type-subproperties` brings back the 1.x mapping. | internal | xsd2rdf |
| `xsd2rdf.convert()` returns the SHACL, OWL and SKOS graphs without writing files; settings are an `Options` object. | internal | xsd2rdf |
| CLI subcommands `convert` and `validate`. | internal | xsd2rdf |
| Options `--no-functional-properties` (#37), `--simple-type-subproperties` (#56), `--source-namespaces` and `--namespace-map` (#50), `--date` and `SOURCE_DATE_EPOCH`, `--strict`, `--quiet`. | internal | xsd2rdf |
| `xs:key`, `xs:unique` and `xs:keyref` become SPARQL constraints (#48). | internal | xsd2rdf |
| Classes and properties from abstract XSD components are marked (#54). | internal | xsd2rdf |
| `totalDigits` and `fractionDigits` are translated (#45). | internal | xsd2rdf |
| Fixture suite with golden output, SHACL-SHACL and instance data checks, six TAF messages as integration fixtures, and a scheduled corpus job for the TAF and TAP schemas. The suite is published on GitLab Pages with an overview of the mapping rules. | internal | xsd2rdf |
| Schema documents are read with xmlschema, now a dependency. | internal | xsd2rdf |
| The translator fills a shape model (`xsd2rdf.shapes`), and SHACL and OWL are written from it. The OWL is built in Python instead of SPARQL; on the TAF schema this step is about 20 times faster. | internal | xsd2rdf |
| `-k` is a naming policy on the shape model. | internal | xsd2rdf |
| `XSDtoRDF.py` split into modules by concern. PEP 621 metadata in `pyproject.toml`. ruff and mypy run in CI. | internal | xsd2rdf |
| The output is the same on every run (#27). Each included or imported schema is loaded once (#32). | internal | xsd2rdf |
| `sh:pattern` is anchored, and several patterns of one restriction are ORed (#30, #42). | internal | xsd2rdf |
| Range facets have the restriction's base datatype (#40); facets of a base simpleType are inherited (#43); concept-valued shapes have no value facets (#46). | internal | xsd2rdf |
| `xs:choice` becomes `sh:xone` over the shapes it really creates (#31). An optional sequence needs all or none of its elements, and the occurrence of an enclosing sequence applies to its elements (#41). | internal | xsd2rdf |
| A property single-valued in one place and unbounded in another is not `owl:FunctionalProperty` (#55). | internal | xsd2rdf |
| OWL: a union of datatypes is `rdfs:Datatype` (#35); union-typed properties have a range (#52); domains include properties from groups and attributeGroups (#34); `rdfs:subPropertyOf` links only properties of the same kind (#29, #39); an attributeGroup is no longer a class (#53); a nested element with an inline complexType is an object property (#38). | internal | xsd2rdf |
| Prefixed group and attributeGroup refs resolve (#33). | internal | xsd2rdf |
| Labels keep acronyms together (#51); `xml:lang` of `xs:documentation` is used (#49); further documentation of enumeration values stays in SKOS (#28); documentation at a ref no longer ends up in the global comment (#27). | internal | xsd2rdf |
| The simpleContent value property is named after its element (#47). Attributes without `use=` have `sh:maxCount 1` (#44). | internal | xsd2rdf |
| A derived `xs:length` replaces the base type's `minLength`/`maxLength`. | internal | xsd2rdf |
| Local elements with the same name but different anonymous types, a type named like a built-in, and a simpleType named like a global element are translated correctly. | internal | xsd2rdf |
| SHACL-SHACL check runs offline and for every size of output. SKOS file names stay apart on case-insensitive file systems. A local name that would need escapes is written as a full IRI. | internal | xsd2rdf |

### rc.4 - 2026-10-27

- Moved the `sh:message` of `era-sh:InSkosConceptScheme`, `era-sh:CLDForbiddenCombinationShape`, `era-sh:CLDValidityDurationShape` and `era-sh:CLDUnlimitedShouldNotExpireShape` onto their `sh:SPARQLConstraint`, so engines such as maplib substitute the `{?var}` placeholders instead of reporting the raw message template. See issue [521](https://gitlab.com/era-europa-eu/private/OPDU/SOT/rinf/application-support-and-maintenance/-/work_items/521).

### rc.3 - 2026-10-13

- Fixed the `sh:ignoredProperties` lists of closed RINF shapes, which listed the undefined `era:hasSource` instead of `era:hashSource`. See issue [477](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/477).
- Added the generated `countries.ttl` reference data, which merges the Publications Office country authority table (pinned to release 20260923-0) with an ERA extension defining the `RegisteringCountries` and `AuthorisingCountries` `skos:Collection`s of the countries used in EVR, and publishes it to the SKOS graph. See issue [917](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/917).
- Added `era:hasDocumentFile` linking a business record (in EVR a `vpa:EvidenceDocument`) to `era:Document`, and file metadata properties `era:documentHash`, `era:mediaType` and `era:byteSize` with EVR shapes. See issue [918](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/918).
- Fixed `era-sh:LangStringEnRequired` and `era-sh:LangStringEnRequiredIfPresent`, whose SPARQL queries projected `$PATH` in the `SELECT` clause (ill-formed per SHACL 1.0 §5.2), causing stricter engines such as pyshacl to reject the whole validation run. See issues [923](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/923), [500](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/500).

#### Telematics

| Change | Reported by | Fixed in |
| --- | --- | --- |
| Properties had several `rdfs:domain`/`rdfs:range` values, which RDFS reads as an intersection. Each property now has one domain and one range, as an `owl:unionOf` where needed, or is split when the meanings differ (`era:tariffs`, `era:route`). | [public](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/480) | telematics-pipeline |
| The aggregate declared both `http://data.europa.eu/949` and `http://data.europa.eu/949/` as `owl:Ontology`. It now declares only the canonical `http://data.europa.eu/949/`. | [public](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/484) | telematics-pipeline |
| Range unions of datatypes were typed `owl:Class`. They are now typed `rdfs:Datatype`, as OWL 2 requires. | [public](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/481) | xsd2rdf |
| Enumeration values kept only their first documentation text, as `skos:prefLabel`. Their descriptions and remarks are now written as `skos:definition` and `skos:note`. | internal | xsd2rdf |
| `rdfs:subPropertyOf` referred to non-existent DP/OP-suffixed properties. It now refers to the actual property. | internal | xsd2rdf |
| Multiple `xs:pattern` facets became separate `sh:pattern` constraints that all had to match. They now form one `sh:pattern` in which any of them matches. | internal | xsd2rdf |
| `xs:choice` was translated so that XSD-valid instances failed SHACL validation. Such instances now conform. | internal | xsd2rdf |
| Different domains generated SHACL PropertyShapes and NodeShapes with the same IRI, which merged them. These shapes are now split per domain. | internal | telematics-pipeline |
| B5 and B10 used `RequestorType` for two different concepts. It is now split into `UicRequestorType` and `BookingRequestorType`. | internal | telematics-pipeline |
| B10 and OSDM used `BookingRequest` for two unrelated messages. It is now split into separate classes. | internal | telematics-pipeline |
| B5 and B10 define the same `SynchroRequest`, with B10 a subset of B5. It is kept as one shared class. | internal | telematics-pipeline |
| Within a single domain, several NodeShapes targeted the same class (e.g. TAF `AdditionalCharges`). Each NodeShape now targets its own class. | internal | telematics-pipeline |
| OSDM properties that repeat across schemas lost their `rdfs:domain`/`rdfs:range`, and array properties had duplicate `sh:minCount`. Domains and ranges are now kept, and each array property has one `sh:minCount`. | internal | telematics-pipeline |
| NeTEx properties from the GML/SIRI namespaces had foreign URIs, and `LocationStructure/id` had conflicting datatypes. These properties now have ERA URIs, and the datatype conflict is resolved. | internal | telematics-pipeline |
| TAF Appendix E was left out of property IRI normalization. It is now included, and its collisions with TAF are resolved. | internal | telematics-pipeline |
| Generated entities did not record which source they come from. They now carry provenance metadata. | internal | telematics-pipeline |
| B12 conflicts were resolved differently in the local pipeline and in CI. Both now resolve them the same way. | internal | telematics-pipeline |
| Eight telematics properties shared their IRI with ERA core properties, so the aggregate gave them a second `rdfs:domain`/`rdfs:range`. The four TAF primary-location flags now use ERA's definition. `scope`, `faxNumber` and `letterMarking` are renamed to `priceScope`, `contactFaxNumber` and `designDataSetLetterMarking`. `direction` is split into `travelDirection`, `layoutDirection` and `tripDirection`. | internal | telematics-pipeline |
| OSDM SHACL constraints pointed to SKOS scheme IRIs with a double slash (`/concepts//`), which do not exist. They now point to the actual schemes. | internal | telematics-pipeline |
| OSDM enumerations declared inside `allOf` produced no SKOS scheme, although SHACL constraints referred to one. These schemes are now generated. | internal | telematics-pipeline |

### rc.2 - 2026-10-07

- Added the missing EVR indexes for registration status (`10.1`), name of authorising entity (`11.1`), date of authorisation (`11.5`) and date of revocation of authorisation (`11.8`), and made the EVR parameters modelled with `dcterms:` and `vpa:` properties (`10.1`, `11`, `11.1`, `11.3`, `11.5`–`11.8`) appear as EVR parameters in the EVR application guide. See issue [669](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/669).
- Added generic concepts `era-eeobl:AnyCCS` "Any CCS decision/set" (harmonised restriction code 2.4.10) and `era-eeobl:NoCCS` "No CCS decision/set" (2.3) to the `ETCSEquipmentLevels` concept scheme; existing ETCS concepts are now narrower concepts of `era-eeobl:AnyCCS`. See issue [875](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/875).
- Added generic concept `era-gsmrv:AnyGSMRVoice` "Any GSM-R voice radio decision/set" (2.4.20) to the `GSMRVersions` concept scheme; existing GSM-R versions are now narrower concepts of it. See issue [875](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/875).
- Added generic concept `era-gsmrrdc:AnyGSMRData` "Any GSM-R data radio decision/set" (2.4.21) to the `GSMRRadioDataCommunications` concept scheme; existing concepts except `None` are now narrower concepts of it. See issue [875](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/875).
- Regenerated the `VehicleTypeConfigurations` concept scheme. See issue [875](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/875).
- Added missing EVR shapes and annotations for registration status (`10.1`) and authorisation for placing on the market (`11`, `11.1`, `11.3`, `11.5`, `11.6`, `11.7`). See issue [885](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/885).
- Fixed the `sh:message` of `era-sh:DNvrollApplicability`, which referred to RINF indices 1.1.1.3.2.16.7 / 1.2.1.1.1.16.7 (dNvpotrp) instead of 1.1.1.3.2.16.1 / 1.2.1.1.1.16.1 (dNvroll). See issues [471](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/471), [894](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/894).
- Replaced regular-expression constraints with explicit numeric range constraints (`sh:minInclusive` / `sh:maxInclusive` / `sh:minExclusive` / `sh:maxExclusive`) on RINF numeric properties, and updated the corresponding error messages to state the allowed range and unit. See issue [899](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/899).
- Changed the datatype of `era:tNvovtrp` and `era:tNvcontact` to `xsd:unsignedInt` in shapes and adapted the range, both to align with the ontology restrictions. See issue [899](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/899).
- Specifically constrained `era:maximumBrakingDistance` to the plausible range 100 to 5000 m. See issue [899](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/899).
- NOT BACKWARD COMPATIBLE - narrowed the accepted range of `era:cantDeficiency` from -9999..9999 to -999..999 mm, to match the `+/-NNN` format declared in the ontology. Previously accepted four-digit cant deficiency values are now reported as violations. See issue [899](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/899).
- Adapted era:dNvroll range to follow the ontology restriction of 0 to 327670.0. See issue [899](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/899).
- Fixed the 5 km/h step rule of `era:vNvallowovtrp` / `era:vNvsupovtrp`: the previous constraint capped the value at three digits and accepted a literal comma. See issue [899](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/899).
- The decimal-point is no longer mandatory for `era:hotAxleBoxDetectorLocation` / `era:structureCheckLocation`: the previous patterns rejected whole-number values such as `1234`. See issue [899](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/899).
- Added `era:PlatformEdge` and `era:Siding` to the domain of `era:partOfTENT`, aligning their TEN-T modelling with `era:RunningTrack`, and adapted the SHACL shapes accordingly. See issue [902](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/902).
- Added `era:isPrimaryLocationOf` as the inverse of `era:primaryLocation`, with SHACL shapes requiring that a `era:PrimaryLocation` is the primary location of at most one `era:OperationalPoint`. See issue [907](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/907).
- NOT BACKWARD COMPATIBLE - A `era:RunningTrack` that is part of a `era:SectionOfLine` must now provide RINF parameters 1.1.1.1.2.4.1, 1.1.1.1.2.5, 1.1.1.1.2.6, 1.1.1.1.3.6, 1.1.1.1.4.2, 1.1.1.1.6.4, 1.1.1.1.6.5, 1.1.1.1.7.2, 1.1.1.1.7.4, 1.1.1.1.7.11, 1.1.1.5.1 and 1.1.1.5.2, either with a value or via `era:notApplicable` / `era:notYetAvailable`. See issue [910](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/910).
- On such tracks, `era:linesideDistanceIndication` (1.1.1.0.0.3) can now also be declared via `era:notApplicable` / `era:notYetAvailable`. See issue [910](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/910).
- Linked the `NSA-AuthorisingEntity` organisation role to its broader concepts `NSA` and `AuthorisingEntity` via `skos:broader`/`skos:narrower`, and removed it from the top concepts of the `OrgRoles` scheme. See issue [914](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/914).

### rc.1 - 2026-09-27

- Made `era:primaryLocationCode` [1..1], `era:primaryLocationName` [1..*] and `era:validity` [1..*] required on `era:PrimaryLocation`, and added a warning-level requirement for a geometry reachable via `era:netReference` / `geosparql:hasGeometry`. See issue [353](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/353).
- Changed the range of `era:rbcID` from `xsd:string` to `xsd:integer`. See issue [392](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/392).
- Clarified how to represent tracks equipped only with a Class B system. See issue [400](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/400).
- Added gauging profile BE4: era-gaugings:111. See issue [402](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/402).
- Removed the `sh:maxCount 1` constraint from the `era-sh:LineReferenceTunnelEnd` shape so the number of end-of-tunnel line references is no longer limited to one, matching the start-of-tunnel shape. The `sh:message` of both the tunnel end and tunnel start shapes was adjusted accordingly. See issue [445](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/445).
- Most node shapes in rinf are now sh:closed true to prevent additional properties from being added to the nodes. This is to ensure that the data conforms to the expected structure and does not contain unexpected or extraneous information. See issue [511](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/511).
- Added concepts `/302` "ESC-ES-111", `/303` "ESC-ES-112", `/304` "ESC-ES-122" and `/305` "ESC-ES-132" to `ETCSSystemCompatibilities` concept scheme. See issue [793](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/793).
- Made `era:hasTopoCoordinate` [1..1] on `era:NetPointReference`, requiring exactly one `era:TopologicalCoordinate` per net point reference. See issues [832](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/832), [431](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/431).
- Added `era:trainDetectionSystemRestriction` in order to cover for an older coded restriction (1.2) which was attributed to the wrong property. See issue [841](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/841).
- Added `era:forAreaOfUse` in order to accommodate those restrictions limited to a certain AoU (see for instance coded restriction 1.3) See issue [841](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/841).
- Removed unnecessary subClassOf of `era:Restriction` in some domains. See issue [841](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/841).
- Moved the platform height value 0 mm from ERATV (`era-ph-eratv:0`) to RINF (`era-ph:0`) in the `PlatformHeights` concept scheme. See issue [847](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/847).
- Changed `era:inNUTS3` `era:inSkosConceptScheme` to `http://data.europa.eu/nuts`. See issue [861](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/861).
- Moved the platform height value 1030 mm from ERATV (`era-ph-eratv:1030`) to RINF (`era-ph:1030`) in the `PlatformHeights` concept scheme. See issue [864](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/864).
- Added `skos:notation` to the non-draft concepts in the `VehicleRegistrationCase` scheme, matching each concept's URI local name.
- Fixed three `rdfs:seeAlso` values typed `xsd:anyURI` that were not valid URIs. See issues [464](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/464), [888](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/888).
- Enforced as violations the RINF properties previously validated only as warnings pending the "12 months after publication of Article 7 Guide" grace period, which has now elapsed. Removed the temporary future-required shapes (`era-sh:AsWKTFutureRequired`, `era-sh:RbcIDFutureRequired`, `era-sh:ETCSShapeWarning`, `era-sh:RunningTrackShapeWarning`) and moved their constraints to the equivalent violation-level shapes.
- Added the object property `era:billingOrganisation` (domain `era:Body`, range `era:Body`) so that an Applicant or a Keeper can point to the body holding its billing contact and billing information. The EVR shapes restrict it to at most one value and only allow it on bodies playing the Applicant or Keeper organisation role. See issue [828](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/828).
- Added missing `era:vehicleTechnicalDataCharacteristic` / `era:vehicleTechnicalObjCharacteristic` subPropertyOf axioms to 19 EVR-indexed properties.
- Completed `era:evrIndex` annotations for EVR parameters defined in Annex II to Commission Implementing Decision (EU) 2018/1614.
- Fixed era:quieterRoutesNoiseCategory's rdfs:label.
- Removed the manually curated `SubsidiaryLocationTypes` SKOS scheme (`era-skos-SubsidiaryLocationTypes.ttl`), to be superseded by the equivalent scheme generated by the telematics ontology pipeline.
- Added annotation property `era:usedInTelematics` to indicate whether a parameter or property is used in the Telematics domain.

## [v3.3.4] - 2026-08-10

- Added a SHACL-SPARQL constraint requiring non-deprecated properties with an `era:rinfIndex` and applicable to infrastructure elements to have a stable term status ([#825](https://gitlab.com/era-europa-eu/private/OPDU/SOT/rinf/ERA/era-vocabulary/-/issues/825)).
- Changed `vs:term_status` from "unstable" to "stable" for nine RINF properties applicable to infrastructure elements ([#825](https://gitlab.com/era-europa-eu/private/OPDU/SOT/rinf/ERA/era-vocabulary/-/issues/825)).
- Fix incorrect `rdfs:Bag` reference; use `rdf:Bag` instead ([#785](https://gitlab.com/era-europa-eu/private/OPDU/SOT/rinf/ERA/era-vocabulary/-/issues/785)).
- Removed `rdf:type owl:FunctionalProperty` from `era:errorCorrectionsOnboard` and removed the corresponding `sh:maxCount 1` SHACL constraint, as a track may require multiple on-board error corrections ([#783](https://gitlab.com/era-europa-eu/private/OPDU/SOT/rinf/ERA/era-vocabulary/-/issues/783), [#830](https://gitlab.com/era-europa-eu/private/OPDU/SOT/rinf/ERA/era-vocabulary/-/issues/830), [423](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/423) and [438](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/438)).
- Removed `rdf:type owl:FunctionalProperty` from `era:otherTrainProtection` and removed the corresponding `sh:maxCount 1` SHACL constraint, as a track may have several other train protection ([#830](https://gitlab.com/era-europa-eu/private/OPDU/SOT/rinf/ERA/era-vocabulary/-/issues/830) and [439](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/439)).
- Corrected the property hierarchies of `era:etcsBaselineIncompleteCompatibility` and `era:gsmrConstraintsOperateOnlyInCircuitSwitch` by replacing their object-property parents with the corresponding datatype-property parents ([#820](https://gitlab.com/era-europa-eu/private/OPDU/SOT/rinf/ERA/era-vocabulary/-/issues/820)).
- Removed the incorrect object-property parent axioms from `era:legacyRadioSystemComment` and `era:protectionLegacySystemComment` ([#820](https://gitlab.com/era-europa-eu/private/OPDU/SOT/rinf/ERA/era-vocabulary/-/issues/820)).
- Removed `rdf:type owl:FunctionalProperty` from `era:startLocation` and `era:endLocation` and removed the corresponding `sh:maxCount 1` SHACL constraints ([#838](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/work_items/838) and [445](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/445)).

## [v3.3.3] - 2026-07-28

- Removed SHACL pattern constraints from `era-sh:DNvovtrp` and `era-sh:DNvpotrp`.
- Changed the datatype of `era:dNvroll` from `xsd:decimal` to `xsd:double` and updated the corresponding scope note.

## [v3.3.2] - 2026-06-25

- Introduced ERATV `era:minInServiceWheelDiameter` property to distinguish RINF and ERATV semantics.
- Update Application Guide ERA/ERTMS/033281 v5.0 link.
- Fixed `era-sh:AccelerationLevelCrossingApplicability` (1.1.1.1.7.3) SPARQL constraint to require the value only when `era:hasLevelCrossings` is `true`, instead of whenever the boolean had any value ([#755](https://gitlab.com/era-europa-eu/private/OPDU/SOT/era-ontology/support-and-maintenance/-/issues/755)).
- Fix `era-sh:GaugingCheckLocationShape` pattern to allow negative values.
- Added `:541` (ZOV 7) to `GaugingProfiles` concept scheme.
- Added `:0` (0 mm) back to `PlatformHeights` concept scheme.
- More precise scope note for `era:atoGradeAutomation`.
- Clarify applicability of ERA principles for ontology extensions.
- Removed RINF-specific classes from the EVR application guide.
- Enforce [1..1] cardinality for era:inCountry for era:SectionOfLine.
- Removed `skos:altLabel` values from concepts that they were redundant with their respective `skos:prefLabel`.
- Added `:80` (760 mm) to `NominalTrackGauges` concept scheme.
- Added `:revocationRequested` to the `DocStates` concept scheme.
- Completed the `OrgRoles` concept scheme with missing roles.
- Regenerated the `VehicleTypeConfigurations` concept scheme.
- Relaxed cardinality validation on era:Body properties.
- Added the `ComplianceCheckResult` concept scheme.
- Adapted ERADIS shapes to comply with Article 7.
- Adapted `PermissionTypes` concept scheme to follow API/APOM modelling for EVR and ERADIS.
- Added new case constraints for EVR and ERADIS.
- Added constraint to enforce era:validity consistency between parent and child infrastructure elements.
- Deprecated `era:conditionsUseReflectivePlates`

## [v3.3.1] - 2026-05-29

- Added infrastructureManager cardinality [1..1] for SectionOfLine, Siding, PlatformEdge, Tunnel and RunningTrack.
- Removed non-rinf properties from the rinf application guide
- Added /130 "1950 mm (Type 1)" and /140 "1600 mm (GB, CTRL, FR)" to the OtherPantographHeads concept scheme
- Minor fix of improper SRS version on property era:etcsMVersion to 7.5.1.79
- add missing operational point types to related concept scheme: /20 "small station", /110 "technical change" and /150 "over crossing"
- Demoted severity of era:rbcID validation from Violation to Warning
- removed non-existing eratv index references.
- removed /Level_1, /Level_2, /Level_3 and /None concepts from ETCSEquipmentLevels concept scheme.
- enforce uri pattern for era:infrastructureManager values with warnings.
- added concepts /229 "ESC-FR-38-LGVSE", /300 "ESC-FR-39-LGVSE" and /301 "ESC-FR-40-LGVSE" to ETCSSystemCompatibilities concept scheme.

## [v3.3.0] - 2026-05-19

### Revision 2026-05-18

- Changed `era:protectionLegacySystem` `era:inSkosConceptScheme` to `http://data.europa.eu/949/concepts/train-protection-legacy-systems/TrainProtectionLegacySystems`.
- Removed ERATV-specific rules from the RINF application guide.
- Added missing Spain specific concepts to `era-tdssc:TrainDetectionSystemsSpecificChecks`.
- integrated first version of evr and eradis extensions

### Revision 2026-05-12

- Removed `rdf:type owl:FunctionalProperty` from `era:trainDetectionSystemSpecificCheck`.
- Removed `era:XMLName` for `era:maxFlangeHeight` and `era:maxDistConsecutiveAxle` as deprecated in RINF.

## [v3.2.2] - 2026-04-24

### Revision 2026-04-24

- Changed rdfs:range for the era:alternativeTypeName to rdf:langString.

### Revision 2026-04-21

- Added era:Siding to the domain of era:verificationINF, era:demonstrationINF and era:minimumHorizontalRadius, and adapted the SHACL shapes accordingly.
- Added missing era:XMLName "CRG_Needof555" on era:usesGroup555.
- Changed rdfs:domain of era:conditionsChargingElectricEnergyStorage and era:permissionChargingElectricEnergyTractionStandstill from era:ContactLineSystem to era:PlatformEdge.

### Revision 2026-04-20

- Removed era:Siding from the domain of era:maximumContactWireHeight and adapted the SHACL shapes accordingly.

### Revision 2026-04-07

- Removed useless shape references on era:etcsDegradedSituation, era:axleSpacingExplanation, era:etcsDataCommApp and era:linesideDistanceIndicationFrequency.
- Added property mapping to ERATV legislation.

### Revision 2026-03-30

- Removed functional Property for era:contactStripMaterial; harmonized range of era:maximumContactWireHeight to xsd:double in the ontology and adapted the SHACL shapes.

## [v3.2.1] - 2026-03-27

### RINF

- Fixed owl:versionIRI (formerly owl:versionURI used).
- Clearer validation message for era:nationalLine
- fix `era:minCount` typo in era-sh:RaisedPantographsDistanceAndSpeedShape
- Updated definitions of telematics location parameters based on the Sector Handbook.
- Enhanced consistency between the ontology and related shapes

### ERATV

- Display deprecated uris in the application guide.
- Remove duplication of shapes
- Enhanced consistency between the ontology and related shapes

## [v3.2.0] - 2026-03-20

### RINF

#### Revision 2026-03-17

- Updated SKOS lists and removed the functional property for era:frequencyBandsForDetection.
- Added rdf:List as the range for era:hasSequence and era:includes to align with SHACL expectations.
- Introduced stricter SHACL rules to prevent misuse of ERA ontology within RINF shapes.
- Adjusted era:gsmrConstraintsOperateOnlyInCircuitSwitch to xsd:string and converted it to a datatype property; removed its SKOS linkage.
- Corrected RINF index references and shifted archaic era:oclType to list-based representation.
- Fixed SHACL SPARQL logic for conditionsAppliedRegenerativeBraking and corrected its concept scheme.
- Deprecated tenGISId and removed its SHACL rules.
- Clarified Special(Tunnel)Area aspects in line with updated SKOS concept schemes.

#### Revision 2026-03-12

- Fixed `conditionsAppliedRegenerativeBraking` (1.1.1.2.2.4.1) SHACL SPARQL constraint: inverted FILTER logic so the field is required only when regenerative braking is "under conditions" (20) or "under conditions only for emergency brake" (40), and corrected concept scheme from `contact-line-systems` to `regenerative-braking` ([#301](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/work_items/301)).

### ERATV

#### Revision 2026-03-17

- Merged ERATV extension classes, properties, and SHACL shapes into the main ERA ontology.
- Introduced era:compatibleWithLineCategory for ERATV VehicleType and updated ERATV SHACL shapes accordingly.
- Clarified era:lineCategory as a RINF-only infrastructure property and removed ERATV‑specific metadata.
- Added the new DocStates concept scheme and updated era:state and its SHACL shapes to reference it.

## [v3.1.8] - 2026-03-03

### Revision 2026-03-03

- Fixed `HasPartTrackOP` SPARQL constraint: replaced broken `UNION`/`FILTER` pattern with `rdf:type/rdfs:subClassOf*` property path for matching `era:Track` and its subclasses.
- Added `era-op-types:140` (domestic border points) to the exclusion list in `HasPartTrackOP` SPARQL constraint.

### Revision 2026-03-02

- Made several ETCS properties, `geosparql:asWKT` and `era:rbcID` future-required (warning level).
- Added missing SHACL shape for `era:existenceOfIndustrialRisk` (1.1.0.0.1.1) targeting `SectionOfLine` and `CommonCharacteristicsSubset`.

### Revision 2026-02-27

- Updated domain definitions of properties with `era:rinfIndex` in the range 1.1.1.3.2.1–1.1.1.3.2.15 and 1.1.1.3.2.16.1–1.1.1.3.2.16.13 (excluding 1.1.1.3.2.16): replaced `era:Track`/`era:RunningTrack` with `era:ETCS` in `owl:unionOf` domain expressions.
- Changed `rdfs:range` of `era:canonicalURI` to `rdfs:Resource`.

### Revision 2026-02-26

- Moved `rdfs:label` SHACL constraint to `era:InfrastructureElement` level, removing redundant per-subclass bindings (Bridge, LevelCrossing, SpecialArea, SpecialTunnelArea, Switch) and replacing the dedicated LinearPositioningSystem Label shape with the generic RdfsLabel shape.
- Added RINF concept `era-lrs:100` "None" and renamed `era-lrs-eratv:None` prefLabel to "None - eratv" to disambiguate RINF and ERATV None concepts in LegacyRadioSystems.

### Revision 2026-02-25

- Restricted `MaxPermittedTrainLengthApplicability` SPARQL constraint to only check tracks that are part of a `era:SectionOfLine` ([#285](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/issues/285)).
- Corrected URIs of referenced concept schemes from the ERA Ontology.
- Corrected URIs of referenced shapes from the ERA Ontology.
- Added missing backward relationships to ERA Ontology from shapes.

### Revision 2026-02-24

- Removed `dcterms:relation` to non-existing `era:bridgeWindRestriction`.
- Fixed `REGEX` type error in SKOS concept scheme SPARQL constraints: wrapped IRI-typed `?concept` in `STR()` so `REGEX` receives an `xsd:string` as required by SPARQL 1.1 ([#276](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/issues/276)).
- Fixed `SolNatureApplicability` SPARQL constraint to also match tracks linked via `era:hasPart` (not only the deprecated `era:track`) ([#275](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/issues/275)).
- Fixed `EddyCurrentBrakingConditionsDocumentApplicability` SPARQL constraint to use concept URIs from the `eddy-current-braking` scheme instead of `magnetic-braking` ([#273](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/issues/273)).
- Fixed `NoRepeatedTrackIdsSoL` SPARQL constraint: removed wrongful `a era:OperationalPoint` type checks, as the constraint targets `era:SectionOfLine` subjects ([#270](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/issues/270)).
- Added "passenger stop" (`era-op-types:70`) to the exclusion list in `HasPartTrackOP` SPARQL constraint ([#269](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/issues/269)).
- Removed `owl:FunctionalProperty` from `era:lineReferenceTunnelStart` and `era:lineReferenceTunnelEnd`, and removed the corresponding `sh:maxCount 1` SHACL constraints, as tunnels may span multiple tracks ([#263](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/issues/263)).

### Revision 2026-02-23

- Fixed SPARQL constraint messages: ensure `?label`-like variables are always bound using `COALESCE`, preventing message construction failures when no label exists ([#264](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/issues/264)).
- Added `?path` binding to all SPARQL constraint `SELECT` clauses, enabling SHACL result paths to be reported in validation results ([#265](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/issues/265)).
- Moved `sh:severity` from `sh:SPARQLConstraint` instances to `sh:NodeShape` definitions to comply with the SHACL specification (domain of `sh:severity` is `sh:Shape`). Created dedicated `*SPARQLWarning` NodeShapes for constraints with `sh:Warning` severity ([#280](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/issues/280)).
- Fixed `conditionsAppliedRegenerativeBraking` applicability constraint to also check the `conditionalRegenerativeBrake` value, excluding cases where regenerative braking is not applicable or not present ([#268](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/issues/268)).
- Fixed `NoRepeatedPlatformIdsOP` SPARQL constraint to correctly detect duplicate `platformId` values ([#271](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/issues/271)).
- Fixed `NoRepeatedSidingIds` SPARQL constraint to correctly detect duplicate `sidingId` values ([#272](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/issues/272)).
- Fixed HABD SPARQL constraints: added missing `$this` in SELECT clauses ([#274](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/issues/274)).
- Fixed `SoLTrackDirectionMaxCount` SPARQL constraint to use `STR()` for IRI comparison in duplicate track direction filter ([#277](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/issues/277)).
- Fixed unbound variables in SPARQL constraint `SELECT` clauses: bound `?uopid` in `ReferenceBorderPointApplicability`, removed unbound `?value` from `NoRepeatedTrackIdsSoL`, and fixed `?opLabel` to `?slLabel` with `COALESCE` in `SubsidiaryLocationTypeSKOS` ([#278](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/issues/278)).

## [v3.1.7] - 2026-02-20

### Revision 2026-02-19

- Removed restriction 1:1 for `era:linesideDistanceIndicationAppearance` and updated the list of SKOS values ([#252](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/issues/252)).

### Revision 2026-02-17

- Created rdfs:seeAlso for mentions of see: inside skos:scopeNote to streamline the references.
- Fixed missing era:applicable values for era:platformHeight and era:rbcPhone.

### Revision 2026-02-16

- Added the property era:alternativeCode for managing RISC code for OCR+.

### Revision 2026-02-13

- Introduced class era:Activity as subclass of prov:Activity to support ERA-specific activity modelling.
- Introduced SKOS concept scheme era-act:Activities for typing ERA activities.
- Added concept era-act:RevocationCodeActivity to classify revocation events.
- Added object property era:changeActivity to link ERA resources (e.g. Body) to change activities.
- Added datatype property era:revokedCode (xsd:string) to represent the revoked organisation code value.
- Adopted dct:valid to express the effective date of the revocation.
- Clarified alignment with PROV-O (activities correspond to prov:Activity).

### Revision 2026-02-04

- Added vs:term_status \"unstable\" to era:exemptSpecialVehiclesFromATO, era:exemptSpecialVehiclesFromETCS and era:exemptSpecialVehiclesFromRMR.
- Added skos:editorialNote indicating that these three properties will be reviewed after the vote of the CCS TSI next amendment.

### Revision 2026-01-28

- Changed the range of era:trainIntegrityOnBoardRequired to xsd:boolean.
- Removed the legacy enumerated values (\"Y\",\"N\",\"Optional\") from the ontology.
- Updated SHACL validation to require a boolean value (true/false).
- Aligned the parameter with its RINF definition as a binary required / not required indication.
- Updated version number to v3.1.7 and prior version to v3.1.6

## [v3.1.6] - 2026-01-23

### Revision 2026-01-23

- Added clarification on era:etcsLevelType.

### Revision 2026-01-22

- Removed era:orientation (not used yet; overlaps with era:direction).
- Removed skos:editorialNote from era:direction.
- Removed the corresponding references to era:orientation from SHACL validation rules.
- Deprecated era:permitUseReflectivePlates and era:conditionsUseReflectivePlates.
- Updated their status to vs:term_status "archaic".
- Deactivated the corresponding SHACL validation rules.

### Revision 2026-01-11

- Added subclassOf era:Feature for CommonCharacteristicsSubset.
- Added era:inSkosConceptScheme annotations for era:linesideDistanceIndicationPositioning and added the corresponding SKOS file.

## [v3.1.5] - 2025-12-17

### Revision 2025-11-27

- Changed the domain of era:organisationCode from era:OrganisationRole to era:Body according to internal ERA decision on November 26th, 2025.

### Revision 2025-11-25

- Added era:maxPermittedTrainLength and the respective SHACL shapes

### Revision 2025-11-21

- Added missing owl:SubClassOf from era:NetRelation and era:Feature.

### Revision 2025-11-19

- Removed rdf:type owl:FunctionalProperty from era:wheelSetGauge and era:gaugingCheckLocation (issue 205)

### Revision 2025-11-17

- Created era:partOfTENT, era:typeOfTraffic, and era:europeanTransportCorridor

### Revision 2025-11-12

- Added era:XMLName annotations to new properties

### Revision 2025-10-31

- Created the TrainDetectionSystemsSpecificChecks SKOS ConceptScheme and the respective SKOS Concepts

### Revision 2025-10-29

- Added era:exemptSpecialVehiclesFromATO, era:exemptSpecialVehiclesFromRMR, and era:exemptSpecialVehiclesFromETCS, along with the respective SHACL shapes

### Revision 2025-10-22

- Added shapes for missing classes
- Added shapes for time related classes and property
- Renamed metadata version for v3.1.5

## [v3.1.4] - 2025-10-17

### Revision 2025-10-17

- Added era:RunningTrack as domain of era:vehiclesCompatibleTrafficLoad and era:vehicleTypesCompatibleTrafficLoad
- Added shapes for era:subsidiaryLocationCode

### Revision 2025-10-08

- Added missing annotations of deprecated properties with dcterms:isReplacedBy for era:passesThroughTunnel and era:platformEdge.

### Revision 2025-10-07

- Modified range of era:offsetFromOrigin to be xsd:double (see issue Gitlab #165)
- Updated the appropriate SHACL file

### Revision 2025-09-21

- Added era:inNUTS3 and era:passengerFlag with domain era:PrimaryLocation.
- Added corresponding shapes in the file era-shacl/RINF-primary-location.ttl

### Revision 2025-09-22

- Created SHACL validation for era:permitUseReflectivePlates

### Revision 2025-09-10

- Added skos:altLabel, new comment, and dcterms:source to era:redLightsRequired

### Revision 2025-09-08

- Added missing era:leagalDeadline for era:lineNationalId, era:startLocation, era:lineReferenceTunnelEnd, era:contactStripMaterialMetallicContent, era:hasEtcsNationalPacket44, and era:maximumInterferenceCurrentEvaluation

## [v3.1.3] - 2025-09-05

### Revision 2025-06-16

- Changed the range of `era:subsetName` and `era:subsidiaryLocationName` to rdf:langString for multilingual labels per language.

### Revision 2025-09-03

- Added `rdfs:subPropertyOf dcterms:identifier` to era:hotAxleBoxDetectorIdentification, era:lineId, era:platformId, era:radioNetworkId and era:tenGISId.

### Revision 2025-08-26

- Removed the `rdfs:subClassOf` axiom of era:CommonCharacteristicsSubset rdfs:subClassOf rdf:List.
- Changed the range of `era:primaryLocationName `to `rdf:langString` for multilingual labels per language.

### Revision 2025-08-18

- Updated the definitions and concepts for era-skos-SignalTypes
- Added initial concepts for era-skos-referenceSystems

### Revision 2025-07-24

- Changed the SHACL validations of `era:hasPart` to make required relations specific to the subclasses of InrastructureElement.

### Revision 2025-07-21

- Changed the range of `era:startsAt` and `era:endsAt` from era:TopologicalCoordinates to era:NetPointReference as outlined in the RINF overview figures.

## [v3.1.2] - 2025-06-27

### Revision 2025-06-16

- Added SHACL constraint for era:redLightsRequired country applicability

### Revision 2025-06-09

- Updated the formatNote of era:trackPhaseInfo and era:trackSystemSeparationInfo
- Deprecated era:phaseInfoChangeSupplySystem and era:systemSeparationInfoChangeSupplySystem
- Fixed unitOfMeasure annotations that used https://qudt.org/vocab/unit/ (with https) instead of the defined prefix unit (which is with http)
- Add missing axiom era:PrimaryLocation rdfs:subClassOf era:InfrastructureElement

### Revision 2025-05-26

- Fixed the typo in the name of existanceOfIndustrialRisk (-> existenceOfIndustrialRisk) and corrected the legalDeadline according to the legislation

### Revision 2025-05-21

- Removed the XMLName annotation from the new entities

## [v3.1.1] - 2025-05-12

### Revision 2025-05-09

- Added rdfs:label, rdfs:comment, and rdfs:seeAlso to era:vehicleCategory and era:vehicleSubCategory

### Revision 2025-05-06

- Removed the rdfs:subPropertyOf annotation from era:minVehicleImpedanceVoltages

### Revision 2025-05-05

- Removed the RINF annotations (XMLname, rinfIndex, and legalDeadline) from etcsNationalPacket44Function
- Added the deprecated and isReplacedBy annotations to etcsNationalPacket44 that was missing, and the respective dct:replaces annotations to etcsNationalPacket44Function and hasEtcsNationalPacket44
- Removed the RINF annotations (XMLname, rinfIndex, and legalDeadline) from etcsRestrictionsConditionsDoc

### Revision 2025-04-30

- added rdfs:subClassOf era:Feature annotation for era:InfrastructureElement and era:NetElement

## [v3.1.0] - 2025-03-31

See notes [here](https://gitlab.com/era-europa-eu/public/interoperable-data-programme/era-ontology/era-ontology/-/releases/v3.1.0#change-log-since-v300)
