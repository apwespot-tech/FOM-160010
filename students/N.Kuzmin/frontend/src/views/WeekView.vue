<script setup lang="ts">
import { computed, defineAsyncComponent, onScopeDispose, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowRight, ChevronDown, CookingPot, Copy, LoaderCircle, Minus, Plus, Sparkles, Trash2, Undo2, Wallet, X } from '@lucide/vue'
import { ApiError, api, errorMessage } from '../api'
import { dateIso, dateLabel, useWeekDate, weekDates } from '../dates'
import { approxMoney, mealLabels, meals, money, numberText, plural, servingsText } from '../format'
import type { Ingredient, Meal, MenuEntry, RecipeDetails, WeekPlan } from '../types'
import { useResource } from '../useResource'
import MealIcon from '../components/MealIcon.vue'
import MealWarnings from '../components/MealWarnings.vue'
import MealEditor from '../components/MealEditor.vue'
import PageNotice from '../components/PageNotice.vue'
import WeekPicker from '../components/WeekPicker.vue'
import WeekSettings from '../components/WeekSettings.vue'
import BaseDialog from '../components/BaseDialog.vue'
import CustomSelect from '../components/CustomSelect.vue'
import { session, setSession } from '../session'

const route = useRoute()
const AssistantPanel = defineAsyncComponent(() => import('../components/AssistantPanel.vue'))
const { weekStart, changeWeek } = useWeekDate()
const days = computed(() => weekDates(weekStart.value))
const today = dateIso(new Date())
const selectedDate = ref(weekStart.value)
const editingDate = ref('')
const editingMeal = ref<Meal | null>(null)
const showSettings = ref(false)
const showAssistant = ref(false)
const nutritionPeriod = ref<'day' | 'week'>('day')
const kcalTargetKey = `mealbasket-kcal-target:${session.value?.user.id}`
const kcalTarget = ref(localStorage.getItem(kcalTargetKey) ?? '')
const householdSize = ref(session.value?.user.household_size ?? 1)
const householdSaving = ref(false)
const copySource = ref('')
const copyTarget = ref('')
const copyError = ref('')
const busySlot = ref('')
const actionError = ref('')
const undoEntry = ref<MenuEntry | null>(null)
const draggedEntry = ref<MenuEntry | null>(null)
const dragTarget = ref('')
let undoTimeout: ReturnType<typeof setTimeout> | null = null
const { data: plan, loading, error, reload } = useResource((signal) => api.week(weekStart.value, signal))
const { data: basket, reload: reloadBasket } = useResource((signal) => api.shopping(weekStart.value, signal))
const recipeStats = ref<Record<number, { servings: number; kcal: number; protein: number; fat: number; carbs: number; complete: boolean; cost: number; costComplete: boolean }>>({})

const totalServings = computed(() => plan.value?.entries.reduce((sum, entry) => sum + entry.servings, 0) ?? 0)
const counts = computed(() => {
  const result = new Map<string, number>()
  for (const entry of plan.value?.entries ?? []) result.set(entry.date, (result.get(entry.date) ?? 0) + 1)
  return result
})
const copyDayOptions = computed(() => days.value.map((date) => ({ value: date, label: sourceDayLabel(date) })))
const copyTargetOptions = computed(() => copyDayOptions.value.map((option) => ({ ...option, disabled: option.value === copySource.value })))
const currentlyEditing = computed(() => plan.value?.entries.find((entry) => entry.date === editingDate.value && entry.meal === editingMeal.value))
const selectedNutrition = computed(() => {
  if (!plan.value) return null
  if (!plan.value.entries.some((entry) => nutritionPeriod.value === 'week' || entry.date === selectedDate.value)) return null
  const total = nutritionPeriod.value === 'week' ? plan.value.nutrition : plan.value.daily_nutrition[selectedDate.value]
  if (!total) return null
  const people = session.value?.user.household_size || 1
  return { kcal: Number(total.kcal) / people, protein: Number(total.protein) / people,
    fat: Number(total.fat) / people, carbs: Number(total.carbs) / people, complete: total.complete }
})
const nutritionTarget = computed(() => {
  const target = Number(kcalTarget.value)
  return Number.isFinite(target) && target > 0 ? target * (nutritionPeriod.value === 'week' ? 7 : 1) : null
})
const nutritionProgress = computed(() => {
  if (!nutritionTarget.value || !selectedNutrition.value) return 0
  return Math.min(100, Math.round(Number(selectedNutrition.value.kcal) / nutritionTarget.value * 100))
})
const purchasedProgress = computed(() => {
  const budget = Number(plan.value?.budget)
  if (!budget || !basket.value) return 0
  return Math.min(100, Math.round(Number(basket.value.purchased_total) / budget * 100))
})

