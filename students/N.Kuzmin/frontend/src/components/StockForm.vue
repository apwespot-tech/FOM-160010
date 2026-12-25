<script setup lang="ts">
import { ref } from 'vue'
import { LoaderCircle } from '@lucide/vue'
import { api, errorMessage } from '../api'
import { decimalInput, inputUnits, unitLabels } from '../format'
import type { Ingredient, PantryStock, Unit } from '../types'
import BaseDialog from './BaseDialog.vue'
import CustomSelect from './CustomSelect.vue'

const props = defineProps<{ ingredient: Ingredient; stock?: PantryStock }>()
const emit = defineEmits<{ close: []; saved: [stock: PantryStock] }>()
const quantity = ref(props.stock?.quantity ?? '')
const unit = ref<Unit>(props.stock?.unit ?? props.ingredient.unit)
const saving = ref(false)
const error = ref('')
const unitOptions = inputUnits[props.ingredient.unit].map((value) => ({ value, label: unitLabels[value] }))

async function save() {
  saving.value = true
  error.value = ''
  try {
    emit('saved', await api.setStock(props.ingredient.id, { quantity: decimalInput(quantity.value), unit: unit.value }))
  } catch (cause) {
    error.value = errorMessage(cause)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <BaseDialog :title="`Запас: ${ingredient.name}`" :busy="saving" @close="emit('close')">
    <form class="form-stack" @submit.prevent="save">
      <p class="muted dialog-intro">Список покупок учтёт это количество. Укажите 0, если запаса больше нет.</p>
      <div class="form-grid">
        <label class="field"><span>Остаток дома</span><input v-model="quantity" inputmode="decimal" pattern="[0-9]+([.,][0-9]{1,3})?" placeholder="0" required :disabled="saving" /></label>
        <div class="field">
          <span>Единица измерения</span>
          <CustomSelect v-model="unit" :options="unitOptions" label="Единица измерения" :disabled="saving" />
        </div>
      </div>
      <p v-if="error" class="error-message" role="alert">{{ error }}</p>
      <footer class="dialog-actions"><button class="button primary" type="submit" :disabled="saving"><LoaderCircle v-if="saving" :size="17" class="spinner" /> Сохранить запас</button></footer>
    </form>
  </BaseDialog>
</template>
