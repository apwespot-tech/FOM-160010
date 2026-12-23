<script setup lang="ts">
import { ref } from 'vue'
import { LoaderCircle, Plus, Trash2 } from '@lucide/vue'
import { api, errorMessage } from '../api'
import { decimalInput, dietLabels, inputUnits, mealLabels, unitLabels } from '../format'
import type { Diet, Meal, RecipeDetails, Unit } from '../types'
import { useResource } from '../useResource'
import BaseDialog from './BaseDialog.vue'
import PageNotice from './PageNotice.vue'
import ServingsField from './ServingsField.vue'
import CustomSelect from './CustomSelect.vue'
import { session } from '../session'

const props = defineProps<{ recipe?: RecipeDetails; editing?: boolean; duplicate?: boolean }>()
const emit = defineEmits<{ close: []; saved: [recipe: RecipeDetails] }>()
const { data: ingredients, loading, error: loadError, reload } = useResource(api.ingredients)
const defaultServings = session.value?.user.household_size ?? 2
const title = ref(props.recipe?.title ? `${props.recipe.title}${props.duplicate ? ' — копия' : ''}`.slice(0, 160) : '')
const description = ref(props.recipe?.description ?? '')
const meal = ref<Meal>(props.recipe?.meal ?? 'dinner')
const diet = ref<Diet>(props.recipe?.diet ?? 'any')
const minutes = ref(props.recipe?.minutes ?? 30)
const servings = ref(props.recipe?.servings ?? (defaultServings >= 1 && defaultServings <= 100 ? defaultServings : 2))
const instructions = ref(props.recipe?.instructions.join('\n') ?? '')
const saving = ref(false)
const error = ref('')
const mealOptions = Object.entries(mealLabels).map(([value, label]) => ({ value, label }))
const dietOptions = Object.entries(dietLabels).map(([value, label]) => ({ value, label }))

interface Line {
  key: number
  ingredientId: number | ''
  quantity: string
  unit: Unit
}

let lineKey = 0
const lines = ref<Line[]>(props.recipe?.ingredients.map((line) => ({
  key: ++lineKey, ingredientId: line.ingredient_id, quantity: String(Number(line.quantity)), unit: line.unit,
})) ?? [{ key: ++lineKey, ingredientId: '', quantity: '', unit: 'g' }])

function unitsFor(line: Line): Unit[] {
  const ingredient = ingredients.value?.find((item) => item.id === line.ingredientId)
  return ingredient ? inputUnits[ingredient.unit] : ['g']
}

function ingredientOptionsFor(line: Line) {
  return [
    { value: '', label: 'Ингредиент', disabled: true },
    ...(ingredients.value ?? []).map((ingredient) => ({
      value: String(ingredient.id),
      label: ingredient.name,
      disabled: lines.value.some((item) => item.key !== line.key && item.ingredientId === ingredient.id),
    })),
  ]
}

function unitOptionsFor(line: Line) {
  return unitsFor(line).map((unit) => ({ value: unit, label: unitLabels[unit] }))
}

function setLineIngredient(line: Line, value: string) {
  line.ingredientId = value ? Number(value) : ''
  line.unit = unitsFor(line)[0]
}

function addLine() {
  lines.value.push({ key: ++lineKey, ingredientId: '', quantity: '', unit: 'g' })
}

