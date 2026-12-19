<script setup lang="ts">
import { CalendarClock, Check, Gauge } from '@lucide/vue'
import { computed } from 'vue'

import StatusBadge from '@/components/StatusBadge.vue'
import type { ScheduleItem } from '@/types'
import { formatDate, formatDateLabel, formatDays, formatInteger, formatKm } from '@/utils/format'
import { SCHEDULE_STATUS_HINTS } from '@/utils/labels'

const props = withDefaults(
  defineProps<{
    item: ScheduleItem
    showCar?: boolean
    showAction?: boolean
    actionLabel?: string
  }>(),
  { showCar: false, showAction: true, actionLabel: 'Выполнено' },
)

const emit = defineEmits<{
  complete: [item: ScheduleItem]
}>()

const barWidth = computed(() => Math.min(100, Math.max(0, props.item.progress_percent)))
const barClass = computed(() => {
  if (props.item.status === 'overdue' || props.item.status === 'due') return 'is-danger'
  if (props.item.status === 'soon') return 'is-warning'
  return 'is-ok'
})

const mileageTitle = computed(() => {
  const mileage = props.item.mileage
  if (!mileage) return ''
  if (mileage.remaining_km < 0) return `Просрочено на ${formatKm(Math.abs(mileage.remaining_km))}`
  if (mileage.remaining_km === 0) return 'Пора выполнять — ресурс выработан'
  return `Осталось ${formatKm(mileage.remaining_km)}`
})

const timeTitle = computed(() => {
  const time = props.item.time
  if (!time) return ''
  if (time.remaining_days < 0) return `Просрочено на ${formatDays(Math.abs(time.remaining_days))}`
  if (time.remaining_days === 0) return 'Срок наступил сегодня'
  return `Осталось ${formatDays(time.remaining_days)}`
})

const mileageForecast = computed(() => {
  const mileage = props.item.mileage
  if (!mileage?.forecast_due_date || mileage.remaining_km <= 0) return ''
  return `Прогноз по темпу: ${formatDateLabel(mileage.forecast_due_date)}`
})
</script>

<template>
  <article class="schedule-card" :class="`status-${item.status}`">
    <div class="schedule-top">
      <div class="schedule-heading">
        <div class="row wrap schedule-meta">
          <StatusBadge :status="item.status" />
          <span v-if="showCar" class="chip">{{ item.car_name }}</span>
        </div>
        <h3 class="schedule-title">{{ item.title }}</h3>
        <p v-if="item.description" class="schedule-desc">{{ item.description }}</p>
      </div>
      <button
        v-if="showAction"
        type="button"
        class="btn btn-sm btn-secondary schedule-action"
        @click="emit('complete', item)"
      >
        <Check :size="15" />
        {{ actionLabel }}
      </button>
    </div>

    <div class="schedule-progress">
      <div class="progress">
        <div class="progress-bar" :class="barClass" :style="{ width: `${barWidth}%` }" />
      </div>
      <span class="schedule-progress-label">{{ item.progress_percent > 100 ? '100%+' : `${Math.round(item.progress_percent)}%` }}</span>
    </div>

    <div class="schedule-triggers" :class="{ 'is-single': !item.mileage || !item.time }">
      <div v-if="item.mileage" class="trigger" :class="{ 'is-primary': item.primary_trigger === 'mileage' }">
        <div class="trigger-head">
          <span class="trigger-icon"><Gauge :size="16" /></span>
          <span class="trigger-label">По пробегу</span>
          <span v-if="item.primary_trigger === 'mileage' && item.mileage && item.time" class="trigger-priority">
            раньше
          </span>
        </div>
        <div class="trigger-value">{{ mileageTitle }}</div>
        <div class="trigger-sub">
          Регламент на {{ formatKm(item.mileage.due_km) }}
          <template v-if="mileageForecast"> · {{ mileageForecast }}</template>
        </div>
      </div>

      <div v-if="item.time" class="trigger" :class="{ 'is-primary': item.primary_trigger === 'time' }">
        <div class="trigger-head">
          <span class="trigger-icon"><CalendarClock :size="16" /></span>
          <span class="trigger-label">По времени</span>
          <span v-if="item.primary_trigger === 'time' && item.mileage && item.time" class="trigger-priority">
            раньше
          </span>
        </div>
        <div class="trigger-value">{{ timeTitle }}</div>
        <div class="trigger-sub">Срок до {{ formatDate(item.time.due_date) }}</div>
      </div>
    </div>

    <p v-if="item.status !== 'ok'" class="schedule-hint">{{ SCHEDULE_STATUS_HINTS[item.status] }}</p>

    <div class="schedule-foot">
      <span>Пробег сейчас: {{ formatKm(item.current_odometer_km) }}</span>
      <span v-if="item.effective_due_date && item.mileage && item.time">
        Ближайший ориентир: {{ formatDate(item.effective_due_date) }}
      </span>
      <span v-else-if="item.anchor_date">Последнее выполнение: {{ formatDate(item.anchor_date) }}</span>
    </div>
  </article>
