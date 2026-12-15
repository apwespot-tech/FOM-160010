<script setup lang="ts">
import { computed, defineAsyncComponent, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowRight, Pencil, Plus, ShoppingBasket, SlidersHorizontal, Sparkles, TriangleAlert, Wallet } from '@lucide/vue'
import { api } from '../api'
import { dateIso, dateLabel, useWeekDate, weekDates } from '../dates'
import { mealLabels, meals, money, numberText, plural, servingsText } from '../format'
import type { Meal, WeekPlan } from '../types'
import { useResource } from '../useResource'
import MealIcon from '../components/MealIcon.vue'
import MealEditor from '../components/MealEditor.vue'
import PageNotice from '../components/PageNotice.vue'
import WeekPicker from '../components/WeekPicker.vue'
import WeekSettings from '../components/WeekSettings.vue'

const route = useRoute()
const AssistantPanel = defineAsyncComponent(() => import('../components/AssistantPanel.vue'))
const { weekStart, changeWeek } = useWeekDate()
const days = computed(() => weekDates(weekStart.value))
const today = dateIso(new Date())
const selectedDate = ref(weekStart.value)
const editingMeal = ref<Meal | null>(null)
const showSettings = ref(false)
const showAssistant = ref(false)
const { data: plan, loading, error, reload } = useResource((signal) => api.week(weekStart.value, signal))

const selectedMeals = computed(() => plan.value?.entries.filter((entry) => entry.date === selectedDate.value) ?? [])
const mealRows = computed(() => meals.map((meal) => ({
  meal, entry: selectedMeals.value.find((entry) => entry.meal === meal),
})))
const currentlyEditing = computed(() => selectedMeals.value.find((entry) => entry.meal === editingMeal.value))
const totalServings = computed(() => plan.value?.entries.reduce((sum, entry) => sum + entry.servings, 0) ?? 0)
const counts = computed(() => {
  const result = new Map<string, number>()
  for (const entry of plan.value?.entries ?? []) result.set(entry.date, (result.get(entry.date) ?? 0) + 1)
  return result
})

watch([weekStart, () => route.query.day], ([start, target]) => {
  selectedDate.value = typeof target === 'string' && days.value.includes(target) ? target
    : days.value.includes(today) ? today : start
  editingMeal.value = null
  showSettings.value = false
  showAssistant.value = false
}, { immediate: true })

function updatePlan(updated: WeekPlan) {
  plan.value = updated
  editingMeal.value = null
  showSettings.value = false
  showAssistant.value = false
}
</script>

