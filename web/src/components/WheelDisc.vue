<script setup lang="ts">
import { computed } from 'vue'

interface Sector {
  id: number
  title: string
  state: 'normal' | 'eliminated' | 'winner'
}

const props = defineProps<{ sectors: Sector[]; angle: number }>()

const R = 100
const count = computed(() => props.sectors.length)
const seg = computed(() => (count.value ? 360 / count.value : 360))
const showLabels = computed(() => count.value >= 2 && count.value <= 14)
const fontSize = computed(() => (count.value <= 4 ? 8 : count.value <= 8 ? 7 : 6))
const maxChars = computed(() => (count.value <= 4 ? 18 : count.value <= 8 ? 14 : 10))

function point(deg: number, radius: number) {
  const rad = ((deg - 90) * Math.PI) / 180
  return { x: radius * Math.cos(rad), y: radius * Math.sin(rad) }
}

function sectorPath(i: number): string {
  const p0 = point(i * seg.value, R)
  const p1 = point((i + 1) * seg.value, R)
  const large = seg.value > 180 ? 1 : 0
  return `M0 0 L${p0.x.toFixed(2)} ${p0.y.toFixed(2)} A${R} ${R} 0 ${large} 1 ${p1.x.toFixed(2)} ${p1.y.toFixed(2)} Z`
}

function fill(i: number, state: Sector['state']): string {
  if (state === 'eliminated') return '#2a1a3d'
  if (state === 'winner') return '#ff9a5b'
  const n = Math.max(count.value - 1, 1)
  const hue = 338 - (i / n) * 68
  const light = i % 2 === 0 ? 54 : 46
  return `hsl(${hue.toFixed(0)} 82% ${light}%)`
}

function label(i: number) {
  const mid = (i + 0.5) * seg.value
  const a = (mid - 90 + 360) % 360
  const flip = a > 90 && a < 270
  return { rotate: flip ? a + 180 : a, flip }
}

function shortTitle(title: string): string {
  return title.length > maxChars.value ? title.slice(0, maxChars.value - 1) + '…' : title
}
</script>

<template>
  <svg class="disc" viewBox="-112 -112 224 224" role="img" aria-label="Колесо фортуны">
    <defs>
      <linearGradient id="rim" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#fa5196" />
        <stop offset="1" stop-color="#9a37fd" />
      </linearGradient>
    </defs>

    <circle r="106" fill="none" stroke="url(#rim)" stroke-width="6" />

    <g :transform="`rotate(${angle})`">
      <template v-if="count >= 2">
        <g v-for="(sector, i) in sectors" :key="sector.id">
          <path
            :d="sectorPath(i)"
            :fill="fill(i, sector.state)"
            stroke="rgba(255,255,255,0.35)"
            stroke-width="0.4"
          />
          <text
            v-if="showLabels"
            :transform="`rotate(${label(i).rotate})`"
            :x="label(i).flip ? -92 : 92"
            y="0"
            :text-anchor="label(i).flip ? 'start' : 'end'"
            dominant-baseline="central"
            :font-size="fontSize"
            font-weight="700"
            :fill="sector.state === 'eliminated' ? '#8b78a8' : '#fff'"
          >
            {{ shortTitle(sector.title) }}
          </text>
        </g>
      </template>
      <template v-else>
        <circle r="100" fill="#1e0b36" />
        <text
          text-anchor="middle"
          dominant-baseline="central"
          font-size="7"
          fill="#b9a7da"
          :transform="`rotate(${-angle})`"
        >
          {{ count === 1 ? shortTitle(sectors[0]!.title) : 'Ждём фильмы' }}
        </text>
      </template>
    </g>

    <circle r="16" fill="#10011e" stroke="url(#rim)" stroke-width="3" />
    <polygon points="-9,-117 9,-117 0,-93" fill="#ff9a5b" stroke="#10011e" stroke-width="1.5" />
  </svg>
</template>

<style scoped>
.disc {
  display: block;
  width: 100%;
  height: auto;
  filter: drop-shadow(0 0 28px rgba(250, 81, 150, 0.35));
}
</style>