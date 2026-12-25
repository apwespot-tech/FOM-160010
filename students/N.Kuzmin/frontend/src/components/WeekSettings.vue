<script setup lang="ts">
import { computed, ref } from 'vue'
import { LoaderCircle } from '@lucide/vue'
import { api, errorMessage } from '../api'
import { decimalInput, dietLabels, plural } from '../format'
import type { WeekPlan } from '../types'
import { useResource } from '../useResource'
import BaseDialog from './BaseDialog.vue'
import PageNotice from './PageNotice.vue'
import CustomSelect from './CustomSelect.vue'
import { session, setSession } from '../session'

const props = defineProps<{ plan: WeekPlan }>()
const emit = defineEmits<{ close: []; saved: [plan: WeekPlan] }>()
const budget = ref(props.plan.budget === null ? '' : String(Number(props.plan.budget)))
const diet = ref(props.plan.diet)
const excluded = ref([...props.plan.excluded_ingredient_ids])
const householdSize = ref(session.value?.user.household_size ?? 1)
const search = ref('')
const saving = ref(false)
const error = ref('')
const { data: ingredients, loading, error: loadError, reload } = useResource(api.ingredients)
const options = computed(() => {
  const query = search.value.trim().toLocaleLowerCase('ru')
  return (ingredients.value ?? []).filter((ingredient) => ingredient.name.toLocaleLowerCase('ru').includes(query))
})
const dietOptions = Object.entries(dietLabels).map(([value, label]) => ({ value, label }))

async function save() {
  if (!Number.isInteger(Number(householdSize.value)) || Number(householdSize.value) < 1 || Number(householdSize.value) > 100) {
    error.value = 'Размер домохозяйства должен быть от 1 до 100 человек.'
    return
  }
  saving.value = true
  error.value = ''
  try {
    const updated = await api.setWeek(props.plan.week_start, {
      budget: decimalInput(budget.value) || null,
      diet: diet.value,
      excluded_ingredient_ids: excluded.value,
      household_size: Number(householdSize.value),
    })
    if (session.value) setSession({ token: session.value.token, user: { ...session.value.user, household_size: Number(householdSize.value) } })
    emit('saved', updated)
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
      <label class="field">
        <span>Размер домохозяйства, человек</span>
        <input v-model.number="householdSize" type="number" min="1" max="100" step="1" required :disabled="saving" />
        <small class="muted">Используется для расчёта питания на человека и новых блюд.</small>
      </label>
      <div class="field">
        <span>Предпочтения в питании</span>
        <CustomSelect v-model="diet" :options="dietOptions" label="Предпочтения в питании" :disabled="saving" />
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
