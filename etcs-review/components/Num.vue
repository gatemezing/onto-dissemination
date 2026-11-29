<script setup lang="ts">
import { computed } from 'vue'
import q from '../data/rinf-etcs-quality.json'
import onto from '../data/ontology-etcs.json'

/**
 * A figure from the data files, so the prose and the charts never disagree:
 *   <Num p="readings.installed" />            RINF measurement (data/rinf-etcs-quality.json)
 *   <Num p="etcsByLevel.30" ds="0080" />       one dataset's entry
 *   <Num of="onto" p="schemes.etcs-system-compatibilities.size" />
 * Dotted paths; a key that holds dots or spaces cannot be reached (none does).
 */
const props = defineProps<{ p: string, of?: 'q' | 'onto', ds?: string, sum?: string }>()
const root = computed<any>(() => props.of === 'onto' ? onto : props.ds ? (q.datasets as any[]).find(d => d.dataset === props.ds) : q)
const get = (path: string) => path.split('.').reduce((o: any, k) => (o == null ? undefined : o[k]), root.value)
const value = computed(() => props.sum ? props.sum.split(',').reduce((s, p) => s + (Number(get(p.trim())) || 0), 0) : get(props.p))
</script>

<template><span class="num">{{ typeof value === 'number' ? value.toLocaleString('en-GB') : (value ?? '?') }}</span></template>
