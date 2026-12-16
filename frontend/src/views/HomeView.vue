
<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { impressions, categories } from '../data/impressions'
import AppIcon from '../components/AppIcon.vue'
import { getWordForm } from '../utils/wordForms'

const router = useRouter()

const activeCategory = ref('Все')
const searchQuery = ref('')
const isFormOpen = ref(false)
const selectedImage = ref('')

const newImpression = ref({
  title: '',
  category: 'Путешествия',
  date: new Date().toISOString().slice(0, 10),
  description: '',
})

function handleImageChange(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0]

  if (file) {
    if (selectedImage.value.startsWith('blob:')) {
      URL.revokeObjectURL(selectedImage.value)
    }
    selectedImage.value = URL.createObjectURL(file)
  }
}

function addImpression() {
  if (!newImpression.value.title.trim()) return

  impressions.value.unshift({
    id: Date.now(),
    title: newImpression.value.title.trim(),
    category: newImpression.value.category,
    date: new Date(newImpression.value.date).toLocaleDateString('ru-RU', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
    }),
    image: selectedImage.value,
    size: 'large',
    description: newImpression.value.description.trim(),
    isFavorite: false,
  })

  newImpression.value = {
    title: '',
    category: 'Путешествия',
    date: new Date().toISOString().slice(0, 10),
    description: '',
  }

  selectedImage.value = ''
  isFormOpen.value = false
  activeCategory.value = 'Все'
}

const filteredImpressions = computed(() => {
  return impressions.value.filter((item) => {
    const matchesCategory =
      activeCategory.value === 'Все' ||
      item.category === activeCategory.value

    const matchesSearch = item.title
      .toLowerCase()
      .includes(searchQuery.value.toLowerCase())

    return matchesCategory && matchesSearch
  })
})

const favoriteCount = computed(() => {
  return impressions.value.filter(item => item.isFavorite).length
})

function openImpression(id: number) {
  router.push({ name: 'impression', params: { id } })
}

function toggleFavorite(id: number) {
  const impression = impressions.value.find(item => item.id === id)

  if (impression) {
    impression.isFavorite = !impression.isFavorite
  }
}
</script>


<template>
  <div class="home-view">
      <header class="topbar">
        <div class="search">
          <AppIcon name="search" :size="21" />
          <input v-model="searchQuery" placeholder="Поиск по впечатлениям..." />
        </div>
        <button class="add-button" @click="isFormOpen = true">
          <AppIcon name="plus" :size="19" />
          Добавить
        </button>
      </header>
      <section class="intro">
        <div>
          <p class="eyebrow">ТВОЯ КОЛЛЕКЦИЯ МОМЕНТОВ</p>
          <h1>Собирай<br />моменты.</h1>
          <p class="intro-description">
            Путешествия, книги, люди, места —<br />
            всё, что делает жизнь особенной.
          </p>
        </div>

        <div class="intro-decoration">
          <span>Моменты,<br />которые остаются.</span>
        </div>
      </section>

      <section class="stats">
        <div class="stat-card">
            <AppIcon name="collection" :size="25" />
            <div>
            <strong>{{ impressions.length }}</strong>
            <span>{{ getWordForm(impressions.length, 'впечатление', 'впечатления', 'впечатлений') }}</span>
            </div>
        </div>
        <div class="stat-card">
            <AppIcon name="categories" :size="25" />
            <div>
            <strong>{{ new Set(impressions.map(item => item.category)).size }}</strong>
            <span>{{ getWordForm(new Set(impressions.map(item => item.category)).size, 'категория', 'категории', 'категорий') }}</span>
            </div>
        </div>
        <div class="stat-card">
            <AppIcon name="heart" :size="25" />
            <div>
            <strong>{{ favoriteCount }}</strong>
            <span>В избранном</span>
            </div>
        </div>
    </section>

      <section class="collection">
        <div class="collection-heading">
          <div class="category-list">
            <button
              v-for="category in categories"
              :key="category"
              :class="{ selected: activeCategory === category }"
              @click="activeCategory = category"
            >
              {{ category }}
            </button>
          </div>
          <span class="result-count">
            {{ filteredImpressions.length }}
            {{ getWordForm(filteredImpressions.length, 'запись', 'записи', 'записей') }}
          </span>
        </div>

        <div class="impression-grid">
          <article
            v-for="item in filteredImpressions"
            :key="item.id"
            class="impression-card"
            :class="[item.size, { 'no-image': !item.image }]"
            :style="item.image ? { backgroundImage: `url(${item.image})` } : {}"
            @click="openImpression(item.id)"
          >
            <span class="card-category">{{ item.category }}</span>
            <div class="card-bottom">
              <span class="card-date">{{ item.date }}</span>
              <h2>{{ item.title }}</h2>
            </div>
            <button
              class="favorite-button"
              :aria-label="item.isFavorite ? 'Убрать из избранного' : 'Добавить в избранное'"
              :class="{ 'is-favorite': item.isFavorite }"
              @click.stop="toggleFavorite(item.id)"
            >
            <svg
                viewBox="0 0 24 24"
                aria-hidden="true"
            >
                <path
                d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8l1.1 1.1L12 21l7.8-7.5 1.1-1.1a5.5 5.5 0 0 0-.1-7.8Z"
                />
            </svg>
            </button>
          </article>

          <div v-if="filteredImpressions.length === 0" class="empty-state">
            <span>⌕</span>
            <h2>Ничего не нашлось</h2>
            <p>Попробуй изменить запрос или выбрать другую категорию.</p>
          </div>
        </div>
      </section>
      <footer class="footer">
        <span>КОЛЛЕКЦИОНЕР ВПЕЧАТЛЕНИЙ</span>
        <span>Твоя история — в твоих моментах.</span>
      </footer>

      <div v-if="isFormOpen" class="modal-overlay" @click.self="isFormOpen = false">
        <form class="impression-form" @submit.prevent="addImpression">
          <div class="form-header">
            <div>
              <p class="eyebrow">ТВОЯ КОЛЛЕКЦИЯ</p>
              <h2>Новое впечатление</h2>
            </div>
            <button
              type="button"
              class="close-button"
              aria-label="Закрыть"
              @click="isFormOpen = false"
            >
              <AppIcon name="close" :size="20" />
            </button>
          </div>

          <label class="upload-area">
            <img v-if="selectedImage" :src="selectedImage" alt="Предпросмотр фотографии" />
            <template v-else>
              <AppIcon name="image" :size="28" />
              <strong>Добавь фотографию</strong>
              <span>Нажми, чтобы выбрать изображение</span>
            </template>
            <input type="file" accept="image/*" @change="handleImageChange" hidden />
          </label>

          <label class="form-label">
            Название впечатления *
            <input v-model="newImpression.title" type="text" placeholder="Например, поездка в горы" required maxlength="100" />
          </label>

          <div class="form-row">
            <label class="form-label">
              Категория
              <select v-model="newImpression.category">
                <option v-for="category in categories.slice(1)" :key="category">{{ category }}</option>
              </select>
            </label>

            <label class="form-label">
              Дата
              <input v-model="newImpression.date" type="date" required />
            </label>
          </div>

          <label class="form-label">
            Описание
            <textarea v-model="newImpression.description" placeholder="Расскажи, что особенно запомнилось..." rows="3"></textarea>
          </label>

          <div class="form-actions">
            <button type="button" class="cancel-button" @click="isFormOpen = false">Отмена</button>
            <button type="submit" class="add-button">Сохранить впечатление</button>
          </div>
        </form>
      </div>
  </div>
</template>
