<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { loginUser } from '../api/impressions'
import { loadProfileName } from '../data/profile'

const router = useRouter()

const email = ref('')
const password = ref('')
const error = ref('')
const loading = ref(false)

async function handleLogin() {
  error.value = ''
  loading.value = true

  try {
    const response = await loginUser({
      email: email.value,
      password: password.value,
    })

    localStorage.setItem('access_token', response.access_token)
    localStorage.setItem('user', JSON.stringify(response.user))
    loadProfileName()

    await router.push({ name: 'home' })
  } catch (err) {
    error.value = err instanceof Error
      ? err.message
      : 'Не удалось войти в аккаунт'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <main class="auth-page">
    <section class="auth-card">
      <div class="auth-brand">Коллекционер впечатлений</div>

      <div class="auth-heading">
        <h1>С возвращением!</h1>
        <p>Войди в аккаунт, чтобы продолжить собирать свои впечатления.</p>
      </div>

      <form @submit.prevent="handleLogin">
        <label for="email">Электронная почта</label>
        <input
          id="email"
          v-model="email"
          type="email"
          placeholder="name@example.com"
          required
        />

        <label for="password">Пароль</label>
        <input
          id="password"
          v-model="password"
          type="password"
          placeholder="Введи пароль"
          required
        />

        <p v-if="error" class="error-message">{{ error }}</p>

        <button type="submit" :disabled="loading">
          {{ loading ? 'Входим...' : 'Войти' }}
        </button>
      </form>

      <p class="auth-footer">
        Ещё нет аккаунта?
        <RouterLink to="/register">Зарегистрироваться</RouterLink>
      </p>
    </section>
  </main>
</template>

<style scoped>
.auth-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background: #f5f2ed;
}

.auth-card {
  width: 100%;
  max-width: 440px;
  padding: 44px;
  border-radius: 24px;
  background: #fff;
  box-shadow: 0 12px 40px rgba(42, 39, 50, 0.07);
}

.auth-brand {
  color: #777080;
  font-size: 14px;
  font-weight: 600;
  margin-bottom: 42px;
}

.auth-heading h1 {
  margin: 0 0 12px;
  color: #292631;
  font-size: 30px;
  font-weight: 600;
}

.auth-heading p {
  margin: 0 0 30px;
  color: #85818c;
  font-size: 14px;
  line-height: 1.6;
}

form {
  display: flex;
  flex-direction: column;
}

label {
  margin-bottom: 8px;
  color: #45414d;
  font-size: 13px;
  font-weight: 500;
}

input {
  width: 100%;
  box-sizing: border-box;
  padding: 14px 16px;
  margin-bottom: 20px;
  border: 1px solid #e7e3e9;
  border-radius: 12px;
  background: #fcfbfc;
  color: #292631;
  font: inherit;
  outline: none;
}

input:focus {
  border-color: #a99bbd;
}

button {
  padding: 15px;
  margin-top: 8px;
  border: none;
  border-radius: 12px;
  background: #71627f;
  color: white;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
}

button:disabled {
  opacity: 0.6;
  cursor: wait;
}

.error-message {
  color: #c44f5c;
  font-size: 13px;
}

.auth-footer {
  margin: 26px 0 0;
  color: #85818c;
  font-size: 13px;
  text-align: center;
}

.auth-footer a {
  color: #71627f;
  font-weight: 600;
  text-decoration: none;
}
</style>