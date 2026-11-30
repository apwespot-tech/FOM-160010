<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'

import { ApiError, api } from '@/api/client'
import WheelDisc from '@/components/WheelDisc.vue'
import { useAuthStore } from '@/stores/auth'
import type { EventDetail, WheelMovie, WheelSpin, WheelState } from '@/types'
import { formatCountdown, formatDate, parseTime, plural } from '@/utils/format'

const props = defineProps<{ event: EventDetail }>()

const auth = useAuthStore()
const ev = ref<EventDetail>(props.event)
const wheel = ref<WheelState | null>(null)
const offset = ref(0)
const now = ref(Date.now())
const error = ref('')
const actionError = ref('')
const busy = ref(false)
const copied = ref<'' | 'code' | 'link'>('')
const confetti = ref(false)

const showForm = ref(false)
const newTitle = ref('')
const newGenre = ref('')
const newPoster = ref('')
const formError = ref('')
const adding = ref(false)

const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches

const isOwner = computed(() => ev.value.owner_id === auth.user?.id)
const inviteLink = computed(() => `${window.location.origin}/join/${ev.value.invite_code}`)
const serverNow = computed(() => now.value + offset.value)

const movies = computed<WheelMovie[]>(() => wheel.value?.movies ?? [])
const spins = computed<WheelSpin[]>(() => wheel.value?.spins ?? [])
const lastSpin = computed(() => spins.value[spins.value.length - 1] ?? null)

function spinStart(spin: WheelSpin): number {
  return parseTime(spin.started_at)
}

function spinEnd(spin: WheelSpin): number {
  return parseTime(spin.started_at) + spin.duration_ms
}

const eliminatedIds = computed(() => {
  if (ev.value.wheel_mode !== 'elimination') return new Set<number>()
  return new Set(
    spins.value.filter((s) => spinEnd(s) <= serverNow.value).map((s) => s.movie_id),
  )
})

const remaining = computed(() => movies.value.filter((m) => !eliminatedIds.value.has(m.id)))

const spinAt = computed(() => (wheel.value?.spin_at ? parseTime(wheel.value.spin_at) : null))

const phase = computed<'collecting' | 'countdown' | 'spinning' | 'between' | 'finished'>(() => {
  const spin = lastSpin.value
  const t = serverNow.value
  if (spin) {
    if (t < spinStart(spin)) return 'countdown'
    if (t < spinEnd(spin)) return 'spinning'
    if (ev.value.wheel_mode === 'classic') return 'finished'
    return remaining.value.length === 1 ? 'finished' : 'between'
  }
  if (spinAt.value !== null && t < spinAt.value) return 'countdown'
  return 'collecting'
})

const overdue = computed(
  () => phase.value === 'collecting' && spinAt.value !== null && serverNow.value >= spinAt.value,
)

const countdownTarget = computed<number | null>(() => {
  const spin = lastSpin.value
  if (spin && serverNow.value < spinStart(spin)) return spinStart(spin)
  if (!spin && spinAt.value !== null && serverNow.value < spinAt.value) return spinAt.value
  return null
})

const countdownSec = computed(() =>
  countdownTarget.value === null
    ? 0
    : Math.max(0, Math.ceil((countdownTarget.value - serverNow.value) / 1000)),
)

function finalAngle(spin: WheelSpin): number {
  const index = spin.sectors.indexOf(spin.movie_id)
  const seg = 360 / spin.sectors.length
  return spin.turns * 360 + 360 - (index + spin.sector_offset) * seg
}

const angle = computed(() => {
  const spin = lastSpin.value
  if (!spin) return 0
  const k = (serverNow.value - spinStart(spin)) / spin.duration_ms
  if (k <= 0) return 0
  if (k >= 1) return finalAngle(spin)
  if (reduceMotion) return 0
  return (1 - Math.pow(1 - k, 4)) * finalAngle(spin)
})

