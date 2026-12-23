<script setup lang="ts">
import { ref, onMounted, onUnmounted, computed, watch } from 'vue'
import { requestsApi, type BookRequest } from '@/api/requests'
import { booksApi, type Book } from '@/api/books'
import { useAuthStore } from '@/stores/auth'
import { notificationsApi, type UnreadNotifications } from '@/api/notifications'
import Chat from '@/components/Chat.vue'

const auth = useAuthStore()
const activeTab = ref<'my' | 'received'>('my')
const myRequests = ref<BookRequest[]>([])
const receivedRequests = ref<BookRequest[]>([])
const booksMap = ref<Map<number, Book>>(new Map())
const loading = ref(false)
const actionLoading = ref<number | null>(null)
const error = ref<string | null>(null)
const successMessage = ref<string | null>(null)

// Состояние открытого чата
const openChatId = ref<number | null>(null)

// Уведомления
const notifications = ref<UnreadNotifications>({
  new_requests: 0,
  status_changes: 0,
  unread_messages_by_request: {},
  total: 0
})
const lastSeen = ref<string | null>(null)
let pollingInterval: number | null = null

function toggleChat(requestId: number) {
  openChatId.value = openChatId.value === requestId ? null : requestId
  
  // Сбрасываем счётчик сообщений для этой заявки
  if (notifications.value.unread_messages_by_request[requestId]) {
    delete notifications.value.unread_messages_by_request[requestId]
  }
  
  // Обновляем lastSeen, чтобы polling не возвращал старые сообщения
  markAsSeen()
}

const statusLabels: Record<string, string> = {
  pending: 'Ожидает',
  approved: 'Одобрена',
  rejected: 'Отклонена',
  returned: 'Возвращена'
}

const statusClass: Record<string, string> = {
  pending: 'status-pending',
  approved: 'status-approved',
  rejected: 'status-rejected',
  returned: 'status-returned'
}

