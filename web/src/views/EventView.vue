<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import WheelView from '@/components/WheelView.vue'
import { ApiError, api } from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import type { EventDetail, MovieResult, Results } from '@/types'
import { formatDate, plural } from '@/utils/format'

const VOTES: [string, string, string] = ['голос', 'голоса', 'голосов']
const PEOPLE: [string, string, string] = ['участник', 'участника', 'участников']
const FILMS: [string, string, string] = ['фильм', 'фильма', 'фильмов']

const route = useRoute()
const auth = useAuthStore()
const eventId = String(route.params.id)

const event = ref<EventDetail | null>(null)
const results = ref<Results | null>(null)
const error = ref('')
const actionError = ref('')
const copyError = ref('')
const copied = ref<'' | 'code' | 'link'>('')
const showPeople = ref(false)

const genreFilter = ref('')
const sortBy = ref<'votes' | 'added'>('votes')
const brokenPosters = ref<number[]>([])
const voting = ref<number | null>(null)

const showForm = ref(false)
const newTitle = ref('')
const newGenre = ref('')
const newPoster = ref('')
const previewBroken = ref(false)
const formError = ref('')
const adding = ref(false)
const titleInput = ref<HTMLInputElement | null>(null)

let timer: number | undefined

const inviteLink = computed(() =>
  event.value ? `${window.location.origin}/join/${event.value.invite_code}` : '',
)

const movies = computed(() => results.value?.movies ?? [])

const genres = computed(() => [...new Set(movies.value.map((m) => m.genre))].sort())

const activeGenre = computed(() =>
  genres.value.includes(genreFilter.value) ? genreFilter.value : '',
)

const visibleMovies = computed(() => {
  const base = activeGenre.value
    ? movies.value.filter((m) => m.genre === activeGenre.value)
    : movies.value
  return sortBy.value === 'added' ? [...base].sort((a, b) => a.id - b.id) : base
})

const topVotes = computed(() => movies.value[0]?.votes ?? 0)

const leaderIds = computed(() =>
  topVotes.value > 0 ? movies.value.filter((m) => m.votes === topVotes.value).map((m) => m.id) : [],
)

const tiedMovies = computed(() =>
  results.value?.tie ? movies.value.filter((m) => leaderIds.value.includes(m.id)) : [],
)

const everyoneVoted = computed(
  () =>
    !!event.value &&
    !!results.value &&
    results.value.total_votes >= event.value.participants_count,
)

const myMovie = computed(() =>
  movies.value.find((m) => m.id === results.value?.my_vote_movie_id),
)

const posterPreview = computed(() => {
  const url = newPoster.value.trim()
  return /^https?:\/\//i.test(url) ? url : ''
})

function hasPoster(movie: MovieResult): boolean {
  return !!movie.poster_url && !brokenPosters.value.includes(movie.id)
}

function share(movie: MovieResult): number {
  const total = results.value?.total_votes ?? 0
  return total ? Math.round((movie.votes / total) * 100) : 0
}

function canDelete(movie: MovieResult): boolean {
  return movie.added_by === auth.user?.id || event.value?.owner_id === auth.user?.id
}

function leaderLabel(movie: MovieResult): string {
  return everyoneVoted.value && results.value?.winner?.id === movie.id ? 'Победитель' : 'Лидер'
}

async function refresh(silent = false) {
  try {
    const [eventData, resultsData] = await Promise.all([
      api<EventDetail>(`/events/${eventId}`),
      api<Results>(`/events/${eventId}/results`),
    ])
    event.value = eventData
    results.value = resultsData
  } catch (e) {
    if (!silent) error.value = e instanceof ApiError ? e.message : 'Не удалось загрузить вечер'
  }
}

async function copyText(text: string, kind: 'code' | 'link') {
  copyError.value = ''
  try {
    await navigator.clipboard.writeText(text)
    copied.value = kind
    setTimeout(() => (copied.value = ''), 2000)
  } catch {
    copyError.value = 'Не удалось скопировать, выдели текст и скопируй вручную'
  }
}

