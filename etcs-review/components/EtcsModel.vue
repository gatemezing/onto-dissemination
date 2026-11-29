<script setup lang="ts">
import { computed } from 'vue'
import onto from '../data/ontology-etcs.json'

/**
 * The trackside ETCS model of ERA Ontology v4.0.0, as the ontology and its RINF shapes state it.
 * Code-list sizes and RCC flags come from data/ontology-etcs.json (extracted from the v4.0.0 tag); the layout is drawn by hand.
 * Red: the two parameters the ETCS rule requires on the ETCS object, whose rdfs:domain is the track.
 */
const size = (s: string) => (onto.schemes as Record<string, { size: number }>)[s]?.size ?? 0
const rcc = new Set(onto.checks.rcc.map((p: string) => p.slice(4)))
const X = 256   // left edge of the text inside the ETCS box
const groups = computed(() => [
  { title: 'Level and version', y: 78, rows: [
    ['1', 'Level', `SKOS ${size('etcs-levels')}`, 'etcsLevelType'],
    ['2', 'Baseline', `SKOS ${size('etcs-baselines')}`, 'etcsBaseline'],
    ['9', 'System compatibility', `SKOS ${size('etcs-system-compatibilities')}`, 'etcsSystemCompatibility'],
    ['10', 'M_version', `SKOS ${size('etcs-m-versions')}`, 'etcsMVersion']] },
  { title: 'Infill', y: 160, rows: [
    ['3', 'Infill line access', 'yes / no', 'etcsInfillLineAccess'],
    ['4', 'Infill', `SKOS ${size('etcs-infills')}`, 'etcsInfill']] },
  { title: 'Functions and conditions', y: 210, rows: [
    ['5', 'National packet 44', 'yes / no', 'hasEtcsNationalPacket44'],
    ['6', 'Restrictions or conditions', 'yes / no', 'hasETCSRestrictionsConditions'],
    ['8', 'Train integrity on board', 'yes / no', 'trainIntegrityOnBoardRequired'],
    ['12', 'Track conditions', `yes / no · SKOS ${size('transmitted-tcs')}`, 'etcsTransmitsTrackConditions'],
    ['13', 'Level crossing procedure', 'yes / no', 'etcsImplementsLevelCrossingProcedure'],
    ['15', 'RBC reject reasons', `SKOS ${size('etcs-rbc-reject-reasons')}`, 'reasonsEtcsRadioBlockCenterReject']] },
])
</script>

