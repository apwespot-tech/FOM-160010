<script setup lang="ts">
import {
  CircleAlert,
  Droplets,
  Fuel,
  Info,
  Pencil,
  Plus,
  Route,
  Trash2,
} from '@lucide/vue'
import { computed, reactive, ref, watch } from 'vue'

import { ApiError, api, getErrorMessage } from '@/api/client'
import CarRequiredState from '@/components/CarRequiredState.vue'
import OdometerWarningDialog from '@/components/OdometerWarningDialog.vue'
import UiModal from '@/components/UiModal.vue'
import { carDisplayName, useCarsStore } from '@/stores/cars'
import { useUiStore } from '@/stores/ui'
import type { ApiWarning, Consumption, FuelEntry } from '@/types'
import {
  formatDate,
  formatDateLabel,
  formatInteger,
  formatKm,
  formatLPer100,
  formatMoney,
  formatNumber,
  formatVolume,
  parseNumberInput,
  plural,
  todayISO,
} from '@/utils/format'
import { FUEL_TYPES } from '@/utils/labels'

const FALLBACK_ASSUMPTIONS = [
  'Расход считается методом «от полного бака до полного бака».',
  'Учитываются только участки между двумя последовательными заправками до полного бака.',
  'Промежуточные неполные заправки входят в объём следующего завершённого участка.',
  'Топливо начальной заправки до полного бака не входит в расход: оно задаёт базу отсчёта.',
  'Средний расход взвешен по пробегу: суммарный объём / суммарный пробег × 100.',
  'Предполагается, что все заправки внесены: пропущенная заправка искажает результат.',
]

interface FuelFormState {
  reading_date: string
  odometer_km: string
  volume_l: string
  price_per_l: string
  total_cost: string
  is_full_tank: boolean
  fuel_type: string
  station: string
  note: string
}

const cars = useCarsStore()
const ui = useUiStore()

const car = computed(() => cars.selectedCar)
const entries = ref<FuelEntry[]>([])
const consumption = ref<Consumption | null>(null)
const loading = ref(false)
const loadError = ref('')

const modalOpen = ref(false)
const editing = ref<FuelEntry | null>(null)
const saving = ref(false)
const formError = ref('')
const errors = reactive<Record<string, string>>({})
const form = reactive<FuelFormState>(blankForm())

const warningOpen = ref(false)
const warningWarnings = ref<ApiWarning[]>([])
const deletingId = ref<number | null>(null)

const isEditing = computed(() => editing.value !== null)
const modalTitle = computed(() => (isEditing.value ? 'Редактировать заправку' : 'Новая заправка'))
const modalSubtitle = computed(() =>
  car.value
    ? `${carDisplayName(car.value)} · текущий пробег ${formatKm(car.value.current_odometer_km)}`
    : '',
)

const assumptions = computed(() => consumption.value?.assumptions ?? FALLBACK_ASSUMPTIONS)

const totalVolume = computed(() => entries.value.reduce((sum, item) => sum + item.volume_l, 0))
const totalCost = computed(() => entries.value.reduce((sum, item) => sum + item.total_cost, 0))
const fullCount = computed(() => entries.value.filter((item) => item.is_full_tank).length)

const chartSegments = computed(() => {
  const segments = consumption.value?.segments ?? []
  return segments.slice(-8)
})
const chartMax = computed(() => {
  const values = chartSegments.value.map((segment) => segment.l_per_100km)
  return Math.max(...values, 1)
})

function blankForm(): FuelFormState {
  return {
    reading_date: todayISO(),
    odometer_km: car.value?.current_odometer_km !== null && car.value?.current_odometer_km !== undefined
      ? String(car.value.current_odometer_km)
      : '',
    volume_l: '',
    price_per_l: '',
    total_cost: '',
    is_full_tank: true,
    fuel_type: car.value?.fuel_type ?? 'АИ-95',
    station: '',
    note: '',
  }
}

function clearErrors(): void {
  formError.value = ''
  for (const key of Object.keys(errors)) delete errors[key]
}