async function vote(movie: MovieResult) {
  actionError.value = ''
  voting.value = movie.id
  try {
    await api(`/events/${eventId}/votes`, { method: 'POST', body: { movie_id: movie.id } })
  } catch (e) {
    actionError.value = e instanceof ApiError ? e.message : 'Не удалось проголосовать'
  } finally {
    voting.value = null
    await refresh(true)
  }
}

function openForm() {
  newTitle.value = ''
  newGenre.value = ''
  newPoster.value = ''
  formError.value = ''
  showForm.value = true
}

function closeForm() {
  showForm.value = false
}

async function addMovie() {
  formError.value = ''
  if (!newTitle.value.trim() || !newGenre.value.trim()) {
    formError.value = 'Укажи название и жанр'
    return
  }
  adding.value = true
  try {
    await api(`/events/${eventId}/movies`, {
      method: 'POST',
      body: {
        title: newTitle.value.trim(),
        genre: newGenre.value.trim(),
        poster_url: newPoster.value.trim() || null,
      },
    })
    showForm.value = false
    await refresh(true)
  } catch (e) {
    formError.value = e instanceof ApiError ? e.message : 'Не удалось добавить фильм'
  } finally {
    adding.value = false
  }
}

async function removeMovie(movie: MovieResult) {
  if (!confirm(`Удалить «${movie.title}»?`)) return
  actionError.value = ''
  try {
    await api(`/events/${eventId}/movies/${movie.id}`, { method: 'DELETE' })
  } catch (e) {
    actionError.value = e instanceof ApiError ? e.message : 'Не удалось удалить фильм'
  }
  await refresh(true)
}

watch(newPoster, () => (previewBroken.value = false))

watch(showForm, async (open) => {
  document.body.style.overflow = open ? 'hidden' : ''
  if (open) {
    await nextTick()
    titleInput.value?.focus()
  }
})

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && showForm.value) closeForm()
}

onMounted(async () => {
  window.addEventListener('keydown', onKeydown)
  await refresh()
  if (event.value && event.value.kind !== 'wheel') {
    timer = window.setInterval(() => refresh(true), 5000)
  }
})

onUnmounted(() => {
  window.removeEventListener('keydown', onKeydown)
  window.clearInterval(timer)
  document.body.style.overflow = ''
})
</script>

