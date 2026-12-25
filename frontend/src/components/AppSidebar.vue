
<script setup lang="ts">
import AppIcon from './AppIcon.vue'

type Page = 'home' | 'favorites' | 'stats' | 'settings'

defineProps<{
  activePage: Page
  profileName: string
  impressionCount: number
  impressionWord: string
}>()

const emit = defineEmits<{
  navigate: [page: Page]
  logout: []
}>()
</script>

<template>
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
        @click.prevent="emit('navigate', 'home')"
      >
        <AppIcon name="home" />
        Главная
      </a>

      <a
        class="nav-item"
        :class="{ active: activePage === 'favorites' }"
        href="#"
        @click.prevent="emit('navigate', 'favorites')"
      >
        <AppIcon name="heart" />
        Избранное
      </a>

      <a
        class="nav-item"
        :class="{ active: activePage === 'stats' }"
        href="#"
        @click.prevent="emit('navigate', 'stats')"
      >
        <AppIcon name="chart" />
        Статистика
      </a>

      <a
        class="nav-item"
        :class="{ active: activePage === 'settings' }"
        href="#"
        @click.prevent="emit('navigate', 'settings')"
      >
        <AppIcon name="settings" />
        Настройки
      </a>
    </nav>

    <div class="sidebar-collection">
      <div class="collection-image"></div>
      <p>Собрано</p>
      <strong>{{ impressionCount }}</strong>
      <span>{{ impressionWord }}</span>
    </div>

    <div class="profile">
      <div class="avatar">
        {{ profileName?.charAt(0).toUpperCase() || 'П' }}
      </div>

      <div class="profile-info">
        <span>{{ profileName || 'Мой профиль' }}</span>
        <button class="logout-button" @click="emit('logout')">
          Выйти
        </button>
      </div>
    </div>
  </aside>
</template>
