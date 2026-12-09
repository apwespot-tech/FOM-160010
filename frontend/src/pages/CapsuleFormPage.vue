<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { api } from "../api/client";
import AppHeader from "../components/AppHeader.vue";

const route = useRoute();
const router = useRouter();

const isEditing = computed(() => route.name === "capsule-edit");
const capsuleId = computed(() => String(route.params.id ?? ""));

const title = ref("");
const content = ref("");
const openAt = ref(toLocalInput());
const error = ref<string | null>(null);
const loading = ref(false);
const submitting = ref(false);
const blocked = ref(false);

function pad(n: number) {
  return String(n).padStart(2, "0");
}

function toLocalInput(iso?: string) {
  const date = iso ? new Date(iso) : new Date(Date.now() + 60 * 60 * 1000);
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`;
}

onMounted(async () => {
  if (!isEditing.value) return;
  loading.value = true;
  try {
    const capsule = await api.getCapsule(capsuleId.value);
    if (capsule.is_opened) {
      blocked.value = true;
      error.value = "Открытую капсулу нельзя редактировать.";
      return;
    }
    title.value = capsule.title;
    openAt.value = toLocalInput(capsule.open_at);
  } catch (err) {
    blocked.value = true;
    error.value = err instanceof Error ? err.message : "Не удалось загрузить капсулу";
  } finally {
    loading.value = false;
  }
});

async function handleSubmit() {
  error.value = null;
  const parsed = new Date(openAt.value);
  if (Number.isNaN(parsed.getTime())) {
    error.value = "Укажите корректную дату открытия.";
    return;
  }

  submitting.value = true;
  try {
    const openAtIso = parsed.toISOString();
    if (isEditing.value) {
      const payload: { title: string; open_at: string; content?: string } = {
        title: title.value,
        open_at: openAtIso,
      };
      if (content.value.trim()) payload.content = content.value;
      await api.updateCapsule(capsuleId.value, payload);
      await router.push({ name: "capsule-detail", params: { id: capsuleId.value } });
    } else {
      const created = await api.createCapsule({
        title: title.value,
        content: content.value,
        open_at: openAtIso,
      });
      await router.push({ name: "capsule-detail", params: { id: created.id } });
    }
  } catch (err) {
    error.value = err instanceof Error ? err.message : "Не удалось сохранить капсулу";
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <div class="container">
    <AppHeader />

    <section class="form-card">
      <h2 class="page-title">
        {{ isEditing ? "Редактировать" : "Новая капсула" }}
      </h2>
      <p class="lead">Дата открытия должна быть в будущем.</p>

      <p v-if="loading" class="muted">Загрузка...</p>
      <div v-if="error" class="error-banner">{{ error }}</div>

      <form v-if="!loading && !blocked" @submit.prevent="handleSubmit">
        <div class="input-group">
          <label for="capsule-title">Название</label>
          <input
            id="capsule-title"
            v-model="title"
            type="text"
            required
            maxlength="200"
            placeholder="Например: Письмо себе через год"
          />
        </div>

        <div class="input-group">
          <label for="capsule-open-at">Дата и время открытия</label>
          <input id="capsule-open-at" v-model="openAt" type="datetime-local" step="1" required />
        </div>

        <div class="input-group">
          <label for="capsule-content">
            {{ isEditing ? "Новый текст" : "Текст послания" }}
          </label>
          <textarea
            id="capsule-content"
            v-model="content"
            rows="6"
            :required="!isEditing"
            :placeholder="
              isEditing
                ? 'Оставьте пустым, если послание менять не нужно.'
                : 'Напишите всё, что хотите передать в будущее...'
            "
          />
        </div>

        <div class="actions">
          <RouterLink class="btn btn-secondary" :to="{ name: 'capsules' }">Отмена</RouterLink>
          <button class="btn btn-primary" type="submit" :disabled="submitting">
            {{ submitting ? "Сохранение..." : isEditing ? "Сохранить" : "Запечатать капсулу" }}
          </button>
        </div>
      </form>

      <RouterLink v-if="blocked" class="btn btn-secondary" :to="{ name: 'capsules' }">К списку</RouterLink>
    </section>
  </div>
</template>