<template>
  <RouterLink to="/" class="back">← Мои вечера</RouterLink>

  <p v-if="error && (!event || !results)" class="error">{{ error }}</p>

  <div v-else-if="!event || !results" class="grid" aria-busy="true">
    <div v-for="n in 4" :key="n" class="skeleton-card"></div>
  </div>

  <WheelView v-else-if="event.kind === 'wheel'" :event="event" />

  <template v-else>
    <header class="head">
      <div class="head-main">
        <h1 class="title">{{ event.title }}</h1>
        <div class="meta">
          <span class="pill">{{ formatDate(event.event_date) }}</span>
          <button
            class="pill pill-btn"
            type="button"
            :aria-expanded="showPeople"
            @click="showPeople = !showPeople"
          >
            <span class="avatars">
              <span v-for="p in event.participants.slice(0, 4)" :key="p.id" class="avatar-sm">
                {{ p.name.slice(0, 1).toUpperCase() }}
              </span>
            </span>
            {{ event.participants_count }} {{ plural(event.participants_count, PEOPLE) }}
            <span aria-hidden="true">{{ showPeople ? '▴' : '▾' }}</span>
          </button>
        </div>
        <p v-if="event.description" class="desc">{{ event.description }}</p>
      </div>

      <div class="share">
        <span class="share-label">Пригласить</span>
        <button
          class="code-chip"
          type="button"
          title="Нажми, чтобы скопировать код"
          @click="copyText(event.invite_code, 'code')"
        >
          {{ copied === 'code' ? 'Скопировано' : event.invite_code }}
        </button>
        <button class="btn btn-ghost btn-sm" type="button" @click="copyText(inviteLink, 'link')">
          {{ copied === 'link' ? 'Ссылка скопирована' : 'Ссылка' }}
        </button>
      </div>
    </header>

    <p v-if="copyError" class="error copy-error">{{ copyError }}</p>

    <section v-if="showPeople" class="card people-panel">
      <ul class="people-list">
        <li v-for="person in event.participants" :key="person.id">
          <span class="avatar">{{ person.name.slice(0, 1).toUpperCase() }}</span>
          <span class="person-name">{{ person.name }}</span>
          <span v-if="person.id === event.owner_id" class="role">организатор</span>
          <span v-if="person.id === auth.user?.id" class="role you">вы</span>
        </li>
      </ul>
    </section>

    <section v-if="movies.length > 0" class="result" :class="{ active: !!results.winner }">
      <div class="result-thumb">
        <img
          v-if="results.winner && hasPoster(results.winner)"
          :src="results.winner.poster_url!"
          alt=""
        />
        <span v-else aria-hidden="true">★</span>
      </div>

      <div class="result-text">
        <template v-if="results.total_votes === 0">
          <p class="label">Голосование открыто</p>
          <p class="result-title">Выбери фильм, голос можно отдать один раз</p>
        </template>

        <template v-else-if="results.winner">
          <p class="label">{{ everyoneVoted ? 'Победитель' : 'Сейчас лидирует' }}</p>
          <p class="result-title grad">{{ results.winner.title }}</p>
          <div class="bar">
            <div class="bar-fill" :style="{ width: share(results.winner) + '%' }"></div>
          </div>
          <p class="muted small">
            {{ results.winner.votes }} {{ plural(results.winner.votes, VOTES) }} из
            {{ results.total_votes }} · {{ share(results.winner) }}%
          </p>
        </template>

        <template v-else>
          <p class="label">Ничья</p>
          <p class="result-title">{{ tiedMovies.map((m) => m.title).join(' · ') }}</p>
          <p class="muted small">
            По {{ topVotes }} {{ plural(topVotes, VOTES) }}, нужно ещё голосов
          </p>
        </template>
      </div>

      <div class="result-side">
        <template v-if="myMovie">
          <span class="muted small">Твой голос</span>
          <strong>{{ myMovie.title }}</strong>
        </template>
        <span v-else class="muted small">Ты ещё не голосовал</span>
      </div>
    </section>

    <section class="movies">
      <div class="movies-top">
        <h2>
          Фильмы
          <span class="count">{{ movies.length }}</span>
        </h2>
        
      </div>

      <p v-if="actionError" class="error action-error">{{ actionError }}</p>

      <div v-if="movies.length > 0" class="toolbar">
        <div v-if="genres.length > 1" class="chips">
          <button
            class="chip"
            :class="{ active: activeGenre === '' }"
            type="button"
            @click="genreFilter = ''"
          >
            Все
          </button>
          <button
            v-for="genre in genres"
            :key="genre"
            class="chip"
            :class="{ active: activeGenre === genre }"
            type="button"
            @click="genreFilter = genre"
          >
            {{ genre }}
          </button>
        </div>
        <span v-else></span>

        <div class="seg" role="group" aria-label="Сортировка">
          <button :class="{ active: sortBy === 'votes' }" type="button" @click="sortBy = 'votes'">
            По голосам
          </button>
          <button :class="{ active: sortBy === 'added' }" type="button" @click="sortBy = 'added'">
            По добавлению
          </button>
        </div>
      </div>

      <div v-if="movies.length === 0" class="empty">
        <div class="empty-poster" aria-hidden="true">+</div>
        <h3>Пока нет ни одного фильма</h3>
        <p class="muted">Добавь кандидатов, друзья тоже смогут предлагать свои.</p>
        <button class="btn btn-lg" type="button" @click="openForm">Добавить первый фильм</button>
      </div>

      <div v-else class="grid">
        <article
          v-for="movie in visibleMovies"
          :key="movie.id"
          class="movie"
          :class="{
            mine: results.my_vote_movie_id === movie.id,
            leader: leaderIds.includes(movie.id),
          }"
        >
          <div class="poster">
            <img
              v-if="hasPoster(movie)"
              :src="movie.poster_url!"
              :alt="movie.title"
              loading="lazy"
              @error="brokenPosters.push(movie.id)"
            />
            <div v-else class="poster-empty">{{ movie.title.slice(0, 1).toUpperCase() }}</div>

            <span class="tag">{{ movie.genre }}</span>
            <span v-if="leaderIds.includes(movie.id)" class="badge-leader">
              {{ leaderLabel(movie) }}
            </span>

            <div class="poster-shade">
              <h3>{{ movie.title }}</h3>
            </div>
          </div>

          <div class="movie-body">
            <div class="movie-votes">
              <span>
                <strong>{{ movie.votes }}</strong> {{ plural(movie.votes, VOTES) }}
              </span>
              <span class="muted">{{ share(movie) }}%</span>
            </div>
            <div class="bar">
              <div class="bar-fill" :style="{ width: share(movie) + '%' }"></div>
            </div>

            <div class="movie-actions">
              <button
                v-if="results.my_vote_movie_id === movie.id"
                class="btn btn-voted"
                type="button"
                disabled
              >
                Ваш голос
              </button>
              <button
                v-else
                class="btn"
                type="button"
                :disabled="results.my_vote_movie_id !== null || voting !== null"
                @click="vote(movie)"
              >
                Проголосовать
              </button>
              <button
                v-if="canDelete(movie)"
                class="btn btn-ghost btn-icon"
                type="button"
                title="Удалить фильм"
                aria-label="Удалить фильм"
                @click="removeMovie(movie)"
              >
                ✕
              </button>
            </div>
          </div>
        </article>

        <button class="add-card" type="button" @click="openForm">
          <span class="add-plus" aria-hidden="true">+</span>
          <span>Добавить фильм</span>
        </button>
      </div>
    </section>
  </template>

  <Teleport to="body">
    <div v-if="showForm" class="overlay" @click.self="closeForm">
      <form
        class="modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="movie-form-title"
        @submit.prevent="addMovie"
      >
        <div class="modal-head">
          <h2 id="movie-form-title">Новый фильм</h2>
          <button type="button" class="close" aria-label="Закрыть" @click="closeForm">✕</button>
        </div>

        <label class="field">
          <span class="muted">Название</span>
          <input
            ref="titleInput"
            v-model="newTitle"
            class="input"
            type="text"
            maxlength="200"
            placeholder="Интерстеллар"
          />
        </label>

        <label class="field">
          <span class="muted">Жанр</span>
          <input
            v-model="newGenre"
            class="input"
            type="text"
            maxlength="50"
            list="genre-options"
            placeholder="Фантастика"
          />
          <datalist id="genre-options">
            <option v-for="genre in genres" :key="genre" :value="genre" />
          </datalist>
        </label>

        <label class="field">
          <span class="muted">Ссылка на постер (необязательно)</span>
          <input v-model="newPoster" class="input" type="text" placeholder="https://..." />
        </label>

        <div v-if="posterPreview" class="preview">
          <img
            v-if="!previewBroken"
            :src="posterPreview"
            alt="Предпросмотр постера"
            @error="previewBroken = true"
          />
          <p v-else class="muted small">Не удалось загрузить картинку по этой ссылке</p>
        </div>

        <p v-if="formError" class="error">{{ formError }}</p>

        <div class="modal-actions">
          <button type="button" class="btn btn-ghost" @click="closeForm">Отмена</button>
          <button class="btn" type="submit" :disabled="adding">
            {{ adding ? 'Добавляем…' : 'Добавить' }}
          </button>
        </div>
      </form>
    </div>
  </Teleport>
