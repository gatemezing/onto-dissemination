<script setup lang="ts">
import { computed } from 'vue'
import { useSlideContext } from '@slidev/client'
// slide-top renders inside every slide, live and in export: the ERA logo top left on every slide,
// larger on the cover; the footer and page number on the others
const { $frontmatter, $page, $nav } = useSlideContext()
const cover = computed(() => ($frontmatter.class ?? '').includes('cover'))
const total = computed(() => $nav.value.total)
</script>

<template>
  <img src="/assets/era-logo.png" class="era-logo" :class="{ big: cover }" alt="European Union Agency for Railways" />
  <template v-if="!cover">
    <div class="abs-bl mb-3 ml-10 era-foot">onto-timeline · ERA ontology release roadmap</div>
    <div class="abs-br mb-3 mr-10 era-foot">{{ $page }} / {{ total }}</div>
  </template>
</template>

<style>
.era-logo { position: absolute; top: 14px; left: 32px; height: 44px; z-index: 10; }
.era-logo.big { top: 34px; left: 40px; height: 86px; }
.era-foot { z-index: 10; font-size: 11px; letter-spacing: .03em; color: #8D93A3; }
</style>
