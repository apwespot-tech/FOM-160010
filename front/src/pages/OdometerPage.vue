<script setup lang="ts">
import {
  CalendarDays,
  CircleAlert,
  Fuel,
  Gauge,
  History,
  Pencil,
  Plus,
  Trash2,
  Wrench,
} from '@lucide/vue'
import { computed, reactive, ref, watch } from 'vue'

import { ApiError, api, getErrorMessage } from '@/api/client'
import CarRequiredState from '@/components/CarRequiredState.vue'
import OdometerWarningDialog from '@/components/OdometerWarningDialog.vue'
import UiModal from '@/components/UiModal.vue'
import { carDisplayName, useCarsStore } from '@/stores/cars'
import { useUiStore } from '@/stores/ui'
import type {
  ApiWarning,
  OdometerReading,
  OdometerSource,
} from '@/types'
import {
  formatDate,
  formatDateTime,
  formatInteger,
  formatKm,
  todayISO,
} from '@/utils/format'
import { ODOMETER_SOURCE_LABELS } from '@/utils/labels'

type SourceFilter = 'all' | 'manual' | 'fuel' | 'maintenance'

const cars = useCarsStore()
const ui = useUiStore()

const car = computed(() => cars.selectedCar)
const readings = ref<OdometerReading[]>([])
const loading = ref(false)
const loadError = ref('')
const filter = ref<SourceFilter>('all')

const addModalOpen = ref(false)
const addForm = reactive({ reading_date: todayISO(), value_km: '', note: '' })
const addSaving = ref(false)
const addError = ref('')
const addErrors = reactive<Record<string, string>>({})

const correctionOpen = ref(false)
const correctionReading = ref<OdometerReading | null>(null)
const correctionForm = reactive({ value_km: '', reason: '' })
const correctionSaving = ref(false)
const correctionError = ref('')
const correctionErrors = reactive<Record<string, string>>({})

const warningOpen = ref(false)
const warningWarnings = ref<ApiWarning[]>([])

const deletingId = ref<number | null>(null)

const filteredReadings = computed(() => {
  if (filter.value === 'all') return readings.value
  return readings.value.filter((item) => item.source === filter.value)
})

const latest = computed(() => readings.value[0] ?? null)
const earliest = computed(() => readings.value[readings.value.length - 1] ?? null)
const correctionsCount = computed(() =>
  readings.value.reduce((total, item) => total + item.corrections.length, 0),
)
const manualCount = computed(() => readings.value.filter((r) => r.source === 'manual').length)
const fuelCount = computed(() => readings.value.filter((r) => r.source === 'fuel').length)
const maintenanceCount = computed(
  () => readings.value.filter((r) => r.source === 'maintenance').length,
)

const filterOptions = computed(() => [
  { value: 'all' as const, label: 'Все', count: readings.value.length },
  { value: 'manual' as const, label: 'Ручные', count: manualCount.value },
  { value: 'fuel' as const, label: 'Заправки', count: fuelCount.value },
  { value: 'maintenance' as const, label: 'ТО', count: maintenanceCount.value },
])

function sourceBadgeClass(source: OdometerSource): string {
  if (source === 'fuel') return 'badge-soon'
  if (source === 'maintenance') return 'badge-violet'
  if (source === 'initial') return 'badge-blue'
  return ''
}

function clearErrors(target: Record<string, string>): void {
  for (const key of Object.keys(target)) delete target[key]
}

async function loadReadings(): Promise<void> {
  const currentCar = car.value
  if (!currentCar) {
    readings.value = []
    loading.value = false
    return
  }
  const id = currentCar.id
  loading.value = true
  loadError.value = ''
  try {
    const data = await api.get<OdometerReading[]>(`/cars/${id}/odometer`)
    if (car.value?.id === id) readings.value = data
  } catch (error) {
    if (car.value?.id === id) loadError.value = getErrorMessage(error)
  } finally {
    if (car.value?.id === id) loading.value = false
  }
}

watch(
  () => cars.selectedCarId,
  () => {
    filter.value = 'all'
    addModalOpen.value = false
    correctionOpen.value = false
    warningOpen.value = false
    void loadReadings()
  },
  { immediate: true },
)

function openAdd(): void {
  Object.assign(addForm, { reading_date: todayISO(), value_km: '', note: '' })
  clearErrors(addErrors)
  addError.value = ''
  addModalOpen.value = true
}