</template>

<style scoped>
.back {
  display: inline-block;
  margin-bottom: 14px;
  font-weight: 600;
  text-decoration: none;
}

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

.grad {
  background: var(--gradient-sunset, var(--gradient));
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}

/* шапка вечера */
.head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 18px 28px;
  margin-bottom: 20px;
}

.head-main {
  min-width: 0;
  flex: 1 1 380px;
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
  align-items: center;
  gap: 8px;
}

.pill {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 14px;
  border: 1px solid var(--border);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.06);
  font-size: 0.88rem;
  font-weight: 600;
}

.pill-btn {
  color: inherit;
  font: inherit;
  font-size: 0.88rem;
  font-weight: 600;
  cursor: pointer;
  transition: border-color 0.2s;
}

.pill-btn:hover {
  border-color: var(--pink);
}

.avatars {
  display: inline-flex;
}

.avatar-sm {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  margin-left: -6px;
  border: 2px solid #1a0a2e;
  border-radius: 50%;
  background: var(--gradient);
  font-size: 0.62rem;
  font-weight: 800;
}

.avatar-sm:first-child {
  margin-left: 0;
}

.desc {
  display: -webkit-box;
  max-width: 62ch;
  margin: 12px 0 0;
  overflow: hidden;
  color: var(--text-muted);
  -webkit-line-clamp: 2;
  line-clamp: 2;
  -webkit-box-orient: vertical;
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
  transition:
    border-color 0.2s,
    box-shadow 0.2s;
}

