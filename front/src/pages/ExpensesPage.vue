<script setup lang="ts">
import {
  CircleAlert,
  Lock,
  Pencil,
  Plus,
  Receipt,
  RotateCcw,
  Trash2,
  Wallet,
} from '@lucide/vue'
import { computed, reactive, ref, watch } from 'vue'

import { ApiError, api, getErrorMessage } from '@/api/client'
import CarRequiredState from '@/components/CarRequiredState.vue'
import UiModal from '@/components/UiModal.vue'
import { carDisplayName, useCarsStore } from '@/stores/cars'
import { useUiStore } from '@/stores/ui'
import type { Expense, ExpenseCategory } from '@/types'
import {
  formatDate,
  formatInteger,
  formatMoney,
  parseNumberInput,
  todayISO,
} from '@/utils/format'
import { EXPENSE_CATEGORIES, MANUAL_CATEGORIES, categoryMeta } from '@/utils/labels'

interface ExpenseFormState {
  car_id: number | null
  expense_date: string
  category: ExpenseCategory
  amount: string
  note: string
}

const cars = useCarsStore()
const ui = useUiStore()

const entries = ref<Expense[]>([])
const loading = ref(false)
const loadError = ref('')

const filters = reactive({
  category: '' as '' | ExpenseCategory,
  from_date: '',
  to_date: '',
})

const modalOpen = ref(false)
const editing = ref<Expense | null>(null)
const saving = ref(false)
const formError = ref('')
const errors = reactive<Record<string, string>>({})
const form = reactive<ExpenseFormState>({
  car_id: null,
  expense_date: todayISO(),
  category: 'repair',
  amount: '',
  note: '',
})
const deletingId = ref<number | null>(null)

const isEditing = computed(() => editing.value !== null)
const modalTitle = computed(() => (isEditing.value ? 'Редактировать расход' : 'Новый расход'))
const showCarColumn = computed(() => cars.selectedCarId === null && cars.carCount > 1)
const hasActiveFilters = computed(
  () => Boolean(filters.category || filters.from_date || filters.to_date),
)

const filteredTotal = computed(() => entries.value.reduce((sum, item) => sum + item.amount, 0))
const manualCount = computed(() => entries.value.filter((item) => item.source_type === 'manual').length)
const autoCount = computed(() => entries.value.length - manualCount.value)
const topCategory = computed(() => {
  const totals = new Map<ExpenseCategory, number>()
  for (const entry of entries.value) {
    totals.set(entry.category, (totals.get(entry.category) ?? 0) + entry.amount)
  }
  let best: { category: ExpenseCategory; amount: number } | null = null
  for (const [category, amount] of totals) {
    if (!best || amount > best.amount) best = { category, amount }
  }
  return best
})

function clearErrors(): void {
  formError.value = ''
  for (const key of Object.keys(errors)) delete errors[key]
}

function formatNumberForInput(value: number): string {
  return Number.isInteger(value) ? String(value) : String(value)
}

async function loadExpenses(): Promise<void> {
  loading.value = true
  loadError.value = ''
  try {
    entries.value = await api.get<Expense[]>('/expenses', {
      car_id: cars.selectedCarId ?? undefined,
      category: filters.category || undefined,
      from_date: filters.from_date || undefined,
      to_date: filters.to_date || undefined,
    })
  } catch (error) {
    loadError.value = getErrorMessage(error)
  } finally {
    loading.value = false
  }
}

watch(
  () => cars.selectedCarId,
  () => {
    if (!cars.hasCars) {
      entries.value = []
      return
    }
    void loadExpenses()
  },
  { immediate: true },
)

function resetFilters(): void {
  filters.category = ''
  filters.from_date = ''
  filters.to_date = ''
  void loadExpenses()
}

function openCreate(): void {
  editing.value = null
  Object.assign(form, {
    car_id: cars.selectedCarId ?? cars.cars[0]?.id ?? null,
    expense_date: todayISO(),
    category: 'repair' as ExpenseCategory,
    amount: '',
    note: '',
  })
  clearErrors()
  modalOpen.value = true
}

