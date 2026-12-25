<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppSidebar from '../components/AppSidebar.vue'
import { impressions, loadImpressions } from '../data/impressions'
import { getWordForm } from '../utils/wordForms'

const route = useRoute()
const router = useRouter()

onMounted(() => {
  loadImpressions()
})

const profileName = computed(() => {
  try {
    const user = JSON.parse(localStorage.getItem('user') || '{}')
    return user.username || 'Пользователь'
  } catch {
    return 'Пользователь'
  }
})

const activePage = computed(() => {
  return route.name as 'home' | 'favorites' | 'stats' | 'settings'
})

function navigate(page: 'home' | 'favorites' | 'stats' | 'settings') {
  router.push({ name: page })
}

function logout() {
  localStorage.removeItem('access_token')
  localStorage.removeItem('user')
  impressions.value = []
  router.push({ name: 'login' })
}
</script>

<template>
  <div class="app">
    <AppSidebar
      :active-page="activePage"
      :profile-name="profileName"
      :impression-count="impressions.length"
      :impression-word="getWordForm(
        impressions.length,
        'впечатление',
        'впечатления',
        'впечатлений'
      )"
      @navigate="navigate"
      @logout="logout"
    />

    <main :class="['main-content', { 'detail-content': route.name === 'impression' }]">
      <RouterView />
    </main>
  </div>
</template>
