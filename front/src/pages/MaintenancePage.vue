<script setup lang="ts">
import {
  CalendarDays,
  Check,
  CircleAlert,
  Gauge,
  Pencil,
  Plus,
  Trash2,
  Wrench,
} from '@lucide/vue'
import { computed, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { ApiError, api, getErrorMessage } from '@/api/client'
import CarRequiredState from '@/components/CarRequiredState.vue'
import OdometerWarningDialog from '@/components/OdometerWarningDialog.vue'
import ScheduleCard from '@/components/ScheduleCard.vue'
import StatusBadge from '@/components/StatusBadge.vue'
import UiModal from '@/components/UiModal.vue'
import { carDisplayName, useCarsStore } from '@/stores/cars'
import { useUiStore } from '@/stores/ui'
import type {
  ApiWarning,
  MaintenanceRecord,
  MaintenanceRule,
  ScheduleItem,
} from '@/types'
import {
  formatDate,
  formatInteger,
  formatKm,
  formatMoney,
  parseNumberInput,
  plural,
  todayISO,
} from '@/utils/format'

interface RuleFormState {
  title: string
  description: string
  interval_km: string
  interval_months: string
  baseline_date: string
  baseline_odometer_km: string
  is_active: boolean
}

interface RecordFormState {
  maintenance_rule_id: number | ''
  reading_date: string
  odometer_km: string
  title: string
  works: string
  note: string
  cost: string
}

const route = useRoute()
const router = useRouter()
const cars = useCarsStore()
const ui = useUiStore()

const car = computed(() => cars.selectedCar)
const schedule = ref<ScheduleItem[]>([])
const records = ref<MaintenanceRecord[]>([])
const rules = ref<MaintenanceRule[]>([])
const loading = ref(false)
const loadError = ref('')

const ruleModalOpen = ref(false)
const editingRule = ref<MaintenanceRule | null>(null)
const ruleSaving = ref(false)
const ruleError = ref('')
const ruleErrors = reactive<Record<string, string>>({})
const ruleForm = reactive<RuleFormState>(blankRuleForm())

const recordModalOpen = ref(false)
const editingRecord = ref<MaintenanceRecord | null>(null)
const recordSaving = ref(false)
const recordError = ref('')
const recordErrors = reactive<Record<string, string>>({})
const recordForm = reactive<RecordFormState>(blankRecordForm())

const warningOpen = ref(false)
const warningWarnings = ref<ApiWarning[]>([])

const deletingRuleId = ref<number | null>(null)
const deletingRecordId = ref<number | null>(null)

const isEditingRule = computed(() => editingRule.value !== null)
const isEditingRecord = computed(() => editingRecord.value !== null)
const ruleModalTitle = computed(() =>
  isEditingRule.value ? 'Редактировать регламент' : 'Новый регламент',
)
const recordModalTitle = computed(() =>
  isEditingRecord.value ? 'Редактировать запись ТО' : 'Добавить работу',
)

const scheduleByRule = computed(() => new Map(schedule.value.map((item) => [item.rule_id, item])))
const overdueCount = computed(() => schedule.value.filter((item) => item.status === 'overdue').length)
const dueCount = computed(() => schedule.value.filter((item) => item.status === 'due').length)
const soonCount = computed(() => schedule.value.filter((item) => item.status === 'soon').length)

const activeRuleOptions = computed(() => rules.value)

function blankRuleForm(): RuleFormState {
  return {
    title: '',
    description: '',
    interval_km: '10000',
    interval_months: '12',
    baseline_date: todayISO(),
    baseline_odometer_km: car.value?.current_odometer_km !== null && car.value?.current_odometer_km !== undefined
      ? String(car.value.current_odometer_km)
      : '',
    is_active: true,
  }
}

function blankRecordForm(): RecordFormState {
  return {
    maintenance_rule_id: '',
    reading_date: todayISO(),
    odometer_km: car.value?.current_odometer_km !== null && car.value?.current_odometer_km !== undefined
      ? String(car.value.current_odometer_km)
      : '',
    title: '',
    works: '',
    note: '',
    cost: '',
  }
}

function clearErrors(target: Record<string, string>): void {
  for (const key of Object.keys(target)) delete target[key]
}

async function loadData(): Promise<void> {
  const currentCar = car.value
  if (!currentCar) {
    schedule.value = []
    records.value = []
    rules.value = []
    loading.value = false
    return
  }
  const id = currentCar.id
  loading.value = true
  loadError.value = ''
  try {
    const [scheduleData, recordsData, rulesData] = await Promise.all([
      api.get<ScheduleItem[]>(`/cars/${id}/maintenance/schedule`),
      api.get<MaintenanceRecord[]>(`/cars/${id}/maintenance/records`),
      api.get<MaintenanceRule[]>(`/cars/${id}/maintenance/rules`),
    ])
    if (car.value?.id === id) {
      schedule.value = scheduleData
      records.value = recordsData
      rules.value = rulesData
      await openCompletionFromQuery()
    }
  } catch (error) {
    if (car.value?.id === id) loadError.value = getErrorMessage(error)
  } finally {
    if (car.value?.id === id) loading.value = false
  }
}

async function openCompletionFromQuery(): Promise<void> {
  const raw = route.query.completeRule
  if (!raw) return
  const ruleId = Number(Array.isArray(raw) ? raw[0] : raw)
  const item = schedule.value.find((entry) => entry.rule_id === ruleId)
  if (item) openComplete(item)
  await router.replace({ name: 'maintenance' })
}

watch(
  () => cars.selectedCarId,
  () => {
    ruleModalOpen.value = false
    recordModalOpen.value = false
    warningOpen.value = false
    void loadData()
  },
  { immediate: true },
)

function intervalKmsLabel(value: number): string {
  return `каждые ${formatInteger(value)} км`
}

function intervalMonthsLabel(value: number): string {
  if (value === 1) return 'каждый месяц'
  if (value === 12) return 'каждый год'
  return `каждые ${value} ${plural(value, 'месяц', 'месяца', 'месяцев')}`
}

/* Rules --------------------------------------------------------------- */

function openCreateRule(): void {
  editingRule.value = null
  Object.assign(ruleForm, blankRuleForm())
  clearErrors(ruleErrors)
  ruleError.value = ''
  ruleModalOpen.value = true
}

function openEditRule(rule: MaintenanceRule): void {
  editingRule.value = rule
  Object.assign(ruleForm, {
    title: rule.title,
    description: rule.description ?? '',
    interval_km: rule.interval_km !== null ? String(rule.interval_km) : '',
    interval_months: rule.interval_months !== null ? String(rule.interval_months) : '',
    baseline_date: rule.baseline_date,
    baseline_odometer_km: String(rule.baseline_odometer_km),
    is_active: rule.is_active,
  })
  clearErrors(ruleErrors)
  ruleError.value = ''
  ruleModalOpen.value = true
}

function validateRule(): boolean {
  clearErrors(ruleErrors)
  ruleError.value = ''
  if (!ruleForm.title.trim()) ruleErrors.title = 'Укажите название работы'
  const km = parseNumberInput(ruleForm.interval_km)
  const months = parseNumberInput(ruleForm.interval_months)
  if (km === null && months === null) {
    ruleErrors.interval_km = 'Укажите хотя бы один интервал: по пробегу или по времени'
  }
  if (ruleForm.interval_km.trim() !== '' && (km === null || !Number.isInteger(km) || km < 1 || km > 1_000_000)) {
    ruleErrors.interval_km = 'Целое число от 1 до 1 000 000 км'
  }
  if (ruleForm.interval_months.trim() !== '' && (months === null || !Number.isInteger(months) || months < 1 || months > 240)) {
    ruleErrors.interval_months = 'Целое число от 1 до 240 месяцев'
  }
  if (!ruleForm.baseline_date) ruleErrors.baseline_date = 'Укажите дату отсчёта'
  else if (ruleForm.baseline_date > todayISO()) ruleErrors.baseline_date = 'Дата не может быть в будущем'
  const baseOdo = Number(ruleForm.baseline_odometer_km)
  const currentOdo = car.value?.current_odometer_km ?? 0
  if (
    ruleForm.baseline_odometer_km.trim() === '' ||
    !Number.isInteger(baseOdo) ||
    baseOdo < 0 ||
    baseOdo > 3_000_000
  ) {
    ruleErrors.baseline_odometer_km = 'Введите целое число от 0 до 3 000 000'
  } else if (baseOdo > currentOdo) {
    ruleErrors.baseline_odometer_km = `Не больше текущего пробега (${formatKm(currentOdo)})`
  }
  return Object.keys(ruleErrors).length === 0
}

async function submitRule(): Promise<void> {
  if (!validateRule()) return
  ruleSaving.value = true
  ruleError.value = ''
  const payload = {
    title: ruleForm.title.trim(),
    description: ruleForm.description.trim() || null,
    interval_km: parseNumberInput(ruleForm.interval_km),
    interval_months: parseNumberInput(ruleForm.interval_months),
    baseline_date: ruleForm.baseline_date,
    baseline_odometer_km: Number(ruleForm.baseline_odometer_km),
    is_active: ruleForm.is_active,
  }
  try {
    if (editingRule.value) {
      await api.patch<MaintenanceRule>(`/maintenance/rules/${editingRule.value.id}`, payload)
      ui.success('Регламент обновлён', 'График ближайших работ пересчитан.')
    } else {
      await api.post<MaintenanceRule>(`/cars/${car.value?.id}/maintenance/rules`, payload)
      ui.success('Регламент создан', 'Он сразу появился в списке ближайших работ.')
    }
    ruleModalOpen.value = false
    await loadData()
  } catch (error) {
    if (error instanceof ApiError) {
      ruleError.value = error.message
      Object.assign(ruleErrors, error.fieldErrors)
    } else {
      ruleError.value = getErrorMessage(error)
    }
  } finally {
    ruleSaving.value = false
  }
}

async function removeRule(rule: MaintenanceRule): Promise<void> {
  const confirmed = await ui.askConfirm({
    title: `Удалить регламент «${rule.title}»?`,
    message:
      'Регламент исчезнет из ближайших работ. Записи журнала ТО сохранятся, но перестанут быть привязанными к нему. Это действие нельзя отменить.',
    confirmLabel: 'Удалить регламент',
    danger: true,
  })
  if (!confirmed) return
  deletingRuleId.value = rule.id
  try {
    await api.delete(`/maintenance/rules/${rule.id}`)
    ui.success('Регламент удалён')
    await loadData()
  } catch (error) {
    ui.error('Не удалось удалить регламент', getErrorMessage(error))
  } finally {
    deletingRuleId.value = null
  }
}

/* Records ------------------------------------------------------------- */

function openCreateRecord(): void {
  editingRecord.value = null
  Object.assign(recordForm, blankRecordForm())
  clearErrors(recordErrors)
  recordError.value = ''
  recordModalOpen.value = true
}

function openComplete(item: ScheduleItem): void {
  editingRecord.value = null
  Object.assign(recordForm, {
    maintenance_rule_id: item.rule_id,
    reading_date: todayISO(),
    odometer_km: String(item.current_odometer_km),
    title: item.title,
    works: '',
    note: '',
    cost: '',
  })
  clearErrors(recordErrors)
  recordError.value = ''
  recordModalOpen.value = true
}

function openEditRecord(record: MaintenanceRecord): void {
  editingRecord.value = record
  Object.assign(recordForm, {
    maintenance_rule_id: record.maintenance_rule_id ?? '',
    reading_date: record.reading_date,
    odometer_km: String(record.odometer_km),
    title: record.title,
    works: record.works,
    note: record.note ?? '',
    cost: record.cost !== null ? String(record.cost) : '',
  })
  clearErrors(recordErrors)
  recordError.value = ''
  recordModalOpen.value = true
}

function validateRecord(): boolean {
  clearErrors(recordErrors)
  recordError.value = ''
  if (!recordForm.reading_date) recordErrors.reading_date = 'Укажите дату'
  else if (recordForm.reading_date > todayISO()) recordErrors.reading_date = 'Дата не может быть в будущем'
  const odo = Number(recordForm.odometer_km)
  if (
    recordForm.odometer_km.trim() === '' ||
    !Number.isInteger(odo) ||
    odo < 0 ||
    odo > 3_000_000
  ) {
    recordErrors.odometer_km = 'Введите целое число от 0 до 3 000 000'
  }
  if (!recordForm.title.trim()) recordErrors.title = 'Укажите название работы'
  if (!recordForm.works.trim()) recordErrors.works = 'Опишите выполненные работы'
  if (recordForm.cost.trim() !== '') {
    const cost = parseNumberInput(recordForm.cost)
    if (cost === null || cost <= 0 || cost > 9_999_999_999) {
      recordErrors.cost = 'Введите сумму больше нуля или оставьте поле пустым'
    } else if (!/^\d+([.,]\d{1,2})?$/.test(recordForm.cost.trim())) {
      recordErrors.cost = 'Не более двух знаков после запятой'
    }
  }
  return Object.keys(recordErrors).length === 0
}

function buildRecordPayload(acknowledge: boolean): Record<string, unknown> {
  return {
    reading_date: recordForm.reading_date,
    odometer_km: Number(recordForm.odometer_km),
    title: recordForm.title.trim(),
    works: recordForm.works.trim(),
    note: recordForm.note.trim() || null,
    maintenance_rule_id:
      recordForm.maintenance_rule_id === '' ? null : Number(recordForm.maintenance_rule_id),
    cost: parseNumberInput(recordForm.cost),
    acknowledge_warnings: acknowledge,
  }
}

async function submitRecord(acknowledge = false): Promise<void> {
  if (!validateRecord()) return
  recordSaving.value = true
  recordError.value = ''
  try {
    if (editingRecord.value) {
      await api.patch<MaintenanceRecord>(
        `/maintenance/records/${editingRecord.value.id}`,
        buildRecordPayload(acknowledge),
      )
    } else {
      await api.post<MaintenanceRecord>(
        `/cars/${car.value?.id}/maintenance/records`,
        buildRecordPayload(acknowledge),
      )
    }
    recordModalOpen.value = false
    warningOpen.value = false
    ui.success(
      editingRecord.value ? 'Запись обновлена' : 'Работа добавлена',
      'Журнал ТО, расходы и график регламентов обновлены.',
    )
    await Promise.all([loadData(), cars.refreshCars()])
  } catch (error) {
    if (error instanceof ApiError && error.code === 'odometer_confirmation_required' && !acknowledge) {
      warningWarnings.value = error.warnings
      warningOpen.value = true
    } else if (error instanceof ApiError) {
      recordError.value = error.message
      Object.assign(recordErrors, error.fieldErrors)
      warningOpen.value = false
    } else {
      recordError.value = getErrorMessage(error)
      warningOpen.value = false
    }
  } finally {
    recordSaving.value = false
  }
}

async function confirmWarning(): Promise<void> {
  if (recordModalOpen.value) await submitRecord(true)
  else warningOpen.value = false
}

async function removeRecord(record: MaintenanceRecord): Promise<void> {
  const confirmed = await ui.askConfirm({
    title: 'Удалить запись ТО?',
    message: `«${record.title}» от ${formatDate(record.reading_date)} будет удалена вместе со связанным расходом и показанием одометра. Если запись сдвигала регламент, срок вернётся к предыдущему выполнению.`,
    confirmLabel: 'Удалить запись',
    danger: true,
  })
  if (!confirmed) return
  deletingRecordId.value = record.id
  try {
    await api.delete(`/maintenance/records/${record.id}`)
    ui.success('Запись удалена', 'График ТО и расходы пересчитаны.')
    await Promise.all([loadData(), cars.refreshCars()])
  } catch (error) {
    ui.error('Не удалось удалить запись', getErrorMessage(error))
  } finally {
    deletingRecordId.value = null
  }
}
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <span class="eyebrow"><Wrench :size="13" /> Обслуживание</span>
        <h1 class="page-title">ТО и регламенты</h1>
        <p class="page-subtitle">
          Следующая работа наступает по тому ограничению, которое сработает раньше — по пробегу или
          по календарю. Отмечайте выполненные работы, и сроки пересчитаются сами.
        </p>
      </div>
      <div v-if="car" class="page-head-actions">
        <button type="button" class="btn btn-secondary" @click="openCreateRecord">
          <Plus :size="17" />
          Добавить работу
        </button>
        <button type="button" class="btn btn-primary" @click="openCreateRule">
          <Plus :size="18" />
          Новый регламент
        </button>
      </div>
    </header>

    <CarRequiredState
      v-if="!car"
      title="Выберите автомобиль для обслуживания"
      text="Регламенты и журнал ТО ведутся для конкретной машины. Выберите автомобиль в списке или добавьте его в гараже."
    />

    <template v-else>
      <div v-if="loadError" class="form-error" role="alert">
        <CircleAlert :size="17" />
        <span>{{ loadError }}</span>
        <button type="button" class="btn btn-secondary btn-sm" @click="loadData">Повторить</button>
      </div>

      <!-- Upcoming schedule -------------------------------------------- -->
      <section class="schedule-section">
        <div class="section-head">
          <div>
            <h2 class="section-title">Ближайшие работы</h2>
            <p class="section-subtitle">
              {{ carDisplayName(car) }} · пробег {{ formatKm(car.current_odometer_km) }} ·
              раннее ограничение подсвечено как «раньше»
            </p>
          </div>
          <div v-if="schedule.length" class="schedule-summary">
            <span v-if="overdueCount" class="badge badge-overdue">Просрочено: {{ overdueCount }}</span>
            <span v-if="dueCount" class="badge badge-due">Пора: {{ dueCount }}</span>
            <span v-if="soonCount" class="badge badge-soon">Скоро: {{ soonCount }}</span>
            <span class="badge badge-ok">В норме: {{ schedule.length - overdueCount - dueCount - soonCount }}</span>
          </div>
        </div>

        <div v-if="loading && schedule.length === 0" class="schedule-grid">
          <div v-for="n in 2" :key="n" class="skeleton" style="height: 250px; border-radius: 16px" />
        </div>

        <div v-else-if="schedule.length === 0" class="card schedule-empty">
          <span class="empty-icon"><Wrench :size="27" /></span>
          <h3 class="empty-title">Регламенты не настроены</h3>
          <p class="empty-text">
            Создайте первое правило: например, «Замена масла» каждые 10 000 км или раз в 12 месяцев.
            Укажите, когда и на каком пробеге работа выполнялась в последний раз — дальше система
            посчитает срок сама.
          </p>
          <button type="button" class="btn btn-primary" @click="openCreateRule">
            <Plus :size="17" /> Создать первый регламент
          </button>
        </div>

        <div v-else class="schedule-grid">
          <ScheduleCard
            v-for="item in schedule"
            :key="item.rule_id"
            :item="item"
            action-label="Выполнено"
            @complete="openComplete"
          />
        </div>
      </section>

      <!-- Rules list --------------------------------------------------- -->
      <section class="card flush">
        <div class="section-head section-head-pad">
          <div>
            <h2 class="card-title">Регламенты</h2>
            <p class="card-subtitle">
              {{ formatInteger(rules.length) }} {{ plural(rules.length, 'правило', 'правила', 'правил') }} ·
              активные участвуют в расчёте ближайших работ
            </p>
          </div>
          <button type="button" class="btn btn-secondary btn-sm" @click="openCreateRule">
            <Plus :size="15" /> Добавить регламент
          </button>
        </div>

        <div v-if="rules.length === 0" class="rules-empty">
          Пока нет ни одного регламента. Добавьте замену масла, фильтров, тормозных колодок или
          другую периодическую работу.
        </div>

        <ul v-else class="rules-list">
          <li v-for="rule in rules" :key="rule.id" class="rule-row">
            <div class="rule-main">
              <div class="row wrap rule-title-row">
                <h3 class="rule-title">{{ rule.title }}</h3>
                <StatusBadge v-if="rule.is_active && scheduleByRule.get(rule.id)" :status="scheduleByRule.get(rule.id)!.status" />
                <span v-else-if="!rule.is_active" class="badge">На паузе</span>
              </div>
              <p v-if="rule.description" class="rule-desc">{{ rule.description }}</p>
              <div class="row wrap rule-meta">
                <span v-if="rule.interval_km !== null" class="chip"><Gauge :size="13" /> {{ intervalKmsLabel(rule.interval_km) }}</span>
                <span v-if="rule.interval_months !== null" class="chip"><CalendarDays :size="13" /> {{ intervalMonthsLabel(rule.interval_months) }}</span>
                <span class="rule-baseline">Отсчёт: {{ formatDate(rule.baseline_date) }} · {{ formatKm(rule.baseline_odometer_km) }}</span>
              </div>
            </div>
            <div class="rule-actions">
              <button
                v-if="rule.is_active && scheduleByRule.get(rule.id)"
                type="button"
                class="btn btn-sm btn-secondary"
                @click="openComplete(scheduleByRule.get(rule.id)!)"
              >
                <Check :size="15" /> Выполнено
              </button>
              <button type="button" class="icon-btn" title="Редактировать регламент" aria-label="Редактировать регламент" @click="openEditRule(rule)">
                <Pencil :size="16" />
              </button>
              <button
                type="button"
                class="icon-btn is-danger"
                title="Удалить регламент"
                aria-label="Удалить регламент"
                :disabled="deletingRuleId === rule.id"
                @click="removeRule(rule)"
              >
                <Trash2 :size="16" />
              </button>
            </div>
          </li>
        </ul>
      </section>

      <!-- Records journal --------------------------------------------- -->
      <section class="card flush">
        <div class="section-head section-head-pad">
          <div>
            <h2 class="card-title">Журнал обслуживания</h2>
            <p class="card-subtitle">
              {{ formatInteger(records.length) }}
              {{ plural(records.length, 'выполненная работа', 'выполненные работы', 'выполненных работ') }} ·
              каждая запись создаёт показание одометра
            </p>
          </div>
          <button type="button" class="btn btn-secondary btn-sm" @click="openCreateRecord">
            <Plus :size="15" /> Добавить работу
          </button>
        </div>

        <div v-if="loading && records.length === 0" class="records-skeleton">
          <div v-for="n in 4" :key="n" class="skeleton" style="height: 46px" />
        </div>

        <div v-else-if="records.length === 0" class="empty-state">
          <span class="empty-icon"><Wrench :size="27" /></span>
          <h3 class="empty-title">Журнал обслуживания пуст</h3>
          <p class="empty-text">
            Добавьте выполненную работу: замену масла, шин, тормозных колодок или плановое ТО.
            Укажите пробег, дату и стоимость — запись появится в журнале и в расходах.
          </p>
          <button type="button" class="btn btn-primary" @click="openCreateRecord">
            <Plus :size="17" /> Добавить первую работу
          </button>
        </div>

        <div v-else class="table-wrap">
          <table class="data-table records-table">
            <thead>
              <tr>
                <th>Дата</th>
                <th class="num">Пробег</th>
                <th>Работа</th>
                <th>Регламент</th>
                <th class="num">Стоимость</th>
                <th aria-label="Действия" />
              </tr>
            </thead>
            <tbody>
              <tr v-for="record in records" :key="record.id">
                <td><span class="cell-main tabular">{{ formatDate(record.reading_date) }}</span></td>
                <td class="num">{{ formatKm(record.odometer_km) }}</td>
                <td>
                  <div class="cell-main">{{ record.title }}</div>
                  <div class="cell-sub record-works" :title="record.works">{{ record.works }}</div>
                  <div v-if="record.note" class="cell-sub">Заметка: {{ record.note }}</div>
                </td>
                <td>
                  <span v-if="record.rule_title" class="badge badge-blue">{{ record.rule_title }}</span>
                  <span v-else class="badge">Разовая</span>
                </td>
                <td class="num">
                  <span v-if="record.cost !== null" class="record-cost">{{ formatMoney(record.cost) }}</span>
                  <span v-else class="muted">—</span>
                </td>
                <td>
                  <div class="cell-actions">
                    <button type="button" class="icon-btn" title="Редактировать запись" aria-label="Редактировать запись ТО" @click="openEditRecord(record)">
                      <Pencil :size="16" />
                    </button>
                    <button
                      type="button"
                      class="icon-btn is-danger"
                      title="Удалить запись"
                      aria-label="Удалить запись ТО"
                      :disabled="deletingRecordId === record.id"
                      @click="removeRecord(record)"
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

      <div class="notice">
        <CircleAlert :size="17" />
        <span>
          <strong>Как считается срок.</strong> Точка отсчёта — последнее выполнение из журнала или
          базовая отметка регламента. «Скоро» наступает за 30 дней или 1 000 км до предела, а если
          превышен хотя бы один предел — работа считается просроченной. Прогноз по пробегу — оценка
          по среднему темпу за 90 дней, а не точная дата.
        </span>
      </div>
    </template>

    <!-- Rule modal -->
    <UiModal
      v-model="ruleModalOpen"
      :title="ruleModalTitle"
      subtitle="Укажите интервал по пробегу, по времени или оба — срок сработает по более раннему ограничению."
      :close-on-backdrop="!ruleSaving"
    >
      <form id="rule-form" class="stack" novalidate @submit.prevent="submitRule">
        <div v-if="ruleError" class="form-error" role="alert">
          <CircleAlert :size="17" />
          <span>{{ ruleError }}</span>
        </div>

        <div class="field">
          <label class="field-label" for="rule-title">Название работы <span class="req">*</span></label>
          <input id="rule-title" v-model="ruleForm.title" class="input" :class="{ 'has-error': ruleErrors.title }" placeholder="Например, замена масла в двигателе" maxlength="160" />
          <span v-if="ruleErrors.title" class="field-error">{{ ruleErrors.title }}</span>
        </div>

        <div class="field">
          <label class="field-label" for="rule-description">Описание</label>
          <textarea id="rule-description" v-model="ruleForm.description" class="textarea" placeholder="Что входит в работу, какие материалы использовать" maxlength="1000" />
        </div>

        <div class="form-grid">
          <div class="field">
            <label class="field-label" for="rule-km">Интервал по пробегу</label>
            <div class="input-affix">
              <input id="rule-km" v-model="ruleForm.interval_km" class="input" :class="{ 'has-error': ruleErrors.interval_km }" inputmode="numeric" placeholder="Например, 10000" />
              <span class="input-affix-suffix">км</span>
            </div>
            <span v-if="ruleErrors.interval_km" class="field-error">{{ ruleErrors.interval_km }}</span>
            <span v-else class="field-hint">Оставьте пустым, если срок только по времени</span>
          </div>
          <div class="field">
            <label class="field-label" for="rule-months">Интервал по времени</label>
            <div class="input-affix">
              <input id="rule-months" v-model="ruleForm.interval_months" class="input" :class="{ 'has-error': ruleErrors.interval_months }" inputmode="numeric" placeholder="Например, 12" />
              <span class="input-affix-suffix">мес.</span>
            </div>
            <span v-if="ruleErrors.interval_months" class="field-error">{{ ruleErrors.interval_months }}</span>
            <span v-else class="field-hint">Оставьте пустым, если срок только по пробегу</span>
          </div>
        </div>

        <div class="rule-baseline-box">
          <div class="rule-baseline-head">
            <strong>Отсчёт срока</strong>
            <span>Последнее выполнение или стартовая точка. Позже его заменит ближайшая запись ТО, связанная с регламентом.</span>
          </div>
          <div class="form-grid">
            <div class="field">
              <label class="field-label" for="rule-base-date">Дата <span class="req">*</span></label>
              <input id="rule-base-date" v-model="ruleForm.baseline_date" class="input" :class="{ 'has-error': ruleErrors.baseline_date }" type="date" :max="todayISO()" />
              <span v-if="ruleErrors.baseline_date" class="field-error">{{ ruleErrors.baseline_date }}</span>
            </div>
            <div class="field">
              <label class="field-label" for="rule-base-odo">Пробег <span class="req">*</span></label>
              <div class="input-affix">
                <input id="rule-base-odo" v-model="ruleForm.baseline_odometer_km" class="input" :class="{ 'has-error': ruleErrors.baseline_odometer_km }" inputmode="numeric" />
                <span class="input-affix-suffix">км</span>
              </div>
              <span v-if="ruleErrors.baseline_odometer_km" class="field-error">{{ ruleErrors.baseline_odometer_km }}</span>
              <span v-else class="field-hint">Текущий пробег: {{ formatKm(car?.current_odometer_km) }}</span>
            </div>
          </div>
        </div>

        <label class="checkbox-row">
          <input v-model="ruleForm.is_active" type="checkbox" />
          <span>
            <span class="checkbox-text">Регламент активен</span>
            <span class="checkbox-hint">Снимите галочку, чтобы временно скрыть правило из ближайших работ</span>
          </span>
        </label>
      </form>
      <template #footer>
        <button type="button" class="btn btn-secondary" :disabled="ruleSaving" @click="ruleModalOpen = false">Отмена</button>
        <button type="submit" form="rule-form" class="btn btn-primary" :disabled="ruleSaving">
          {{ ruleSaving ? 'Сохраняем…' : isEditingRule ? 'Сохранить изменения' : 'Создать регламент' }}
        </button>
      </template>
    </UiModal>

    <!-- Record modal -->
    <UiModal
      v-model="recordModalOpen"
      :title="recordModalTitle"
      :subtitle="car ? `${carDisplayName(car)} · текущий пробег ${formatKm(car.current_odometer_km)}` : ''"
      size="lg"
      :close-on-backdrop="!recordSaving"
    >
      <form id="record-form" class="stack" novalidate @submit.prevent="submitRecord(false)">
        <div v-if="recordError" class="form-error" role="alert">
          <CircleAlert :size="17" />
          <span>{{ recordError }}</span>
        </div>

        <div class="form-grid">
          <div class="field">
            <label class="field-label" for="record-date">Дата выполнения <span class="req">*</span></label>
            <input id="record-date" v-model="recordForm.reading_date" class="input" :class="{ 'has-error': recordErrors.reading_date }" type="date" :max="todayISO()" />
            <span v-if="recordErrors.reading_date" class="field-error">{{ recordErrors.reading_date }}</span>
          </div>
          <div class="field">
            <label class="field-label" for="record-odo">Пробег <span class="req">*</span></label>
            <div class="input-affix">
              <input id="record-odo" v-model="recordForm.odometer_km" class="input" :class="{ 'has-error': recordErrors.odometer_km }" inputmode="numeric" />
              <span class="input-affix-suffix">км</span>
            </div>
            <span v-if="recordErrors.odometer_km" class="field-error">{{ recordErrors.odometer_km }}</span>
          </div>
          <div class="field">
            <label class="field-label" for="record-rule">Регламент</label>
            <select id="record-rule" v-model="recordForm.maintenance_rule_id" class="select">
              <option value="">Разовая работа, без регламента</option>
              <option v-for="rule in activeRuleOptions" :key="rule.id" :value="rule.id">
                {{ rule.title }}{{ rule.is_active ? '' : ' (на паузе)' }}
              </option>
            </select>
            <span class="field-hint">Если выбран регламент, срок следующей работы пересчитается от этой записи</span>
          </div>
          <div class="field">
            <label class="field-label" for="record-cost">Стоимость</label>
            <div class="input-affix">
              <input id="record-cost" v-model="recordForm.cost" class="input" :class="{ 'has-error': recordErrors.cost }" inputmode="decimal" placeholder="Необязательно" />
              <span class="input-affix-suffix">₽</span>
            </div>
            <span v-if="recordErrors.cost" class="field-error">{{ recordErrors.cost }}</span>
            <span v-else class="field-hint">Если указать сумму, создастся расход в категории «ТО»</span>
          </div>
          <div class="field span-2">
            <label class="field-label" for="record-title">Название работы <span class="req">*</span></label>
            <input id="record-title" v-model="recordForm.title" class="input" :class="{ 'has-error': recordErrors.title }" placeholder="Например, замена масла в двигателе" maxlength="160" />
            <span v-if="recordErrors.title" class="field-error">{{ recordErrors.title }}</span>
          </div>
          <div class="field span-2">
            <label class="field-label" for="record-works">Выполненные работы <span class="req">*</span></label>
            <textarea id="record-works" v-model="recordForm.works" class="textarea" :class="{ 'has-error': recordErrors.works }" placeholder="Масло 5W-30 — 4,5 л, масляный фильтр, проверка уровней…" maxlength="4000" />
            <span v-if="recordErrors.works" class="field-error">{{ recordErrors.works }}</span>
          </div>
          <div class="field span-2">
            <label class="field-label" for="record-note">Заметка</label>
            <input id="record-note" v-model="recordForm.note" class="input" placeholder="Например, сделано у официального дилера" maxlength="1000" />
          </div>
        </div>

        <div class="notice">
          <CircleAlert :size="16" />
          <span>
            Запись создаёт показание в журнале пробега и проверяется по тем же правилам: пробег не
            может уменьшаться, а подозрительный скачок потребует подтверждения. При изменении пробега
            или даты показание скорректируется с записью в аудит.
          </span>
        </div>
      </form>
      <template #footer>
        <button type="button" class="btn btn-secondary" :disabled="recordSaving" @click="recordModalOpen = false">Отмена</button>
        <button type="submit" form="record-form" class="btn btn-primary" :disabled="recordSaving">
          {{ recordSaving ? 'Сохраняем…' : isEditingRecord ? 'Сохранить изменения' : 'Добавить работу' }}
        </button>
      </template>
    </UiModal>

    <OdometerWarningDialog v-model="warningOpen" :warnings="warningWarnings" :loading="recordSaving" @confirm="confirmWarning" />
  </div>
</template>

<style scoped>
.section-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
  margin-bottom: 16px;
}

