<script setup lang="ts">
// One year of the plan: a month axis with the release markers, and one card per release below it,
// joined by leader lines. The SVG and the card grid share the same width and gap.
import D from '../data/deck-data.json'
import Glyph from './Glyph.vue'
import Badge from './Badge.vue'
const props = defineProps<{ year: string }>()
const data = (D as any)['year' + props.year]
const W = 900, GAP = 10, AX = 48, H = 112
const n = data.releases.length, cw = (W - GAP * (n - 1)) / n
const doy = (iso: string) => (Date.parse(iso + 'T00:00:00Z') - Date.UTC(+props.year, 0, 1)) / 864e5
const X = (iso: string) => 6 + (W - 12) * doy(iso) / 365
const months = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ')
  .map((m, i) => ({ m, x: X(`${props.year}-${String(i + 1).padStart(2, '0')}-01`) }))
const cx = (i: number) => i * (cw + GAP) + cw / 2
const shape = (t: string, x: number, y: number) => {
  const s = t === 'x' ? 9 : 7
  if (t === 'x' || t === 'rc') return `M${x},${y - s} L${x + s},${y} L${x},${y + s} L${x - s},${y} Z`
  if (t === 'y') return `M${x - s},${y - s} h${2 * s} v${2 * s} h${-2 * s} Z`
  return ''
}
</script>

<template>
  <div class="yp">
    <svg :width="W" :height="H" :viewBox="`0 0 ${W} ${H}`">
      <rect v-if="data.closure" :x="X(data.closure.from)" :y="AX - 14" :width="X(data.closure.to) - X(data.closure.from) + 2" height="28" fill="#E4E6EA" />
      <line x1="6" :y1="AX" :x2="W - 6" :y2="AX" stroke="#B8BDC7" stroke-width="1.5" />
      <g v-for="mo in months" :key="mo.m">
        <line :x1="mo.x" :y1="AX - 4" :x2="mo.x" :y2="AX + 4" stroke="#B8BDC7" />
        <text :x="mo.x + 3" :y="AX - 12" style="font-size: 11px" fill="#5E6678">{{ mo.m }}</text>
      </g>
      <g v-for="d in data.deadlines || []" :key="d.date">
        <polygon :points="`${X(d.date) - 7},${AX - 40} ${X(d.date) + 7},${AX - 40} ${X(d.date)},${AX - 28}`"
          :fill="d.kind === 'legal' ? '#FFCC00' : '#004493'" :stroke="d.kind === 'legal' ? '#3D2E00' : 'none'" />
      </g>
      <g v-for="(r, i) in data.releases" :key="r.version">
        <line :x1="X(r.date)" :y1="AX + 9" :x2="cx(i)" :y2="H" stroke="#B8BDC7" />
        <circle v-if="r.type === 'z'" :cx="X(r.date)" :cy="AX" r="6" fill="#00B894" />
        <path v-else :d="shape(r.type, X(r.date), AX)" :fill="r.type === 'x' ? '#257DE0' : r.type === 'y' ? '#F47230' : '#fff'"
          :stroke="r.type === 'rc' ? '#257DE0' : '#fff'" :stroke-dasharray="r.type === 'rc' ? '3 2' : ''" stroke-width="1.5" />
      </g>
    </svg>
    <div class="cards" :style="{ gridTemplateColumns: `repeat(${n}, 1fr)`, gap: GAP + 'px' }">
      <div v-for="r in data.releases" :key="r.version" class="card">
        <div class="head"><Glyph :type="r.type" :size="15" /><b :class="{ long: r.version.length > 7 }">{{ r.version }}</b></div>
        <div class="date">{{ r.short }}</div>
        <div v-for="b in r.brings" :key="b" class="item">{{ b }}</div>
        <div class="badges"><Badge v-for="k in r.drivers" :key="k" :kind="k" /></div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.yp { width: 900px; }
svg { display: block; }
.cards { display: grid; }
.card { background: #fff; border: 1px solid var(--c-stroke); border-radius: 8px; padding: 8px 10px; min-height: 158px; display: flex; flex-direction: column; }
.head { display: flex; align-items: center; gap: 6px; }
.head b { font-size: 17px; color: var(--c-heading); }
.head b.long { font-size: 14px; }
.date { font-size: 13px; color: var(--c-ink-mod); margin: 1px 0 6px; }
.item { font-size: 13px; line-height: 1.3; margin-bottom: 4px; }
.badges { margin-top: auto; display: flex; gap: 4px; flex-wrap: wrap; }
</style>
