<script setup lang="ts">
import { computed, ref } from 'vue'
import { LoaderCircle } from '@lucide/vue'
import { api, errorMessage } from '../api'
import { decimalInput, dietLabels, plural } from '../format'
import type { WeekPlan } from '../types'
import { useResource } from '../useResource'
import BaseDialog from './BaseDialog.vue'
import PageNotice from './PageNotice.vue'

const props = defineProps<{ plan: WeekPlan }>()
const emit = defineEmits<{ close: []; saved: [plan: WeekPlan] }>()
const budget = ref(props.plan.budget ?? '')
const diet = ref(props.plan.diet)
const excluded = ref([...props.plan.excluded_ingredient_ids])
const search = ref('')
const saving = ref(false)
const error = ref('')
const { data: ingredients, loading, error: loadError, reload } = useResource(api.ingredients)
const options = computed(() => {
  const query = search.value.trim().toLocaleLowerCase('ru')
  return (ingredients.value ?? []).filter((ingredient) => ingredient.name.toLocaleLowerCase('ru').includes(query))
})

async function save() {
  saving.value = true
  error.value = ''
  try {
    emit('saved', await api.setWeek(props.plan.week_start, {
      budget: decimalInput(budget.value) || null,
      diet: diet.value,
      excluded_ingredient_ids: excluded.value,
    }))
  } catch (cause) {
    error.value = errorMessage(cause)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <BaseDialog title="Настройки недели" :busy="saving" @close="emit('close')">
    <form class="form-stack" @submit.prevent="save">
      <label class="field">
        <span>Бюджет на продукты, ₽</span>
        <input v-model="budget" inputmode="decimal" pattern="[0-9]+([.,][0-9]{1,2})?" placeholder="Без ограничения" :disabled="saving" />
      </label>
      <div class="field">
        <label for="week-diet">Предпочтения в питании</label>
        <select id="week-diet" v-model="diet" :disabled="saving">
          <option v-for="(label, value) in dietLabels" :key="value" :value="value">{{ label }}</option>
        </select>
      </div>
      <fieldset class="field exclusion-field" :disabled="saving">
        <legend>Исключаемые продукты</legend>
        <small class="muted">Помощник учтёт ограничения при подборе меню.</small>
        <PageNotice v-if="loading || loadError" :loading="loading" :error="loadError" @retry="reload" />
        <template v-else>
          <input v-model="search" type="search" aria-label="Поиск исключаемых продуктов" placeholder="Поиск по названию" />
          <div class="check-options">
            <label v-for="ingredient in options" :key="ingredient.id" class="check-option">
              <input v-model="excluded" type="checkbox" :value="ingredient.id" />{{ ingredient.name }}
            </label>
            <p v-if="!options.length" class="muted">Ингредиенты не найдены.</p>
          </div>
          <small v-if="excluded.length" class="muted">Выбрано {{ plural(excluded.length, 'продукт', 'продукта', 'продуктов') }}</small>
        </template>
      </fieldset>
      <p v-if="error" class="error-message" role="alert">{{ error }}</p>
      <footer class="dialog-actions">
        <button class="button primary" type="submit" :disabled="saving"><LoaderCircle v-if="saving" :size="17" class="spinner" />Сохранить настройки</button>
      </footer>
    </form>
  </BaseDialog>
</template>
