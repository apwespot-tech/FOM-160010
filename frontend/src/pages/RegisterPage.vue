<script setup lang="ts">
import { ref } from "vue";
import { useRouter } from "vue-router";
import { useAuth } from "../composables/useAuth";

const { register } = useAuth();
const router = useRouter();

const username = ref("");
const email = ref("");
const password = ref("");
const error = ref<string | null>(null);
const submitting = ref(false);

async function handleSubmit() {
  error.value = null;
  submitting.value = true;
  try {
    await register(username.value, email.value, password.value);
    await router.push({ name: "capsules" });
  } catch (err) {
    error.value = err instanceof Error ? err.message : "Не удалось создать аккаунт";
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <div class="auth-wrap">
    <div class="auth">
      <p class="kicker">Капсула времени</p>
      <h1>Регистрация</h1>
      <p class="lead">Капсулы видны только их автору.</p>

      <div v-if="error" class="error-banner">{{ error }}</div>

      <form @submit.prevent="handleSubmit">
        <div class="input-group">
          <label for="register-username">Имя пользователя</label>
          <input id="register-username" v-model="username" type="text" required autocomplete="username" />
        </div>
        <div class="input-group">
          <label for="register-email">Email, если нужен</label>
          <input id="register-email" v-model="email" type="email" autocomplete="email" />
        </div>
        <div class="input-group">
          <label for="register-password">Пароль</label>
          <input
            id="register-password"
            v-model="password"
            type="password"
            required
            minlength="6"
            autocomplete="new-password"
          />
        </div>
        <button class="btn btn-primary btn-block" type="submit" :disabled="submitting">
          {{ submitting ? "Создание..." : "Создать аккаунт" }}
        </button>
      </form>

      <p class="muted auth-switch">
        Уже есть аккаунт?
        <RouterLink class="link" :to="{ name: 'login' }">Войти</RouterLink>
      </p>
    </div>
  </div>
</template>
