import type { Pinia } from 'pinia'
import { createRouter, createWebHistory, type RouteRecordRaw, type Router } from 'vue-router'

import { useAuthStore } from '@/stores/auth'
import { useCarsStore } from '@/stores/cars'

const routes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'login',
    component: () => import('@/pages/LoginPage.vue'),
    meta: { title: 'Вход', guestOnly: true },
  },
  {
    path: '/register',
    name: 'register',
    component: () => import('@/pages/RegisterPage.vue'),
    meta: { title: 'Регистрация', guestOnly: true },
  },
  {
    path: '/',
    component: () => import('@/layouts/AppLayout.vue'),
    meta: { requiresAuth: true },
    children: [
      { path: '', redirect: { name: 'dashboard' } },
      {
        path: 'dashboard',
        name: 'dashboard',
        component: () => import('@/pages/DashboardPage.vue'),
        meta: { title: 'Обзор', requiresAuth: true },
      },
      {
        path: 'garage',
        name: 'garage',
        component: () => import('@/pages/GaragePage.vue'),
        meta: { title: 'Гараж', requiresAuth: true },
      },
      {
        path: 'odometer',
        name: 'odometer',
        component: () => import('@/pages/OdometerPage.vue'),
        meta: { title: 'Пробег', requiresAuth: true, requiresCar: true },
      },
      {
        path: 'fuel',
        name: 'fuel',
        component: () => import('@/pages/FuelPage.vue'),
        meta: { title: 'Заправки', requiresAuth: true, requiresCar: true },
      },
      {
        path: 'expenses',
        name: 'expenses',
        component: () => import('@/pages/ExpensesPage.vue'),
        meta: { title: 'Расходы', requiresAuth: true },
      },
      {
        path: 'maintenance',
        name: 'maintenance',
        component: () => import('@/pages/MaintenancePage.vue'),
        meta: { title: 'ТО и регламенты', requiresAuth: true, requiresCar: true },
      },
    ],
  },
  { path: '/:pathMatch(.*)*', redirect: { name: 'dashboard' } },
]

export const router: Router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior() {
    return { top: 0 }
  },
})

export function setupGuards(instance: Router, pinia: Pinia): void {
  instance.beforeEach(async (to) => {
    const auth = useAuthStore(pinia)
    if (!auth.initialized) {
      await auth.bootstrap()
    }
    if (to.meta.requiresAuth && !auth.user) {
      return {
        name: 'login',
        query: to.fullPath && to.fullPath !== '/dashboard' ? { redirect: to.fullPath } : {},
      }
    }
    if (to.meta.guestOnly && auth.user) {
      return { name: 'dashboard' }
    }
    if (auth.user && to.meta.requiresAuth) {
      const cars = useCarsStore(pinia)
      if (!cars.loaded) {
        try {
          await cars.fetchCars()
        } catch {
          // An API error will be handled by the auth failure handler / page state.
        }
      }
    }
    return true
  })

  instance.afterEach((to) => {
    const title = typeof to.meta.title === 'string' ? to.meta.title : ''
    document.title = title ? `${title} — АвтоИстория` : 'АвтоИстория — цифровой журнал автомобиля'
  })
}
