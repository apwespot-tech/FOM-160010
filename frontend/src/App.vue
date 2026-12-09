<script setup lang="ts">
import { useAuth } from "./composables/useAuth";

const { ready } = useAuth();
</script>

<template>
  <div v-if="!ready" class="center-screen">Загрузка...</div>
  <RouterView v-else />
</template>