watch([weekStart, () => route.query.day], ([start, target]) => {
  selectedDate.value = typeof target === 'string' && days.value.includes(target) ? target
    : days.value.includes(today) ? today : start
  editingDate.value = ''
  editingMeal.value = null
  showSettings.value = false
  showAssistant.value = false
  actionError.value = ''
  clearUndo()
}, { immediate: true })

watch(copySource, (source) => {
  if (source && copyTarget.value === source) copyTarget.value = days.value.find((day) => day !== source) ?? ''
})

watch(() => (plan.value?.entries ?? []).map((entry) => `${entry.recipe.id}:${entry.servings}:${entry.recipe.title}`).join(','), async (_ids, _old, onCleanup) => {
  const entries = plan.value?.entries ?? []
  const recipeIds = [...new Set(entries.map((entry) => entry.recipe.id))]
  if (!recipeIds.length) { recipeStats.value = {}; return }
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  try {
    const [ingredients, recipes] = await Promise.all([
      api.ingredients(controller.signal),
      Promise.all(recipeIds.map((id) => api.recipe(id, controller.signal))),
    ])
    if (controller.signal.aborted) return
    const ingredientById = new Map(ingredients.map((ingredient) => [ingredient.id, ingredient]))
    recipeStats.value = Object.fromEntries(recipes.map((recipe) => [recipe.id, estimateRecipe(recipe, ingredientById)]))
  } catch {
    if (!controller.signal.aborted) recipeStats.value = {}
  }
}, { immediate: true })

watch(kcalTarget, (value) => localStorage.setItem(kcalTargetKey, value))
watch(() => session.value?.user.household_size, (size) => { householdSize.value = size ?? 1 })

async function saveHousehold() {
  const size = Number(householdSize.value)
  if (!Number.isInteger(size) || size < 1 || size > 100 || !session.value) return
  householdSaving.value = true
  actionError.value = ''
  try {
    const user = await api.setHousehold(size)
    if (session.value) setSession({ token: session.value.token, user })
  } catch (cause) {
    actionError.value = errorMessage(cause)
    householdSize.value = session.value?.user.household_size ?? 1
  } finally { householdSaving.value = false }
}

async function setCooked(entry: MenuEntry) {
  if (busySlot.value) return
  if (!entry.cooked && !window.confirm(`Отметить «${entry.recipe.title}» приготовленным? Ингредиенты будут списаны из запасов.`)) return
  busySlot.value = 'cooking'
  actionError.value = ''
  try {
    updatePlan(await api.setCooked(weekStart.value, entry.date, entry.meal, !entry.cooked))
  } catch (cause) { actionError.value = errorMessage(cause) }
  finally { busySlot.value = '' }
}

