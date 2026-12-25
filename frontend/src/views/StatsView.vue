<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { impressions, categories } from '../data/impressions'
import AppIcon from '../components/AppIcon.vue'
import { getWordForm } from '../utils/wordForms'
import { getAchievements, type ApiAchievement } from '../api/impressions'

const achievements = ref<ApiAchievement[]>([])

onMounted(async () => {
  try {
    achievements.value = await getAchievements()
  } catch (error) {
    console.error('Не удалось загрузить достижения:', error)
  }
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
</script>

<template>
  <div class="stats-view">
    <section class="intro">
      <div>
        <p class="eyebrow">ТВОЯ КОЛЛЕКЦИЯ В ЦИФРАХ</p>
        <h1>Твоя история<br />в цифрах.</h1>
        <p class="intro-description">
          Посмотри, как растёт и меняется твоя коллекция.
        </p>
      </div>

      <div class="intro-decoration">
        <span>Каждая история<br />имеет значение.</span>
      </div>
    </section>

    <section class="statistics-page">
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
            <span>
              {{ getWordForm(categoryStats.length, 'активная категория', 'активные категории', 'активных категорий') }}
            </span>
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
      <div class="achievements-section">
        <div class="achievements-heading">
          <div>
            <span class="section-label">ТВОИ УСПЕХИ</span>
            <h2>Достижения</h2>
          </div>
          <span class="achievements-count">
            {{ achievements.filter(item => item.unlocked).length }} / {{ achievements.length }}
          </span>
        </div>

        <div class="achievements-grid">
          <div
            v-for="achievement in achievements"
            :key="achievement.id"
            class="achievement-card"
            :class="{ 'achievement-locked': !achievement.unlocked }"
          >
            <div class="achievement-icon">
              <AppIcon :name="achievement.unlocked ? 'award' : 'lock'" />
            </div>

            <div class="achievement-info">
              <h3>{{ achievement.title }}</h3>
              <p>{{ achievement.description }}</p>
              <span>
                {{ achievement.unlocked ? 'Получено' : 'Пока не получено' }}
              </span>
            </div>
          </div>
        </div>
      </div>
    </section>

    <footer class="footer">
      <span>КОЛЛЕКЦИОНЕР ВПЕЧАТЛЕНИЙ</span>
      <span>Твоя история — в твоих моментах.</span>
    </footer>
  </div>
</template>