const winnerMovie = computed<WheelMovie | null>(() => {
  const spin = lastSpin.value
  if (phase.value !== 'finished' || !spin) return null
  const id = ev.value.wheel_mode === 'classic' ? spin.movie_id : remaining.value[0]?.id
  return movies.value.find((m) => m.id === id) ?? null
})

const droppedMovie = computed<WheelMovie | null>(() => {
  const spin = lastSpin.value
  if (!spin || ev.value.wheel_mode !== 'elimination') return null
  if (phase.value !== 'between' && phase.value !== 'finished') return null
  return movies.value.find((m) => m.id === spin.movie_id) ?? null
})

const sectors = computed(() => {
  const spin = lastSpin.value
  const byId = new Map(movies.value.map((m) => [m.id, m]))
  const ids = spin ? spin.sectors : movies.value.map((m) => m.id)
  const resting = phase.value === 'between' || phase.value === 'finished'
  return ids.flatMap((id: any) => {
    const movie = byId.get(id)
    if (!movie) return []
    let state: 'normal' | 'eliminated' | 'winner' = 'normal'
    if (spin && resting) {
      if (ev.value.wheel_mode === 'classic') {
        state = id === spin.movie_id ? 'winner' : 'normal'
      } else if (id === spin.movie_id) {
        state = 'eliminated'
      } else if (winnerMovie.value?.id === id) {
        state = 'winner'
      }
    }
    return [{ id, title: movie.title, state }]
  })
})

const modeLabel = computed(() =>
  ev.value.wheel_mode === 'elimination' ? 'На убывание' : 'Классика',
)

const startHint = computed(() => {
  if (ev.value.start_mode === 'idle') {
    return `Колесо запустится само через ${ev.value.idle_minutes} мин после последнего добавленного фильма.`
  }
  if (ev.value.start_mode === 'scheduled') return 'Колесо запустится в назначенное время.'
  return 'Организатор запустит колесо сам.'
})

function applyState(data: WheelState, t0: number, t1: number) {
  offset.value = parseTime(data.server_time) - (t0 + t1) / 2
  wheel.value = data
}

async function loadWheel() {
  const t0 = Date.now()
  const data = await api<WheelState>(`/events/${ev.value.id}/wheel`)
  applyState(data, t0, Date.now())
}

let polling = false

async function poll() {
  if (polling) return
  polling = true
  try {
    await loadWheel()
    error.value = ''
  } catch (e) {
    if (!wheel.value) {
      error.value = e instanceof ApiError ? e.message : 'Не удалось загрузить колесо'
    }
  } finally {
    polling = false
  }
}

async function refreshEvent() {
  try {
    ev.value = await api<EventDetail>(`/events/${ev.value.id}`)
  } catch {
    // обновится при следующем запросе
  }
}

async function control(path: string) {
  actionError.value = ''
  busy.value = true
  try {
    const t0 = Date.now()
    const data = await api<WheelState>(`/events/${ev.value.id}/wheel/${path}`, {
      method: 'POST',
    })
    applyState(data, t0, Date.now())
  } catch (e) {
    actionError.value = e instanceof ApiError ? e.message : 'Не удалось выполнить действие'
  } finally {
    busy.value = false
  }
}

function resetWheel() {
  if (confirm('Сбросить колесо? Результат будет удалён, фильмы останутся.')) control('reset')
}

async function addMovie() {
  formError.value = ''
  if (!newTitle.value.trim() || !newGenre.value.trim()) {
    formError.value = 'Укажи название и жанр'
    return
  }
  adding.value = true
  try {
    await api(`/events/${ev.value.id}/movies`, {
      method: 'POST',
      body: {
        title: newTitle.value.trim(),
        genre: newGenre.value.trim(),
        poster_url: newPoster.value.trim() || null,
      },
    })
    newTitle.value = ''
    newGenre.value = ''
    newPoster.value = ''
    showForm.value = false
    await loadWheel()
  } catch (e) {
    formError.value = e instanceof ApiError ? e.message : 'Не удалось добавить фильм'
  } finally {
    adding.value = false
  }
}

