<script setup lang="ts">
import { computed, ref } from 'vue'
import q from '../data/rinf-etcs-quality.json'
import onto from '../data/ontology-etcs.json'

/**
 * The 27 parameters the v4.0.0 rule requires of an installed ETCS (level 1, 2 or 3), as RINF publishes them today:
 * a value, era:notYetAvailable (which the rule accepts), era:notApplicable (which it does not), or nothing.
 * dataset: a dataset code (e.g. "0080") for one infrastructure manager; all of RINF, distinct objects, otherwise.
 */
const props = defineProps<{ dataset?: string, height?: number }>()
const SHORT: Record<string, string> = {
  etcsBaseline: 'Baseline', etcsInfillLineAccess: 'Infill line access', etcsInfill: 'Infill', hasEtcsNationalPacket44: 'Packet 44 (yes/no)',
  etcsNationalPacket44Function: 'Packet 44 function', hasETCSRestrictionsConditions: 'Restrictions (yes/no)',
  etcsRestrictionsConditionsDoc: 'Restrictions document', trainIntegrityOnBoardRequired: 'Train integrity', etcsSystemCompatibility: 'System compatibility',
  etcsMVersion: 'M_version', etcsTransmitsTrackConditions: 'Track conditions (yes/no)', etcsTransmittedTrackConditions: 'Track conditions sent',
  etcsImplementsLevelCrossingProcedure: 'Level crossing procedure', reasonsEtcsRadioBlockCenterReject: 'RBC reject reasons',
  dNvroll: 'D_NVROLL', qNvemrrls: 'Q_NVEMRRLS', vNvallowovtrp: 'V_NVALLOWOVTRP', vNvsupovtrp: 'V_NVSUPOVTRP', dNvovtrp: 'D_NVOVTRP',
  tNvovtrp: 'T_NVOVTRP', dNvpotrp: 'D_NVPOTRP', tNvcontact: 'T_NVCONTACT', mNvcontact: 'M_NVCONTACT', mNvderun: 'M_NVDERUN',
  qNvdriverAdhes: 'Q_NVDRIVER_ADHES', qNvsbtsmperm: 'Q_NVSBTSMPERM', nationalValuesBrakeModel: 'NV brake model',
}
const index = Object.fromEntries((onto.properties as any[]).map(p => [p.p.slice(4), (p.rinfIndex[0] || '').replace('1.1.1.3.2', '')]))
const order = (p: string) => { const i = index[p]; return i ? i.slice(1).split('.').map(Number) : [99] }
const source = computed(() => props.dataset ? (q.datasets as any[]).find(d => d.dataset === props.dataset)?.required ?? {} : q.totals.required)
const rows = computed(() => Object.entries(source.value as Record<string, any>)
  .map(([p, v]) => {
    const nothing = Math.max(0, v.installed - v.present - v.notYetAvailable - v.notApplicable)
    return { p, l: SHORT[p] ?? p, ix: index[p] || '—', ...v, nothing }
  })
  .sort((a, b) => { const x = order(a.p), y = order(b.p); for (let i = 0; i < 4; i++) if ((x[i] ?? 0) !== (y[i] ?? 0)) return (x[i] ?? 0) - (y[i] ?? 0); return 0 }))
const installed = computed(() => rows.value[0]?.installed ?? 0)
const BW = 380, LX = 200, RH = props.height ?? 15
const w = (v: number) => installed.value ? (v / installed.value) * BW : 0
const tip = ref<string | null>(null)
const fmt = (n: number) => n.toLocaleString('en-GB')
</script>

<template>
  <div class="cp">
    <div class="legend">
      <span><i class="k present" /> value</span><span><i class="k nya" /> declared not yet available</span>
      <span><i class="k na" /> declared not applicable</span><span><i class="k nothing" /> nothing</span>
      <span class="muted">· of {{ fmt(installed) }} installed ETCS</span>
    </div>
    <svg :viewBox="`0 0 640 ${rows.length * RH + 6}`" class="panel">
      <g v-for="(r, i) in rows" :key="r.p" :transform="`translate(0, ${3 + i * RH})`"
         @mouseenter="tip = `${r.l} (1.1.1.3.2${r.ix}): value ${fmt(r.present)} · not yet available ${fmt(r.notYetAvailable)} · not applicable ${fmt(r.notApplicable)} · nothing ${fmt(r.nothing)}`"
         @mouseleave="tip = null">
        <rect x="0" y="0" width="640" :height="RH" class="hit" />
        <text x="4" :y="RH - 4" class="ix">{{ r.ix }}</text>
        <text :x="LX - 8" :y="RH - 4" class="rl">{{ r.l }}</text>
        <rect :x="LX" y="2" :width="w(r.present)" :height="RH - 4" class="present" />
        <rect :x="LX + w(r.present)" y="2" :width="w(r.notYetAvailable)" :height="RH - 4" class="nya" />
        <rect :x="LX + w(r.present) + w(r.notYetAvailable)" y="2" :width="w(r.notApplicable)" :height="RH - 4" class="na" />
        <rect :x="LX + w(r.present) + w(r.notYetAvailable) + w(r.notApplicable)" y="2" :width="w(r.nothing)" :height="RH - 4" class="nothing" />
        <text :x="LX + BW + 8" :y="RH - 4" class="pct">{{ installed ? Math.round(100 * r.present / installed) : 0 }} %</text>
      </g>
    </svg>
    <div class="tip">{{ tip ?? 'Hover a parameter for its counts. The percentage is the share with a value.' }}</div>
  </div>
</template>

<style scoped>
.cp { font-family: var(--era-font); }
.legend { display: flex; gap: 12px; flex-wrap: wrap; font-size: 12px; color: var(--c-ink-mod); margin-bottom: 2px; }
.k { display: inline-block; width: 14px; height: 9px; border-radius: 2px; margin-right: 4px; vertical-align: middle; }
.k.present, .present { background: var(--c-l1); fill: var(--c-l1); }
.k.nya, .nya { background: var(--c-yellow); fill: var(--c-yellow); }
.k.na, .na { background: var(--c-na); fill: var(--c-na); }
.k.nothing, .nothing { background: var(--c-miss); fill: var(--c-miss); }
.panel { width: 100%; height: auto; }
.ix { font-size: 10px; fill: var(--c-ink-subtle); font-variant-numeric: tabular-nums; }
.rl { text-anchor: end; font-size: 11.5px; fill: var(--c-ink); }
.pct { font-size: 11px; fill: var(--c-ink-mod); font-variant-numeric: tabular-nums; }
.hit { fill: transparent; } g:hover > .hit { fill: var(--c-surface); }
.tip { font-size: 11.5px; color: var(--c-ink-mod); min-height: 17px; }
.muted { color: var(--c-ink-subtle); }
</style>
