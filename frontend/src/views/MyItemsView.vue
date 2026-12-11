<script setup lang="ts">
import { onMounted, ref } from "vue";
import { api, type Category, type Item, type Page } from "../api";

const categories = ref<Category[]>([]);
const items = ref<Item[]>([]);
const title = ref(""); const description = ref(""); const category = ref("");
const photo = ref<File | null>(null);
const editingId = ref<number | null>(null);
const message = ref(""); const isError = ref(false);

function notify(text: string, error = false) { message.value = text; isError.value = error; }

async function load() {
  try {
    const page = await api<Page<Item>>("/items/", { query: { mine: 1, page_size: 50 } });
    items.value = page.results;
  } catch (e) { notify((e as Error).message, true); }
}

function reset() {
  title.value = ""; description.value = ""; category.value = ""; photo.value = null; editingId.value = null;
}

function edit(item: Item) {
  editingId.value = item.id; title.value = item.title; description.value = item.description;
  category.value = String(item.category); photo.value = null;
}

async function save() {
  const form = new FormData();
  form.append("title", title.value);
  form.append("description", description.value);
  form.append("category", category.value);
  if (photo.value) form.append("photo", photo.value);
  try {
    if (editingId.value) await api(`/items/${editingId.value}/`, { method: "PATCH", body: form });
    else await api("/items/", { method: "POST", body: form });
    notify(editingId.value ? "Изменения сохранены." : "Вещь добавлена.");
    reset(); await load();
  } catch (e) { notify((e as Error).message, true); }
}

async function remove(item: Item) {
  if (!confirm(`Удалить «${item.title}»?`)) return;
  try { await api(`/items/${item.id}/`, { method: "DELETE" }); notify("Вещь удалена."); await load(); }
  catch (e) { notify((e as Error).message, true); }
}

onMounted(async () => {
  try { categories.value = await api<Category[]>("/categories/"); } catch (e) { notify((e as Error).message, true); }
  await load();
});
</script>

<template>
  <h2>Мои вещи</h2>
  <p v-if="message" class="msg" :class="{ err: isError }">{{ message }}</p>
  <form class="form col" @submit.prevent="save">
    <strong>{{ editingId ? "Редактирование" : "Новая вещь" }}</strong>
    <input v-model="title" placeholder="Название (от 3 символов)" required />
    <textarea v-model="description" rows="3" placeholder="Описание"></textarea>
    <select v-model="category" required>
      <option value="" disabled>Категория…</option>
      <option v-for="c in categories" :key="c.id" :value="c.id">{{ c.name }}</option>
    </select>
    <input type="file" accept="image/*" @change="photo = ($event.target as HTMLInputElement).files?.[0] ?? null" />
    <div class="actions">
      <button class="btn">{{ editingId ? "Сохранить" : "Добавить" }}</button>
      <button v-if="editingId" type="button" class="btn alt" @click="reset">Отмена</button>
    </div>
  </form>

  <p v-if="!items.length" class="muted">У вас пока нет вещей.</p>
  <div v-for="item in items" :key="item.id" class="row">
    <div class="grow">
      <strong>{{ item.title }}</strong>
      <div class="muted">{{ item.category_name }}</div>
    </div>
    <span class="badge" :class="item.status">{{ item.status_display }}</span>
    <div v-if="item.status === 'available'" class="actions">
      <button class="btn alt" @click="edit(item)">Изменить</button>
      <button class="btn bad" @click="remove(item)">Удалить</button>
    </div>
  </div>
</template>
