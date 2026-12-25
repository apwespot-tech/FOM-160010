<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, ArrowRight, CalendarPlus, Check, Clock3, Copy, Flame, Leaf, LoaderCircle, Pencil, Trash2, Wallet } from '@lucide/vue'
import { ApiError, api, errorMessage } from '../api'
import { dateIso, dateLabel, useWeekDate, weekDates } from '../dates'
import { approxMoney, dietLabels, mealLabels, numberText, plural, quantityText, servingsText } from '../format'
import type { Meal, PantryStock, RecipeDetails, Unit } from '../types'
import { useResource } from '../useResource'
import BaseDialog from '../components/BaseDialog.vue'
import CustomSelect from '../components/CustomSelect.vue'
import PageNotice from '../components/PageNotice.vue'
import RecipeForm from '../components/RecipeForm.vue'
import ServingsField from '../components/ServingsField.vue'

const route = useRoute()
const router = useRouter()
const { weekStart } = useWeekDate()
const { data: recipe, loading, error, reload } = useResource((signal) => api.recipe(String(route.params.id), signal))
const { data: pantry } = useResource(api.pantry)
const { data: ingredients } = useResource(api.ingredients)
const days = computed(() => weekDates(weekStart.value))
const servings = ref(2)
const selectedDates = ref<string[]>([])
const meal = ref<Meal>('dinner')
const showPlanForm = ref(false)
const showRecipeForm = ref(false)
const editing = ref(false)
const duplicating = ref(false)
const saving = ref(false)
const deleting = ref(false)
const formError = ref('')
const savedDates = ref<string[]>([])
const mealOptions = Object.entries(mealLabels).map(([value, label]) => ({ value, label }))
const pantryById = computed(() => new Map((pantry.value ?? []).map((row) => [row.ingredient_id, row])))
const ingredientById = computed(() => new Map((ingredients.value ?? []).map((item) => [item.id, item])))
const stockedCount = computed(() => recipe.value?.ingredients.filter((line) => hasEnough(line)).length ?? 0)

watch(recipe, (value) => {
  if (value) {
    servings.value = value.servings
    meal.value = value.meal
  }
  savedDates.value = []
})

function openPlanForm() {
  const today = dateIso(new Date())
  selectedDates.value = [days.value.includes(today) ? today : weekStart.value]
  if (recipe.value) meal.value = recipe.value.meal
  formError.value = ''
  showPlanForm.value = true
}

async function addToPlan() {
  if (!recipe.value) return
  if (!selectedDates.value.length) { formError.value = 'Выберите хотя бы один день.'; return }
  saving.value = true
  formError.value = ''
  try {
    await api.addEntries(weekStart.value, selectedDates.value.map((date) => ({
      date, meal: meal.value, recipe_id: recipe.value!.id, servings: Number(servings.value),
    })))
    savedDates.value = [...selectedDates.value]
    showPlanForm.value = false
  } catch (cause) {
    formError.value = cause instanceof ApiError && cause.status === 409
      ? 'В одном из выбранных дней этот приём пищи уже занят. Изменения не сохранены.' : errorMessage(cause)
  } finally {
    saving.value = false
  }
}

function scaledQuantity(line: RecipeDetails['ingredients'][number]): number {
  return Number(line.quantity) * Math.max(1, Math.min(100, Number(servings.value) || 1)) / (recipe.value?.servings ?? 1)
}

function amountLabel(line: RecipeDetails['ingredients'][number]): string {
  const amount = scaledQuantity(line)
  if (line.unit === 'pcs') {
    const weightByName = /банан/i.test(line.name) ? 120 : /лимон/i.test(line.name) ? 120 : /яйц/i.test(line.name) ? 50 : null
    return `${quantityText(amount, line.unit)}${weightByName ? ` (≈ ${quantityText(amount * weightByName, 'g')})` : ''}`
  }
  if (line.unit === 'g' && /репчатый лук|лук/i.test(line.name)) return `${quantityText(amount, line.unit)} (≈ ${quantityText(Math.round(amount / 70 * 10) / 10, 'pcs')})`
  return quantityText(amount, line.unit)
}

function baseQuantity(line: RecipeDetails['ingredients'][number]): { amount: number; unit: Unit } {
  const amount = scaledQuantity(line)
  const ingredient = ingredientById.value.get(line.ingredient_id)
  const unit = ingredient?.unit ?? line.unit
  const multiplier = (line.unit === 'kg' || line.unit === 'l') && (unit === 'g' || unit === 'ml') ? 1000 : 1
  return { amount: amount * multiplier, unit }
}

function hasEnough(line: RecipeDetails['ingredients'][number]): boolean {
  const { amount } = baseQuantity(line)
  const stock = pantryById.value.get(line.ingredient_id) as PantryStock | undefined
  return Number(stock?.quantity ?? 0) + 1e-8 >= amount
}

function availability(line: RecipeDetails['ingredients'][number]): string {
  if (!pantry.value || !ingredients.value) return ''
  const { amount, unit } = baseQuantity(line)
  const stock = pantryById.value.get(line.ingredient_id) as PantryStock | undefined
  const inHome = Number(stock?.quantity ?? 0)
  if (hasEnough(line)) return 'Есть'
  return `Не хватает ${quantityText(Math.max(0, amount - inHome), unit)}`
}

function beginEdit() { editing.value = true; duplicating.value = false; showRecipeForm.value = true }
function beginDuplicate() { editing.value = false; duplicating.value = true; showRecipeForm.value = true }

async function saveRecipe(updated: RecipeDetails) {
  showRecipeForm.value = false
  if (editing.value) {
    await reload()
    editing.value = false
  } else {
    await router.push({ name: 'recipe', params: { id: updated.id }, query: route.query })
  }
  duplicating.value = false
}