function validateAdd(): boolean {
  clearErrors(addErrors)
  addError.value = ''
  if (!addForm.reading_date) addErrors.reading_date = 'Укажите дату'
  else if (addForm.reading_date > todayISO()) addErrors.reading_date = 'Дата не может быть в будущем'
  const value = Number(addForm.value_km)
  if (addForm.value_km.trim() === '' || !Number.isInteger(value) || value < 0 || value > 3_000_000) {
    addErrors.value_km = 'Введите целое число от 0 до 3 000 000'
  }
  return Object.keys(addErrors).length === 0
}

async function submitAdd(acknowledge = false): Promise<void> {
  if (!validateAdd()) return
  addSaving.value = true
  addError.value = ''
  try {
    await api.post(`/cars/${car.value?.id}/odometer`, {
      reading_date: addForm.reading_date,
      value_km: Number(addForm.value_km),
      note: addForm.note.trim() || null,
      acknowledge_warnings: acknowledge,
    })
    addModalOpen.value = false
    warningOpen.value = false
    ui.success('Показание добавлено', `${formatKm(Number(addForm.value_km))} — запись в журнале пробега.`)
    await Promise.all([loadReadings(), cars.refreshCars()])
  } catch (error) {
    if (error instanceof ApiError && error.code === 'odometer_confirmation_required' && !acknowledge) {
      warningWarnings.value = error.warnings
      warningOpen.value = true
    } else if (error instanceof ApiError) {
      addError.value = error.message
      Object.assign(addErrors, error.fieldErrors)
      warningOpen.value = false
    } else {
      addError.value = getErrorMessage(error)
      warningOpen.value = false
    }
  } finally {
    addSaving.value = false
  }
}

function openCorrection(reading: OdometerReading): void {
  correctionReading.value = reading
  Object.assign(correctionForm, { value_km: String(reading.value_km), reason: '' })
  clearErrors(correctionErrors)
  correctionError.value = ''
  correctionOpen.value = true
}

function validateCorrection(): boolean {
  clearErrors(correctionErrors)
  correctionError.value = ''
  const value = Number(correctionForm.value_km)
  const reading = correctionReading.value
  if (correctionForm.value_km.trim() === '' || !Number.isInteger(value) || value < 0 || value > 3_000_000) {
    correctionErrors.value_km = 'Введите целое число от 0 до 3 000 000'
  } else if (reading && value === reading.value_km) {
    correctionErrors.value_km = 'Новое значение совпадает с текущим'
  }
  if (correctionForm.reason.trim().length < 2) {
    correctionErrors.reason = 'Опишите причину (минимум 2 символа)'
  }
  return Object.keys(correctionErrors).length === 0
}

async function submitCorrection(acknowledge = false): Promise<void> {
  const reading = correctionReading.value
  if (!reading || !validateCorrection()) return
  correctionSaving.value = true
  correctionError.value = ''
  try {
    await api.post(`/odometer/${reading.id}/corrections`, {
      value_km: Number(correctionForm.value_km),
      reason: correctionForm.reason.trim(),
      acknowledge_warnings: acknowledge,
    })
    correctionOpen.value = false
    warningOpen.value = false
    ui.success('Показание исправлено', 'Изменение сохранено в журнале корректировок.')
    await Promise.all([loadReadings(), cars.refreshCars()])
  } catch (error) {
    if (error instanceof ApiError && error.code === 'odometer_confirmation_required' && !acknowledge) {
      warningWarnings.value = error.warnings
      warningOpen.value = true
    } else if (error instanceof ApiError) {
      correctionError.value = error.message
      Object.assign(correctionErrors, error.fieldErrors)
      warningOpen.value = false
    } else {
      correctionError.value = getErrorMessage(error)
      warningOpen.value = false
    }
  } finally {
    correctionSaving.value = false
  }
}

async function confirmWarning(): Promise<void> {
  if (correctionOpen.value) await submitCorrection(true)
  else if (addModalOpen.value) await submitAdd(true)
  else warningOpen.value = false
}

