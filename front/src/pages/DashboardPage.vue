<script setup lang="ts">
import {
  ArrowRight,
  CalendarClock,
  CarFront,
  CircleAlert,
  CircleDollarSign,
  Fuel,
  Gauge,
  Plus,
  RotateCcw,
  Route,
  TrendingDown,
  TrendingUp,
  Wallet,
  Wrench,
} from '@lucide/vue'
import {
  ArcElement,
  BarController,
  BarElement,
  CategoryScale,
  Chart as ChartJS,
  DoughnutController,
  Legend,
  LinearScale,
  Tooltip,
  type ChartData,
  type ChartOptions,
} from 'chart.js'
import { computed, ref, watch } from 'vue'
import { Bar, Doughnut } from 'vue-chartjs'
import { useRouter } from 'vue-router'

import { api, getErrorMessage } from '@/api/client'
import ScheduleCard from '@/components/ScheduleCard.vue'
import { carDisplayName, useCarsStore } from '@/stores/cars'
import { useUiStore } from '@/stores/ui'
import type { Dashboard, ScheduleItem } from '@/types'
import {
  formatDate,
  formatDateLabel,
  formatInteger,
  formatKm,
  formatLPer100,
  formatMoney,
  formatNumber,
  formatPercent,
  formatVolume,
  plural,
  toISODate,
  todayISO,
} from '@/utils/format'
import { categoryMeta, PERIOD_PRESETS, type PeriodPreset } from '@/utils/labels'

ChartJS.register(
  ArcElement,
  BarElement,
  BarController,
  DoughnutController,
  CategoryScale,
  LinearScale,
  Tooltip,
  Legend,
)

const cars = useCarsStore()
const ui = useUiStore()
const router = useRouter()

const preset = ref<PeriodPreset>('quarter')
const customFrom = ref('')
const customTo = ref('')
const customError = ref('')
const dashboard = ref<Dashboard | null>(null)
const loading = ref(false)
const loadError = ref('')
let requestSeq = 0
let lastCarKey: number | null | undefined = undefined

const selectedCarName = computed(() =>
  cars.selectedCar ? carDisplayName(cars.selectedCar) : 'Все автомобили',
)

const periodLabel = computed(() => {
  const period = dashboard.value?.period
  if (!period) return ''
  const from = formatDateLabel(period.from_date)
  const to = formatDateLabel(period.to_date)
  return period.from_date === period.to_date ? to : `${from} — ${to}`
})

const isBlank = computed(() => {
  const data = dashboard.value
  if (!data || loading.value) return false
  return (
    data.totals.total === 0 &&
    data.metrics.distance_km === 0 &&
    data.upcoming.length === 0 &&
    data.metrics.fillup_count === 0 &&
    data.metrics.maintenance_count === 0
  )
})

const deltaInfo = computed(() => {
  const totals = dashboard.value?.totals
  if (!totals) return null
  if (totals.delta_percent === null) {
    if (totals.previous_total === null) {
      return { text: 'За всё время наблюдений', tone: 'neutral' as const, icon: null }
    }
    if (totals.previous_total === 0) {
      return { text: 'В прошлом периоде расходов не было', tone: 'neutral' as const, icon: null }
    }
    return null
  }
  const up = totals.delta_percent > 0
  return {
    text: `${formatPercent(totals.delta_percent, true)} к прошлому периоду`,
    tone: up ? ('up' as const) : ('down' as const),
    icon: up ? TrendingUp : TrendingDown,
  }
})

const distanceDelta = computed(() => {
  const metrics = dashboard.value?.metrics
  if (!metrics || metrics.previous_distance_km === null) return ''
  const diff = metrics.distance_km - metrics.previous_distance_km
  if (diff === 0) return 'столько же, как в прошлом периоде'
  const abs = formatKm(Math.abs(diff))
  return diff > 0 ? `+${abs} к прошлому периоду` : `−${abs} к прошлому периоду`
})

const topCategories = computed(() => dashboard.value?.by_category.slice(0, 3) ?? [])
const hasExpenses = computed(() => (dashboard.value?.by_category.length ?? 0) > 0)

/* Charts -------------------------------------------------------------- */

const barData = computed<ChartData<'bar'>>(() => {
  const monthly = dashboard.value?.monthly ?? []
  return {
    labels: monthly.map((month) => month.label),
    datasets: [
      {
        label: 'Топливо',
        data: monthly.map((month) => month.fuel),
        backgroundColor: '#f5a524',
        borderRadius: 5,
        maxBarThickness: 34,
      },
      {
        label: 'ТО',
        data: monthly.map((month) => month.maintenance),
        backgroundColor: '#3b73e8',
        borderRadius: 5,
        maxBarThickness: 34,
      },
      {
        label: 'Ремонт',
        data: monthly.map((month) => month.repair),
        backgroundColor: '#e0604b',
        borderRadius: 5,
        maxBarThickness: 34,
      },
      {
        label: 'Прочее',
        data: monthly.map((month) => month.other),
        backgroundColor: '#cfc8bb',
        borderRadius: 5,
        maxBarThickness: 34,
      },
    ],
  }
})

function compactMoney(value: number): string {
  if (Math.abs(value) >= 1_000_000) return `${formatNumber(Math.round((value / 1_000_000) * 10) / 10)} млн ₽`
  if (Math.abs(value) >= 1_000) return `${formatInteger(Math.round(value))} ₽`
  return `${formatInteger(value)} ₽`
}

