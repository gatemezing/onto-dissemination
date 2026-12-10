<script setup lang="ts">
import D from '../data/deck-data.json'
const props = defineProps<{ status: string; text?: string }>()
const icon = D.status[props.status]?.icon
</script>
<template><span class="st" :class="status">{{ icon ? icon + ' ' : '' }}{{ text || D.status[status]?.label }}</span></template>
<style scoped>
.st { font-weight: 700; }
.met { color: #1C7A4C; } .late { color: #B3261E; } .plan { color: #374151; } .check, .act { color: #8A5A00; } .ref { color: #5E6678; }
</style>
