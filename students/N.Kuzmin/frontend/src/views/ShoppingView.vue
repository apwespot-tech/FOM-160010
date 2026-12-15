<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ArrowRight, Check, CircleCheck, LoaderCircle, ShoppingBasket, Wallet } from '@lucide/vue'
import { api, errorMessage } from '../api'
import { useWeekDate } from '../dates'
import { money, plural, quantityText } from '../format'
import type { ShoppingItem } from '../types'
import { useResource } from '../useResource'
import PageNotice from '../components/PageNotice.vue'
import WeekPicker from '../components/WeekPicker.vue'

const { weekStart, changeWeek } = useWeekDate()
const { data: shopping, loading, error, reload } = useResource((signal) => api.shopping(weekStart.value, signal))
const pending = ref<number | null>(null)
const actionError = ref('')
const groups = computed(() => {
  const items = shopping.value?.items ?? []
  return [
    { key: 'todo', name: 'Нужно купить', items: items.filter((item) => Number(item.to_buy) > 0 && !item.purchased) },
    { key: 'done', name: 'Уже куплено', items: items.filter((item) => Number(item.to_buy) > 0 && item.purchased) },
    { key: 'stock', name: 'Есть дома', items: items.filter((item) => Number(item.to_buy) === 0) },
  ]
})
const todoCount = computed(() => groups.value[0].items.length)
const completion = computed(() => {
  const total = todoCount.value + groups.value[1].items.length
  return total ? Math.round(groups.value[1].items.length / total * 100) : 0
})
watch(weekStart, () => { actionError.value = '' })

async function toggle(item: ShoppingItem) {
  if (pending.value !== null) return
  pending.value = item.ingredient_id
  actionError.value = ''
  const start = weekStart.value
  try {
    const updated = await api.setPurchased(start, item.ingredient_id, !item.purchased)
    if (weekStart.value === start) shopping.value = updated
  } catch (cause) {
    actionError.value = errorMessage(cause)
  } finally {
    pending.value = null
  }
}
</script>

<template>
  <div class="page shopping-page">
    <header class="page-heading">
      <div><h1>Список покупок</h1><p>Ингредиенты из меню с учётом домашних запасов.</p></div>
      <WeekPicker :week-start="weekStart" :disabled="pending !== null" @change="changeWeek" />
    </header>
    <PageNotice v-if="loading || error" :loading="loading" :error="error" text="Собираем список…" @retry="reload" />
    <template v-else-if="shopping">
      <div v-if="!shopping.items.length" class="empty-state">
        <span class="empty-icon"><ShoppingBasket :size="28" :stroke-width="1.6" /></span>
        <h2>Покупок пока нет</h2><p>Добавьте блюда в меню недели, и список появится здесь.</p>
        <RouterLink class="button primary" :to="{ name: 'week', query: { week: weekStart } }">Открыть меню <ArrowRight :size="17" /></RouterLink>
      </div>
      <template v-else>
        <div class="shopping-layout">
          <div class="shopping-groups">
            <p v-if="actionError" class="error-message" role="alert">{{ actionError }}</p>
            <div v-if="!todoCount" class="shopping-complete" role="status"><CircleCheck :size="21" /> Всё необходимое уже есть.</div>
            <section v-for="group in groups.filter((group) => group.items.length)" :key="group.key" class="panel shopping-group" :class="`group-${group.key}`" :aria-label="group.name">
              <header class="panel-heading"><h2>{{ group.name }}</h2><span class="group-count">{{ group.items.length }}</span></header>
              <ul>
                <li v-for="item in group.items" :key="item.ingredient_id" class="shopping-row">
                  <button
                    v-if="group.key !== 'stock'" type="button" class="shopping-check" :class="{ checked: item.purchased }" :aria-pressed="item.purchased"
                    :aria-label="item.purchased ? `Снять отметку: ${item.name}` : `Отметить покупку: ${item.name}`" :disabled="pending !== null" @click="toggle(item)"
                  >
                    <LoaderCircle v-if="pending === item.ingredient_id" :size="16" class="spinner" />
                    <Check v-else-if="item.purchased" :size="16" />
                  </button>
                  <span v-else class="shopping-stock-icon" aria-hidden="true"><Check :size="16" /></span>
                  <div class="shopping-item-copy">
                    <strong>{{ item.name }}</strong>
                    <span v-if="group.key === 'stock'" class="muted">Требуется {{ quantityText(item.required, item.unit) }}</span>
                    <span v-else-if="Number(item.in_pantry) > 0 || (!item.purchased && Number(item.purchased_quantity) > 0)" class="muted">
                      <template v-if="Number(item.in_pantry) > 0">Дома {{ quantityText(item.in_pantry, item.unit) }}</template>
                      <template v-if="!item.purchased && Number(item.purchased_quantity) > 0">{{ Number(item.in_pantry) > 0 ? ' · ' : '' }}Куплено {{ quantityText(item.purchased_quantity, item.unit) }}</template>
                    </span>
                  </div>
                  <span class="shopping-quantity">{{ quantityText(group.key === 'todo' ? item.remaining : group.key === 'stock' ? item.in_pantry : item.to_buy, item.unit) }}</span>
                  <span v-if="group.key !== 'stock'" class="shopping-cost">{{ (group.key === 'todo' ? item.remaining_cost : item.estimated_cost) === null ? 'Цена неизвестна' : money((group.key === 'todo' ? item.remaining_cost : item.estimated_cost)!) }}</span>
                </li>
              </ul>
            </section>
          </div>
          <aside class="shopping-aside">
            <section class="panel basket-summary">
              <div class="panel-heading"><h2><Wallet :size="19" :stroke-width="1.7" /> Стоимость корзины</h2></div>
              <strong class="basket-total">{{ money(shopping.estimated_total) }}</strong>
              <p v-if="shopping.unpriced_items" class="muted">Цены нет для {{ plural(shopping.unpriced_items, 'позиции', 'позиций', 'позиций') }}.</p>
              <dl class="basket-breakdown">
                <div><dt>Осталось купить</dt><dd>{{ money(shopping.remaining_total) }}</dd></div>
                <div v-if="shopping.budget !== null"><dt>Бюджет</dt><dd>{{ money(shopping.budget) }}</dd></div>
                <div v-if="shopping.over_budget && shopping.budget !== null" class="over-budget"><dt>Превышение</dt><dd>{{ money(Number(shopping.estimated_total) - Number(shopping.budget)) }}</dd></div>
              </dl>
              <div v-if="todoCount + groups[1].items.length" class="basket-progress">
                <label for="shopping-completion">{{ groups[1].items.length }} из {{ todoCount + groups[1].items.length }} куплено</label>
                <progress id="shopping-completion" :value="completion" max="100" />
              </div>
              <RouterLink class="text-link" :to="{ name: 'pantry', query: { week: weekStart } }">Обновить запасы <ArrowRight :size="16" /></RouterLink>
            </section>
          </aside>
        </div>
      </template>
    </template>
  </div>
</template>
