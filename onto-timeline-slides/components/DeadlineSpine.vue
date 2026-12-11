<script setup lang="ts">
import D from '../data/deck-data.json'
import Glyph from './Glyph.vue'
import StatusTag from './StatusTag.vue'
</script>
<template>
  <div class="spine">
    <div v-for="d in D.deadlines" :key="d.date" class="row">
      <div class="date">{{ d.short }}</div>
      <div class="mark"><Glyph :type="d.kind" :size="17" /></div>
      <div><b>{{ d.label }}</b><div class="sub">{{ d.basis }} · {{ D.deadlineKinds[d.kind] }}</div></div>
      <div><div v-if="d.needs" class="sub">needs {{ d.needs }}</div><StatusTag :status="d.status" :text="d.result" /></div>
    </div>
    <div class="legend">
      <span v-for="(t, k) in D.deadlineKinds" :key="k"><Glyph :type="k" :size="13" /> {{ t }}</span><span>† secondary source</span>
    </div>
  </div>
</template>
<style scoped>
.spine { position: relative; font-size: 14px; }
.spine::before { content: ""; position: absolute; left: 117px; top: 8px; bottom: 40px; width: 2px; background: var(--c-stroke); }
.row { display: grid; grid-template-columns: 100px 36px 400px 1fr; align-items: start; min-height: 52px; }
.date { text-align: right; font-weight: 700; padding-top: 1px; }
.mark { display: flex; justify-content: center; position: relative; padding-top: 2px; }
.sub { font-size: 12px; color: var(--c-ink-mod); }
.legend { display: flex; gap: 22px; font-size: 11.5px; color: var(--c-ink-mod); margin-top: 6px; }
</style>
