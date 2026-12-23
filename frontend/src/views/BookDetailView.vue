<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRoute } from 'vue-router'
import { booksApi, type Book } from '@/api/books'
import { requestsApi, type BookRequest } from '@/api/requests'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const auth = useAuthStore()

const book = ref<Book | null>(null)
const myRequest = ref<BookRequest | null>(null)
const lastRequest = ref<BookRequest | null>(null)
const loading = ref(false)
const error = ref<string | null>(null)
const successMessage = ref<string | null>(null)
const requestLoading = ref(false)

const bookId = computed(() => Number(route.params.id))
const isOwner = computed(() => book.value && auth.user && book.value.owner_id === auth.user.id)

async function fetchBook() {
  loading.value = true
  error.value = null
  try {
    const { data } = await booksApi.getById(bookId.value)
    book.value = data
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Ошибка загрузки книги'
  } finally {
    loading.value = false
  }
}

async function fetchMyRequest() {
  if (!auth.isAuthenticated) return
  try {
    const { data } = await requestsApi.my()
    // Активная заявка — блокирует кнопку
    myRequest.value = data.find(
      r => r.book_id === bookId.value && 
           (r.status === 'pending' || r.status === 'approved')
    ) || null
    lastRequest.value = data.find(r => r.book_id === bookId.value) || null
  } catch {

  }
}

async function createRequest() {
  if (!book.value) return
  requestLoading.value = true
  error.value = null
  successMessage.value = null
  try {
    await requestsApi.create(book.value.id)
    successMessage.value = 'Заявка создана! Ожидайте одобрения владельца.'
    await Promise.all([fetchBook(), fetchMyRequest()])
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Ошибка создания заявки'
  } finally {
    requestLoading.value = false
  }
}

const requestStatusLabels: Record<string, string> = {
  pending: 'Ожидает одобрения',
  approved: 'Одобрена',
  rejected: 'Отклонена',
  returned: 'Возвращена'
}

onMounted(() => {
  fetchBook().then(fetchMyRequest)
})
</script>

<template>
  <MainLayout>
    <div class="page">
      <router-link to="/" class="back-link">← Назад к каталогу</router-link>

      <div v-if="loading" class="status">Загрузка...</div>

      <div v-else-if="error && !book" class="error-box">
        <p>{{ error }}</p>
      </div>

      <div v-else-if="book" class="book-detail">
        <div class="book-layout">
          <div class="book-cover-col">
            <div class="book-cover">
              <img v-if="book.cover_url" :src="book.cover_url" :alt="book.title" />
              <div v-else class="cover-placeholder">📖</div>
            </div>

            <div class="action-col">
              <button
                v-if="auth.isAuthenticated && !isOwner && book.is_available && !myRequest"
                class="btn-action btn-action-primary"
                @click="createRequest"
                :disabled="requestLoading"
              >
                {{ requestLoading ? 'Отправка...' : 'Создать заявку' }}
              </button>

              <div v-if="myRequest" class="my-request-box">
                <p class="my-request-label">Ваша заявка:</p>
                <p class="my-request-status">{{ requestStatusLabels[myRequest.status] }}</p>
              </div>

              <button v-if="isOwner" class="btn-action btn-action-secondary" disabled>
                Это ваша книга
              </button>

              <router-link
                v-if="!auth.isAuthenticated && book.is_available"
                to="/login"
                class="btn-action btn-action-primary"
              >
                Войдите, чтобы создать заявку
              </router-link>

              <div v-if="!book.is_available && !myRequest" class="unavailable-box">
                Книга сейчас недоступна для обмена
              </div>
            </div>
          </div>

          <div class="book-info-col">
            <h1 class="book-title">{{ book.title }}</h1>
            <p class="book-author">{{ book.author }}</p>

            <div class="book-meta">
              <span class="meta-tag">{{ book.genre }}</span>
              <span :class="['status-badge', book.is_available ? 'ok' : 'no']">
                {{ book.is_available ? 'Доступна для обмена' : 'Занята' }}
              </span>
            </div>

            <div v-if="book.description" class="book-description">
              <h3 class="section-heading">Описание</h3>
              <p>{{ book.description }}</p>
            </div>

            <p v-if="successMessage" class="success-box">{{ successMessage }}</p>
            <p v-if="error" class="error-box">{{ error }}</p>
          </div>
        </div>
      </div>
    </div>
  </MainLayout>
