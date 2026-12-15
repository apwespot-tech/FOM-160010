<script setup lang="ts">
import { onMounted, ref, useId } from 'vue'
import { X } from '@lucide/vue'

const props = defineProps<{ title: string; busy?: boolean; wide?: boolean }>()
const emit = defineEmits<{ close: [] }>()
const dialog = ref<HTMLDialogElement | null>(null)
const titleId = useId()

onMounted(() => dialog.value?.showModal())

function close() {
  if (!props.busy) dialog.value?.close()
}

function onBackdrop(event: MouseEvent) {
  if (event.target === dialog.value) close()
}
</script>

<template>
  <dialog
    ref="dialog"
    class="dialog"
    :class="{ 'dialog-wide': wide }"
    :aria-labelledby="titleId"
    @click="onBackdrop"
    @close="emit('close')"
    @cancel="busy && $event.preventDefault()"
  >
    <div class="dialog-inner">
      <header class="dialog-header">
        <h2 :id="titleId">{{ title }}</h2>
        <button type="button" class="icon-button" aria-label="Закрыть" :disabled="busy" @click="close">
          <X :size="21" />
        </button>
      </header>
      <slot :close="close" />
    </div>
  </dialog>
</template>
