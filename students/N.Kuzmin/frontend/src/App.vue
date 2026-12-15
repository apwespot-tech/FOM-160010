<script setup lang="ts">
import { watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppShell from './components/AppShell.vue'
import { session } from './session'

const route = useRoute()
const router = useRouter()
watch(session, (value) => {
  if (!value && route.name && route.name !== 'auth') {
    void router.replace({ name: 'auth', query: { next: route.fullPath } })
  }
})
</script>

<template>
  <RouterView v-if="route.name === 'auth'" />
  <AppShell v-else-if="session">
    <RouterView />
  </AppShell>
</template>
