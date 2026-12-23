<script setup lang="ts">
import { computed, onMounted, onScopeDispose, ref } from 'vue'
import { ChevronDown } from '@lucide/vue'

export interface SelectOption { value: string; label: string; disabled?: boolean }
const props = defineProps<{
  modelValue: string
  options: SelectOption[]
  label: string
  disabled?: boolean
}>()
const emit = defineEmits<{ 'update:modelValue': [value: string] }>()
const root = ref<HTMLElement | null>(null)
const open = ref(false)
const selected = computed(() => props.options.find((option) => option.value === props.modelValue)?.label ?? props.options[0]?.label ?? '')

function closeOutside(event: PointerEvent) {
  if (!root.value?.contains(event.target as Node)) open.value = false
}
function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') open.value = false
  if (event.key === 'ArrowDown' && !open.value) { event.preventDefault(); open.value = true }
}
function choose(value: string) {
  if (props.options.find((option) => option.value === value)?.disabled) return
  emit('update:modelValue', value)
  open.value = false
}

onMounted(() => document.addEventListener('pointerdown', closeOutside))
onScopeDispose(() => document.removeEventListener('pointerdown', closeOutside))
</script>

<template>
  <div ref="root" class="custom-select" @keydown="onKeydown">
    <button type="button" class="custom-select-trigger" :aria-label="label" aria-haspopup="listbox" :aria-expanded="open" :disabled="disabled" @click="open = !open">
      <span>{{ selected }}</span><ChevronDown :size="17" :class="{ 'chevron-open': open }" />
    </button>
    <div v-if="open" class="custom-select-options" role="listbox" :aria-label="label">
      <button v-for="option in options" :key="option.value" type="button" role="option" :aria-selected="option.value === modelValue" :disabled="option.disabled" @click="choose(option.value)">{{ option.label }}</button>
    </div>
  </div>
</template>
