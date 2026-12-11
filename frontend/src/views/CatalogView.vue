<script setup lang="ts">
import { onMounted, ref } from "vue";
import { api, auth, mediaUrl, type Category, type Item, type Page } from "../api";

const categories = ref<Category[]>([]);
const items = ref<Item[]>([]);
const myItems = ref<Item[]>([]);
const search = ref(""); const category = ref("");
const offerFor = ref<number | null>(null);
const chosen = ref<number | null>(null);
const message = ref(""); const isError = ref(false);

function notify(text: string, error = false) { message.value = text; isError.value = error; }

async function load() {
  try {
    const page = await api<Page<Item>>("/items/", {
      query: { status: "available", search: search.value, category: category.value, page_size: 50 },
    });
    items.value = page.results;
  } catch (e) { notify((e as Error).message, true); }
}

async function openOffer(item: Item) {
  offerFor.value = item.id; chosen.value = null;
  try {
    const page = await api<Page<Item>>("/items/", { query: { mine: 1, status: "available", page_size: 50 } });
    myItems.value = page.results;
  } catch (e) { notify((e as Error).message, true); }
}

async function sendOffer(target: Item) {
  if (!chosen.value) return notify("Выберите свою вещь для обмена.", true);
  try {
    await api("/offers/", { method: "POST", body: { from_item: chosen.value, to_item: target.id } });
    notify("Предложение отправлено. Ответ появится в разделе «Обмены».");
    offerFor.value = null;
  } catch (e) { notify((e as Error).message, true); }
}

onMounted(async () => {
  try { categories.value = await api<Category[]>("/categories/"); } catch (e) { notify((e as Error).message, true); }
  await load();
});
</script>

<template>
  <h2>Каталог</h2>
  <p v-if="message" class="msg" :class="{ err: isError }">{{ message }}</p>
  <form class="bar" @submit.prevent="load">
    <input v-model="search" placeholder="Поиск по названию и описанию" />
    <select v-model="category" @change="load">
      <option value="">Все категории</option>
      <option v-for="c in categories" :key="c.id" :value="c.id">{{ c.name }}</option>
    </select>
    <button class="btn">Найти</button>
  </form>
  <p v-if="!items.length" class="muted">Ничего не найдено.</p>
  <div class="grid">
    <article v-for="item in items" :key="item.id" class="card">
      <img v-if="item.photo" :src="mediaUrl(item.photo)" :alt="item.title" />
      <div v-else class="noimg"></div>
      <div class="body">
        <h3>{{ item.title }}</h3>
        <span class="muted">{{ item.category_name }} · {{ item.owner }}</span>
        <p class="muted desc" :title="item.description">{{ item.description }}</p>
        <template v-if="auth.access && item.owner !== auth.username">
          <button v-if="offerFor !== item.id" class="btn" @click="openOffer(item)">Предложить обмен</button>
          <div v-else class="form col">
            <select v-model="chosen">
              <option :value="null" disabled>Ваша вещь…</option>
              <option v-for="m in myItems" :key="m.id" :value="m.id">{{ m.title }}</option>
            </select>
            <p v-if="!myItems.length" class="muted">У вас нет доступных вещей. Добавьте их в «Мои вещи».</p>
            <div class="actions">
              <button class="btn" @click="sendOffer(item)">Отправить</button>
              <button class="btn alt" @click="offerFor = null">Отмена</button>
            </div>
          </div>
        </template>
      </div>
    </article>
  </div>
</template>
