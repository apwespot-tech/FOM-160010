<script setup lang="ts">
import { onMounted } from 'vue'
import { loadImpressions } from './data/impressions'

onMounted(async () => {
  try {
    await loadImpressions()
  } catch (error) {
    console.error('Не удалось загрузить впечатления:', error)
  }
})
</script>

<template>
  <RouterView />
</template>