</template>

<style scoped>
.page {
  max-width: 1100px;
  margin: 0 auto;
  padding: 24px;
}

.back-link {
  display: inline-block;
  margin-bottom: 20px;
  color: var(--color-text-secondary);
  text-decoration: none;
  font-size: 14px;
}

.back-link:hover {
  color: var(--color-primary);
  text-decoration: none;
}

.status {
  text-align: center;
  padding: 60px;
  color: var(--color-text-secondary);
}

.error-box {
  background: #fee2e2;
  color: #991b1b;
  padding: 14px 18px;
  border-radius: var(--radius-md);
  margin-bottom: 16px;
}

.success-box {
  background: #dcfce7;
  color: #166534;
  padding: 14px 18px;
  border-radius: var(--radius-md);
  margin-top: 16px;
}

.book-detail {
  background: var(--color-card);
  border-radius: var(--radius-lg);
  padding: 32px;
  box-shadow: var(--shadow-sm);
  border: 1px solid var(--color-border);
}

.book-layout {
  display: grid;
  grid-template-columns: 280px 1fr;
  gap: 40px;
}

@media (max-width: 768px) {
  .book-layout {
    grid-template-columns: 1fr;
  }
}

.book-cover-col {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.book-cover {
  height: 400px;
  background: linear-gradient(135deg, #eef2ff 0%, #e0e7ff 100%);
  border-radius: var(--radius-md);
  overflow: hidden;
  box-shadow: var(--shadow-md);
  display: flex;
  align-items: center;
  justify-content: center;
}

.book-cover img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.cover-placeholder {
  font-size: 96px;
  opacity: 0.6;
}

.btn-action {
  width: 100%;
  padding: 16px 24px;
  border-radius: var(--radius-pill);
  font-size: 16px;
  font-weight: 600;
  cursor: pointer;
  border: none;
  text-align: center;
  text-decoration: none;
  display: inline-block;
  transition: all 0.15s;
}

.btn-action-primary {
  background: var(--color-primary);
  color: #fff;
}

.btn-action-primary:hover {
  background: #3a7bc8;
  text-decoration: none;
  color: #fff;
}

.btn-action-primary:disabled {
  background: #a5c4f0;
  cursor: not-allowed;
}

.btn-action-secondary {
  background: #f3f4f6;
  color: var(--color-text-secondary);
  cursor: default;
}

.my-request-box {
  background: #eef2ff;
  border: 1px solid #c7d2fe;
  border-radius: var(--radius-md);
  padding: 16px;
  text-align: center;
}

.my-request-label {
  margin: 0 0 6px;
  font-size: 13px;
  color: var(--color-text-secondary);
}

.my-request-status {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--color-primary);
}

.unavailable-box {
  background: #fee2e2;
  color: #991b1b;
  padding: 14px;
  border-radius: var(--radius-md);
  text-align: center;
  font-size: 14px;
}

.book-info-col {
  display: flex;
  flex-direction: column;
}

.book-title {
  margin: 0 0 8px;
  font-size: 32px;
  font-weight: 700;
  line-height: 1.2;
  color: var(--color-text);
}

.book-author {
  margin: 0 0 16px;
  font-size: 18px;
  color: var(--color-text-secondary);
}

.book-meta {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 24px;
}

.meta-tag {
  background: #eef2ff;
  color: var(--color-primary);
  padding: 6px 14px;
  border-radius: var(--radius-pill);
  font-size: 13px;
  font-weight: 500;
}

.status-badge {
  padding: 6px 14px;
  border-radius: var(--radius-pill);
  font-size: 13px;
  font-weight: 600;
}

.status-badge.ok {
  background: #dcfce7;
  color: #166534;
}

.status-badge.no {
  background: #fee2e2;
  color: #991b1b;
}

.section-heading {
  font-size: 18px;
  font-weight: 600;
  margin: 0 0 12px;
  padding-bottom: 8px;
  border-bottom: 2px solid var(--color-primary);
  display: inline-block;
}

.book-description {
  margin-top: 8px;
}

.book-description p {
  line-height: 1.7;
  color: #374151;
  font-size: 15px;
  margin: 0;
}
</style>