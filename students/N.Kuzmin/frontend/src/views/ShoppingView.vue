<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ArrowRight, Check, CircleCheck, Clipboard, LoaderCircle, Plus, Printer, ShoppingBasket, Wallet } from '@lucide/vue'
import { api, errorMessage } from '../api'
import { useWeekDate } from '../dates'
import { money, plural, quantityText, servingsText } from '../format'
import type { CustomShoppingItem, ShoppingItem } from '../types'
import { useResource } from '../useResource'
import PageNotice from '../components/PageNotice.vue'
import WeekPicker from '../components/WeekPicker.vue'

const { weekStart, changeWeek } = useWeekDate()
const { data: shopping, loading, error, reload } = useResource((signal) => api.shopping(weekStart.value, signal))
const pending = ref<number | 'custom' | null>(null)
const actionError = ref('')
const feedback = ref('')
const customName = ref('')
const customItems = computed(() => shopping.value?.custom_items ?? [])
const groups = computed(() => {
  const items = shopping.value?.items ?? []
  return [
    { key: 'todo', name: 'Нужно купить', items: items.filter((item) => Number(item.remaining) > 0) },
    { key: 'done', name: 'Уже куплено', items: items.filter((item) => Number(item.purchased_quantity) > 0) },
    { key: 'stock', name: 'Учтено из запасов', items: items.filter((item) => Number(item.to_buy) === 0 && Number(item.purchased_quantity) === 0) },
  ]
})
const todoCount = computed(() => groups.value[0].items.length + customItems.value.filter((item) => !item.checked).length)
const boughtCount = computed(() => groups.value[1].items.length + customItems.value.filter((item) => item.checked).length)
const itemProgress = computed(() => {
  const total = todoCount.value + boughtCount.value
  return total ? Math.round(boughtCount.value / total * 100) : 0
})
watch(weekStart, () => { actionError.value = ''; feedback.value = ''; customName.value = '' })

function category(name: string): string {
  const value = name.toLocaleLowerCase('ru')
  if (/молок|йогурт|сливк|сыр|яйц/.test(value)) return 'Молочное и яйца'
  if (/куриц|лосос|рыб|говядин|мяс/.test(value)) return 'Мясо и рыба'
  if (/ягод|банан|лимон|огур|томат|помидор|шпинат|лук|морков|брокколи/.test(value)) return 'Овощи и фрукты'
  if (/нут|чечевиц|фасол|консерв/.test(value)) return 'Бакалея и консервы'
  if (/овсян|греч|рис|булгур|макарон/.test(value)) return 'Крупы и макароны'
  return 'Прочее'
}

function categoryGroups(items: ShoppingItem[]) {
  const buckets = new Map<string, ShoppingItem[]>()
  for (const item of items) {
    const label = category(item.name)
    buckets.set(label, [...(buckets.get(label) ?? []), item])
  }
  return [...buckets.entries()].map(([name, rows]) => ({ name, items: rows }))
}

function packLabel(item: ShoppingItem, remaining = false): string {
  const count = remaining ? item.remaining_package_count : item.package_count
  if (!count || !item.package_count) return 'Упаковка не нужна'
  const size = Number(item.package_quantity) / item.package_count
  if (item.unit === 'pcs' && size === 1) return `${count} шт.`
  return `${count} уп. × ${quantityText(size, item.unit)}`
}

function packRemainder(item: ShoppingItem): string {
  const size = item.package_count ? Number(item.package_quantity) / item.package_count : 0
  const leftover = Math.max(0, item.remaining_package_count * size - Number(item.remaining))
  return leftover > 0 ? `Останется ${quantityText(leftover, item.unit)}` : ''
}

function onRowClick(event: MouseEvent, item: ShoppingItem, key: string) {
  const target = event.target as HTMLElement
  if (key !== 'stock' && !target.closest('button, a, summary, input')) void toggle(item, key === 'todo')
}

async function toggle(item: ShoppingItem, purchased: boolean) {
  if (pending.value !== null) return
  pending.value = item.ingredient_id
  actionError.value = ''
  feedback.value = ''
  const start = weekStart.value
  try {
    const updated = await api.setPurchased(start, item.ingredient_id, purchased)
    if (weekStart.value === start) shopping.value = updated
  } catch (cause) {
    actionError.value = errorMessage(cause)
  } finally {
    pending.value = null
  }
}

async function saveCustomItem(item?: CustomShoppingItem, remove = false) {
  const name = customName.value.trim()
  if ((!item && !name) || !shopping.value || pending.value !== null) return
  const start = weekStart.value
  pending.value = 'custom'
  actionError.value = ''
  feedback.value = ''
  try {
    let updated: CustomShoppingItem[]
    if (!item) {
      const added = await api.addCustomItem(start, name)
      updated = [...customItems.value, added]
    } else if (remove) {
      await api.removeCustomItem(start, item.id)
      updated = customItems.value.filter(row => row.id !== item.id)
    } else {
      const saved = await api.checkCustomItem(start, item.id, !item.checked)
      updated = customItems.value.map(row => row.id === saved.id ? saved : row)
    }
    if (weekStart.value !== start) return
    shopping.value = { ...shopping.value, custom_items: updated }
    if (!item) customName.value = ''
  } catch (cause) {
    if (weekStart.value === start) actionError.value = errorMessage(cause)
  } finally {
    pending.value = null
  }
}

