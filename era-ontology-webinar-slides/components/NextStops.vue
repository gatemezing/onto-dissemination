<script setup lang="ts">
// Track and train are adapted from the KGSWC 2026 RailAgenda component.
const stops = [
  { name: 'Governance', description: 'How definitions change' },
  { name: 'Roadmap', description: 'What ERA is working on next' },
  { name: 'Practical applications', description: 'How the sector can use it' },
]
</script>

<template>
  <div class="next-stops">
    <svg viewBox="0 0 900 100" class="track" aria-hidden="true">
      <g class="sleepers">
        <line v-for="x in 43" :key="x" :x1="x * 20 + 10" :x2="x * 20 + 10" y1="63" y2="95" />
      </g>
      <line x1="20" x2="880" y1="71" y2="71" class="rail-a" />
      <line x1="20" x2="880" y1="87" y2="87" class="rail-b" />
      <g transform="translate(110 18)">
        <rect width="68" height="26" rx="7" class="car" />
        <path d="M68 4 h6 a6 6 0 0 1 6 6 v12 h-12 z" class="car" />
        <rect x="8" y="6" width="14" height="9" rx="2" class="window" />
        <rect x="27" y="6" width="14" height="9" rx="2" class="window" />
        <rect x="46" y="6" width="14" height="9" rx="2" class="window" />
        <rect y="20" width="80" height="3" class="window" />
      </g>
      <circle v-for="x in [150, 450, 750]" :key="x" :cx="x" cy="79" r="12" class="station" />
    </svg>
    <ul class="station-labels">
      <li v-for="stop in stops" :key="stop.name">
        <strong>{{ stop.name }}</strong>
        <span>{{ stop.description }}</span>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.next-stops { margin-top: 35px; }
.track { display: block; width: 100%; }
.sleepers { stroke: rgb(255 255 255 / 24%); stroke-width: 5; }
.rail-a, .rail-b { stroke-width: 5; stroke-linecap: round; }
.rail-a { stroke: #7fa8f0; }
.rail-b { stroke: #adc0db; }
.car { fill: var(--c-yellow); stroke: var(--c-navy); stroke-width: 2; }
.window { fill: var(--c-navy); }
.station { fill: var(--c-navy); stroke: #fff; stroke-width: 4; }
.station:first-of-type { fill: var(--c-yellow); }

ul.station-labels {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  margin: 10px 0 0;
  padding: 0;
  list-style: none;
}

.station-labels li { margin: 0; font-size: 20px; line-height: 1.25; }
.station-labels strong { display: block; color: #fff; font-size: 27px; }
.station-labels span { display: block; margin-top: 4px; color: #cfe0ff; }
</style>