<template>
  <div class="page week-page">
    <header class="page-heading week-heading">
      <div>
        <h1>Меню недели</h1>
        <p v-if="plan?.entries.length && !loading">{{ plural(plan.entries.length, 'блюдо', 'блюда', 'блюд') }} · {{ servingsText(totalServings) }}</p>
        <p v-else>Запланируйте блюда и соберите покупки на неделю.</p>
      </div>
      <WeekPicker :week-start="weekStart" @change="changeWeek" />
    </header>

    <PageNotice v-if="loading || error" :loading="loading" :error="error" text="Загружаем меню…" @retry="reload" />
    <template v-else-if="plan">
      <section v-if="!plan.entries.length" class="week-hero">
        <div class="week-hero-content">
          <h2>Что будем готовить?</h2>
          <p>Меню пока пустое. Добавьте любимый рецепт или доверьте подбор помощнику.</p>
          <div class="hero-actions">
            <RouterLink class="button hero-primary" :to="{ name: 'recipes', query: { week: weekStart } }">Выбрать рецепт <ArrowRight :size="17" /></RouterLink>
            <button type="button" class="button hero-secondary" @click="showAssistant = true"><Sparkles :size="17" /> Помощник</button>
          </div>
        </div>
      </section>

      <div class="day-strip" aria-label="Дни недели">
        <button
          v-for="date in days"
          :key="date"
          type="button"
          :aria-pressed="date === selectedDate"
          :aria-label="dateLabel(date, { weekday: 'long', month: 'long', day: 'numeric' })"
          class="day-tile"
          :class="{ 'day-today': date === today }"
          @click="selectedDate = date"
        >
          <span class="day-tile-weekday">{{ dateLabel(date, { weekday: 'short' }) }}</span>
          <strong>{{ dateLabel(date, { day: 'numeric' }) }}</strong>
          <span v-if="counts.has(date)" class="day-planned" :title="plural(counts.get(date) ?? 0, 'блюдо', 'блюда', 'блюд')">{{ counts.get(date) }}</span>
        </button>
      </div>

      <div class="planner-layout">
        <section class="panel day-panel" :aria-label="`Меню на ${dateLabel(selectedDate, { weekday: 'long', day: 'numeric', month: 'long' })}`">
          <div class="panel-heading">
            <h2 class="date-heading">{{ dateLabel(selectedDate, { weekday: 'long', day: 'numeric', month: 'long' }) }}</h2>
            <button v-if="plan.entries.length" type="button" class="button small secondary" @click="showAssistant = true"><Sparkles :size="17" /> Помощник</button>
          </div>
          <ul class="meals-list">
            <li v-for="{ meal, entry } in mealRows" :key="meal" class="meal-row" :class="{ 'meal-filled': entry }">
              <MealIcon :meal="meal" />
              <div class="meal-copy">
                <span :class="{ 'meal-label': entry }">{{ mealLabels[meal] }}</span>
                <template v-if="entry">
                  <RouterLink :to="{ name: 'recipe', params: { id: entry.recipe.id }, query: { week: weekStart } }" class="meal-title">{{ entry.recipe.title }}</RouterLink>
                  <small class="muted">{{ servingsText(entry.servings) }} · {{ entry.recipe.minutes }} мин</small>
                </template>
              </div>
              <button
                type="button"
                class="button small meal-edit"
                :class="entry ? 'ghost' : 'secondary'"
                :aria-label="entry ? `Изменить блюдо: ${mealLabels[meal].toLowerCase()}` : `Добавить блюдо: ${mealLabels[meal].toLowerCase()}`"
                @click="editingMeal = meal"
              >
                <Pencil v-if="entry" :size="17" /><Plus v-else :size="17" />
                <span>{{ entry ? 'Изменить' : 'Добавить' }}</span>
              </button>
              <p v-for="violation in plan.violations.filter((item) => item.entry_id === entry?.id)" :key="violation.reason" class="meal-warning">
                <TriangleAlert :size="15" />{{ violation.reason === 'diet' ? 'Не подходит под выбранный тип питания' : 'Содержит исключённый продукт' }}
              </p>
            </li>
          </ul>
        </section>

        <aside class="planner-aside" aria-label="Сводка недели">
          <section class="panel budget-panel">
            <div class="panel-heading">
              <h2><Wallet :size="18" :stroke-width="1.7" /> Бюджет недели</h2>
              <button type="button" class="icon-button" aria-label="Настройки недели" title="Настройки недели" @click="showSettings = true"><SlidersHorizontal :size="18" /></button>
            </div>
            <strong v-if="plan.budget !== null" class="budget-amount">{{ money(plan.budget) }}</strong>
            <p v-else class="muted">Лимит расходов не задан.</p>
            <RouterLink class="text-link" :to="{ name: 'shopping', query: { week: weekStart } }"><ShoppingBasket :size="17" /> К списку покупок <ArrowRight :size="15" /></RouterLink>
          </section>
          <section class="panel nutrition-panel">
            <div class="panel-heading"><h2>Пищевая ценность</h2><span v-if="plan.entries.length" class="muted">За неделю</span></div>
            <template v-if="plan.entries.length">
              <div class="nutrient-energy"><strong>{{ numberText(plan.nutrition.kcal) }}</strong><span>ккал</span></div>
              <dl class="macros">
                <div><dt>Белки</dt><dd>{{ numberText(plan.nutrition.protein) }} г</dd></div>
                <div><dt>Жиры</dt><dd>{{ numberText(plan.nutrition.fat) }} г</dd></div>
                <div><dt>Углеводы</dt><dd>{{ numberText(plan.nutrition.carbs) }} г</dd></div>
              </dl>
              <p v-if="!plan.nutrition.complete" class="muted">Часть пищевой ценности неизвестна.</p>
            </template>
            <p v-else class="muted">Калории и БЖУ появятся после добавления блюд.</p>
          </section>
        </aside>
      </div>

      <MealEditor v-if="editingMeal" :week-start="weekStart" :date="selectedDate" :meal="editingMeal" :entry="currentlyEditing" @close="editingMeal = null" @saved="updatePlan" />
      <WeekSettings v-if="showSettings" :plan="plan" @close="showSettings = false" @saved="updatePlan" />
      <AssistantPanel v-if="showAssistant" :week-start="weekStart" @close="showAssistant = false" @saved="updatePlan" />
    </template>
  </div>
</template>
