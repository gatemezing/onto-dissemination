<script setup lang="ts">
import D from '../data/deck-data.json'
</script>
<template>
  <div class="grid">
    <div v-for="s in D.stats" :key="s.label" class="sc">
      <div class="v" :class="s.tone">{{ s.value }}</div>
      <div class="l">{{ s.label }}</div>
      <div class="d">{{ s.detail }}</div>
    </div>
  </div>
</template>
<style scoped>
.grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; }
.sc { background: var(--c-surface); border-radius: 10px; padding: 16px 16px 14px; min-height: 240px; }
.v { font-size: 46px; font-weight: 700; line-height: 1.1; }
.v.met { color: #1C7A4C; } .v.late { color: #B3261E; }
.l { font-size: 17px; font-weight: 700; color: var(--c-heading); margin: 10px 0 8px; line-height: 1.25; }
.d { font-size: 13.5px; line-height: 1.4; }
</style>
