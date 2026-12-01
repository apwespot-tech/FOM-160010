<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'

import { ApiError, api } from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import type { EventItem } from '@/types'
import { plural } from '@/utils/format'

const router = useRouter()
const auth = useAuthStore()

const events = ref<EventItem[]>([])
const loading = ref(true)
const listError = ref('')

const showForm = ref(false)
const title = ref('')
const description = ref('')
const eventDate = ref('')
const formError = ref('')
const creating = ref(false)
const kind = ref<'vote' | 'wheel'>('vote')
const movieLimit = ref(3)
const spinSeconds = ref(10)
const countdownSeconds = ref(0)
const wheelMode = ref<'classic' | 'elimination'>('classic')
const startMode = ref<'manual' | 'idle' | 'scheduled'>('manual')
const idleMinutes = ref(10)
const scheduledAt = ref('')
const titleInput = ref<HTMLInputElement | null>(null)

const joinCode = ref('')
const joinError = ref('')

const eventToDelete = ref<EventItem | null>(null)
const deleting = ref(false)
const deleteError = ref('')

const kindFilter = ref<'all' | 'vote' | 'wheel'>('all')
const sortBy = ref<'date' | 'newest'>('date')

function startOfDay(date: Date): number {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime()
}

function daysUntil(iso: string): number {
  return Math.round((startOfDay(new Date(iso)) - startOfDay(new Date())) / 86_400_000)
}

function relativeLabel(iso: string): string {
  const days = daysUntil(iso)
  if (days < 0) return 'Прошёл'
  if (days === 0) return 'Сегодня'
  if (days === 1) return 'Завтра'
  return `Через ${days} ${plural(days, ['день', 'дня', 'дней'])}`
}

function parts(iso: string) {
  const date = new Date(iso)
  return {
    day: date.getDate(),
    month: date.toLocaleDateString('ru-RU', { month: 'short' }).replace('.', ''),
    weekday: date.toLocaleDateString('ru-RU', { weekday: 'short' }),
    time: date.toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' }),
  }
}

function createdTimestamp(event: EventItem, fallbackIndex: number): number {
  const raw = (event as EventItem & { created_at?: string }).created_at
  if (raw) {
    const parsed = Date.parse(raw)
    if (!Number.isNaN(parsed)) return parsed
  }
  if (typeof event.id === 'number') return event.id
  const numId = Number(event.id)
  if (!Number.isNaN(numId)) return numId
  return fallbackIndex
}

const voteCount = computed(() => events.value.filter((e) => e.kind !== 'wheel').length)
const wheelCount = computed(() => events.value.filter((e) => e.kind === 'wheel').length)

const filteredEvents = computed(() => {
  const withIndex = events.value.map((item, idx) => ({ item, idx }))
  const byKind = withIndex.filter(({ item }) => {
    if (kindFilter.value === 'wheel') return item.kind === 'wheel'
    if (kindFilter.value === 'vote') return item.kind !== 'wheel'
    return true
  })

  if (sortBy.value === 'newest') {
    return byKind
      .slice()
      .sort((a, b) => createdTimestamp(b.item, b.idx) - createdTimestamp(a.item, a.idx))
      .map(({ item }) => item)
  }

  return byKind.map(({ item }) => item)
})

const upcoming = computed(() => {
  const list = filteredEvents.value.filter((e) => daysUntil(e.event_date) >= 0)
  if (sortBy.value === 'newest') return list
  return list.slice().sort((a, b) => +new Date(a.event_date) - +new Date(b.event_date))
})

const past = computed(() => {
  const list = filteredEvents.value.filter((e) => daysUntil(e.event_date) < 0)
  if (sortBy.value === 'newest') return list
  return list.slice().sort((a, b) => +new Date(b.event_date) - +new Date(a.event_date))
})

const groups = computed(() =>
  [
    { key: 'upcoming', title: 'Ближайшие', items: upcoming.value },
    { key: 'past', title: 'Прошедшие', items: past.value },
  ].filter((group) => group.items.length > 0),
)

const allUpcomingCount = computed(
  () => events.value.filter((e) => daysUntil(e.event_date) >= 0).length,
)

const nextEvent = computed(() => {
  const list = events.value
    .filter((e) => daysUntil(e.event_date) >= 0)
    .sort((a, b) => +new Date(a.event_date) - +new Date(b.event_date))
  return list[0] ?? null
})

function pad(n: number): string {
  return String(n).padStart(2, '0')
}

function defaultDate(): string {
  const d = new Date()
  d.setDate(d.getDate() + 1)
  d.setHours(19, 0, 0, 0)
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

function openForm() {
  title.value = ''
  description.value = ''
  formError.value = ''
  eventDate.value = defaultDate()
  kind.value = 'vote'
  movieLimit.value = 3
  spinSeconds.value = 10
  countdownSeconds.value = 0
  wheelMode.value = 'classic'
  startMode.value = 'manual'
  idleMinutes.value = 10
  scheduledAt.value = defaultDate()
  showForm.value = true
}

function closeForm() {
  showForm.value = false
}

function openDelete(event: EventItem) {
  deleteError.value = ''
  eventToDelete.value = event
}

function closeDelete() {
  if (deleting.value) return
  eventToDelete.value = null
  deleteError.value = ''
}

async function confirmDelete() {
  if (!eventToDelete.value || deleting.value) return
  deleting.value = true
  deleteError.value = ''
  const targetId = eventToDelete.value.id
  try {
    await api(`/events/${targetId}`, { method: 'DELETE' })
    events.value = events.value.filter((e) => e.id !== targetId)
    eventToDelete.value = null
  } catch (e) {
    deleteError.value = e instanceof ApiError ? e.message : 'Не удалось удалить вечер'
  } finally {
    deleting.value = false
  }
}

watch([showForm, eventToDelete], async ([formOpen, delTarget]) => {
  const locked = formOpen || Boolean(delTarget)
  document.body.style.overflow = locked ? 'hidden' : ''
  if (formOpen) {
    await nextTick()
    titleInput.value?.focus()
  }
})

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') {
    if (eventToDelete.value) {
      closeDelete()
    } else if (showForm.value) {
      closeForm()
    }
  }
}

