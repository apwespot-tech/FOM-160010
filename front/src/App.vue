<script setup lang="ts">
import UiConfirmHost from '@/components/UiConfirmHost.vue'
import UiToastHost from '@/components/UiToastHost.vue'
</script>

<template>
  <RouterView />
  <UiToastHost />
  <UiConfirmHost />
</template>