</template>

<style scoped>
.schedule-card {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 20px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface);
  overflow: hidden;
}

.schedule-card::before {
  content: '';
  position: absolute;
  inset: 0 auto 0 0;
  width: 4px;
  background: var(--green);
}

.schedule-card.status-soon::before {
  background: var(--accent);
}

.schedule-card.status-due::before,
.schedule-card.status-overdue::before {
  background: var(--red);
}

.schedule-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.schedule-heading {
  min-width: 0;
}

.schedule-meta {
  margin-bottom: 8px;
  gap: 6px;
}

.schedule-title {
  font-size: 16px;
  font-weight: 800;
  letter-spacing: -0.015em;
  line-height: 1.3;
}

.schedule-desc {
  margin-top: 4px;
  color: var(--muted);
  font-size: 12.5px;
  line-height: 1.5;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.schedule-action {
  flex: 0 0 auto;
}

.schedule-progress {
  display: flex;
  align-items: center;
  gap: 10px;
}

.schedule-progress .progress {
  flex: 1;
}

.schedule-progress-label {
  width: 40px;
  text-align: right;
  color: var(--muted);
  font-size: 11.5px;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.schedule-triggers {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.schedule-triggers.is-single {
  grid-template-columns: minmax(0, 1fr);
}

.trigger {
  padding: 12px 13px;
  border: 1px solid var(--line);
  border-radius: 13px;
  background: var(--surface-warm);
}

.trigger.is-primary {
  border-color: #efd8ac;
  background: #fffbf4;
}

.trigger-head {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 6px;
  color: var(--muted);
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

.trigger-icon {
  display: grid;
  place-items: center;
  width: 24px;
  height: 24px;
  border-radius: 8px;
  background: #eeebe4;
  color: var(--ink-2);
}

.trigger.is-primary .trigger-icon {
  background: var(--accent-soft);
  color: var(--accent-deep);
}

.trigger-priority {
  margin-left: auto;
  padding: 2px 6px;
  border-radius: 6px;
  background: var(--ink);
  color: #fff;
  font-size: 9.5px;
  letter-spacing: 0.04em;
}

.trigger-value {
  font-size: 13.5px;
  font-weight: 800;
  line-height: 1.35;
  color: var(--ink);
}

.trigger-sub {
  margin-top: 3px;
  color: var(--muted);
  font-size: 11.5px;
  line-height: 1.45;
}

.schedule-hint {
  color: var(--muted);
  font-size: 12.5px;
  line-height: 1.5;
}

.schedule-foot {
  display: flex;
  justify-content: space-between;
  gap: 8px 14px;
  flex-wrap: wrap;
  padding-top: 12px;
  border-top: 1px dashed var(--line);
  color: var(--muted);
  font-size: 11.5px;
  line-height: 1.4;
}

@media (max-width: 560px) {
  .schedule-top {
    flex-direction: column;
  }

  .schedule-triggers {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
