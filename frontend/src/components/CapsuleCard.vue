<script setup lang="ts">
import { computed } from "vue";
import type { Capsule } from "../types/capsule";
import Countdown from "./Countdown.vue";

const props = defineProps<{
  capsule: Capsule;
}>();

const emit = defineEmits<{
  delete: [capsule: Capsule];
  refresh: [];
}>();

const openDateFormatted = computed(() =>
  new Date(props.capsule.open_at).toLocaleString("ru-RU", {
    day: "numeric",
    month: "long",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }),
);
</script>

<template>
  <article class="card capsule-card">
    <div>
      <div class="status">{{ capsule.is_opened ? "Открыта" : "Закрыта" }}</div>
      <h3 class="card-title">{{ capsule.title }}</h3>
      <p class="muted" style="margin: 0 0 10px">{{ openDateFormatted }}</p>
      <p v-if="capsule.is_opened" class="preview">{{ capsule.content }}</p>
      <p v-else class="muted" style="margin: 0">
        До открытия
        <Countdown :initial-seconds="capsule.seconds_remaining" @expire="emit('refresh')" />
      </p>
    </div>

    <div class="row">
      <RouterLink class="btn btn-secondary" :to="{ name: 'capsule-detail', params: { id: capsule.id } }">
        {{ capsule.is_opened ? "Читать" : "Открыть" }}
      </RouterLink>
      <template v-if="!capsule.is_opened">
        <RouterLink class="btn btn-secondary" :to="{ name: 'capsule-edit', params: { id: capsule.id } }">
          Изменить
        </RouterLink>
        <button class="btn btn-danger" type="button" @click="emit('delete', capsule)">Удалить</button>
      </template>
    </div>
  </article>
</template>
