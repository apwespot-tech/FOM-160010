
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { impressions, categories } from '../data/impressions'
import AppIcon from '../components/AppIcon.vue'

function getWordForm(
  count: number,
  one: string,
  few: string,
  many: string
): string {
  const lastTwoDigits = count % 100
  const lastDigit = count % 10

  if (lastTwoDigits >= 11 && lastTwoDigits <= 14) return many
  if (lastDigit === 1) return one
  if (lastDigit >= 2 && lastDigit <= 4) return few

  return many
}

const router = useRouter()
const profileName = ref(localStorage.getItem('profile-name') || 'Мой профиль')
const profileSaveStatus = ref<'idle' | 'saving' | 'saved'>('idle')

let profileSaveTimeout: ReturnType<typeof setTimeout> | null = null

watch(profileName, (newName) => {
  profileSaveStatus.value = 'saving'

  if (profileSaveTimeout) {
    clearTimeout(profileSaveTimeout)
  }

  profileSaveTimeout = setTimeout(() => {
    const savedName = newName.trim() || 'Мой профиль'

    profileName.value = savedName
    localStorage.setItem('profile-name', savedName)

    profileSaveStatus.value = 'saved'
  }, 1500)
})

const activeCategory = ref('Все')
const searchQuery = ref('')
const activePage = ref<'home' | 'favorites' | 'stats' | 'settings'>('home')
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
    image: selectedImage.value || null,
    size: 'large',
    description: newImpression.value.description.trim(),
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
    const matchesPage = 
    activePage.value === 'home' ||
    (activePage.value === 'favorites' && item.isFavorite)

    const matchesCategory =
      activeCategory.value === 'Все' ||
      item.category === activeCategory.value

    const matchesSearch = item.title
      .toLowerCase()
      .includes(searchQuery.value.toLowerCase())

    return matchesPage && matchesCategory && matchesSearch
  })
})

const favoriteCount = computed(() => {
  return impressions.value.filter(item => item.isFavorite).length
})

const categoryStats = computed(() => {
  return categories
    .slice(1)
    .map(category => ({
      name: category,
      count: impressions.value.filter(item => item.category === category).length,
    }))
    .filter(category => category.count > 0)
    .sort((a, b) => b.count - a.count)
})