function copyList() {
  const rows = [
    ...groups.value.flatMap((group) => group.items.map((item) => `${group.key === 'todo' ? '[ ]' : '[x]'} ${item.name} — ${group.key === 'stock' ? quantityText(item.in_pantry, item.unit) : group.key === 'done' ? `Куплено ${item.purchased_package_count} уп.` : packLabel(item, true)}`)),
    ...customItems.value.map((item) => `${item.checked ? '[x]' : '[ ]'} ${item.name}`),
  ]
  void navigator.clipboard.writeText(rows.join('\n')).then(() => { feedback.value = 'Список скопирован.' }).catch(() => {
    feedback.value = 'Копирование недоступно в этом браузере.'
  })
}

function printList() {
  window.print()
}
</script>

<template>
  <div class="page shopping-page">
    <header class="page-heading">
      <div><h1>Список покупок</h1><p>Потребность из рецептов минус домашние запасы. Отметка покупки сразу добавляет упаковку в запасы, а снятие отметки отменяет это изменение.</p></div>
      <WeekPicker :week-start="weekStart" :disabled="pending !== null" @change="changeWeek" />
    </header>
    <PageNotice v-if="loading || error" :loading="loading" :error="error" text="Собираем список…" @retry="reload" />
    <template v-else-if="shopping">
      <p v-if="actionError" class="error-message" role="alert">{{ actionError }}</p>
      <div v-if="!shopping.items.length && !customItems.length" class="empty-state">
        <span class="empty-icon"><ShoppingBasket :size="28" :stroke-width="1.6" /></span>
        <h2>Покупок пока нет</h2><p>Добавьте блюда в меню недели или свою позицию. Отметьте, что уже есть дома, и мы вычтем это из списка.</p>
        <RouterLink class="button primary" :to="{ name: 'week', query: { week: weekStart } }">Открыть меню <ArrowRight :size="17" /></RouterLink>
        <form class="custom-item-form shopping-empty-custom" @submit.prevent="saveCustomItem()">
          <label class="sr-only" for="custom-shopping-empty">Своя позиция</label>
          <input id="custom-shopping-empty" v-model="customName" :disabled="pending !== null" maxlength="120" required placeholder="Добавить свою позицию" />
          <button type="submit" class="button primary" :disabled="pending !== null"><Plus :size="17" /> Добавить</button>
        </form>
      </div>
      <template v-else>
        <div class="shopping-actions">
          <form class="custom-item-form" @submit.prevent="saveCustomItem()">
            <label class="sr-only" for="custom-shopping-item">Своя позиция</label>
            <input id="custom-shopping-item" v-model="customName" :disabled="pending !== null" maxlength="120" required placeholder="Добавить свою позицию" />
            <button type="submit" class="button primary" :disabled="pending !== null"><Plus :size="17" /> Добавить</button>
          </form>
          <div class="shopping-tools">
            <button type="button" class="button secondary" @click="copyList"><Clipboard :size="17" /> Копировать список</button>
            <button type="button" class="button secondary" @click="printList"><Printer :size="17" /> Печать</button>
          </div>
        </div>
        <div class="shopping-layout">
          <div class="shopping-groups">
            <p v-if="feedback" class="inline-success" role="status">{{ feedback }}</p>
            <div v-if="!todoCount" class="shopping-complete" role="status"><CircleCheck :size="21" /> Всё необходимое куплено или есть дома.</div>
            <section v-for="group in groups.filter((group) => group.items.length)" :key="group.key" class="panel shopping-group" :class="`group-${group.key}`" :aria-label="group.name">
              <header class="panel-heading"><h2>{{ group.name }}</h2><span class="group-count">{{ group.items.length }}</span></header>
              <section v-for="categoryGroup in categoryGroups(group.items)" :key="categoryGroup.name" class="shopping-category">
                <h3>{{ categoryGroup.name }}</h3>
                <ul>
                  <li v-for="item in categoryGroup.items" :key="item.ingredient_id" class="shopping-row" :class="{ 'row-done': item.purchased }" @click="onRowClick($event, item, group.key)">
                    <button
                      v-if="group.key !== 'stock'" type="button" class="shopping-check" :class="{ checked: group.key === 'done' }" :aria-pressed="group.key === 'done'"
                      :aria-label="group.key === 'done' ? `Снять отметку: ${item.name}` : `Отметить покупку: ${item.name}`" :disabled="pending !== null" @click.stop="toggle(item, group.key === 'todo')"
                    >
                      <LoaderCircle v-if="pending === item.ingredient_id" :size="17" class="spinner" />
                      <Check v-else-if="group.key === 'done'" :size="17" />
                    </button>
                    <span v-else class="shopping-stock-icon" aria-hidden="true"><Check :size="17" /></span>
                    <div class="shopping-item-copy">
                      <strong>{{ item.name }}</strong>
                      <span v-if="group.key === 'done'" class="stock-reconciliation">
                        Куплено {{ item.purchased_package_count }} уп. · {{ quantityText(item.purchased_quantity, item.unit) }}
                        <template v-if="item.purchased_unpriced && item.purchased_cost !== null"> · часть цен неизвестна</template>
                      </span>
                      <span v-else-if="group.key === 'todo'" class="stock-reconciliation">Нужно {{ quantityText(item.required, item.unit) }} · учтено {{ quantityText(Math.max(0, Number(item.required) - Number(item.remaining)), item.unit) }} · купить {{ quantityText(item.remaining, item.unit) }}</span>
                      <span v-else class="stock-reconciliation">Учтено {{ quantityText(item.in_pantry, item.unit) }}</span>
                      <details v-if="item.sources.length" class="shopping-sources">
                        <summary>{{ plural(item.sources.length, 'источник', 'источника', 'источников') }}</summary>
                        <ul>
                          <li v-for="(source, index) in item.sources" :key="`${source.recipe_title}-${index}`">
                            <span>{{ source.recipe_title }} · {{ servingsText(source.servings) }}</span>
                            <strong>{{ quantityText(source.quantity, item.unit) }}</strong>
                          </li>
                        </ul>
                      </details>
                    </div>
                    <span class="shopping-quantity">{{ group.key === 'stock' ? quantityText(item.in_pantry, item.unit) : group.key === 'done' ? `${item.purchased_package_count} уп.` : packLabel(item, true) }}<small v-if="group.key === 'todo' && packRemainder(item)">{{ packRemainder(item) }}</small></span>
                    <span v-if="group.key !== 'stock'" class="shopping-cost">{{ (group.key === 'todo' ? item.remaining_cost : item.purchased_cost) === null ? 'Цена неизвестна' : `≈ ${money((group.key === 'todo' ? item.remaining_cost : item.purchased_cost)!)}` }}</span>
                  </li>
                </ul>
              </section>
            </section>
            <section v-if="customItems.length" class="panel shopping-group">
              <header class="panel-heading"><h2>Свои позиции</h2><span class="group-count">{{ customItems.length }}</span></header>
              <ul><li v-for="item in customItems" :key="item.id" class="custom-shopping-row" :class="{ 'row-done': item.checked }">
                  <button type="button" class="shopping-check" :class="{ checked: item.checked }" :aria-pressed="item.checked" :aria-label="item.checked ? `Снять отметку: ${item.name}` : `Отметить покупку: ${item.name}`" :disabled="pending !== null" @click="saveCustomItem(item)"><Check v-if="item.checked" :size="17" /></button>
                  <span>{{ item.name }}</span><button type="button" class="icon-button remove-custom" :aria-label="`Удалить ${item.name}`" :disabled="pending !== null" @click="saveCustomItem(item, true)">×</button>
              </li></ul>
            </section>
          </div>
          <aside class="shopping-aside">
            <section class="panel basket-summary">
              <div class="panel-heading"><h2><Wallet :size="19" :stroke-width="1.7" /> К оплате</h2></div>
              <strong class="basket-total">{{ money(shopping.remaining_total) }}</strong>
              <dl class="basket-breakdown">
                <div><dt>Всего за неделю</dt><dd>{{ money(shopping.weekly_total) }}</dd></div>
                <div><dt>По рецептам без остатков упаковок</dt><dd>{{ money(shopping.estimated_total) }}</dd></div>
                <div><dt>Куплено на</dt><dd>{{ money(shopping.purchased_total) }}</dd></div>
                <div v-if="shopping.budget !== null"><dt>Лимит недели</dt><dd>{{ money(shopping.budget) }}</dd></div>
                <div v-if="shopping.over_budget && shopping.budget !== null" class="over-budget"><dt>Превышение</dt><dd>{{ money(Number(shopping.weekly_total) - Number(shopping.budget)) }}</dd></div>
              </dl>
              <p v-if="Number(shopping.package_total) > Number(shopping.estimated_total)" class="basket-leftover-note">При покупке по текущим ценам и фасовке на остатки упаковок приходится {{ money(Number(shopping.package_total) - Number(shopping.estimated_total)) }}.</p>
              <p v-if="customItems.length" class="muted">Свои позиции в стоимость не входят.</p>
              <p v-if="shopping.unpriced_items" class="muted">Нет цены для {{ plural(shopping.unpriced_items, 'позиции', 'позиций', 'позиций') }}.</p>
              <div v-if="todoCount + boughtCount" class="basket-progress">
                <label for="shopping-completion">Куплено позиций: {{ boughtCount }} из {{ todoCount + boughtCount }}</label>
                <progress id="shopping-completion" :value="itemProgress" max="100" />
              </div>
              <RouterLink class="text-link" :to="{ name: 'pantry', query: { week: weekStart } }">Управлять запасами <ArrowRight :size="16" /></RouterLink>
            </section>
          </aside>
        </div>
      </template>
    </template>
  </div>
</template>
