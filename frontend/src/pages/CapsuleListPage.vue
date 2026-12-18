<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { api } from "../api/client";
import AppHeader from "../components/AppHeader.vue";
import CapsuleCard from "../components/CapsuleCard.vue";
import type { Capsule } from "../types/capsule";

const route = useRoute();
const router = useRouter();

const capsules = ref<Capsule[]>([]);
const loading = ref(true);
const error = ref<string | null>(null);

const filter = computed<"all" | "locked" | "opened">(() => {
  const status = route.query.status;
  if (status === "locked" || status === "opened") return status;
  return "all";
});

const filters = [
  { key: "all", label: "Все" },
  { key: "locked", label: "Закрытые" },
  { key: "opened", label: "Открытые" },
] as const;

async function load() {
  loading.value = true;
  try {
    error.value = null;
    capsules.value = await api.listCapsules(filter.value === "all" ? undefined : filter.value);
  } catch (err) {
    error.value = err instanceof Error ? err.message : "Не удалось загрузить капсулы";
  } finally {
    loading.value = false;
  }
}

function setFilter(value: "all" | "locked" | "opened") {
  void router.replace({
    name: "capsules",
    query: value === "all" ? {} : { status: value },
  });
}

async function handleDelete(capsule: Capsule) {
  if (!window.confirm(`Удалить капсулу «${capsule.title}»?`)) return;
  try {
    await api.deleteCapsule(capsule.id);
    await load();
  } catch (err) {
    error.value = err instanceof Error ? err.message : "Не удалось удалить капсулу";
  }
}

watch(filter, () => void load(), { immediate: true });
</script>

<template>
  <div class="container">
    <AppHeader show-create />

    <div class="filters">
      <button
        v-for="tab in filters"
        :key="tab.key"
        type="button"
        class="filter"
        :class="{ active: filter === tab.key }"
        @click="setFilter(tab.key)"
      >
        {{ tab.label }}
      </button>
    </div>

    <div v-if="error" class="error-banner">{{ error }}</div>
    <p v-if="loading" class="muted">Загрузка...</p>

    <div v-else-if="capsules.length === 0" class="empty">
      <p>{{ filter === "all" ? "Капсул пока нет." : "В этом списке пусто." }}</p>
      <RouterLink class="btn btn-primary" :to="{ name: 'capsule-new' }">Создать капсулу</RouterLink>
    </div>

    <div v-else class="grid">
      <CapsuleCard
        v-for="capsule in capsules"
        :key="capsule.id"
        :capsule="capsule"
        @delete="handleDelete"
        @refresh="load"
      />
    </div>
  </div>
</template>