async function loadData(): Promise<void> {
  const currentCar = car.value
  if (!currentCar) {
    entries.value = []
    consumption.value = null
    loading.value = false
    return
  }
  const id = currentCar.id
  loading.value = true
  loadError.value = ''
  try {
    const [fuel, cons] = await Promise.all([
      api.get<FuelEntry[]>(`/cars/${id}/fuel`),
      api.get<Consumption>(`/cars/${id}/fuel/consumption`),
    ])
    if (car.value?.id === id) {
      entries.value = fuel
      consumption.value = cons
    }
  } catch (error) {
    if (car.value?.id === id) loadError.value = getErrorMessage(error)
  } finally {
    if (car.value?.id === id) loading.value = false
  }
}

watch(
  () => cars.selectedCarId,
  () => {
    modalOpen.value = false
    warningOpen.value = false
    void loadData()
  },
  { immediate: true },
)

function openCreate(): void {
  editing.value = null
  Object.assign(form, blankForm())
  clearErrors()
  modalOpen.value = true
}

function openEdit(entry: FuelEntry): void {
  editing.value = entry
  Object.assign(form, {
    reading_date: entry.reading_date,
    odometer_km: String(entry.odometer_km),
    volume_l: String(entry.volume_l),
    price_per_l: entry.price_per_l !== null ? String(entry.price_per_l) : '',
    total_cost: String(entry.total_cost),
    is_full_tank: entry.is_full_tank,
    fuel_type: entry.fuel_type ?? car.value?.fuel_type ?? 'АИ-95',
    station: entry.station ?? '',
    note: entry.note ?? '',
  })
  clearErrors()
  modalOpen.value = true
}

function recalcTotal(): void {
  const volume = parseNumberInput(form.volume_l)
  const price = parseNumberInput(form.price_per_l)
  if (volume !== null && price !== null && volume > 0 && price >= 0) {
    form.total_cost = (volume * price).toFixed(2)
  }
}

function validate(): boolean {
  clearErrors()
  if (!form.reading_date) errors.reading_date = 'Укажите дату'
  else if (form.reading_date > todayISO()) errors.reading_date = 'Дата не может быть в будущем'

  const odo = Number(form.odometer_km)
  if (form.odometer_km.trim() === '' || !Number.isInteger(odo) || odo < 0 || odo > 3_000_000) {
    errors.odometer_km = 'Введите целое число от 0 до 3 000 000'
  }
  const volume = parseNumberInput(form.volume_l)
  if (volume === null || volume <= 0 || volume > 999_999) errors.volume_l = 'Укажите объём больше нуля'
  else if (!/^\d+([.,]\d{1,2})?$/.test(form.volume_l.trim())) errors.volume_l = 'Не более двух знаков после запятой'

  const cost = parseNumberInput(form.total_cost)
  if (cost === null || cost < 0 || cost > 9_999_999_999) errors.total_cost = 'Укажите стоимость (0 или больше)'
  else if (!/^\d+([.,]\d{1,2})?$/.test(form.total_cost.trim())) errors.total_cost = 'Не более двух знаков после запятой'

  return Object.keys(errors).length === 0
}

function buildPayload(acknowledge: boolean): Record<string, unknown> {
  return {
    reading_date: form.reading_date,
    odometer_km: Number(form.odometer_km),
    volume_l: parseNumberInput(form.volume_l),
    total_cost: parseNumberInput(form.total_cost),
    is_full_tank: form.is_full_tank,
    fuel_type: form.fuel_type || null,
    station: form.station.trim() || null,
    note: form.note.trim() || null,
    acknowledge_warnings: acknowledge,
  }
}

async function submit(acknowledge = false): Promise<void> {
  if (!validate()) return
  saving.value = true
  formError.value = ''
  try {
    if (editing.value) {
      await api.patch<FuelEntry>(`/fuel/${editing.value.id}`, buildPayload(acknowledge))
    } else {
      await api.post<FuelEntry>(`/cars/${car.value?.id}/fuel`, buildPayload(acknowledge))
    }
    modalOpen.value = false
    warningOpen.value = false
    ui.success(
      editing.value ? 'Заправка обновлена' : 'Заправка добавлена',
      'Расход топлива и расходы пересчитаны.',
    )
    await Promise.all([loadData(), cars.refreshCars()])
  } catch (error) {
    if (error instanceof ApiError && error.code === 'odometer_confirmation_required' && !acknowledge) {
      warningWarnings.value = error.warnings
      warningOpen.value = true
    } else if (error instanceof ApiError) {
      formError.value = error.message
      Object.assign(errors, error.fieldErrors)
      warningOpen.value = false
    } else {
      formError.value = getErrorMessage(error)
      warningOpen.value = false
    }
  } finally {
    saving.value = false
  }
}

