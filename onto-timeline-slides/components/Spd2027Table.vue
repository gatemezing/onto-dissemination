<script setup lang="ts">
import D from '../data/deck-data.json'
import Badge from './Badge.vue'
import StatusTag from './StatusTag.vue'
</script>
<template>
  <table class="dt">
    <thead><tr><th>SPD output (page)</th><th>Due</th><th>Ships in</th><th>Status</th></tr></thead>
    <tbody>
      <tr v-for="r in D.spd2027" :key="r.domain">
        <td><b>{{ r.domain }}</b> <span class="pg">({{ r.page }})</span> <Badge v-for="k in r.drivers" :key="k" :kind="k" class="ml-1" /></td>
        <td style="width: 165px">{{ r.due }}</td><td style="width: 215px">{{ r.ships }}</td>
        <td style="width: 105px"><StatusTag :status="r.status" :text="r.statusText" /></td>
      </tr>
    </tbody>
  </table>
</template>
