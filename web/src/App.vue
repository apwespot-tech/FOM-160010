<script setup lang="ts">
import { RouterLink, RouterView, useRouter } from 'vue-router'

import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()

function logout() {
  auth.logout()
  router.push({ name: 'login' })
}
</script>

<template>
  <header class="header">
    <div class="container header-inner">
      <RouterLink to="/" class="logo">
        <span class="logo-bold">КИНО</span><span class="logo-bold-s">/</span><span  class="logo-light">ПЯТНИЦА</span>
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
  z-index: 10;
  margin-bottom: 20px;
  padding: 16px 0 28px;
  background: linear-gradient(to bottom, rgba(13, 1, 24, 0.85) 0%, rgba(13, 1, 24, 0) 100%);
}


.header-inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.logo {
  font-size: 1.6rem;
  letter-spacing: 0.02em;
  text-decoration: none;
  color: var(--text);
  font-size: 1.7rem;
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