async function save() {
  error.value = ''
  const steps = instructions.value.split(/\r?\n/).map((step) => step.trim()).filter(Boolean)
  if (!steps.length || steps.length > 40 || steps.some((step) => step.length > 1000)) {
    error.value = 'Добавьте от 1 до 40 шагов. Длина одного шага — до 1000 символов.'
    return
  }
  if (lines.value.some(({ quantity }) => Number(decimalInput(quantity)) <= 0)) {
    error.value = 'Укажите количество больше нуля для каждого ингредиента.'
    return
  }

  saving.value = true
  try {
    const body = {
      title: title.value.trim(), description: description.value.trim(), meal: meal.value, diet: diet.value,
      minutes: Number(minutes.value), servings: Number(servings.value), instructions: steps,
      ingredients: lines.value.map((line) => ({
        ingredient_id: Number(line.ingredientId), quantity: decimalInput(line.quantity), unit: line.unit,
      })),
    }
    const recipe = props.recipe && props.editing
      ? await api.updateRecipe(props.recipe.id, body)
      : await api.createRecipe(body)
    emit('saved', recipe)
  } catch (cause) {
    error.value = errorMessage(cause)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <BaseDialog :title="editing ? 'Редактировать рецепт' : duplicate ? 'Дублировать рецепт' : 'Новый рецепт'" :busy="saving" wide @close="emit('close')">
    <PageNotice v-if="loading || loadError" :loading="loading" :error="loadError" @retry="reload" />
    <div v-else-if="!ingredients?.length" class="form-stack">
      <p class="muted">Добавьте хотя бы один ингредиент в кладовую, чтобы составить рецепт.</p>
      <RouterLink class="button primary" :to="{ name: 'pantry', query: $route.query }">Открыть запасы</RouterLink>
    </div>
    <form v-else class="form-stack" @submit.prevent="save">
      <fieldset class="form-stack form-fieldset" :disabled="saving">
        <label class="field"><span>Название</span><input v-model="title" placeholder="Например, запечённые овощи" required maxlength="160" /></label>
        <label class="field"><span>Краткое описание</span><textarea v-model="description" placeholder="Можно оставить пустым" rows="2" maxlength="2000" /></label>
        <div class="form-grid">
          <div class="field"><span>Приём пищи</span><CustomSelect v-model="meal" :options="mealOptions" label="Приём пищи" /></div>
          <div class="field"><span>Тип питания</span><CustomSelect v-model="diet" :options="dietOptions" label="Тип питания" /></div>
          <label class="field"><span>Приготовление, мин</span><input v-model.number="minutes" type="number" min="1" max="1440" required /></label>
          <ServingsField v-model="servings" :disabled="saving" />
        </div>
        <fieldset class="form-fieldset recipe-lines">
          <legend>Ингредиенты</legend>
          <div v-for="(line, index) in lines" :key="line.key" class="recipe-line-fields">
            <div class="field">
              <span class="sr-only">Ингредиент {{ index + 1 }}</span>
              <CustomSelect :model-value="String(line.ingredientId)" :options="ingredientOptionsFor(line)" :label="`Ингредиент ${index + 1}`" @update:model-value="setLineIngredient(line, $event)" />
            </div>
            <label class="field"><span class="sr-only">Количество {{ index + 1 }}</span><input v-model="line.quantity" inputmode="decimal" pattern="[0-9]+([.,][0-9]{1,3})?" placeholder="Кол-во" required /></label>
            <div class="field">
              <span class="sr-only">Единица {{ index + 1 }}</span>
              <CustomSelect v-model="line.unit" :options="unitOptionsFor(line)" :label="`Единица ${index + 1}`" />
            </div>
            <button type="button" class="icon-button" :disabled="lines.length === 1" :aria-label="`Удалить ингредиент ${index + 1}`" @click="lines.splice(index, 1)"><Trash2 :size="17" /></button>
          </div>
          <button type="button" class="button small secondary" :disabled="lines.length >= Math.min(ingredients.length, 60)" @click="addLine"><Plus :size="16" /> Добавить строку</button>
        </fieldset>
        <label class="field"><span>Шаги приготовления</span><textarea v-model="instructions" rows="4" placeholder="Каждый шаг с новой строки" required /></label>
      </fieldset>
      <p v-if="error" class="error-message" role="alert">{{ error }}</p>
      <footer class="dialog-actions">
        <button type="submit" class="button primary" :disabled="saving"><LoaderCircle v-if="saving" :size="17" class="spinner" />{{ editing ? 'Сохранить изменения' : duplicate ? 'Создать копию' : 'Сохранить рецепт' }}</button>
      </footer>
    </form>
  </BaseDialog>
</template>
