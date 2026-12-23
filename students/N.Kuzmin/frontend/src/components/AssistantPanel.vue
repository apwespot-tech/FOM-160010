<script setup lang="ts">
import { onScopeDispose, ref } from 'vue'
import { HttpAgent } from '@ag-ui/client'
import { CalendarCheck, LoaderCircle, Sparkles } from '@lucide/vue'
import { ApiError, api, errorMessage } from '../api'
import { dateLabel } from '../dates'
import { mealLabels, money, servingsText } from '../format'
import { session, setSession } from '../session'
import type { Meal, MenuSuggestion, WeekPlan } from '../types'
import BaseDialog from './BaseDialog.vue'
import ServingsField from './ServingsField.vue'
import CustomSelect from './CustomSelect.vue'

const props = defineProps<{ weekStart: string }>()
const emit = defineEmits<{ close: []; saved: [plan: WeekPlan] }>()
const meal = ref<Meal>('dinner')
const mealOptions = Object.entries(mealLabels).map(([value, label]) => ({ value, label }))
const servings = ref(session.value?.user.household_size ?? 2)
const text = ref('')
const error = ref('')
const proposal = ref<MenuSuggestion | null>(null)
const running = ref(false)
const applying = ref(false)
let agent: HttpAgent | null = null

onScopeDispose(() => agent?.abortRun())

async function run() {
  const token = session.value?.token
  if (!token) return
  running.value = true
  text.value = ''
  error.value = ''
  proposal.value = null

  agent = new HttpAgent({
    url: '/api/agent',
    headers: { Authorization: `Bearer ${token}` },
    initialState: { week_start: props.weekStart, meal: meal.value, servings: Number(servings.value) },
    async fetch(url, init) {
      const response = await fetch(url, init)
      if (response.status === 401 && session.value?.token === token) {
        setSession(null)
        throw new ApiError(401, 'Сессия истекла. Войдите снова.')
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
        error.value = event.message
      },
    })
  } catch (cause) {
    if (!error.value && agent) error.value = errorMessage(cause)
  } finally {
    running.value = false
    agent = null
  }
}

async function apply() {
  if (!proposal.value?.entries.length) return
  applying.value = true
  error.value = ''
  try {
    const entries = proposal.value.entries.map(({ date, meal, recipe_id, servings }) => ({ date, meal, recipe_id, servings }))
    emit('saved', await api.addEntries(props.weekStart, entries))
  } catch (cause) {
    proposal.value = null
    text.value = ''
    error.value = cause instanceof ApiError && cause.status === 409
      ? 'Меню изменилось. Запустите подбор ещё раз.' : errorMessage(cause)
  } finally {
    applying.value = false
  }
}
</script>

<template>
  <BaseDialog title="Помощник меню" :busy="applying" @close="emit('close')">
    <p class="muted dialog-intro">Помощник выберет блюда из вашего каталога по правилам недели. Он учитывает предпочтения, запасы и уже оплаченные покупки.</p>
    <form class="form-stack" @submit.prevent="run">
      <div class="form-grid">
        <div class="field"><span>Приём пищи</span>
          <CustomSelect v-model="meal" :options="mealOptions" label="Приём пищи" :disabled="running || applying" />
        </div>
        <ServingsField v-model="servings" :disabled="running || applying" />
      </div>
      <button class="button secondary assistant-run" type="submit" :disabled="running || applying">
        <LoaderCircle v-if="running" :size="17" class="spinner" /><Sparkles v-else :size="17" />{{ running ? 'Подбираем блюда…' : 'Подобрать блюда' }}
      </button>
    </form>
    <p v-if="error" class="error-message assistant-feedback" role="alert">{{ error }}</p>
    <p v-if="text" class="assistant-feedback" role="status">{{ text }}</p>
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
