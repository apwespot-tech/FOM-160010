
<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { impressions, categories } from '../data/impressions'
import AppIcon from '../components/AppIcon.vue'
import { getWordForm } from '../utils/wordForms'

const router = useRouter()
const activeCategory = ref('Все')
const searchQuery = ref('')

const favoriteImpressions = computed(() => {
  return impressions.value.filter((item) => {
    const matchesFavorite = item.isFavorite
    const matchesCategory =
      activeCategory.value === 'Все' ||
      item.category === activeCategory.value

    const matchesSearch = item.title
      .toLowerCase()
      .includes(searchQuery.value.toLowerCase())

    return matchesFavorite && matchesCategory && matchesSearch
  })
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
  <div class="favorites-view">
    <header class="topbar">
      <div class="search">
        <AppIcon name="search" :size="21" />
        <input
          v-model="searchQuery"
          placeholder="Поиск по впечатлениям..."
        />
      </div>
    </header>

    <section class="intro">
      <div>
        <p class="eyebrow">САМОЕ ДОРОГОЕ</p>
        <h1>Особенные<br />моменты.</h1>
        <p class="intro-description">
          Всё, к чему хочется возвращаться.
        </p>
      </div>

      <div class="intro-decoration">
        <span>То, что хочется<br />сохранить.</span>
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
          {{ favoriteImpressions.length }}
          {{ getWordForm(
            favoriteImpressions.length,
            'запись',
            'записи',
            'записей'
          ) }}
        </span>
      </div>

      <div class="impression-grid">
        <article
          v-for="item in favoriteImpressions"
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
            class="favorite-button is-favorite"
            aria-label="Убрать из избранного"
            @click.stop="toggleFavorite(item.id)"
          >
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path
                d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8l1.1 1.1L12 21l7.8-7.5 1.1-1.1a5.5 5.5 0 0 0-.1-7.8Z"
              />
            </svg>
          </button>
        </article>

        <div
          v-if="favoriteImpressions.length === 0"
          class="empty-state"
        >
          <span>♡</span>
          <h2>Пока здесь пусто</h2>
          <p>
            Добавляй впечатления в избранное, чтобы сохранить
            самые дорогие моменты.
          </p>
        </div>
      </div>
    </section>

    <footer class="footer">
      <span>КОЛЛЕКЦИОНЕР ВПЕЧАТЛЕНИЙ</span>
      <span>Твоя история — в твоих моментах.</span>
    </footer>
  </div>
</template>