.section-head-pad {
  padding: 20px 22px 16px;
  margin-bottom: 0;
  border-bottom: 1px solid var(--line);
}

.section-title {
  font-size: 21px;
  font-weight: 800;
  letter-spacing: -0.025em;
}

.section-subtitle {
  margin-top: 4px;
  color: var(--muted);
  font-size: 12.5px;
  line-height: 1.45;
}

.schedule-summary {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.schedule-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  align-items: start;
}

.schedule-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 36px 24px;
  text-align: center;
}

.schedule-empty .empty-text {
  margin-bottom: 18px;
}

/* Rules list ---------------------------------------------------------- */

.rules-empty {
  padding: 22px;
  color: var(--muted);
  font-size: 13.5px;
  line-height: 1.55;
}

.rule-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  padding: 18px 22px;
  border-bottom: 1px solid var(--line);
}

.rule-row:last-child {
  border-bottom: none;
}

.rule-main {
  min-width: 0;
}

.rule-title-row {
  gap: 8px;
}

.rule-title {
  font-size: 15px;
  font-weight: 800;
  letter-spacing: -0.01em;
  line-height: 1.35;
}

.rule-desc {
  margin-top: 4px;
  color: var(--muted);
  font-size: 12.5px;
  line-height: 1.5;
}

.rule-meta {
  gap: 7px;
  margin-top: 10px;
}

