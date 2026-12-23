<script setup lang="ts">
import { computed, nextTick, onMounted, onScopeDispose, ref, watch } from 'vue'
import { HttpAgent } from '@ag-ui/client'
import { CalendarCheck, LoaderCircle, Sparkles } from '@lucide/vue'
import { ApiError, api, errorMessage } from '../api'
import { dateLabel } from '../dates'
import { mealLabels, money, servingsText } from '../format'
import { session, setSession } from '../session'
import type { Meal, MenuSuggestion, ModelStatus, WeekPlan } from '../types'
import BaseDialog from './BaseDialog.vue'
import ServingsField from './ServingsField.vue'
import CustomSelect from './CustomSelect.vue'

const props = defineProps<{ weekStart: string }>()
const emit = defineEmits<{ close: []; saved: [plan: WeekPlan] }>()
const meal = ref<Meal>('dinner')
const mealOptions = Object.entries(mealLabels).map(([value, label]) => ({ value, label }))
const servings = ref(session.value?.user.household_size ?? 2)
const mode = ref<MenuSuggestion['mode']>('ollama')
const prompt = ref('')
const status = ref<ModelStatus | null>(null)
const checking = ref(false)
const ai = computed(() => mode.value === 'ollama')
const ready = computed(() => status.value?.status === 'ready')
const abortStatus = new AbortController()
const feedback = ref<HTMLElement | null>(null)
const text = ref('')
const error = ref('')
const proposal = ref<MenuSuggestion | null>(null)
const running = ref(false)
const applying = ref(false)
let agent: HttpAgent | null = null

async function checkModel(initial = false) {
  checking.value = true
  try {
    status.value = await api.modelStatus(abortStatus.signal)
  } catch {
    status.value = null
  } finally {
    checking.value = false
    if (initial && !ready.value) mode.value = 'rules'
  }
}

onMounted(() => checkModel(true))
onScopeDispose(() => {
  abortStatus.abort()
  agent?.abortRun()
})

watch([mode, meal, servings, prompt, () => props.weekStart], () => {
  proposal.value = null
  text.value = ''
  error.value = ''
})

async function run() {
  const token = session.value?.token
  if (!token || running.value || applying.value || (ai.value && !ready.value)) return
  running.value = true
  text.value = ''
  error.value = ''
  proposal.value = null

  agent = new HttpAgent({
    url: '/api/agent',
    headers: { Authorization: `Bearer ${token}` },
    initialState: {
      week_start: props.weekStart, meal: meal.value, servings: Number(servings.value),
      mode: mode.value, prompt: ai.value ? prompt.value.trim() : '',
    },
    async fetch(url, init) {
      const response = await fetch(url, init)
      if (!response.ok) {
        if (response.status === 401 && session.value?.token === token) setSession(null)
        const detail = (await response.json().catch(() => null))?.detail
        error.value = typeof detail === 'string' ? detail : 'Не удалось подобрать блюда. Повторите попытку.'
        throw new ApiError(response.status, error.value)
      }
      return response
    },
  })

  try {
    await agent.runAgent({ tools: [], context: [], forwardedProps: {} }, {
      onTextMessageContentEvent({ textMessageBuffer }) {
        text.value = textMessageBuffer
      },
      onCustomEvent({ event }) {
        if (event.name === 'menu_suggestion' && Array.isArray(event.value?.entries)) {
          proposal.value = event.value as MenuSuggestion
        }
      },
      onRunErrorEvent({ event }) {
        if (!error.value) error.value = event.message
      },
    })
  } catch (cause) {
    if (!error.value && agent) error.value = errorMessage(cause)
  } finally {
    running.value = false
    agent = null
    await nextTick()
    feedback.value?.scrollIntoView({ block: 'nearest' })
  }
}

async function apply() {
  if (!proposal.value?.entries.length) return
  applying.value = true
  error.value = ''
  try {
    const entries = proposal.value.entries.map(({ date, meal, recipe_id, servings }) => ({ date, meal, recipe_id, servings }))
    const { estimated_total, budget, unpriced_items } = proposal.value
    emit('saved', await api.addEntries(props.weekStart, entries, { estimated_total, budget, unpriced_items }))
  } catch (cause) {
    proposal.value = null
    text.value = ''
    error.value = cause instanceof ApiError && cause.status === 409
      ? 'Меню, цены или ограничения изменились. Запустите подбор ещё раз.' : errorMessage(cause)
  } finally {
    applying.value = false
  }
}
</script>

