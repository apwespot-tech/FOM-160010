<script setup lang="ts">
import { CircleAlert, Eye, EyeOff, LockKeyhole, Mail } from '@lucide/vue'
import { computed, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { ApiError, getErrorMessage } from '@/api/client'
import AuthShell from '@/components/AuthShell.vue'
import { useAuthStore } from '@/stores/auth'
import { useCarsStore } from '@/stores/cars'
import { useUiStore } from '@/stores/ui'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const cars = useCarsStore()
const ui = useUiStore()

const email = ref('')
const password = ref('')
const showPassword = ref(false)
const submitting = ref(false)
const formError = ref('')
const errors = reactive<Record<string, string>>({})

const sessionExpired = computed(() => route.query.expired === '1')

const registerLink = computed(() => ({
  name: 'register',
  query:
    typeof route.query.redirect === 'string' ? { redirect: route.query.redirect } : {},
}))

function clearErrors(): void {
  formError.value = ''
  for (const key of Object.keys(errors)) delete errors[key]
}

async function submit(): Promise<void> {
  clearErrors()
  if (!email.value.trim()) errors.email = 'Укажите email'
  else if (!/^\S+@\S+\.\S+$/.test(email.value.trim())) errors.email = 'Проверьте формат email'
  if (!password.value) errors.password = 'Введите пароль'
  if (Object.keys(errors).length > 0) return

  submitting.value = true
  try {
    await auth.login(email.value.trim(), password.value)
    cars.reset()
    ui.success('С возвращением!', 'Вы вошли в личный кабинет.')
    const redirect = route.query.redirect
    const target = typeof redirect === 'string' && redirect.startsWith('/') && !redirect.startsWith('//')
      ? redirect
      : '/dashboard'
    await router.push(target)
  } catch (error) {
    if (error instanceof ApiError) {
      formError.value = error.message
      Object.assign(errors, error.fieldErrors)
    } else {
      formError.value = getErrorMessage(error)
    }
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <AuthShell>
    <div class="auth-form">
      <span class="eyebrow">Личный кабинет</span>
      <h2 class="auth-title">С возвращением</h2>
      <p class="auth-subtitle">Войдите, чтобы открыть историю своих автомобилей.</p>

      <div v-if="sessionExpired" class="notice mt-16">
        <CircleAlert :size="17" />
        <span>Сессия истекла. Войдите снова — данные сохранены.</span>
      </div>

      <form class="auth-fields" novalidate @submit.prevent="submit">
        <div class="field">
          <label class="field-label" for="login-email">Email</label>
          <div class="input-icon">
            <Mail :size="17" />
            <input
              id="login-email"
              v-model="email"
              class="input"
              :class="{ 'has-error': errors.email }"
              type="email"
              name="email"
              autocomplete="email"
              placeholder="you@example.com"
              :aria-invalid="Boolean(errors.email)"
            />
          </div>
          <span v-if="errors.email" class="field-error">{{ errors.email }}</span>
        </div>

        <div class="field">
          <div class="row-between">
            <label class="field-label" for="login-password">Пароль</label>
          </div>
          <div class="input-icon">
            <LockKeyhole :size="17" />
            <input
              id="login-password"
              v-model="password"
              class="input"
              :class="{ 'has-error': errors.password }"
              :type="showPassword ? 'text' : 'password'"
              name="password"
              autocomplete="current-password"
              placeholder="Ваш пароль"
              :aria-invalid="Boolean(errors.password)"
            />
            <button
              type="button"
              class="input-icon-btn"
              :aria-label="showPassword ? 'Скрыть пароль' : 'Показать пароль'"
              @click="showPassword = !showPassword"
            >
              <EyeOff v-if="showPassword" :size="17" />
              <Eye v-else :size="17" />
            </button>
          </div>
          <span v-if="errors.password" class="field-error">{{ errors.password }}</span>
        </div>

        <div v-if="formError" class="form-error" role="alert">
          <CircleAlert :size="17" />
          <span>{{ formError }}</span>
        </div>

        <button type="submit" class="btn btn-primary btn-lg btn-block auth-submit" :disabled="submitting">
          {{ submitting ? 'Входим…' : 'Войти в кабинет' }}
        </button>
      </form>

      <p class="auth-alt">
        Ещё нет аккаунта?
        <RouterLink :to="registerLink" class="link">Создать бесплатно</RouterLink>
      </p>
    </div>
  </AuthShell>
</template>

<style scoped>
.auth-form {
  padding: 34px 34px 30px;
  border: 1px solid rgba(21, 24, 28, 0.06);
  border-radius: 26px;
  background: var(--surface);
  box-shadow: var(--shadow);
}

.auth-title {
  margin-top: 8px;
  font-size: 32px;
  font-weight: 800;
  letter-spacing: -0.035em;
  line-height: 1.1;
}

.auth-subtitle {
  margin-top: 8px;
  color: var(--muted);
  font-size: 14px;
  line-height: 1.55;
}

.auth-fields {
  display: flex;
  flex-direction: column;
  gap: 16px;
  margin-top: 24px;
}

.input-icon {
  position: relative;
  display: flex;
  align-items: center;
}

.input-icon > svg {
  position: absolute;
  left: 14px;
  color: var(--muted-2);
  pointer-events: none;
}

.input-icon .input {
  padding-left: 42px;
  padding-right: 44px;
}

.input-icon-btn {
  position: absolute;
  right: 6px;
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  padding: 0;
  border: none;
  border-radius: 9px;
  background: transparent;
  color: var(--muted);
}

.input-icon-btn:hover {
  background: #f2efe9;
  color: var(--ink);
}

.auth-submit {
  margin-top: 4px;
}

.auth-alt {
  margin-top: 22px;
  color: var(--muted);
  font-size: 13.5px;
  text-align: center;
}

@media (max-width: 480px) {
  .auth-form {
    padding: 26px 20px 22px;
    border-radius: 22px;
  }

  .auth-title {
    font-size: 28px;
  }
}
</style>
