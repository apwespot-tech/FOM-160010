<script setup lang="ts">
import { ref, onMounted, onUnmounted, nextTick, watch } from 'vue'
import { messagesApi, type Message } from '@/api/messages'
import { useAuthStore } from '@/stores/auth'

const props = defineProps<{
  requestId: number
}>()

const auth = useAuthStore()
const messages = ref<Message[]>([])
const newMessage = ref('')
const sending = ref(false)
const error = ref<string | null>(null)
const messagesContainer = ref<HTMLElement | null>(null)
let pollingInterval: number | null = null
let lastMessageId = 0

async function fetchMessages(initial = false) {
  try {
    const afterId = initial ? undefined : lastMessageId
    const { data } = await messagesApi.get(props.requestId, afterId)

    if (data.length > 0) {
      if (initial) {
        messages.value = data
      } else {
        // Защита от дубликатов — добавляем только те, которых ещё нет
        const existingIds = new Set(messages.value.map(m => m.id))
        const newOnes = data.filter(m => !existingIds.has(m.id))
        if (newOnes.length > 0) {
          messages.value.push(...newOnes)
          await nextTick()
          scrollToBottom()
        }
      }
      lastMessageId = data[data.length - 1].id
    }

    error.value = null
  } catch (e: any) {
    // Показываем ошибку загрузки только если она реальная (не 401, не таймаут polling)
    if (e.response?.status !== 401) {
      error.value = e.response?.data?.detail || 'Ошибка загрузки сообщений'
    }
  }
}

function scrollToBottom() {
  if (messagesContainer.value) {
    messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight
  }
}

async function sendMessage() {
  const text = newMessage.value.trim()
  if (!text || sending.value) return

  sending.value = true
  error.value = null

  try {
    const { data } = await messagesApi.send(props.requestId, text)
    // Добавляем локально сразу — не ждём polling
    messages.value.push(data)
    lastMessageId = data.id
    newMessage.value = ''
    await nextTick()
    scrollToBottom()
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось отправить сообщение'
  } finally {
    sending.value = false
  }
}

function startPolling() {
  pollingInterval = window.setInterval(() => {
    fetchMessages(false)
  }, 3000)
}

function stopPolling() {
  if (pollingInterval) {
    clearInterval(pollingInterval)
    pollingInterval = null
  }
}

// Сброс при смене заявки
watch(() => props.requestId, () => {
  stopPolling()
  messages.value = []
  lastMessageId = 0
  error.value = null
  newMessage.value = ''
  fetchMessages(true).then(startPolling)
})

onMounted(() => {
  fetchMessages(true).then(startPolling)
})

onUnmounted(() => {
  stopPolling()
})
</script>

<template>
  <div class="chat">
    <div class="chat-header">
      <h3>💬 Чат по заявке</h3>
    </div>

    <div ref="messagesContainer" class="messages">
      <div v-if="messages.length === 0" class="no-messages">
        Напишите первое сообщение
      </div>

      <div
        v-for="msg in messages"
        :key="msg.id"
        :class="['message', msg.sender_id === auth.user?.id ? 'own' : 'other']"
      >
        <div class="message-sender">{{ msg.sender_username }}</div>
        <div class="message-text">{{ msg.text }}</div>
        <div class="message-time">
          {{ new Date(msg.created_at).toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' }) }}
        </div>
      </div>
    </div>

    <p v-if="error" class="error-box">{{ error }}</p>

    <form @submit.prevent="sendMessage" class="input-area">
      <input
        v-model="newMessage"
        placeholder="Напишите сообщение..."
        :disabled="sending"
      />
      <button type="submit" class="btn-send" :disabled="sending || !newMessage.trim()">
        {{ sending ? '...' : '➤' }}
      </button>
    </form>
  </div>
</template>

<style scoped>
.chat {
  background: #fff;
  border-radius: var(--radius-lg);
  border: 1px solid var(--color-border);
  overflow: hidden;
  display: flex;
  flex-direction: column;
  height: 500px;
  box-shadow: var(--shadow-sm);
}

.chat-header {
  padding: 16px 20px;
  background: linear-gradient(135deg, #5BA3F5 0%, #7AB8FF 100%);
  color: #fff;
}

.chat-header h3 {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
}

.messages {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  background: #f8f9fa;
}

.no-messages {
  text-align: center;
  color: var(--color-text-secondary);
  padding: 40px 20px;
  font-size: 14px;
}

.message {
  max-width: 75%;
  padding: 10px 14px;
  border-radius: 12px;
}

.message.own {
  align-self: flex-end;
  background: var(--color-primary);
  color: #fff;
  border-bottom-right-radius: 4px;
}

.message.other {
  align-self: flex-start;
  background: #fff;
  color: var(--color-text);
  border: 1px solid var(--color-border);
  border-bottom-left-radius: 4px;
}

.message-sender {
  font-size: 12px;
  font-weight: 600;
  margin-bottom: 4px;
  opacity: 0.85;
}

.message-text {
  font-size: 14px;
  line-height: 1.4;
  word-wrap: break-word;
}

.message-time {
  font-size: 11px;
  opacity: 0.7;
  margin-top: 4px;
  text-align: right;
}

.input-area {
  display: flex;
  gap: 8px;
  padding: 12px;
  background: #fff;
  border-top: 1px solid var(--color-border);
}

.input-area input {
  flex: 1;
  padding: 10px 14px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-pill);
  font-size: 14px;
  outline: none;
}

.input-area input:focus {
  border-color: var(--color-primary);
}

.btn-send {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  background: var(--color-primary);
  color: #fff;
  border: none;
  cursor: pointer;
  font-size: 16px;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: background 0.15s;
}

.btn-send:hover:not(:disabled) {
  background: #3a7bc8;
}

.btn-send:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.error-box {
  background: #fee2e2;
  color: #991b1b;
  padding: 8px 12px;
  font-size: 13px;
  margin: 0 12px;
  border-radius: var(--radius-md);
}
</style>