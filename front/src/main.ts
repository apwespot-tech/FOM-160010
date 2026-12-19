import '@fontsource-variable/manrope'
import '@/assets/styles/main.css'

import { createPinia } from 'pinia'
import { createApp } from 'vue'

import { setAuthFailureHandler } from '@/api/client'
import App from '@/App.vue'
import { router, setupGuards } from '@/router'
import { useAuthStore } from '@/stores/auth'
import { useCarsStore } from '@/stores/cars'
import { useUiStore } from '@/stores/ui'

const app = createApp(App)
const pinia = createPinia()

app.use(pinia)
setupGuards(router, pinia)
app.use(router)

const auth = useAuthStore(pinia)
const cars = useCarsStore(pinia)
const ui = useUiStore(pinia)

setAuthFailureHandler(() => {
  auth.handleSessionExpired()
  cars.reset()
  if (router.currentRoute.value.meta.requiresAuth) {
    router.push({ name: 'login', query: { expired: '1' } })
    ui.info('Сессия истекла', 'Войдите снова, чтобы продолжить работу.')
  }
})

app.mount('#app')