const barOptions: ChartOptions<'bar'> = {
  responsive: true,
  maintainAspectRatio: false,
  animation: { duration: 450 },
  interaction: { mode: 'index', intersect: false },
  plugins: {
    legend: { display: false },
    tooltip: {
      backgroundColor: '#15181c',
      titleFont: { family: 'Manrope Variable', size: 12, weight: 700 },
      bodyFont: { family: 'Manrope Variable', size: 12 },
      padding: 11,
      cornerRadius: 10,
      displayColors: true,
      callbacks: {
        label(context) {
          return ` ${context.dataset.label}: ${formatMoney(Number(context.parsed.y ?? 0))}`
        },
      },
    },
  },
  scales: {
    x: {
      stacked: true,
      grid: { display: false },
      border: { display: false },
      ticks: {
        color: '#757b84',
        font: { family: 'Manrope Variable', size: 11, weight: 600 },
        maxRotation: 0,
        autoSkipPadding: 14,
      },
    },
    y: {
      stacked: true,
      beginAtZero: true,
      grid: { color: '#eee9e1' },
      border: { display: false },
      ticks: {
        color: '#8c929a',
        font: { family: 'Manrope Variable', size: 11 },
        maxTicksLimit: 5,
        callback: (value) => compactMoney(Number(value)),
      },
    },
  },
}

const doughnutData = computed<ChartData<'doughnut'>>(() => {
  const categories = dashboard.value?.by_category ?? []
  return {
    labels: categories.map((item) => categoryMeta(item.category).label),
    datasets: [
      {
        data: categories.map((item) => item.amount),
        backgroundColor: categories.map((item) => categoryMeta(item.category).color),
        borderColor: '#ffffff',
        borderWidth: 3,
        hoverOffset: 5,
      },
    ],
  }
})

const doughnutOptions: ChartOptions<'doughnut'> = {
  responsive: true,
  maintainAspectRatio: false,
  cutout: '70%',
  animation: { duration: 450 },
  plugins: {
    legend: { display: false },
    tooltip: {
      backgroundColor: '#15181c',
      titleFont: { family: 'Manrope Variable', size: 12, weight: 700 },
      bodyFont: { family: 'Manrope Variable', size: 12 },
      padding: 11,
      cornerRadius: 10,
      callbacks: {
        label(context) {
          return ` ${context.label}: ${formatMoney(Number(context.parsed))}`
        },
      },
    },
  },
}

const chartLegend = [
  { key: 'fuel', label: 'Топливо', color: '#f5a524' },
  { key: 'maintenance', label: 'ТО', color: '#3b73e8' },
  { key: 'repair', label: 'Ремонт', color: '#e0604b' },
  { key: 'other', label: 'Прочее', color: '#cfc8bb' },
]

/* Loading ------------------------------------------------------------- */

function startOfMonth(date: Date): string {
  return toISODate(new Date(date.getFullYear(), date.getMonth(), 1))
}

function defaultCustomRange(): void {
  const now = new Date()
  if (!customFrom.value) customFrom.value = startOfMonth(new Date(now.getFullYear(), now.getMonth() - 2, 1))
  if (!customTo.value) customTo.value = todayISO()
}

function selectPreset(value: PeriodPreset): void {
  if (value === 'custom') defaultCustomRange()
  preset.value = value
}

function queryParams(): Record<string, string | number | undefined> {
  const params: Record<string, string | number | undefined> = {
    car_id: cars.selectedCarId ?? undefined,
  }
  const now = new Date()
  if (preset.value === 'month') {
    params.from_date = startOfMonth(now)
    params.to_date = todayISO()
  } else if (preset.value === 'quarter') {
    params.from_date = startOfMonth(new Date(now.getFullYear(), now.getMonth() - 2, 1))
    params.to_date = todayISO()
  } else if (preset.value === 'year') {
    params.from_date = toISODate(new Date(now.getFullYear(), 0, 1))
    params.to_date = todayISO()
  } else if (preset.value === 'custom') {
    params.from_date = customFrom.value
    params.to_date = customTo.value
  }
  return params
}

async function loadDashboard(): Promise<void> {
  if (!cars.loaded || !cars.hasCars) {
    dashboard.value = null
    loading.value = false
    return
  }
  if (preset.value === 'custom') {
    if (!customFrom.value || !customTo.value) {
      customError.value = 'Укажите обе даты периода'
      return
    }
    if (customFrom.value > customTo.value) {
      customError.value = 'Начало периода не может быть позже окончания'
      return
    }
    if (customTo.value > todayISO()) {
      customError.value = 'Дата окончания не может быть в будущем'
      return
    }
  }
  customError.value = ''
  const seq = ++requestSeq
  loading.value = true
  loadError.value = ''
  try {
    const data = await api.get<Dashboard>('/dashboard', queryParams())
    if (seq === requestSeq) dashboard.value = data
  } catch (error) {
    if (seq === requestSeq) loadError.value = getErrorMessage(error)
  } finally {
    if (seq === requestSeq) loading.value = false
  }
}

watch(
  [() => cars.selectedCarId, preset, customFrom, customTo, () => cars.loaded],
  ([carId]) => {
    if (carId !== lastCarKey) {
      dashboard.value = null
      lastCarKey = carId
    }
    void loadDashboard()
  },
  { immediate: true },
)

/* Actions ------------------------------------------------------------- */

