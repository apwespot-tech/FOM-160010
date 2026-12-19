<script setup lang="ts">
import { X } from '@lucide/vue'
import { nextTick, onBeforeUnmount, onMounted, ref, useSlots, watch } from 'vue'

const props = withDefaults(
  defineProps<{
    modelValue: boolean
    title: string
    subtitle?: string
    size?: 'sm' | 'md' | 'lg'
    closeOnBackdrop?: boolean
  }>(),
  { subtitle: '', size: 'md', closeOnBackdrop: true },
)

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
}>()

const slots = useSlots()
const panelRef = ref<HTMLElement | null>(null)
let previousOverflow = ''

function close(): void {
  emit('update:modelValue', false)
}

function onBackdrop(): void {
  if (props.closeOnBackdrop) close()
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape' && props.modelValue) {
    event.stopPropagation()
    close()
  }
}

watch(
  () => props.modelValue,
  async (open) => {
    if (typeof document === 'undefined') return
    if (open) {
      previousOverflow = document.body.style.overflow
      document.body.style.overflow = 'hidden'
      await nextTick()
      panelRef.value?.focus()
    } else {
      document.body.style.overflow = previousOverflow
    }
  },
)

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
  if (typeof document !== 'undefined') document.body.style.overflow = previousOverflow
})
</script>

<template>
  <Teleport to="body">
    <div v-if="modelValue" class="modal-backdrop" @mousedown.self="onBackdrop">
      <section
        ref="panelRef"
        class="modal-panel"
        :class="`is-${size}`"
        role="dialog"
        aria-modal="true"
        :aria-label="title"
        tabindex="-1"
      >
        <header class="modal-head">
          <div class="grow">
            <h2 class="modal-title">{{ title }}</h2>
            <p v-if="subtitle" class="modal-subtitle">{{ subtitle }}</p>
          </div>
          <button type="button" class="icon-btn" aria-label="Закрыть" @click="close">
            <X :size="19" />
          </button>
        </header>
        <div class="modal-body">
          <slot />
        </div>
        <footer v-if="slots.footer" class="modal-foot" :class="{ 'modal-foot-split': slots['footer-start'] }">
          <slot name="footer-start" />
          <div class="row wrap modal-foot-actions">
            <slot name="footer" />
          </div>
        </footer>
      </section>
    </div>
  </Teleport>
</template>

<style scoped>
.modal-foot-actions {
  justify-content: flex-end;
  gap: 10px;
}
</style>