async function deleteReading(reading: OdometerReading): Promise<void> {
  const confirmed = await ui.askConfirm({
    title: 'Удалить показание?',
    message: `Запись ${formatKm(reading.value_km)} от ${formatDate(reading.reading_date)} будет удалена из журнала пробега.`,
    confirmLabel: 'Удалить',
    danger: true,
  })
  if (!confirmed) return
  deletingId.value = reading.id
  try {
    await api.delete(`/odometer/${reading.id}`)
    ui.success('Показание удалено')
    await Promise.all([loadReadings(), cars.refreshCars()])
  } catch (error) {
    ui.error('Не удалось удалить показание', getErrorMessage(error))
  } finally {
    deletingId.value = null
  }
}
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <span class="eyebrow"><Gauge :size="13" /> Журнал пробега</span>
        <h1 class="page-title">Пробег автомобиля</h1>
        <p class="page-subtitle">
          Каждое показание попадает в общую хронологию. Система проверит его на уменьшение и
          подозрительные скачки, а исправления сохранит с причиной.
        </p>
      </div>
      <div v-if="car" class="page-head-actions">
        <button type="button" class="btn btn-primary" @click="openAdd">
          <Plus :size="18" />
          Добавить показание
        </button>
      </div>
    </header>

    <CarRequiredState
      v-if="!car"
      title="Выберите автомобиль для журнала пробега"
      text="Показания одометра привязаны к конкретной машине. Выберите автомобиль в списке или добавьте его в гараже."
    />

    <template v-else>
      <section class="odo-stats">
        <div class="card stat-card stat-main">
          <div class="row-between">
            <span class="stat-label">Текущий пробег</span>
            <span class="stat-icon"><Gauge :size="19" /></span>
          </div>
          <strong class="stat-value">{{ formatKm(latest?.value_km) }}</strong>
          <span class="stat-sub">
            {{ carDisplayName(car) }}<template v-if="latest"> · показание от {{ formatDate(latest.reading_date) }}</template>
          </span>
        </div>
        <div class="card stat-card">
          <div class="row-between">
            <span class="stat-label">Начало учёта</span>
            <span class="stat-icon is-soft"><CalendarDays :size="18" /></span>
          </div>
          <strong class="stat-value stat-value-sm">{{ formatDate(earliest?.reading_date) }}</strong>
          <span class="stat-sub">{{ formatKm(earliest?.value_km) }} на старте истории</span>
        </div>
        <div class="card stat-card">
          <div class="row-between">
            <span class="stat-label">Записей в журнале</span>
            <span class="stat-icon is-soft"><History :size="18" /></span>
          </div>
          <strong class="stat-value stat-value-sm">{{ formatInteger(readings.length) }}</strong>
          <span class="stat-sub">
            {{ correctionsCount > 0 ? `${formatInteger(correctionsCount)} корректировок с аудитом` : 'Пока без корректировок' }}
          </span>
        </div>
      </section>

      <section class="card flush">
        <div class="odo-toolbar">
          <div class="segmented" role="tablist" aria-label="Фильтр по источнику">
            <button
              v-for="option in filterOptions"
              :key="option.value"
              type="button"
              role="tab"
              :aria-selected="filter === option.value"
              :class="{ 'is-active': filter === option.value }"
              @click="filter = option.value"
            >
              {{ option.label }}
              <span class="segment-count">{{ option.count }}</span>
            </button>
          </div>
          <span class="odo-toolbar-hint">Хронология: новые показания сверху</span>
        </div>

        <div v-if="loadError" class="odo-state">
          <div class="form-error" role="alert">
            <CircleAlert :size="17" />
            <span>{{ loadError }}</span>
          </div>
          <button type="button" class="btn btn-secondary btn-sm" @click="loadReadings">Повторить</button>
        </div>

        <div v-else-if="loading" class="odo-skeleton">
          <div v-for="n in 4" :key="n" class="odo-skeleton-row">
            <div class="skeleton" style="height: 18px; width: 84px" />
            <div class="grow">
              <div class="skeleton" style="height: 20px; width: 34%" />
              <div class="skeleton mt-8" style="height: 14px; width: 55%" />
            </div>
          </div>
        </div>

        <div v-else-if="filteredReadings.length === 0" class="empty-state">
          <span class="empty-icon"><Gauge :size="27" /></span>
          <h3 class="empty-title">{{ readings.length === 0 ? 'Журнал пробега пуст' : 'В этой категории пока нет записей' }}</h3>
          <p class="empty-text">
            {{ readings.length === 0 ? 'Добавьте первое показание одометра — это может быть текущий пробег или более ранняя запись.' : 'Попробуйте выбрать другой фильтр или добавьте новое показание.' }}
          </p>
          <button v-if="readings.length === 0" type="button" class="btn btn-primary" @click="openAdd">
            <Plus :size="17" /> Добавить показание
          </button>
        </div>

        <div v-else class="odo-list">
          <article
            v-for="reading in filteredReadings"
            :key="reading.id"
            class="odo-row"
            :class="{ 'is-current': latest?.id === reading.id }"
          >
            <div class="odo-date">
              <span class="odo-date-main">{{ formatDate(reading.reading_date) }}</span>
              <span class="odo-date-sub">добавлено {{ formatDateTime(reading.created_at).slice(0, 10) }}</span>
            </div>

            <div class="odo-rail" aria-hidden="true">
              <span class="odo-dot" />
            </div>

            <div class="odo-main">
              <div class="row wrap odo-main-top">
                <strong class="odo-value">{{ formatKm(reading.value_km) }}</strong>
                <span class="badge" :class="sourceBadgeClass(reading.source)">
                  {{ ODOMETER_SOURCE_LABELS[reading.source] }}
                </span>
                <span v-if="latest?.id === reading.id" class="badge badge-dark">Текущее</span>
              </div>

              <div v-if="reading.linked_entry" class="odo-linked">
                <component :is="reading.linked_entry.kind === 'fuel' ? Fuel : Wrench" :size="14" />
                <span>
                  {{ reading.linked_entry.kind === 'fuel' ? 'Заправка' : 'Запись ТО' }}:
                  {{ reading.linked_entry.title }}
                </span>
              </div>

              <p v-if="reading.note" class="odo-note">{{ reading.note }}</p>

              <div v-if="reading.corrections.length" class="odo-corrections">
                <div v-for="correction in reading.corrections" :key="correction.id" class="odo-correction">
                  <History :size="13" />
                  <span>
                    Исправлено с {{ formatKm(correction.old_value_km) }} на
                    {{ formatKm(correction.new_value_km) }} · {{ correction.reason }}
                    <em>· {{ formatDateTime(correction.corrected_at) }}</em>
                  </span>
                </div>
              </div>
            </div>

            <div class="odo-actions">
              <button
                type="button"
                class="icon-btn"
                title="Скорректировать показание"
                aria-label="Скорректировать показание"
                @click="openCorrection(reading)"
              >
                <Pencil :size="16" />
              </button>
              <button
                v-if="reading.source === 'manual'"
                type="button"
                class="icon-btn is-danger"
                title="Удалить показание"
                aria-label="Удалить показание"
                :disabled="deletingId === reading.id"
                @click="deleteReading(reading)"
              >
                <Trash2 :size="16" />
              </button>
            </div>
          </article>
        </div>
      </section>

      <div class="notice">
        <CircleAlert :size="17" />
        <span>
          <strong>Как работает проверка.</strong> Пробег не может уменьшаться или выходить за соседние
          показания по датам. Скачок больше 5 000 км или темп выше 800 км/сутки потребует подтверждения.
          Записи заправок и ТО удаляются вместе со своими исходными записями.
        </span>
      </div>
    </template>

    <!-- Add reading -->
    <UiModal
      v-model="addModalOpen"
      title="Новое показание одометра"
      :subtitle="car ? `${carDisplayName(car)} · текущий пробег ${formatKm(car.current_odometer_km)}` : ''"
      :close-on-backdrop="!addSaving"
    >
      <form id="odometer-form" class="stack" novalidate @submit.prevent="submitAdd(false)">
        <div v-if="addError" class="form-error" role="alert">
          <CircleAlert :size="17" />
          <span>{{ addError }}</span>
        </div>
        <div class="form-grid">
          <div class="field">
            <label class="field-label" for="odo-add-date">Дата показания <span class="req">*</span></label>
            <input id="odo-add-date" v-model="addForm.reading_date" class="input" :class="{ 'has-error': addErrors.reading_date }" type="date" :max="todayISO()" />
            <span v-if="addErrors.reading_date" class="field-error">{{ addErrors.reading_date }}</span>
          </div>
          <div class="field">
            <label class="field-label" for="odo-add-value">Пробег <span class="req">*</span></label>
            <div class="input-affix">
              <input id="odo-add-value" v-model="addForm.value_km" class="input" :class="{ 'has-error': addErrors.value_km }" inputmode="numeric" placeholder="Например, 11500" autofocus />
              <span class="input-affix-suffix">км</span>
            </div>
            <span v-if="addErrors.value_km" class="field-error">{{ addErrors.value_km }}</span>
          </div>
          <div class="field span-2">
            <label class="field-label" for="odo-add-note">Заметка</label>
            <textarea id="odo-add-note" v-model="addForm.note" class="textarea" placeholder="Например, после поездки на дачу" maxlength="500" />
          </div>
        </div>
        <div class="notice">
          <CircleAlert :size="16" />
          <span>Можно внести и более раннее показание — оно встанет в хронологию по своей дате.</span>
        </div>
      </form>
      <template #footer>
        <button type="button" class="btn btn-secondary" :disabled="addSaving" @click="addModalOpen = false">Отмена</button>
        <button type="submit" form="odometer-form" class="btn btn-primary" :disabled="addSaving">
          {{ addSaving ? 'Сохраняем…' : 'Добавить показание' }}
        </button>
      </template>
    </UiModal>

    <!-- Correction -->
    <UiModal
      v-model="correctionOpen"
      title="Корректировка показания"
      subtitle="Исправление сохранится в истории: старое значение, новое, причина и время."
      :close-on-backdrop="!correctionSaving"
    >
      <form v-if="correctionReading" id="correction-form" class="stack" novalidate @submit.prevent="submitCorrection(false)">
        <div class="correction-current">
          <span>Текущее значение</span>
          <strong>{{ formatKm(correctionReading.value_km) }}</strong>
          <em>от {{ formatDate(correctionReading.reading_date) }} · {{ ODOMETER_SOURCE_LABELS[correctionReading.source] }}</em>
        </div>
        <div v-if="correctionError" class="form-error" role="alert">
          <CircleAlert :size="17" />
          <span>{{ correctionError }}</span>
        </div>
        <div class="field">
          <label class="field-label" for="correction-value">Новое значение <span class="req">*</span></label>
          <div class="input-affix">
            <input id="correction-value" v-model="correctionForm.value_km" class="input" :class="{ 'has-error': correctionErrors.value_km }" inputmode="numeric" />
            <span class="input-affix-suffix">км</span>
          </div>
          <span v-if="correctionErrors.value_km" class="field-error">{{ correctionErrors.value_km }}</span>
        </div>
        <div class="field">
          <label class="field-label" for="correction-reason">Причина корректировки <span class="req">*</span></label>
          <textarea id="correction-reason" v-model="correctionForm.reason" class="textarea" :class="{ 'has-error': correctionErrors.reason }" placeholder="Например, ошиблись при вводе: лишний ноль" maxlength="255" />
          <span v-if="correctionErrors.reason" class="field-error">{{ correctionErrors.reason }}</span>
        </div>
        <div class="notice">
          <CircleAlert :size="16" />
          <span>Если показание связано с заправкой или записью ТО, они автоматически получат новое значение. Расход топлива пересчитается.</span>
        </div>
      </form>
      <template #footer>
        <button type="button" class="btn btn-secondary" :disabled="correctionSaving" @click="correctionOpen = false">Отмена</button>
        <button type="submit" form="correction-form" class="btn btn-primary" :disabled="correctionSaving">
          {{ correctionSaving ? 'Сохраняем…' : 'Сохранить корректировку' }}
        </button>
      </template>
    </UiModal>

    <OdometerWarningDialog
      v-model="warningOpen"
      :warnings="warningWarnings"
      :loading="addSaving || correctionSaving"
      @confirm="confirmWarning"
    />
  </div>
