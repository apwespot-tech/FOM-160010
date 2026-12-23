<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { booksApi, type Book, type BookCreate, type BookUpdate } from '@/api/books'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const books = ref<Book[]>([])
const loading = ref(false)
const showForm = ref(false)
const editingBook = ref<Book | null>(null)
const form = ref<BookCreate>({
  title: '',
  author: '',
  genre: '',
  description: '',
  cover_url: ''
})
const formLoading = ref(false)
const error = ref<string | null>(null)


const coverFile = ref<File | null>(null)
const coverPreview = ref<string>('')
const uploading = ref(false)

async function fetchBooks() {
  loading.value = true
  try {
    const { data } = await booksApi.list()
    books.value = data.filter(b => b.owner_id === auth.user?.id)
  } finally {
    loading.value = false
  }
}

function resetCoverState() {
  coverFile.value = null
  coverPreview.value = ''
}

function openCreate() {
  editingBook.value = null
  form.value = { title: '', author: '', genre: '', description: '', cover_url: '' }
  resetCoverState()
  error.value = null
  showForm.value = true
}

function openEdit(book: Book) {
  editingBook.value = book
  form.value = {
    title: book.title,
    author: book.author,
    genre: book.genre,
    description: book.description || '',
    cover_url: book.cover_url || ''
  }
  resetCoverState()
  // Превью существующей обложки
  coverPreview.value = book.cover_url || ''
  error.value = null
  showForm.value = true
}

function onFileChange(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return

  if (!file.type.startsWith('image/')) {
    error.value = 'Можно загружать только изображения'
    return
  }
  if (file.size > 5 * 1024 * 1024) {
    error.value = 'Файл слишком большой (макс 5 МБ)'
    return
  }

  error.value = null
  coverFile.value = file
  coverPreview.value = URL.createObjectURL(file)
}

async function submitForm() {
  formLoading.value = true
  error.value = null
  try {
    // Если выбрали новый файл — загружаем и получаем URL
    if (coverFile.value) {
      uploading.value = true
      const { data } = await booksApi.uploadCover(coverFile.value)
      form.value.cover_url = data.url
      uploading.value = false
    }

    if (editingBook.value) {
      await booksApi.update(editingBook.value.id, form.value as BookUpdate)
    } else {
      await booksApi.create(form.value as BookCreate)
    }
    showForm.value = false
    await fetchBooks()
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Ошибка сохранения'
  } finally {
    formLoading.value = false
    uploading.value = false
  }
}

async function deleteBook(book: Book) {
  if (!confirm(`Удалить книгу "${book.title}"?`)) return
  try {
    await booksApi.delete(book.id)
    await fetchBooks()
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Ошибка удаления'
  }
}

onMounted(fetchBooks)
</script>

<template>
  <MainLayout>
    <div class="page">
      <div v-if="showForm" class="form-card">
        <div class="form-header">
          <h2>{{ editingBook ? 'Редактировать книгу' : 'Новая книга' }}</h2>
        </div>

        <p v-if="error" class="error-box">{{ error }}</p>

        <form @submit.prevent="submitForm">
          <div class="field">
            <label>Название *</label>
            <input v-model="form.title" required />
          </div>
          <div class="field">
            <label>Автор *</label>
            <input v-model="form.author" required />
          </div>
          <div class="field">
            <label>Жанр *</label>
            <input v-model="form.genre" required />
          </div>
          <div class="field">
            <label>Описание</label>
            <textarea v-model="form.description" rows="3"></textarea>
          </div>

          <div class="field">
            <label>Обложка (JPG, PNG, WEBP, до 5 МБ)</label>
            <div class="cover-upload">
              <label class="file-btn">
                <input type="file" accept="image/*" @change="onFileChange" />
                {{ coverFile ? 'Выбран: ' + coverFile.name : 'Выбрать файл' }}
              </label>
              <div v-if="coverPreview" class="preview">
                <img :src="coverPreview" alt="Превью обложки" />
                <button
                  type="button"
                  class="preview-remove"
                  @click="resetCoverState(); form.cover_url = ''"
                >
                  ✕
                </button>
              </div>
              <div v-else class="preview-empty">📖</div>
            </div>
          </div>

          <div class="form-actions">
            <button type="button" class="btn btn-outline" @click="showForm = false">Отмена</button>
            <button type="submit" class="btn btn-primary" :disabled="formLoading || uploading">
              {{ uploading ? 'Загрузка...' : (formLoading ? 'Сохранение...' : 'Сохранить') }}
            </button>
          </div>
        </form>
      </div>

      <template v-else>
        <div class="header">
          <h1>Мои книги</h1>
          <button class="btn btn-primary" @click="openCreate">+ Добавить книгу</button>
        </div>

        <div v-if="loading" class="status">Загрузка...</div>

        <div v-else-if="books.length === 0" class="empty">
          У вас пока нет книг. Добавьте первую!
        </div>

        <div v-else class="grid">
          <div v-for="book in books" :key="book.id" class="card">
            <router-link :to="`/books/${book.id}`" class="cover">
              <img
                v-if="book.cover_url"
                :src="book.cover_url"
                :alt="book.title"
                @error="book.cover_url = ''"
              />
              <div v-if="!book.cover_url" class="cover-placeholder">📖</div>
            </router-link>
            <div class="card-body">
              <h3>{{ book.title }}</h3>
              <p class="author">{{ book.author }}</p>
              <span :class="['badge', book.is_available ? 'ok' : 'no']">
                {{ book.is_available ? 'Доступна' : 'Занята' }}
              </span>
              <div class="card-actions">
                <button class="btn-sm" @click="openEdit(book)">✏️</button>
                <button class="btn-sm danger" @click="deleteBook(book)">🗑️</button>
              </div>
            </div>
          </div>
        </div>
      </template>
    </div>
  </MainLayout>