.rule-meta .chip {
  padding: 4px 9px;
  font-size: 11.5px;
}

.rule-baseline {
  color: var(--muted);
  font-size: 11.5px;
  font-weight: 600;
}

.rule-actions {
  display: flex;
  align-items: center;
  gap: 4px;
  flex: 0 0 auto;
}

/* Records ------------------------------------------------------------- */

.records-skeleton {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 20px 22px;
}

.records-table {
  min-width: 820px;
}

.record-works {
  max-width: 360px;
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

.record-cost {
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.rule-baseline-box {
  padding: 14px 16px;
  border: 1px solid var(--line);
  border-radius: 16px;
  background: var(--surface);
}

.rule-baseline-head {
  margin-bottom: 12px;
}

.rule-baseline-head strong {
  display: block;
  font-size: 13.5px;
  font-weight: 800;
}

.rule-baseline-head span {
  display: block;
  margin-top: 3px;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.5;
}

@media (max-width: 1000px) {
  .schedule-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 700px) {
  .rule-row {
    flex-direction: column;
    align-items: flex-start;
    gap: 12px;
    padding: 16px;
  }

  .rule-actions {
    width: 100%;
    flex-wrap: wrap;
  }

  .rule-actions .btn {
    flex: 1 1 auto;
  }

  .section-head-pad {
    padding: 16px;
  }
}
</style>