function ensureConcreteCar(): boolean {
  if (cars.selectedCarId !== null) return true
  if (cars.cars.length > 0) {
    cars.selectCar(cars.cars[0]?.id ?? null)
    return true
  }
  return false
}

function goTo(name: 'fuel' | 'odometer' | 'maintenance' | 'garage'): void {
  if (name !== 'garage' && !ensureConcreteCar()) return
  void router.push({ name })
}

function goComplete(item: ScheduleItem): void {
  cars.selectCar(item.car_id)
  void router.push({ name: 'maintenance', query: { completeRule: String(item.rule_id) } })
}

function reload(): void {
  void loadDashboard()
}

const quickSteps = [
  {
    icon: CarFront,
    title: 'Заполните гараж',
    text: 'Марка, модель и текущий пробег — основа всех расчётов.',
    action: () => goTo('garage'),
    link: 'Перейти в гараж',
  },
  {
    icon: Fuel,
    title: 'Добавьте заправки',
    text: 'Две заправки до полного бака — и появится реальный расход топлива.',
    action: () => goTo('fuel'),
    link: 'Добавить заправку',
  },
  {
    icon: Wrench,
    title: 'Настройте регламент',
    text: 'Например, замена масла каждые 10 000 км или раз в год.',
    action: () => goTo('maintenance'),
    link: 'Создать регламент',
  },
]
</script>

