const numberFormatter = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 2 })
const integerFormatter = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 0 })
const moneyFormatter = new Intl.NumberFormat('ru-RU', {
  style: 'currency',
  currency: 'RUB',
  minimumFractionDigits: 0,
  maximumFractionDigits: 2,
})

const MONTHS_SHORT = [
  'янв',
  'фев',
  'мар',
  'апр',
  'май',
  'июн',
  'июл',
  'авг',
  'сен',
  'окт',
  'ноя',
  'дек',
]
const MONTHS_LONG = [
  'января',
  'февраля',
  'марта',
  'апреля',
  'мая',
  'июня',
  'июля',
  'августа',
  'сентября',
  'октября',
  'ноября',
  'декабря',
]

export function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return numberFormatter.format(value)
}

export function formatInteger(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return integerFormatter.format(value)
}

export function formatMoney(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return moneyFormatter.format(value)
}

export function formatKm(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—'
  return `${formatInteger(value)} км`
}

export function formatVolume(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—'
  return `${formatNumber(value)} л`
}

export function formatLPer100(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—'
  return `${formatNumber(value)} л/100 км`
}

export function formatPercent(value: number | null | undefined, signed = false): string {
  if (value === null || value === undefined) return '—'
  const sign = signed && value > 0 ? '+' : ''
  return `${sign}${numberFormatter.format(value)}%`
}

function parseDateParts(iso: string): [number, number, number] | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso)
  if (!match) return null
  return [Number(match[1]), Number(match[2]), Number(match[3])]
}

/** dd.mm.yyyy */
export function formatDate(iso: string | null | undefined): string {
  if (!iso) return '—'
  const parts = parseDateParts(iso)
  if (!parts) return iso
  const [year, month, day] = parts
  return `${String(day).padStart(2, '0')}.${String(month).padStart(2, '0')}.${year}`
}

/** 19 дек 2026 */
export function formatDateLabel(iso: string | null | undefined, withYear = true): string {
  if (!iso) return '—'
  const parts = parseDateParts(iso)
  if (!parts) return iso
  const [year, month, day] = parts
  const base = `${day} ${MONTHS_SHORT[month - 1]}`
  return withYear ? `${base} ${year}` : base
}

/** 19 декабря 2026 */
export function formatDateLong(iso: string | null | undefined): string {
  if (!iso) return '—'
  const parts = parseDateParts(iso)
  if (!parts) return iso
  const [year, month, day] = parts
  return `${day} ${MONTHS_LONG[month - 1]} ${year}`
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return new Intl.DateTimeFormat('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}

export function toISODate(date: Date): string {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

export function todayISO(): string {
  return toISODate(new Date())
}

export function daysAgoISO(days: number): string {
  const date = new Date()
  date.setDate(date.getDate() - days)
  return toISODate(date)
}

export function daysFromNowISO(days: number): string {
  return daysAgoISO(-days)
}

export function plural(count: number, one: string, few: string, many: string): string {
  const abs = Math.abs(count) % 100
  const last = abs % 10
  if (abs > 10 && abs < 20) return many
  if (last > 1 && last < 5) return few
  if (last === 1) return one
  return many
}

export function formatDays(count: number): string {
  return `${formatInteger(count)} ${plural(count, 'день', 'дня', 'дней')}`
}

export function formatKmWord(count: number): string {
  return `${formatInteger(count)} км`
}

export function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean)
  if (parts.length === 0) return 'А'
  return parts
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('')
}

/** Parse a decimal form field; returns null for an empty string. */
export function parseNumberInput(value: string | number | null | undefined): number | null {
  if (value === null || value === undefined) return null
  if (typeof value === 'number') return Number.isFinite(value) ? value : null
  const normalized = value.replace(/\s/g, '').replace(',', '.')
  if (!normalized) return null
  const parsed = Number(normalized)
  return Number.isFinite(parsed) ? parsed : null
}