async function load() {
  loading.value = true
  listError.value = ''
  try {
    events.value = await api<EventItem[]>('/events')
  } catch (e) {
    listError.value = e instanceof ApiError ? e.message : 'Не удалось загрузить вечера'
  } finally {
    loading.value = false
  }
}

async function createEvent() {
  formError.value = ''
  if (!title.value.trim()) {
    formError.value = 'Введите название'
    return
  }
  if (!eventDate.value) {
    formError.value = 'Выберите дату и время'
    return
  }
  if (kind.value === 'wheel') {
    if (!Number.isInteger(movieLimit.value) || movieLimit.value < 1 || movieLimit.value > 20) {
      formError.value = 'Лимит фильмов: от 1 до 20'
      return
    }
    if (startMode.value === 'idle') {
      if (!Number.isInteger(idleMinutes.value) || idleMinutes.value < 1 || idleMinutes.value > 240) {
        formError.value = 'Пауза до запуска: от 1 до 240 минут'
        return
      }
    }
    if (startMode.value === 'scheduled' && Number.isNaN(new Date(scheduledAt.value).getTime())) {
      formError.value = 'Выбери время запуска колеса'
      return
    }
  }
  creating.value = true
  try {
    const body: Record<string, unknown> = {
      title: title.value.trim(),
      description: description.value.trim(),
      event_date: eventDate.value,
    }
    if (kind.value === 'wheel') {
      Object.assign(body, {
        kind: 'wheel',
        movie_limit: movieLimit.value,
        spin_seconds: spinSeconds.value,
        countdown_seconds: countdownSeconds.value,
        wheel_mode: wheelMode.value,
        start_mode: startMode.value,
        idle_minutes: idleMinutes.value,
      })
      if (startMode.value === 'scheduled') {
        body.scheduled_at = new Date(scheduledAt.value).toISOString()
      }
    }
    const created = await api<EventItem>('/events', { method: 'POST', body })
    showForm.value = false
    await router.push({ name: 'event', params: { id: created.id } })
  } catch (e) {
    formError.value = e instanceof ApiError ? e.message : 'Не удалось создать вечер'
  } finally {
    creating.value = false
  }
}

function joinByCode() {
  joinError.value = ''
  const code = joinCode.value.trim().split('/').filter(Boolean).pop() ?? ''
  if (!code) {
    joinError.value = 'Вставь код или ссылку-приглашение'
    return
  }
  router.push({ name: 'join', params: { code } })
}

onMounted(() => {
  window.addEventListener('keydown', onKeydown)
  load()
})

onUnmounted(() => {
  window.removeEventListener('keydown', onKeydown)
  document.body.style.overflow = ''
})
</script>