</template>

<style scoped>
.page { max-width: 1200px; margin: 0 auto; padding: 24px; }
.header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 24px; }
.header h1 { margin: 0; font-size: 28px; font-weight: 700; }

.error-box {
  background: #fee2e2; color: #991b1b; padding: 12px 16px; border-radius: var(--radius-md); margin-bottom: 16px;
}

.form-card {
  background: #fff; border-radius: var(--radius-lg); padding: 28px; margin-bottom: 24px;
  box-shadow: var(--shadow-sm); border: 1px solid var(--color-border);
}
.form-card h2 { margin: 0 0 20px; font-size: 22px; font-weight: 700; }

.field { margin-bottom: 16px; }
.field label { display: block; margin-bottom: 8px; font-size: 14px; font-weight: 500; }
.field input, .field textarea {
  width: 100%; padding: 12px 16px; border: 1px solid var(--color-border); border-radius: var(--radius-md); font-size: 15px;
  font-family: inherit; transition: border-color 0.15s;
}
.field input:focus, .field textarea:focus { outline: none; border-color: var(--color-primary); }

/* Блок загрузки обложки */
.cover-upload { display: flex; gap: 16px; align-items: flex-start; flex-wrap: wrap; }
.file-btn {
  display: inline-block; padding: 10px 20px; background: #f3f4f6; color: var(--color-text);
  border: 1px solid var(--color-border); border-radius: var(--radius-pill); cursor: pointer;
  font-size: 14px; font-weight: 500; transition: background 0.15s;
}
.file-btn:hover { background: #e5e7eb; }
.file-btn input { display: none; }

.preview { position: relative; width: 100px; height: 140px; border-radius: var(--radius-md); overflow: hidden; border: 1px solid var(--color-border); }
.preview img { width: 100%; height: 100%; object-fit: cover; }
.preview-remove {
  position: absolute; top: 4px; right: 4px; width: 24px; height: 24px; border-radius: 50%;
  background: rgba(0,0,0,0.6); color: #fff; border: none; cursor: pointer; font-size: 14px;
  display: flex; align-items: center; justify-content: center;
}
.preview-empty {
  width: 100px; height: 140px; border-radius: var(--radius-md); border: 1px dashed var(--color-border);
  display: flex; align-items: center; justify-content: center; font-size: 40px; opacity: 0.5;
}

.form-actions { display: flex; gap: 12px; justify-content: flex-end; margin-top: 20px; }

.status, .empty { text-align: center; padding: 60px; color: var(--color-text-secondary); }

.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 20px; }

.card {
  background: #fff; border-radius: var(--radius-md); overflow: hidden;
  box-shadow: var(--shadow-sm); display: flex; flex-direction: column;
  border: 1px solid var(--color-border);
}
.cover {
  height: 280px; background: linear-gradient(135deg, #eef2ff 0%, #e0e7ff 100%);
  display: flex; align-items: center; justify-content: center; text-decoration: none; overflow: hidden;
}
.cover img { width: 100%; height: 100%; object-fit: cover; }
.cover-placeholder { font-size: 64px; opacity: 0.6; }

.card-body { padding: 14px; flex: 1; display: flex; flex-direction: column; gap: 4px; }
.card-body h3 { margin: 0; font-size: 15px; font-weight: 600; }
.author { margin: 0; color: var(--color-text-secondary); font-size: 13px; }

.badge { display: inline-block; padding: 4px 12px; border-radius: var(--radius-pill); font-size: 12px; align-self: flex-start; font-weight: 500; }
.badge.ok { background: #dcfce7; color: #166534; }
.badge.no { background: #fee2e2; color: #991b1b; }

.card-actions { display: flex; gap: 8px; margin-top: auto; padding-top: 10px; }
.btn-sm { background: #f3f4f6; border: none; border-radius: var(--radius-pill); padding: 8px 14px; cursor: pointer; font-size: 13px; font-weight: 500; }
.btn-sm.danger { background: #fee2e2; color: #991b1b; }
.btn-sm:hover { opacity: 0.85; }

.btn { padding: 10px 22px; border-radius: var(--radius-pill); font-size: 14px; cursor: pointer; border: none; font-weight: 500; }
.btn-primary { background: var(--color-primary); color: #fff; }
.btn-primary:hover { background: #3a7bc8; }
.btn-primary:disabled { background: #a5c4f0; cursor: not-allowed; }
.btn-outline { background: transparent; color: var(--color-text-secondary); border: 1px solid var(--color-border); }
</style>