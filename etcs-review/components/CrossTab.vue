<script setup lang="ts">
import { computed } from 'vue'
import q from '../data/rinf-etcs-quality.json'
import onto from '../data/ontology-etcs.json'

/**
 * Installed ETCS (level 1, 2 or 3) in force: era:etcsBaseline against era:etcsMVersion, as published.
 * Marked for a check, not called wrong: a trackside of Baseline 2 or earlier (SRS ≤ 2.3.0d) operating
 * system version 2.x or later, which the Baseline 3 specifications introduced.
 */
const label = (scheme: string, code: string) =>
  ((onto.schemes as any)[scheme]?.concepts as any[] ?? []).find(c => c.code === code)?.label ?? code
const cells = q.baselineByMVersion as { baseline: string, mVersion: string, n: number }[]
const bs = computed(() => [...new Set(cells.map(c => c.baseline))].sort((a, b) => (a === '—' ? 1 : b === '—' ? -1 : a.localeCompare(b))))
const ms = computed(() => [...new Set(cells.map(c => c.mVersion))].sort((a, b) => (a === '—' ? 1 : b === '—' ? -1 : a.localeCompare(b))))
const n = (b: string, m: string) => cells.find(c => c.baseline === b && c.mVersion === m)?.n ?? 0
const check = (b: string, m: string) => ['00', '10', '20'].includes(b) && m !== '—' && m >= '20'
const flagged = computed(() => cells.filter(c => check(c.baseline, c.mVersion)).reduce((s, c) => s + c.n, 0))
const fmt = (x: number) => x ? x.toLocaleString('en-GB') : ''
const shortB = (b: string) => b === '—' ? 'not published' : label('etcs-baselines', b).replace(/ - SRS /, ' · SRS ')
</script>

<template>
  <div>
    <table class="ct">
      <thead><tr><th>Baseline ↓ · M_version →</th><th v-for="m in ms" :key="m" class="n">{{ m === '—' ? 'none' : label('etcs-m-versions', m) }}</th></tr></thead>
      <tbody>
        <tr v-for="b in bs" :key="b">
          <td>{{ shortB(b) }}</td>
          <td v-for="m in ms" :key="m" class="n" :class="{ chk: check(b, m) && n(b, m), none: m === '—' || b === '—' }">{{ fmt(n(b, m)) }}</td>
        </tr>
      </tbody>
    </table>
    <div class="note"><span class="sw" /> {{ flagged.toLocaleString('en-GB') }} objects pair a Baseline 2 (or earlier) trackside with system version 2.x or later — worth a check with their managers.</div>
  </div>
</template>

<style scoped>
.ct { width: 100%; font-size: 11.5px; border-collapse: collapse; font-family: var(--era-font); }
.ct th, .ct td { padding: 3px 6px !important; border-bottom: 1px solid var(--c-stroke); }
.ct th { font-size: 10.5px; color: var(--c-ink-mod); font-weight: 600; }
.ct .n { text-align: right; font-variant-numeric: tabular-nums; }
.ct td.none { color: var(--c-ink-mod); }
.ct td.chk { background: var(--c-warn-bg); color: var(--c-warn-ink); font-weight: 700; outline: 1.5px solid var(--c-retired); }
.note { font-size: 11.5px; color: var(--c-ink-mod); margin-top: 6px; }
.sw { display: inline-block; width: 12px; height: 9px; background: var(--c-warn-bg); outline: 1.5px solid var(--c-retired); margin-right: 4px; }
</style>
