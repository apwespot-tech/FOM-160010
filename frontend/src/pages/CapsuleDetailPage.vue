<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { api } from "../api/client";
import AppHeader from "../components/AppHeader.vue";
import Countdown from "../components/Countdown.vue";
import type { Capsule } from "../types/capsule";

const route = useRoute();
const router = useRouter();
const capsuleId = computed(() => String(route.params.id ?? ""));

const capsule = ref<Capsule | null>(null);
const loading = ref(true);
const error = ref<string | null>(null);

async function load() {
  loading.value = true;
  try {
    error.value = null;
    capsule.value = await api.getCapsule(capsuleId.value);
  } catch (err) {
    capsule.value = null;
    error.value = err instanceof Error ? err.message : "Не удалось загрузить капсулу";
  } finally {
    loading.value = false;
  }
}

async function handleDelete() {
  if (!capsule.value) return;
  if (!window.confirm(`Удалить капсулу «${capsule.value.title}»?`)) return;
  try {
    await api.deleteCapsule(capsule.value.id);
    await router.push({ name: "capsules" });
  } catch (err) {
    error.value = err instanceof Error ? err.message : "Не удалось удалить капсулу";
  }
}

const openDateFormatted = computed(() =>
  capsule.value
    ? new Date(capsule.value.open_at).toLocaleString("ru-RU", {
        day: "2-digit",
        month: "long",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      })
    : "",
);

watch(capsuleId, () => void load(), { immediate: true });
</script>

<template>
  <div class="container">
    <AppHeader />

    <p v-if="loading" class="muted">Загрузка данных с сервера...</p>
    <div v-if="error" class="error-banner">{{ error }}</div>

    <section v-if="capsule" class="form-card">
      <div class="status">{{ capsule.is_opened ? "Открыта" : "Закрыта" }}</div>
      <h2 class="page-title" style="margin-top: 8px">{{ capsule.title }}</h2>
      <p class="muted" style="margin: 8px 0 0">{{ openDateFormatted }}</p>

      <div v-if="capsule.is_opened" class="message">{{ capsule.content }}</div>

      <div v-else class="note">
        <p class="muted" style="margin-bottom: 4px">Осталось</p>
        <p class="countdown">
          <Countdown :initial-seconds="capsule.seconds_remaining" @expire="load" />
        </p>
        <p class="muted">Пока нельзя посмотреть.</p>
      </div>

      <div class="actions">
        <RouterLink class="btn btn-secondary" :to="{ name: 'capsules' }">К списку</RouterLink>
        <template v-if="!capsule.is_opened">
          <RouterLink class="btn btn-secondary" :to="{ name: 'capsule-edit', params: { id: capsule.id } }">
            Редактировать
          </RouterLink>
          <button class="btn btn-danger" type="button" @click="handleDelete">Удалить</button>
        </template>
      </div>
    </section>
  </div>
</template>