<template>
  <svg viewBox="0 0 960 420" class="m" role="img" aria-label="The trackside ETCS model of ERA Ontology v4.0.0">
    <defs>
      <marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="arh" /></marker>
      <marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="arh bad" /></marker>
    </defs>

    <!-- where an ETCS hangs: the track, or a common-characteristics subset of a section -->
    <rect x="4" y="112" width="196" height="46" rx="8" class="cls" />
    <text x="102" y="131" class="cn mid">era:RunningTrack</text><text x="102" y="148" class="cs mid">RINF 1.1.1 · 1.2.1</text>
    <rect x="4" y="182" width="196" height="54" rx="8" class="cls" />
    <text x="102" y="199" class="cn mid sm">era:CommonCharacteristics</text><text x="102" y="213" class="cn mid sm">Subset</text>
    <text x="102" y="228" class="cs mid">part of a section of line</text>
    <path d="M200,135 C218,135 218,150 238,150" class="ln" marker-end="url(#ar)" />
    <path d="M200,209 C218,209 218,162 238,160" class="ln" marker-end="url(#ar)" />
    <text x="234" y="104" class="lbl end">era:etcs</text>

    <!-- the ETCS object and its parameters (RINF 1.1.1.3.2.x on sections, 1.2.1.1.1.x in stations) -->
    <rect x="240" y="8" width="368" height="404" rx="12" class="etcs" />
    <text :x="X" y="32" class="cn big">era:ETCS</text>
    <text x="594" y="32" class="cs end">RINF 1.1.1.3.2.x · 1.2.1.1.1.x</text>
    <text :x="X" y="50" class="cs">one per track; the rule ties 27 parameters to the level</text>
    <g v-for="g in groups" :key="g.title">
      <text :x="X" :y="g.y" class="gt">{{ g.title }}</text>
      <g v-for="(r, i) in g.rows" :key="r[3]" :transform="`translate(${X}, ${g.y + 5 + i * 15})`">
        <text x="0" y="10" class="ix">.{{ r[0] }}</text>
        <text x="28" y="10" class="pn">{{ r[1] }}</text>
        <text x="200" y="10" class="pv">{{ r[2] }}</text>
        <g v-if="rcc.has(r[3])"><rect x="308" y="0" width="30" height="13" rx="4" class="rcc" /><text x="323" y="10" class="rcct">RCC</text></g>
      </g>
    </g>
    <text :x="X" y="318" class="gt">National values · SUBSET-026</text>
    <text :x="X" y="335" class="pn nv">.16.1–.16.13: D_NVROLL, Q_NVEMRRLS,</text>
    <text :x="X" y="350" class="pn nv">V_NVALLOWOVTRP, V_NVSUPOVTRP, D_NVOVTRP,</text>
    <text :x="X" y="365" class="pn nv">T_NVOVTRP, D_NVPOTRP, T_NVCONTACT,</text>
    <text :x="X" y="380" class="pn nv">M_NVCONTACT, M_NVDERUN, Q_NVDRIVER_ADHES,</text>
    <text :x="X" y="395" class="pn nv">Q_NVSBTSMPERM, brake model</text>

    <!-- the vehicle side: three properties are the same IRIs as on the trackside -->
    <rect x="640" y="8" width="314" height="134" rx="10" class="cls veh" />
    <text x="656" y="30" class="cn">era:VehicleType</text><text x="940" y="30" class="cs end">ERATV 4.13</text>
    <text x="656" y="50" class="pn">the same properties as the trackside:</text>
    <text x="656" y="67" class="pv">etcsBaseline · etcsInfill</text>
    <text x="656" y="83" class="pv">etcsSystemCompatibility</text>
    <text x="656" y="105" class="pn">on board only:</text>
    <text x="656" y="122" class="pv">etcsOnboardSystemVersions</text>
    <rect x="852" y="112" width="30" height="13" rx="4" class="rcc" /><text x="867" y="122" class="rcct">RCC</text>
    <path d="M608,95 C624,95 624,64 638,64" class="ln dash" marker-end="url(#ar)" />

    <!-- the RBC: an infrastructure element nothing points to -->
    <rect x="640" y="156" width="314" height="102" rx="10" class="cls" />
    <text x="656" y="177" class="cn">era:RadioBlockCenter</text><text x="940" y="177" class="cs end">RINF 1.1.1.3.2.17</text>
    <text x="656" y="196" class="pv">rbcID · rbcPhone</text>
    <text x="656" y="214" class="pn"><tspan class="bad">rbcID is xsd:integer since v4.0.0</tspan></text>
    <text x="656" y="231" class="pn">no property links an ETCS to it</text>
    <text x="656" y="248" class="cs">subclass of era:InfrastructureElement</text>
    <path d="M608,218 L638,218" class="ln dash muted" />

    <!-- what the rule asks of the ETCS but the ontology puts on the track -->
    <rect x="640" y="274" width="314" height="138" rx="10" class="cls badbox" />
    <text x="656" y="296" class="cn">on the track: rdfs:domain era:Track</text>
    <text x="656" y="316" class="pv">etcsNationalPacket44Function</text>
    <text x="656" y="333" class="pv">etcsRestrictionsConditionsDoc</text>
    <text x="656" y="353" class="cs">no RINF index · shapes target era:Track</text>
    <text x="656" y="377" class="pn"><tspan class="bad">yet the v4.0.0 rule requires both</tspan></text>
    <text x="656" y="394" class="pn"><tspan class="bad">on the ETCS object</tspan></text>
    <path d="M638,330 C622,330 624,232 610,226" class="ln bad dash" marker-end="url(#arr)" />
  </svg>
</template>

<style scoped>
.m { width: 100%; height: auto; max-height: 412px; font-family: var(--era-font); }
.cls { fill: var(--c-surface); stroke: var(--c-stroke); stroke-width: 1.5; }
.cls.veh { stroke: var(--c-xsd); }
.cls.badbox { fill: var(--c-bad-bg); stroke: var(--c-bad); stroke-dasharray: 5 3; }
.etcs { fill: var(--c-owl-bg); stroke: var(--c-owl); stroke-width: 2; }
.cn { font-size: 13px; font-weight: 700; fill: var(--c-heading); }
.cn.sm { font-size: 11.5px; }
.mid { text-anchor: middle; }
.cn.big { font-size: 17px; }
.cs { font-size: 10.5px; fill: var(--c-ink-mod); }
.end { text-anchor: end; }
.gt { font-size: 10.5px; font-weight: 700; fill: var(--c-owl); letter-spacing: .04em; text-transform: uppercase; }
.ix { font-size: 11px; fill: var(--c-ink-subtle); font-variant-numeric: tabular-nums; }
.pn { font-size: 12px; fill: var(--c-ink); }
.pn.nv { font-size: 11.5px; }
.pv { font-size: 11px; fill: var(--c-ink-mod); font-family: ui-monospace, Menlo, monospace; }
.rcc { fill: var(--c-shacl-bg); stroke: var(--c-shacl); }
.rcct { font-size: 9.5px; font-weight: 700; fill: var(--c-shacl); text-anchor: middle; }
.ln { fill: none; stroke: var(--c-ink-mod); stroke-width: 1.6; }
.ln.dash { stroke-dasharray: 5 4; }
.ln.bad { stroke: var(--c-bad); }
.ln.muted { stroke: var(--c-ink-subtle); }
.arh { fill: var(--c-ink-mod); } .arh.bad { fill: var(--c-bad); }
.lbl { font-size: 10.5px; fill: var(--c-ink-mod); font-family: ui-monospace, Menlo, monospace; }
.bad { fill: var(--c-bad); }
</style>
