<script setup lang="ts">
import { Minus, Plus } from '@lucide/vue'

const servings = defineModel<number>({ required: true })
defineProps<{ disabled?: boolean }>()
</script>

<template>
  <div class="field">
    <span>Количество порций</span>
    <div class="number-stepper">
      <button class="icon-button" type="button" aria-label="Уменьшить количество порций" :disabled="disabled || servings <= 1" @click="servings = Number(servings) - 1"><Minus :size="17" /></button>
      <input v-model.number="servings" type="number" min="1" max="100" required :disabled="disabled" aria-label="Количество порций" />
      <button class="icon-button" type="button" aria-label="Увеличить количество порций" :disabled="disabled || servings >= 100" @click="servings = Number(servings) + 1"><Plus :size="17" /></button>
    </div>
  </div>
</template>
