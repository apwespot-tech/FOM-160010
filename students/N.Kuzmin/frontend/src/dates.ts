import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'

const locale = 'ru-RU'

export function dateIso(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${month}-${day}`
}

export function parseDate(iso: string): Date {
  const [year, month, day] = iso.split('-').map(Number)
  return new Date(year, month - 1, day, 12)
}

export function addDays(iso: string, count: number): string {
  const date = parseDate(iso)
  date.setDate(date.getDate() + count)
  return dateIso(date)
}

export function currentWeek(): string {
  const today = new Date()
  return addDays(dateIso(today), -((today.getDay() + 6) % 7))
}

export function isMonday(value: unknown): value is string {
  return typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value)
    && parseDate(value).getDay() === 1 && dateIso(parseDate(value)) === value
}

export function weekDates(start: string): string[] {
  return Array.from({ length: 7 }, (_, index) => addDays(start, index))
}

export function dateLabel(iso: string, options: Intl.DateTimeFormatOptions): string {
  return new Intl.DateTimeFormat(locale, options).format(parseDate(iso))
}

export function weekLabel(start: string): string {
  const end = addDays(start, 6)
  const dayMonth: Intl.DateTimeFormatOptions = { day: 'numeric', month: 'long' }
  if (start.slice(0, 4) !== end.slice(0, 4)) {
    return `${dateLabel(start, { ...dayMonth, year: 'numeric' })} — ${dateLabel(end, { ...dayMonth, year: 'numeric' })}`
  }
  const first = start.slice(0, 7) === end.slice(0, 7) ? parseDate(start).getDate() : dateLabel(start, dayMonth)
  return `${first} – ${dateLabel(end, dayMonth)}`
}

export function useWeekDate() {
  const route = useRoute()
  const router = useRouter()
  const weekStart = computed(() => isMonday(route.query.week) ? route.query.week : currentWeek())

  function changeWeek(value: string) {
    if (isMonday(value)) void router.replace({ query: { ...route.query, week: value } })
  }

  return { weekStart, changeWeek }
}
