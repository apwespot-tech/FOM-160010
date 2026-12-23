<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import { booksApi, type Book } from '@/api/books'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const books = ref<Book[]>([])
const loading = ref(false)
const search = ref('')
const genre = ref('')
const availableOnly = ref(false)
const excludeOwner = ref(false)

async function fetchBooks() {
  loading.value = true
  try {
    const { data } = await booksApi.list({
      search: search.value || undefined,
      genre: genre.value || undefined,
      available_only: availableOnly.value || undefined,
      exclude_owner: excludeOwner.value || undefined
    })
    books.value = data
  } finally {
    loading.value = false
  }
}

watch([search, genre, availableOnly, excludeOwner], () => {
  fetchBooks()
})

onMounted(fetchBooks)
</script>

<template>
  <MainLayout>
    <div class="hero">
      <div class="hero-inner">
        <h1 class="hero-title">Что почитать</h1>
        <p class="hero-subtitle">Обменивайтесь книгами с другими читателями</p>
      </div>
    </div>

    <div class="page">
      <div class="filters">
        <input
          v-model="search"
          placeholder="Название / Автор"
          class="search-input"
        />
        <input
          v-model="genre"
          placeholder="Жанр"
          class="filter-input"
        />
        <label class="filter-checkbox">
          <input type="checkbox" v-model="availableOnly" />
          <span>Только доступные</span>
        </label>
        <label v-if="auth.isAuthenticated" class="filter-checkbox">
          <input type="checkbox" v-model="excludeOwner" />
          <span>Скрывать мои книги</span>
        </label>
      </div>

      <h2 class="section-title">Каталог книг</h2>

      <div v-if="loading" class="status">Загрузка...</div>
      <div v-else-if="books.length === 0" class="status">Книг не найдено</div>
      <div v-else class="grid">
        <router-link
          v-for="book in books"
          :key="book.id"
          :to="`/books/${book.id}`"
          class="card"
        >
          <div class="cover">
            <img v-if="book.cover_url" :src="book.cover_url" :alt="book.title" />
            <div v-else class="cover-placeholder">
              <span class="cover-emoji">📖</span>
            </div>
            <span v-if="!book.is_available" class="cover-badge">Занята</span>
          </div>
          <div class="card-body">
            <h3 class="card-title">{{ book.title }}</h3>
            <p class="card-author">{{ book.author }}</p>
            <span class="card-genre">{{ book.genre }}</span>
          </div>
        </router-link>
      </div>
    </div>
  </MainLayout>
</template>

<style scoped>
.hero {
  background: linear-gradient(135deg, #5BA3F5 0%, #7AB8FF 100%);
  padding: 48px 24px;
  margin-bottom: 24px;
}

.hero-inner {
  max-width: 1200px;
  margin: 0 auto;
}

.hero-title {
  margin: 0 0 8px;
  font-size: 40px;
  font-weight: 700;
  color: #fff;
}

.hero-subtitle {
  margin: 0;
  font-size: 16px;
  color: rgba(255, 255, 255, 0.9);
}

.page {
  max-width: 1200px;
  margin: 0 auto;
  padding: 0 24px 48px;
}

.filters {
  display: flex;
  gap: 12px;
  margin-bottom: 32px;
  flex-wrap: wrap;
  align-items: center;
}

.search-input {
  flex: 1;
  min-width: 240px;
  padding: 12px 16px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-pill);
  font-size: 14px;
  background: #fff;
  transition: border-color 0.15s;
}

.search-input:focus {
  outline: none;
  border-color: var(--color-primary);
}

.filter-input {
  padding: 12px 16px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-pill);
  font-size: 14px;
  background: #fff;
  min-width: 160px;
}

.filter-input:focus {
  outline: none;
  border-color: var(--color-primary);
}

.filter-checkbox {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  color: var(--color-text-secondary);
  cursor: pointer;
  padding: 8px 16px;
  background: #fff;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-pill);
}

.filter-checkbox input {
  cursor: pointer;
}

.section-title {
  font-size: 24px;
  font-weight: 700;
  margin: 0 0 20px;
  color: var(--color-text);
}

.status {
  text-align: center;
  padding: 60px 20px;
  color: var(--color-text-secondary);
  font-size: 15px;
}

.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 20px;
}

.card {
  background: var(--color-card);
  border-radius: var(--radius-md);
  overflow: hidden;
  text-decoration: none;
  color: inherit;
  box-shadow: var(--shadow-sm);
  transition: transform 0.2s, box-shadow 0.2s;
  display: flex;
  flex-direction: column;
  border: 1px solid var(--color-border);
}

.card:hover {
  transform: translateY(-4px);
  box-shadow: var(--shadow-md);
  text-decoration: none;
}

.cover {
  position: relative;
  height: 280px;
  background: linear-gradient(135deg, #eef2ff 0%, #e0e7ff 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}

.cover img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.cover-placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
}

.cover-emoji {
  font-size: 64px;
  opacity: 0.6;
}

.cover-badge {
  position: absolute;
  top: 12px;
  left: 12px;
  background: var(--color-error);
  color: #fff;
  padding: 4px 12px;
  border-radius: var(--radius-pill);
  font-size: 12px;
  font-weight: 600;
}

.card-body {
  padding: 14px;
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.card-title {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  line-height: 1.3;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  min-height: 40px;
}

.card-author {
  margin: 0;
  color: var(--color-text-secondary);
  font-size: 13px;
  display: -webkit-box;
  -webkit-line-clamp: 1;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.card-genre {
  font-size: 12px;
  color: var(--color-primary);
  margin-top: 4px;
}
</style>