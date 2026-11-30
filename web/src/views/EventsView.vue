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

const name = computed(() => auth.user?.name ?? 'друг')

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

const upcoming = computed(() =>
  events.value
    .filter((e) => daysUntil(e.event_date) >= 0)
    .sort((a, b) => +new Date(a.event_date) - +new Date(b.event_date)),
)

const past = computed(() =>
  events.value
    .filter((e) => daysUntil(e.event_date) < 0)
    .sort((a, b) => +new Date(b.event_date) - +new Date(a.event_date)),
)

const groups = computed(() =>
  [
    { key: 'upcoming', title: 'Ближайшие', items: upcoming.value },
    { key: 'past', title: 'Прошедшие', items: past.value },
  ].filter((group) => group.items.length > 0),
)

const nextEvent = computed(() => upcoming.value[0] ?? null)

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

watch(showForm, async (open) => {
  document.body.style.overflow = open ? 'hidden' : ''
  if (open) {
    await nextTick()
    titleInput.value?.focus()
  }
})

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape' && showForm.value) closeForm()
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
    <h1>Привет, <span class="grad">{{ name }}</span></h1>
    <p class="lead">
      Собирай друзей, предлагай фильмы и выбирайте, что смотреть, голосованием.
    </p>

    <div class="hero-actions">
      <button class="btn btn-lg" @click="openForm">Создать вечер</button>

      <form class="join" @submit.prevent="joinByCode">
        <input
          v-model="joinCode"
          class="join-input"
          type="text"
          placeholder="Есть код приглашения?"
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
    <div class="stat">
      <span class="stat-num">{{ events.length }}</span>
      <span class="stat-label">
        {{ plural(events.length, ['вечер', 'вечера', 'вечеров']) }} всего
      </span>
    </div>
    <div class="stat">
      <span class="stat-num">{{ upcoming.length }}</span>
      <span class="stat-label">впереди</span>
    </div>
    <div class="stat">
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
          :class="{ past: group.key === 'past' }"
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

        <label class="field">
          <span class="muted">Описание (необязательно)</span>
          <textarea
            v-model="description"
            class="input"
            rows="3"
            maxlength="2000"
            placeholder="Что смотрим, где собираемся"
          ></textarea>
        </label>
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

        <template v-if="kind === 'wheel'">
          <label class="field">
            <span class="muted">Фильмов на человека (у организатора без лимита)</span>
            <input v-model.number="movieLimit" class="input" type="number" min="1" max="20" />
          </label>

          <div class="two">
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
        </template>

        <p v-if="formError" class="error">{{ formError }}</p>

        <div class="modal-actions">
          <button type="button" class="btn btn-ghost" @click="closeForm">Отмена</button>
          <button class="btn" type="submit" :disabled="creating">
            {{ creating ? 'Создаём…' : 'Создать вечер' }}
          </button>
        </div>
      </form>
    </div>
  </Teleport>
</template>

<style scoped>
/* герой */
.hero {
  position: relative;
  margin-bottom: 32px;
}

.seg-row {
  display: flex;
  gap: 8px;
}

.seg-btn {
  flex: 1;
  padding: 10px;
  border: 1px solid var(--border);
  border-radius: 12px;
  background: transparent;
  color: var(--text-muted);
  font: inherit;
  font-weight: 700;
  cursor: pointer;
}

.seg-btn.active {
  border-color: var(--pink);
  background: rgba(255, 255, 255, 0.08);
  color: #fff;
}

.two {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

select.input option {
  background: #1a0a2e;
}

.kind {
  padding: 2px 10px;
  border-radius: 999px;
  background: var(--gradient);
  font-size: 0.7rem;
  font-weight: 700;
}

.eyebrow {
  margin: 0 0 10px;
  font-size: 0.75rem;
  font-weight: 700;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: var(--orange);
}

.hero h1 {
  margin-bottom: 12px;
  font-size: clamp(2.4rem, 7vw, 4rem);
  overflow-wrap: anywhere;
}

.grad {
  background: var(--gradient-sunset, var(--gradient));
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}

.lead {
  max-width: 52ch;
  margin: 0 0 24px;
  font-size: 1.05rem;
  color: var(--text-muted);
}

.hero-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 14px;
}

.btn-lg {
  padding: 16px 32px;
  font-size: 1.05rem;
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
  margin-top: 12px;
}

/* декоративная киноплёнка */
.strip {
  height: 12px;
  margin-top: 28px;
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
  margin-bottom: 36px;
}

.stat {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 16px 18px;
  border: 1px solid var(--border);
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.04);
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

.stat-num.small {
  padding-top: 0.45rem;
  font-size: 1.15rem;
  line-height: 1.5;
}

.stat-label {
  font-size: 0.8rem;
  color: var(--text-muted);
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

.stub {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 12px 6px;
  text-align: center;
  background: linear-gradient(160deg, rgba(250, 81, 150, 0.24), rgba(154, 55, 253, 0.24));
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
  padding: 16px 18px;
  border-left: 2px dashed rgba(255, 255, 255, 0.16);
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
  overflow-y: auto;
  background: rgba(8, 0, 16, 0.78);
}

.modal {
  display: flex;
  flex-direction: column;
  gap: 16px;
  width: min(520px, 100%);
  padding: 28px;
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
  align-items: center;
  justify-content: space-between;
  gap: 12px;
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

.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

textarea.input {
  min-height: 90px;
  resize: vertical;
}

.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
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

@media (max-width: 520px) {
  .stats {
    gap: 8px;
  }

  .stat {
    padding: 12px;
  }

  .stat-num {
    font-size: 1.6rem;
  }

  .modal {
    padding: 22px;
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