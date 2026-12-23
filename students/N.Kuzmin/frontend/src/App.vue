<script setup lang="ts">
import { onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppShell from './components/AppShell.vue'
import { api } from './api'
import { session, setSession } from './session'

const route = useRoute()
const router = useRouter()
onMounted(() => {
  const token = session.value?.token
  if (!token) return
  void api.me().then((user) => {
    if (session.value?.token === token) setSession({ token, user })
  }).catch(() => { /* Keep the current session on a connection failure. */ })
})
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