.code-chip:hover {
  border-color: var(--pink);
  box-shadow: var(--glow);
}

.btn-sm {
  padding: 9px 18px;
  font-size: 0.9rem;
}

.copy-error {
  margin-bottom: 12px;
}

/* участники */
.people-panel {
  margin-bottom: 20px;
  padding: 16px 20px;
}

.people-list {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 22px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.people-list li {
  display: flex;
  align-items: center;
  gap: 10px;
}

.avatar {
  display: flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background: var(--gradient);
  font-weight: 800;
}

.person-name {
  font-weight: 600;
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

/* полоса с лидером */
.result {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 16px;
  margin-bottom: 28px;
  padding: 14px 20px;
  border: 1px solid var(--border);
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.04);
}

.result.active {
  border-color: rgba(250, 81, 150, 0.5);
  box-shadow: 0 0 40px rgba(250, 81, 150, 0.15);
}

.result-thumb {
  display: flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 48px;
  aspect-ratio: 2 / 3;
  overflow: hidden;
  border-radius: 10px;
  background: var(--gradient);
  font-size: 1.3rem;
}

.result-thumb img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.result-text {
  flex: 1 1 240px;
  min-width: 0;
}

.result-title {
  margin: 0 0 8px;
  font-size: 1.3rem;
  font-weight: 800;
  overflow-wrap: anywhere;
}

.result-side {
  display: flex;
  flex: none;
  flex-direction: column;
  gap: 2px;
  max-width: 220px;
  text-align: right;
  overflow-wrap: anywhere;
}

.bar {
  height: 8px;
  margin-bottom: 8px;
  overflow: hidden;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.1);
}

.bar-fill {
  height: 100%;
  border-radius: 999px;
  background: var(--gradient);
  transition: width 0.4s ease;
}

@media (max-width: 600px) {
  .result-side {
    flex-direction: row;
    align-items: baseline;
    gap: 8px;
    max-width: none;
    width: 100%;
    text-align: left;
  }
}

/* фильмы */
.movies-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
}

.movies-top h2 {
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 0;
  font-size: 1.7rem;
}

.count {
  padding: 2px 12px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.08);
  font-size: 0.85rem;
  font-weight: 700;
  color: var(--text-muted);
}

.action-error {
  margin-bottom: 12px;
}

.toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 18px;
}

.chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.chip {
  padding: 8px 16px;
  border: 1px solid var(--border);
  border-radius: 999px;
  background: transparent;
  color: var(--text-muted);
  font: inherit;
  font-weight: 600;
  cursor: pointer;
  transition:
    border-color 0.2s,
    color 0.2s;
}

.chip:hover {
  color: #fff;
}

.chip.active {
  border-color: var(--pink);
  background: rgba(255, 255, 255, 0.08);
  color: #fff;
}

.seg {
  display: inline-flex;
  padding: 3px;
  border: 1px solid var(--border);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.04);
}

.seg button {
  padding: 6px 14px;
  border: 0;
  border-radius: 999px;
  background: transparent;
  color: var(--text-muted);
  font: inherit;
  font-size: 0.85rem;
  font-weight: 600;
  cursor: pointer;
}

.seg button.active {
  background: rgba(255, 255, 255, 0.12);
  color: #fff;
}

.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 230px), 1fr));
  gap: 20px;
}

@media (max-width: 520px) {
  .grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
  }
}

.movie {
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: rgba(30, 12, 54, 0.85);
  transition:
    transform 0.2s,
    border-color 0.2s,
    box-shadow 0.2s;
}

.movie:hover {
  transform: translateY(-4px);
  border-color: rgba(250, 81, 150, 0.5);
  box-shadow: var(--glow);
}