function estimateRecipe(recipe: RecipeDetails, ingredientById: Map<number, Ingredient>) {
  let kcal = 0
  let protein = 0
  let fat = 0
  let carbs = 0
  let complete = true
  let cost = 0
  let costComplete = true
  for (const line of recipe.ingredients) {
    const ingredient = ingredientById.get(line.ingredient_id)
    if (!ingredient) continue
    const multiplier = line.unit === 'kg' || line.unit === 'l' ? 1000 : 1
    const amount = Number(line.quantity) * multiplier
    const nutritionScale = ingredient.unit === 'pcs' ? amount : amount / 100
    const values = [ingredient.kcal, ingredient.protein, ingredient.fat, ingredient.carbs]
    if (values.some((value) => value === null)) complete = false
    kcal += Number(ingredient.kcal ?? 0) * nutritionScale
    protein += Number(ingredient.protein ?? 0) * nutritionScale
    fat += Number(ingredient.fat ?? 0) * nutritionScale
    carbs += Number(ingredient.carbs ?? 0) * nutritionScale
    if (ingredient.price !== null) cost += Number(ingredient.price) * amount / Number(ingredient.price_quantity)
    else costComplete = false
  }
  return { servings: recipe.servings, kcal, protein, fat, carbs, complete, cost, costComplete }
}

function statsFor(entry: MenuEntry) {
  const stats = recipeStats.value[entry.recipe.id]
  if (!stats) return null
  return {
    kcal: Math.round(stats.kcal / stats.servings),
    cost: stats.costComplete ? stats.cost / stats.servings : null,
  }
}

function clearUndo() {
  if (undoTimeout) clearTimeout(undoTimeout)
  undoTimeout = null
  undoEntry.value = null
}

function offerUndo(entry: MenuEntry) {
  clearUndo()
  undoEntry.value = entry
  undoTimeout = setTimeout(clearUndo, 6000)
}

onScopeDispose(clearUndo)

function slotFor(date: string, meal: Meal) {
  return plan.value?.entries.find((entry) => entry.date === date && entry.meal === meal)
}

function hasCooked(date: string) {
  return plan.value?.entries.some((entry) => entry.date === date && entry.cooked) ?? false
}

function startDrag(event: DragEvent, entry: MenuEntry) {
  draggedEntry.value = entry
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = 'move'
    event.dataTransfer.setData('text/plain', `${entry.date}/${entry.meal}`)
  }
}

function dragOver(event: DragEvent, date: string, meal: Meal) {
  if (!draggedEntry.value) return
  event.preventDefault()
  if (event.dataTransfer) event.dataTransfer.dropEffect = 'move'
  dragTarget.value = `${date}-${meal}`
}

function finishDrag() {
  draggedEntry.value = null
  dragTarget.value = ''
}

async function dropEntry(date: string, meal: Meal) {
  const entry = draggedEntry.value
  finishDrag()
  if (!entry || busySlot.value) return
  if (entry.date === date && entry.meal === meal) return
  if (slotFor(date, meal)) {
    actionError.value = 'В целевом слоте уже есть блюдо.'
    return
  }
  busySlot.value = 'move'
  actionError.value = ''
  try {
    updatePlan(await api.moveEntry(weekStart.value, entry.date, entry.meal, date, meal))
  } catch (cause) {
    actionError.value = cause instanceof ApiError && cause.status === 409
      ? 'В целевом слоте уже есть блюдо. Перемещение не сохранено.'
      : errorMessage(cause)
  } finally {
    busySlot.value = ''
  }
}

function editSlot(date: string, meal: Meal) {
  editingDate.value = date
  editingMeal.value = meal
}

async function adjustServings(entry: MenuEntry, change: number) {
  const servings = entry.servings + change
  if (servings < 1 || servings > 100 || busySlot.value) return
  busySlot.value = `${entry.date}-${entry.meal}`
  actionError.value = ''
  try {
    updatePlan(await api.setEntry(weekStart.value, { date: entry.date, meal: entry.meal, recipe_id: entry.recipe.id, servings }))
  } catch (cause) {
    actionError.value = errorMessage(cause)
  } finally {
    busySlot.value = ''
  }
}

async function deleteEntry(entry: MenuEntry) {
  if (busySlot.value) return
  busySlot.value = `${entry.date}-${entry.meal}`
  actionError.value = ''
  try {
    updatePlan(await api.removeEntry(weekStart.value, entry.date, entry.meal))
    offerUndo(entry)
  } catch (cause) {
    actionError.value = errorMessage(cause)
  } finally {
    busySlot.value = ''
  }
}