function openEdit(entry: Expense): void {
  if (!entry.is_editable) return
  editing.value = entry
  Object.assign(form, {
    car_id: entry.car_id,
    expense_date: entry.expense_date,
    category: entry.category,
    amount: formatNumberForInput(entry.amount),
    note: entry.note ?? '',
  })
  clearErrors()
  modalOpen.value = true
}

function validate(): boolean {
  clearErrors()
  if (!isEditing.value && !form.car_id) errors.car_id = 'Выберите автомобиль'
  if (!form.expense_date) errors.expense_date = 'Укажите дату'
  else if (form.expense_date > todayISO()) errors.expense_date = 'Дата не может быть в будущем'
  if (!MANUAL_CATEGORIES.some((item) => item.value === form.category)) {
    errors.category = 'Выберите категорию из списка'
  }
  const amount = parseNumberInput(form.amount)
  if (amount === null || amount <= 0 || amount > 9_999_999_999) {
    errors.amount = 'Введите сумму больше нуля'
  } else if (!/^\d+([.,]\d{1,2})?$/.test(form.amount.trim())) {
    errors.amount = 'Не более двух знаков после запятой'
  }
  return Object.keys(errors).length === 0
}

async function submit(): Promise<void> {
  if (!validate()) return
  saving.value = true
  formError.value = ''
  const payload = {
    expense_date: form.expense_date,
    category: form.category,
    amount: parseNumberInput(form.amount),
    note: form.note.trim() || null,
  }
  try {
    if (editing.value) {
      await api.patch<Expense>(`/expenses/${editing.value.id}`, payload)
      ui.success('Расход обновлён')
    } else {
      await api.post<Expense>('/expenses', { ...payload, car_id: form.car_id })
      ui.success('Расход добавлен', 'Сумма появится в сводке и графиках.')
    }
    modalOpen.value = false
    await loadExpenses()
  } catch (error) {
    if (error instanceof ApiError) {
      formError.value = error.message
      Object.assign(errors, error.fieldErrors)
    } else {
      formError.value = getErrorMessage(error)
    }
  } finally {
    saving.value = false
  }
}

async function removeExpense(entry: Expense): Promise<void> {
  const confirmed = await ui.askConfirm({
    title: 'Удалить расход?',
    message: `Расход «${categoryMeta(entry.category).label}» на ${formatMoney(entry.amount)} от ${formatDate(entry.expense_date)} будет удалён из истории.`,
    confirmLabel: 'Удалить расход',
    danger: true,
  })
  if (!confirmed) return
  deletingId.value = entry.id
  try {
    await api.delete(`/expenses/${entry.id}`)
    ui.success('Расход удалён')
    await loadExpenses()
  } catch (error) {
    ui.error('Не удалось удалить расход', getErrorMessage(error))
  } finally {
    deletingId.value = null
  }
}

function sourceLabel(entry: Expense): string {
  if (entry.source_type === 'fuel') return 'Из заправки'
  if (entry.source_type === 'maintenance') return 'Из ТО'
  return 'Вручную'
}

