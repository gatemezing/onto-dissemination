<script setup lang="ts">
import D from '../data/deck-data.json'
</script>
<template>
  <div class="two">
    <div v-for="([title, items, cls], c) in [['To decide', D.decide, 'blue'], ['To check', D.check, 'amber']]" :key="title">
      <h3>{{ title }}</h3>
      <div v-for="(it, i) in items" :key="it.title" class="it">
        <span class="n" :class="cls">{{ i + 1 + c * 4 }}</span>
        <div><b>{{ it.title }}</b><div>{{ it.text }}</div></div>
      </div>
    </div>
  </div>
</template>
<style scoped>
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 30px; }
h3 { font-size: 19px; color: var(--c-heading); font-weight: 700; margin: 0 0 10px; }
.it { display: flex; gap: 12px; margin-bottom: 13px; font-size: 13.5px; line-height: 1.4; }
.it b { color: var(--c-heading); font-size: 14.5px; }
.n { flex: none; width: 26px; height: 26px; border-radius: 50%; color: #fff; font-weight: 700; display: flex; align-items: center; justify-content: center; font-size: 13px; }
.n.blue { background: #004493; } .n.amber { background: #8A5A00; }
</style>
