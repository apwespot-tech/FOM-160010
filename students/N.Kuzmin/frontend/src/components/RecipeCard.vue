<script setup lang="ts">
import { Clock3 } from '@lucide/vue'
import { approxMoney, dietLabels, mealLabels, numberText } from '../format'
import type { RecipeSummary } from '../types'
import MealIcon from './MealIcon.vue'

defineProps<{ recipe: RecipeSummary; stockCount?: number }>()
</script>

<template>
  <RouterLink :to="{ name: 'recipe', params: { id: recipe.id }, query: $route.query }" class="recipe-card">
    <div class="recipe-card-art" :class="`recipe-art-${recipe.meal}`" aria-hidden="true">
      <MealIcon :meal="recipe.meal" />
      <span>{{ mealLabels[recipe.meal] }}</span>
    </div>
    <div class="recipe-card-copy">
      <h2>{{ recipe.title }}</h2>
      <p v-if="recipe.description">{{ recipe.description }}</p>
      <div class="recipe-meta">
        <span><Clock3 :size="16" :stroke-width="1.7" />{{ recipe.minutes }} мин</span>
        <span>{{ recipe.servings }} порц.</span>
        <span v-if="recipe.kcal_per_serving !== null">{{ numberText(recipe.kcal_per_serving) }} ккал / порция</span>
        <span v-if="recipe.estimated_cost_per_serving !== null">{{ approxMoney(recipe.estimated_cost_per_serving) }} / порция</span>
      </div>
      <div class="recipe-card-foot">
        <div v-if="recipe.diet !== 'any'" class="recipe-diet-tags"><span class="diet-tag">{{ dietLabels[recipe.diet] }}</span></div>
        <span v-if="stockCount !== undefined && stockCount > 0" class="recipe-tag recipe-tag-stock" title="Для порций рецепта, без учёта других блюд меню">Дома {{ stockCount }} из {{ recipe.ingredient_ids.length }}</span>
      </div>
    </div>
  </RouterLink>
</template>