function canDelete(movie: WheelMovie): boolean {
  return movie.added_by === auth.user?.id || isOwner.value
}

async function removeMovie(movie: WheelMovie) {
  if (!confirm(`Удалить «${movie.title}»?`)) return
  actionError.value = ''
  try {
    await api(`/events/${ev.value.id}/movies/${movie.id}`, { method: 'DELETE' })
    await loadWheel()
  } catch (e) {
    actionError.value = e instanceof ApiError ? e.message : 'Не удалось удалить фильм'
  }
}

async function copyText(text: string, kind: 'code' | 'link') {
  try {
    await navigator.clipboard.writeText(text)
    copied.value = kind
    setTimeout(() => (copied.value = ''), 2000)
  } catch {
    actionError.value = 'Не удалось скопировать, выдели текст и скопируй вручную'
  }
}

function authorName(id: number): string {
  return ev.value.participants.find((p: any) => p.id === id)?.name ?? ''
}

// конфетти, когда на глазах закончилось вращение
const pieces = Array.from({ length: 30 }, (_, i) => ({
  left: Math.random() * 100,
  delay: Math.random() * 0.8,
  duration: 2.2 + Math.random() * 1.6,
  size: 6 + Math.random() * 6,
  color: ['#fa5196', '#9a37fd', '#ff9a5b', '#ffffff'][i % 4],
}))

watch(phase, (current, previous) => {
  if (current === 'finished' && previous === 'spinning' && !reduceMotion) {
    confetti.value = true
    setTimeout(() => (confetti.value = false), 5000)
  }
})

let raf = 0
let lastTick = 0
let pollTimer: number | undefined
let eventTimer: number | undefined

function frame() {
  const t = Date.now()
  const spin = lastSpin.value
  const st = t + offset.value
  const active = !!spin && st >= spinStart(spin) - 50 && st <= spinEnd(spin) + 50
  if (active || t - lastTick >= 250) {
    now.value = t
    lastTick = t
  }
  raf = requestAnimationFrame(frame)
}

onMounted(() => {
  poll()
  pollTimer = window.setInterval(poll, 1000)
  eventTimer = window.setInterval(refreshEvent, 5000)
  raf = requestAnimationFrame(frame)
})

onUnmounted(() => {
  cancelAnimationFrame(raf)
  window.clearInterval(pollTimer)
  window.clearInterval(eventTimer)
})
</script>

