<script setup lang="ts">
import { ref, onMounted, onUnmounted, watch } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { useRouter, useRoute } from 'vue-router'
import { notificationsApi } from '@/api/notifications'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

const totalUnread = ref(0)
let pollingInterval: number | null = null

const STORAGE_KEY = 'lastSeenNotifications'

function getLastSeen(): string | null {
  return localStorage.getItem(STORAGE_KEY)
}

async function fetchUnread() {
  if (!auth.isAuthenticated) return
  try {
    const since = getLastSeen() || undefined
    const { data } = await notificationsApi.getUnread(since)
    totalUnread.value = data.total
  } catch {
    // игнорируем
  }
}

function startPolling() {
  stopPolling()
  fetchUnread()
  pollingInterval = window.setInterval(fetchUnread, 10000)
}

function stopPolling() {
  if (pollingInterval) {
    clearInterval(pollingInterval)
    pollingInterval = null
  }
}

function handleLogout() {
  auth.logout()
  router.push('/login')
}

// Следим за авторизацией
watch(() => auth.isAuthenticated, (isAuth) => {
  if (isAuth) {
    startPolling()
  } else {
    stopPolling()
    totalUnread.value = 0
  }
})

// Сбрасываем счётчик при переходе в заявки
watch(() => route.path, (newPath) => {
  if (newPath.startsWith('/requests')) {
    const now = new Date().toISOString()
    localStorage.setItem(STORAGE_KEY, now)
    totalUnread.value = 0
  }
})

onMounted(() => {
  if (auth.isAuthenticated) startPolling()
})

onUnmounted(() => {
  stopPolling()
})
</script>

<template>
  <div class="layout">
    <header class="navbar">
      <div class="navbar-inner">
        <router-link to="/" class="logo">
          <span class="logo-icon">📚</span>
          <span class="logo-text">Книжный круговорот</span>
        </router-link>

        <nav class="nav-links">
          <router-link to="/">Каталог</router-link>
          <template v-if="auth.isAuthenticated">
            <router-link to="/my-books">Мои книги</router-link>
            <router-link to="/requests" class="nav-link-with-badge">
              Заявки
              <span v-if="totalUnread > 0" class="nav-badge">
                {{ totalUnread > 99 ? '99+' : totalUnread }}
              </span>
            </router-link>
          </template>
        </nav>

        <div class="nav-actions">
          <template v-if="auth.isAuthenticated">
            <span class="user-name">{{ auth.user?.username }}</span>
            <button class="btn btn-ghost" @click="handleLogout">Выйти</button>
          </template>
          <template v-else>
            <router-link to="/login" class="btn btn-ghost">Войти</router-link>
            <router-link to="/register" class="btn btn-primary">Регистрация</router-link>
          </template>
        </div>
      </div>
    </header>

    <main class="content">
      <slot />
    </main>
  </div>
</template>

<style scoped>
.layout {
  min-height: 100vh;
  background: var(--color-bg);
  display: flex;
  flex-direction: column;
}

.navbar {
  background: #fff;
  border-bottom: 1px solid var(--color-border);
  padding: 0 24px;
  position: sticky;
  top: 0;
  z-index: 100;
}

.navbar-inner {
  max-width: 1200px;
  margin: 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: 60px;
  gap: 24px;
}

.logo {
  display: flex;
  align-items: center;
  gap: 8px;
  text-decoration: none;
  font-weight: 700;
  font-size: 17px;
  color: var(--color-text);
}

.logo-icon {
  font-size: 22px;
}

.logo-text {
  color: var(--color-primary);
}

.nav-links {
  display: flex;
  gap: 24px;
}

.nav-links a {
  color: var(--color-text-secondary);
  text-decoration: none;
  font-size: 15px;
  font-weight: 500;
  transition: color 0.15s;
  position: relative;
}

.nav-links a:hover {
  color: var(--color-primary);
  text-decoration: none;
}

.nav-links a.router-link-active {
  color: var(--color-primary);
}

/* Ссылка с бейджем */
.nav-link-with-badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.nav-badge {
  background: #ef4444;
  color: #fff;
  font-size: 11px;
  font-weight: 700;
  min-width: 18px;
  height: 18px;
  border-radius: 9px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0 5px;
  animation: pulse 2s infinite;
}

@keyframes pulse {
  0%, 100% { transform: scale(1); }
  50% { transform: scale(1.1); }
}

.nav-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.user-name {
  color: var(--color-text-secondary);
  font-size: 14px;
  font-weight: 500;
}

.content {
  flex: 1;
}

.btn {
  padding: 8px 20px;
  border-radius: var(--radius-pill);
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  text-decoration: none;
  border: none;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: all 0.15s;
  white-space: nowrap;
}

.btn-primary {
  background: var(--color-primary);
  color: #fff;
}

.btn-primary:hover {
  background: #3a7bc8;
  text-decoration: none;
  color: #fff;
}

.btn-ghost {
  background: transparent;
  color: var(--color-text-secondary);
}

.btn-ghost:hover {
  color: var(--color-primary);
  text-decoration: none;
}
</style>