async function confirmWarning(): Promise<void> {
  if (modalOpen.value) await submit(true)
  else warningOpen.value = false
}

async function removeEntry(entry: FuelEntry): Promise<void> {
  const confirmed = await ui.askConfirm({
    title: 'Удалить заправку?',
    message: `Запись от ${formatDate(entry.reading_date)} на ${formatVolume(entry.volume_l)} и ${formatMoney(entry.total_cost)} будет удалена. Связанный расход исчезнет, а расход топлива пересчитается.`,
    confirmLabel: 'Удалить заправку',
    danger: true,
  })
  if (!confirmed) return
  deletingId.value = entry.id
  try {
    await api.delete(`/fuel/${entry.id}`)
    ui.success('Заправка удалена', 'История и расходы обновлены.')
    await Promise.all([loadData(), cars.refreshCars()])
  } catch (error) {
    ui.error('Не удалось удалить заправку', getErrorMessage(error))
  } finally {
    deletingId.value = null
  }
}
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <span class="eyebrow"><Fuel :size="13" /> Заправки и расход</span>
        <h1 class="page-title">Заправки</h1>
        <p class="page-subtitle">
          Фиксируйте каждую заправку: дату, пробег, объём и стоимость. Расход топлива считается
          автоматически — от полного бака до полного бака.
        </p>
      </div>
      <div v-if="car" class="page-head-actions">
        <button type="button" class="btn btn-primary" @click="openCreate">
          <Plus :size="18" />
          Добавить заправку
        </button>
      </div>
    </header>

    <CarRequiredState
      v-if="!car"
      title="Выберите автомобиль для учёта заправок"
      text="Заправки и расчёт расхода привязаны к конкретной машине. Выберите автомобиль в списке или добавьте его в гараже."
    />

    <template v-else>
      <div v-if="loadError" class="form-error" role="alert">
        <CircleAlert :size="17" />
        <span>{{ loadError }}</span>
      </div>

      <section class="fuel-top">
        <div class="consumption-card">
          <div class="consumption-head">
            <div>
              <span class="consumption-eyebrow">Расход топлива</span>
              <h2>Метод полного бака</h2>
            </div>
            <span class="consumption-chip"><Info :size="14" /> без догадок</span>
          </div>

          <div v-if="loading && !consumption" class="consumption-skeleton">
            <div class="skeleton" style="height: 74px; width: 42%; background: rgba(255,255,255,.12)" />
            <div class="skeleton" style="height: 130px; background: rgba(255,255,255,.08)" />
          </div>

          <template v-else-if="consumption?.average_l_per_100km !== null && consumption">
            <div class="consumption-metrics">
              <div class="consumption-main">
                <span>Средний расход</span>
                <div class="consumption-big">
                  <strong>{{ formatNumber(consumption.average_l_per_100km) }}</strong>
                  <em>л / 100 км</em>
                </div>
              </div>
              <div class="consumption-mini">
                <span>Последний участок</span>
                <strong>{{ formatNumber(consumption.latest_l_per_100km) }}</strong>
                <em>л / 100 км</em>
              </div>
              <div class="consumption-mini">
                <span>Стоимость километра</span>
                <strong>{{ formatNumber(consumption.average_cost_per_km) }}</strong>
                <em>₽ / км</em>
              </div>
              <div class="consumption-mini">
                <span>Участков в расчёте</span>
                <strong>{{ formatInteger(consumption.segment_count) }}</strong>
                <em>полный → полный</em>
              </div>
            </div>

            <div v-if="chartSegments.length" class="segment-chart">
              <div class="segment-chart-head">
                <span>Расход по последним участкам</span>
                <span>л / 100 км</span>
              </div>
              <div class="segment-bars">
                <div
                  v-for="segment in chartSegments"
                  :key="segment.end_fuel_id"
                  class="segment-bar-wrap"
                  :title="`${formatKm(segment.distance_km)} · ${formatVolume(segment.volume_l)} · ${formatLPer100(segment.l_per_100km)}`"
                >
                  <span class="segment-bar-value">{{ formatNumber(segment.l_per_100km) }}</span>
                  <div
                    class="segment-bar"
                    :style="{ height: `${Math.max(16, Math.round((segment.l_per_100km / chartMax) * 100))}%` }"
                  />
                  <span class="segment-bar-label">{{ formatDateLabel(segment.end_date, false) }}</span>
                </div>
              </div>
            </div>
          </template>

          <div v-else class="consumption-empty">
            <span class="consumption-empty-icon"><Droplets :size="26" /></span>
            <h3>Пока не хватает данных</h3>
            <p>{{ consumption?.reason || 'Добавьте минимум две заправки до полного бака — и здесь появится расход.' }}</p>
          </div>
        </div>

        <aside class="card assumptions-card">
          <div class="card-head">
            <div>
              <h2 class="card-title">Как считается расход</h2>
              <p class="card-subtitle">Допущения, без которых цифра была бы неточной</p>
            </div>
            <span class="icon-box"><Info :size="19" /></span>
          </div>
          <ol class="assumptions-list">
            <li v-for="(item, index) in assumptions" :key="index">
              <span>{{ index + 1 }}</span>
              <p>{{ item }}</p>
            </li>
          </ol>
          <p v-if="consumption?.reason" class="assumptions-reason">
            <CircleAlert :size="15" />
            {{ consumption.reason }}
          </p>
        </aside>
      </section>

      <section class="card flush">
        <div class="fuel-list-head">
          <div>
            <h2 class="card-title">История заправок</h2>
            <p class="card-subtitle">
              {{ formatInteger(entries.length) }} {{ plural(entries.length, 'запись', 'записи', 'записей') }} ·
              {{ formatVolume(totalVolume) }} · {{ formatMoney(totalCost) }} ·
              {{ formatInteger(fullCount) }} {{ plural(fullCount, 'заправка', 'заправки', 'заправок') }} до полного бака
            </p>
          </div>
          <span class="chip"><Fuel :size="14" /> {{ car.fuel_type }}</span>
        </div>

        <div v-if="loading && entries.length === 0" class="fuel-skeleton">
          <div v-for="n in 4" :key="n" class="skeleton" style="height: 46px" />
        </div>

        <div v-else-if="entries.length === 0" class="empty-state">
          <span class="empty-icon"><Fuel :size="27" /></span>
          <h3 class="empty-title">Заправок пока нет</h3>
          <p class="empty-text">
            Добавьте первую запись — даже одна заправка уже попадёт в расходы. Для расчёта расхода
            понадобятся две заправки до полного бака.
          </p>
          <button type="button" class="btn btn-primary" @click="openCreate">
            <Plus :size="17" /> Добавить первую заправку
          </button>
        </div>

        <div v-else class="table-wrap">
          <table class="data-table fuel-table">
            <thead>
              <tr>
                <th>Дата</th>
                <th class="num">Пробег</th>
                <th class="num">Объём</th>
                <th class="num">Цена за литр</th>
                <th class="num">Стоимость</th>
                <th>Бак</th>
                <th>Место и топливо</th>
                <th aria-label="Действия" />
              </tr>
            </thead>
            <tbody>
              <tr v-for="entry in entries" :key="entry.id">
                <td>
                  <div class="cell-main">{{ formatDate(entry.reading_date) }}</div>
                  <div v-if="entry.note" class="cell-sub">{{ entry.note }}</div>
                </td>
                <td class="num">{{ formatKm(entry.odometer_km) }}</td>
                <td class="num"><span class="fuel-volume">{{ formatVolume(entry.volume_l) }}</span></td>
                <td class="num">{{ entry.price_per_l !== null ? formatMoney(entry.price_per_l) : '—' }}</td>
                <td class="num"><span class="fuel-cost">{{ formatMoney(entry.total_cost) }}</span></td>
                <td>
                  <span class="badge" :class="entry.is_full_tank ? 'badge-ok' : 'badge-soon'">
                    {{ entry.is_full_tank ? 'Полный' : 'Частично' }}
                  </span>
                </td>
                <td>
                  <div class="cell-main">{{ entry.station || 'АЗС не указана' }}</div>
                  <div class="cell-sub">{{ entry.fuel_type || 'Тип не указан' }}</div>
                </td>
                <td>
                  <div class="cell-actions">
                    <button type="button" class="icon-btn" title="Редактировать" aria-label="Редактировать заправку" @click="openEdit(entry)">
                      <Pencil :size="16" />
                    </button>
                    <button
                      type="button"
                      class="icon-btn is-danger"
                      title="Удалить"
                      aria-label="Удалить заправку"
                      :disabled="deletingId === entry.id"
                      @click="removeEntry(entry)"
                    >
                      <Trash2 :size="16" />
                    </button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>

    <UiModal
      v-model="modalOpen"
      :title="modalTitle"
      :subtitle="modalSubtitle"
      size="lg"
      :close-on-backdrop="!saving"
    >
      <form id="fuel-form" class="stack" novalidate @submit.prevent="submit(false)">
        <div v-if="formError" class="form-error" role="alert">
          <CircleAlert :size="17" />
          <span>{{ formError }}</span>
        </div>

        <div class="form-grid">
          <div class="field">
            <label class="field-label" for="fuel-date">Дата заправки <span class="req">*</span></label>
            <input id="fuel-date" v-model="form.reading_date" class="input" :class="{ 'has-error': errors.reading_date }" type="date" :max="todayISO()" />
            <span v-if="errors.reading_date" class="field-error">{{ errors.reading_date }}</span>
          </div>
          <div class="field">
            <label class="field-label" for="fuel-odo">Пробег на одометре <span class="req">*</span></label>
            <div class="input-affix">
              <input id="fuel-odo" v-model="form.odometer_km" class="input" :class="{ 'has-error': errors.odometer_km }" inputmode="numeric" />
              <span class="input-affix-suffix">км</span>
            </div>
            <span v-if="errors.odometer_km" class="field-error">{{ errors.odometer_km }}</span>
          </div>
        </div>

        <div class="form-grid form-grid-3">
          <div class="field">
            <label class="field-label" for="fuel-volume">Объём топлива <span class="req">*</span></label>
            <div class="input-affix">
              <input id="fuel-volume" v-model="form.volume_l" class="input" :class="{ 'has-error': errors.volume_l }" inputmode="decimal" placeholder="45,5" @input="recalcTotal" />
              <span class="input-affix-suffix">л</span>
            </div>
            <span v-if="errors.volume_l" class="field-error">{{ errors.volume_l }}</span>
          </div>
          <div class="field">
            <label class="field-label" for="fuel-price">Цена за литр</label>
            <div class="input-affix">
              <input id="fuel-price" v-model="form.price_per_l" class="input" inputmode="decimal" placeholder="62,50" @input="recalcTotal" />
              <span class="input-affix-suffix">₽</span>
            </div>
            <span class="field-hint">Поможет посчитать стоимость</span>
          </div>
          <div class="field">
            <label class="field-label" for="fuel-cost">Итого <span class="req">*</span></label>
            <div class="input-affix">
              <input id="fuel-cost" v-model="form.total_cost" class="input" :class="{ 'has-error': errors.total_cost }" inputmode="decimal" placeholder="2843,75" />
              <span class="input-affix-suffix">₽</span>
            </div>
            <span v-if="errors.total_cost" class="field-error">{{ errors.total_cost }}</span>
          </div>
        </div>

        <label class="checkbox-row fuel-full-check">
          <input v-model="form.is_full_tank" type="checkbox" />
          <span>
            <span class="checkbox-text">Бак заполнен до полного</span>
            <span class="checkbox-hint">
              Нужно для расчёта расхода. Если залили только часть — снимите галочку, объём войдёт в следующий полный участок.
            </span>
          </span>
        </label>

        <div class="form-grid">
          <div class="field">
            <label class="field-label" for="fuel-type">Тип топлива</label>
            <select id="fuel-type" v-model="form.fuel_type" class="select">
              <option v-for="item in FUEL_TYPES" :key="item" :value="item">{{ item }}</option>
            </select>
          </div>
          <div class="field">
            <label class="field-label" for="fuel-station">АЗС</label>
            <input id="fuel-station" v-model="form.station" class="input" :class="{ 'has-error': errors.station }" placeholder="Например, Лукойл на МКАД" maxlength="100" />
            <span v-if="errors.station" class="field-error">{{ errors.station }}</span>
          </div>
          <div class="field span-2">
            <label class="field-label" for="fuel-note">Заметка</label>
            <textarea id="fuel-note" v-model="form.note" class="textarea" placeholder="Например, заправка перед дальней поездкой" maxlength="500" />
          </div>
        </div>

        <div class="notice">
          <Info :size="16" />
          <span>
            Заправка автоматически создаёт расход в категории «Топливо» и показание в журнале пробега.
            При изменении пробега применится та же проверка, что и в разделе «Пробег».
          </span>
        </div>
      </form>
      <template #footer>
        <button type="button" class="btn btn-secondary" :disabled="saving" @click="modalOpen = false">Отмена</button>
        <button type="submit" form="fuel-form" class="btn btn-primary" :disabled="saving">
          {{ saving ? 'Сохраняем…' : isEditing ? 'Сохранить изменения' : 'Добавить заправку' }}
        </button>
      </template>
    </UiModal>

    <OdometerWarningDialog v-model="warningOpen" :warnings="warningWarnings" :loading="saving" @confirm="confirmWarning" />
  </div>