<template>
  <p v-if="error && !wheel" class="error">{{ error }}</p>
  <p v-else-if="!wheel" class="muted">Загружаем…</p>

  <div v-else class="page">
    <header class="head">
      <div class="head-main">
        <h1 class="title">{{ ev.title }}</h1>
        <div class="meta">
          <span class="pill pill-accent">Колесо фортуны</span>
          <span class="pill">{{ formatDate(ev.event_date) }}</span>
          <span class="pill">{{ modeLabel }}</span>
          <span class="pill">Вращение {{ ev.spin_seconds }} с</span>
        </div>
        <p v-if="ev.description" class="desc">{{ ev.description }}</p>
      </div>

      <div class="share">
        <span class="share-label">Пригласить</span>
        <button class="code-chip" type="button" @click="copyText(ev.invite_code, 'code')">
          {{ copied === 'code' ? 'Скопировано' : ev.invite_code }}
        </button>
        <button class="btn btn-ghost btn-sm" type="button" @click="copyText(inviteLink, 'link')">
          {{ copied === 'link' ? 'Ссылка скопирована' : 'Ссылка' }}
        </button>
      </div>
    </header>

    <div class="layout">
      <section class="stage">
        <div class="disc-wrap">
          <WheelDisc :sectors="sectors" :angle="angle" />
          <div v-if="confetti" class="confetti" aria-hidden="true">
            <span
              v-for="(piece, i) in pieces"
              :key="i"
              :style="{
                left: piece.left + '%',
                width: piece.size + 'px',
                height: piece.size * 1.6 + 'px',
                background: piece.color,
                animationDelay: piece.delay + 's',
                animationDuration: piece.duration + 's',
              }"
            ></span>
          </div>
        </div>

        <div class="status">
          <template v-if="phase === 'collecting'">
            <p class="label">Сбор фильмов</p>
            <template v-if="overdue">
              <p class="status-title">
                {{ movies.length >= 2 ? 'Запускаем…' : 'Время запуска прошло' }}
              </p>
              <p v-if="movies.length < 2" class="muted">
                Нужно минимум 2 фильма. Организатор может отменить таймер и запустить колесо
                вручную.
              </p>
            </template>
            <template v-else>
              <p class="status-title">
                {{ movies.length }} {{ plural(movies.length, ['фильм', 'фильма', 'фильмов']) }}
                на колесе
              </p>
              <p class="muted">{{ startHint }}</p>
            </template>
          </template>

          <template v-else-if="phase === 'countdown'">
            <p class="label">До запуска</p>
            <p v-if="countdownSec > 0" class="big-time">{{ formatCountdown(countdownSec) }}</p>
            <p v-else class="status-title">Колесо запускается…</p>
            <p v-if="spins.length === 0" class="muted">
              Фильмы ещё можно добавлять, пока не начался отсчёт.
            </p>
          </template>

          <template v-else-if="phase === 'spinning'">
            <p class="label">
              {{ ev.wheel_mode === 'elimination' ? `Круг ${lastSpin?.round_no}` : 'Вращение' }}
            </p>
            <p class="status-title">Колесо крутится…</p>
          </template>

          <template v-else-if="phase === 'between'">
            <p class="label">Круг {{ lastSpin?.round_no }} завершён</p>
            <p class="status-title">Выбывает: {{ droppedMovie?.title }}</p>
            <p class="muted">
              Остаётся {{ remaining.length }}
              {{ plural(remaining.length, ['фильм', 'фильма', 'фильмов']) }}
            </p>
          </template>

          <template v-else-if="phase === 'finished' && winnerMovie">
            <p class="label">Смотрим этот фильм</p>
            <div class="winner">
              <img
                v-if="winnerMovie.poster_url"
                class="winner-poster"
                :src="winnerMovie.poster_url"
                :alt="winnerMovie.title"
              />
              <div>
                <p class="winner-title">{{ winnerMovie.title }}</p>
                <p class="muted">{{ winnerMovie.genre }}</p>
              </div>
            </div>
          </template>
        </div>

        <div v-if="isOwner" class="controls">
          <template v-if="phase === 'collecting'">
            <button
              class="btn"
              type="button"
              :disabled="busy || movies.length < 2"
              @click="control('start')"
            >
              {{
                ev.countdown_seconds > 0
                  ? `Запустить (отсчёт ${ev.countdown_seconds} с)`
                  : 'Запустить колесо'
              }}
            </button>
            <button
              v-if="ev.countdown_seconds > 0"
              class="btn btn-ghost"
              type="button"
              :disabled="busy || movies.length < 2"
              @click="control('start?instant=true')"
            >
              Крутить сразу
            </button>
            <p v-if="movies.length < 2" class="muted small">Нужно минимум 2 фильма</p>
          </template>

          <button
            v-if="(phase === 'countdown' || overdue) && spins.length === 0"
            class="btn btn-ghost"
            type="button"
            :disabled="busy"
            @click="control('cancel')"
          >
            Отменить таймер
          </button>

          <button
            v-if="overdue && movies.length >= 2"
            class="btn"
            type="button"
            :disabled="busy"
            @click="control('start?instant=true')"
          >
            Крутить сейчас
          </button>

          <button
            v-if="phase === 'between'"
            class="btn"
            type="button"
            :disabled="busy"
            @click="control('next')"
          >
            Крутить дальше
          </button>

          <button
            v-if="phase === 'between' || phase === 'finished'"
            class="btn btn-ghost"
            type="button"
            :disabled="busy"
            @click="resetWheel"
          >
            Сбросить колесо
          </button>
        </div>

        <p v-if="actionError" class="error">{{ actionError }}</p>
      </section>

      <aside class="side">
        <section class="card">
          <div class="side-top">
            <h2>Фильмы <span class="count">{{ movies.length }}</span></h2>
            <button
              class="btn btn-sm"
              type="button"
              :disabled="!wheel.can_add"
              @click="showForm = !showForm"
            >
              {{ showForm ? 'Отмена' : 'Добавить' }}
            </button>
          </div>

          <p v-if="wheel.limit !== null" class="muted small limit">
            Твой лимит: {{ wheel.my_count }} из {{ wheel.limit }}
          </p>
          <p v-else class="muted small limit">Ты организатор: лимита на фильмы нет</p>
          <p v-if="wheel.locked" class="muted small">Колесо запущено, список заморожен.</p>

          <form v-if="showForm && wheel.can_add" class="form" @submit.prevent="addMovie">
            <input v-model="newTitle" class="input" type="text" maxlength="200" placeholder="Название" />
            <input v-model="newGenre" class="input" type="text" maxlength="50" placeholder="Жанр" />
            <input
              v-model="newPoster"
              class="input"
              type="text"
              placeholder="Ссылка на постер (необязательно)"
            />
            <p v-if="formError" class="error">{{ formError }}</p>
            <button class="btn" type="submit" :disabled="adding">
              {{ adding ? 'Добавляем…' : 'Добавить фильм' }}
            </button>
          </form>

          <p v-if="movies.length === 0" class="muted">Пока пусто. Добавь первый фильм.</p>

          <ul class="movie-list">
            <li
              v-for="movie in movies"
              :key="movie.id"
              :class="{
                gone: eliminatedIds.has(movie.id),
                win: winnerMovie?.id === movie.id,
              }"
            >
              <img v-if="movie.poster_url" class="thumb" :src="movie.poster_url" alt="" loading="lazy" />
              <span v-else class="thumb thumb-empty">{{ movie.title.slice(0, 1).toUpperCase() }}</span>
              <div class="movie-info">
                <span class="movie-title">{{ movie.title }}</span>
                <span class="muted small">
                  {{ movie.genre }}<template v-if="authorName(movie.added_by)">
                    · {{ authorName(movie.added_by) }}</template>
                </span>
              </div>
              <button
                v-if="!wheel.locked && canDelete(movie)"
                class="btn btn-ghost btn-icon"
                type="button"
                aria-label="Удалить фильм"
                @click="removeMovie(movie)"
              >
                ✕
              </button>
            </li>
          </ul>
        </section>

        <section class="card">
          <h3>Участники ({{ ev.participants_count }})</h3>
          <ul class="people">
            <li v-for="person in ev.participants" :key="person.id">
              <span class="avatar">{{ person.name.slice(0, 1).toUpperCase() }}</span>
              <span class="person-name">{{ person.name }}</span>
              <span v-if="person.id === ev.owner_id" class="role">организатор</span>
              <span v-if="person.id === auth.user?.id" class="role you">вы</span>
            </li>
          </ul>
        </section>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.small {
  margin: 0;
  font-size: 0.85rem;
}

