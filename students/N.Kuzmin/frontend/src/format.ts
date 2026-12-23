import type { BaseUnit, Diet, Meal, Unit } from './types'

const numberFormatter = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 3 })
const moneyFormatter = new Intl.NumberFormat('ru-RU', {
  style: 'currency', currency: 'RUB', minimumFractionDigits: 2, maximumFractionDigits: 2,
})
const wholeNumberFormatter = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 0 })
const pluralRules = new Intl.PluralRules('ru-RU')

export const mealLabels: Record<Meal, string> = { breakfast: 'Завтрак', lunch: 'Обед', dinner: 'Ужин' }
export const meals = Object.keys(mealLabels) as Meal[]
export const dietLabels: Record<Diet, string> = { any: 'Обычное', vegetarian: 'Вегетарианское', vegan: 'Веганское' }
export const unitLabels: Record<Unit, string> = { g: 'г', kg: 'кг', ml: 'мл', l: 'л', pcs: 'шт.' }
export const inputUnits: Record<BaseUnit, Unit[]> = { g: ['g', 'kg'], ml: ['ml', 'l'], pcs: ['pcs'] }

export function numberText(value: string | number): string {
  return wholeNumberFormatter.format(Math.round(Number(value)))
}

export function quantityText(value: string | number, unit: Unit): string {
  const amount = Number(value)
  if (unit === 'g' && amount >= 1000) return `${numberFormatter.format(amount / 1000)} кг`
  if (unit === 'ml' && amount >= 1000) return `${numberFormatter.format(amount / 1000)} л`
  return `${numberFormatter.format(amount)} ${unitLabels[unit]}`
}

export function money(value: string | number): string {
  return moneyFormatter.format(Number(value))
}

export function approxMoney(value: string | number): string {
  return `≈ ${wholeNumberFormatter.format(Math.round(Number(value)))} ₽`
}

export function plural(count: number, one: string, few: string, many: string): string {
  return `${count} ${pluralRules.select(count) === 'one' ? one : pluralRules.select(count) === 'few' ? few : many}`
}

export function servingsText(count: number): string {
  return plural(count, 'порция', 'порции', 'порций')
}

export function decimalInput(value: string): string {
  return value.trim().replace(',', '.')
}
