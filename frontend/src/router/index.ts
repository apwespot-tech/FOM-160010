
import { createRouter, createWebHistory } from 'vue-router'
import AppLayout from '../layouts/AppLayout.vue'
import HomeView from '../views/HomeView.vue'
import ImpressionView from '../views/ImpressionView.vue'
import FavoritesView from '../views/FavoritesView.vue'
import StatsView from '../views/StatsView.vue'
import SettingsView from '../views/SettingsView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      component: AppLayout,
      children: [
        {
          path: '',
          name: 'home',
          component: HomeView,
        },
        {
          path: 'impression/:id',
          name: 'impression',
          component: ImpressionView,
        },
        {
          path: 'favorites',
          name: 'favorites',
          component: FavoritesView,
        },
        {
          path: 'stats',
          name: 'stats',
          component: StatsView,
        },
        {
          path: 'settings',
          name: 'settings',
          component: SettingsView,
        },
      ],
    },
  ],
})

export default router
