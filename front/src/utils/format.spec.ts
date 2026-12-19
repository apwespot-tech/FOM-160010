import { describe, expect, it } from 'vitest'

import {
  daysAgoISO,
  formatDate,
  formatDateLabel,
  formatDateLong,
  formatDays,
  formatKm,
  formatLPer100,
  formatMoney,
  formatNumber,
  formatPercent,
  formatVolume,
  initials,
  parseNumberInput,
  plural,
  todayISO,
  toISODate,
} from '@/utils/format'

function plain(value: string): string {
  return value.replace(/[\u00A0\u202F]/g, ' ')
}

describe('format helpers', () => {
  it('formats money in rubles without losing kopecks', () => {
    expect(plain(formatMoney(15970))).toBe('15 970 ₽')
    expect(plain(formatMoney(1234.5))).toBe('1 234,5 ₽')
    expect(formatMoney(null)).toBe('—')
  })

  it('formats mileage, volume and consumption', () => {
    expect(plain(formatKm(11500))).toBe('11 500 км')
    expect(plain(formatVolume(45.5))).toBe('45,5 л')
    expect(plain(formatLPer100(7.52))).toBe('7,52 л/100 км')
    expect(formatKm(null)).toBe('—')
  })

  it('formats numbers and percentages', () => {
    expect(plain(formatNumber(1234.567))).toBe('1 234,57')
    expect(formatPercent(43.8)).toBe('43,8%')
    expect(formatPercent(320.3, true)).toBe('+320,3%')
    expect(formatPercent(0, true)).toBe('0%')
    expect(formatPercent(null)).toBe('—')
  })

  it('formats dates without timezone shifts', () => {
    expect(formatDate('2026-12-19')).toBe('19.12.2026')
    expect(formatDateLabel('2026-12-19')).toBe('19 дек 2026')
    expect(formatDateLabel('2026-12-19', false)).toBe('19 дек')
    expect(formatDateLong('2026-01-05')).toBe('5 января 2026')
    expect(formatDate(null)).toBe('—')
    // A date near midnight must stay on the same calendar day regardless of TZ.
    expect(formatDate('2026-12-31T23:30:00+03:00')).toBe('31.12.2026')
  })

  it('converts local dates to ISO', () => {
    expect(toISODate(new Date(2026, 0, 5))).toBe('2026-01-05')
    expect(todayISO()).toMatch(/^\d{4}-\d{2}-\d{2}$/)
    expect(daysAgoISO(0)).toBe(todayISO())
    expect(daysAgoISO(1) < todayISO()).toBe(true)
  })

  it('declines Russian nouns correctly', () => {
    expect(plural(1, 'день', 'дня', 'дней')).toBe('день')
    expect(plural(2, 'день', 'дня', 'дней')).toBe('дня')
    expect(plural(5, 'день', 'дня', 'дней')).toBe('дней')
    expect(plural(11, 'день', 'дня', 'дней')).toBe('дней')
    expect(plural(21, 'день', 'дня', 'дней')).toBe('день')
    expect(plain(formatDays(12))).toBe('12 дней')
  })

  it('parses decimal inputs with comma or dot', () => {
    expect(parseNumberInput('45,5')).toBe(45.5)
    expect(parseNumberInput(' 1 234.75 ')).toBe(1234.75)
    expect(parseNumberInput('')).toBeNull()
    expect(parseNumberInput('abc')).toBeNull()
    expect(parseNumberInput(null)).toBeNull()
  })

  it('builds initials for the avatar', () => {
    expect(initials('Алексей Петров')).toBe('АП')
    expect(initials('  анна ')).toBe('А')
    expect(initials('')).toBe('А')
  })
})
