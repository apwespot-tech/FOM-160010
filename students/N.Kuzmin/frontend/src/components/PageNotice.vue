<script setup lang="ts">
import { CircleAlert, LoaderCircle } from '@lucide/vue'

defineProps<{ loading?: boolean; error?: string; text?: string }>()
defineEmits<{ retry: [] }>()
</script>

<template>
  <div v-if="loading" class="page-notice" role="status">
    <LoaderCircle :size="24" class="spinner" />
    <p>{{ text ?? 'Загружаем данные…' }}</p>
  </div>
  <div v-else-if="error" class="page-notice notice-error" role="alert">
    <CircleAlert :size="24" />
    <p>{{ error }}</p>
    <button class="button secondary small" type="button" @click="$emit('retry')">Повторить</button>
  </div>
</template>
