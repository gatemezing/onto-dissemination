<script setup lang="ts">
import D from '../data/deck-data.json'
import Badge from './Badge.vue'
const counts: Record<string, string> = { legal: '5 of 15 domains', spd: '13 of 15 domains', plan: '2 of 15 domains, and our own dates' }
</script>
<template>
  <div class="grid">
    <div v-for="k in ['legal', 'spd', 'plan']" :key="k" class="dc">
      <Badge :kind="k" big />
      <h3>{{ D.drivers[k].title }}</h3>
      <p>{{ D.drivers[k].text }}</p>
      <div class="count">{{ counts[k] }}</div>
    </div>
  </div>
</template>
<style scoped>
.grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; }
.dc { border: 1px solid var(--c-stroke); border-radius: 10px; padding: 18px 18px 14px; display: flex; flex-direction: column; min-height: 250px; }
h3 { margin: 14px 0 6px; font-size: 19px; color: var(--c-heading); font-weight: 700; }
p { margin: 0; font-size: 14.5px; line-height: 1.45; }
.count { margin-top: auto; font-weight: 700; color: var(--c-ink-mod); font-size: 14.5px; }
</style>
