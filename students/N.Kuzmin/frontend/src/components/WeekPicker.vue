<script setup lang="ts">
import { CalendarDays, ChevronLeft, ChevronRight } from '@lucide/vue'
import { addDays, currentWeek, weekLabel } from '../dates'

defineProps<{ weekStart: string; disabled?: boolean }>()
defineEmits<{ change: [value: string] }>()
</script>

<template>
  <div class="week-controls">
    <button v-if="weekStart !== currentWeek()" class="button small ghost" type="button" :disabled="disabled" @click="$emit('change', currentWeek())">
      Текущая неделя
    </button>
    <div class="week-picker" aria-label="Выбор недели">
      <button class="icon-button" type="button" aria-label="Предыдущая неделя" :disabled="disabled" @click="$emit('change', addDays(weekStart, -7))">
        <ChevronLeft :size="19" />
      </button>
      <span class="week-range" aria-live="polite"><CalendarDays :size="17" :stroke-width="1.8" />{{ weekLabel(weekStart) }}</span>
      <button class="icon-button" type="button" aria-label="Следующая неделя" :disabled="disabled" @click="$emit('change', addDays(weekStart, 7))">
        <ChevronRight :size="19" />
      </button>
    </div>
  </div>
</template>
