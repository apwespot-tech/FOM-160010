import type { ExpenseCategory, OdometerSource, ScheduleStatus } from '@/types'

export interface CategoryMeta {
  value: ExpenseCategory
  label: string
  color: string
  manual: boolean
}

export const EXPENSE_CATEGORIES: CategoryMeta[] = [
  { value: 'fuel', label: 'Топливо', color: '#f5a524', manual: false },
  { value: 'maintenance', label: 'ТО', color: '#3b73e8', manual: false },
  { value: 'repair', label: 'Ремонт', color: '#e0604b', manual: true },
  { value: 'insurance', label: 'Страховка', color: '#7b61d9', manual: true },
  { value: 'tax', label: 'Налоги', color: '#0f9e9a', manual: true },
  { value: 'fine', label: 'Штрафы', color: '#d94646', manual: true },
  { value: 'parking', label: 'Парковка', color: '#4b8ec9', manual: true },
  { value: 'wash', label: 'Мойка', color: '#28a6c9', manual: true },
  { value: 'other', label: 'Прочее', color: '#8a8f98', manual: true },
]

export const MANUAL_CATEGORIES = EXPENSE_CATEGORIES.filter((category) => category.manual)

const CATEGORY_MAP = new Map(EXPENSE_CATEGORIES.map((category) => [category.value, category]))

export function categoryMeta(value: ExpenseCategory): CategoryMeta {
  return CATEGORY_MAP.get(value) ?? { value, label: value, color: '#8a8f98', manual: false }
}

export const ODOMETER_SOURCE_LABELS: Record<OdometerSource, string> = {
  initial: 'Начало учёта',
  manual: 'Ручной ввод',
  fuel: 'Заправка',
  maintenance: 'ТО',
}

export const SCHEDULE_STATUS_LABELS: Record<ScheduleStatus, string> = {
  overdue: 'Просрочено',
  due: 'Пора выполнять',
  soon: 'Скоро',
  ok: 'В норме',
}

export const SCHEDULE_STATUS_HINTS: Record<ScheduleStatus, string> = {
  overdue: 'Срок регламента уже прошёл — работу лучше выполнить как можно скорее.',
  due: 'Регламент наступил сегодня или пробег достиг предела.',
  soon: 'Осталось не более 30 дней или 1 000 км до следующей работы.',
  ok: 'До следующей работы достаточно запаса по пробегу и времени.',
}

export const FUEL_TYPES = [
  'АИ-92',
  'АИ-95',
  'АИ-98',
  'АИ-100',
  'ДТ',
  'Газ (пропан)',
  'Газ (метан)',
  'Электро',
]

export const BODY_TYPES = ['Седан', 'Хэтчбек', 'Универсал', 'Кроссовер', 'Внедорожник', 'Купе', 'Минивэн', 'Пикап']

export const TRANSMISSIONS = ['Автомат', 'Механика', 'Робот', 'Вариатор']

export const PERIOD_PRESETS = [
  { value: 'month', label: 'Этот месяц' },
  { value: 'quarter', label: '3 месяца' },
  { value: 'year', label: 'Этот год' },
  { value: 'all', label: 'Всё время' },
  { value: 'custom', label: 'Свой период' },
] as const

export type PeriodPreset = (typeof PERIOD_PRESETS)[number]['value']
