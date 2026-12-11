<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from "vue";
import { auth, logout } from "./api";
import AuthView from "./views/AuthView.vue";
import CatalogView from "./views/CatalogView.vue";
import MyItemsView from "./views/MyItemsView.vue";
import OffersView from "./views/OffersView.vue";

type View = "catalog" | "mine" | "offers" | "auth";
const view = ref<View>("catalog");
const open = ref(false);
const loggedIn = computed(() => !!auth.access);
// без входа доступен только каталог
const current = computed<View>(() => (view.value !== "catalog" && !loggedIn.value ? "auth" : view.value));

function go(target: View) { view.value = target; open.value = false; }
function exit() { logout(); go("catalog"); }
function onKey(e: KeyboardEvent) { if (e.key === "Escape") open.value = false; }
onMounted(() => window.addEventListener("keydown", onKey));
onUnmounted(() => window.removeEventListener("keydown", onKey));
</script>

<template>
  <button class="burger" aria-label="Открыть меню" :aria-expanded="open" @click="open = true">
    <span></span><span></span><span></span>
  </button>
  <div class="scrim" :class="{ show: open }" @click="open = false"></div>

  <aside class="drawer" :class="{ show: open }">
    <div class="drawer-head">
      <img class="drawer-logo" src="/mena-logo.png" alt="Мена" />
      <button class="close" aria-label="Закрыть меню" @click="open = false">×</button>
    </div>
    <nav>
      <button :class="{ on: current === 'catalog' }" @click="go('catalog')">Каталог</button>
      <button :class="{ on: current === 'mine' }" @click="go('mine')">Мои вещи</button>
      <button :class="{ on: current === 'offers' }" @click="go('offers')">Обмены</button>
    </nav>
    <div class="who">
      <template v-if="loggedIn">
        <span>{{ auth.username }}</span>
        <button class="link" @click="exit">Выйти</button>
      </template>
      <button v-else class="link" @click="go('auth')">Войти</button>
    </div>
  </aside>

  <header class="topbar">
    <button class="logo" aria-label="Мена, на главную" @click="go('catalog')">
      <img src="/mena-logo.png" alt="Мена" />
    </button>
  </header>

  <main class="page">
    <AuthView v-if="current === 'auth'" @done="go('catalog')" />
    <CatalogView v-else-if="current === 'catalog'" :key="auth.access ?? 'guest'" />
    <MyItemsView v-else-if="current === 'mine'" />
    <OffersView v-else />
  </main>
</template>

<style>
:root {
  --bg: #14171a; --menu: #0c0e10; --surface: #1e2328; --line: #2b323a;
  --ink: #edeef0; --muted: #9aa3ad; --accent: #ffb703; --accent-hover: #ffc83d; --on-accent: #14171a; --bad: #e5484d;
  color-scheme: dark;
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--ink); font-family: system-ui, "Segoe UI", sans-serif; line-height: 1.5; }

.burger { position: fixed; top: 1rem; left: 1rem; z-index: 20; width: 2.75rem; height: 2.75rem; display: flex; flex-direction: column; justify-content: center; align-items: center; gap: 5px; background: var(--surface); border: 1px solid var(--line); border-radius: 10px; cursor: pointer; }
.burger span { width: 20px; height: 2px; background: var(--accent); border-radius: 2px; }
.burger:hover { border-color: var(--accent); }

.scrim { position: fixed; inset: 0; z-index: 30; background: rgba(0, 0, 0, .55); opacity: 0; visibility: hidden; transition: opacity .25s, visibility .25s; }
.scrim.show { opacity: 1; visibility: visible; }
.drawer { position: fixed; top: 0; left: 0; bottom: 0; z-index: 40; width: 16rem; max-width: 85vw; display: flex; flex-direction: column; padding: 1rem; background: var(--menu); border-right: 1px solid var(--line); transform: translateX(-100%); visibility: hidden; transition: transform .25s, visibility .25s; }
.drawer.show { transform: none; visibility: visible; }
.drawer-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 1.5rem; }
.brand { font-size: 1.4rem; color: var(--accent); }
.close { border: 0; background: none; color: var(--muted); font-size: 1.6rem; line-height: 1; cursor: pointer; }
.drawer nav { display: flex; flex-direction: column; gap: .25rem; flex: 1; }
.drawer nav button { text-align: left; border: 0; border-left: 3px solid transparent; background: none; color: var(--ink); padding: .65rem .8rem; border-radius: 6px; cursor: pointer; font: inherit; }
.drawer nav button:hover { background: var(--surface); }
.drawer nav button.on { border-left-color: var(--accent); background: var(--surface); color: var(--accent); }
.who { display: flex; justify-content: space-between; align-items: center; color: var(--muted); padding-top: 1rem; border-top: 1px solid var(--line); }

