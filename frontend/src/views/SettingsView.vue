
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { impressions, categories, loadImpressions } from '../data/impressions'
import { deleteImpression as deleteImpressionFromApi } from '../api/impressions'
import { profileName } from '../data/profile'
import { getWordForm } from '../utils/wordForms'

const router = useRouter()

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

const favoriteCount = computed(() => {
  return impressions.value.filter(item => item.isFavorite).length
})

const categoryCount = computed(() => {
  return categories
    .slice(1)
    .filter(category =>
      impressions.value.some(item => item.category === category)
    ).length
})

async function clearCollection() {
  const confirmed = window.confirm(
    'Ты действительно хочешь удалить все впечатления? Это действие нельзя отменить.'
  )

  if (!confirmed) return

  try {
    const ids = impressions.value.map(item => item.id)

    await Promise.all(
      ids.map(id => deleteImpressionFromApi(id))
    )

    await loadImpressions()

    router.push({ name: 'home' })
  } catch (error) {
    console.error('Не удалось очистить коллекцию:', error)
    alert('Не удалось удалить все впечатления. Попробуй ещё раз.')
  }
}
</script>

<template>
  <div class="settings-view">
    <section class="intro">
      <div>
        <p class="eyebrow">ТВОЁ ПРОСТРАНСТВО</p>
        <h1>Всё на своих<br />местах.</h1>
        <p class="intro-description">
          Настрой профиль и управляй своей коллекцией впечатлений.
        </p>
      </div>

      <div class="intro-decoration">
        <span>Твоя коллекция.<br />Твои правила.</span>
      </div>
    </section>

    <section class="settings-page">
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
            <span>
              {{ getWordForm(impressions.length, 'впечатление', 'впечатления', 'впечатлений') }}
            </span>
          </div>

          <div>
            <strong>{{ favoriteCount }}</strong>
            <span>В избранном</span>
          </div>

          <div>
            <strong>{{ categoryCount }}</strong>
            <span>
              {{ getWordForm(categoryCount, 'категория', 'категории', 'категорий') }}
            </span>
          </div>
        </div>

        <button
          class="settings-link"
          type="button"
          @click="router.push({ name: 'home' })"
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
  </div>
</template>
