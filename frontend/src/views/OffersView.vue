<script setup lang="ts">
import { ref, watch } from "vue";
import { api, auth, type Offer, type Page } from "../api";

type Box = "incoming" | "outgoing" | "history";
const box = ref<Box>("incoming");
const offers = ref<Offer[]>([]);
const message = ref(""); const isError = ref(false);
const tabs: { key: Box; label: string }[] = [
  { key: "incoming", label: "Мне предложили" },
  { key: "outgoing", label: "Я предложила" },
  { key: "history", label: "История обменов" },
];

function notify(text: string, error = false) { message.value = text; isError.value = error; }
const date = (value: string) => new Date(value).toLocaleDateString("ru-RU");

async function load() {
  try {
    const page = await api<Page<Offer>>("/offers/", { query: { box: box.value, page_size: 50 } });
    offers.value = page.results;
  } catch (e) { notify((e as Error).message, true); }
}

async function act(offer: Offer, action: "accept" | "reject" | "complete") {
  try {
    await api(`/offers/${offer.id}/${action}/`, { method: "POST" });
    notify({ accept: "Предложение принято: обе вещи теперь «В обмене».", reject: "Предложение отклонено.", complete: "Обмен завершён: обе вещи «Обменяна»." }[action]);
    await load();
  } catch (e) { notify((e as Error).message, true); }
}

watch(box, () => { notify(""); load(); }, { immediate: true });
</script>

<template>
  <h2>Обмены</h2>
  <div class="bar">
    <button v-for="t in tabs" :key="t.key" class="btn" :class="{ alt: box !== t.key }" @click="box = t.key">{{ t.label }}</button>
  </div>
  <p v-if="message" class="msg" :class="{ err: isError }">{{ message }}</p>
  <p v-if="!offers.length" class="muted">Здесь пока пусто.</p>
  <div v-for="o in offers" :key="o.id" class="row">
    <div class="grow">
      <strong>{{ o.from_item_title }}</strong> ({{ o.from_owner }}) ⇄ <strong>{{ o.to_item_title }}</strong> ({{ o.to_owner }})
      <div class="muted">{{ date(o.created_at) }}</div>
    </div>
    <span class="badge" :class="o.status">{{ o.status_display }}</span>
    <div class="actions">
      <template v-if="o.status === 'pending' && o.to_owner === auth.username">
        <button class="btn" @click="act(o, 'accept')">Принять</button>
        <button class="btn bad" @click="act(o, 'reject')">Отклонить</button>
      </template>
      <button v-if="o.status === 'accepted'" class="btn alt" @click="act(o, 'complete')">Обмен состоялся</button>
    </div>
  </div>
</template>
