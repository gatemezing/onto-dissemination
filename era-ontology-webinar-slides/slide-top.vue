<script setup lang="ts">
import { computed } from 'vue'
import { useSlideContext } from '@slidev/client'

const { $frontmatter, $page, $nav } = useSlideContext()
const layout = computed(() => $frontmatter.layout ?? 'default')
</script>

<template>
  <div v-if="layout === 'default'" class="era-top-logo">
    <img src="/assets/era-ontology-logo-white.png" class="dark:hidden" alt="ERA Ontology · Interoperable by Design" />
    <img src="/assets/era-ontology-logo-blue.png" class="hidden dark:block" alt="ERA Ontology · Interoperable by Design" />
  </div>
  <div v-if="layout !== 'cover'" class="era-footer" :class="{ 'on-section': layout === 'section' }">
    <span>ERA webinar · 3 December 2026</span>
    <span>{{ $page }} / {{ $nav.total }}</span>
  </div>
</template>

<style scoped>
.era-top-logo {
  position: absolute;
  top: 12px;
  right: 20px;
  z-index: 1;
}

.era-top-logo img {
  height: 45px;
  border-radius: 4px;
}

.era-footer {
  position: absolute;
  z-index: 1;
  bottom: 14px;
  left: 24px;
  right: 24px;
  display: flex;
  justify-content: space-between;
  color: var(--c-ink-mod);
  font-family: var(--era-font);
  font-size: 13px;
}

.era-footer.on-section { color: #cfe0ff; }
</style>
