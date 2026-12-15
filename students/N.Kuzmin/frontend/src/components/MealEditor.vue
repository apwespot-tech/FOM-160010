<script setup lang="ts">
import { computed, ref } from 'vue'
import { LoaderCircle, Trash2 } from '@lucide/vue'
import { api, errorMessage } from '../api'
import { dateLabel } from '../dates'
import { mealLabels } from '../format'
import type { Meal, MenuEntry, WeekPlan } from '../types'
import { useResource } from '../useResource'
import BaseDialog from './BaseDialog.vue'
import PageNotice from './PageNotice.vue'
import ServingsField from './ServingsField.vue'

const props = defineProps<{ weekStart: string; date: string; meal: Meal; entry?: MenuEntry }>()
const emit = defineEmits<{ close: []; saved: [plan: WeekPlan] }>()
const recipeId = ref<number | ''>(props.entry?.recipe.id ?? '')
const servings = ref(props.entry?.servings ?? 2)
const saving = ref(false)
const error = ref('')
const { data: recipes, loading, error: loadError, reload } = useResource((signal) => api.recipes(new URLSearchParams(), signal))
const recipeOptions = computed(() => {
  const options = recipes.value ?? []
  const selected = props.entry?.recipe
  return selected && !options.some((recipe) => recipe.id === selected.id) ? [...options, selected] : options
})
const matching = computed(() => recipeOptions.value.filter((recipe) => recipe.meal === props.meal))
const others = computed(() => recipeOptions.value.filter((recipe) => recipe.meal !== props.meal))

function useRecipeServings() {
  servings.value = recipeOptions.value.find((recipe) => recipe.id === recipeId.value)?.servings ?? 2
}

async function save(remove = false) {
  if (!remove && recipeId.value === '') return
  saving.value = true
  error.value = ''
  try {
    const updated = remove
      ? await api.removeEntry(props.weekStart, props.date, props.meal)
      : await api.setEntry(props.weekStart, {
        date: props.date, meal: props.meal, recipe_id: Number(recipeId.value), servings: Number(servings.value),
      })
    emit('saved', updated)
  } catch (cause) {
    error.value = errorMessage(cause)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <BaseDialog :title="mealLabels[meal]" :busy="saving" @close="emit('close')">
    <p class="muted dialog-intro">{{ dateLabel(date, { weekday: 'long', day: 'numeric', month: 'long' }) }}</p>
    <PageNotice v-if="loading || loadError" :loading="loading" :error="loadError" @retry="reload" />
    <div v-else-if="!recipeOptions.length" class="form-stack">
      <p class="muted">Добавьте рецепт в каталог, чтобы запланировать блюдо.</p>
      <RouterLink class="button primary" :to="{ name: 'recipes', query: { week: weekStart } }">Открыть рецепты</RouterLink>
    </div>
    <form v-else class="form-stack" @submit.prevent="save()">
      <div class="field">
        <label for="meal-recipe">Рецепт</label>
        <select id="meal-recipe" v-model="recipeId" required :disabled="saving" @change="useRecipeServings">
          <option value="" disabled>Выберите рецепт</option>
          <optgroup v-if="matching.length" :label="mealLabels[meal]">
            <option v-for="recipe in matching" :key="recipe.id" :value="recipe.id">{{ recipe.title }}</option>
          </optgroup>
          <optgroup v-if="others.length" label="Другие рецепты">
            <option v-for="recipe in others" :key="recipe.id" :value="recipe.id">{{ recipe.title }}</option>
          </optgroup>
        </select>
      </div>
      <ServingsField v-model="servings" :disabled="saving" />
      <p v-if="error" class="error-message" role="alert">{{ error }}</p>
      <footer class="dialog-actions">
        <button v-if="entry" type="button" class="button danger" :disabled="saving" @click="save(true)"><Trash2 :size="17" /> Убрать из меню</button>
        <button type="submit" class="button primary" :disabled="saving || recipeId === ''">
          <LoaderCircle v-if="saving" :size="17" class="spinner" />{{ entry ? 'Сохранить' : 'Добавить в меню' }}
        </button>
      </footer>
    </form>
  </BaseDialog>
</template>