const mostPopularCategory = computed(() => {
  return categoryStats.value[0] ?? null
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
function clearCollection() {
  const confirmed = window.confirm(
    'Ты действительно хочешь удалить все впечатления? Это действие нельзя отменить.'
  )

  if (!confirmed) return

  impressions.value = []
  activeCategory.value = 'Все'
  activePage.value = 'home'
}
</script>

<template>
  <div class="app">
    <aside class="sidebar">
      <div class="brand">
        <span class="brand-symbol">✳</span>
        <span>Коллекционер<br />впечатлений</span>
      </div>

      <nav class="navigation">
        <a
            class="nav-item"
            :class="{ active: activePage === 'home' }"
            href="#"
            @click.prevent="activePage = 'home'"
        >
            <AppIcon name="home" />
            Главная
        </a>

        <a
            class="nav-item"
            :class="{ active: activePage === 'favorites' }"
            href="#"
            @click.prevent="activePage = 'favorites'"
        >
            <AppIcon name="heart" />
            Избранное
        </a>

        <a
            class="nav-item"
            :class="{ active: activePage === 'stats' }"
            href="#"
            @click.prevent="activePage = 'stats'"
        >
            <AppIcon name="chart" />
            Статистика
        </a>

        <a
            class="nav-item"
            :class="{ active: activePage === 'settings' }"
            href="#"
            @click.prevent="activePage = 'settings'"
        >
            <AppIcon name="settings" />
            Настройки
        </a>
        </nav>

      <div class="sidebar-collection">
        <div class="collection-image"></div>
        <p>Собрано</p>
        <strong>{{ impressions.length }}</strong>
        <span>{{ getWordForm(impressions.length, 'впечатление', 'впечатления', 'впечатлений') }}</span>
      </div>

      <div class="profile">
        <div class="avatar">D</div>
        <span>{{ profileName || 'Мой профиль' }}</span>
        <span class="profile-arrow">⌄</span>
      </div>
    </aside>

    <main class="main-content">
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
    <p class="eyebrow">
      {{ activePage === 'home'
        ? 'ТВОЯ КОЛЛЕКЦИЯ МОМЕНТОВ'
        : activePage === 'favorites'
          ? 'САМОЕ ДОРОГОЕ'
          : activePage === 'stats'
            ? 'ТВОЯ КОЛЛЕКЦИЯ В ЦИФРАХ'
            : 'ТВОЁ ПРОСТРАНСТВО'
      }}
    </p>

    <h1 v-if="activePage === 'home'">Собирай<br />моменты.</h1>
    <h1 v-else-if="activePage === 'favorites'">Особенные<br />моменты.</h1>
    <h1 v-else-if="activePage === 'stats'">Твоя история<br />в цифрах.</h1>
    <h1 v-else>Всё на своих<br />местах.</h1>

    <p class="intro-description" v-if="activePage === 'home'">
      Путешествия, книги, люди, места —<br />
      всё, что делает жизнь особенной.
    </p>

    <p class="intro-description" v-else-if="activePage === 'favorites'">
      Всё, к чему хочется возвращаться.
    </p>

    <p class="intro-description" v-else-if="activePage === 'stats'">
      Посмотри, как растёт и меняется твоя коллекция.
    </p>

    <p class="intro-description" v-else>
      Настрой профиль и управляй своей коллекцией впечатлений.
    </p>
  </div>

  <div class="intro-decoration">
    <span v-if="activePage === 'home'">
      Моменты,<br />которые остаются.
    </span>
    <span v-else-if="activePage === 'favorites'">
      То, что хочется<br />сохранить.
    </span>
    <span v-else-if="activePage === 'stats'">
      Каждая история<br />имеет значение.
    </span>
    <span v-else>
      Твоя коллекция.<br />Твои правила.
    </span>
  </div>
</section>


      <section v-if="activePage === 'home'" class="stats">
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

      <section v-if="activePage === 'home' || activePage === 'favorites'" class="collection">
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
      <section v-else-if="activePage === 'stats'" class="statistics-page">

<div class="statistics-overview">
  <div class="statistics-card">
    <AppIcon name="collection" :size="25" />
    <div class="statistics-card-info">
      <strong>{{ impressions.length }}</strong>
      <span>Всего впечатлений</span>
    </div>
  </div>

  <div class="statistics-card">
    <AppIcon name="heart" :size="25" />
    <div class="statistics-card-info">
      <strong>{{ favoriteCount }}</strong>
      <span>В избранном</span>
    </div>
  </div>

  <div class="statistics-card">
    <AppIcon name="categories" :size="25" />
    <div class="statistics-card-info">
      <strong>{{ categoryStats.length }}</strong>
      <span>Активных категорий</span>
    </div>
  </div>
</div>

  <div class="statistics-content">
    <div class="statistics-panel">
      <p class="eyebrow">РАСПРЕДЕЛЕНИЕ</p>
      <h3>Впечатления по категориям</h3>

      <div v-if="categoryStats.length" class="category-stat-list">
        <div
          v-for="category in categoryStats"
          :key="category.name"
          class="category-stat-item"
        >
          <div class="category-stat-info">
            <span>{{ category.name }}</span>
            <strong>{{ category.count }}</strong>
          </div>

          <div class="category-stat-track">
            <div
              class="category-stat-fill"
              :style="{
                width: `${(category.count / impressions.length) * 100}%`
              }"
            ></div>
          </div>
        </div>
      </div>

      <p v-else class="statistics-empty">
        Здесь появится распределение, когда ты добавишь впечатления.
      </p>
    </div>

    <div class="statistics-panel popular-category">
      <p class="eyebrow">ТВОЙ ФАВОРИТ</p>
      <h3>Самая популярная категория</h3>

      <template v-if="mostPopularCategory">
        <strong class="popular-category-name">
          {{ mostPopularCategory.name }}
        </strong>
        <p>
          Здесь собрано
          {{ mostPopularCategory.count }}
          {{ getWordForm(mostPopularCategory.count, 'впечатление', 'впечатления', 'впечатлений') }}
        </p>
      </template>

      <p v-else class="statistics-empty">
        Пока недостаточно данных для статистики.
      </p>
    </div>
  </div>
</section>

<section v-else class="settings-page">
  <div class="settings-panel">
    <p class="eyebrow">ТВОЙ ПРОФИЛЬ</p>
    <h3>Как тебя называть?</h3>
    <p class="settings-description">
      Это имя будет отображаться в твоём профиле.
    </p>

    <label class="form-label">
      Имя профиля
      <input
        v-model="profileName"
        type="text"
        placeholder="Например, Даша"
        maxlength="40"
      />
      <p v-if="profileSaveStatus === 'saving'" class="settings-saved">
        Сохранение...
      </p>
      <p v-else-if="profileSaveStatus === 'saved'" class="settings-saved">
        <span>✓</span> Изменения сохранены
      </p>
    </label>
  </div>

  <div class="settings-panel">
  <p class="eyebrow">УПРАВЛЕНИЕ</p>
  <h3>Моя коллекция</h3>

  <div class="settings-collection-stats">
    <div>
      <strong>{{ impressions.length }}</strong>
      <span>Впечатлений</span>
    </div>

    <div>
      <strong>{{ favoriteCount }}</strong>
      <span>В избранном</span>
    </div>

    <div>
      <strong>{{ categoryStats.length }}</strong>
      <span>{{ getWordForm(categoryStats.length, 'категория', 'категории', 'категорий') }}</span>
    </div>
  </div>

  <button
    class="settings-link"
    type="button"
    @click="activePage = 'home'"
  >
    Перейти к коллекции <span>↗</span>
  </button>
  <div class="settings-danger-zone">
  <p class="eyebrow">УПРАВЛЕНИЕ КОЛЛЕКЦИЕЙ</p>

  <button
    class="settings-delete-button"
    type="button"
    @click="clearCollection"
  >
    Удалить все впечатления
  </button>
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
    </main>
  </div>
</template>
