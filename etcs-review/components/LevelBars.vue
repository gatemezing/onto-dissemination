<script setup lang="ts">
import { computed, ref } from 'vue'
import q from '../data/rinf-etcs-quality.json'

/**
 * Every ETCS object a running track in force points to (era:etcs), by its era:etcsLevelType, distinct across datasets.
 * From data/rinf-etcs-quality.json (scripts/measure_rinf_etcs.py).
 */
const t = q.totals.etcsByLevel as Record<string, number>
const ROWS = [
  ['20', 'Level 1', 'l1', 'installed'], ['30', 'Level 2', 'l2', 'installed'], ['80', 'Level 3', 'l3', 'installed'],
  ['50', 'Level 0', 'na', 'other level'], ['60', 'NTC', 'na', 'other level'], ['70', 'Under construction', 'na', 'other level'],
  ['10', '“N” — code 10, retired', 'retired', 'retired code'], ['40', 'old Level 3 — code 40, retired', 'retired', 'retired code'],
  ['not applicable', 'Level declared not applicable', 'light', 'no level'], ['not yet available', 'Level declared not yet available', 'light', 'no level'],
  ['no level', 'No level at all', 'miss', 'no level'],
] as const
const rows = computed(() => ROWS.map(([k, l, c, g]) => ({ k, l, c, g, n: t[k] ?? 0 })))
const total = computed(() => rows.value.reduce((s, r) => s + r.n, 0))
const MAX = computed(() => Math.max(...rows.value.map(r => r.n)))
const BW = 330, LX = 220
const w = (v: number) => Math.max((v / MAX.value) * BW, v ? 3 : 0)
const tip = ref<string | null>(null)
const fmt = (n: number) => n.toLocaleString('en-GB')
</script>

<template>
  <div class="lb">
    <svg :viewBox="`0 0 640 ${rows.length * 27 + 8}`" class="panel">
      <g v-for="(r, i) in rows" :key="r.k" :transform="`translate(0, ${4 + i * 27})`"
         @mouseenter="tip = `${r.l}: ${fmt(r.n)} ETCS objects (${(100 * r.n / total).toFixed(1)} % of ${fmt(total)})`" @mouseleave="tip = null">
        <rect x="0" y="-2" width="640" height="26" class="hit" />
        <text :x="LX - 10" y="16" class="rl" :class="{ strong: r.g === 'installed' }">{{ r.l }}</text>
        <rect :x="LX" y="4" :width="w(r.n)" height="15" rx="3" :class="['bar', r.c]" />
        <text :x="LX + w(r.n) + 7" y="16" class="vl">{{ fmt(r.n) }}</text>
      </g>
    </svg>
    <div class="tip">{{ tip ?? `${fmt(total)} ETCS objects in force on ${q.inForceOn}. Hover a bar for its share.` }}</div>
  </div>
</template>

<style scoped>
.lb { font-family: var(--era-font); }
.panel { width: 100%; height: auto; }
.rl { text-anchor: end; font-size: 13px; fill: var(--c-ink); }
.rl.strong { font-weight: 700; }
.bar.l1 { fill: var(--c-l1); } .bar.l2 { fill: var(--c-l2); } .bar.l3 { fill: var(--c-l3); }
.bar.na { fill: var(--c-ink-subtle); } .bar.retired { fill: var(--c-retired); }
.bar.light { fill: var(--c-na); } .bar.miss { fill: var(--c-miss); }
.vl { font-size: 12.5px; font-weight: 700; fill: var(--c-ink); font-variant-numeric: tabular-nums; }
.hit { fill: transparent; } g:hover > .hit { fill: var(--c-surface); }
.tip { font-size: 12px; color: var(--c-ink-mod); min-height: 18px; }
</style>