async function fetchAll() {
  loading.value = true
  error.value = null
  try {
    const [myRes, receivedRes] = await Promise.all([
      requestsApi.my(),
      requestsApi.received()
    ])
    
    myRequests.value = myRes.data.sort(
      (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
    )
    receivedRequests.value = receivedRes.data.sort(
      (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
    )

    const allBookIds = new Set<number>()
    ;[...myRequests.value, ...receivedRequests.value].forEach(r => allBookIds.add(r.book_id))

    for (const bookId of allBookIds) {
      try {
        const { data } = await booksApi.getById(bookId)
        booksMap.value.set(bookId, data)
      } catch {
        
      }
    }
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Ошибка загрузки заявок'
  } finally {
    loading.value = false
  }
}

async function doAction(action: 'approve' | 'reject' | 'return', requestId: number) {
  actionLoading.value = requestId
  error.value = null
  successMessage.value = null
  try {
    if (action === 'approve') await requestsApi.approve(requestId)
    else if (action === 'reject') await requestsApi.reject(requestId)
    else if (action === 'return') await requestsApi.returnBook(requestId)
    successMessage.value = 'Действие выполнено'
    await fetchAll()
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Ошибка'
  } finally {
    actionLoading.value = null
  }
}

async function fetchNotifications() {
  if (!auth.isAuthenticated) return
  try {
    const since = lastSeen.value || undefined
    const { data } = await notificationsApi.getUnread(since)
    notifications.value = data
  } catch {
    // игнорируем
  }
}

function markAsSeen() {
  lastSeen.value = new Date().toISOString()
  localStorage.setItem('lastSeenNotifications', lastSeen.value)
  notifications.value = {
    new_requests: 0,
    status_changes: 0,
    unread_messages_by_request: {},
    total: 0
  }
}

function startPolling() {
  stopPolling()
  fetchNotifications()
  pollingInterval = window.setInterval(fetchNotifications, 10000)
}

function stopPolling() {
  if (pollingInterval) {
    clearInterval(pollingInterval)
    pollingInterval = null
  }
}

const currentRequests = computed(() =>
  activeTab.value === 'my' ? myRequests.value : receivedRequests.value
)

// При смене вкладки сбрасываем соответствующий индикатор
watch(activeTab, (newTab) => {
  if (newTab === 'received') {
    notifications.value.new_requests = 0
  } else if (newTab === 'my') {
    notifications.value.status_changes = 0
  }
})

onMounted(() => {
  // Загружаем lastSeen из localStorage
  lastSeen.value = localStorage.getItem('lastSeenNotifications')
  
  fetchAll()
  
  if (auth.isAuthenticated) {
    startPolling()
  }
})

onUnmounted(() => {
  stopPolling()
})
</script>

<template>
  <MainLayout>
    <div class="page">
      <h1>Заявки</h1>

      <div class="tabs">
        <button
          :class="['tab', activeTab === 'my' ? 'active' : '']"
          @click="activeTab = 'my'"
        >
          Мои заявки
          <span v-if="notifications.status_changes > 0" class="notification-dot">
            {{ notifications.status_changes }}
          </span>
        </button>
        <button
          :class="['tab', activeTab === 'received' ? 'active' : '']"
          @click="activeTab = 'received'"
        >
          Заявки на мои книги
          <span v-if="notifications.new_requests > 0" class="notification-dot">
            {{ notifications.new_requests }}
          </span>
        </button>
      </div>

      <p v-if="error" class="error-box">{{ error }}</p>
      <p v-if="successMessage" class="success-box">{{ successMessage }}</p>

      <div v-if="loading" class="status">Загрузка...</div>

      <div v-else-if="currentRequests.length === 0" class="empty">
        {{ activeTab === 'my' ? 'Вы ещё не создавали заявок' : 'На ваши книги пока нет заявок' }}
      </div>

      <div v-else class="requests-list">
        <div
          v-for="req in currentRequests"
          :key="req.id"
          class="request-card-wrapper"
        >
          <div class="request-card">
            <div class="request-info">
              <router-link :to="`/books/${req.book_id}`" class="book-title">
                {{ booksMap.get(req.book_id)?.title || `Книга #${req.book_id}` }}
              </router-link>
              <p class="book-author">
                {{ booksMap.get(req.book_id)?.author || '' }}
              </p>
              <span :class="['status-badge', statusClass[req.status] || '']">
                {{ statusLabels[req.status] || req.status }}
              </span>
              <p class="date">
                {{ new Date(req.created_at).toLocaleDateString('ru-RU') }}
              </p>
            </div>

            <div class="request-actions">
              <!-- 💬 Кнопка чата с индикатором -->
              <button
                class="btn btn-chat"
                @click="toggleChat(req.id)"
              >
                💬 Чат
                <span v-if="notifications.unread_messages_by_request[req.id]" class="chat-badge">
                  {{ notifications.unread_messages_by_request[req.id] }}
                </span>
              </button>

              <template v-if="activeTab === 'received' && req.status === 'pending'">
                <button
                  class="btn btn-success"
                  :disabled="actionLoading === req.id"
                  @click="doAction('approve', req.id)"
                >
                  {{ actionLoading === req.id ? '...' : 'Одобрить' }}
                </button>
                <button
                  class="btn btn-outline danger"
                  :disabled="actionLoading === req.id"
                  @click="doAction('reject', req.id)"
                >
                  {{ actionLoading === req.id ? '...' : 'Отклонить' }}
                </button>
              </template>

              <template v-if="activeTab === 'received' && req.status === 'approved'">
                <button
                  class="btn btn-primary"
                  :disabled="actionLoading === req.id"
                  @click="doAction('return', req.id)"
                >
                  {{ actionLoading === req.id ? '...' : 'Отметить возврат' }}
                </button>
              </template>

              <template v-if="activeTab === 'my' && req.status === 'pending'">
                <span class="muted">Ожидает ответа владельца</span>
              </template>
            </div>
          </div>

          <!-- 💬 Чат раскрывается под карточкой -->
          <div v-if="openChatId === req.id" class="chat-wrapper">
            <Chat :request-id="req.id" />
          </div>
        </div>
      </div>
    </div>
  </MainLayout>
</template>

<style scoped>
.page { max-width: 900px; margin: 0 auto; padding: 24px; }
.page h1 { margin: 0 0 24px; font-size: 28px; font-weight: 700; }

.tabs { display: flex; gap: 8px; margin-bottom: 24px; border-bottom: 1px solid var(--color-border); }
.tab {
  padding: 12px 20px; background: none; border: none; cursor: pointer;
  font-size: 15px; color: var(--color-text-secondary); border-bottom: 2px solid transparent;
  margin-bottom: -1px; font-weight: 500; transition: all 0.15s;
  display: flex;
  align-items: center;
  gap: 8px;
}
.tab.active { color: var(--color-primary); border-bottom-color: var(--color-primary); font-weight: 600; }
.tab:hover { color: var(--color-primary); }

/* Индикатор уведомлений на вкладках */
.notification-dot {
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
  animation: pulse 2s infinite;
}

@keyframes pulse {
  0%, 100% { transform: scale(1); }
  50% { transform: scale(1.1); }
}

.error-box {
  background: #fee2e2; color: #991b1b; padding: 12px 16px; border-radius: var(--radius-md); margin-bottom: 16px;
}
.success-box {
  background: #dcfce7; color: #166534; padding: 12px 16px; border-radius: var(--radius-md); margin-bottom: 16px;
}

.status, .empty { text-align: center; padding: 60px; color: var(--color-text-secondary); }

.requests-list { display: flex; flex-direction: column; gap: 12px; }

.request-card-wrapper {
  display: flex;
  flex-direction: column;
}

.request-card {
  background: #fff; border-radius: var(--radius-md); padding: 20px;
  box-shadow: var(--shadow-sm); border: 1px solid var(--color-border);
  display: flex; justify-content: space-between; align-items: center; gap: 20px;
}

.request-info { flex: 1; }
.book-title {
  font-size: 17px; font-weight: 600; color: var(--color-text); text-decoration: none;
}
.book-title:hover { color: var(--color-primary); text-decoration: none; }
.book-author { margin: 4px 0 0; color: var(--color-text-secondary); font-size: 14px; }

.status-badge {
  display: inline-block; padding: 4px 12px; border-radius: var(--radius-pill); font-size: 13px;
  margin-top: 8px; font-weight: 500;
}
.status-pending { background: #fef3c7; color: #92400e; }
.status-approved { background: #dbeafe; color: #1e40af; }
.status-rejected { background: #fee2e2; color: #991b1b; }
.status-returned { background: #dcfce7; color: #166534; }

.date { margin: 6px 0 0; font-size: 12px; color: #9ca3af; }

.request-actions { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }

.btn {
  padding: 10px 20px; border-radius: var(--radius-pill); font-size: 14px; cursor: pointer; border: none;
  white-space: nowrap; font-weight: 500; transition: all 0.15s;
  position: relative;
}
.btn-primary { background: var(--color-primary); color: #fff; }
.btn-primary:hover { background: #3a7bc8; }
.btn-success { background: var(--color-success); color: #fff; }
.btn-success:hover { background: #059669; }
.btn-outline { background: transparent; border: 1px solid var(--color-border); color: var(--color-text-secondary); }
.btn-outline.danger { border-color: var(--color-error); color: var(--color-error); }
.btn-outline.danger:hover { background: #fee2e2; }
.btn:disabled { opacity: 0.6; cursor: not-allowed; }

.btn-chat {
  background: #eef2ff;
  color: var(--color-primary);
  border: 1px solid #c7d2fe;
}
.btn-chat:hover {
  background: #dbeafe;
}

/* Индикатор новых сообщений на кнопке чата */
.chat-badge {
  position: absolute;
  top: -6px;
  right: -6px;
  background: #ef4444;
  color: #fff;
  font-size: 10px;
  font-weight: 700;
  min-width: 16px;
  height: 16px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0 4px;
  box-shadow: 0 2px 4px rgba(239, 68, 68, 0.4);
}

.muted { color: #9ca3af; font-size: 14px; }

.chat-wrapper {
  margin-top: 12px;
  width: 100%;
}
</style>