async function undoDeletedEntry() {
  const entry = undoEntry.value
  if (!entry || !plan.value || busySlot.value) return
  if (slotFor(entry.date, entry.meal)) {
    actionError.value = 'Этот слот уже занят. Удалённое блюдо не восстановлено.'
    clearUndo()
    return
  }
  busySlot.value = 'undo'
  actionError.value = ''
  try {
    updatePlan(await api.addEntries(weekStart.value, [{
      date: entry.date,
      meal: entry.meal,
      recipe_id: entry.recipe.id,
      servings: entry.servings,
    }]))
    clearUndo()
  } catch (cause) {
    actionError.value = cause instanceof ApiError && cause.status === 409
      ? 'Этот слот уже занят. Удалённое блюдо не восстановлено.'
      : errorMessage(cause)
    clearUndo()
  } finally {
    busySlot.value = ''
  }
}

async function clearDay(date: string) {
  const entries = plan.value?.entries.filter((entry) => entry.date === date) ?? []
  if (!entries.length || entries.some((entry) => entry.cooked) || busySlot.value || !window.confirm(`Очистить меню на ${dateLabel(date, { weekday: 'long', day: 'numeric', month: 'long' })}?`)) return
  busySlot.value = `${date}-all`
  actionError.value = ''
  try {
    let updated = plan.value!
    for (const entry of entries) updated = await api.removeEntry(weekStart.value, entry.date, entry.meal)
    updatePlan(updated)
  } catch (cause) {
    actionError.value = errorMessage(cause)
  } finally {
    busySlot.value = ''
  }
}

function openCopy(date: string) {
  copySource.value = date
  copyTarget.value = days.value.find((day) => day !== date && !plan.value?.entries.some((entry) => entry.date === day)) ?? days.value.find((day) => day !== date) ?? ''
  copyError.value = ''
}

async function copyDay() {
  if (!plan.value || !copySource.value || !copyTarget.value) return
  const source = plan.value.entries.filter((entry) => entry.date === copySource.value)
  const occupied = source.filter((entry) => slotFor(copyTarget.value, entry.meal))
  if (!source.length) { copyError.value = 'В выбранном дне нет блюд.'; return }
  if (occupied.length) { copyError.value = 'В целевом дне уже есть блюда в этих слотах. Выберите другой день или очистите его.'; return }
  busySlot.value = 'copy'
  copyError.value = ''
  try {
    const updated = await api.addEntries(weekStart.value, source.map((entry) => ({
      date: copyTarget.value, meal: entry.meal, recipe_id: entry.recipe.id, servings: entry.servings,
    })))
    updatePlan(updated)
    copySource.value = ''
  } catch (cause) {
    copyError.value = cause instanceof ApiError && cause.status === 409
      ? 'В целевом дне уже есть блюдо. Изменения не сохранены.' : errorMessage(cause)
  } finally {
    busySlot.value = ''
  }
}

function updatePlan(updated: WeekPlan) {
  plan.value = updated
  editingDate.value = ''
  editingMeal.value = null
  showSettings.value = false
  showAssistant.value = false
  void reloadBasket()
}