<template>
  <div class="page dashboard">
    <header class="page-head">
      <div>
        <span class="eyebrow"><span class="eyebrow-dot" /> Сводка владения</span>
        <h1 class="page-title">{{ selectedCarName }}</h1>
        <p class="page-subtitle">
          Расходы по периодам, эксплуатационные показатели и ближайшие работы — всё, что важно знать
          о содержании автомобиля.
        </p>
      </div>
      <div v-if="cars.hasCars" class="page-head-actions">
        <button type="button" class="btn btn-secondary" @click="goTo('odometer')">
          <Gauge :size="17" />
          Внести пробег
        </button>
        <button type="button" class="btn btn-primary" @click="goTo('fuel')">
          <Plus :size="18" />
          Добавить заправку
        </button>
      </div>
    </header>

    <!-- No cars onboarding --------------------------------------------- -->
    <section v-if="cars.loaded && !cars.hasCars" class="onboarding">
      <div class="onboarding-copy">
        <span class="onboarding-eyebrow">Первый шаг</span>
        <h2>Заведите цифровую историю автомобиля</h2>
        <p>
          Заправки, пробег, расходы и обслуживание — в одном месте. Система посчитает расход топлива,
          стоимость километра и сама подскажет, когда пора на сервис.
        </p>
        <div class="onboarding-actions">
          <button type="button" class="btn btn-primary btn-lg" @click="goTo('garage')">
            <Plus :size="19" />
            Добавить автомобиль
          </button>
        </div>
        <div class="onboarding-steps">
          <div>
            <span>01</span>
            <strong>Карточка авто</strong>
            <p>Марка, модель, год и начальный пробег</p>
          </div>
          <div>
            <span>02</span>
            <strong>Заправки и траты</strong>
            <p>Расход, стоимость километра, категории</p>
          </div>
          <div>
            <span>03</span>
            <strong>Регламенты ТО</strong>
            <p>Напоминания по пробегу и календарю</p>
          </div>
        </div>
      </div>
      <div class="onboarding-art" aria-hidden="true">
        <div class="onboarding-orb orb-one" />
        <div class="onboarding-orb orb-two" />
        <div class="onboarding-gauge">
          <span class="onboarding-gauge-label">Средний расход</span>
          <div class="onboarding-gauge-value">7,5 <em>л / 100 км</em></div>
          <div class="onboarding-gauge-bar"><span style="width: 62%" /></div>
          <div class="onboarding-gauge-foot"><span>0</span><span>15</span></div>
        </div>
        <div class="onboarding-float float-a">
          <span class="float-dot" />
          <div>
            <small>Ближайшее ТО</small>
            <strong>Замена масла · через 12 дней</strong>
          </div>
        </div>
        <div class="onboarding-float float-b">
          <span class="float-dot is-blue" />
          <div>
            <small>Расходы за месяц</small>
            <strong>15 970 ₽</strong>
          </div>
        </div>
      </div>
    </section>

    <!-- Dashboard ------------------------------------------------------ -->
    <template v-else>
      <section class="toolbar">
        <div class="segmented" role="tablist" aria-label="Период">
          <button
            v-for="item in PERIOD_PRESETS"
            :key="item.value"
            type="button"
            role="tab"
            :aria-selected="preset === item.value"
            :class="{ 'is-active': preset === item.value }"
            @click="selectPreset(item.value)"
          >
            {{ item.label }}
          </button>
        </div>

        <div v-if="preset === 'custom'" class="custom-range">
          <input v-model="customFrom" class="input toolbar-date" type="date" :max="todayISO()" aria-label="Начало периода" />
          <span class="muted">—</span>
          <input v-model="customTo" class="input toolbar-date" type="date" :max="todayISO()" aria-label="Окончание периода" />
        </div>

        <div class="toolbar-right">
          <span v-if="periodLabel && !loading" class="toolbar-period">{{ periodLabel }}</span>
          <button type="button" class="icon-btn toolbar-refresh" :disabled="loading" aria-label="Обновить сводку" title="Обновить" @click="reload">
            <RotateCcw :size="16" :class="{ 'is-spinning': loading }" />
          </button>
        </div>
      </section>

      <div v-if="customError" class="form-error" role="alert">
        <CircleAlert :size="17" /><span>{{ customError }}</span>
      </div>
      <div v-if="loadError" class="form-error" role="alert">
        <CircleAlert :size="17" /><span>{{ loadError }}</span>
        <button type="button" class="btn btn-secondary btn-sm" @click="reload">Повторить</button>
      </div>

      <!-- First data loading ------------------------------------------ -->
      <div v-if="loading && !dashboard" class="dash-skeleton">
        <div class="dash-skeleton-top">
          <div class="skeleton" style="height: 250px; border-radius: 22px" />
          <div class="dash-skeleton-metrics">
            <div v-for="n in 4" :key="n" class="skeleton" style="height: 115px; border-radius: 18px" />
          </div>
        </div>
        <div class="dash-skeleton-charts">
          <div class="skeleton" style="height: 340px; border-radius: 20px" />
          <div class="skeleton" style="height: 340px; border-radius: 20px" />
        </div>
      </div>

      <template v-else-if="dashboard">
        <div class="dashboard-body" :class="{ 'is-refreshing': loading }">
          <!-- Key numbers --------------------------------------------- -->
          <section class="dash-top">
            <article class="total-card">
              <div class="total-head">
                <div>
                  <span class="total-label">Расходы за период</span>
                  <div class="total-value">{{ formatMoney(dashboard.totals.total) }}</div>
                </div>
                <span class="total-icon"><CircleDollarSign :size="22" /></span>
              </div>

              <div class="total-delta-row">
                <span v-if="deltaInfo" class="total-delta" :class="`tone-${deltaInfo.tone}`">
                  <component :is="deltaInfo.icon" v-if="deltaInfo.icon" :size="15" />
                  {{ deltaInfo.text }}
                </span>
                <span v-if="dashboard.totals.previous_total !== null" class="total-prev">
                  прошлый период: {{ formatMoney(dashboard.totals.previous_total) }}
                </span>
              </div>

              <div v-if="topCategories.length" class="total-categories">
                <span v-for="item in topCategories" :key="item.category" class="total-cat">
                  <span class="dot" :style="{ background: categoryMeta(item.category).color }" />
                  {{ categoryMeta(item.category).label }}
                  <strong>{{ formatPercent(item.share_percent) }}</strong>
                </span>
              </div>

              <div class="total-foot">
                <span>{{ formatInteger(dashboard.period.days) }} {{ plural(dashboard.period.days, 'день', 'дня', 'дней') }} в периоде</span>
                <span>{{ cars.selectedCarId === null ? `${formatInteger(cars.carCount)} ${plural(cars.carCount, 'автомобиль', 'автомобиля', 'автомобилей')} в гараже` : 'выбранный автомобиль' }}</span>
              </div>
              <div class="total-decor" aria-hidden="true" />
            </article>

            <div class="metric-grid">
              <article class="card metric-card">
                <div class="metric-head">
                  <span class="metric-label">Пробег за период</span>
                  <span class="metric-icon"><Route :size="18" /></span>
                </div>
                <strong class="metric-value">{{ formatKm(dashboard.metrics.distance_km) }}</strong>
                <span class="metric-sub">{{ distanceDelta || 'по показаниям одометра' }}</span>
              </article>

              <article class="card metric-card">
                <div class="metric-head">
                  <span class="metric-label">Стоимость километра</span>
                  <span class="metric-icon is-blue"><CircleDollarSign :size="18" /></span>
                </div>
                <strong class="metric-value">
                  {{ dashboard.metrics.cost_per_km !== null ? `${formatNumber(dashboard.metrics.cost_per_km)} ₽` : '—' }}
                </strong>
                <span class="metric-sub">
                  {{ dashboard.metrics.cost_per_day !== null ? `${formatMoney(dashboard.metrics.cost_per_day)} в день` : 'расходы / пробег' }}
                </span>
              </article>

              <article class="card metric-card">
                <div class="metric-head">
                  <span class="metric-label">Средний расход</span>
                  <span class="metric-icon is-green"><Gauge :size="18" /></span>
                </div>
                <strong class="metric-value">
                  {{ dashboard.metrics.average_consumption_l_per_100km !== null ? `${formatNumber(dashboard.metrics.average_consumption_l_per_100km)} л` : '—' }}
                </strong>
                <span class="metric-sub">
                  {{ dashboard.metrics.average_consumption_l_per_100km !== null ? `на 100 км · последний ${formatNumber(dashboard.metrics.latest_consumption_l_per_100km)}` : 'нужны две заправки до полного бака' }}
                </span>
              </article>

              <article class="card metric-card">
                <div class="metric-head">
                  <span class="metric-label">Топливо за период</span>
                  <span class="metric-icon is-amber"><Fuel :size="18" /></span>
                </div>
                <strong class="metric-value">{{ formatNumber(dashboard.metrics.fuel_liters) }} л</strong>
                <span class="metric-sub">
                  {{ formatInteger(dashboard.metrics.fillup_count) }}
                  {{ plural(dashboard.metrics.fillup_count, 'заправка', 'заправки', 'заправок') }} ·
                  {{ formatInteger(dashboard.metrics.maintenance_count) }}
                  {{ plural(dashboard.metrics.maintenance_count, 'работа', 'работы', 'работ') }} ТО
                </span>
              </article>
            </div>
          </section>

          <!-- Quick start for an empty but existing car ------------- -->
          <section v-if="isBlank" class="quick-start">
            <div class="quick-start-head">
              <div>
                <h2>С чего начать</h2>
                <p>Данных за выбранный период пока нет. Добавьте первые записи — сводка оживёт сразу.</p>
              </div>
            </div>
            <div class="quick-start-grid">
              <button v-for="step in quickSteps" :key="step.title" type="button" class="quick-step" @click="step.action">
                <span class="quick-step-icon"><component :is="step.icon" :size="20" /></span>
                <span class="quick-step-body">
                  <strong>{{ step.title }}</strong>
                  <span>{{ step.text }}</span>
                  <em>{{ step.link }} <ArrowRight :size="14" /></em>
                </span>
              </button>
            </div>
          </section>

          <!-- Charts -------------------------------------------------- -->
          <section class="dash-charts">
            <article class="card chart-card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Расходы по месяцам</h2>
                  <p class="card-subtitle">Суммы по категориям, {{ periodLabel }}</p>
                </div>
                <div class="chart-legend desktop-only">
                  <span v-for="item in chartLegend" :key="item.key">
                    <span class="dot" :style="{ background: item.color }" />{{ item.label }}
                  </span>
                </div>
              </div>
              <div v-if="hasExpenses" class="chart-box chart-box-bar">
                <Bar :data="barData" :options="barOptions" />
              </div>
              <div v-else class="chart-empty">
                <span class="chart-empty-icon"><CircleDollarSign :size="24" /></span>
                <strong>Расходов за период нет</strong>
                <p>Добавьте заправку, работу ТО или ручной расход — график появится автоматически.</p>
                <button type="button" class="btn btn-secondary btn-sm" @click="goTo('fuel')">
                  <Plus :size="15" /> Добавить заправку
                </button>
              </div>
              <div class="chart-legend chart-legend-mobile">
                <span v-for="item in chartLegend" :key="item.key">
                  <span class="dot" :style="{ background: item.color }" />{{ item.label }}
                </span>
              </div>
            </article>

            <article class="card chart-card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Структура расходов</h2>
                  <p class="card-subtitle">Доли категорий в общей сумме</p>
                </div>
              </div>
              <template v-if="hasExpenses">
                <div class="doughnut-layout">
                  <div class="doughnut-wrap">
                    <Doughnut :data="doughnutData" :options="doughnutOptions" />
                    <div class="doughnut-center">
                      <span>Всего</span>
                      <strong>{{ formatMoney(dashboard.totals.total) }}</strong>
                    </div>
                  </div>
                  <ul class="category-list">
                    <li v-for="item in dashboard.by_category" :key="item.category">
                      <span class="category-name">
                        <span class="dot" :style="{ background: categoryMeta(item.category).color }" />
                        {{ categoryMeta(item.category).label }}
                      </span>
                      <span class="category-amount">{{ formatMoney(item.amount) }}</span>
                      <span class="category-share">{{ formatPercent(item.share_percent) }}</span>
                    </li>
                  </ul>
                </div>
              </template>
              <div v-else class="chart-empty chart-empty-compact">
                <span class="chart-empty-icon"><Wallet :size="24" /></span>
                <strong>Пока нечего делить</strong>
                <p>Категории появятся, как только будут первые расходы.</p>
              </div>
            </article>
          </section>

          <!-- Upcoming maintenance ----------------------------------- -->
          <section class="dash-upcoming">
            <div class="section-head">
              <div>
                <h2 class="section-title">Ближайшие работы</h2>
                <p class="section-subtitle">Регламенты по всем автомобилям с учётом текущего пробега и даты</p>
              </div>
              <button type="button" class="btn btn-ghost btn-sm" @click="goTo('maintenance')">
                Все регламенты <ArrowRight :size="15" />
              </button>
            </div>

            <div v-if="dashboard.upcoming.length" class="upcoming-grid">
              <ScheduleCard
                v-for="item in dashboard.upcoming"
                :key="`${item.car_id}-${item.rule_id}`"
                :item="item"
                show-car
                action-label="Отметить выполнение"
                @complete="goComplete"
              />
            </div>

            <div v-else class="card upcoming-empty">
              <span class="empty-icon"><CalendarClock :size="27" /></span>
              <div class="grow">
                <h3 class="empty-title">Регламенты пока не настроены</h3>
                <p class="empty-text">
                  Добавьте периодические работы — замену масла, фильтров, тормозных колодок — и здесь
                  появится список ближайших дел с точными сроками.
                </p>
              </div>
              <button type="button" class="btn btn-primary" @click="goTo('maintenance')">
                <Wrench :size="17" />
                Настроить регламенты
              </button>
            </div>
          </section>
        </div>
      </template>

      <div v-else-if="!loading && !loadError" class="card empty-state">
        <span class="empty-icon"><Gauge :size="27" /></span>
        <h3 class="empty-title">Нет данных для сводки</h3>
        <p class="empty-text">Выберите другой период или добавьте первые записи.</p>
      </div>
    </template>
  </div>
