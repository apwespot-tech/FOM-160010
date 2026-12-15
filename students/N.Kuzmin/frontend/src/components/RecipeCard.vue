<script setup lang="ts">
import { ArrowUpRight, Clock3, UsersRound } from '@lucide/vue'
import { dietLabels, mealLabels } from '../format'
import type { RecipeSummary } from '../types'
import MealIcon from './MealIcon.vue'

defineProps<{ recipe: RecipeSummary }>()
</script>

<template>
  <RouterLink :to="{ name: 'recipe', params: { id: recipe.id }, query: $route.query }" class="recipe-card">
    <div class="recipe-card-category">
      <MealIcon :meal="recipe.meal" />
      <span class="recipe-meal">{{ mealLabels[recipe.meal] }}</span>
    </div>
    <div class="recipe-card-copy">
      <div class="recipe-card-title"><h2>{{ recipe.title }}</h2><ArrowUpRight :size="21" :stroke-width="1.8" /></div>
      <p v-if="recipe.description">{{ recipe.description }}</p>
      <div class="recipe-meta">
        <span><Clock3 :size="16" :stroke-width="1.7" />{{ recipe.minutes }} мин</span>
        <span><UsersRound :size="16" :stroke-width="1.7" />{{ recipe.servings }}</span>
        <span v-if="recipe.diet !== 'any'" class="diet-tag">{{ dietLabels[recipe.diet] }}</span>
      </div>
    </div>
  </RouterLink>
</template>