.label {
  margin: 0 0 6px;
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--orange);
}

.head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 18px 28px;
  margin-bottom: 24px;
}

.head-main {
  flex: 1 1 380px;
  min-width: 0;
}

.title {
  margin-bottom: 12px;
  font-size: clamp(1.8rem, 4.5vw, 2.8rem);
  overflow-wrap: anywhere;
  background: var(--gradient-sunset, var(--gradient));
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}

.meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.pill {
  padding: 6px 14px;
  border: 1px solid var(--border);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.06);
  font-size: 0.88rem;
  font-weight: 600;
}

.pill-accent {
  border-color: transparent;
  background: var(--gradient);
}

.desc {
  max-width: 62ch;
  margin: 12px 0 0;
  color: var(--text-muted);
}

.share {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.share-label {
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--text-muted);
}

.code-chip {
  padding: 8px 16px;
  border: 1px dashed rgba(255, 255, 255, 0.3);
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.05);
  color: var(--text);
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 1rem;
  font-weight: 700;
  letter-spacing: 0.12em;
  cursor: pointer;
}

.code-chip:hover {
  border-color: var(--pink);
}

.btn-sm {
  padding: 9px 18px;
  font-size: 0.9rem;
}

.layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 380px;
  gap: 24px;
  align-items: start;
}

