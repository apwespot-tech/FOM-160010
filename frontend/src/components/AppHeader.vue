<script setup lang="ts">
import { useRouter } from "vue-router";
import { useAuth } from "../composables/useAuth";

defineProps<{
  showCreate?: boolean;
}>();

const { user, logout } = useAuth();
const router = useRouter();

function onLogout() {
  logout();
  void router.push({ name: "login" });
}
</script>

<template>
  <header class="topbar">
    <RouterLink class="brand" :to="{ name: 'capsules' }">
      <h1>Капсула времени</h1>
      <span class="muted">{{ user?.username }}</span>
    </RouterLink>

    <div class="row">
      <RouterLink v-if="showCreate" class="btn btn-primary" :to="{ name: 'capsule-new' }">
        Создать
      </RouterLink>
      <button class="btn btn-secondary" type="button" @click="onLogout">Выйти</button>
    </div>
  </header>
</template>
