<script setup lang="ts">
// The app's release markers: x = diamond, y = square, z = dot, rc = dashed diamond
const props = withDefaults(defineProps<{ type: string; size?: number }>(), { size: 16 })
</script>
<template>
  <svg :width="size" :height="size" viewBox="0 0 20 20" class="glyph" aria-hidden="true">
    <polygon v-if="type === 'x'" points="10,1 19,10 10,19 1,10" fill="#257DE0" stroke="#fff" stroke-width="1" />
    <rect v-else-if="type === 'y'" x="3" y="3" width="14" height="14" fill="#F47230" stroke="#fff" stroke-width="1" />
    <circle v-else-if="type === 'z'" cx="10" cy="10" r="6.5" fill="#00B894" stroke="#fff" stroke-width="1" />
    <polygon v-else-if="type === 'rc'" points="10,2 18,10 10,18 2,10" fill="#fff" stroke="#257DE0" stroke-width="1.6" stroke-dasharray="3 2" />
    <polygon v-else-if="type === 'legal' || type === 'programme' || type === 'context'" points="2,4 18,4 10,17"
      :fill="type === 'legal' ? '#FFCC00' : type === 'programme' ? '#004493' : '#A3A9B6'" :stroke="type === 'legal' ? '#3D2E00' : 'none'" stroke-width="1" />
  </svg>
</template>
<style scoped>.glyph { display: inline-block; vertical-align: -2px; flex: none; }</style>
