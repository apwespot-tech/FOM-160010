<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()

const username = ref('')
const email = ref('')
const password = ref('')

async function handleSubmit() {
  try {
    await auth.register(username.value, email.value, password.value)
    router.push('/')
  } catch {
    // ошибка в auth.error
  }
}
</script>

<template>
  <MainLayout>
    <div class="auth-page">
      <div class="auth-card">
        <h1>Регистрация</h1>
        <p class="auth-subtitle">Создайте аккаунт, чтобы обмениваться книгами</p>

        <form @submit.prevent="handleSubmit">
          <div class="field">
            <label>Имя пользователя</label>
            <input v-model="username" type="text" required />
          </div>

          <div class="field">
            <label>Email</label>
            <input v-model="email" type="email" required />
          </div>

          <div class="field">
            <label>Пароль</label>
            <input v-model="password" type="password" required />
          </div>

          <p v-if="auth.error" class="error-box">{{ auth.error }}</p>

          <button type="submit" class="btn-action btn-action-primary btn-full" :disabled="auth.loading">
            {{ auth.loading ? 'Создаём...' : 'Зарегистрироваться' }}
          </button>
        </form>

        <p class="hint">
          Уже есть аккаунт?
          <router-link to="/login">Войти</router-link>
        </p>
      </div>
    </div>
  </MainLayout>
</template>

<style scoped>
.auth-page {
  display: flex;
  justify-content: center;
  padding: 60px 24px;
  background: var(--color-bg);
  min-height: calc(100vh - 60px);
}

.auth-card {
  background: #fff;
  border-radius: var(--radius-lg);
  padding: 40px;
  width: 100%;
  max-width: 420px;
  box-shadow: var(--shadow-md);
  border: 1px solid var(--color-border);
  height: fit-content;
}

.auth-card h1 {
  margin: 0 0 8px;
  font-size: 28px;
  font-weight: 700;
}

.auth-subtitle {
  margin: 0 0 28px;
  color: var(--color-text-secondary);
  font-size: 14px;
}

.field {
  margin-bottom: 18px;
}

.field label {
  display: block;
  margin-bottom: 8px;
  font-size: 14px;
  font-weight: 500;
  color: var(--color-text);
}

.field input {
  width: 100%;
  padding: 12px 16px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  font-size: 15px;
  transition: border-color 0.15s;
}

.field input:focus {
  outline: none;
  border-color: var(--color-primary);
}

.error-box {
  background: #fee2e2;
  color: #991b1b;
  padding: 12px 16px;
  border-radius: var(--radius-md);
  font-size: 14px;
  margin-bottom: 16px;
}

.btn-full {
  width: 100%;
  padding: 14px;
  font-size: 15px;
}

.hint {
  margin: 24px 0 0;
  font-size: 14px;
  color: var(--color-text-secondary);
  text-align: center;
}

.hint a {
  color: var(--color-primary);
  font-weight: 500;
}

.btn-action {
  border: none;
  cursor: pointer;
  font-weight: 600;
}

.btn-action-primary {
  background: var(--color-primary);
  color: #fff;
  border-radius: var(--radius-pill);
}

.btn-action-primary:hover {
  background: #3a7bc8;
}

.btn-action-primary:disabled {
  background: #a5c4f0;
  cursor: not-allowed;
}
</style>