function carName(carId: number): string {
  const found = cars.cars.find((car) => car.id === carId)
  return found ? carDisplayName(found) : `Автомобиль #${carId}`
}
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <span class="eyebrow"><Wallet :size="13" /> Расходы</span>
        <h1 class="page-title">Все траты на автомобили</h1>
        <p class="page-subtitle">
          Топливо и ТО появляются здесь автоматически из своих разделов. Ремонт, страховку, налоги,
          штрафы и другие расходы добавляйте вручную — двойного учёта не будет.
        </p>
      </div>
      <div v-if="cars.hasCars" class="page-head-actions">
        <button type="button" class="btn btn-primary" @click="openCreate">
          <Plus :size="18" />
          Добавить расход
        </button>
      </div>
    </header>

    <CarRequiredState
      v-if="!cars.hasCars && cars.loaded"
      title="Добавьте автомобиль, чтобы учитывать расходы"
      text="Каждый расход привязан к машине. Создайте карточку в гараже — после этого можно вносить траты и смотреть сводку."
    />

    <template v-else>
      <section class="expense-stats">
        <div class="card expense-stat expense-stat-main">
          <span class="expense-stat-label">Сумма по текущему фильтру</span>
          <strong class="expense-stat-value">{{ formatMoney(filteredTotal) }}</strong>
          <span class="expense-stat-sub">
            {{ cars.selectedCarId === null ? 'По всем автомобилям' : carName(cars.selectedCarId) }}
          </span>
        </div>
        <div class="card expense-stat">
          <span class="expense-stat-label">Записей</span>
          <strong class="expense-stat-value expense-stat-value-sm">{{ formatInteger(entries.length) }}</strong>
          <span class="expense-stat-sub">{{ manualCount }} вручную · {{ autoCount }} автоматически</span>
        </div>
        <div class="card expense-stat">
          <span class="expense-stat-label">Крупнейшая категория</span>
          <template v-if="topCategory">
            <strong class="expense-stat-value expense-stat-value-sm">{{ categoryMeta(topCategory.category).label }}</strong>
            <span class="expense-stat-sub">{{ formatMoney(topCategory.amount) }} в выборке</span>
          </template>
          <template v-else>
            <strong class="expense-stat-value expense-stat-value-sm">—</strong>
            <span class="expense-stat-sub">Нет данных за выбранный период</span>
          </template>
        </div>
      </section>

      <section class="card flush">
        <div class="expense-toolbar">
          <div class="expense-filters">
            <div class="filter-field">
              <label class="filter-label" for="expense-filter-category">Категория</label>
              <select id="expense-filter-category" v-model="filters.category" class="select filter-control" @change="loadExpenses">
                <option value="">Все категории</option>
                <option v-for="item in EXPENSE_CATEGORIES" :key="item.value" :value="item.value">{{ item.label }}</option>
              </select>
            </div>
            <div class="filter-field">
              <label class="filter-label" for="expense-filter-from">С даты</label>
              <input id="expense-filter-from" v-model="filters.from_date" class="input filter-control" type="date" :max="todayISO()" @change="loadExpenses" />
            </div>
            <div class="filter-field">
              <label class="filter-label" for="expense-filter-to">По дату</label>
              <input id="expense-filter-to" v-model="filters.to_date" class="input filter-control" type="date" :max="todayISO()" @change="loadExpenses" />
            </div>
          </div>
          <button v-if="hasActiveFilters" type="button" class="btn btn-ghost btn-sm" @click="resetFilters">
            <RotateCcw :size="15" /> Сбросить
          </button>
        </div>

        <div v-if="loadError" class="expense-state">
          <div class="form-error" role="alert">
            <CircleAlert :size="17" /><span>{{ loadError }}</span>
          </div>
          <button type="button" class="btn btn-secondary btn-sm" @click="loadExpenses">Повторить</button>
        </div>

        <div v-else-if="loading && entries.length === 0" class="expense-skeleton">
          <div v-for="n in 5" :key="n" class="skeleton" style="height: 44px" />
        </div>

        <div v-else-if="entries.length === 0" class="empty-state">
          <span class="empty-icon"><Receipt :size="28" /></span>
          <h3 class="empty-title">{{ hasActiveFilters ? 'По фильтру ничего не найдено' : 'Расходов пока нет' }}</h3>
          <p class="empty-text">
            {{ hasActiveFilters ? 'Попробуйте изменить период или категорию — или сбросьте фильтры.' : 'Добавьте первый расход вручную или внесите заправку / запись ТО — они появятся здесь автоматически.' }}
          </p>
          <button v-if="hasActiveFilters" type="button" class="btn btn-secondary" @click="resetFilters">
            <RotateCcw :size="16" /> Сбросить фильтры
          </button>
          <button v-else type="button" class="btn btn-primary" @click="openCreate">
            <Plus :size="17" /> Добавить расход
          </button>
        </div>

        <div v-else class="table-wrap">
          <table class="data-table expense-table" :class="{ 'without-car': !showCarColumn }">
            <thead>
              <tr>
                <th>Дата</th>
                <th v-if="showCarColumn">Автомобиль</th>
                <th>Категория</th>
                <th>Описание</th>
                <th>Источник</th>
                <th class="num">Сумма</th>
                <th aria-label="Действия" />
              </tr>
            </thead>
            <tbody>
              <tr v-for="entry in entries" :key="entry.id">
                <td><span class="cell-main tabular">{{ formatDate(entry.expense_date) }}</span></td>
                <td v-if="showCarColumn"><span class="cell-main">{{ carName(entry.car_id) }}</span></td>
                <td>
                  <span class="category-pill" :style="{ '--cat-color': categoryMeta(entry.category).color }">
                    <span class="dot" />
                    {{ categoryMeta(entry.category).label }}
                  </span>
                </td>
                <td>
                  <div class="expense-note">{{ entry.note || 'Без описания' }}</div>
                </td>
                <td>
                  <span
                    class="badge"
                    :class="entry.source_type === 'fuel' ? 'badge-soon' : entry.source_type === 'maintenance' ? 'badge-blue' : ''"
                  >
                    {{ sourceLabel(entry) }}
                  </span>
                </td>
                <td class="num"><span class="expense-amount">{{ formatMoney(entry.amount) }}</span></td>
                <td>
                  <div v-if="entry.is_editable" class="cell-actions">
                    <button type="button" class="icon-btn" title="Редактировать" aria-label="Редактировать расход" @click="openEdit(entry)">
                      <Pencil :size="16" />
                    </button>
                    <button
                      type="button"
                      class="icon-btn is-danger"
                      title="Удалить"
                      aria-label="Удалить расход"
                      :disabled="deletingId === entry.id"
                      @click="removeExpense(entry)"
                    >
                      <Trash2 :size="16" />
                    </button>
                  </div>
                  <div v-else class="expense-locked" title="Изменить запись можно в исходном разделе">
                    <Lock :size="13" /> в источнике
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
          <strong>Почему нет кнопки редактирования у топлива и ТО?</strong> Эти суммы создаются
          заправками и записями обслуживания. Измените или удалите исходную запись — расход и сводка
          обновятся автоматически.
        </span>
      </div>
    </template>

    <UiModal
      v-model="modalOpen"
      :title="modalTitle"
      :subtitle="isEditing ? 'Изменения сразу отразятся в сводке и графиках' : 'Расход появится в журнале и общей сумме'"
      :close-on-backdrop="!saving"
    >
      <form id="expense-form" class="stack" novalidate @submit.prevent="submit">
        <div v-if="formError" class="form-error" role="alert">
          <CircleAlert :size="17" />
          <span>{{ formError }}</span>
        </div>

        <div class="form-grid">
          <div class="field">
            <label class="field-label" for="expense-car">Автомобиль <span class="req">*</span></label>
            <select id="expense-car" v-model="form.car_id" class="select" :class="{ 'has-error': errors.car_id }" :disabled="isEditing">
              <option v-for="item in cars.cars" :key="item.id" :value="item.id">{{ carDisplayName(item) }}</option>
            </select>
            <span v-if="errors.car_id" class="field-error">{{ errors.car_id }}</span>
            <span v-else-if="isEditing" class="field-hint">Автомобиль у существующего расхода не меняется</span>
          </div>
          <div class="field">
            <label class="field-label" for="expense-date">Дата расхода <span class="req">*</span></label>
            <input id="expense-date" v-model="form.expense_date" class="input" :class="{ 'has-error': errors.expense_date }" type="date" :max="todayISO()" />
            <span v-if="errors.expense_date" class="field-error">{{ errors.expense_date }}</span>
          </div>
          <div class="field">
            <label class="field-label" for="expense-category">Категория <span class="req">*</span></label>
            <select id="expense-category" v-model="form.category" class="select" :class="{ 'has-error': errors.category }">
              <option v-for="item in MANUAL_CATEGORIES" :key="item.value" :value="item.value">{{ item.label }}</option>
            </select>
            <span v-if="errors.category" class="field-error">{{ errors.category }}</span>
          </div>
          <div class="field">
            <label class="field-label" for="expense-amount">Сумма <span class="req">*</span></label>
            <div class="input-affix">
              <input id="expense-amount" v-model="form.amount" class="input" :class="{ 'has-error': errors.amount }" inputmode="decimal" placeholder="3 500" />
              <span class="input-affix-suffix">₽</span>
            </div>
            <span v-if="errors.amount" class="field-error">{{ errors.amount }}</span>
          </div>
          <div class="field span-2">
            <label class="field-label" for="expense-note">Описание</label>
            <input id="expense-note" v-model="form.note" class="input" :class="{ 'has-error': errors.note }" placeholder="Например, замена колодок или полис ОСАГО" maxlength="500" />
            <span v-if="errors.note" class="field-error">{{ errors.note }}</span>
          </div>
        </div>

        <div class="notice">
          <CircleAlert :size="16" />
          <span>Топливо и ТО не добавляются здесь вручную — для них есть отдельные разделы с подробностями и автоматическим расчётом.</span>
        </div>
      </form>
      <template #footer>
        <button type="button" class="btn btn-secondary" :disabled="saving" @click="modalOpen = false">Отмена</button>
        <button type="submit" form="expense-form" class="btn btn-primary" :disabled="saving">
          {{ saving ? 'Сохраняем…' : isEditing ? 'Сохранить изменения' : 'Добавить расход' }}
        </button>
      </template>
    </UiModal>
  </div>