</template>

<style scoped>
.eyebrow-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--accent);
  box-shadow: 0 0 0 4px rgba(245, 165, 36, 0.18);
}

/* Onboarding ---------------------------------------------------------- */

.onboarding {
  display: grid;
  grid-template-columns: minmax(0, 1.05fr) minmax(0, 0.95fr);
  gap: 24px;
  align-items: stretch;
  padding: 38px clamp(24px, 3.4vw, 46px);
  border-radius: 28px;
  background:
    radial-gradient(520px 320px at 92% 10%, rgba(245, 165, 36, 0.22), transparent 68%),
    radial-gradient(420px 300px at 0% 100%, rgba(59, 115, 232, 0.18), transparent 70%),
    linear-gradient(145deg, #1a1f26 0%, #11151a 100%);
  color: #fff;
  box-shadow: 0 24px 60px rgba(16, 20, 25, 0.26);
  overflow: hidden;
}

.onboarding-copy {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
}

.onboarding-eyebrow {
  color: var(--accent);
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.14em;
  text-transform: uppercase;
}

.onboarding-copy h2 {
  margin-top: 12px;
  max-width: 540px;
  font-size: clamp(30px, 3.6vw, 46px);
  font-weight: 800;
  letter-spacing: -0.04em;
  line-height: 1.06;
}

.onboarding-copy > p {
  margin-top: 16px;
  max-width: 520px;
  color: rgba(255, 255, 255, 0.62);
  font-size: 14.5px;
  line-height: 1.65;
}

.onboarding-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  margin-top: 24px;
}

