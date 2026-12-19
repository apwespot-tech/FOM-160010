<script setup lang="ts">
import { AlertTriangle } from '@lucide/vue'

import UiModal from '@/components/UiModal.vue'
import { useUiStore } from '@/stores/ui'

const ui = useUiStore()

function onOpenChange(value: boolean): void {
  if (!value) ui.resolveConfirm(false)
}
</script>

<template>
  <UiModal
    :model-value="ui.confirmState.open"
    :title="ui.confirmState.options.title"
    size="sm"
    @update:model-value="onOpenChange"
  >
    <div class="confirm-body">
      <span class="confirm-icon" :class="{ 'is-danger': ui.confirmState.options.danger }">
        <AlertTriangle :size="22" />
      </span>
      <p class="confirm-text">{{ ui.confirmState.options.message }}</p>
    </div>
    <template #footer>
      <button type="button" class="btn btn-secondary" @click="ui.resolveConfirm(false)">
        {{ ui.confirmState.options.cancelLabel || 'Отмена' }}
      </button>
      <button
        type="button"
        class="btn"
        :class="ui.confirmState.options.danger ? 'btn-danger' : 'btn-dark'"
        @click="ui.resolveConfirm(true)"
      >
        {{ ui.confirmState.options.confirmLabel || 'Подтвердить' }}
      </button>
    </template>
  </UiModal>
</template>

<style scoped>
.confirm-body {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  padding-bottom: 4px;
}

.confirm-icon {
  display: grid;
  place-items: center;
  width: 46px;
  height: 46px;
  flex: 0 0 auto;
  border-radius: 14px;
  background: var(--accent-soft);
  color: var(--accent-deep);
}

.confirm-icon.is-danger {
  background: var(--red-soft);
  color: var(--red);
}

.confirm-text {
  padding-top: 2px;
  color: var(--ink-2);
  font-size: 14px;
  line-height: 1.6;
}
</style>
