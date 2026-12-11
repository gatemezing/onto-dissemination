<script setup lang="ts">
import D from '../data/deck-data.json'
import Badge from './Badge.vue'
import StatusTag from './StatusTag.vue'
</script>
<template>
  <div class="two">
    <div>
      <div class="hd"><Badge kind="spd" /> 2027–2029 ambitions, due 31 Dec 2029</div>
      <table class="dt">
        <thead><tr><th>Ambition (page)</th><th>Ships in</th><th>Status</th></tr></thead>
        <tbody><tr v-for="r in D.ambitions" :key="r.domain">
          <td><b>{{ r.domain }}</b> <span class="pg">({{ r.page }})</span></td><td style="width: 150px">{{ r.ships }}</td>
          <td style="width: 85px"><StatusTag :status="r.status" /></td></tr></tbody>
      </table>
      <p class="note">TSI semantic annotation also meets the TSI revision milestone of 31 Dec 2028 (EC request) and our own target of 30 Jun 2028.</p>
    </div>
    <div>
      <div class="hd"><Badge kind="plan" /> Not mandated</div>
      <div v-for="r in D.notMandated" :key="r.domain" class="nm">
        <b>{{ r.domain }}</b><div>{{ r.why }}</div><div class="ships">{{ r.ships }}</div>
      </div>
    </div>
  </div>
</template>
<style scoped>
.two { display: grid; grid-template-columns: 540px 1fr; gap: 24px; }
.hd { font-weight: 700; color: var(--c-heading); font-size: 15px; margin-bottom: 8px; }
.note { font-size: 12.5px; color: var(--c-ink-mod); margin-top: 10px; }
.nm { background: var(--c-surface); border-radius: 8px; padding: 8px 12px; margin-bottom: 9px; font-size: 12.5px; line-height: 1.35; }
.nm b { color: var(--c-heading); font-size: 14.5px; }
.ships { font-weight: 700; color: var(--c-ink-mod); margin-top: 2px; }
</style>
