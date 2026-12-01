<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { RouterLink, RouterView, useRouter } from 'vue-router'

import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()

const isScrolled = ref(false)

function handleScroll() {
  isScrolled.value = window.scrollY > 12
}

function logout() {
  auth.logout()
  router.push({ name: 'login' })
}

onMounted(() => {
  handleScroll()
  window.addEventListener('scroll', handleScroll, { passive: true })
})

onUnmounted(() => {
  window.removeEventListener('scroll', handleScroll)
})
</script>

<template>
  <header class="header" :class="{ 'is-scrolled': isScrolled }">
    <div class="container header-inner">
      <RouterLink to="/" class="logo">
        <span class="logo-bold">КИНО</span><span class="logo-bold-s">/</span><span class="logo-light">ПЯТНИЦА</span>
      </RouterLink>

      <div v-if="auth.isAuthenticated" class="user">
        <span class="muted">{{ auth.user?.name }}</span>
        <button class="btn btn-ghost" @click="logout">Выйти</button>
      </div>
    </div>
  </header>

  <main class="container">
    <RouterView />
  </main>
</template>

<style scoped>
.header {
  position: sticky;
  top: 0;
  z-index: 30;
  margin-bottom: 20px;
  padding: 16px 0 28px;
  background: transparent;
}

.header::before {
  content: '';
  position: absolute;
  inset: 0;
  z-index: -1;
  pointer-events: none;
  background: linear-gradient(
    to bottom,
    rgba(13, 1, 24, 0.96) 0%,
    rgba(13, 1, 24, 0.86) 58%,
    rgba(13, 1, 24, 0.4) 84%,
    rgba(13, 1, 24, 0) 100%
  );
  opacity: 0;
  transition: opacity 0.25s ease;
}

.header.is-scrolled::before {
  opacity: 1;
}

.header-inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.logo {
  font-size: 1.7rem;
  letter-spacing: 0.02em;
  text-decoration: none;
  color: var(--text);
}

.logo-bold {
  font-weight: 900;
  background: var(--gradient);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  margin-right: 1px;
}

.logo-bold-s {
  font-weight: 900;
  background: var(--gradient);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}

.logo-light {
  font-weight: 300;
  margin-left: 1px;
}

.user {
  display: flex;
  align-items: center;
  gap: 12px;
}
</style>