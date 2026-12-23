import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import { useAuthStore } from './stores/auth'

const app = createApp(App)
const pinia = createPinia()

app.use(pinia)
app.use(router)

// Глобальная регистрация MainLayout
import MainLayout from './layouts/MainLayout.vue'
app.component('MainLayout', MainLayout)

// Инициализация: если есть токен — подтягиваем пользователя
const auth = useAuthStore()
if (auth.token) {
  auth.fetchUser()
}

app.mount('#app')