</template>

<style scoped>
.odo-stats {
  display: grid;
  grid-template-columns: 1.3fr 1fr 1fr;
  gap: 16px;
}

.stat-card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 20px 22px;
}

.stat-main {
  background:
    radial-gradient(280px 150px at 100% 0%, rgba(245, 165, 36, 0.16), transparent 70%),
    var(--surface);
}

.stat-label {
  color: var(--muted);
  font-size: 11.5px;
  font-weight: 800;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.stat-icon {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  border-radius: 12px;
  background: var(--ink);
  color: var(--accent);
}

.stat-icon.is-soft {
  background: var(--accent-soft);
  color: var(--accent-deep);
}

.stat-value {
  margin-top: 4px;
  font-size: clamp(26px, 3vw, 34px);
  font-weight: 800;
  letter-spacing: -0.035em;
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
}

.stat-value-sm {
  font-size: 24px;
}

.stat-sub {
  color: var(--muted);
  font-size: 12.5px;
  line-height: 1.45;
}

/* Toolbar & list ------------------------------------------------------ */

.odo-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
  padding: 18px 22px;
  border-bottom: 1px solid var(--line);
}

.segment-count {
  margin-left: 4px;
  color: var(--muted-2);
  font-size: 11px;
  font-weight: 800;
}

