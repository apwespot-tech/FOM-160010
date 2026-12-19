<script setup lang="ts">
import { CircleAlert, CircleCheck, Info, X } from '@lucide/vue'

import { useUiStore } from '@/stores/ui'

const ui = useUiStore()
</script>

<template>
  <div class="toast-host" aria-live="polite">
    <div v-for="toast in ui.toasts" :key="toast.id" class="toast" :class="`is-${toast.type}`">
      <span class="toast-icon">
        <CircleCheck v-if="toast.type === 'success'" :size="17" />
        <CircleAlert v-else-if="toast.type === 'error'" :size="17" />
        <Info v-else :size="17" />
      </span>
      <div class="grow">
        <div class="toast-title">{{ toast.title }}</div>
        <div v-if="toast.message" class="toast-message">{{ toast.message }}</div>
      </div>
      <button type="button" class="toast-close" aria-label="Скрыть уведомление" @click="ui.dismissToast(toast.id)">
        <X :size="15" />
      </button>
    </div>
  </div>
</template>
