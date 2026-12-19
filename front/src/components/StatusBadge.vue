<script setup lang="ts">
import { computed } from 'vue'

import type { ScheduleStatus } from '@/types'
import { SCHEDULE_STATUS_LABELS } from '@/utils/labels'

const props = defineProps<{
  status: ScheduleStatus
}>()

const label = computed(() => SCHEDULE_STATUS_LABELS[props.status])
</script>

<template>
  <span class="badge" :class="`badge-${status}`">
    <span class="dot" :style="{ background: 'currentColor' }" />
    {{ label }}
  </span>
</template>
