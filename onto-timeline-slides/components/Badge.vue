<script setup lang="ts">
import D from '../data/deck-data.json'
defineProps<{ kind: string; big?: boolean }>()
</script>
<template><span class="badge" :class="[kind, { big }]">{{ D.drivers[kind].label }}</span></template>
<style scoped>
.badge { display: inline-block; font-size: 9.5px; font-weight: 700; letter-spacing: .04em; padding: 1px 7px; border-radius: 4px; line-height: 15px; vertical-align: 1px; }
.badge.big { font-size: 17px; padding: 5px 18px; border-radius: 7px; line-height: 24px; }
.legal { background: #FFCC00; color: #3D2E00; }
.spd { background: #004493; color: #fff; }
.plan { background: #E5E7EB; color: #374151; box-shadow: inset 0 0 0 1px #B8BDC7; }
</style>