.movie.leader {
  border-color: var(--pink);
}

.movie.mine {
  border-color: var(--orange);
  box-shadow:
    0 0 0 1px var(--orange),
    0 0 28px rgba(255, 154, 91, 0.25);
}

.poster {
  position: relative;
  aspect-ratio: 2 / 3;
  background: rgba(255, 255, 255, 0.06);
}

.poster img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.poster-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 100%;
  background: var(--gradient);
  font-size: 4.5rem;
  font-weight: 900;
}

.poster-shade {
  position: absolute;
  right: 0;
  bottom: 0;
  left: 0;
  padding: 64px 14px 14px;
  background: linear-gradient(
    to top,
    rgba(13, 1, 24, 0.96) 0%,
    rgba(13, 1, 24, 0.62) 55%,
    transparent 100%
  );
}

.poster-shade h3 {
  margin: 0;
  font-size: 1.1rem;
  overflow-wrap: anywhere;
}

.tag {
  position: absolute;
  top: 10px;
  left: 10px;
  max-width: 62%;
  padding: 4px 12px;
  overflow: hidden;
  border-radius: 999px;
  background: rgba(13, 1, 24, 0.78);
  font-size: 0.75rem;
  font-weight: 700;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.badge-leader {
  position: absolute;
  top: 10px;
  right: 10px;
  padding: 4px 12px;
  border-radius: 999px;
  background: var(--orange);
  color: #2a1200;
  font-size: 0.72rem;
  font-weight: 800;
}

.movie-body {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 14px 14px 16px;
}

.movie-votes {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}

.movie-body .bar {
  margin-bottom: 0;
}

.movie-actions {
  display: flex;
  gap: 8px;
  margin-top: 4px;
}

.movie-actions .btn {
  flex: 1;
  padding: 10px 14px;
}

.movie-actions .btn-icon {
  flex: none;
  width: 42px;
  padding: 10px 0;
}

.btn-voted {
  background: var(--orange);
  color: #2a1200;
}

.btn-voted:disabled {
  opacity: 1;
}

.add-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 10px;
  min-height: 260px;
  border: 2px dashed rgba(255, 255, 255, 0.18);
  border-radius: var(--radius);
  background: transparent;
  color: var(--text-muted);
  font: inherit;
  font-weight: 600;
  cursor: pointer;
  transition:
    border-color 0.2s,
    color 0.2s,
    background 0.2s;
}

.add-card:hover {
  border-color: var(--pink);
  background: rgba(250, 81, 150, 0.06);
  color: #fff;
}

.add-plus {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 54px;
  height: 54px;
  border-radius: 50%;
  background: var(--gradient);
  color: #fff;
  font-size: 1.8rem;
  line-height: 1;
}

.empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 56px 20px;
  border: 2px dashed var(--border);
  border-radius: 28px;
  text-align: center;
}

.empty h3,
.empty p {
  margin: 0;
}

.empty-poster {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 96px;
  aspect-ratio: 2 / 3;
  margin-bottom: 8px;
  border-radius: 14px;
  background: var(--gradient);
  box-shadow: var(--glow);
  font-size: 2.6rem;
  font-weight: 900;
  transform: rotate(-5deg);
}

.btn-lg {
  padding: 15px 30px;
  font-size: 1.02rem;
}

/* загрузка */
.skeleton-card {
  height: 400px;
  border-radius: var(--radius);
  background: linear-gradient(
    100deg,
    rgba(255, 255, 255, 0.04) 30%,
    rgba(255, 255, 255, 0.09) 50%,
    rgba(255, 255, 255, 0.04) 70%
  );
  background-size: 200% 100%;
  animation: shimmer 1.4s linear infinite;
}

@keyframes shimmer {
  from {
    background-position: 200% 0;
  }
  to {
    background-position: -200% 0;
  }
}

/* окно добавления фильма */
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
  border-color: var(--pink);
  color: #fff;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.preview img {
  display: block;
  max-height: 200px;
  border: 1px solid var(--border);
  border-radius: 12px;
}

.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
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
  .modal {
    padding: 22px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .skeleton-card,
  .modal {
    animation: none;
  }
}
</style>