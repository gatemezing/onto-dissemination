<script setup lang="ts">
import { computed } from 'vue'
import onto from '../data/ontology-etcs.json'

/**
 * The trackside ETCS parameters of RINF (1.1.1.3.2.x) as ERA Ontology v4.0.0 states them: index, label, values,
 * route-compatibility flag, ERATV counterpart and legal deadline. From data/ontology-etcs.json.
 * nationalValues: false folds the 13 SUBSET-026 national values into one line.
 */
const props = defineProps<{ nationalValues?: boolean }>()
const P = onto.properties as any[]
const idx = (p: any) => (p.rinfIndex as string[]).find(i => i.startsWith('1.1.1.3.2')) || ''
const key = (i: string) => i.split('.').slice(5).map(Number)
const deadline = (p: any) => {
  const d = (p.legalDeadline as string[]).find(x => !/OP tracks/.test(x)) || p.legalDeadline[0] || ''
  return d.replace('In accordance with Implementing Decision 2014/880/EU and by ', '').replace('12 months after publication of Article 7 Guide', 'Art. 7 Guide + 12 months')
}
const values = (p: any) => p.schemeSize ? `${p.schemeSize} codes` : (p.range as string[]).map(r => r.replace('xsd:', '')).join(', ') || '—'
const rows = computed(() => {
  const all = P.filter(p => idx(p) && idx(p) !== '1.1.1.3.2' && idx(p) !== '1.1.1.3.2.16' && !p.deprecated)
    .sort((a, b) => { const x = key(idx(a)), y = key(idx(b)); for (let i = 0; i < 3; i++) if ((x[i] ?? 0) !== (y[i] ?? 0)) return (x[i] ?? 0) - (y[i] ?? 0); return 0 })
  if (props.nationalValues) return all
  const nv = all.filter(p => idx(p).startsWith('1.1.1.3.2.16.'))
  return [...all.filter(p => !idx(p).startsWith('1.1.1.3.2.16.')), { nv: true, n: nv.length, deadline: deadline(nv[0]) }]
    .sort((a: any, b: any) => (a.nv ? 16 : key(idx(a))[0]) - (b.nv ? 16 : key(idx(b))[0]))
})
</script>

<template>
  <table class="pt">
    <thead><tr><th>RINF</th><th>Parameter</th><th>Values</th><th>RCC</th><th>ERATV</th><th>Due</th></tr></thead>
    <tbody>
      <tr v-for="r in rows" :key="r.nv ? 'nv' : r.p">
        <template v-if="r.nv">
          <td class="ix">.16.1–.13</td><td class="lb"><b>{{ r.n }} national values</b> (SUBSET-026): D_NVROLL … brake model</td>
          <td>m, km/h, s, codes</td><td /><td /><td class="dl">{{ r.deadline }}</td>
        </template>
        <template v-else>
          <td class="ix">{{ idx(r).replace('1.1.1.3.2', '') }}</td><td class="lb" :title="`${r.label} — ${r.p}`">{{ r.label }}</td><td>{{ values(r) }}</td>
          <td>{{ r.rcc ? '●' : '' }}</td><td class="ix">{{ (r.eratvIndex || []).join(', ') }}</td><td class="dl">{{ deadline(r) }}</td>
        </template>
      </tr>
    </tbody>
  </table>
</template>

<style scoped>
.pt { width: 100%; font-size: 11px; border-collapse: collapse; font-family: var(--era-font); }
.pt th, .pt td { padding: 1px 6px !important; border-bottom: 1px solid var(--c-stroke); line-height: 1.2; }
.lb { max-width: 470px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pt th { font-size: 10px; color: var(--c-ink-mod); font-weight: 600; text-align: left; }
.ix { color: var(--c-ink-mod); font-variant-numeric: tabular-nums; white-space: nowrap; }
.pr { font-family: ui-monospace, Menlo, monospace; font-size: 10px; color: var(--c-ink-mod); }
.dl { font-size: 10px; color: var(--c-ink-mod); white-space: nowrap; }
</style>
