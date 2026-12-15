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

const route = useRoute()
const router = useRouter()
const search = ref('')
const query = ref('')
const meal = ref<Meal | ''>('')
const diet = ref<Diet | ''>('')
const maxMinutes = ref('')
const showRecipeForm = ref(false)
const mealTabs = [...meals.map((name) => ({ value: name, label: { breakfast: 'Завтраки', lunch: 'Обеды', dinner: 'Ужины' }[name] }))]
const params = computed(() => {
  const result = new URLSearchParams()
  if (query.value) result.set('q', query.value)
  if (meal.value) result.set('meal', meal.value)
  if (diet.value) result.set('diet', diet.value)
  if (maxMinutes.value) result.set('max_minutes', maxMinutes.value)
  return result
})
const { data: recipes, loading, error, reload } = useResource((signal) => api.recipes(params.value, signal))

watch(search, (value, _old, onCleanup) => {
  const timer = window.setTimeout(() => { query.value = value.trim() }, 240)
  onCleanup(() => window.clearTimeout(timer))
})

function resetFilters() {
  search.value = ''
  query.value = ''
  meal.value = ''
  diet.value = ''
  maxMinutes.value = ''
}

function goToRecipe(recipe: RecipeDetails) {
  showRecipeForm.value = false
  void router.push({ name: 'recipe', params: { id: recipe.id }, query: route.query })
}
</script>

<template>
  <div class="page catalog-page">
    <header class="page-heading">
      <div><h1>Рецепты</h1><p>Найдите блюдо по вкусу или сохраните свой рецепт.</p></div>
      <button class="button primary" type="button" @click="showRecipeForm = true"><Plus :size="19" /> Новый рецепт</button>
    </header>
    <div class="catalog-filters">
      <label class="search-input"><Search :size="19" :stroke-width="1.7" /><input v-model="search" type="search" aria-label="Поиск по названию рецепта" placeholder="Найти рецепт" maxlength="160" /></label>
      <select v-model="diet" aria-label="Тип питания">
        <option value="">Любой тип питания</option><option value="vegetarian">Вегетарианское</option><option value="vegan">Веганское</option>
      </select>
      <select v-model="maxMinutes" aria-label="Время приготовления">
        <option value="">Любое время</option><option value="15">До 15 минут</option><option value="30">До 30 минут</option><option value="60">До 60 минут</option>
      </select>
    </div>
    <div class="catalog-toolbar">
      <div class="segmented" role="group" aria-label="Приём пищи">
        <button type="button" :aria-pressed="meal === ''" @click="meal = ''">Все</button>
        <button v-for="tab in mealTabs" :key="tab.value" type="button" :aria-pressed="meal === tab.value" @click="meal = tab.value">{{ tab.label }}</button>
      </div>
      <span v-if="recipes && !loading && !error" class="catalog-count" aria-live="polite">{{ plural(recipes.length, 'рецепт', 'рецепта', 'рецептов') }}</span>
    </div>

    <PageNotice v-if="loading || error" :loading="loading" :error="error" text="Загружаем рецепты…" @retry="reload" />
    <div v-else-if="!recipes?.length" class="empty-state">
      <span class="empty-icon"><BookOpen :size="27" :stroke-width="1.6" /></span>
      <h2>{{ params.size ? 'Подходящих рецептов нет' : 'Каталог пока пуст' }}</h2>
      <p>{{ params.size ? 'Попробуйте изменить запрос или фильтры.' : 'Добавьте свой первый рецепт.' }}</p>
      <button v-if="params.size" type="button" class="button secondary" @click="resetFilters">Сбросить фильтры</button>
      <button v-else type="button" class="button secondary" @click="showRecipeForm = true"><Plus :size="17" /> Новый рецепт</button>
    </div>
    <section v-else class="recipe-grid" aria-label="Каталог рецептов">
      <RecipeCard v-for="recipe in recipes" :key="recipe.id" :recipe="recipe" />
    </section>

    <RecipeForm v-if="showRecipeForm" @close="showRecipeForm = false" @saved="goToRecipe" />
  </div>
</template>
