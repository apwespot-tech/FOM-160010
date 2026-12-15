<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowLeft, ArrowRight, CalendarPlus, Clock3, Leaf, LoaderCircle, UsersRound } from '@lucide/vue'
import { ApiError, api, errorMessage } from '../api'
import { dateIso, dateLabel, useWeekDate, weekDates } from '../dates'
import { dietLabels, mealLabels, quantityText, servingsText } from '../format'
import type { Meal } from '../types'
import { useResource } from '../useResource'
import BaseDialog from '../components/BaseDialog.vue'
import PageNotice from '../components/PageNotice.vue'
import ServingsField from '../components/ServingsField.vue'

const route = useRoute()
const { weekStart } = useWeekDate()
const { data: recipe, loading, error, reload } = useResource((signal) => api.recipe(String(route.params.id), signal))
const days = computed(() => weekDates(weekStart.value))
const servings = ref(2)
const date = ref(weekStart.value)
const meal = ref<Meal>('dinner')
const showPlanForm = ref(false)
const saving = ref(false)
const formError = ref('')
const savedDate = ref('')

watch(recipe, (value) => {
  if (value) servings.value = value.servings
  savedDate.value = ''
})

function openPlanForm() {
  const today = dateIso(new Date())
  date.value = days.value.includes(today) ? today : weekStart.value
  if (recipe.value) meal.value = recipe.value.meal
  formError.value = ''
  showPlanForm.value = true
}

async function addToPlan() {
  if (!recipe.value) return
  saving.value = true
  formError.value = ''
  try {
    await api.addEntries(weekStart.value, [{ date: date.value, meal: meal.value, recipe_id: recipe.value.id, servings: Number(servings.value) }])
    savedDate.value = date.value
    showPlanForm.value = false
  } catch (cause) {
    formError.value = cause instanceof ApiError && cause.status === 409
      ? 'Этот приём пищи уже запланирован. Выберите другое время или измените блюдо в меню.' : errorMessage(cause)
  } finally {
    saving.value = false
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
          <span class="recipe-detail-meal">{{ mealLabels[recipe.meal] }}</span>
          <h1>{{ recipe.title }}</h1>
          <p v-if="recipe.description">{{ recipe.description }}</p>
          <div class="recipe-meta">
            <span><Clock3 :size="17" />{{ recipe.minutes }} мин</span>
            <span><UsersRound :size="17" />{{ servingsText(recipe.servings) }}</span>
            <span v-if="recipe.diet !== 'any'"><Leaf :size="17" />{{ dietLabels[recipe.diet] }}</span>
          </div>
          <button type="button" class="button primary" @click="openPlanForm"><CalendarPlus :size="18" /> Добавить в меню</button>
          <div v-if="savedDate" class="recipe-saved" role="status">
            Добавлено на {{ dateLabel(savedDate, { day: 'numeric', month: 'long' }) }}.
            <RouterLink :to="{ name: 'week', query: { week: weekStart, day: savedDate } }" class="text-link">Открыть меню <ArrowRight :size="15" /></RouterLink>
          </div>
        </div>
      </header>
      <div class="recipe-detail-layout">
        <section class="panel recipe-ingredients">
          <h2>Ингредиенты</h2>
          <ServingsField v-model="servings" />
          <ul class="ingredient-amounts" aria-live="polite">
            <li v-for="line in recipe.ingredients" :key="line.ingredient_id"><span>{{ line.name }}</span><strong>{{ quantityText(Number(line.quantity) * Math.max(1, Math.min(100, Number(servings) || 1)) / recipe.servings, line.unit) }}</strong></li>
          </ul>
        </section>
        <section class="panel recipe-steps">
          <h2>Как приготовить</h2>
          <ol><li v-for="(step, index) in recipe.instructions" :key="index">{{ step }}</li></ol>
        </section>
      </div>
      <BaseDialog v-if="showPlanForm" title="Добавить в меню" :busy="saving" @close="showPlanForm = false">
        <form class="form-stack" @submit.prevent="addToPlan">
          <div class="field"><label for="plan-date">День недели</label><select id="plan-date" v-model="date" :disabled="saving"><option v-for="day in days" :key="day" :value="day">{{ dateLabel(day, { weekday: 'long', month: 'long', day: 'numeric' }) }}</option></select></div>
          <div class="field"><label for="plan-meal">Приём пищи</label><select id="plan-meal" v-model="meal" :disabled="saving"><option v-for="(label, value) in mealLabels" :key="value" :value="value">{{ label }}</option></select></div>
          <ServingsField v-model="servings" :disabled="saving" />
          <p v-if="formError" class="error-message" role="alert">{{ formError }}</p>
          <footer class="dialog-actions"><button class="button primary" type="submit" :disabled="saving"><LoaderCircle v-if="saving" :size="17" class="spinner" /> Сохранить в меню</button></footer>
        </form>
      </BaseDialog>
    </template>
  </div>
</template>