<template>
  <BaseDialog title="Помощник меню" :busy="applying" @close="emit('close')">
    <p class="muted dialog-intro">Заполним свободные дни блюдами из вашего каталога. Учтём бюджет недели, запасы и покупки.</p>
    <form class="form-stack" @submit.prevent="run">
      <div class="assistant-mode">
        <div class="segmented" role="group" aria-label="Способ подбора">
          <button type="button" :aria-pressed="ai" :disabled="running || applying" @click="mode = 'ollama'">ИИ · Ollama</button>
          <button type="button" :aria-pressed="!ai" :disabled="running || applying" @click="mode = 'rules'">По правилам</button>
        </div>
        <small v-if="checking" class="muted" role="status">Проверяем Ollama…</small>
        <div v-else-if="!ready" class="assistant-status muted" role="status">
          <span v-if="status?.status === 'missing'">Модель {{ status.model }} пока не загружена.</span>
          <span v-else>Нет связи с Ollama.</span>
          <button type="button" :disabled="running || applying" @click="checkModel()">Проверить ещё раз</button>
        </div>
        <small v-else-if="ai" class="muted">Модель {{ status?.model }}</small>
        <small v-if="!ai" class="muted">Подбор по цене и разнообразию без участия ИИ.</small>
      </div>
      <div class="form-grid">
        <div class="field"><span>Приём пищи</span>
          <CustomSelect v-model="meal" :options="mealOptions" label="Приём пищи" :disabled="running || applying" />
        </div>
        <ServingsField v-model="servings" :disabled="running || applying" />
      </div>
      <label v-if="ai" class="field">
        <span>Пожелания к меню</span>
        <textarea v-model="prompt" rows="2" maxlength="500" placeholder="Больше белка, без рыбы, до 3 000 ₽" :disabled="running || applying" />
        <small class="muted">ИИ может ошибиться. Обязательные исключения задайте в настройках недели.</small>
      </label>
      <button class="button secondary assistant-run" type="submit" :disabled="running || applying || (ai && !ready)">
        <LoaderCircle v-if="running" :size="17" class="spinner" /><Sparkles v-else :size="17" />{{ running ? 'Подбираем блюда…' : 'Подобрать блюда' }}
      </button>
      <small v-if="running && ai" class="muted" role="status">При первом запуске загрузка модели в память может занять около минуты.</small>
    </form>
    <p v-if="error" ref="feedback" class="error-message assistant-feedback" role="alert">{{ error }}</p>
    <p v-else-if="text" ref="feedback" class="assistant-feedback" role="status">
      <strong v-if="proposal?.model">Подбор {{ proposal.model }}. </strong>{{ text }}
      <span v-if="proposal && proposal.budget !== null">Лимит на неделю — {{ money(proposal.budget) }}.</span>
    </p>
    <div v-if="proposal?.entries.length" class="assistant-result">
      <ul class="suggestion-list">
        <li v-for="entry in proposal.entries" :key="`${entry.date}-${entry.meal}`">
          <span>{{ dateLabel(entry.date, { weekday: 'short', day: 'numeric', month: 'short' }) }}</span>
          <strong>{{ entry.title }}</strong>
          <small>{{ servingsText(entry.servings) }}</small>
        </li>
      </ul>
      <div class="assistant-estimate">
        <span>Всего за неделю с учётом покупок</span><strong>{{ money(proposal.estimated_total) }}</strong>
      </div>
      <small v-if="proposal.unpriced_items" class="muted">Часть продуктов пока без цены.</small>
      <button class="button primary" type="button" :disabled="running || applying" @click="apply">
        <LoaderCircle v-if="applying" :size="17" class="spinner" /><CalendarCheck v-else :size="17" />Добавить в меню
      </button>
    </div>
  </BaseDialog>
</template>
