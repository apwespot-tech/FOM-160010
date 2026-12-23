<script setup lang="ts">
import { TriangleAlert } from '@lucide/vue'
import type { WeekPlan } from '../types'

defineProps<{ entryId: number; violations: WeekPlan['violations'] }>()
</script>

<template>
  <p v-for="item in violations.filter(row => row.entry_id === entryId)" :key="item.reason" class="meal-warning">
    <TriangleAlert :size="14" aria-hidden="true" />
    {{ item.reason === 'diet' ? 'Не подходит по диете' : 'Исключённый продукт' }}
  </p>
</template>