.segmented button.is-active .segment-count {
  color: var(--accent-deep);
}

.odo-toolbar-hint {
  color: var(--muted-2);
  font-size: 12px;
  font-weight: 600;
}

.odo-state {
  display: flex;
  flex-direction: column;
  gap: 12px;
  align-items: flex-start;
  padding: 22px;
}

.odo-skeleton {
  padding: 8px 22px;
}

.odo-skeleton-row {
  display: flex;
  align-items: flex-start;
  gap: 22px;
  padding: 18px 0;
  border-bottom: 1px solid var(--line);
}

.odo-skeleton-row:last-child {
  border-bottom: none;
}

.odo-list {
  padding: 4px 0;
}

.odo-row {
  display: grid;
  grid-template-columns: 112px 22px minmax(0, 1fr) auto;
  gap: 0 14px;
  align-items: start;
  padding: 18px 22px;
  border-bottom: 1px solid var(--line);
  transition: background-color 0.14s ease;
}

.odo-row:last-child {
  border-bottom: none;
}

.odo-row:hover {
  background: #fcfbf8;
}

.odo-date {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding-top: 2px;
}

.odo-date-main {
  font-size: 13.5px;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.odo-date-sub {
  color: var(--muted-2);
  font-size: 10.5px;
  line-height: 1.35;
}

.odo-rail {
  position: relative;
  display: flex;
  justify-content: center;
  align-self: stretch;
}

.odo-rail::before {
  content: '';
  position: absolute;
  top: 0;
  bottom: -36px;
  left: 50%;
  width: 2px;
  transform: translateX(-50%);
  background: var(--line);
}

.odo-row:last-child .odo-rail::before {
  bottom: 0;
}

.odo-dot {
  position: relative;
  z-index: 1;
  width: 12px;
  height: 12px;
  margin-top: 5px;
  border: 3px solid var(--surface);
  border-radius: 50%;
  background: #b6b1a7;
  box-shadow: 0 0 0 1px var(--line-strong);
}

.odo-row.is-current .odo-dot {
  background: var(--accent);
  box-shadow: 0 0 0 1px var(--accent-strong);
}

.odo-main {
  min-width: 0;
}

.odo-main-top {
  gap: 8px;
}

.odo-value {
  font-size: 19px;
  font-weight: 800;
  letter-spacing: -0.02em;
  font-variant-numeric: tabular-nums;
}

.odo-linked {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin-top: 8px;
  padding: 4px 9px;
  border-radius: 8px;
  background: var(--surface-warm);
  color: var(--ink-2);
  font-size: 12px;
  font-weight: 650;
}

.odo-linked svg {
  color: var(--accent-deep);
}

.odo-note {
  margin-top: 6px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.5;
}

.odo-corrections {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin-top: 9px;
}

.odo-correction {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  padding: 6px 9px;
  border: 1px solid #f0e2c6;
  border-radius: 9px;
  background: #fdf8ee;
  color: #745f3c;
  font-size: 11.5px;
  line-height: 1.5;
}

.odo-correction svg {
  flex: 0 0 auto;
  margin-top: 2px;
}

.odo-correction em {
  color: #a38e6b;
  font-style: normal;
}

.odo-actions {
  display: flex;
  gap: 2px;
}

.correction-current {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 14px 16px;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: var(--surface-warm);
}

.correction-current span {
  color: var(--muted);
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.correction-current strong {
  font-size: 24px;
  font-weight: 800;
  letter-spacing: -0.03em;
}

.correction-current em {
  color: var(--muted);
  font-size: 12px;
  font-style: normal;
}

@media (max-width: 1020px) {
  .odo-stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .stat-main {
    grid-column: 1 / -1;
  }
}

@media (max-width: 640px) {
  .odo-stats {
    grid-template-columns: minmax(0, 1fr);
  }

  .odo-row {
    grid-template-columns: 20px minmax(0, 1fr) auto;
    padding: 16px;
    gap: 0 10px;
  }

  .odo-date {
    grid-column: 2 / -1;
    flex-direction: row;
    align-items: center;
    gap: 8px;
    margin-bottom: 5px;
    padding-top: 0;
  }

  .odo-rail {
    grid-column: 1;
    grid-row: 1 / span 2;
  }

  .odo-main {
    grid-column: 2;
  }

  .odo-actions {
    grid-column: 3;
  }

  .odo-toolbar {
    padding: 14px 16px;
  }

  .odo-toolbar-hint {
    display: none;
  }

  .odo-toolbar .segmented {
    width: 100%;
    overflow-x: auto;
  }
}
</style>
