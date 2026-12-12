<script setup lang="ts">
// What to read in the app's roadmap for one year (data: roadmaps in deck-data.json), beside its screenshot.
import D from '../data/deck-data.json'
import Glyph from './Glyph.vue'
import Badge from './Badge.vue'
const props = defineProps<{ year: string }>()
const r = (D as any).roadmaps.find((x: any) => x.year === props.year)
</script>

<template>
  <div class="rn">
    <div v-for="p in r.points" :key="p.head" class="pt">
      <Glyph :type="p.glyph" :size="17" />
      <div>
        <b>{{ p.head }}</b>
        <span v-for="k in p.drivers || []" :key="k" class="bd"><Badge :kind="k" /></span>
        <div class="tx">{{ p.text }}</div>
      </div>
    </div>
    <div class="counts">{{ r.counts }}</div>
  </div>
</template>

<style scoped>
.pt { display: flex; gap: 8px; margin-bottom: 9px; }
.pt .glyph { margin-top: 2px; }
.pt b { color: var(--c-heading); font-size: 13.5px; line-height: 1.3; }
.bd { margin-left: 4px; }
.tx { font-size: 12.5px; line-height: 1.3; margin-top: 1px; }
.counts { font-size: 12.5px; color: var(--c-ink-mod); margin-left: 25px; }
</style>
