<script setup lang="ts">
import q from '../data/rinf-etcs-quality.json'

/** The v4.0.0 ETCS rule against RINF, read four ways (scripts/measure_rinf_etcs.py, query "readings_total"). */
const r = q.readings as Record<string, number>
const ROWS: [string, number, string, string][] = [
  ['Installed ETCS in force (level 1, 2 or 3)', r.installed, 'base', ''],
  ['Pass the rule as written', r.asWritten, 'bad', 'every one of the 27 parameters, or “not yet available”'],
  ['Pass, read conditionally', r.conditional, 'mid', 'restrictions document, packet 44 function, track conditions asked only where their yes/no says yes'],
  ['… and “not applicable” accepted', r.conditionalNotApplicableAccepted, 'good', 'as managers often answer'],
]
const BW = 430, LX = 0
const w = (v: number) => Math.max((v / r.installed) * BW, v ? 3 : 0)
const fmt = (n: number) => n.toLocaleString('en-GB')
</script>

<template>
  <svg viewBox="0 0 640 228" class="rr">
    <g v-for="(row, i) in ROWS" :key="row[0]" :transform="`translate(0, ${6 + i * 56})`">
      <text :x="LX" y="12" class="rl">{{ row[0] }}</text>
      <rect :x="LX" y="18" :width="BW" height="18" rx="3" class="track" />
      <rect :x="LX" y="18" :width="w(row[1])" height="18" rx="3" :class="row[2]" />
      <text :x="LX + BW + 10" y="32" class="vl">{{ fmt(row[1]) }}</text>
      <text :x="LX" y="50" class="sub">{{ row[3] }}</text>
    </g>
  </svg>
</template>

<style scoped>
.rr { width: 100%; height: auto; font-family: var(--era-font); }
.rl { font-size: 13.5px; font-weight: 600; fill: var(--c-ink); }
.sub { font-size: 11px; fill: var(--c-ink-mod); }
.track { fill: var(--c-surface); stroke: var(--c-stroke); }
.base { fill: var(--c-l1); } .bad { fill: var(--c-miss); } .mid { fill: var(--c-retired); } .good { fill: var(--c-good); }
.vl { font-size: 15px; font-weight: 700; fill: var(--c-ink); font-variant-numeric: tabular-nums; }
</style>