async function removeRecipe() {
  if (!recipe.value || deleting.value) return
  if (!window.confirm(`Удалить «${recipe.value.title}»? Блюдо также исчезнет из меню недели.`)) return
  deleting.value = true
  formError.value = ''
  try {
    await api.deleteRecipe(recipe.value.id)
    await router.replace({ name: 'recipes', query: route.query })
  } catch (cause) {
    formError.value = errorMessage(cause)
  } finally {
    deleting.value = false
  }
}
</script>

<template>
  <div class="page recipe-page">
    <RouterLink class="text-link back-link" :to="{ name: 'recipes', query: $route.query }"><ArrowLeft :size="17" /> Все рецепты</RouterLink>
    <PageNotice v-if="loading || error" :loading="loading" :error="error" text="Открываем рецепт…" @retry="reload" />
    <template v-else-if="recipe">
      <header class="recipe-detail-header">
        <div class="recipe-detail-copy">
          <div class="recipe-detail-art" :class="`recipe-art-${recipe.meal}`"><span>{{ mealLabels[recipe.meal] }}</span></div>
          <h1>{{ recipe.title }}</h1>
          <p v-if="recipe.description">{{ recipe.description }}</p>
          <div class="recipe-detail-meta">
            <span><Clock3 :size="17" />{{ recipe.minutes }} мин</span>
            <span v-if="recipe.kcal_per_serving !== null"><Flame :size="17" />{{ numberText(recipe.kcal_per_serving) }} ккал на порцию</span>
            <span v-if="recipe.estimated_cost_per_serving !== null"><Wallet :size="17" />{{ approxMoney(recipe.estimated_cost_per_serving) }} на порцию</span>
            <span v-if="recipe.diet !== 'any'"><Leaf :size="17" />{{ dietLabels[recipe.diet] }}</span>
          </div>
          <div class="recipe-actions">
            <button type="button" class="button primary" @click="openPlanForm"><CalendarPlus :size="18" /> Добавить в меню, {{ servingsText(Number(servings)) }}</button>
            <button type="button" class="button secondary" @click="beginEdit"><Pencil :size="17" /> Редактировать</button>
            <button type="button" class="button secondary" @click="beginDuplicate"><Copy :size="17" /> Дублировать</button>
            <button type="button" class="button danger" :disabled="deleting" @click="removeRecipe"><Trash2 :size="17" /> Удалить</button>
          </div>
          <div v-if="savedDates.length" class="recipe-saved" role="status">
            Добавлено на {{ plural(savedDates.length, 'день', 'дня', 'дней') }}.
            <RouterLink :to="{ name: 'week', query: { week: weekStart, day: savedDates[0] } }" class="text-link">Открыть меню <ArrowRight :size="15" /></RouterLink>
          </div>
        </div>
      </header>
      <p v-if="formError" class="error-message recipe-action-error" role="alert">{{ formError }}</p>
      <div class="recipe-detail-layout">
        <section class="panel recipe-ingredients">
          <div class="recipe-ingredients-heading"><h2>Ингредиенты</h2><p class="muted">Дома {{ stockedCount }} из {{ recipe.ingredients.length }}</p></div>
          <div class="recipe-serving-controls"><ServingsField v-model="servings" /><p class="recipe-base-servings">Рецепт рассчитан на {{ servingsText(recipe.servings) }}</p></div>
          <ul class="ingredient-amounts" aria-live="polite">
            <li v-for="line in recipe.ingredients" :key="line.ingredient_id">
              <span class="ingredient-name">{{ line.name }}</span>
              <span v-if="availability(line)" class="ingredient-availability" :class="{ 'availability-have': hasEnough(line) }"><Check v-if="hasEnough(line)" :size="15" />{{ availability(line) }}</span>
              <strong>{{ amountLabel(line) }}</strong>
            </li>
          </ul>
        </section>
        <section class="panel recipe-steps">
          <h2>Как приготовить</h2>
          <ol><li v-for="(step, index) in recipe.instructions" :key="index"><span>{{ step }}</span></li></ol>
        </section>
      </div>
      <BaseDialog v-if="showPlanForm" title="Добавить в меню" :busy="saving" @close="showPlanForm = false">
        <form class="form-stack" @submit.prevent="addToPlan">
          <fieldset class="field day-select-options"><legend>Дни недели</legend><label v-for="day in days" :key="day" class="check-option"><input v-model="selectedDates" type="checkbox" :value="day" :disabled="saving" /><span>{{ dateLabel(day, { weekday: 'long', month: 'long', day: 'numeric' }) }}</span></label></fieldset>
          <div class="field"><label>Приём пищи</label><CustomSelect v-model="meal" :options="mealOptions" label="Приём пищи" :disabled="saving" /></div>
          <div class="field"><span>Количество порций</span><small class="muted">Рецепт рассчитан на {{ recipe.servings }} порции.</small><ServingsField v-model="servings" :disabled="saving" /></div>
          <p v-if="formError" class="error-message" role="alert">{{ formError }}</p>
          <footer class="dialog-actions"><button class="button primary" type="submit" :disabled="saving || !selectedDates.length"><LoaderCircle v-if="saving" :size="17" class="spinner" /> Добавить, {{ servingsText(Number(servings)) }}</button></footer>
        </form>
      </BaseDialog>
      <RecipeForm v-if="showRecipeForm" :recipe="recipe" :editing="editing" :duplicate="duplicating" @close="showRecipeForm = false" @saved="saveRecipe" />
    </template>
  </div>
</template>