<template>
  <section class="hero">
    <div class="hero-glow" aria-hidden="true"></div>

  
    <h1>Вечера кино <span class="grad">без лишних споров</span></h1>
    <p class="lead">
      Собирайте компанию, формируйте подборку фильмов и выбирайте победителя через голосование или колесо фортуны.
    </p>

    <div class="hero-actions">
      <button class="btn btn-lg" @click="openForm">Создать вечер</button>

      <form class="join" @submit.prevent="joinByCode">
        <input
          v-model="joinCode"
          class="join-input"
          type="text"
          placeholder="Есть код или ссылка приглашения?"
          aria-label="Код или ссылка-приглашение"
          autocomplete="off"
        />
        <button class="join-btn" type="submit" aria-label="Присоединиться">→</button>
      </form>
    </div>
    <p v-if="joinError" class="error join-error">{{ joinError }}</p>

    <div class="strip" aria-hidden="true"></div>
  </section>

  <section v-if="!loading && !listError && events.length > 0" class="stats">
    <div class="stat stat-total">
      <span class="stat-num">{{ events.length }}</span>
      <span class="stat-label">
        {{ plural(events.length, ['вечер', 'вечера', 'вечеров']) }} всего
      </span>
    </div>
    <div class="stat stat-upcoming">
      <span class="stat-num">{{ allUpcomingCount }}</span>
      <span class="stat-label">впереди</span>
    </div>
    <div class="stat stat-next">
      <span class="stat-num small">
        {{ nextEvent ? relativeLabel(nextEvent.event_date) : '—' }}
      </span>
      <span class="stat-label">ближайший</span>
    </div>
  </section>

  <div v-if="loading" class="grid">
    <div v-for="n in 3" :key="n" class="skeleton"></div>
  </div>

  <div v-else-if="listError" class="state">
    <p class="error">{{ listError }}</p>
    <button class="btn btn-ghost" @click="load">Повторить</button>
  </div>

  <div v-else-if="events.length === 0" class="empty">
    <div class="empty-ticket" aria-hidden="true">КИНО</div>
    <h2>Первый вечер ждёт тебя</h2>
    <p class="muted">Создай вечер, отправь друзьям код и выберите фильм голосованием.</p>
    <button class="btn btn-lg" @click="openForm">Создать вечер</button>
  </div>

  <template v-else>
    <div class="toolbar">
      <div class="filter-pills" role="tablist" aria-label="Фильтр по формату вечера">
        <button
          type="button"
          class="filter-pill"
          :class="{ active: kindFilter === 'all' }"
          @click="kindFilter = 'all'"
        >
          <span>Все</span>
          <span class="pill-count">{{ events.length }}</span>
        </button>

        <button
          type="button"
          class="filter-pill"
          :class="{ active: kindFilter === 'vote' }"
          @click="kindFilter = 'vote'"
        >
          <span>Голосование</span>
          <span class="pill-count">{{ voteCount }}</span>
        </button>

        <button
          type="button"
          class="filter-pill is-wheel"
          :class="{ active: kindFilter === 'wheel' }"
          @click="kindFilter = 'wheel'"
        >
          <span>Колесо фортуны</span>
          <span class="pill-count">{{ wheelCount }}</span>
        </button>
      </div>

      <div class="sort-pills" role="group" aria-label="Сортировка вечеров">
        <button
          type="button"
          class="sort-pill"
          :class="{ active: sortBy === 'date' }"
          @click="sortBy = 'date'"
        >
          По дате
        </button>
        <button
          type="button"
          class="sort-pill"
          :class="{ active: sortBy === 'newest' }"
          @click="sortBy = 'newest'"
        >
          Недавно добавленные
        </button>
      </div>
    </div>

    <div v-if="groups.length === 0" class="empty empty-filtered">
      <p class="muted">
        {{
          kindFilter === 'wheel'
            ? 'Вечеров с колесом фортуны пока нет.'
            : 'Вечеров с голосованием пока нет.'
        }}
      </p>
      <button type="button" class="btn btn-ghost" @click="kindFilter = 'all'">
        Показать все вечера
      </button>
    </div>

    <section v-for="group in groups" :key="group.key" class="group">
      <h2 class="group-title">
        {{ group.title }}
        <span class="count">{{ group.items.length }}</span>
      </h2>

      <div class="grid">
        <RouterLink
          v-for="(event, i) in group.items"
          :key="event.id"
          :to="{ name: 'event', params: { id: event.id } }"
          class="ticket-wrap"
          :class="{
            past: group.key === 'past',
            'is-wheel': event.kind === 'wheel',
          }"
          :style="{ '--i': i }"
        >
          <article class="ticket">
            <div class="stub">
              <span class="stub-day">{{ parts(event.event_date).day }}</span>
              <span class="stub-month">{{ parts(event.event_date).month }}</span>
              <span class="stub-week">{{ parts(event.event_date).weekday }}</span>
            </div>

            <div class="ticket-main">
              <div class="ticket-top">
                <span class="when" :class="{ today: daysUntil(event.event_date) === 0 }">
                  {{ relativeLabel(event.event_date) }}
                </span>
                <span v-if="event.owner_id === auth.user?.id" class="owner">Организатор</span>
                <span v-if="event.kind === 'wheel'" class="kind">Колесо</span>
                <button
                  type="button"
                  class="ticket-del"
                  aria-label="Удалить вечер"
                  title="Удалить вечер"
                  @click.stop.prevent="openDelete(event)"
                >
                  ✕
                </button>
              </div>

              <h3>{{ event.title }}</h3>
              <p v-if="event.description" class="desc">{{ event.description }}</p>

              <div class="ticket-meta">
                <span>{{ parts(event.event_date).time }}</span>
                <span aria-hidden="true">·</span>
                <span>
                  {{ event.participants_count }}
                  {{ plural(event.participants_count, ['участник', 'участника', 'участников']) }}
                </span>
                <span class="open" aria-hidden="true">Открыть →</span>
              </div>
            </div>
          </article>
        </RouterLink>
      </div>
    </section>
  </template>

  <Teleport to="body">
    <div v-if="showForm" class="overlay" @click.self="closeForm">
      <form
        class="modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="create-title"
        @submit.prevent="createEvent"
      >
        <div class="modal-head">
          <h2 id="create-title">Новый вечер</h2>
          <button type="button" class="close" aria-label="Закрыть" @click="closeForm">✕</button>
        </div>

        <div class="modal-body">
          <div class="modal-layout">
            <div class="modal-main">
              <div class="two">
                <label class="field">
                  <span class="muted">Название</span>
                  <input
                    ref="titleInput"
                    v-model="title"
                    class="input"
                    type="text"
                    maxlength="200"
                    placeholder="Пятничный киновечер"
                  />
                </label>

                <label class="field">
                  <span class="muted">Дата и время</span>
                  <input v-model="eventDate" class="input" type="datetime-local" />
                </label>
              </div>

              <div class="two">
                <div class="field">
                  <span class="muted">Тип вечера</span>
                  <div class="seg-row">
                    <button
                      type="button"
                      class="seg-btn"
                      :class="{ active: kind === 'vote' }"
                      @click="kind = 'vote'"
                    >
                      Голосование
                    </button>
                    <button
                      type="button"
                      class="seg-btn"
                      :class="{ active: kind === 'wheel' }"
                      @click="kind = 'wheel'"
                    >
                      Колесо фортуны
                    </button>
                  </div>
                </div>

                <label class="field">
                  <span class="muted">Описание (необязательно)</span>
                  <input
                    v-model="description"
                    class="input"
                    type="text"
                    maxlength="2000"
                    placeholder="Что смотрим, где собираемся"
                  />
                </label>
              </div>

              <section v-if="kind === 'wheel'" class="settings">
                <div class="settings-top">
                  <p class="settings-title">Настройки колеса</p>
                  <span class="muted hint">У организатора лимита на фильмы нет</span>
                </div>

                <div class="three">
                  <label class="field">
                    <span class="muted">Фильмов на человека</span>
                    <input v-model.number="movieLimit" class="input" type="number" min="1" max="20" />
                  </label>

                  <label class="field">
                    <span class="muted">Вращение</span>
                    <select v-model.number="spinSeconds" class="input">
                      <option :value="5">5 секунд</option>
                      <option :value="10">10 секунд</option>
                      <option :value="20">20 секунд</option>
                      <option :value="30">30 секунд</option>
                    </select>
                  </label>

                  <label class="field">
                    <span class="muted">Режим</span>
                    <select v-model="wheelMode" class="input">
                      <option value="classic">Классика</option>
                      <option value="elimination">На убывание</option>
                    </select>
                  </label>
                </div>

                <div class="two">
                  <label class="field">
                    <span class="muted">Запуск колеса</span>
                    <select v-model="startMode" class="input">
                      <option value="manual">Вручную (кнопкой организатора)</option>
                      <option value="idle">Через паузу после последнего фильма</option>
                      <option value="scheduled">В назначенное время</option>
                    </select>
                  </label>

                  <label v-if="startMode === 'manual'" class="field">
                    <span class="muted">Обратный отсчёт перед вращением</span>
                    <select v-model.number="countdownSeconds" class="input">
                      <option :value="0">Без отсчёта</option>
                      <option :value="10">10 секунд</option>
                      <option :value="30">30 секунд</option>
                      <option :value="60">60 секунд</option>
                    </select>
                  </label>

                  <label v-if="startMode === 'idle'" class="field">
                    <span class="muted">Пауза в минутах (от 1 до 240)</span>
                    <input v-model.number="idleMinutes" class="input" type="number" min="1" max="240" />
                  </label>

                  <label v-if="startMode === 'scheduled'" class="field">
                    <span class="muted">Время запуска</span>
                    <input v-model="scheduledAt" class="input" type="datetime-local" />
                  </label>
                </div>
              </section>
            </div>

            <aside class="mode-preview" :class="{ 'is-wheel': kind === 'wheel' }" aria-hidden="true">
              <template v-if="kind === 'vote'">
                <svg class="preview-svg" viewBox="0 0 220 156" fill="none">
                  <defs>
                    <linearGradient id="voteGrad" x1="0" y1="0" x2="220" y2="156" gradientUnits="userSpaceOnUse">
                      <stop offset="0%" stop-color="#fa5196" />
                      <stop offset="100%" stop-color="#9a37fd" />
                    </linearGradient>
                  </defs>
                  <rect x="14" y="14" width="192" height="128" rx="18" fill="rgba(255,255,255,0.04)" stroke="rgba(255,255,255,0.14)" />
                  <rect x="28" y="30" width="164" height="28" rx="9" fill="rgba(250,81,150,0.16)" stroke="rgba(250,81,150,0.45)" />
                  <circle cx="44" cy="44" r="7" fill="url(#voteGrad)" />
                  <path d="M41.3 44L43.2 46L46.8 42" stroke="#fff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
                  <rect x="60" y="40" width="76" height="8" rx="4" fill="#fff" fill-opacity="0.85" />
                  <rect x="144" y="40" width="34" height="8" rx="4" fill="url(#voteGrad)" />

                  <rect x="28" y="66" width="164" height="26" rx="9" fill="rgba(255,255,255,0.04)" />
                  <circle cx="44" cy="79" r="7" stroke="rgba(255,255,255,0.35)" stroke-width="1.5" />
                  <rect x="60" y="75" width="64" height="8" rx="4" fill="rgba(255,255,255,0.45)" />
                  <rect x="152" y="75" width="26" height="8" rx="4" fill="rgba(154,55,253,0.45)" />

                  <rect x="28" y="100" width="164" height="26" rx="9" fill="rgba(255,255,255,0.04)" />
                  <circle cx="44" cy="113" r="7" stroke="rgba(255,255,255,0.35)" stroke-width="1.5" />
                  <rect x="60" y="109" width="54" height="8" rx="4" fill="rgba(255,255,255,0.35)" />
                  <rect x="160" y="109" width="18" height="8" rx="4" fill="rgba(255,255,255,0.22)" />
                </svg>
                <p class="preview-title">Голосование за фильмы</p>
                <p class="preview-text">Участники кидают варианты и голосуют за лучший.</p>
              </template>

              <template v-else>
                <svg class="preview-svg" viewBox="0 0 220 156" fill="none">
                  <defs>
                    <linearGradient id="hubGrad" x1="94" y1="62" x2="126" y2="94" gradientUnits="userSpaceOnUse">
                      <stop offset="0%" stop-color="#ff9a5b" />
                      <stop offset="100%" stop-color="#fa5196" />
                    </linearGradient>
                  </defs>
                  <circle cx="110" cy="82" r="56" fill="rgba(255,255,255,0.04)" stroke="rgba(255,255,255,0.14)" />
                  <path d="M110 82 L110 30 A52 52 0 0 1 155 56 Z" fill="#fa5196" fill-opacity="0.85" />
                  <path d="M110 82 L155 56 A52 52 0 0 1 155 108 Z" fill="#9a37fd" fill-opacity="0.85" />
                  <path d="M110 82 L155 108 A52 52 0 0 1 110 134 Z" fill="#ff9a5b" fill-opacity="0.85" />
                  <path d="M110 82 L110 134 A52 52 0 0 1 65 108 Z" fill="#5b6cff" fill-opacity="0.8" />
                  <path d="M110 82 L65 108 A52 52 0 0 1 65 56 Z" fill="#c84bff" fill-opacity="0.75" />
                  <path d="M110 82 L65 56 A52 52 0 0 1 110 30 Z" fill="#ff6b8b" fill-opacity="0.75" />
                  <circle cx="110" cy="82" r="14" fill="#1a0a2e" stroke="url(#hubGrad)" stroke-width="3" />
                  <circle cx="110" cy="82" r="5" fill="#fff" />
                  <path d="M110 34 L101 18 L119 18 Z" fill="#ff9a5b" stroke="#1a0a2e" stroke-width="2" stroke-linejoin="round" />
                </svg>
                <p class="preview-title">Колесо фортуны</p>
                <p class="preview-text">Случайный выбор фильма из предложенных с настройкой правил.</p>
              </template>
            </aside>
          </div>
        </div>

        <div class="modal-footer">
          <p v-if="formError" class="error">{{ formError }}</p>
          <div class="modal-actions">
            <button type="button" class="btn btn-ghost" @click="closeForm">Отмена</button>
            <button class="btn" type="submit" :disabled="creating">
              {{ creating ? 'Создаём…' : 'Создать вечер' }}
            </button>
          </div>
        </div>
      </form>
    </div>

    <div v-if="eventToDelete" class="overlay" @click.self="closeDelete">
      <div class="modal modal-confirm" role="dialog" aria-modal="true" aria-labelledby="delete-title">
        <div class="modal-head">
          <h2 id="delete-title">Удалить вечер?</h2>
          <button type="button" class="close" aria-label="Закрыть" @click="closeDelete">✕</button>
        </div>

        <div class="modal-body">
          <p class="confirm-text">
            Билет «<strong>{{ eventToDelete.title }}</strong>» будет удалён без возможности восстановления.
          </p>
          <p v-if="deleteError" class="error">{{ deleteError }}</p>
        </div>

        <div class="modal-footer">
          <div class="modal-actions">
            <button type="button" class="btn btn-ghost" :disabled="deleting" @click="closeDelete">
              Отмена
            </button>
            <button
              type="button"
              class="btn btn-danger"
              :disabled="deleting"
              @click="confirmDelete"
            >
              {{ deleting ? 'Удаляем…' : 'Удалить' }}
            </button>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