.onboarding-steps {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
  width: 100%;
  margin-top: 34px;
  padding-top: 22px;
  border-top: 1px solid rgba(255, 255, 255, 0.1);
}

.onboarding-steps span {
  display: block;
  color: var(--accent);
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.1em;
}

.onboarding-steps strong {
  display: block;
  margin-top: 6px;
  font-size: 13px;
  font-weight: 800;
}

.onboarding-steps p {
  margin-top: 3px;
  color: rgba(255, 255, 255, 0.45);
  font-size: 11.5px;
  line-height: 1.5;
}

.onboarding-art {
  position: relative;
  min-height: 360px;
}

.onboarding-orb {
  position: absolute;
  border-radius: 50%;
  pointer-events: none;
}

.orb-one {
  top: 4%;
  right: 4%;
  width: 300px;
  height: 300px;
  border: 1px solid rgba(255, 255, 255, 0.07);
  box-shadow:
    0 0 0 44px rgba(255, 255, 255, 0.03),
    0 0 0 88px rgba(255, 255, 255, 0.018);
}

.orb-two {
  bottom: 0;
  left: 6%;
  width: 120px;
  height: 120px;
  background: rgba(245, 165, 36, 0.12);
  filter: blur(2px);
}

.onboarding-gauge {
  position: absolute;
  top: 50%;
  left: 50%;
  width: min(330px, 84%);
  padding: 22px 24px;
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 24px;
  background: linear-gradient(160deg, rgba(255, 255, 255, 0.11), rgba(255, 255, 255, 0.04));
  box-shadow: 0 28px 60px rgba(0, 0, 0, 0.32);
  transform: translate(-50%, -50%) rotate(-2deg);
  backdrop-filter: blur(8px);
}

.onboarding-gauge-label {
  color: rgba(255, 255, 255, 0.55);
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.onboarding-gauge-value {
  margin-top: 8px;
  font-size: 46px;
  font-weight: 800;
  letter-spacing: -0.05em;
  line-height: 1;
}

.onboarding-gauge-value em {
  color: rgba(255, 255, 255, 0.48);
  font-size: 13px;
  font-style: normal;
  font-weight: 700;
  letter-spacing: 0;
}

.onboarding-gauge-bar {
  height: 9px;
  margin-top: 18px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.12);
  overflow: hidden;
}

.onboarding-gauge-bar span {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, #ffc35c, #f5a524);
}

.onboarding-gauge-foot {
  display: flex;
  justify-content: space-between;
  margin-top: 6px;
  color: rgba(255, 255, 255, 0.35);
  font-size: 10px;
  font-weight: 700;
}

.onboarding-float {
  position: absolute;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 11px 14px;
  border: 1px solid rgba(255, 255, 255, 0.11);
  border-radius: 15px;
  background: rgba(24, 29, 36, 0.94);
  box-shadow: 0 18px 36px rgba(0, 0, 0, 0.3);
}

.float-a {
  top: 10%;
  right: 0;
}

.float-b {
  bottom: 9%;
  left: 0;
}

.float-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: var(--accent);
  box-shadow: 0 0 0 4px rgba(245, 165, 36, 0.18);
}

.float-dot.is-blue {
  background: #7ca2ff;
  box-shadow: 0 0 0 4px rgba(124, 162, 255, 0.18);
}

.onboarding-float small {
  display: block;
  color: rgba(255, 255, 255, 0.45);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.05em;
  text-transform: uppercase;
}

.onboarding-float strong {
  display: block;
  margin-top: 2px;
  font-size: 12.5px;
  font-weight: 800;
  white-space: nowrap;
}

/* Toolbar ------------------------------------------------------------- */

.toolbar {
  display: flex;
  align-items: center;
  gap: 12px 16px;
  flex-wrap: wrap;
}

.custom-range {
  display: flex;
  align-items: center;
  gap: 8px;
}

.toolbar-date {
  width: 152px;
  height: 38px;
  font-size: 13px;
}

.toolbar-right {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-left: auto;
}

.toolbar-period {
  color: var(--muted);
  font-size: 12.5px;
  font-weight: 650;
  white-space: nowrap;
}

