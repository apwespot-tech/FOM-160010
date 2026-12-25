<script setup lang="ts">
import { ref, watch } from 'vue'
import { LoaderCircle } from '@lucide/vue'
import { api, errorMessage } from '../api'
import { decimalInput, unitLabels } from '../format'
import type { BaseUnit, Ingredient } from '../types'
import BaseDialog from './BaseDialog.vue'
import CustomSelect from './CustomSelect.vue'

const props = defineProps<{ ingredient?: Ingredient }>()
const emit = defineEmits<{ close: []; saved: [ingredient: Ingredient] }>()
const name = ref(props.ingredient?.name ?? '')
const unit = ref<BaseUnit>(props.ingredient?.unit ?? 'g')
const price = ref(props.ingredient?.price == null ? '' : String(Number(props.ingredient.price)))
const priceQuantity = ref(props.ingredient ? String(Number(props.ingredient.price_quantity)) : '1000')
const nutrition = ref({ kcal: '', protein: '', fat: '', carbs: '' })
const labels = { kcal: 'Калории, ккал', protein: 'Белки, г', fat: 'Жиры, г', carbs: 'Углеводы, г' }
const unitOptions = [
  { value: 'g', label: 'Граммы (г)' },
  { value: 'ml', label: 'Миллилитры (мл)' },
  { value: 'pcs', label: 'Штуки (шт.)' },
]
const saving = ref(false)
const error = ref('')

watch(unit, (value) => { priceQuantity.value = value === 'pcs' ? '1' : '1000' })

async function save() {
  error.value = ''
  if (Number(decimalInput(priceQuantity.value)) <= 0) {
    error.value = 'Количество для цены должно быть больше нуля.'
    return
  }
  saving.value = true
  const pricing = { price: decimalInput(price.value) || null, price_quantity: decimalInput(priceQuantity.value) }
  try {
    const saved = props.ingredient ? await api.setPrice(props.ingredient.id, pricing) : await api.createIngredient({
      name: name.value.trim(), unit: unit.value, ...pricing,
      kcal: decimalInput(nutrition.value.kcal) || null,
      protein: decimalInput(nutrition.value.protein) || null,
      fat: decimalInput(nutrition.value.fat) || null,
      carbs: decimalInput(nutrition.value.carbs) || null,
    })
    emit('saved', saved)
  } catch (cause) {
    error.value = errorMessage(cause)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <BaseDialog :title="ingredient ? `Цена: ${ingredient.name}` : 'Новый ингредиент'" :busy="saving" @close="emit('close')">
    <form class="form-stack" @submit.prevent="save">
      <fieldset class="form-stack form-fieldset" :disabled="saving">
        <template v-if="!ingredient">
          <label class="field"><span>Название</span><input v-model="name" placeholder="Например, морковь" maxlength="120" required /></label>
        </template>
        <div class="field">
          <span>Базовая единица измерения</span>
          <CustomSelect v-model="unit" :options="unitOptions" label="Базовая единица измерения" :disabled="Boolean(ingredient)" />
        </div>
        <div class="form-grid">
          <label class="field"><span>Цена, ₽</span><input v-model="price" inputmode="decimal" pattern="[0-9]+([.,][0-9]{1,2})?" placeholder="Неизвестна" /></label>
          <label class="field"><span>За количество, {{ unitLabels[unit] }}</span><input v-model="priceQuantity" inputmode="decimal" pattern="[0-9]+([.,][0-9]{1,3})?" required /></label>
        </div>
        <details v-if="!ingredient" class="optional-fields">
          <summary>Пищевая ценность на {{ unit === 'pcs' ? '1 шт.' : `100 ${unitLabels[unit]}` }}</summary>
          <div class="form-grid">
            <label v-for="(label, name) in labels" :key="name" class="field"><span>{{ label }}</span><input v-model="nutrition[name]" inputmode="decimal" pattern="[0-9]+([.,][0-9]{1,3})?" placeholder="Неизвестно" /></label>
          </div>
        </details>
      </fieldset>
      <p v-if="error" class="error-message" role="alert">{{ error }}</p>
      <footer class="dialog-actions">
        <button type="submit" class="button primary" :disabled="saving"><LoaderCircle v-if="saving" :size="17" class="spinner" />{{ ingredient ? 'Сохранить цену' : 'Добавить ингредиент' }}</button>
      </footer>
    </form>
  </BaseDialog>
</template>