</template>

<style scoped>
.expense-stats {
  display: grid;
  grid-template-columns: 1.25fr 0.85fr 1fr;
  gap: 16px;
}

.expense-stat {
  display: flex;
  flex-direction: column;
  gap: 5px;
  padding: 20px 22px;
}

.expense-stat-main {
  background:
    radial-gradient(280px 150px at 100% 0%, rgba(245, 165, 36, 0.16), transparent 70%),
    var(--surface);
}

.expense-stat-label {
  color: var(--muted);
  font-size: 11.5px;
  font-weight: 800;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.expense-stat-value {
  font-size: clamp(26px, 3vw, 34px);
  font-weight: 800;
  letter-spacing: -0.035em;
  line-height: 1.12;
  font-variant-numeric: tabular-nums;
}

.expense-stat-value-sm {
  font-size: 24px;
}

.expense-stat-sub {
  color: var(--muted);
  font-size: 12.5px;
  line-height: 1.45;
}

.expense-toolbar {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
  padding: 18px 22px;
  border-bottom: 1px solid var(--line);
}

.expense-filters {
  display: flex;
  align-items: flex-end;
  gap: 12px;
  flex-wrap: wrap;
}

.filter-field {
  display: flex;
  flex-direction: column;
  gap: 5px;
  min-width: 150px;
}

.filter-label {
  color: var(--muted);
  font-size: 10.5px;
  font-weight: 800;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.filter-control {
  height: 40px;
  font-size: 13.5px;
}

.expense-state {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 12px;
  padding: 22px;
}

.expense-skeleton {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 20px 22px;
}

.expense-table {
  min-width: 860px;
}

.expense-table.without-car {
  min-width: 760px;
}

.category-pill {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 5px 10px;
  border-radius: 999px;
  background: color-mix(in srgb, var(--cat-color) 12%, #fff);
  color: var(--ink-2);
  font-size: 12.5px;
  font-weight: 750;
  white-space: nowrap;
}

.category-pill .dot {
  background: var(--cat-color);
}

.expense-note {
  max-width: 320px;
  color: var(--ink-2);
  font-size: 13.5px;
  line-height: 1.45;
}

.expense-amount {
  font-size: 14.5px;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.expense-locked {
  display: inline-flex;
  align-items: center;
  justify-content: flex-end;
  gap: 5px;
  color: var(--muted-2);
  font-size: 11.5px;
  font-weight: 600;
  white-space: nowrap;
}

@media (max-width: 1020px) {
  .expense-stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .expense-stat-main {
    grid-column: 1 / -1;
  }
}

@media (max-width: 640px) {
  .expense-stats {
    grid-template-columns: minmax(0, 1fr);
  }

  .expense-toolbar {
    padding: 16px;
  }

  .expense-filters {
    width: 100%;
  }

  .filter-field {
    flex: 1 1 140px;
    min-width: 0;
  }
}
</style>
