<script setup lang="ts">
import { ref } from "vue";
import { useRouter } from "vue-router";
import { useAuth } from "../composables/useAuth";

const { login } = useAuth();
const router = useRouter();

const username = ref("");
const password = ref("");
const error = ref<string | null>(null);
const submitting = ref(false);

async function handleSubmit() {
  error.value = null;
  submitting.value = true;
  try {
    await login(username.value, password.value);
    await router.push({ name: "capsules" });
  } catch (err) {
    error.value = err instanceof Error ? err.message : "Ошибка входа";
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <div class="auth-wrap">
    <div class="auth">
      <p class="kicker">Капсула времени</p>
      <h1>Вход</h1>
      <p class="lead">Послания, которые открываются только в назначенный срок.</p>

      <div v-if="error" class="error-banner">{{ error }}</div>

      <form @submit.prevent="handleSubmit">
        <div class="input-group">
          <label for="login-username">Имя пользователя</label>
          <input id="login-username" v-model="username" type="text" required autocomplete="username" />
        </div>
        <div class="input-group">
          <label for="login-password">Пароль</label>
          <input
            id="login-password"
            v-model="password"
            type="password"
            required
            minlength="6"
            autocomplete="current-password"
          />
        </div>
        <button class="btn btn-primary btn-block" type="submit" :disabled="submitting">
          {{ submitting ? "Вход..." : "Войти" }}
        </button>
      </form>

      <p class="muted auth-switch">
        Нет аккаунта?
        <RouterLink class="link" :to="{ name: 'register' }">Зарегистрироваться</RouterLink>
      </p>
    </div>
  </div>
</template>