.toolbar-refresh {
  border: 1px solid var(--line);
  background: rgba(255, 255, 255, 0.6);
}

.is-spinning {
  animation: spin 0.9s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

/* Skeleton ------------------------------------------------------------ */

.dash-skeleton {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.dash-skeleton-top {
  display: grid;
  grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr);
  gap: 20px;
}

.dash-skeleton-metrics {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.dash-skeleton-charts {
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(0, 1fr);
  gap: 20px;
}

/* Main numbers -------------------------------------------------------- */

.dashboard-body {
  display: flex;
  flex-direction: column;
  gap: 22px;
  transition: opacity 0.18s ease;
}

.dashboard-body.is-refreshing {
  opacity: 0.62;
}

.dash-top {
  display: grid;
  grid-template-columns: minmax(0, 1.08fr) minmax(0, 1fr);
  gap: 18px;
}

.total-card {
  position: relative;
  display: flex;
  flex-direction: column;
  padding: 26px 28px 22px;
  border-radius: var(--radius-lg);
  background:
    radial-gradient(360px 250px at 95% 0%, rgba(245, 165, 36, 0.26), transparent 68%),
    radial-gradient(300px 260px at 0% 100%, rgba(59, 115, 232, 0.18), transparent 70%),
    linear-gradient(145deg, #1b2027 0%, #11151a 100%);
  color: #fff;
  box-shadow: 0 22px 48px rgba(16, 20, 25, 0.24);
  overflow: hidden;
}

.total-head {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
}

.total-label {
  color: rgba(255, 255, 255, 0.52);
  font-size: 11.5px;
  font-weight: 800;
  letter-spacing: 0.1em;
  text-transform: uppercase;
}

.total-value {
  margin-top: 8px;
  font-size: clamp(38px, 4.2vw, 54px);
  font-weight: 800;
  letter-spacing: -0.045em;
  line-height: 1.04;
  font-variant-numeric: tabular-nums;
}

.total-icon {
  display: grid;
  place-items: center;
  width: 46px;
  height: 46px;
  flex: 0 0 auto;
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.08);
  color: var(--accent);
}

.total-delta-row {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  gap: 8px 12px;
  flex-wrap: wrap;
  margin-top: 14px;
}

.total-delta {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 29px;
  padding: 0 11px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.1);
  color: rgba(255, 255, 255, 0.82);
  font-size: 12px;
  font-weight: 800;
}

.total-delta.tone-up {
  background: rgba(255, 138, 118, 0.16);
  color: #ffb2a5;
}

.total-delta.tone-down {
  background: rgba(95, 224, 169, 0.15);
  color: #86e8c1;
}

.total-prev {
  color: rgba(255, 255, 255, 0.42);
  font-size: 12px;
  font-weight: 600;
}

.total-categories {
  position: relative;
  z-index: 1;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 20px;
}

.total-cat {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 10px;
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 9px;
  background: rgba(255, 255, 255, 0.055);
  color: rgba(255, 255, 255, 0.7);
  font-size: 11.5px;
  font-weight: 650;
}

.total-cat strong {
  color: #fff;
  font-weight: 800;
}

.total-foot {
  position: relative;
  z-index: 1;
  display: flex;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  margin-top: auto;
  padding-top: 24px;
  color: rgba(255, 255, 255, 0.42);
  font-size: 11.5px;
  font-weight: 600;
}

.total-decor {
  position: absolute;
  right: -70px;
  bottom: -120px;
  width: 280px;
  height: 280px;
  border: 1px solid rgba(255, 255, 255, 0.06);
  border-radius: 50%;
  box-shadow:
    0 0 0 40px rgba(255, 255, 255, 0.025),
    0 0 0 80px rgba(255, 255, 255, 0.015);
  pointer-events: none;
}

.metric-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.metric-card {
  display: flex;
  flex-direction: column;
  gap: 5px;
  min-height: 0;
  padding: 19px 20px;
}

.metric-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.metric-label {
  color: var(--muted);
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.07em;
  text-transform: uppercase;
}

.metric-icon {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  flex: 0 0 auto;
  border-radius: 11px;
  background: var(--ink);
  color: var(--accent);
}

.metric-icon.is-blue {
  background: var(--blue-soft);
  color: var(--blue);
}

.metric-icon.is-green {
  background: var(--green-soft);
  color: var(--green);
}

.metric-icon.is-amber {
  background: var(--accent-soft);
  color: var(--accent-deep);
}

.metric-value {
  margin-top: 4px;
  font-size: clamp(21px, 2vw, 26px);
  font-weight: 800;
  letter-spacing: -0.035em;
  line-height: 1.15;
  font-variant-numeric: tabular-nums;
}

.metric-sub {
  color: var(--muted);
  font-size: 11.5px;
  line-height: 1.4;
}

/* Quick start --------------------------------------------------------- */

.quick-start {
  padding: 22px 24px 24px;
  border: 1px solid #efdfc2;
  border-radius: var(--radius-lg);
  background: linear-gradient(180deg, #fffaf1 0%, #fdf7ec 100%);
}

.quick-start-head h2 {
  font-size: 18px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.quick-start-head p {
  margin-top: 4px;
  color: #7e6c4e;
  font-size: 13px;
  line-height: 1.5;
}

.quick-start-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin-top: 16px;
}

.quick-step {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 15px 16px;
  border: 1px solid #f0e2c8;
  border-radius: 15px;
  background: #fff;
  text-align: left;
  transition:
    border-color 0.16s ease,
    transform 0.16s ease,
    box-shadow 0.16s ease;
}

.quick-step:hover {
  border-color: var(--accent);
  transform: translateY(-2px);
  box-shadow: 0 12px 26px rgba(120, 85, 20, 0.1);
}

.quick-step-icon {
  display: grid;
  place-items: center;
  width: 40px;
  height: 40px;
  flex: 0 0 auto;
  border-radius: 12px;
  background: var(--accent-soft);
  color: var(--accent-deep);
}

.quick-step-body {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.quick-step-body strong {
  font-size: 14px;
  font-weight: 800;
}

.quick-step-body > span {
  color: var(--muted);
  font-size: 12px;
  line-height: 1.5;
}

.quick-step-body em {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-top: 5px;
  color: var(--accent-deep);
  font-size: 12px;
  font-style: normal;
  font-weight: 800;
}

/* Charts -------------------------------------------------------------- */

.dash-charts {
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(0, 1fr);
  gap: 20px;
}

.chart-card {
  min-width: 0;
}

.chart-legend {
  display: flex;
  align-items: center;
  gap: 8px 14px;
  flex-wrap: wrap;
}

.chart-legend span {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--muted);
  font-size: 11.5px;
  font-weight: 700;
  white-space: nowrap;
}

.chart-legend-mobile {
  display: none;
  margin-top: 14px;
}

.chart-box {
  position: relative;
  width: 100%;
}

.chart-box-bar {
  height: 286px;
}

.chart-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 286px;
  padding: 24px;
  border: 1px dashed var(--line-strong);
  border-radius: 16px;
  background: var(--surface-warm);
  text-align: center;
}

.chart-empty-compact {
  min-height: 286px;
}

.chart-empty-icon {
  display: grid;
  place-items: center;
  width: 48px;
  height: 48px;
  margin-bottom: 10px;
  border-radius: 15px;
  background: var(--accent-soft);
  color: var(--accent-deep);
}

.chart-empty strong {
  font-size: 15px;
  font-weight: 800;
}

.chart-empty p {
  max-width: 340px;
  margin-top: 4px;
  color: var(--muted);
  font-size: 12.5px;
  line-height: 1.55;
}

.chart-empty .btn {
  margin-top: 14px;
}

.doughnut-layout {
  display: grid;
  grid-template-columns: minmax(170px, 0.9fr) minmax(0, 1fr);
  gap: 18px;
  align-items: center;
}

.doughnut-wrap {
  position: relative;
  height: 228px;
}

.doughnut-center {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  pointer-events: none;
  text-align: center;
}

.doughnut-center span {
  color: var(--muted);
  font-size: 10.5px;
  font-weight: 800;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.doughnut-center strong {
  margin-top: 2px;
  font-size: 17px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.category-list {
  display: flex;
  flex-direction: column;
  gap: 9px;
  min-width: 0;
}

.category-list li {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto auto;
  align-items: center;
  gap: 10px;
  font-size: 12.5px;
}

.category-name {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  min-width: 0;
  overflow: hidden;
  color: var(--ink-2);
  font-weight: 700;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.category-amount {
  font-weight: 800;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.category-share {
  width: 42px;
  color: var(--muted);
  font-size: 11.5px;
  font-weight: 700;
  text-align: right;
  font-variant-numeric: tabular-nums;
}

/* Upcoming ------------------------------------------------------------ */

.section-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
  margin-bottom: 14px;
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

.upcoming-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  align-items: start;
}

.upcoming-empty {
  display: flex;
  align-items: center;
  gap: 18px;
  padding: 24px;
}

.upcoming-empty .empty-icon {
  margin-bottom: 0;
  flex: 0 0 auto;
}

.upcoming-empty .empty-title {
  font-size: 16px;
}

.upcoming-empty .empty-text {
  margin-top: 4px;
}

.upcoming-empty .btn {
  flex: 0 0 auto;
}

/* Responsive ---------------------------------------------------------- */

@media (max-width: 1240px) {
  .dash-top {
    grid-template-columns: minmax(0, 1fr);
  }

  .metric-grid {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }

  .metric-card {
    padding: 16px;
  }

  .metric-label {
    font-size: 10px;
  }
}

@media (max-width: 1100px) {
  .onboarding {
    grid-template-columns: minmax(0, 1fr);
  }

  .onboarding-art {
    display: none;
  }

  .upcoming-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 960px) {
  .dash-charts {
    grid-template-columns: minmax(0, 1fr);
  }

  .quick-start-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 760px) {
  .metric-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .chart-legend.desktop-only {
    display: none;
  }

  .chart-legend-mobile {
    display: flex;
  }

  .doughnut-layout {
    grid-template-columns: minmax(0, 1fr);
  }

  .doughnut-wrap {
    height: 210px;
    max-width: 260px;
    margin: 0 auto;
  }

  .upcoming-empty {
    flex-direction: column;
    align-items: flex-start;
    text-align: left;
  }

  .toolbar-right {
    margin-left: 0;
    width: 100%;
    justify-content: space-between;
  }
}

@media (max-width: 520px) {
  .toolbar .segmented {
    width: 100%;
    overflow-x: auto;
  }

  .metric-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .total-card {
    padding: 22px 20px 18px;
  }

  .custom-range {
    width: 100%;
  }

  .custom-range .input {
    flex: 1 1 0;
    min-width: 0;
  }
}
</style>
