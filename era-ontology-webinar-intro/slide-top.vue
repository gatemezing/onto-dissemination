<script setup lang="ts">
import { computed } from 'vue'
import { useSlideContext } from '@slidev/client'
// slide-top renders inside every slide, live and in export, so it reads that slide's own layout, class and number
const { $frontmatter, $page, $nav } = useSlideContext()
const isCover = computed(() => ($frontmatter.layout ?? 'default') === 'cover')
const onBlue = computed(() => String($frontmatter.class ?? '').split(/\s+/).includes('era-blue'))
</script>

<template>
  <!-- the white-background logo on white slides, the blue-background one on ERA blue: either way it blends in -->
  <!-- two static images, not a bound src: Vite rewrites only static asset paths to the deployment base -->
  <img v-if="!isCover && onBlue" class="era-top-logo wide" src="/assets/era-ontology-logo-blue.png" alt="ERA Ontology · Interoperable by Design" />
  <img v-if="!isCover && !onBlue" class="era-top-logo" src="/assets/era-ontology-logo-white.png" alt="ERA Ontology · Interoperable by Design" />
  <div v-if="!isCover" class="era-foot" :class="{ 'on-blue': onBlue }" style="left: 44px">ERA Ontology · webinar introduction</div>
  <div v-if="!isCover" class="era-foot" :class="{ 'on-blue': onBlue }" style="right: 44px">{{ $page }}</div>
</template>

<style>
.era-top-logo { position: absolute; z-index: 10; top: 25px; right: 44px; height: 62px; }
.era-top-logo.wide { top: 27px; height: 57px; }
.era-foot { position: absolute; z-index: 10; bottom: 18px; font-size: 10px; color: var(--subtle); }
.era-foot.on-blue { color: #B7C6E0; }
</style>
