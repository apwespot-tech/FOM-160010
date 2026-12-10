<script setup lang="ts">
import { ref } from "vue";
import { login, register } from "../api";

const emit = defineEmits<{ (e: "done"): void }>();
const mode = ref<"login" | "register">("login");
const username = ref(""); const email = ref(""); const password = ref("");
const error = ref(""); const busy = ref(false);

async function submit() {
  error.value = ""; busy.value = true;
  try {
    if (mode.value === "login") await login(username.value, password.value);
    else await register(username.value, email.value, password.value);
    emit("done");
  } catch (e) {
    error.value = (e as Error).message;
  } finally { busy.value = false; }
}
</script>

<template>
  <h2>{{ mode === "login" ? "Вход" : "Регистрация" }}</h2>
  <p v-if="error" class="msg err">{{ error }}</p>
  <form class="form col" @submit.prevent="submit">
    <input v-model="username" placeholder="Логин" required />
    <input v-if="mode === 'register'" v-model="email" type="email" placeholder="Email (необязательно)" />
    <input v-model="password" type="password" placeholder="Пароль (минимум 8 символов)" required />
    <button class="btn" :disabled="busy">{{ mode === "login" ? "Войти" : "Зарегистрироваться" }}</button>
  </form>
  <button class="link" @click="mode = mode === 'login' ? 'register' : 'login'">
    {{ mode === "login" ? "Нет аккаунта? Зарегистрироваться" : "Уже есть аккаунт? Войти" }}
  </button>
</template>
