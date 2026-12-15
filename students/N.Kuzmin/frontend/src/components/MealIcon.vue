<script setup lang="ts">
import { computed } from 'vue'
import { CookingPot, Soup, Sun } from '@lucide/vue'
import type { Meal } from '../types'

const props = defineProps<{ meal: Meal }>()
const icon = computed(() => ({ breakfast: Sun, lunch: Soup, dinner: CookingPot })[props.meal])
</script>

<template>
  <div class="meal-icon" :class="`food-${meal}`" aria-hidden="true">
    <component :is="icon" :size="25" :stroke-width="1.5" />
  </div>
</template>