/* герой */
.hero {
  position: relative;
  margin-bottom: 32px;
  padding: 28px;
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 28px;
  background:
    linear-gradient(135deg, rgba(255, 255, 255, 0.035), rgba(255, 255, 255, 0.01)),
    rgba(22, 8, 40, 0.65);
  overflow: hidden;
}

.hero-glow {
  position: absolute;
  top: -90px;
  right: -60px;
  width: 340px;
  height: 340px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(250, 81, 150, 0.22), rgba(154, 55, 253, 0.12) 55%, transparent 72%);
  filter: blur(18px);
  pointer-events: none;
}

.eyebrow {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  margin: 0 0 14px;
  padding: 6px 14px;
  border: 1px solid rgba(255, 154, 91, 0.28);
  border-radius: 999px;
  background: rgba(255, 154, 91, 0.08);
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--orange);
}

.eyebrow-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--orange);
  box-shadow: 0 0 10px var(--orange);
}

.hero h1 {
  position: relative;
  margin: 0 0 12px;
  font-size: clamp(2.1rem, 5.2vw, 3.35rem);
  line-height: 1.08;
  letter-spacing: -0.02em;
  overflow-wrap: anywhere;
}

.grad {
  background: var(--gradient-sunset, var(--gradient));
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}

.lead {
  position: relative;
  max-width: 58ch;
  margin: 0 0 24px;
  font-size: 1.02rem;
  line-height: 1.5;
  color: var(--text-muted);
}

