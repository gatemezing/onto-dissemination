<script setup lang="ts">
import { computed } from 'vue'
import q from '../data/rinf-etcs-quality.json'

/**
 * ETCS objects in force per infrastructure manager (dataset), the largest first. A dataset's rows count its own objects;
 * a few objects sit in two datasets (SBB's and the Swiss path allocator's), so rows do not add up to the distinct totals.
 */
const props = defineProps<{ top?: number, highlight?: string }>()
const fmt = (n: number) => (n ?? 0).toLocaleString('en-GB')
/* Names are OCR-KG's (foaf:name, joined on the dataset's organisation code); a few long ones are shortened. */
const SHORT: Record<string, string> = { 'DB InfraGO Aktiengesellschaft': 'DB InfraGO', 'Swiss Federal Railways - Infrastructure': 'SBB Infrastructure',
  'Administrador de Infraestructuras Ferroviarias': 'Adif', 'Compania Naţională de Căi Ferate Române': 'CFR', 'INFRABEL S.A./N.V.': 'Infrabel',
  'Schweizerische Trassenvergabestelle': 'Swiss path allocation body', 'MAV Infrastructure Co. Ltd': 'MÁV', 'Rete Ferroviaria Italiana': 'RFI',
  'PKP Polskie Linie Kolejowe S.A.': 'PKP PLK', 'Sprava zeleznic': 'Správa železnic', 'Finnish Transport Infrastructure Agency': 'Finnish Transport Infrastructure Agency' }
const rows = computed(() => (q.datasets as any[])
  .map(d => {
    const l = d.etcsByLevel as Record<string, number>, total = Object.values(l).reduce((s, n) => s + n, 0)
    return { code: d.dataset, name: SHORT[d.manager] || d.manager || d.dataset, country: d.country, total, l1: l['20'] ?? 0, l2: l['30'] ?? 0,
      retired: (l['10'] ?? 0) + (l['40'] ?? 0), none: (l['not applicable'] ?? 0) + (l['not yet available'] ?? 0) + (l['no level'] ?? 0),
      installed: d.readings?.installed ?? 0, pass: d.readings?.conditional ?? 0 }
  })
  .sort((a, b) => b.total - a.total).slice(0, props.top ?? 12))
</script>

<template>
  <table class="imt">
    <thead><tr><th>Infrastructure manager</th><th class="n">ETCS objects</th><th class="n">Level 1</th><th class="n">Level 2</th>
      <th class="n">“N” (retired)</th><th class="n">no level</th><th class="n">installed: pass the rule, read conditionally</th></tr></thead>
    <tbody>
      <tr v-for="r in rows" :key="r.code" :class="{ hl: r.code === (highlight ?? '0080') }">
        <td><b>{{ r.name }}</b> <span class="muted">{{ r.country }} · {{ r.code }}</span></td>
        <td class="n">{{ fmt(r.total) }}</td><td class="n">{{ fmt(r.l1) }}</td><td class="n">{{ fmt(r.l2) }}</td>
        <td class="n" :class="{ warnc: r.retired }">{{ fmt(r.retired) }}</td><td class="n muted">{{ fmt(r.none) }}</td>
        <td class="n">{{ r.installed ? `${fmt(r.pass)} of ${fmt(r.installed)}` : '—' }}</td>
      </tr>
    </tbody>
  </table>
</template>

<style scoped>
.imt { width: 100%; font-size: 12px; border-collapse: collapse; font-family: var(--era-font); }
.imt th, .imt td { padding: 3px 7px !important; border-bottom: 1px solid var(--c-stroke); }
.imt th { font-size: 10.5px; color: var(--c-ink-mod); font-weight: 600; text-align: left; line-height: 1.2; }
.imt .n { text-align: right; font-variant-numeric: tabular-nums; }
.imt tr.hl td { background: var(--c-blue-bg); }
.muted { color: var(--c-ink-mod); font-weight: 400; }
.warnc { color: var(--c-retired); font-weight: 700; }
</style>