</template>

<style scoped>
.fuel-top {
  display: grid;
  grid-template-columns: minmax(0, 1.45fr) minmax(300px, 0.8fr);
  gap: 20px;
  align-items: stretch;
}

.consumption-card {
  position: relative;
  display: flex;
  flex-direction: column;
  padding: 26px 28px 24px;
  border-radius: var(--radius-lg);
  background:
    radial-gradient(420px 260px at 96% 0%, rgba(245, 165, 36, 0.25), transparent 70%),
    radial-gradient(300px 240px at 0% 100%, rgba(59, 115, 232, 0.2), transparent 70%),
    linear-gradient(145deg, #1a1f26 0%, #11151a 100%);
  color: #fff;
  box-shadow: 0 22px 48px rgba(16, 20, 25, 0.25);
  overflow: hidden;
}

.consumption-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.consumption-eyebrow {
  color: var(--accent);
  font-size: 10.5px;
  font-weight: 800;
  letter-spacing: 0.13em;
  text-transform: uppercase;
}

.consumption-head h2 {
  margin-top: 4px;
  font-size: 21px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.consumption-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 29px;
  padding: 0 11px;
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 999px;
  color: rgba(255, 255, 255, 0.62);
  font-size: 11.5px;
  font-weight: 700;
  white-space: nowrap;
}

.consumption-metrics {
  display: grid;
  grid-template-columns: 1.5fr repeat(3, minmax(0, 1fr));
  gap: 18px;
  margin-top: 24px;
  padding-bottom: 22px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
}

.consumption-main > span,
.consumption-mini > span {
  display: block;
  color: rgba(255, 255, 255, 0.48);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.05em;
  text-transform: uppercase;
}

.consumption-big {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin-top: 3px;
}

.consumption-big strong {
  font-size: clamp(42px, 4.4vw, 58px);
  font-weight: 800;
  letter-spacing: -0.05em;
  line-height: 1;
  font-variant-numeric: tabular-nums;
}

.consumption-big em {
  color: rgba(255, 255, 255, 0.54);
  font-size: 13px;
  font-style: normal;
  font-weight: 700;
}

.consumption-mini {
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  padding-left: 16px;
  border-left: 1px solid rgba(255, 255, 255, 0.09);
}

.consumption-mini strong {
  margin-top: 4px;
  font-size: 25px;
  font-weight: 800;
  letter-spacing: -0.03em;
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
}

.consumption-mini em {
  margin-top: 2px;
  color: rgba(255, 255, 255, 0.42);
  font-size: 11px;
  font-style: normal;
  font-weight: 600;
}

.consumption-skeleton {
  display: flex;
  flex-direction: column;
  gap: 20px;
  margin-top: 24px;
}

.segment-chart {
  margin-top: 18px;
}

.segment-chart-head {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  color: rgba(255, 255, 255, 0.45);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.05em;
  text-transform: uppercase;
}

.segment-bars {
  display: flex;
  align-items: flex-end;
  gap: clamp(8px, 2vw, 18px);
  height: 142px;
  margin-top: 10px;
  padding: 6px 2px 0;
}

.segment-bar-wrap {
  display: flex;
  flex: 1 1 0;
  flex-direction: column;
  align-items: center;
  justify-content: flex-end;
  gap: 5px;
  height: 100%;
  min-width: 0;
  cursor: default;
}

.segment-bar-value {
  color: rgba(255, 255, 255, 0.8);
  font-size: 11.5px;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.segment-bar {
  width: min(100%, 38px);
  min-height: 16px;
  border-radius: 8px 8px 4px 4px;
  background: linear-gradient(180deg, #ffbd52 0%, #f5a524 55%, #cf7c0c 100%);
  box-shadow: 0 6px 18px rgba(245, 165, 36, 0.25);
  transition: height 0.3s ease;
}

.segment-bar-wrap:hover .segment-bar {
  filter: brightness(1.12);
}

.segment-bar-label {
  overflow: hidden;
  max-width: 100%;
  color: rgba(255, 255, 255, 0.42);
  font-size: 10px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.consumption-empty {
  display: flex;
  flex: 1;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 32px 10px 16px;
  text-align: center;
}

.consumption-empty-icon {
  display: grid;
  place-items: center;
  width: 54px;
  height: 54px;
  margin-bottom: 12px;
  border-radius: 17px;
  background: rgba(245, 165, 36, 0.16);
  color: var(--accent);
}

.consumption-empty h3 {
  font-size: 19px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.consumption-empty p {
  max-width: 420px;
  margin-top: 6px;
  color: rgba(255, 255, 255, 0.55);
  font-size: 13px;
  line-height: 1.6;
}

.assumptions-card {
  display: flex;
  flex-direction: column;
}

.icon-box {
  display: grid;
  place-items: center;
  width: 40px;
  height: 40px;
  flex: 0 0 auto;
  border-radius: 12px;
  background: var(--accent-soft);
  color: var(--accent-deep);
}

.assumptions-list {
  display: flex;
  flex-direction: column;
  gap: 11px;
}

.assumptions-list li {
  display: flex;
  align-items: flex-start;
  gap: 10px;
}

.assumptions-list li > span {
  display: grid;
  place-items: center;
  width: 22px;
  height: 22px;
  flex: 0 0 auto;
  margin-top: 1px;
  border-radius: 7px;
  background: #f0ece4;
  color: var(--ink-2);
  font-size: 11px;
  font-weight: 800;
}

.assumptions-list p {
  color: var(--ink-2);
  font-size: 12.5px;
  line-height: 1.5;
}

.assumptions-reason {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px dashed var(--line);
  color: var(--muted);
  font-size: 12px;
  line-height: 1.5;
}

.assumptions-reason svg {
  flex: 0 0 auto;
  margin-top: 1px;
  color: var(--accent-deep);
}

/* History ------------------------------------------------------------- */

.fuel-list-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
  padding: 20px 22px 16px;
  border-bottom: 1px solid var(--line);
}

.fuel-skeleton {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 20px 22px;
}

.fuel-table {
  min-width: 860px;
}

.fuel-volume {
  font-weight: 700;
}

.fuel-cost {
  font-weight: 800;
}

.fuel-full-check {
  padding: 13px 14px;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: var(--surface-warm);
}

.fuel-full-check .checkbox-text,
.fuel-full-check .checkbox-hint {
  display: block;
}

@media (max-width: 1160px) {
  .fuel-top {
    grid-template-columns: minmax(0, 1fr);
  }

  .consumption-metrics {
    grid-template-columns: 1.4fr repeat(2, minmax(0, 1fr));
  }

  .consumption-mini:last-child {
    display: none;
  }
}

@media (max-width: 640px) {
  .consumption-card {
    padding: 20px 18px;
  }

  .consumption-metrics {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 16px 12px;
  }

  .consumption-main {
    grid-column: 1 / -1;
  }

  .consumption-mini {
    padding-left: 12px;
  }

  .consumption-mini:nth-child(2) {
    padding-left: 0;
    border-left: none;
  }

  .consumption-mini:last-child {
    display: flex;
  }

  .consumption-chip {
    display: none;
  }

  .segment-bars {
    gap: 6px;
    height: 124px;
  }

  .segment-bar-value {
    font-size: 10px;
  }
}
</style>
