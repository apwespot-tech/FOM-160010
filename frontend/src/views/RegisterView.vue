<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { registerUser } from '../api/impressions'
import { loadProfileName } from '../data/profile'

const router = useRouter()

const username = ref('')
const email = ref('')
const password = ref('')
const confirmPassword = ref('')
const error = ref('')
const loading = ref(false)

async function handleRegister() {
  error.value = ''

  if (password.value !== confirmPassword.value) {
    error.value = 'Пароли не совпадают'
    return
  }

  loading.value = true

  try {
    const response = await registerUser({
      username: username.value,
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
      : 'Не удалось зарегистрироваться'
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
        <h1>Создай аккаунт</h1>
        <p>Собирай важные моменты и возвращайся к ним в любое время.</p>
      </div>

      <form @submit.prevent="handleRegister">
        <label for="username">Имя пользователя</label>
        <input
          id="username"
          v-model="username"
          type="text"
          placeholder="Как тебя называть?"
          minlength="3"
          maxlength="100"
          required
        />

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
          placeholder="Минимум 8 символов"
          minlength="8"
          maxlength="128"
          required
        />

        <label for="confirmPassword">Повтори пароль</label>
        <input
          id="confirmPassword"
          v-model="confirmPassword"
          type="password"
          placeholder="Повтори пароль"
          required
        />

        <p v-if="error" class="error-message">{{ error }}</p>

        <button type="submit" :disabled="loading">
          {{ loading ? 'Создаём аккаунт...' : 'Зарегистрироваться' }}
        </button>
      </form>

      <p class="auth-footer">
        Уже есть аккаунт?
        <RouterLink to="/login">Войти</RouterLink>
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
  margin-bottom: 36px;
}

.auth-heading h1 {
  margin: 0 0 12px;
  color: #292631;
  font-size: 30px;
  font-weight: 600;
}

.auth-heading p {
  margin: 0 0 26px;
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
  margin-bottom: 18px;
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
  margin: 24px 0 0;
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