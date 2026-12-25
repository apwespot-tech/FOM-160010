<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { BookOpen, Plus, Search } from '@lucide/vue'
import { api } from '../api'
import { meals, plural } from '../format'
import type { Diet, Meal, RecipeDetails } from '../types'
import { useResource } from '../useResource'
import PageNotice from '../components/PageNotice.vue'
import RecipeCard from '../components/RecipeCard.vue'
import RecipeForm from '../components/RecipeForm.vue'
import CustomSelect from '../components/CustomSelect.vue'

const route = useRoute()
const router = useRouter()
const search = ref('')
const query = ref('')
const meal = ref<Meal | ''>('')
const diet = ref<Diet | ''>('')
const maxMinutes = ref('')
const ingredientId = ref('')
const maxCost = ref('')
const visibleCount = ref(12)
const showRecipeForm = ref(false)
const mealTabs = [...meals.map((name) => ({ value: name, label: { breakfast: 'Завтраки', lunch: 'Обеды', dinner: 'Ужины' }[name] }))]
const params = computed(() => {
  const result = new URLSearchParams()
  if (query.value) result.set('q', query.value)
  if (meal.value) result.set('meal', meal.value)
  if (diet.value) result.set('diet', diet.value)
  if (maxMinutes.value) result.set('max_minutes', maxMinutes.value)
  if (ingredientId.value) result.set('ingredient', ingredientId.value)
  return result
})
const { data: recipes, loading, error, reload } = useResource((signal) => api.recipes(params.value, signal))
const { data: ingredients } = useResource((signal) => api.ingredients(signal))
const { data: pantry } = useResource((signal) => api.pantry(signal))
const dietOptions = [
  { value: '', label: 'Любой тип питания' },
  { value: 'vegetarian', label: 'Вегетарианское' },
  { value: 'vegan', label: 'Веганское' },
]
const timeOptions = [
  { value: '', label: 'Любое время' },
  { value: '15', label: 'До 15 минут' },
  { value: '30', label: 'До 30 минут' },
  { value: '60', label: 'До 60 минут' },
]
const ingredientOptions = computed(() => [
  { value: '', label: 'Любой ингредиент' },
  ...(ingredients.value ?? []).map((item) => ({ value: String(item.id), label: item.name })),
])
const stockById = computed(() => new Map((pantry.value ?? []).map((row) => [row.ingredient_id, Number(row.quantity)])))
const filteredRecipes = computed(() => (recipes.value ?? []).filter((recipe) => {
  if (!maxCost.value) return true
  if (recipe.estimated_cost_per_serving === null) return false
  return Number(recipe.estimated_cost_per_serving) <= Number(maxCost.value)
}))
const visibleRecipes = computed(() => filteredRecipes.value.slice(0, visibleCount.value))
const hasFilters = computed(() => params.value.size > 0 || Boolean(maxCost.value))

watch(search, (value, _old, onCleanup) => {
  const timer = window.setTimeout(() => { query.value = value.trim(); visibleCount.value = 12 }, 240)
  onCleanup(() => window.clearTimeout(timer))
})
watch([meal, diet, maxMinutes, ingredientId, maxCost], () => { visibleCount.value = 12 })

function stockCount(recipe: RecipeDetails | NonNullable<typeof recipes.value>[number]): number {
  return recipe.ingredient_ids.filter((id) => (stockById.value.get(id) ?? 0) >= Number(recipe.ingredient_quantities[id] ?? Infinity)).length
}

function resetFilters() {
  search.value = ''
  query.value = ''
  meal.value = ''
  diet.value = ''
  maxMinutes.value = ''
  ingredientId.value = ''
  maxCost.value = ''
}

function goToRecipe(recipe: RecipeDetails) {
  showRecipeForm.value = false
  void router.push({ name: 'recipe', params: { id: recipe.id }, query: route.query })
}
</script>

<template>
  <div class="page catalog-page">
    <header class="page-heading">
      <div><h1>Рецепты</h1><p>Найдите блюдо по ингредиенту, времени, питанию или стоимости.</p></div>
      <button class="button primary" type="button" @click="showRecipeForm = true"><Plus :size="19" /> Новый рецепт</button>
    </header>
    <div class="catalog-filter-bar">
      <label class="search-input"><Search :size="19" :stroke-width="1.7" /><input v-model="search" type="search" aria-label="Поиск по названию рецепта" placeholder="Найти рецепт" maxlength="160" /></label>
      <div class="segmented meal-filter" role="group" aria-label="Приём пищи">
        <button type="button" :aria-pressed="meal === ''" @click="meal = ''">Все</button>
        <button v-for="tab in mealTabs" :key="tab.value" type="button" :aria-pressed="meal === tab.value" @click="meal = tab.value">{{ tab.label }}</button>
      </div>
      <CustomSelect v-model="diet" :options="dietOptions" label="Тип питания" />
      <CustomSelect v-model="maxMinutes" :options="timeOptions" label="Время приготовления" />
      <CustomSelect v-model="ingredientId" :options="ingredientOptions" label="Ингредиент" />
      <label class="budget-filter"><span class="sr-only">До ₽ за порцию</span><input v-model="maxCost" type="number" min="0" step="10" inputmode="decimal" placeholder="До ₽ за порцию" aria-label="Максимальная стоимость порции" /></label>
    </div>
    <div class="catalog-toolbar">
      <span v-if="recipes && !loading && !error" class="catalog-count" aria-live="polite">{{ plural(filteredRecipes.length, 'рецепт', 'рецепта', 'рецептов') }}</span>
    </div>

    <PageNotice v-if="loading || error" :loading="loading" :error="error" text="Загружаем рецепты…" @retry="reload" />
    <div v-else-if="!filteredRecipes.length" class="empty-state">
      <span class="empty-icon"><BookOpen :size="27" :stroke-width="1.6" /></span>
      <h2>{{ hasFilters ? 'Подходящих рецептов нет' : 'Каталог пока пуст' }}</h2>
      <p>{{ hasFilters ? 'Попробуйте изменить запрос или фильтры.' : 'Добавьте свой первый рецепт.' }}</p>
      <button v-if="hasFilters" type="button" class="button secondary" @click="resetFilters">Сбросить фильтры</button>
      <button v-else type="button" class="button secondary" @click="showRecipeForm = true"><Plus :size="17" /> Новый рецепт</button>
    </div>
    <template v-else>
      <section class="recipe-grid" aria-label="Каталог рецептов">
        <RecipeCard v-for="recipe in visibleRecipes" :key="recipe.id" :recipe="recipe" :stock-count="stockCount(recipe)" />
      </section>
      <button v-if="visibleCount < filteredRecipes.length" type="button" class="button secondary load-more" @click="visibleCount += 12">Показать ещё рецепты</button>
    </template>
    <RecipeForm v-if="showRecipeForm" @close="showRecipeForm = false" @saved="goToRecipe" />
  </div>
</template>
