<script setup lang="ts">
import D from '../data/deck-data.json'
import Badge from './Badge.vue'
import StatusTag from './StatusTag.vue'
</script>
<template>
  <table class="dt">
    <thead><tr><th>Domain</th><th>Legal basis</th><th>Legal date</th><th>Ships in</th><th>Status</th></tr></thead>
    <tbody>
      <tr v-for="r in D.legal" :key="r.domain">
        <td style="width: 205px"><b>{{ r.domain }}</b><div class="bd"><Badge v-for="k in r.drivers" :key="k" :kind="k" /></div></td>
        <td>{{ r.basis }}</td><td>{{ r.date }}</td><td>{{ r.ships }}</td>
        <td style="width: 105px"><StatusTag :status="r.status" :text="r.statusText" /></td>
      </tr>
    </tbody>
  </table>
</template>