.topbar { height: 4.75rem; display: flex; align-items: center; justify-content: center; }
.logo { border: 0; background: none; padding: 0; cursor: pointer; }
.logo img { height: 3rem; display: block; }
.drawer-logo { height: 2.25rem; }
.page { max-width: 62rem; margin: 0 auto; padding: 0 1rem 2rem; }
h2 { margin: 0 0 1rem; }
button, .btn { font: inherit; }
.btn { background: var(--accent); color: var(--on-accent); border: 0; padding: .45rem .9rem; border-radius: 6px; cursor: pointer; font-weight: 500; }
.btn:hover { background: var(--accent-hover); }
.btn.alt { background: transparent; color: var(--ink); border: 1px solid var(--line); font-weight: 400; }
.btn.alt:hover { border-color: var(--accent); }
.btn.bad { background: var(--bad); color: #fff; }
.link { border: 0; background: none; color: var(--accent); cursor: pointer; text-decoration: underline; }
input, select, textarea { font: inherit; padding: .45rem .6rem; border: 1px solid var(--line); border-radius: 6px; background: var(--surface); color: var(--ink); max-width: 100%; }
input::placeholder, textarea::placeholder { color: var(--muted); }
input:focus, select:focus, textarea:focus { outline: 2px solid var(--accent); outline-offset: 1px; }
.form, .bar { display: flex; flex-wrap: wrap; gap: .6rem; align-items: center; margin-bottom: 1rem; }
.form.col { flex-direction: column; align-items: stretch; max-width: 26rem; }

.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(15rem, 1fr)); gap: 1rem; }
.card { background: var(--surface); border: 1px solid var(--line); border-radius: 10px; overflow: hidden; display: flex; flex-direction: column; }
.card img, .card .noimg { width: 100%; height: 12rem; object-fit: contain; background: #fff; }
.card .noimg { background: var(--line); }
.card .body { padding: .8rem; display: flex; flex-direction: column; gap: .35rem; flex: 1; }
.card .body > .btn, .card .body > .form { margin-top: auto; }
.card h3 { margin: 0; font-size: 1.05rem; }
.card .desc { margin: 0; font-size: .85rem; line-height: 1.4; }
.muted { color: var(--muted); font-size: .9rem; }

.badge { align-self: flex-start; font-size: .8rem; padding: .1rem .55rem; border-radius: 99px; background: rgba(255, 183, 3, .15); color: var(--accent); }
.badge.in_exchange, .badge.pending { background: rgba(110, 168, 254, .15); color: #8ab4ff; }
.badge.exchanged, .badge.accepted { background: rgba(91, 211, 138, .15); color: #5bd38a; }
.badge.rejected { background: rgba(255, 107, 107, .15); color: #ff8a8a; }
.msg { padding: .5rem .8rem; border-radius: 6px; margin-bottom: 1rem; background: rgba(255, 183, 3, .12); color: var(--accent); }
.msg.err { background: rgba(255, 107, 107, .12); color: #ff8a8a; }
.row { background: var(--surface); border: 1px solid var(--line); border-radius: 10px; padding: .8rem 1rem; margin-bottom: .6rem; display: flex; gap: 1rem; align-items: center; flex-wrap: wrap; }
.row .grow { flex: 1; min-width: 14rem; }
.actions { display: flex; gap: .4rem; flex-wrap: wrap; }
</style>
