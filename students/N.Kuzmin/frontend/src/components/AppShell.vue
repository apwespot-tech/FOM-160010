<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { BookOpen, CalendarDays, LogOut, ShoppingBasket, Wheat } from '@lucide/vue'
import { api, errorMessage } from '../api'
import { isMonday } from '../dates'
import { session, setSession } from '../session'
import BrandLogo from './BrandLogo.vue'

const route = useRoute()
const navigation = [
  { name: 'week', title: 'Меню недели', mobile: 'Меню', icon: CalendarDays },
  { name: 'recipes', title: 'Рецепты', mobile: 'Рецепты', icon: BookOpen },
  { name: 'pantry', title: 'Запасы дома', mobile: 'Запасы', icon: Wheat },
  { name: 'shopping', title: 'Список покупок', mobile: 'Покупки', icon: ShoppingBasket },
]
const weekQuery = computed(() => isMonday(route.query.week) ? { week: route.query.week } : undefined)
const activeSection = computed(() => route.name === 'recipe' ? 'recipes' : route.name)
const email = computed(() => session.value?.user.email ?? '')
const isSigningOut = ref(false)
const signOutError = ref('')

async function signOut() {
  isSigningOut.value = true
  signOutError.value = ''
  try {
    await api.logout()
    setSession(null)
  } catch (cause) {
    signOutError.value = errorMessage(cause)
  } finally {
    isSigningOut.value = false
  }
}
</script>

<template>
  <div class="app-layout">
    <a class="skip-link" href="#workspace">К содержанию</a>
    <aside class="app-sidebar">
      <RouterLink class="app-brand" :to="{ name: 'week', query: weekQuery }"><BrandLogo /></RouterLink>
      <nav class="app-nav" aria-label="Разделы">
        <RouterLink
          v-for="item in navigation"
          :key="item.name"
          :to="{ name: item.name, query: weekQuery }"
          class="nav-link"
          :class="{ 'nav-current': activeSection === item.name }"
        >
          <component :is="item.icon" :size="20" :stroke-width="1.7" />
          <span class="nav-full">{{ item.title }}</span>
          <span class="nav-short">{{ item.mobile }}</span>
        </RouterLink>
      </nav>
      <div class="account">
        <span class="account-initial" :title="email" aria-hidden="true">{{ email.charAt(0).toUpperCase() }}</span>
        <span class="account-email" :title="email">{{ email }}</span>
        <button type="button" class="icon-button" :disabled="isSigningOut" aria-label="Выйти из аккаунта" title="Выйти" @click="signOut">
          <LogOut :size="17" :stroke-width="1.8" /><span>Выйти</span>
        </button>
      </div>
    </aside>
    <main id="workspace" class="app-main" tabindex="-1">
      <p v-if="signOutError" class="error-message sign-out-error" role="alert">{{ signOutError }}</p>
      <slot />
    </main>
  </div>
</template>
