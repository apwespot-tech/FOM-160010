
<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppSidebar from '../components/AppSidebar.vue'
import { impressions } from '../data/impressions'
import { profileName } from '../data/profile'
import { getWordForm } from '../utils/wordForms'

const route = useRoute()
const router = useRouter()

const activePage = computed(() => {
  return route.name as 'home' | 'favorites' | 'stats' | 'settings'
})

function navigate(page: 'home' | 'favorites' | 'stats' | 'settings') {
  router.push({ name: page })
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
    />

    <main :class="['main-content', { 'detail-content': route.name === 'impression' }]">
      <RouterView />
    </main>
  </div>
</template>