.hero-actions {
  position: relative;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 14px;
}

.seg-row {
  display: flex;
  gap: 8px;
}

.seg-btn {
  flex: 1;
  padding: 10px 12px;
  border: 1px solid var(--border);
  border-radius: 12px;
  background: transparent;
  color: var(--text-muted);
  font: inherit;
  font-weight: 700;
  cursor: pointer;
  white-space: nowrap;
}

.seg-btn.active {
  border-color: var(--pink);
  background: rgba(255, 255, 255, 0.08);
  color: #fff;
}

.two {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.three {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
}

select.input {
  appearance: none;
  -webkit-appearance: none;
  padding-right: 36px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='14' height='14' viewBox='0 0 24 24' fill='none' stroke='%23b9a7da' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpolyline points='6 9 12 15 18 9'/%3E%3C/svg%3E");
  background-repeat: no-repeat;
  background-position: right 14px center;
  background-size: 14px;
}

select.input option {
  background: #1a0a2e;
}

.kind {
  padding: 2px 10px;
  border: 1px solid rgba(250, 81, 150, 0.52);
  border-radius: 999px;
  background: linear-gradient(135deg, rgba(250, 81, 150, 0.2), rgba(154, 55, 253, 0.2));
  color: #ff98c4;
  font-size: 0.7rem;
  font-weight: 700;
}

.ticket-del {
  margin-left: auto;
  width: 24px;
  height: 24px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid rgba(255, 255, 255, 0.14);
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.04);
  color: var(--text-muted);
  font-size: 0.72rem;
  line-height: 1;
  cursor: pointer;
  transition:
    color 0.15s,
    border-color 0.15s,
    background-color 0.15s;
}

