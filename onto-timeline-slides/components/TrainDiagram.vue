<script setup lang="ts">
// The release train over 30 weeks after an x release (an illustration), with an ERA closure that moves a z release
const props = withDefaults(defineProps<{ compact?: boolean }>(), { compact: false })
const W = props.compact ? 380 : 560, L = props.compact ? 0 : 92, H = props.compact ? 250 : 300
const X = (wk: number) => L + 14 + (W - L - 28) * wk / 30
const lanes = props.compact
  ? [{ t: 'x', label: 'x release (major)', y: 50 }, { t: 'y', label: 'y release', y: 125 }, { t: 'z', label: 'z release (minor)', y: 200 }]
  : [{ t: 'x', label: 'x (major)', y: 70 }, { t: 'y', label: 'y', y: 145 }, { t: 'z', label: 'z (minor)', y: 220 }]
const sched: Record<string, [number, string][]> = props.compact
  ? { x: [[16, '']], y: [[6, ''], [12, ''], [24, '']], z: [2, 4, 8, 10, 14, 18, 20, 22, 26, 28, 30].map((w) => [w, '']) }
  : { x: [[16, 'v5.0.0']], y: [[6, 'v4.1.0'], [12, 'v4.2.0'], [24, 'v5.1.0']],
      z: [[2, 'v4.0.1'], [4, ''], [8, ''], [10, ''], [14, ''], [18, ''], [21, 'moved'], [22, ''], [26, ''], [28, ''], [30, '']] }
const d = (t: string, x: number, y: number) => {
  const s = t === 'x' ? 10 : 8
  return t === 'x' ? `M${x},${y - s} L${x + s},${y} L${x},${y + s} L${x - s},${y} Z` : `M${x - s},${y - s} h${2 * s} v${2 * s} h${-2 * s} Z`
}
</script>
<template>
  <svg :width="W" :height="H" :viewBox="`0 0 ${W} ${H}`" role="img" aria-label="The release train: z every 2 weeks, y every 6 to 8, x every 14 to 16">
    <template v-if="!compact">
      <rect :x="X(19.4)" y="38" :width="X(20.6) - X(19.4)" height="200" fill="#E4E6EA" />
      <text :x="X(20)" y="28" style="font-size: 11px" fill="#5E6678" text-anchor="middle">ERA closure</text>
    </template>
    <g v-for="l in lanes" :key="l.t">
      <text v-if="!compact" x="0" :y="l.y + 4" style="font-size: 13px; font-weight: 700" fill="#5E6678">{{ l.label }}</text>
      <text v-else :x="X(0) - 6" :y="l.y - 18" style="font-size: 12px" fill="#5E6678">{{ l.label }}</text>
      <line :x1="X(0) - 6" :y1="l.y" :x2="X(30) + 6" :y2="l.y" stroke="#D9DDE6" stroke-width="1.5" />
      <g v-for="[wk, v] in sched[l.t]" :key="wk">
        <circle v-if="l.t === 'z'" :cx="X(wk)" :cy="l.y" r="6.5" fill="#00B894" stroke="#fff" />
        <path v-else :d="d(l.t, X(wk), l.y)" :fill="l.t === 'x' ? '#257DE0' : '#F47230'" stroke="#fff" />
        <text v-if="v" :x="X(wk)" :y="l.y + 24" text-anchor="middle" :fill="v === 'moved' ? '#8A5A00' : '#5E6678'" :style="{ fontSize: '11px', fontWeight: v === 'moved' ? 700 : 400 }">{{ v }}</text>
      </g>
    </g>
    <path v-if="compact" :d="`M${X(12.5)},${50 - 9} L${X(12.5) + 9},50 L${X(12.5)},${50 + 9} L${X(12.5) - 9},50 Z`" fill="#fff" stroke="#257DE0" stroke-width="1.6" stroke-dasharray="3 2" />
    <template v-if="!compact">
      <text v-for="wk in [0, 6, 12, 18, 24, 30]" :key="wk" :x="X(wk)" y="262" style="font-size: 11px" fill="#8D93A3" text-anchor="middle">w{{ wk }}</text>
      <text x="0" y="292" style="font-size: 12px" fill="#8D93A3">Illustration: weeks after an x release</text>
    </template>
  </svg>
</template>
