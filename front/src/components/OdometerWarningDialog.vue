<script setup lang="ts">
import { AlertTriangle } from '@lucide/vue'

import UiModal from '@/components/UiModal.vue'
import type { ApiWarning } from '@/types'

withDefaults(
  defineProps<{
    modelValue: boolean
    warnings: ApiWarning[]
    loading?: boolean
  }>(),
  { loading: false },
)

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  confirm: []
}>()
</script>

<template>
  <UiModal
    :model-value="modelValue"
    title="Проверьте показание"
    subtitle="Значение выглядит необычно, но может быть верным — например, после дальней поездки."
    size="sm"
    :close-on-backdrop="!loading"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div class="warning-list">
      <div v-for="warning in warnings" :key="warning.code" class="warning-item">
        <span class="warning-icon"><AlertTriangle :size="18" /></span>
        <p>{{ warning.message }}</p>
      </div>
    </div>
    <p class="warning-foot">
      Если вы уверены в значении, подтвердите сохранение. Его можно будет исправить позже с
      указанием причины.
    </p>
    <template #footer>
      <button type="button" class="btn btn-secondary" :disabled="loading" @click="emit('update:modelValue', false)">
        Вернуться и исправить
      </button>
      <button type="button" class="btn btn-primary" :disabled="loading" @click="emit('confirm')">
        {{ loading ? 'Сохраняем…' : 'Всё верно, сохранить' }}
      </button>
    </template>
  </UiModal>
</template>

<style scoped>
.warning-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.warning-item {
  display: flex;
  align-items: flex-start;
  gap: 11px;
  padding: 13px 14px;
  border: 1px solid #f0dfbf;
  border-radius: 14px;
  background: #fdf7ea;
  color: #6b532b;
  font-size: 13.5px;
  font-weight: 600;
  line-height: 1.5;
}

.warning-icon {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  flex: 0 0 auto;
  border-radius: 10px;
  background: var(--accent-soft);
  color: var(--accent-deep);
}

.warning-foot {
  margin-top: 14px;
  color: var(--muted);
  font-size: 12.5px;
  line-height: 1.55;
}
</style>