.ticket-del:hover {
  color: #fff;
  border-color: rgba(255, 92, 124, 0.7);
  background: rgba(255, 92, 124, 0.22);
}

.btn-lg {
  padding: 15px 30px;
  font-size: 1.02rem;
}

.btn-danger {
  background: linear-gradient(135deg, #ff4d6d, #c9184a);
  color: #fff;
}

.btn-danger:hover:not(:disabled) {
  box-shadow: 0 0 24px rgba(255, 77, 109, 0.45);
}

.modal-confirm {
  width: min(440px, 100%);
}

.confirm-text {
  margin: 0;
  line-height: 1.5;
  color: var(--text-muted);
}

.confirm-text strong {
  color: var(--text);
}

.join {
  display: flex;
  flex: 1 1 280px;
  align-items: center;
  gap: 6px;
  max-width: 420px;
  padding: 6px 6px 6px 22px;
  border: 1px solid var(--border);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.05);
  transition:
    border-color 0.2s,
    box-shadow 0.2s;
}

.join:focus-within {
  border-color: var(--pink);
  box-shadow: 0 0 0 4px rgba(250, 81, 150, 0.18);
}

.join-input {
  flex: 1;
  min-width: 0;
  border: 0;
  outline: none;
  background: transparent;
  color: var(--text);
  font: inherit;
}

.join-input::placeholder {
  color: rgba(185, 167, 218, 0.6);
}

.join-btn {
  flex: none;
  width: 44px;
  height: 44px;
  border: 0;
  border-radius: 50%;
  background: var(--gradient);
  color: #fff;
  font-size: 1.2rem;
  font-weight: 800;
  cursor: pointer;
  transition:
    transform 0.15s,
    box-shadow 0.2s;
}

.join-btn:hover {
  transform: translateX(2px);
  box-shadow: var(--glow);
}

.join-error {
  position: relative;
  margin-top: 12px;
}

/* декоративная киноплёнка */
.strip {
  position: relative;
  height: 10px;
  margin-top: 26px;
  border-radius: 4px;
  background: repeating-linear-gradient(
    90deg,
    rgba(255, 255, 255, 0.16) 0 14px,
    transparent 14px 26px
  );
  -webkit-mask-image: linear-gradient(90deg, #000, transparent 85%);
  mask-image: linear-gradient(90deg, #000, transparent 85%);
}

/* статистика */
.stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 24px;
}

.stat {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 4px;
  min-height: 86px;
  padding: 16px 20px;
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 18px;
  background:
    linear-gradient(135deg, rgba(250, 81, 150, 0.08), rgba(154, 55, 253, 0.06)),
    rgba(255, 255, 255, 0.03);
  transition:
    transform 0.18s ease,
    border-color 0.18s ease,
    background-color 0.18s ease;
}



.stat-upcoming {
  background:
    radial-gradient(circle at 88% 18%, rgba(154, 55, 253, 0.2), transparent 62%),
    linear-gradient(145deg, rgba(255, 255, 255, 0.045), rgba(255, 255, 255, 0.015)),
    rgba(24, 9, 44, 0.78);
}


.stat-next {
  background:
    radial-gradient(circle at 88% 18%, rgba(255, 154, 91, 0.18), transparent 62%),
    linear-gradient(145deg, rgba(255, 255, 255, 0.045), rgba(255, 255, 255, 0.015)),
    rgba(24, 9, 44, 0.78);
}

.stat-next::before {
  background: var(--gradient-sunset, linear-gradient(90deg, #ff9a5b, #fa5196));
}


.stat-num {
  font-size: 2rem;
  font-weight: 900;
  line-height: 1.1;
  background: var(--gradient);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}

.stat-next .stat-num {
  background: var(--gradient-sunset, var(--gradient));
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}

.stat-num.small {
  display: inline-flex;
  align-items: center;
  min-height: 2.2rem;
  padding-top: 0;
  font-size: 1.35rem;
  line-height: 1.15;
}

.stat-label {
  font-size: 0.82rem;
  color: var(--text-muted);
}

/* панель фильтров и сортировки */
.toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 26px;
}

.filter-pills,
.sort-pills {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.filter-pill,
.sort-pill {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 8px 14px;
  border: 1px solid var(--border);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.03);
  color: var(--text-muted);
  font: inherit;
  font-size: 0.84rem;
  font-weight: 700;
  cursor: pointer;
  transition:
    border-color 0.18s,
    background-color 0.18s,
    color 0.18s;
}

.filter-pill:hover,
.sort-pill:hover {
  color: var(--text);
  border-color: rgba(255, 255, 255, 0.24);
}

.filter-pill.active {
  border-color: var(--pink);
  background: rgba(250, 81, 150, 0.14);
  color: #fff;
}

.filter-pill.is-wheel.active {
  border-color: rgba(154, 55, 253, 0.72);
  background: linear-gradient(135deg, rgba(250, 81, 150, 0.18), rgba(154, 55, 253, 0.22));
  color: #fff;
}

.sort-pill.active {
  border-color: rgba(255, 154, 91, 0.55);
  background: rgba(255, 154, 91, 0.12);
  color: var(--orange);
}

.pill-count {
  padding: 1px 7px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.08);
  font-size: 0.75rem;
  color: inherit;
}

.empty-filtered {
  padding: 36px 20px;
}

/* группы */
.group {
  margin-bottom: 36px;
}

.group-title {
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 0 0 16px;
  font-size: 1.3rem;
}

.group-title::after {
  content: '';
  flex: 1;
  height: 1px;
  background: linear-gradient(90deg, var(--border), transparent);
}

.count {
  padding: 2px 10px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.08);
  font-size: 0.8rem;
  font-weight: 700;
  color: var(--text-muted);
}

