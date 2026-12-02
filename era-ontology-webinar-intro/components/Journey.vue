<script setup lang="ts">
/**
 * The line the audience boards on the cover, and completes on the closing slide: three stations on one rail.
 * `spacing` is the distance between stations in px; `reached` fills them in; `terminus` ends the line with a train.
 */
withDefaults(defineProps<{ width?: number, spacing?: number, reached?: boolean, terminus?: boolean }>(),
  { width: 430, spacing: 154, reached: false, terminus: false })
const stations = [
  { label: 'Shared meaning', ring: '#7FA8F0' },
  { label: 'Trusted data', ring: '#5FD39A' },
  { label: 'Cross-border', ring: '#FFCC00' },
]
</script>

<template>
  <div class="journey" :style="{ width: width + 'px' }" role="img" aria-label="Shared meaning, trusted data, cross-border">
    <div class="rail" :style="{ right: terminus ? '22px' : '0' }" />
    <div v-for="(s, i) in stations" :key="s.label" class="station" :style="{ left: 15 + i * spacing + 'px' }">
      <span class="dot" :style="{ borderColor: s.ring, background: reached ? s.ring : 'var(--blue)' }" />
      <span class="name">{{ s.label }}</span>
    </div>
    <div v-if="terminus" class="terminus"><ph-train-fill /></div>
  </div>
</template>

<style scoped>
.journey { height: 60px; }   /* placed by the slide (class "abs"), which also makes it the stations' containing block */
.rail { position: absolute; left: 0; right: 0; top: 12px; height: 3px; background: var(--rail); }
.station { position: absolute; top: 0; }
.dot { display: block; width: 25px; height: 25px; border-radius: 50%; border: 3.5px solid; box-sizing: border-box; }
.name { position: absolute; top: 32px; left: 0; white-space: nowrap; font-size: 14px; font-weight: 700; color: #fff; }
.terminus { position: absolute; right: 0; top: -10px; width: 46px; height: 46px; border-radius: 50%; background: var(--yellow);
  color: var(--blue); display: grid; place-items: center; font-size: 24px; }
</style>