@media (max-width: 900px) {
  .layout {
    grid-template-columns: minmax(0, 1fr);
  }
}

.stage {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 20px;
  text-align: center;
}

.disc-wrap {
  position: relative;
  width: min(100%, 520px);
}

.status {
  min-height: 90px;
}

.status-title {
  margin: 0 0 6px;
  font-size: 1.5rem;
  font-weight: 800;
  overflow-wrap: anywhere;
}

.big-time {
  margin: 0;
  font-size: 3.2rem;
  font-weight: 900;
  line-height: 1.1;
  background: var(--gradient-sunset, var(--gradient));
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}

.winner {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 16px;
  text-align: left;
}

.winner-poster {
  width: 90px;
  aspect-ratio: 2 / 3;
  object-fit: cover;
  border: 2px solid var(--orange);
  border-radius: 12px;
  box-shadow: 0 0 30px rgba(255, 154, 91, 0.35);
}

.winner-title {
  margin: 0 0 4px;
  font-size: 1.7rem;
  font-weight: 900;
  line-height: 1.15;
  overflow-wrap: anywhere;
  background: var(--gradient-sunset, var(--gradient));
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}

.controls {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 10px;
}

.side {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.side-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 8px;
}

.side-top h2 {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 0;
  font-size: 1.3rem;
}

.count {
  padding: 2px 10px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.08);
  font-size: 0.8rem;
  color: var(--text-muted);
}

.limit {
  margin-bottom: 6px;
}

.form {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin: 12px 0;
}

.movie-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin: 14px 0 0;
  padding: 0;
  list-style: none;
}

.movie-list li {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px;
  border: 1px solid transparent;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.04);
}

.movie-list li.gone {
  opacity: 0.45;
}

.movie-list li.gone .movie-title {
  text-decoration: line-through;
}

.movie-list li.win {
  border-color: var(--orange);
}

.thumb {
  flex: none;
  width: 36px;
  aspect-ratio: 2 / 3;
  object-fit: cover;
  border-radius: 6px;
}

.thumb-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--gradient);
  font-weight: 800;
}

.movie-info {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
}

.movie-title {
  font-weight: 700;
  overflow-wrap: anywhere;
}

.btn-icon {
  flex: none;
  width: 34px;
  height: 34px;
  padding: 0;
}

.people {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin: 12px 0 0;
  padding: 0;
  list-style: none;
}

.people li {
  display: flex;
  align-items: center;
  gap: 10px;
}

.avatar {
  display: flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: var(--gradient);
  font-weight: 800;
}

.person-name {
  min-width: 0;
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
}

.role {
  padding: 2px 10px;
  border: 1px solid var(--border);
  border-radius: 999px;
  font-size: 0.7rem;
  font-weight: 700;
  color: var(--text-muted);
}

.role.you {
  border-color: rgba(255, 154, 91, 0.5);
  color: var(--orange);
}

.confetti {
  position: absolute;
  inset: 0;
  overflow: hidden;
  pointer-events: none;
}

.confetti span {
  position: absolute;
  top: -10%;
  border-radius: 2px;
  animation: fall linear forwards;
}

@keyframes fall {
  to {
    transform: translateY(120vh) rotate(540deg);
    opacity: 0.2;
  }
}
</style>