.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 340px), 1fr));
  gap: 18px;
}

/* билет */
.ticket-wrap {
  display: block;
  color: var(--text);
  text-decoration: none;
  filter: drop-shadow(0 10px 22px rgba(0, 0, 0, 0.35));
  transition:
    transform 0.2s ease,
    filter 0.2s ease;
  animation: rise 0.5s ease both;
  animation-delay: calc(var(--i, 0) * 60ms);
}

.ticket-wrap:hover {
  transform: translateY(-4px);
  filter: drop-shadow(0 14px 30px rgba(250, 81, 150, 0.35));
}

.ticket-wrap.is-wheel:not(.past):hover {
  filter: drop-shadow(0 16px 34px rgba(154, 55, 253, 0.42));
}

.ticket-wrap.past {
  opacity: 0.7;
}

.ticket {
  --stub: 96px;
  --notch: 12px;
  display: grid;
  grid-template-columns: var(--stub) minmax(0, 1fr);
  min-height: 136px;
  border: 1px solid var(--border);
  border-radius: 20px;
  background: rgba(30, 12, 54, 0.92);
  -webkit-mask:
    radial-gradient(circle at var(--stub) 0, #0000 var(--notch), #000 calc(var(--notch) + 0.5px))
      top / 100% 51% no-repeat,
    radial-gradient(circle at var(--stub) 100%, #0000 var(--notch), #000 calc(var(--notch) + 0.5px))
      bottom / 100% 51% no-repeat;
  mask:
    radial-gradient(circle at var(--stub) 0, #0000 var(--notch), #000 calc(var(--notch) + 0.5px))
      top / 100% 51% no-repeat,
    radial-gradient(circle at var(--stub) 100%, #0000 var(--notch), #000 calc(var(--notch) + 0.5px))
      bottom / 100% 51% no-repeat;
}

/* колесо: ровно 2 слоя маски, вырезы по бокам (слева и справа по центру) */
.ticket-wrap.is-wheel .ticket {
  --side-arc: 14px;
  border-radius: 22px;
  background:
    linear-gradient(125deg, rgba(250, 81, 150, 0.16), rgba(154, 55, 253, 0.14) 55%, rgba(255, 154, 91, 0.08)),
    rgba(29, 11, 53, 0.95);
  -webkit-mask:
    radial-gradient(circle at 0 50%, #0000 var(--side-arc), #000 calc(var(--side-arc) + 0.5px))
      left / 51% 100% no-repeat,
    radial-gradient(circle at 100% 50%, #0000 var(--side-arc), #000 calc(var(--side-arc) + 0.5px))
      right / 51% 100% no-repeat;
  mask:
    radial-gradient(circle at 0 50%, #0000 var(--side-arc), #000 calc(var(--side-arc) + 0.5px))
      left / 51% 100% no-repeat,
    radial-gradient(circle at 100% 50%, #0000 var(--side-arc), #000 calc(var(--side-arc) + 0.5px))
      right / 51% 100% no-repeat;
}

.stub {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 12px 6px;
  text-align: center;
  background: linear-gradient(160deg, rgba(250, 81, 150, 0.24), rgba(154, 55, 253, 0.24));
}

.ticket-wrap.is-wheel:not(.past) .stub {
  background: linear-gradient(160deg, rgba(154, 55, 253, 0.36), rgba(250, 81, 150, 0.26));
}

.stub-day {
  font-size: 2.5rem;
  font-weight: 900;
  line-height: 1;
  background: var(--gradient-sunset, var(--gradient));
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}

.stub-month {
  margin-top: 4px;
  font-size: 0.8rem;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
}

.stub-week {
  font-size: 0.75rem;
  color: var(--text-muted);
}

.past .stub {
  background: rgba(255, 255, 255, 0.04);
}

.past .stub-day {
  background: none;
  color: var(--text-muted);
}

.ticket-main {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
  padding: 16px 24px 16px 18px;
  border-left: 2px dashed rgba(255, 255, 255, 0.16);
}

.ticket-wrap.is-wheel .ticket-main {
  border-left: 2px dotted rgba(250, 81, 150, 0.42);
}

.ticket-top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.when {
  padding: 3px 12px;
  border-radius: 999px;
  background: var(--gradient);
  font-size: 0.75rem;
  font-weight: 700;
}

.when.today {
  background: var(--orange);
  color: #2a1200;
}

.past .when {
  background: rgba(255, 255, 255, 0.1);
  color: var(--text-muted);
}

.owner {
  padding: 2px 10px;
  border: 1px solid rgba(255, 154, 91, 0.55);
  border-radius: 999px;
  font-size: 0.7rem;
  font-weight: 700;
  color: var(--orange);
}

.ticket-main h3 {
  display: -webkit-box;
  margin: 0;
  font-size: 1.2rem;
  overflow: hidden;
  overflow-wrap: anywhere;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  -webkit-box-orient: vertical;
}

.desc {
  margin: 0;
  overflow: hidden;
  font-size: 0.9rem;
  color: var(--text-muted);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ticket-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: auto;
  padding-top: 6px;
  font-size: 0.85rem;
  font-weight: 600;
  color: var(--text-muted);
}

.open {
  margin-left: auto;
  color: var(--pink);
  opacity: 0;
  transform: translateX(-6px);
  transition:
    opacity 0.2s,
    transform 0.2s;
}

.ticket-wrap:hover .open {
  opacity: 1;
  transform: none;
}

/* загрузка, ошибка, пусто */
.skeleton {
  height: 136px;
  border-radius: 20px;
  background: linear-gradient(
    100deg,
    rgba(255, 255, 255, 0.04) 30%,
    rgba(255, 255, 255, 0.09) 50%,
    rgba(255, 255, 255, 0.04) 70%
  );
  background-size: 200% 100%;
  animation: shimmer 1.4s linear infinite;
}

.state {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 14px;
}

.empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 48px 20px;
  border: 1px dashed var(--border);
  border-radius: 28px;
  text-align: center;
}

.empty h2,
.empty p {
  margin: 0;
}

.empty-ticket {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 150px;
  height: 80px;
  margin-bottom: 8px;
  border-radius: 16px;
  outline: 2px dashed rgba(255, 255, 255, 0.55);
  outline-offset: -9px;
  background: var(--gradient);
  box-shadow: var(--glow);
  font-weight: 900;
  letter-spacing: 0.16em;
  transform: rotate(-6deg);
}

/* окно создания вечера */
.overlay {
  position: fixed;
  inset: 0;
  z-index: 50;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  background: rgba(8, 0, 16, 0.78);
}

.modal {
  display: flex;
  flex-direction: column;
  width: min(1060px, 100%);
  max-height: calc(100vh - 40px);
  max-height: calc(100dvh - 40px);
  overflow: hidden;
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 26px;
  background: #1a0a2e;
  box-shadow:
    0 30px 80px rgba(0, 0, 0, 0.5),
    0 0 60px rgba(154, 55, 253, 0.18);
  animation: pop 0.25s ease both;
}

.modal-head {
  display: flex;
  flex: none;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 20px 26px 12px;
}

.modal-head h2 {
  margin: 0;
}

.close {
  flex: none;
  width: 36px;
  height: 36px;
  border: 1px solid var(--border);
  border-radius: 50%;
  background: transparent;
  color: var(--text-muted);
  font: inherit;
  cursor: pointer;
  transition:
    color 0.2s,
    border-color 0.2s;
}

.close:hover {
  color: #fff;
  border-color: var(--pink);
}

.modal-body {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  min-height: 0;
  padding: 4px 26px 16px;
  overflow-y: auto;
  overscroll-behavior: contain;
}

.modal-layout {
  display: grid;
  grid-template-columns: minmax(0, 1.55fr) minmax(220px, 0.75fr);
  align-items: stretch;
  gap: 18px;
}

.modal-main {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
}

.mode-preview {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 16px;
  border: 1px solid var(--border);
  border-radius: 20px;
  text-align: center;
  background:
    radial-gradient(circle at 50% 25%, rgba(250, 81, 150, 0.16), transparent 65%),
    rgba(255, 255, 255, 0.03);
}

.mode-preview.is-wheel {
  border-color: rgba(250, 81, 150, 0.34);
  background:
    radial-gradient(circle at 50% 30%, rgba(154, 55, 253, 0.2), rgba(250, 81, 150, 0.1) 60%, transparent 80%),
    rgba(255, 255, 255, 0.03);
}

.preview-svg {
  width: 100%;
  max-width: 210px;
  height: auto;
}

.preview-title {
  margin: 0;
  font-size: 0.95rem;
  font-weight: 700;
}

.preview-text {
  margin: 0;
  max-width: 24ch;
  font-size: 0.8rem;
  line-height: 1.35;
  color: var(--text-muted);
}

.modal-footer {
  flex: none;
  padding: 12px 26px 20px;
  border-top: 1px solid var(--border);
}

.modal-footer .error {
  margin-bottom: 10px;
}

.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
}

.settings {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 14px 16px;
  border: 1px solid var(--border);
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.03);
}

.settings-top {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}

.settings-title {
  margin: 0;
  font-size: 0.95rem;
  font-weight: 700;
}

.hint {
  margin: 0;
  font-size: 0.8rem;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

@keyframes rise {
  from {
    opacity: 0;
    transform: translateY(14px);
  }
  to {
    opacity: 1;
    transform: none;
  }
}

@keyframes shimmer {
  from {
    background-position: 200% 0;
  }
  to {
    background-position: -200% 0;
  }
}

@keyframes pop {
  from {
    opacity: 0;
    transform: translateY(12px) scale(0.97);
  }
  to {
    opacity: 1;
    transform: none;
  }
}

@media (max-width: 860px) {
  .modal-layout {
    grid-template-columns: 1fr;
  }

  .mode-preview {
    flex-direction: row;
    text-align: left;
    gap: 14px;
  }

  .preview-svg {
    max-width: 112px;
    flex: none;
  }

  .preview-text {
    max-width: none;
  }
}

@media (max-width: 720px) {
  .two,
  .three {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 520px) {
  .hero {
    padding: 20px;
    border-radius: 22px;
  }

  .stats {
    gap: 8px;
  }

  .stat {
    padding: 12px;
  }

  .stat-num {
    font-size: 1.6rem;
  }

  .stat-num.small {
    min-height: 1.76rem;
    font-size: 1.15rem;
  }

  .modal-head {
    padding: 16px 20px 10px;
  }

  .modal-body {
    padding: 4px 20px 14px;
  }

  .modal-footer {
    padding: 12px 20px 16px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .ticket-wrap,
  .skeleton,
  .modal {
    animation: none;
  }
}
</style>