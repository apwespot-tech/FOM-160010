<script setup lang="ts">
import { ref, onMounted, onUnmounted, watch } from 'vue'
import { notificationsApi } from '@/api/notifications'
import { useAuthStore } from '@/stores/auth'
import { useRouter } from 'vue-router'

const auth = useAuthStore()
const router = useRouter()

const unreadCount = ref(0)
const details = ref({ new_requests: 0, status_changes: 0, unread_messages: 0 })
let pollingInterval: number | null = null

const STORAGE_KEY = 'lastSeenNotifications'

function getLastSeen(): string | null {
  return localStorage.getItem(STORAGE_KEY)
}

function markAsSeen() {
  localStorage.setItem(STORAGE_KEY, new Date().toISOString())
  unreadCount.value = 0
  details.value = { new_requests: 0, status_changes: 0, unread_messages: 0 }
}

async function fetchUnread() {
  if (!auth.isAuthenticated) return
  try {
    const since = getLastSeen() || undefined
    const { data } = await notificationsApi.getUnread(since)
    unreadCount.value = data.total
    details.value = {
      new_requests: data.new_requests,
      status_changes: data.status_changes,
      unread_messages: data.unread_messages
    }
  } catch {
    // тихо игнорируем ошибки polling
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

function handleClick() {
  markAsSeen()
  router.push('/requests')
}

// При смене авторизации — старт/стоп polling
watch(() => auth.isAuthenticated, (isAuth) => {
  if (isAuth) {
    startPolling()
  } else {
    stopPolling()
    unreadCount.value = 0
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
  <button
    v-if="auth.isAuthenticated"
    class="notification-bell"
    @click="handleClick"
    :title="`Новых заявок: ${details.new_requests}, изменения статусов: ${details.status_changes}, сообщений: ${details.unread_messages}`"
  >
    <span class="bell-icon">🔔</span>
    <span v-if="unreadCount > 0" class="badge">
      {{ unreadCount > 99 ? '99+' : unreadCount }}
    </span>
  </button>
</template>

<style scoped>
.notification-bell {
  position: relative;
  background: transparent;
  border: none;
  cursor: pointer;
  padding: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: transform 0.15s;
}

.notification-bell:hover {
  transform: scale(1.15);
}

.bell-icon {
  font-size: 22px;
}

.badge {
  position: absolute;
  top: 0;
  right: 0;
  background: #ef4444;
  color: #fff;
  font-size: 11px;
  font-weight: 700;
  min-width: 18px;
  height: 18px;
  border-radius: 9px;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0 5px;
  box-shadow: 0 2px 4px rgba(239, 68, 68, 0.4);
  animation: pulse 2s infinite;
}

@keyframes pulse {
  0%, 100% { transform: scale(1); }
  50% { transform: scale(1.1); }
}
</style>