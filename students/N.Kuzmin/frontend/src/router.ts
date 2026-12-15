import { createRouter, createWebHistory } from 'vue-router'
import { session } from './session'

const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: () => ({ top: 0 }),
  routes: [
    { path: '/auth', name: 'auth', component: () => import('./views/AuthView.vue') },
    { path: '/', name: 'week', component: () => import('./views/WeekView.vue') },
    { path: '/recipes', name: 'recipes', component: () => import('./views/RecipesView.vue') },
    { path: '/recipes/:id(\\d+)', name: 'recipe', component: () => import('./views/RecipeView.vue') },
    { path: '/pantry', name: 'pantry', component: () => import('./views/PantryView.vue') },
    { path: '/shopping', name: 'shopping', component: () => import('./views/ShoppingView.vue') },
    { path: '/:pathMatch(.*)*', redirect: { name: 'week' } },
  ],
})

router.beforeEach((to) => {
  if (to.name === 'auth') return session.value ? { name: 'week' } : true
  if (!session.value) return { name: 'auth', query: to.fullPath === '/' ? {} : { next: to.fullPath } }
  return true
})

export default router