function sourceDayLabel(date: string) {
  return dateLabel(date, { weekday: 'long', day: 'numeric', month: 'long' })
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
      <div class="week-header-actions">
        <WeekPicker :week-start="weekStart" :disabled="Boolean(busySlot)" @change="changeWeek" />
        <button v-if="plan?.entries.length" type="button" class="button secondary week-suggest-button" @click="showAssistant = true"><Sparkles :size="17" /> Подобрать блюдо</button>
      </div>
    </header>

    <PageNotice v-if="loading || error" :loading="loading" :error="error" text="Загружаем меню…" @retry="reload" />
    <template v-else-if="plan">
      <section v-if="!plan.entries.length" class="week-hero">
        <div class="week-hero-content">
          <h2>Что будем готовить?</h2>
          <p>Меню пока пустое. Добавьте любимый рецепт или подберите блюда с учётом бюджета и запасов.</p>
          <div class="hero-actions">
            <RouterLink class="button hero-primary" :to="{ name: 'recipes', query: { week: weekStart } }">Выбрать рецепт <ArrowRight :size="17" /></RouterLink>
            <button type="button" class="button hero-secondary" @click="showAssistant = true"><Sparkles :size="17" /> Подобрать блюдо</button>
          </div>
        </div>
      </section>

      <nav class="day-strip mobile-day-strip" aria-label="Дни недели">
        <button v-for="date in days" :key="date" type="button" :aria-pressed="date === selectedDate" :aria-label="dateLabel(date, { weekday: 'long', month: 'long', day: 'numeric' })" class="day-tile" :class="{ 'day-today': date === today }" @click="selectedDate = date">
          <span class="day-tile-weekday">{{ dateLabel(date, { weekday: 'short' }) }}</span>
          <strong>{{ dateLabel(date, { day: 'numeric' }) }}</strong>
          <span class="day-fill-count">{{ counts.get(date) ?? 0 }} из 3</span>
        </button>
      </nav>

      <p v-if="actionError" class="error-message week-action-error" role="alert">{{ actionError }}</p>
      <div v-if="undoEntry" class="undo-toast" role="status">
        <span>«{{ undoEntry.recipe.title }}» удалено.</span>
        <button type="button" class="button small secondary" :disabled="Boolean(busySlot)" @click="undoDeletedEntry">Отменить</button>
      </div>
      <div class="planner-layout">
        <section class="week-board" aria-label="Недельная сетка меню">
          <div class="week-board-corner">Приём пищи</div>
          <div v-for="(meal, mealIndex) in meals" :key="`label-${meal}`" class="week-meal-label" :style="{ gridColumn: 1, gridRow: mealIndex + 2 }">{{ mealLabels[meal] }}</div>
          <template v-for="(date, dayIndex) in days" :key="date">
            <header class="week-day-header" :class="{ 'week-day-today': date === today }" :style="{ gridColumn: dayIndex + 2, gridRow: 1 }">
              <button type="button" class="week-day-title" :aria-pressed="date === selectedDate" @click="selectedDate = date">
                <span>{{ dateLabel(date, { weekday: 'short' }) }}</span>
                <strong>{{ dateLabel(date, { day: 'numeric' }) }}</strong>
                <small>{{ counts.get(date) ?? 0 }} из 3</small>
              </button>
              <div class="week-day-actions">
                <button class="icon-button" type="button" :aria-label="`Копировать день ${sourceDayLabel(date)}`" title="Копировать день" @click="openCopy(date)"><Copy :size="16" /></button>
                <button class="icon-button" type="button" :aria-label="`Очистить день ${sourceDayLabel(date)}`" title="Очистить день" :disabled="!(counts.get(date) ?? 0) || hasCooked(date) || Boolean(busySlot)" @click="clearDay(date)"><Trash2 :size="16" /></button>
              </div>
            </header>
            <template v-for="(meal, mealIndex) in meals" :key="`${date}-${meal}`">
              <article v-if="slotFor(date, meal)" class="menu-slot menu-slot-filled" :class="{ 'menu-slot-today': date === today, 'menu-slot-drop-target': dragTarget === `${date}-${meal}` }" :style="{ gridColumn: dayIndex + 2, gridRow: mealIndex + 2 }" :draggable="!slotFor(date, meal)!.cooked" @dragstart="startDrag($event, slotFor(date, meal)!)" @dragend="finishDrag" @dragover="dragOver($event, date, meal)" @drop.prevent="dropEntry(date, meal)">
                  <RouterLink :to="{ name: 'recipe', params: { id: slotFor(date, meal)!.recipe.id }, query: { week: weekStart } }" class="slot-recipe-title">{{ slotFor(date, meal)!.recipe.title }}</RouterLink>
                  <span v-if="statsFor(slotFor(date, meal)!)" class="slot-stats">{{ numberText(statsFor(slotFor(date, meal)!)!.kcal) }} ккал <template v-if="statsFor(slotFor(date, meal)!)!.cost !== null">· {{ approxMoney(statsFor(slotFor(date, meal)!)!.cost!) }} на порцию</template><template v-else>на порцию</template></span>
                  <span class="slot-time">{{ slotFor(date, meal)!.recipe.minutes }} мин</span>
                  <div class="slot-actions">
                    <div class="slot-servings" :aria-label="`Порции: ${slotFor(date, meal)!.servings}`">
                      <button type="button" class="icon-button" :aria-label="`Уменьшить порции ${slotFor(date, meal)!.recipe.title}`" :disabled="slotFor(date, meal)!.servings <= 1 || slotFor(date, meal)!.cooked || Boolean(busySlot)" @click="adjustServings(slotFor(date, meal)!, -1)"><Minus :size="14" /></button>
                      <strong>{{ slotFor(date, meal)!.servings }}</strong><span>порц.</span>
                      <button type="button" class="icon-button" :aria-label="`Увеличить порции ${slotFor(date, meal)!.recipe.title}`" :disabled="slotFor(date, meal)!.servings >= 100 || slotFor(date, meal)!.cooked || Boolean(busySlot)" @click="adjustServings(slotFor(date, meal)!, 1)"><Plus :size="14" /></button>
                    </div>
                    <button class="slot-text-action" type="button" :disabled="slotFor(date, meal)!.cooked || Boolean(busySlot)" @click="editSlot(date, meal)"><ChevronDown :size="15" /> Заменить</button>
                    <button class="slot-text-action danger-action" type="button" :disabled="slotFor(date, meal)!.cooked || Boolean(busySlot)" @click="deleteEntry(slotFor(date, meal)!)"><X :size="15" /> Удалить</button>
                  </div>
                  <button class="slot-text-action cook-action" type="button" :disabled="Boolean(busySlot)" @click="setCooked(slotFor(date, meal)!)"><Undo2 v-if="slotFor(date, meal)!.cooked" :size="16" /><CookingPot v-else :size="16" />{{ slotFor(date, meal)!.cooked ? 'Отменить приготовление' : 'Приготовлено' }}</button>
                  <MealWarnings :entry-id="slotFor(date, meal)!.id" :violations="plan.violations" />
              </article>
              <button v-else type="button" class="menu-slot menu-slot-empty" :class="{ 'menu-slot-today': date === today, 'menu-slot-drop-target': dragTarget === `${date}-${meal}` }" :style="{ gridColumn: dayIndex + 2, gridRow: mealIndex + 2 }" :aria-label="`Добавить ${mealLabels[meal].toLowerCase()} на ${sourceDayLabel(date)}`" :title="`Добавить ${mealLabels[meal].toLowerCase()}`" :disabled="Boolean(busySlot)" @click="editSlot(date, meal)" @dragover="dragOver($event, date, meal)" @drop.prevent="dropEntry(date, meal)"><Plus :size="23" /><span class="sr-only">Добавить {{ mealLabels[meal].toLowerCase() }}</span></button>
            </template>
          </template>
        </section>

        <section class="panel mobile-day-panel" :aria-label="`Меню на ${sourceDayLabel(selectedDate)}`">
          <div class="panel-heading"><h2>{{ sourceDayLabel(selectedDate) }}</h2><div class="week-day-actions">
            <button class="icon-button" type="button" aria-label="Копировать день" title="Копировать день" @click="openCopy(selectedDate)"><Copy :size="17" /></button>
            <button class="icon-button" type="button" aria-label="Очистить день" title="Очистить день" :disabled="!(counts.get(selectedDate) ?? 0) || hasCooked(selectedDate) || Boolean(busySlot)" @click="clearDay(selectedDate)"><Trash2 :size="17" /></button>
          </div></div>
          <ul class="mobile-meals-list">
            <li v-for="meal in meals" :key="meal" class="mobile-meal-row">
              <MealIcon :meal="meal" />
              <div class="mobile-meal-copy"><span class="slot-meal-label">{{ mealLabels[meal] }}</span>
                <template v-if="slotFor(selectedDate, meal)">
                  <RouterLink :to="{ name: 'recipe', params: { id: slotFor(selectedDate, meal)!.recipe.id }, query: { week: weekStart } }" class="slot-recipe-title">{{ slotFor(selectedDate, meal)!.recipe.title }}</RouterLink>
                  <span v-if="statsFor(slotFor(selectedDate, meal)!)" class="slot-stats">{{ numberText(statsFor(slotFor(selectedDate, meal)!)!.kcal) }} ккал <template v-if="statsFor(slotFor(selectedDate, meal)!)!.cost !== null">· {{ approxMoney(statsFor(slotFor(selectedDate, meal)!)!.cost!) }} на порцию</template><template v-else>на порцию</template></span>
                  <div class="slot-actions">
                    <div class="slot-servings"><button type="button" class="icon-button" aria-label="Уменьшить порции" :disabled="slotFor(selectedDate, meal)!.servings <= 1 || slotFor(selectedDate, meal)!.cooked || Boolean(busySlot)" @click="adjustServings(slotFor(selectedDate, meal)!, -1)"><Minus :size="14" /></button><strong>{{ slotFor(selectedDate, meal)!.servings }}</strong><span>порц.</span><button type="button" class="icon-button" aria-label="Увеличить порции" :disabled="slotFor(selectedDate, meal)!.servings >= 100 || slotFor(selectedDate, meal)!.cooked || Boolean(busySlot)" @click="adjustServings(slotFor(selectedDate, meal)!, 1)"><Plus :size="14" /></button></div>
                    <button class="button small secondary" type="button" :disabled="slotFor(selectedDate, meal)!.cooked || Boolean(busySlot)" @click="editSlot(selectedDate, meal)">Заменить</button>
                    <button class="button small danger" type="button" :disabled="slotFor(selectedDate, meal)!.cooked || Boolean(busySlot)" @click="deleteEntry(slotFor(selectedDate, meal)!)">Удалить</button>
                  </div>
                  <button class="slot-text-action cook-action" type="button" :disabled="Boolean(busySlot)" @click="setCooked(slotFor(selectedDate, meal)!)"><Undo2 v-if="slotFor(selectedDate, meal)!.cooked" :size="16" /><CookingPot v-else :size="16" />{{ slotFor(selectedDate, meal)!.cooked ? 'Отменить приготовление' : 'Приготовлено' }}</button>
                  <MealWarnings :entry-id="slotFor(selectedDate, meal)!.id" :violations="plan.violations" />
                </template>
                <button v-else type="button" class="slot-add" @click="editSlot(selectedDate, meal)"><Plus :size="15" /> Добавить блюдо</button>
              </div>
            </li>
          </ul>
        </section>

        <aside class="planner-aside" aria-label="Сводка недели">
          <section class="panel budget-panel">
            <div class="panel-heading"><h2><Wallet :size="18" :stroke-width="1.7" /> Бюджет недели</h2></div>
            <template v-if="plan.budget !== null">
              <strong class="budget-amount">{{ money(plan.budget) }}</strong>
              <div class="budget-progress"><span>Потрачено по упаковкам</span><strong>{{ money(basket?.purchased_total ?? 0) }} / {{ money(plan.budget) }}</strong><progress :value="purchasedProgress" max="100" aria-label="Доля потраченного бюджета по упаковкам" /></div>
              <p v-if="basket?.over_budget" class="over-budget-text">Расходы с учётом оставшихся покупок превышают лимит.</p>
            </template>
            <p v-else class="muted">Лимит расходов не задан.</p>
            <button class="button secondary budget-set-button" type="button" @click="showSettings = true">{{ plan.budget === null ? 'Задать лимит' : 'Изменить бюджет и ограничения' }}</button>
            <RouterLink class="text-link" :to="{ name: 'shopping', query: { week: weekStart } }">К списку покупок <ArrowRight :size="15" /></RouterLink>
          </section>
          <section class="panel nutrition-panel">
            <div class="panel-heading"><h2>Пищевая ценность</h2><div class="segmented nutrition-switch" role="group" aria-label="Период пищевой ценности"><button type="button" :aria-pressed="nutritionPeriod === 'day'" @click="nutritionPeriod = 'day'">День</button><button type="button" :aria-pressed="nutritionPeriod === 'week'" @click="nutritionPeriod = 'week'">Неделя</button></div></div>
            <p v-if="nutritionPeriod === 'day'" class="nutrition-date">{{ dateLabel(selectedDate, { weekday: 'long', day: 'numeric', month: 'long' }) }}</p>
            <form class="household-setting" @submit.prevent="saveHousehold"><label><span>Сколько человек</span><input v-model.number="householdSize" type="number" min="1" max="100" required :disabled="householdSaving" /></label><button class="button small secondary" type="submit" :disabled="householdSaving || householdSize === (session?.user.household_size ?? 1)">Сохранить</button></form>
            <label class="kcal-target"><span>Цель, ккал на человека в день</span><input v-model="kcalTarget" type="number" min="1" max="100000" step="50" placeholder="например, 2000 ккал" /></label>
            <template v-if="selectedNutrition">
              <div class="nutrient-energy"><strong>{{ numberText(selectedNutrition.kcal) }}</strong><span>ккал на человека</span></div>
              <div v-if="nutritionTarget" class="nutrition-progress"><span>{{ numberText(nutritionTarget) }} {{ nutritionPeriod === 'week' ? 'цель недели' : 'цель дня' }}</span><progress :value="nutritionProgress" max="100" aria-label="Доля цели по калориям" /></div>
              <dl class="macros"><div><dt>Белки</dt><dd>{{ numberText(selectedNutrition.protein) }} г</dd></div><div><dt>Жиры</dt><dd>{{ numberText(selectedNutrition.fat) }} г</dd></div><div><dt>Углеводы</dt><dd>{{ numberText(selectedNutrition.carbs) }} г</dd></div></dl>
              <p v-if="!selectedNutrition.complete" class="muted">Часть пищевой ценности неизвестна.</p>
            </template>
            <p v-else class="muted">Калории и БЖУ появятся после добавления блюд.</p>
          </section>
        </aside>
      </div>

      <MealEditor v-if="editingMeal" :week-start="weekStart" :date="editingDate" :meal="editingMeal" :entry="currentlyEditing" @close="editingMeal = null" @saved="updatePlan" />
      <WeekSettings v-if="showSettings" :plan="plan" @close="showSettings = false" @saved="updatePlan" />
      <AssistantPanel v-if="showAssistant" :week-start="weekStart" @close="showAssistant = false" @saved="updatePlan" />
      <BaseDialog v-if="copySource" title="Копировать день" :busy="busySlot === 'copy'" @close="copySource = ''">
        <form class="form-stack" @submit.prevent="copyDay">
          <div class="field"><span>Копировать из</span><CustomSelect v-model="copySource" :options="copyDayOptions" label="Копировать из какого дня" /></div>
          <div class="field"><span>Копировать в</span><CustomSelect v-model="copyTarget" :options="copyTargetOptions" label="Выберите день назначения" /></div>
          <p class="muted">Свободные приёмы пищи будут скопированы с тем же числом порций.</p>
          <p v-if="copyError" class="error-message" role="alert">{{ copyError }}</p>
          <footer class="dialog-actions"><button class="button primary" type="submit" :disabled="!copyTarget || busySlot === 'copy'"><LoaderCircle v-if="busySlot === 'copy'" :size="17" class="spinner" /> Копировать меню</button></footer>
        </form>
      </BaseDialog>
    </template>
  </div>
</template>
